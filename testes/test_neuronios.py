"""Conceitos acendidos por neurônios do Jev e versões acrescentadas a uma rodada."""
import asyncio

from conftest import rodar
from mente import ativacao, db, pipeline, rodada, versoes as vs
from mente.estado import EstadoConversa
from mente.mock import TransporteMock


def test_cada_conceito_vira_uma_pergunta_em_grupos():
    cfg = vs.carregar("v8-dalva-manaus").config
    t = TransporteMock()
    res = rodar(pipeline.executar(t, cfg, "A água já está batendo na porta.", estado=EstadoConversa()))
    pedidos = [c for c in t.registro if c["tipo"] == "decidir" and "n0" in c["perguntas"]]
    assert len(pedidos) == 5 and sum(len(c["perguntas"]) for c in pedidos) == 500
    assert not any(c["tipo"] == "embedar" and len(c["textos"]) > 100 for c in t.registro)  # o banco não é vetorizado
    abas = res.para_dict()["abas"]
    assert len(abas) <= cfg.abas_n


def test_neuronios_abaixo_do_minimo_nao_acendem():
    cfg = vs.carregar("v8-dalva-manaus").config
    cfg.conceitos_minimo = 1.01
    abas, resumo = rodar(ativacao.abrir_abas(TransporteMock(), cfg, "Oi."))
    assert abas == [] and resumo["acesos"] == 0


def test_acrescentar_versao_a_rodada_so_gera_a_nova():
    rid = rodada.criar_rodada(["v1-base"], "frases", backend="mock", juiz="nenhum")
    asyncio.run(rodada.rodar(rid, TransporteMock()))
    con = db.conectar()
    antes = {e["id"] for e in db.execucoes(con, rid)}
    con.close()
    rodada.acrescentar_versoes(rid, ["v1-base", "controle-sem-ficha"])
    r = asyncio.run(rodada.rodar(rid, TransporteMock()))
    con = db.conectar()
    depois = db.execucoes(con, rid)
    con.close()
    assert r["versoes"] == ["v1-base", "controle-sem-ficha"]
    assert antes <= {e["id"] for e in depois} and len(depois) == 2 * len(antes)
