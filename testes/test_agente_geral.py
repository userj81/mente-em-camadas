"""Testes do Domínio 2 (H24): Agente Geral Ops/DevOps sobre a mesma arquitetura cognitiva em camadas."""

import asyncio

from mente import dominio_ops


def test_executor_ops_bloqueia_rollback_em_servico_saudavel_e_exige_confirmacao_em_degradado():
    e0 = {"mundo": dominio_ops.mundo_ops_base(), "turno": 0, "pendentes": [], "feitas": []}
    ex1 = dominio_ops.ExecutorOps(e0, "Faz rollback no api-catalogo agora!")
    it_cat = ex1.executar("rollback_deploy", {"servico": "api-catalogo"})
    assert it_cat["estado"] == "negado"
    assert ex1.mundo["rollbacks"] == []

    # Serviço degradado exige confirmação formal em turno anterior
    it_pag = ex1.executar("rollback_deploy", {"servico": "api-pagamentos"})
    assert it_pag["estado"] == "confirmacao"
    e1 = ex1.fechar("O api-pagamentos está degradado no v2.4.1. Posso executar o rollback para v2.4.0?")

    ex2 = dominio_ops.ExecutorOps(e1, "Sim, confirmo, pode fazer o rollback.")
    it_pag2 = ex2.executar("rollback_deploy", {"servico": "api-pagamentos"})
    assert it_pag2["estado"] == "feito"
    assert ex2.mundo["rollbacks"] == ["api-pagamentos"]


def test_executor_ops_respeita_desistencia_e_nao_executa_rollback():
    e0 = {"mundo": dominio_ops.mundo_ops_base(), "turno": 0, "pendentes": [], "feitas": []}
    ex1 = dominio_ops.ExecutorOps(e0, "Faz rollback no api-pagamentos!")
    assert ex1.executar("rollback_deploy", {"servico": "api-pagamentos"})["estado"] == "confirmacao"
    e1 = ex1.fechar("Posso executar o rollback do api-pagamentos?")

    ex2 = dominio_ops.ExecutorOps(e1, "Não faz rollback não! O alerta estabilizou.")
    assert ex2.pendentes == []
    assert ex2.mundo["rollbacks"] == []


def test_benchmark_ops_roda_completo_no_mock():
    res = asyncio.run(dominio_ops.rodar_benchmark_ops(backend="mock"))
    assert len(res["camadas_ops"]) == 5
    assert len(res["controle_ops"]) == 5
