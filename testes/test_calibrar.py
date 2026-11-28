import asyncio

from mente.calibrar import calibrar
from mente.mock import TransporteMock

PARES = [
    {"id": "p1", "antes": [], "mensagem": "Oi", "fala1": "curta", "fala2": "uma fala bem mais longa que a outra"},
    {"id": "p2", "antes": [], "mensagem": "Oi", "fala1": "uma fala bem mais longa que a outra", "fala2": "curta"},
    {"id": "p3", "antes": [], "mensagem": "Oi", "fala1": "curta", "fala2": "uma fala bem mais longa que a outra"},
]


def test_concordancia_com_juiz_que_prefere_a_curta():
    # humano: escolhe a curta em p1 e p2, a longa em p3; empate não conta
    votos = {"p1": 1, "p2": 2, "p3": 2, "p9": 1}
    tr = TransporteMock(juiz_prefere="mais_curta")
    r = asyncio.run(calibrar(PARES, votos, ["juiz-v1"], tr))
    x = r["juizes"]["juiz-v1"]
    assert r["n_votos_decididos"] == 3  # p9 não existe nos pares
    assert x["acertos"] == 2 and x["discordou"] == 1 and x["divididos_entre_ordens"] == 0
    assert x["concordancia"] == round(2 / 3, 3)


def test_juiz_de_posicao_fica_dividido():
    # um juiz que sempre escolhe a primeira fala muda de lado quando a ordem troca: conta como dividido
    tr = TransporteMock(juiz_prefere="primeira")
    r = asyncio.run(calibrar(PARES, {"p1": 1, "p2": 1}, ["juiz-v1"], tr))
    x = r["juizes"]["juiz-v1"]
    assert x["divididos_entre_ordens"] == 2 and x["acertos"] == 0
