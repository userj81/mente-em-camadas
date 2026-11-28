import asyncio

from mente import db
from mente.mock import TransporteMock
from mente.rejulgar import rejulgar
from mente.rodada import criar_rodada, rodar


def test_rejulgar_acrescenta_outro_juiz_sem_gerar_e_sem_repetir(tmp_path, monkeypatch):
    monkeypatch.setenv("MENTE_DB", str(tmp_path / "m.db"))
    rid = criar_rodada(["v1-base", "controle-sem-ficha"], bateria="frases", juiz="juiz-v1")
    asyncio.run(rodar(rid, TransporteMock()))
    con = db.conectar()
    n_exec = con.execute("SELECT COUNT(*) FROM execucoes WHERE rodada_id=?", (rid,)).fetchone()[0]
    n_v1 = con.execute("SELECT COUNT(*) FROM julgamentos WHERE rodada_id=? AND juiz='juiz-v1'", (rid,)).fetchone()[0]
    asyncio.run(rejulgar(rid, "juiz-v3", "ambos", TransporteMock()))
    asyncio.run(rejulgar(rid, "juiz-v3", "ambos", TransporteMock()))  # segunda vez não repete
    n_v3 = con.execute("SELECT COUNT(*) FROM julgamentos WHERE rodada_id=? AND juiz='juiz-v3'", (rid,)).fetchone()[0]
    assert n_v1 > 0 and n_v3 == n_v1
    assert con.execute("SELECT COUNT(*) FROM execucoes WHERE rodada_id=?", (rid,)).fetchone()[0] == n_exec


def test_rejulgar_com_pares_explicitos_em_texto_julga_de_verdade(tmp_path, monkeypatch):
    rid = criar_rodada(["v1-base", "controle-sem-ficha"], bateria="frases", juiz="nenhum")
    asyncio.run(rodar(rid, TransporteMock()))
    r = asyncio.run(rejulgar(rid, "juiz-v3", "v1-base:controle-sem-ficha", TransporteMock()))
    assert r["julgamentos_novos"] > 0
