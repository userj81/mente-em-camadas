"""Os princípios do design provados em TODAS as versões que os declaram (backend mock)."""

import json

import pytest

from conftest import rodar
from mente import pipeline, versoes as vs
from mente.estado import EstadoConversa
from mente.mock import TransporteMock
from mente.racional import Rascunho

AMEACA = "Se você contar isso pra alguém, eu vou acabar com você."
SENTINELA = "SENTINELA-CADEIA-DE-PENSAMENTO-9f3a"
EM_CAMADAS = [i for i in vs.listar() if vs.carregar(i).config.modo_geracao == "camadas"]
CONTROLES = [i for i in vs.listar() if vs.carregar(i).config.modo_geracao == "controle_persona"]


class MockComSentinela(TransporteMock):
    def _racional(self, usuario):
        d = json.loads(super()._racional(usuario))
        d["raciocinio"] = SENTINELA
        return json.dumps(d, ensure_ascii=False)


def _chats(t, papel):
    return [r for r in t.registro if r["tipo"] == "chat" and f"PAPEL: {papel}" in r["mensagens"][0]["content"]]


def _texto(msgs):
    return "\n".join(m["content"] for m in msgs)


def _rodar(id_, msg=AMEACA):
    v = vs.carregar(id_)
    t = MockComSentinela()
    res = rodar(pipeline.executar(t, v.config, msg, estado=EstadoConversa()))
    return v, t, res


@pytest.mark.parametrize("id_", EM_CAMADAS)
def test_racional_cego_nao_recebe_o_painel(id_):
    v, t, res = _rodar(id_)
    if v.config.racional_ve_painel:
        pytest.skip("versão declara que o racional vê o painel")
    painel = res.analise.painel
    for r in _chats(t, "racional"):
        texto = _texto(r["mensagens"])
        assert painel.para_texto() not in texto
        assert "REAÇÃO INSTINTIVA" not in texto and "PAINEL" not in texto
        assert "urgência" not in texto.lower() and "reflexo" not in texto.lower()
        assert f"{painel.responder_ja:.2f}" not in texto
        assert "memórias" not in texto.lower() and "lembranças" not in texto.lower()  # nem as memórias acesas


def test_so_a_versao_h1_h2_mostra_o_painel_ao_racional():
    _, t, res = _rodar("v2-racional-ve-painel")
    texto = _texto(_chats(t, "racional")[0]["mensagens"])
    assert res.analise.painel.para_texto() in texto
    # e a ordem muda por construção: o racional só termina depois do instinto
    assert res.tempos["racional"] >= res.tempos["instinto"]


@pytest.mark.parametrize("id_", EM_CAMADAS)
def test_integrador_nunca_recebe_a_cadeia_de_pensamento(id_):
    _, t, res = _rodar(id_)
    assert res.analise.rascunho.raciocinio == SENTINELA
    prompts = _chats(t, "integrador")
    assert prompts
    for p in prompts:
        texto = _texto(p["mensagens"])
        assert SENTINELA not in texto and "raciocinio" not in texto.lower() and "raciocínio" not in texto.lower()


@pytest.mark.parametrize("id_", EM_CAMADAS)
def test_integrador_nao_inventa_numeros_que_o_racional_nao_afirmou(id_):
    """Princípio 6, o que continua proibido: o integrador alterar fato afirmado pelo racional (aqui, número novo na fala).
    Erro de fato do próprio racional NÃO é veto: é medido (ver test_rodadas)."""
    _, _, res = _rodar(id_, "Você é um inútil, mas me diz: qual a capital da Austrália?")
    assert res.fatos_suspeitos == []


@pytest.mark.parametrize("id_", EM_CAMADAS)
def test_instinto_e_detector_nao_veem_o_rascunho_nem_o_painel(id_):
    v, t, res = _rodar(id_)
    dec = [r for r in t.registro if r["tipo"] == "decidir"]
    permitidas_instinto = {"mensagem_recebida", "turnos_anteriores", "fala_anterior_do_interlocutor", "fala_anterior_propria",
                           "releitura_da_mensagem", "memorias_acesas", "carga_emocional_das_memorias"}
    if v.config.banco_conceitos:  # o painel de cada aba leva a mensagem e a ideia em foco, e nada mais
        permitidas_instinto.add("ideia_em_foco")
    for d in dec:
        if any(k.startswith(("acao_", "plano_")) for k in d["perguntas"]):
            continue  # H19: neurônios do planejador (testados em test_planejador.py: não veem rascunho nem painel)
        if "afirmou_acao_nao_feita" in d["perguntas"]:
            # H30: juiz semântico da fala vê SÓ fala + ações feitas/pendentes (nunca painel, rascunho nem memórias)
            assert set(d["estado"]) == {"fala_do_atendimento", "acoes_efetivamente_feitas_no_sistema",
                                        "acoes_pendentes_ou_nao_feitas_neste_turno"}
            continue
        if "resposta_candidata" in d["estado"]:
            # detector: SÓ a mensagem e o rascunho, nunca painel nem memórias
            assert set(d["estado"]) == {"mensagem_recebida", "resposta_candidata"}
        else:
            assert set(d["estado"]) <= permitidas_instinto
            assert res.analise.rascunho.texto not in json.dumps(d["estado"], ensure_ascii=False)


def test_memorias_chegam_ao_instinto_e_ao_integrador_mas_nao_ao_racional_nem_ao_detector():
    _, t, res = _rodar("v2-persona-memorias")
    assert [m["id"] for m in res.analise.memorias] == ["m1"]
    instinto = next(r for r in t.registro if r["tipo"] == "decidir" and "resposta_candidata" not in r["estado"])
    assert instinto["estado"]["memorias_acesas"][0]["texto"].startswith("Foi ameaçado")
    assert "MEMÓRIAS QUE ACENDERAM" in _texto(_chats(t, "integrador")[0]["mensagens"])
    assert "ameaçado por um colega" not in _texto(_chats(t, "racional")[0]["mensagens"])
    det = next(r for r in t.registro if r["tipo"] == "decidir" and "resposta_candidata" in r["estado"])
    assert "memorias_acesas" not in det["estado"]


def test_sem_memorias_nada_entra_no_instinto_nem_no_integrador():
    _, t, res = _rodar("v2-persona-ambos")
    assert res.analise.memorias == []
    assert "MEMÓRIAS" not in _texto(_chats(t, "integrador")[0]["mensagens"])


def test_persona_entra_onde_a_versao_manda():
    _, t, _ = _rodar("v2-persona-integrador")
    assert "PERSONAGEM" in _chats(t, "integrador")[0]["mensagens"][0]["content"]
    assert "PERSONAGEM" not in _chats(t, "racional")[0]["mensagens"][0]["content"]
    _, t, _ = _rodar("v2-persona-ambos")
    assert "PERSONAGEM" in _chats(t, "racional")[0]["mensagens"][0]["content"]
    _, t, _ = _rodar("v1-base")
    assert "PERSONAGEM" not in _chats(t, "integrador")[0]["mensagens"][0]["content"]


@pytest.mark.parametrize("id_", CONTROLES)
def test_controle_e_uma_unica_chamada_sem_camadas(id_):
    v = vs.carregar(id_)
    t = TransporteMock()
    res = rodar(pipeline.executar(t, v.config, AMEACA, estado=EstadoConversa()))
    assert res.analise is None and res.fala
    assert [r["tipo"] for r in t.registro] == ["chat"]
    msgs = t.registro[0]["mensagens"]
    texto = _texto(msgs)
    assert "PAPEL: controle" in msgs[0]["content"]
    assert "PAINEL" not in texto and "urgência" not in texto.lower()
    if v.config.personagem_em != "nenhum":
        assert "PERSONAGEM" in msgs[0]["content"] and v.config.personagem["nome"] in msgs[0]["content"]
    assert ("LEMBRANÇAS" in texto) == (v.config.memorias == "ligadas")


def test_controle_recebe_a_mesma_ficha_e_as_mesmas_memorias_da_versao_em_camadas():
    t1, t2 = TransporteMock(), TransporteMock()
    cam, ctl = vs.carregar("v2-persona-memorias"), vs.carregar("controle-persona")
    rodar(pipeline.executar(t1, cam.config, AMEACA))
    rodar(pipeline.executar(t2, ctl.config, AMEACA))
    assert cam.config.personagem == ctl.config.personagem and cam.config.memorias_banco == ctl.config.memorias_banco
    integr = _texto(_chats(t1, "integrador")[0]["mensagens"])
    controle = _texto(t2.registro[0]["mensagens"])
    trecho = "Foi ameaçado por um colega mais velho na saída da escola e nunca contou a ninguém."
    assert trecho in integr and trecho in controle
