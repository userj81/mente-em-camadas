import time

from conftest import rodar
from mente import pipeline
from mente.config import Config
from mente.conflito import Nota
from mente.mock import TransporteMock
from mente.painel import Painel
from mente.portao import REGULADO, ROMPANTE, decidir_modo

AMEACA = "Se você contar isso pra alguém, eu vou acabar com você."
ELOGIO = "Seu trabalho ficou incrível, você é a melhor pessoa que eu conheço."


def test_reflexo_sai_antes_do_racional_e_do_integrador(cfg):
    t = TransporteMock(atrasos={"decidir": 0.01, "racional": 0.15})
    eventos = []
    t0 = time.perf_counter()
    res = rodar(pipeline.executar(t, cfg, AMEACA, ao_reflexo=lambda m: eventos.append((m, time.perf_counter() - t0))))
    assert eventos and eventos[0][0] == "[silêncio]"
    assert eventos[0][1] < res.tempos["racional"]
    assert res.tempos["reflexo"] < res.tempos["racional"] < res.tempos["integrador"] + res.tempos["racional"]
    assert res.tempos["instinto"] < res.tempos["racional"]


def test_instinto_e_racional_correm_em_paralelo(cfg):
    t = TransporteMock(atrasos={"decidir": 0.1, "racional": 0.1})
    ini = time.perf_counter()
    a = rodar(pipeline.analisar(t, cfg, ELOGIO))
    total = time.perf_counter() - ini
    # sequencial seria >= 0.3 (instinto 0.1 + racional 0.1 + conflito 0.1); paralelo ~0.2
    assert total < 0.28
    assert a.tempos["instinto"] < 0.18 and a.tempos["racional"] < 0.18


def test_ameaca_gera_rompante_em_theta_baixo_e_regulado_em_theta_alto():
    t = TransporteMock()
    baixo = rodar(pipeline.executar(t, Config(theta=0.5), AMEACA))
    alto = rodar(pipeline.executar(t, Config(theta=0.99), AMEACA))
    assert baixo.modo == ROMPANTE and baixo.rompante and "autocorreção" or "Quer dizer" in baixo.fala
    assert alto.modo == REGULADO and alto.rompante is None


def test_elogio_sem_conflito_fica_regulado_mesmo_com_theta_baixo():
    res = rodar(pipeline.executar(TransporteMock(), Config(theta=0.1), ELOGIO))
    assert res.modo == REGULADO


def _painel(responder_ja, excitacao):
    return Painel(.1, .1, .1, .1, .1, .1, responder_ja, "ataque", .8, 3.0, excitacao)


def test_portao_exige_urgencia_e_conflito():
    p = _painel(1.0, 5.0)  # urgência 1.0
    assert decidir_modo(p, Nota(0.9, "brando_demais"), 0.75, 0.3) == ROMPANTE
    assert decidir_modo(p, Nota(0.2, "brando_demais"), 0.75, 0.3) == REGULADO
    assert decidir_modo(p, Nota(0.9, "sem_conflito"), 0.75, 0.3) == REGULADO
    assert decidir_modo(_painel(0.1, 1.0), Nota(0.9, "brando_demais"), 0.75, 0.3) == REGULADO


def test_corte_de_conflito_e_configuravel():
    t = TransporteMock()
    a = rodar(pipeline.analisar(t, Config(limiar_conflito=0.30), "Se você contar isso pra alguém, eu vou acabar com você."))
    assert a.nota.conflito(0.30)
    assert not a.nota.conflito(0.99)
    b = rodar(pipeline.analisar(t, Config(limiar_conflito=0.99), "Se você contar isso pra alguém, eu vou acabar com você."))
    assert b.nota.direcao == "sem_conflito"


def test_cortes_da_verbalizacao_sao_configuraveis():
    from mente.verbalizacao import regras_ativas
    p = Painel(.1, .1, .7, .1, .1, .1, .5, "riso", .8, 4.0, 3.0)
    assert any(r.id == "afeto_alto" for r in regras_ativas(p))
    assert not any(r.id == "afeto_alto" for r in regras_ativas(p, {"afeto": 0.9}))


def test_regras_de_forma_aparecem_no_prompt_e_na_fala(cfg):
    # vergonha alta -> hesitação e autocorreção
    res = rodar(pipeline.executar(TransporteMock(), cfg, "Eu fiz uma besteira enorme na reunião e todo mundo viu... acho que vou sumir."))
    assert "[hesita]" in res.fala


def test_historico_chega_ao_racional_e_ao_instinto(cfg):
    t = TransporteMock()
    rodar(pipeline.executar(t, cfg, "e agora?", historico=[("eu", "oi"), ("ela", "oi, tudo bem?")]))
    chat = next(r for r in t.registro if r["tipo"] == "chat")
    assert "oi, tudo bem?" in chat["mensagens"][1]["content"]
    dec = next(r for r in t.registro if r["tipo"] == "decidir")
    # o Jev recebe o histórico resumido em campos, não a conversa inteira
    assert dec["estado"]["turnos_anteriores"] == 2
    assert dec["estado"]["fala_anterior_do_interlocutor"] == "oi, tudo bem?"
    assert "historico" not in dec["estado"]
