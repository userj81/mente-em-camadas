"""Rodada em paralelo e retomada."""
import asyncio

from mente import db, rodada
from mente.mock import TransporteMock


class Contador(TransporteMock):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.abertas = self.pico = 0

    async def chat(self, *a, **k):
        self.abertas += 1
        self.pico = max(self.pico, self.abertas)
        await asyncio.sleep(0.01)
        try:
            return await super().chat(*a, **k)
        finally:
            self.abertas -= 1


def _rodada():
    return rodada.criar_rodada(["v1-base"], "frases", backend="mock", juiz="nenhum")


def _linhas(rid):
    con = db.conectar()
    out = db.execucoes(con, rid)
    con.close()
    return out


def test_conversas_rodam_ao_mesmo_tempo():
    um, varios = Contador(), Contador()
    a, b = _rodada(), _rodada()
    asyncio.run(rodada.rodar(a, um, paralelo=1))
    r = asyncio.run(rodada.rodar(b, varios, paralelo=4))
    assert r["estado"] == "concluida"
    assert varios.pico > um.pico
    chave = lambda e: (e["item_id"], e["turno"])
    assert sorted(map(chave, _linhas(a))) == sorted(map(chave, _linhas(b)))


def test_retomar_nao_roda_de_novo_o_que_ja_esta_pronto():
    rid = _rodada()
    asyncio.run(rodada.rodar(rid, TransporteMock()))
    antes = {e["id"] for e in _linhas(rid)}
    con = db.conectar()
    with con:
        con.execute("DELETE FROM execucoes WHERE id=?", (max(antes),))
        con.execute("UPDATE rodadas SET custo_usd=0.5 WHERE id=?", (rid,))
    con.close()
    t = TransporteMock()
    r = asyncio.run(rodada.rodar(rid, t))
    depois = {e["id"] for e in _linhas(rid)}
    assert len(depois) == len(antes)
    assert len(depois - antes) == 1
    assert r["custo_usd"] >= 0.5


def test_custo_por_turno_nao_soma_o_das_conversas_vizinhas():
    rid = _rodada()
    r = asyncio.run(rodada.rodar(rid, Contador(custo_por_chamada=0.001), paralelo=4))
    assert r["custo_usd"] > 0
    assert abs(sum(e["custo_usd"] for e in _linhas(rid)) - r["custo_usd"]) < 1e-6
