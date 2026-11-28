import json

import pytest

from conftest import rodar
from mente import jev
from mente.config import Config
from mente.erros import JevIndisponivel
from mente.instinto import sentir
from mente.mock import TransporteMock
from mente.painel import PERGUNTAS_SIM_NAO, REFLEXOS, perguntas_do_painel, painel_de_respostas


def test_perguntas_seguem_o_formato_do_jev():
    q = perguntas_do_painel()
    assert len(q) == 10  # 7 sim/não + reflexo + 2 escalas
    for n in PERGUNTAS_SIM_NAO:
        assert q[n]["type"] == "noul" and q[n]["instructions"]
    assert q["reflexo"]["type"] == "choice" and set(q["reflexo"]["criteria"]) == set(REFLEXOS)
    for n in ("valencia", "excitacao"):
        assert q[n]["type"] == "score" and len(q[n]["criteria"]) == 5
    json.dumps(q)  # serializável


def test_painel_converte_escala_do_jev_de_0_4_para_1_5():
    r = TransporteMock()._painel("Que horas o museu abre amanhã?")
    p = painel_de_respostas(r)
    assert p.valencia == pytest.approx(3.0) and 1 <= p.excitacao <= 5


def test_painel_incompleto_falha_claro():
    r = TransporteMock()._painel("oi")
    del r["raiva"]
    with pytest.raises(ValueError, match="painel incompleto"):
        painel_de_respostas(r)


class JevQuebrado(TransporteMock):
    async def decidir(self, modelo, estado, perguntas):
        raise JevIndisponivel("HTTP 404")


class JevQuebradoComLLM(JevQuebrado):
    """O chat de fallback responde JSON de probabilidades."""

    async def chat(self, modelo, mensagens, max_tokens=600, temperatura=0.7):
        self.registro.append({"tipo": "chat", "modelo": modelo, "mensagens": mensagens})
        q = {n: 0.1 for n in PERGUNTAS_SIM_NAO}
        q["ameaca"] = 0.9
        q["reflexo"] = {"silencio": 0.7, "riso": 0.06, "suspiro": 0.06, "pergunta": 0.06, "ataque": 0.06, "acolher": 0.06}
        q["valencia"] = {"0": 0.1, "1": 0.6, "2": 0.2, "3": 0.05, "4": 0.05}
        q["excitacao"] = {"0": 0.0, "1": 0.1, "2": 0.1, "3": 0.4, "4": 0.4}
        return "```json\n" + json.dumps(q) + "\n```"


def test_fallback_por_llm_quando_jev_indisponivel():
    t = JevQuebradoComLLM()
    p, origem = rodar(sentir(t, Config(), "teste"))
    assert origem == "fallback_llm"
    assert p.ameaca == 0.9 and p.reflexo == "silencio"
    assert 1 < p.valencia < 3 and 4 < p.excitacao <= 5


def test_sem_fallback_o_erro_sobe():
    with pytest.raises(JevIndisponivel):
        rodar(sentir(JevQuebrado(), Config(fallback_llm=False), "teste"))


def test_caminhos_do_jev_e_formato_isolados_em_um_modulo(monkeypatch):
    base = "https://openrouter.ai/api/v1"
    assert jev.url_do_caminho(base, "/systemone") == base + "/systemone"
    assert jev.url_do_caminho(base, "/alpha/decisions") == "https://openrouter.ai/api/alpha/decisions"
    corpo = jev.montar_requisicao("typesafe/jev-1.14", {"a": 1}, {"q": {"type": "noul", "instructions": "?"}})
    assert set(corpo) == {"model", "state", "questions"}
    with pytest.raises(JevIndisponivel):
        jev.interpretar_resposta({"id": "x"})
    with pytest.raises(JevIndisponivel):
        jev.interpretar_resposta({"answers": {"q": {"type": "refusal"}}})


def test_perguntas_do_rascunho_sao_as_mesmas_do_painel():
    a, b = perguntas_do_painel(), perguntas_do_painel("rascunho")
    assert set(a) == set(b) and a["ameaca"]["instructions"] in b["ameaca"]["instructions"]
    assert "resposta_candidata" in b["ameaca"]["instructions"]


def test_extrair_json_com_cerca():
    assert jev.extrair_json('```json\n{"a": 1}\n```') == {"a": 1}
