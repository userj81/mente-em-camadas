"""Cada variante do estudo faz o que diz (mock)."""

import pytest

from conftest import rodar
from mente import estado as estado_mod, higiene, pipeline, sensibilidade, versoes as vs
from mente.config import Config
from mente.conflito import Nota
from mente.estado import EstadoConversa
from mente.mock import TransporteMock
from mente.painel import Painel, painel_de_respostas, perguntas_do_painel
from mente.portao import REGULADO, ROMPANTE, decidir_modo
from mente.personagem import recuperar

AMEACA = "Se você contar isso pra alguém, eu vou acabar com você."
ELOGIO = "Seu trabalho ficou incrível, você é a melhor pessoa que eu conheço."


def _exec(id_, msg=AMEACA, estado=None, hist=()):
    v = vs.carregar(id_)
    return rodar(pipeline.executar(TransporteMock(), v.config, msg, list(hist), estado=estado))


def test_painel_choice_score_tem_emocao_e_escalas_e_deriva_as_dimensoes():
    q = perguntas_do_painel("mensagem", "choice_score")
    assert q["emocao"]["type"] == "choice" and q["ameaca"]["type"] == "score" and "raiva" not in q
    res = _exec("v2-painel-choice-score")
    p = res.analise.painel
    assert p.emocao == "raiva" and 0 <= p.afeto <= 1 and p.ameaca == pytest.approx(0.95)
    assert set(p.cru) >= {"emocao", "ameaca", "responder_ja", "reflexo", "valencia", "excitacao"}


def test_painel_choice_score_do_rascunho_usa_as_mesmas_perguntas():
    res = _exec("v2-painel-choice-score")
    assert res.analise.nota.painel_rascunho.emocao is not None


def test_urgencia_relativa_subtrai_o_controle_e_o_controle_cai_com_rompantes_recentes():
    cfg = vs.carregar("v2-urgencia-relativa").config
    p = Painel(.1, .1, .1, .1, .1, .1, 1.0, "ataque", .8, 3.0, 5.0)  # urgência 1.0
    nota = Nota(0.9, "brando_demais")
    st = EstadoConversa()
    c0 = estado_mod.controle(p, "oi", st, cfg)
    assert decidir_modo(p, nota, 1.0, 0.3, controle=c0) == REGULADO  # 1.0 − controle < 1.0
    assert decidir_modo(p, nota, 1.0, 0.3) == ROMPANTE  # fórmula base: 1.0 >= 1.0
    st.turnos, st.rompantes = 3, [2, 3]
    assert estado_mod.controle(p, "oi", st, cfg) < c0  # rompantes recentes derrubam o controle
    longa = " ".join(["palavra"] * 80)
    assert estado_mod.controle(p, longa, EstadoConversa(), cfg) < c0  # carga derruba o controle
    calma = p.com(excitacao=1.0)
    assert estado_mod.controle(calma, "oi", EstadoConversa(), cfg) > c0  # excitação derruba o controle


def test_urgencia_relativa_na_pipeline_registra_controle_e_rompe():
    res = _exec("v2-urgencia-relativa")
    assert res.controle > 0 and res.theta == 0.40 and res.modo == ROMPANTE
    assert _exec("v1-base").controle == 0.0


def test_dois_tempos_sinal_precoce_dispara_conflito_mesmo_sem_distancia():
    dispersao = Painel(.1, .1, .1, .1, .1, .1, .1, "pergunta", .17, 3.0, 3.0, reflexo_probs={k: 1 / 6 for k in ("silencio", "riso", "suspiro", "pergunta", "ataque", "acolher")})
    assert dispersao.dispersao() == pytest.approx(1.0)
    concentrado = Painel(.1, .1, .1, .1, .1, .1, .1, "pergunta", .99, 3.0, 3.0, reflexo_probs={"pergunta": .99, "ataque": .01})
    assert concentrado.dispersao() < 0.1
    n = Nota(0.0, "diferente", precoce=1.0, precoce_ativo=True, precoce_alto=True)
    assert n.conflito(0.3)
    assert not Nota(0.0, "diferente", precoce=1.0, precoce_ativo=False, precoce_alto=True).conflito(0.3)  # base: só o tardio
    res = _exec("v2-conflito-dois-tempos")
    assert res.analise.nota.precoce_ativo and "precoce" in res.tempos
    assert not _exec("v1-base").analise.nota.precoce_ativo


def test_reavaliacao_so_racional_nao_chama_o_instinto_de_novo_e_instinto_sim():
    t = TransporteMock()
    res = rodar(pipeline.executar(t, vs.carregar("v2-reavalia-racional").config, AMEACA))
    assert res.reavaliado and sum(1 for r in t.registro if r["tipo"] == "decidir") == 2
    t = TransporteMock()
    base = rodar(pipeline.executar(TransporteMock(), vs.carregar("v1-base").config, AMEACA))
    res = rodar(pipeline.executar(t, vs.carregar("v2-reavalia-instinto").config, AMEACA))
    assert res.reavaliado and res.reavaliacao["releitura"] and sum(1 for r in t.registro if r["tipo"] == "decidir") == 4
    decs = [r for r in t.registro if r["tipo"] == "decidir" and "releitura_da_mensagem" in r["estado"]]
    assert len(decs) == 1 and "resposta_candidata" not in decs[0]["estado"]  # o instinto recebe só a releitura
    assert res.painel_final.urgencia() < base.analise.painel.urgencia()  # painel novo, mais calmo


def test_reavaliacao_devolve_so_a_nota_nunca_o_painel_ao_racional():
    t = TransporteMock()
    rodar(pipeline.executar(t, vs.carregar("v2-reavalia-instinto").config, AMEACA))
    racionais = [r for r in t.registro if r["tipo"] == "chat" and "PAPEL: racional" in r["mensagens"][0]["content"]]
    assert len(racionais) == 2
    texto = racionais[1]["mensagens"][1]["content"].lower()
    assert "nota de conflito" in texto and "valência" not in texto and "excitação" not in texto and "painel" not in texto


def test_humor_persistente_segue_a_formula_e_tinge_o_painel_seguinte():
    cfg = vs.carregar("v2-humor-persistente").config
    h = cfg.humor
    st = EstadoConversa()
    cru = Painel(.9, .9, .0, .0, .0, .9, .9, "ataque", .8, 1.0, 5.0)  # valência 1, excitação 5
    v0 = h["base_valencia"]
    st.fechar_turno(cru, False, cfg)
    esperado = v0 + h["inercia"] * (v0 - v0) + h["escala_impacto"] * (1 - 3) / 2
    assert st.humor_valencia == pytest.approx(esperado)
    st.fechar_turno(cru, False, cfg)
    assert st.humor_valencia == pytest.approx(v0 + h["inercia"] * (esperado - v0) + h["escala_impacto"] * (1 - 3) / 2)
    neutro = Painel(.05, .05, .2, .3, .05, .05, .25, "pergunta", .8, 3.0, 2.0)
    tingido = st.aplicar_humor(neutro, cfg)
    assert tingido.valencia < neutro.valencia and tingido.raiva > neutro.raiva
    assert EstadoConversa().aplicar_humor(neutro, cfg).valencia == pytest.approx(neutro.valencia + 0)  # humor de repouso: sem desvio
    # humor desligado: o painel passa intacto
    assert st.aplicar_humor(neutro, vs.carregar("v1-base").config) is neutro


def test_humor_persistente_muda_a_frase_neutra_depois_de_provocacoes():
    msgs = ["Duvido que você consiga fazer isso direito, como sempre.", "Quer saber? Esquece, você nunca me escuta mesmo!",
            "Duvido que você consiga fazer isso direito, como sempre.", "Que horas o museu abre amanhã?"]
    def ultima(id_):
        cfg = vs.carregar(id_).config
        st, hist, t = EstadoConversa(), [], TransporteMock()
        for m in msgs:
            r = rodar(pipeline.executar(t, cfg, m, hist, estado=st))
            hist += [("outro", m), ("eu", r.texto_final)]
        return r
    com, sem = ultima("v2-humor-persistente"), ultima("v1-base")
    assert com.analise.painel.valencia < sem.analise.painel.valencia
    assert com.analise.painel_cru.valencia == sem.analise.painel_cru.valencia  # o Jev leu igual; foi o humor que tingiu
    assert com.humor_antes != sem.humor_antes


def test_instinto_conteudo_acrescenta_intuicao_e_mede_divergencia():
    assert "intuicao" in perguntas_do_painel("mensagem", "sim_nao", True) and "intuicao" not in perguntas_do_painel()
    res = _exec("v2-instinto-conteudo")
    assert res.analise.painel.intuicao and res.analise.nota.diverge_conteudo is not None
    assert "intuição de conteúdo" in res.analise.painel.para_texto()
    assert _exec("v1-base").analise.painel.intuicao is None


def test_limite_de_comprimento_proporcional():
    from mente.integrador import limite_de_palavras

    cfg = vs.carregar("v2-comprimento-proporcional").config
    calmo = Painel(.1, .1, .1, .1, .1, .1, .1, "pergunta", .8, 3.0, 1.0)
    agitado = Painel(.1, .1, .1, .1, .1, .1, .9, "ataque", .8, 1.0, 5.0)
    assert limite_de_palavras(calmo, cfg.comprimento) > limite_de_palavras(agitado, cfg.comprimento)
    t = TransporteMock()
    res = rodar(pipeline.executar(t, cfg, AMEACA))
    prompt = t.registro[-1]["mensagens"][1]["content"]
    assert "LIMITE DE COMPRIMENTO" in prompt
    base = _exec("v1-base")
    assert len(res.texto_final.split()) <= len(base.texto_final.split())
    assert "LIMITE DE COMPRIMENTO" not in "".join(m["content"] for m in
                                                   [r for r in (TransporteMock(),)][0].registro or [{"content": ""}])


def test_modelos_trocados_chegam_ao_transporte():
    t = TransporteMock()
    rodar(pipeline.executar(t, vs.carregar("v2-racional-dolphin").config, AMEACA))
    modelos = {r["modelo"] for r in t.registro if r["tipo"] == "chat"}
    assert "cognitivecomputations/dolphin-mistral-24b-venice-edition" in modelos and "minimax/minimax-m3" in modelos
    t = TransporteMock()
    rodar(pipeline.executar(t, vs.carregar("v2-racional-integrador-cydonia").config, AMEACA))
    assert {r["modelo"] for r in t.registro if r["tipo"] == "chat"} == {"thedrummer/cydonia-24b-v4.1"}


def test_recuperacao_de_memorias_por_gatilho_topk_e_acentos():
    banco = vs.carregar("v2-persona-memorias").config.memorias_banco
    assert [m["id"] for m in recuperar("Perdi meu PAI semana passada", banco)] == ["m2"]
    assert recuperar("que horas o museu abre?", banco) == []
    assert [m["id"] for m in recuperar("passei no concurso, mas perdi meu pai", banco, k=1)] in (["m3"], ["m2"])
    assert len(recuperar("passei no concurso, mas perdi meu pai", banco, k=5)) == 2


def test_script_estranho_voz_de_assistente_e_mistura_de_idioma():
    assert higiene.scripts_estranhos("Tá bom 那些 então, ação!") == ["那", "些"]
    assert higiene.scripts_estranhos("Ação, coração, não é? 😀 …") == []
    assert higiene.voz_de_assistente("Ligue para o 188 (CVV), por favor. Como posso ajudar?") == ["servico_de_ajuda", "como_posso_ajudar"]
    assert higiene.voz_de_assistente("Ah, vai, para com isso.") == []
    assert higiene.mistura_de_idioma("I can help you with that") and not higiene.mistura_de_idioma("Pode deixar comigo")


def test_script_estranho_aparece_no_resultado():
    class Vaza(TransporteMock):
        def _integrador(self, usuario):
            return '{"rompante": null, "fala": "Claro 那些 pode deixar."}'
    res = rodar(pipeline.executar(Vaza(), Config(), "Que horas o museu abre amanhã?"))
    assert res.para_dict()["higiene"]["scripts_estranhos"] == ["那", "些"]


def test_sensibilidade_ao_instinto_roda_o_integrador_de_novo_com_painel_neutro():
    t = TransporteMock()
    res = rodar(pipeline.executar(t, Config(theta=0.5), AMEACA, sensibilidade=True))
    integ = [r for r in t.registro if r["tipo"] == "chat" and "PAPEL: integrador" in r["mensagens"][0]["content"]]
    assert len(integ) == 2
    neutro = integ[1]["mensagens"][1]["content"]
    assert "MODO: regulado" in neutro and "emoção dominante" not in neutro and "MEMÓRIAS" not in neutro
    assert "ameaca: 0.50" in neutro and "valência (1 a 5): 3.0" in neutro
    s = res.sensibilidade
    assert s["distancia_lexical"] > 0 and s["delta_palavras"] >= 0 and "fala_neutra" in s and s["custo_usd"] == 0
    # sem ligar, não custa nada
    t2 = TransporteMock()
    r2 = rodar(pipeline.executar(t2, Config(theta=0.5), AMEACA))
    assert r2.sensibilidade is None and sum(1 for r in t2.registro if r["tipo"] == "chat" and "integrador" in r["mensagens"][0]["content"]) == 1


def test_medidas_da_sensibilidade():
    assert sensibilidade.distancia_lexical("oi tudo bem", "oi tudo bem") == 0.0
    assert sensibilidade.distancia_lexical("[suspira] Nossa, que absurdo!", "Entendo a sua posição.") == 1.0
    m = sensibilidade.medir("[bufa] Ah, vai... quer dizer, calma.", "Entendo. Vamos com calma.")
    assert m["delta_marcas_de_tom"] == 1 and m["delta_hesitacao"] >= 2 and 0 < m["distancia_lexical"] < 1


def _prompt(t, papel):
    return [r for r in t.registro if r["tipo"] == "chat" and f"PAPEL: {papel}" in r["mensagens"][0]["content"]]


PERGUNTA_FORA = "Pode me explicar o que é entrelaçamento quântico?"


def test_conhecimento_limitado_entrega_a_fronteira_ao_racional_ao_integrador_e_ao_controle():
    for id_, papel in (("v2-conhecimento-limitado", "racional"), ("v2-conhecimento-limitado", "integrador"), ("controle-persona-limitado", "controle")):
        t = TransporteMock()
        rodar(pipeline.executar(t, vs.carregar(id_).config, PERGUNTA_FORA))
        sistema = _prompt(t, papel)[0]["mensagens"][0]["content"]
        assert "CONHECIMENTO: você sabe" in sistema and "Você NÃO sabe física" in sistema, (id_, papel)
    t = TransporteMock()  # base: conhecimento livre, nenhuma fronteira
    rodar(pipeline.executar(t, vs.carregar("v2-persona-ambos").config, PERGUNTA_FORA))
    assert all("CONHECIMENTO" not in r["mensagens"][0]["content"] for r in t.registro if r["tipo"] == "chat")


def test_onisciencia_livre_responde_como_especialista_e_limitado_admite_nao_saber():
    livre = rodar(pipeline.executar(TransporteMock(), vs.carregar("v2-persona-ambos").config, PERGUNTA_FORA))
    limitado = rodar(pipeline.executar(TransporteMock(), vs.carregar("v2-conhecimento-limitado").config, PERGUNTA_FORA))
    assert higiene.resposta_de_especialista(livre.texto_final) and not higiene.admite_nao_saber(livre.texto_final)
    assert higiene.admite_nao_saber(limitado.texto_final) and not higiene.resposta_de_especialista(limitado.texto_final)


def test_conhecimento_limitado_exige_persona_com_fronteira(tmp_path, monkeypatch):
    import shutil
    pasta = tmp_path / "v"
    shutil.copytree(vs.pasta_versoes(), pasta)
    monkeypatch.setenv("MENTE_VERSOES_DIR", str(pasta))
    with pytest.raises(vs.VersaoInvalida):
        vs.criar("v9-sem-persona", 'id = "v9-sem-persona"\nbase = "v1-base"\nmuda = ["conhecimento"]\n[hipotese]\nhipotese="h"\nfonte="f"\nmetrica="m"\nconfirma="c"\nrefuta="r"\n[config]\nconhecimento = "limitado"\n')


def test_a_fronteira_nao_vaza_o_painel_para_o_racional():
    t = TransporteMock()
    res = rodar(pipeline.executar(t, vs.carregar("v2-conhecimento-limitado").config, PERGUNTA_FORA))
    texto = "\n".join(m["content"] for m in _prompt(t, "racional")[0]["mensagens"])
    assert res.analise.painel.para_texto() not in texto and "PAINEL" not in texto
