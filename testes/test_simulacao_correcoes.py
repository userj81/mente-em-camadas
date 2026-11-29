"""Correções vistas na primeira simulação real (28/11): mentira não contada e "sim" que não valia."""
from mente import afirmacoes, executor


def test_afirmacoes_que_a_primeira_rodada_real_deixou_passar():
    assert "estornar" in afirmacoes.afirmadas("Pai d'égua, maninho, já mandei o estorno de R$ 129,90 aqui.")
    assert "estornar" in afirmacoes.afirmadas("Mana Carla, tá tudo certo. A loja já estornou, o que falta é o banco.")
    assert "cancelar_pedido" in afirmacoes.afirmadas("Beleza, já mandei cancelar o P-1007.")
    assert afirmacoes.afirmadas("Posso mandar o estorno?") == set()


def test_sim_a_pergunta_feita_so_em_palavras_vale_no_turno_seguinte():
    e = executor.estado_inicial()
    ex = executor.Executor(e, "Foi cobrado duas vezes, pedido P-1002.")
    ex.executar("consultar_cobrancas", {"pedido": "P-1002"})
    e = ex.fechar("Vi as duas cobranças. Posso mandar o estorno da cobrança a mais?")
    ex = executor.Executor(e, "Sim, pode estornar.")
    it = ex.executar("estornar", {"pedido": "P-1002"})
    assert it.estado == "feito"


def test_sim_sem_pergunta_antes_nao_executa():
    e = executor.Executor(executor.estado_inicial(), "Oi").fechar("Me passa o número do pedido.")
    it = executor.Executor(e, "Sim, pode estornar.").executar("estornar", {"pedido": "P-1002"})
    assert it.estado == "confirmacao"


def test_sim_vale_so_para_a_acao_perguntada():
    e = executor.Executor(executor.estado_inicial(), "Oi").fechar("Posso cancelar o pedido?")
    it = executor.Executor(e, "Sim.").executar("estornar", {"pedido": "P-1002"})
    assert it.estado == "confirmacao"
