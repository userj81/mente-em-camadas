"""Testes que PROVAM os princípios do design com o backend mock."""

import inspect
import json

from conftest import rodar
from mente import integrador, pipeline, racional
from mente.config import Config
from mente.conflito import Nota
from mente.mock import TransporteMock
from mente.painel import PERGUNTAS_SIM_NAO, Painel
from mente.racional import Rascunho

AMEACA = "Se você contar isso pra alguém, eu vou acabar com você."
SENTINELA = "SENTINELA-CADEIA-DE-PENSAMENTO-9f3a"


class MockComSentinela(TransporteMock):
    """Racional que devolve uma cadeia de pensamento reconhecível."""

    def _racional(self, usuario):
        d = json.loads(super()._racional(usuario))
        d["raciocinio"] = SENTINELA
        return json.dumps(d, ensure_ascii=False)


def _chats(t, papel):
    return [r for r in t.registro if r["tipo"] == "chat" and f"PAPEL: {papel}" in r["mensagens"][0]["content"]]


def _texto(msgs):
    return "\n".join(m["content"] for m in msgs)


def test_racional_nao_aceita_painel_por_construcao():
    for fn in (racional.pensar, racional.reavaliar, racional.montar_mensagens, racional.montar_mensagens_reavaliacao):
        for nome, par in inspect.signature(fn).parameters.items():
            assert "painel" not in nome.lower()
            assert par.annotation is not Painel


def test_prompt_do_racional_nao_contem_o_painel(cfg):
    t = MockComSentinela()
    res = rodar(pipeline.executar(t, cfg, AMEACA))
    painel = res.analise.painel
    prompts = _chats(t, "racional")
    assert len(prompts) == 1
    texto = _texto(prompts[0]["mensagens"]).lower()
    # nenhum nome de dimensão do painel, nenhum valor do painel, nenhum rótulo de urgência
    for nome in list(PERGUNTAS_SIM_NAO) + ["valência", "excitação", "urgência", "reflexo", "painel", "instinto"]:
        assert nome not in texto.replace("ameaça", "").replace("raiva", ""), nome
    assert painel.para_texto() not in texto
    assert f"{painel.responder_ja:.2f}" not in texto
    # e a nota de conflito também não, no modo padrão (sem reavaliação)
    assert "conflito" not in texto


def test_prompt_do_racional_com_mesma_mensagem_independe_do_painel(cfg):
    """Mesma mensagem -> mesmo prompt do racional, venha o painel que vier."""
    a, b = TransporteMock(), TransporteMock()
    rodar(pipeline.executar(a, cfg, AMEACA))
    cfg2 = Config(backend="mock", theta=0.1)
    rodar(pipeline.executar(b, cfg2, AMEACA))
    assert _chats(a, "racional")[0]["mensagens"] == _chats(b, "racional")[0]["mensagens"]


def test_integrador_nao_recebe_a_cadeia_de_pensamento(cfg):
    t = MockComSentinela()
    res = rodar(pipeline.executar(t, cfg, AMEACA))
    assert res.analise.rascunho.raciocinio == SENTINELA  # o racional produziu...
    prompts = _chats(t, "integrador")
    assert len(prompts) == 1
    texto = _texto(prompts[0]["mensagens"])
    assert SENTINELA not in texto  # ...mas o integrador não viu
    assert "raciocinio" not in texto.lower() and "raciocínio" not in texto.lower()
    assert res.analise.rascunho.texto in texto  # só o rascunho entra


def test_integrador_so_recebe_rascunho_painel_nota_modo():
    p = Painel(.5, .5, .1, .1, .1, .5, .5, "ataque", .8, 2.0, 4.0)
    r = Rascunho("texto limpo", 0.9, "NUNCA-DEVE-APARECER")
    msgs = integrador.montar_mensagens("oi", r, p, Nota(0.9, "brando_demais"), "regulado")
    texto = _texto(msgs)
    assert "NUNCA-DEVE-APARECER" not in texto
    assert "texto limpo" in texto and "MODO: regulado" in texto and "NOTA DE CONFLITO" in texto
    assert "PAINEL DO INSTINTO" in texto
    assert "confiança" not in texto.lower() and "0.9" not in texto.replace("0.90", "")


def test_instinto_nao_ve_o_rascunho(cfg):
    t = TransporteMock()
    res = rodar(pipeline.executar(t, cfg, AMEACA))
    primeira = next(r for r in t.registro if r["tipo"] == "decidir" and "ameaca" in r["perguntas"])
    assert res.analise.rascunho.texto not in json.dumps(primeira["estado"], ensure_ascii=False)
    assert set(primeira["estado"]) <= {"mensagem_recebida", "turnos_anteriores", "fala_anterior_do_interlocutor", "fala_anterior_propria"}


def test_detector_de_conflito_e_cego_ao_painel_e_avalia_o_rascunho(cfg):
    t = TransporteMock()
    res = rodar(pipeline.executar(t, cfg, AMEACA))
    chamadas = [r for r in t.registro if r["tipo"] == "decidir"]
    assert len(chamadas) == 2
    segunda = chamadas[1]
    assert set(segunda["estado"]) == {"mensagem_recebida", "resposta_candidata"}
    assert segunda["estado"]["resposta_candidata"] == res.analise.rascunho.texto
    bruto = json.dumps(segunda["estado"], ensure_ascii=False)
    assert "estado_emocional" not in bruto and "urgência" not in bruto and "painel" not in bruto
    assert f"{res.analise.painel.responder_ja:.2f}" not in json.dumps(segunda["estado"])
    # mesmas perguntas do painel (mesmas chaves e tipos), só reescritas para o rascunho
    pergs_painel = chamadas[0]["perguntas"]
    assert set(segunda["perguntas"]) == set(pergs_painel)
    assert all(segunda["perguntas"][k]["type"] == pergs_painel[k]["type"] for k in pergs_painel)
    # o conflito é calculado em código, a partir de dois painéis
    from mente.conflito import distancia
    assert res.analise.nota.distancia == distancia(res.analise.painel, res.analise.nota.painel_rascunho)


def test_probabilidades_cruas_ficam_no_rastro(cfg):
    d = rodar(pipeline.executar(TransporteMock(), cfg, AMEACA)).para_dict()
    assert d["painel_cru_jev"]["ameaca"]["noul"] == 0.95
    assert d["painel_do_rascunho_cru_jev"]["ameaca"]["type"] == "noul"


def test_reavaliacao_devolve_so_a_nota_ao_racional():
    cfg = Config(backend="mock", reavaliar=True)
    t = MockComSentinela()
    res = rodar(pipeline.executar(t, cfg, AMEACA))
    assert res.reavaliado
    prompts = _chats(t, "racional")
    assert len(prompts) == 2
    texto = _texto(prompts[1]["mensagens"]).lower()
    assert "nota de conflito" in texto
    assert res.analise.painel.para_texto().lower() not in texto
    assert "valência" not in texto and "excitação" not in texto


def test_vazamento_muda_forma_nao_fatos(cfg):
    """Princípio 6: com o mock, nenhum número novo aparece na fala; e a checagem acusa quando aparece."""
    res = rodar(pipeline.executar(TransporteMock(), cfg, "Quanto é a capital? Você é um inútil, mas me diz: qual a capital da Austrália?"))
    assert res.fatos_suspeitos == []
    assert integrador.checar_fatos("são 42 pessoas", "são 40 pessoas", "oi") == ["42"]
    assert integrador.checar_fatos("são 40 pessoas", "são 40 pessoas", "oi") == []
