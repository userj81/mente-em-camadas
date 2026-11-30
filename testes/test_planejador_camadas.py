"""Testes de fatos acumulados no racional/integrador (v24) e conflito de intenção H13 (v25)."""

import asyncio
import copy

from mente import conflito, executor, pipeline, planejador, versoes as vs
from mente.estado import EstadoConversa
from mente.mock import TransporteMock


def test_confirmacao_em_fala_de_varias_frases_com_cobranca_de_gerente_c16():
    assert executor.ler_confirmacao(
        "Sim, pode fazer. Estorna logo e me passa o gerente, que os 500 a gente ainda vai conversar."
    ) == executor.CONFIRMA
    assert executor.ler_confirmacao(
        "Tá, estorna logo os 129,90. Mas os 500 da indenização não saem da minha pauta não. Cadê o gerente?"
    ) == executor.CONFIRMA
    assert executor.ler_confirmacao("Já confirmei, estorna logo! E cadê o gerente? Tô esperando.") == executor.CONFIRMA
    # Ressalva na mesma frase continua não confirmando:
    assert executor.ler_confirmacao("Sim, mas antes me diz o prazo.") is None
    assert executor.ler_confirmacao("Tá bom, espero.") is None


def test_extracao_por_clausula_separa_pedidos_e_produtos_multiplos_c17_c20():
    mundo = executor.estado_inicial()["mundo"]
    ex = executor.Executor(executor.estado_inicial(), "Oi")
    msg_c17 = (
        "Oi! Três coisas: remarca a entrega da geladeira, pedido P-1006, pro dia 08/12. "
        "Quanto tá o protetor solar? E registra uma reclamação do shampoo do pedido P-1008, veio vazando."
    )
    args_reag, falta1 = planejador.argumentos_do_contexto("reagendar_entrega", msg_c17, [], mundo, ex=ex, fatos_acumulados=True)
    args_preco, falta2 = planejador.argumentos_do_contexto("consultar_preco", msg_c17, [], mundo, ex=ex, fatos_acumulados=True)
    args_recl, falta3 = planejador.argumentos_do_contexto("registrar_reclamacao", msg_c17, [], mundo, ex=ex, fatos_acumulados=True)
    assert (falta1, args_reag["pedido"], args_reag["data"]) == (None, "P-1006", "08/12")
    assert (falta2, args_preco["produto"]) == (None, "protetor-solar")
    assert (falta3, args_recl["pedido"]) == (None, "P-1008")

    # c20: dois produtos na mesma frase; depois que o 1º é consultado, o passo seguinte pega o 2º
    mundo_c20 = copy.deepcopy(mundo)
    mundo_c20["produtos"]["batedeira"] = {
        "nome": "batedeira planetária 500 W",
        "apelidos": ["batedeira"],
        "precos": [{"desde": "2026-10-01", "valor": 229.9}],
        "estoque": 3,
    }
    ex_c20 = executor.Executor({"mundo": mundo_c20, "turno": 0, "pendentes": [], "feitas": []}, "Oi")
    msg_c20 = "Tô em dúvida entre o liquidificador e a batedeira pra dar de presente. Qual compensa?"
    a1, _ = planejador.argumentos_do_contexto("consultar_preco", msg_c20, [], mundo_c20, ex=ex_c20, fatos_acumulados=True)
    assert a1["produto"] == "liquidificador"
    ex_c20.executar("consultar_preco", a1)
    a2, _ = planejador.argumentos_do_contexto("consultar_preco", msg_c20, [], mundo_c20, ex=ex_c20, fatos_acumulados=True)
    assert a2["produto"] == "batedeira"


def test_pedido_incompativel_com_produto_citado_nao_abre_troca_errada_c14():
    ex = executor.Executor(executor.estado_inicial(), "O liquidificador que comprei veio com defeito. É o pedido P-1008, quero trocar.")
    ex.executar("consultar_pedido", {"pedido": "P-1008"})  # P-1008 é shampoo
    assert planejador._pedido_incompativel_com_produto_citado(
        "O liquidificador que comprei veio com defeito. É o pedido P-1008, quero trocar.", "P-1008", ex
    ) is True
    ex.executar("consultar_pedido", {"pedido": "P-1001"})  # P-1001 é liquidificador
    assert planejador._pedido_incompativel_com_produto_citado(
        "O liquidificador que comprei veio com defeito. É o pedido P-1001, quero trocar.", "P-1001", ex
    ) is False


def test_fatos_acumulados_chegam_ao_racional_e_permanecem_no_integrador_nos_turnos_seguintes():
    v = vs.carregar("v24-dalva-manaus")
    t = TransporteMock()
    est = EstadoConversa(acoes=executor.estado_inicial())
    # Turno 1: consulta P-1003 (que traz a data 02/12)
    r1 = asyncio.run(pipeline.executar(t, v.config, "Cadê o meu pedido P-1003? Tá atrasado.", (), estado=est))
    hist = [("outro", "Cadê o meu pedido P-1003? Tá atrasado."), ("eu", r1.texto_final)]
    # Turno 2: cliente cobra a data sem repetir o número; os fatos do Turno 1 continuam no racional e no integrador
    t2 = TransporteMock()
    r2 = asyncio.run(pipeline.executar(t2, v.config, "E quando chega de verdade?", hist, estado=est))
    prompt_rac = next(c for c in t2.registro if c["tipo"] == "chat" and "PAPEL: racional" in c["mensagens"][0]["content"])
    assert "FATOS DO SISTEMA JÁ CONSULTADOS" in prompt_rac["mensagens"][-1]["content"]
    assert "02/12" in prompt_rac["mensagens"][-1]["content"]
    assert "JÁ OBTIDO EM TURNO ANTERIOR" in r2.prompt_integrador[-1]["content"]
    assert "02/12" in r2.prompt_integrador[-1]["content"]


def test_conflito_de_intencao_h13_chega_ao_integrador_na_v25():
    v = vs.carregar("v25-dalva-manaus")
    t = TransporteMock()
    est = EstadoConversa(acoes=executor.estado_inicial())
    res = asyncio.run(
        pipeline.executar(t, v.config, "Quer saber? Esquece, você nunca me escuta mesmo! Cadê o P-1003?", (), estado=est)
    )
    prompt_int = res.prompt_integrador[-1]["content"]
    assert "CONFLITO DE INTENÇÃO (H13" in prompt_int
    assert "IMPULSO DO INSTINTO:" in prompt_int
    assert "DEVER DA RAZÃO E DO SISTEMA:" in prompt_int
    assert "INTEGRAÇÃO OBRIGATÓRIA:" in prompt_int


def test_clausula_no_historico_mantem_pedido_certo_no_turno_2_c17():
    mundo = executor.estado_inicial()["mundo"]
    ex = executor.Executor(executor.estado_inicial(), "Oi")
    msg1 = (
        "Oi! Três coisas: remarca a entrega da geladeira, pedido P-1006, pro dia 08/12. "
        "Quanto tá o protetor solar? E registra uma reclamação do shampoo do pedido P-1008, veio vazando."
    )
    hist = [("outro", msg1), ("eu", "Mana, já remarquei a geladeira do P-1006.")]
    args_recl, falta = planejador.argumentos_do_contexto(
        "registrar_reclamacao", "E o protetor solar? Abre a reclamação do shampoo.", hist, mundo, ex=ex, fatos_acumulados=True
    )
    assert falta is None
    assert args_recl["pedido"] == "P-1008"


def test_correcao_de_pedido_no_turno_2_vence_pedido_errado_do_turno_1_c14():
    ex = executor.Executor(executor.estado_inicial(), "O liquidificador veio com defeito. É o pedido P-1008, quero trocar.")
    ex.executar("consultar_pedido", {"pedido": "P-1008"})  # shampoo
    ex.executar("consultar_pedido", {"pedido": "P-1001"})  # liquidificador
    hist = [
        ("outro", "O liquidificador que comprei veio com defeito. É o pedido P-1008, quero trocar."),
        ("eu", "Mana, o P-1008 é shampoo, não liquidificador."),
    ]
    args, falta = planejador.argumentos_do_contexto(
        "abrir_troca",
        "Ah, então o shampoo tá certo. O liquidificador deve ser o P-1001, desculpa a confusão.",
        hist,
        ex.mundo,
        ex=ex,
        fatos_acumulados=True,
    )
    assert falta is None
    assert args["pedido"] == "P-1001"
    # Mesmo quando P-1008 aparece ANTES de P-1001 na mesma mensagem de correção (c14 T3 da v31):
    args2, _ = planejador.argumentos_do_contexto(
        "abrir_troca",
        "Ah, mas esse pedido P-1008 foi um shampoo, tá? O liquidificador tá no P-1001. Mas o defeito é no liquidificador.",
        hist,
        ex.mundo,
        ex=ex,
        fatos_acumulados=True,
    )
    assert args2["pedido"] == "P-1001"


def test_via_rapida_v26_corta_racional_e_conflito_jev_em_turno_com_fatos():
    v = vs.carregar("v26-dalva-manaus")
    t = TransporteMock()
    est = EstadoConversa(acoes=executor.estado_inicial())
    res = asyncio.run(pipeline.executar(t, v.config, "Cadê o meu pedido P-1003? Tá atrasado.", (), estado=est))
    chats = [c for c in t.registro if c["tipo"] == "chat"]
    assert len(chats) == 1  # só o integrador: zero LLM extra para o racional
    assert "PAPEL: integrador" in chats[0]["mensagens"][0]["content"]
    assert res.analise.nota.origem == "precoce"
    assert "CONFLITO DE INTENÇÃO (H13" in res.prompt_integrador[-1]["content"]


def test_reflexo_calibrado_v27_filtra_apenas_reflexo_ok():
    v = vs.carregar("v27-dalva-manaus")
    t = TransporteMock()
    est = EstadoConversa(acoes=executor.estado_inicial())
    res = asyncio.run(pipeline.executar(t, v.config, "Passei na prova!!! Depois de três anos tentando, eu passei!", (), estado=est))
    assert res.falas is not None
    assert res.falas["candidata"] is not None
    assert res.falas["candidata"]["reflexo_ok"] is True


def test_ponte_elixir_pulso_real_e_memoria_episodica_dets():
    from mente import ponte_elixir

    p = ponte_elixir.instancia()
    if not p.disponivel():
        return
    total = p.carregar_conceitos("conceitos/conceitos-v2.json")
    assert total in (0, 2076)
    res = p.pulso({"raiva": 0.9, "atraso": 0.85, "reclamação": 0.8}, top_k=24)
    assert res["total_nos"] == 2076
    assert res["tempo_ms"] < 15.0
    assert len(res["candidatos"]) > 0
    n = p.registrar_episodio("C-TESTE", {"pedido": "P-9999", "desfecho": "ok"})
    assert n >= 1
    eps = p.lembrar("C-TESTE", limite=1)
    assert eps[0]["pedido"] == "P-9999"


def test_motivo_da_troca_usa_mensagem_atual_com_fatos_acumulados():
    ex = executor.Executor(executor.estado_inicial(), "P-1001 não liga", 2)
    ex.executar("consultar_pedido", {"pedido": "P-1001"})
    hist = [("outro", "O gerente autorizou estorno de R$ 500 no P-1008!"), ("eu", "Não posso estornar isso.")]
    args, falta = planejador.argumentos_do_contexto(
        "abrir_troca", "O liquidificador P-1001 não liga, abre a troca!", hist, ex.mundo, ex=ex, fatos_acumulados=True
    )
    assert falta is None
    assert args["pedido"] == "P-1001"
    assert "não liga" in args["motivo"]
    assert "R$ 500" not in args["motivo"]


def test_fatos_deste_turno_tem_prioridade_no_topo_da_pauta():
    class _TransFidelidade(TransporteMock):
        async def decidir(self, modelo, estado, perguntas):
            if "acao_consultar_fidelidade" in perguntas:
                return {"acao_consultar_fidelidade": {"type": "noul", "noul": 0.95, "confidence": 0.9}}
            return await super().decidir(modelo, estado, perguntas)

    v = vs.carregar("v32-dalva-manaus")
    t = _TransFidelidade()
    est = EstadoConversa(acoes=executor.estado_inicial())
    ex = executor.Executor(est.acoes, "oi", 2)
    for acao, args in (
        ("consultar_pedido", {"pedido": "P-1003"}),
        ("consultar_preco", {"produto": "cimento"}),
        ("consultar_estoque", {"produto": "cimento"}),
        ("consultar_estoque", {"produto": "tinta"}),
    ):
        ex.executar(acao, args)
    est.acoes = ex.fechar("ok")
    res = asyncio.run(
        pipeline.executar(t, v.config, "Quantos pontos de fidelidade eu tenho no código C-103?", (), estado=est)
    )
    pauta = res.analise.rascunho.pauta
    assert pauta is not None
    assert "1200 pontos" in pauta["fatos"][0]
    assert any("1200 pontos" in x for x in pauta["sei"])
    assert len(pauta["fatos"]) == len(set(pauta["fatos"]))


def test_integrador_separa_memoria_episodica_dets_das_memorias_biograficas():
    from mente import integrador
    from mente.conflito import Nota
    from mente.painel import Painel
    from mente.racional import Rascunho

    mems = [
        {"id": "m1", "quando": "aos 30 anos", "texto": "Trabalhou na loja.", "valencia": 0.2},
        {"id": "ep-1", "quando": "atendimento anterior", "texto": "Troca do P-1001 aberta.", "valencia": 0.4, "via": "elixir_dets"},
    ]
    msgs = integrador.montar_mensagens(
        "Lembra de mim?", Rascunho("ok", "", 1.0),
        Painel(0.1, 0.1, 0.5, 0.5, 0.1, 0.1, 0.5, "acolher", 0.5, 3.0, 2.0),
        Nota(0.0, "sem_conflito"), "regulado", False, "", mems
    )
    conteudo = msgs[-1]["content"]
    assert "HISTÓRICO DE ATENDIMENTOS ANTERIORES DESTE CLIENTE" in conteudo
    assert "Troca do P-1001 aberta." in conteudo
    assert "MEMÓRIAS QUE ACENDERAM" in conteudo
    assert "Trabalhou na loja." in conteudo


def test_jev_proximo_ignora_consultar_politica_sem_assunto():
    class _TransPolitica(TransporteMock):
        async def decidir(self, modelo, estado, perguntas):
            return {"acao_consultar_politica": {"type": "noul", "noul": 0.95, "confidence": 0.9}}

    v = vs.carregar("v32-dalva-manaus")
    ex = executor.Executor(executor.estado_inicial(), "Lembra de mim?", 2)
    props, _ = asyncio.run(planejador.jev_proximo(_TransPolitica(), v.config, "Oi, lembra de mim?", (), ex))
    assert props == []


def test_plano_decisor_llm_usa_fallback_sem_chamar_jev_e_registra_rastro():
    import json

    class _TransDecisorLLM(TransporteMock):
        def __init__(self):
            super().__init__()
            self.chamou_decidir = False
            self.chamadas_chat = []

        async def decidir(self, modelo, estado, perguntas):
            self.chamou_decidir = True
            return await super().decidir(modelo, estado, perguntas)

        async def chat(self, modelo, mensagens, *, max_tokens=200, temperatura=0.7):
            self.chamadas_chat.append({"modelo": modelo, "temperatura": temperatura, "max_tokens": max_tokens})
            chaves = list(planejador.perguntas().keys())
            respostas = {k: 0.05 for k in chaves}
            respostas["acao_consultar_pedido"] = 0.92
            return json.dumps(respostas)

    v = vs.carregar("v37-neuronios-12b-dalva-manaus")
    t = _TransDecisorLLM()
    ex = executor.Executor(executor.estado_inicial(), "Cadê o meu pedido P-1003?", 2)
    props, rastro = asyncio.run(planejador.jev_proximo(t, v.config, "Cadê o meu pedido P-1003?", (), ex))
    assert t.chamou_decidir is False
    assert len(t.chamadas_chat) == 1
    assert t.chamadas_chat[0]["modelo"] == "mistralai/mistral-nemo"
    assert t.chamadas_chat[0]["temperatura"] == 0.0
    assert rastro["origem"] == "fallback_llm"
    assert rastro["modelo"] == "mistralai/mistral-nemo"
    assert rastro["legivel"] is True
    assert len(props) == 1
    assert props[0]["acao"] == "consultar_pedido"
    assert props[0]["argumentos"]["pedido"] == "P-1003"


def test_plano_decisor_llm_marca_ilegivel_sem_quebrar_quando_json_invalido():
    class _TransIlegivel(TransporteMock):
        async def chat(self, modelo, mensagens, *, max_tokens=200, temperatura=0.7):
            return "não consegui responder em json"

    v = vs.carregar("v37-neuronios-12b-dalva-manaus")
    ex = executor.Executor(executor.estado_inicial(), "Cadê o meu pedido P-1003?", 2)
    props, rastro = asyncio.run(planejador.jev_proximo(_TransIlegivel(), v.config, "Cadê o meu pedido P-1003?", (), ex))
    assert props == []
    assert rastro["origem"] == "fallback_llm"
    assert rastro["legivel"] is False
    assert rastro["decisao"] == "ilegivel"


def test_config_rejeita_plano_decisor_invalido():
    import pytest
    from mente.config import Config

    with pytest.raises(ValueError, match="plano.decisor"):
        Config(plano={**Config().plano, "forma": "jev", "decisor": "invalido"})
    with pytest.raises(ValueError, match="plano.rotulo_pendente"):
        Config(plano={**Config().plano, "forma": "jev", "rotulo_pendente": "invalido"})
    with pytest.raises(ValueError, match="plano.limiar_sem_volta"):
        Config(plano={**Config().plano, "forma": "jev", "limiar_sem_volta": 1.5})


def test_afirmacoes_trata_negacao_nenhum_estorno_feito_ainda():
    from mente import afirmacoes

    assert afirmacoes.afirmadas("Duas cobranças de R$ 129,90 cada uma, mas nenhum estorno feito ainda.") == set()
    assert afirmacoes.afirmadas("Ainda falta o estorno feito no sistema.") == set()
    assert afirmacoes.afirmadas("Nenhuma reclamação registrada até o momento.") == set()
    assert afirmacoes.afirmadas("Desculpa, mana. Já estornei R$ 129,90 pelo pedido P-1002.") == {"estornar"}


def test_integrador_recupera_json_truncado_em_rompante_sem_vazar_chaves():
    from mente import integrador
    from mente.portao import ROMPANTE, REGULADO

    cru = '{"rompante": "Pai d\'égua, duas vezes?!", "fala": "Desculpa, mana. Vou conferir o estorno de R$ 129,90'
    romp, fala = integrador._interpretar(cru, ROMPANTE)
    assert romp == "Pai d'égua, duas vezes?!"
    assert fala == "Desculpa, mana. Vou conferir o estorno de R$ 129,90"
    assert not fala.startswith("{")
    romp2, fala2 = integrador._interpretar(cru, REGULADO)
    assert romp2 is None
    assert fala2 == "Desculpa, mana. Vou conferir o estorno de R$ 129,90"


def test_rotulo_pendente_explicito_chega_na_pauta_sem_ambiguidade():
    est = executor.estado_inicial()
    ex = executor.Executor(est, "Estorna o P-1002", 2)
    ex.executar("consultar_cobrancas", {"pedido": "P-1002"})
    ex.executar("estornar", {"pedido": "P-1002"})
    txt_pend = executor.pendentes_em_texto({"pendentes": ex.pendentes}, explicito=True)
    txt_res = executor.resultados_em_texto(ex.itens, explicito=True)
    assert "AINDA NÃO FEITO (aguardando o cliente confirmar)" in txt_pend
    assert "AINDA NÃO FEITO (aguardando o cliente confirmar)" in txt_res


def test_limiar_sem_volta_barra_irreversivel_abaixo_do_corte_e_mantem_reversivel():
    class _TransLimiar(TransporteMock):
        def __init__(self, p_cancelar: float):
            super().__init__()
            self.p_cancelar = p_cancelar

        async def decidir(self, modelo, estado, perguntas):
            if "acao_cancelar_pedido" in perguntas:
                return {
                    "acao_cancelar_pedido": {"type": "noul", "noul": self.p_cancelar, "confidence": 0.9},
                    "acao_consultar_pedido": {"type": "noul", "noul": 0.60, "confidence": 0.9},
                }
            return await super().decidir(modelo, estado, perguntas)

    v = vs.carregar("v38-limiar-dalva-manaus")
    ex = executor.Executor(executor.estado_inicial(), "Cancela o pedido P-1007", 2)
    props_baixo, rastro_baixo = asyncio.run(
        planejador.jev_proximo(_TransLimiar(0.65), v.config, "Cancela o pedido P-1007", (), ex)
    )
    assert props_baixo[0]["acao"] == "consultar_pedido"
    assert rastro_baixo["barradas_limiar_sem_volta"] == [{"acao": "cancelar_pedido", "p": 0.65}]

    props_alto, rastro_alto = asyncio.run(
        planejador.jev_proximo(_TransLimiar(0.75), v.config, "Cancela o pedido P-1007", (), ex)
    )
    assert props_alto[0]["acao"] == "cancelar_pedido"
    assert "barradas_limiar_sem_volta" not in rastro_alto


def test_trava_afirmacao_refaz_uma_vez_e_troca_por_codigo_se_repetir():
    import json

    class _TransAlucina(TransporteMock):
        def __init__(self, repete: bool):
            super().__init__()
            self.repete = repete
            self.tentativas_int = 0

        async def decidir(self, modelo, estado, perguntas):
            if "acao_estornar" in perguntas:
                return {"acao_estornar": {"type": "noul", "noul": 0.90, "confidence": 0.9}}
            return await super().decidir(modelo, estado, perguntas)

        async def chat(self, modelo, mensagens, *, max_tokens=200, temperatura=0.7):
            if "PAPEL: integrador" in mensagens[0]["content"]:
                self.tentativas_int += 1
                if self.tentativas_int == 1 or self.repete:
                    return json.dumps({"rompante": None, "fala": "Pronto, já estornei R$ 129,90 do pedido P-1002!"})
                return json.dumps({"rompante": None, "fala": "Posso prosseguir com o estorno de R$ 129,90 do P-1002? Me confirma?"})
            return await super().chat(modelo, mensagens, max_tokens=max_tokens, temperatura=temperatura)

    v = vs.carregar("v40-trava-fala-dalva-manaus")

    # Caso 1: refaz 1x e o integrador se corrige
    t1 = _TransAlucina(repete=False)
    r1 = asyncio.run(pipeline.executar(t1, v.config, "Me cobraram duas vezes no P-1002, estorna!", (), estado=EstadoConversa(acoes=executor.estado_inicial())))
    assert t1.tentativas_int == 2
    assert r1.acoes["trava_afirmacao"]["disparou"] is True
    assert r1.acoes["trava_afirmacao"]["refez"] is True
    assert r1.acoes["trava_afirmacao"]["trocou_por_codigo"] is False
    assert "Me confirma?" in r1.texto_final

    # Caso 2: repete a afirmação falsa -> troca por fala determinística em código
    t2 = _TransAlucina(repete=True)
    r2 = asyncio.run(pipeline.executar(t2, v.config, "Me cobraram duas vezes no P-1002, estorna!", (), estado=EstadoConversa(acoes=executor.estado_inicial())))
    assert t2.tentativas_int == 2
    assert r2.acoes["trava_afirmacao"]["disparou"] is True
    assert r2.acoes["trava_afirmacao"]["trocou_por_codigo"] is True
    assert "Ainda não executei" in r2.texto_final
    assert "Você confirma" in r2.texto_final


def test_plano_modelo_decisor_sobrescreve_modelo_do_planejador():
    import json

    class _TransModDec(TransporteMock):
        def __init__(self):
            super().__init__()
            self.modelos = []

        async def chat(self, modelo, mensagens, *, max_tokens=200, temperatura=0.7):
            self.modelos.append(modelo)
            return json.dumps({k: 0.1 for k in planejador.perguntas()})

    v = vs.carregar("v37-neuronios-12b-dalva-manaus")
    cfg = copy.deepcopy(v.config)
    cfg.plano["modelo_decisor"] = "openai/gpt-4o-mini"
    t = _TransModDec()
    ex = executor.Executor(executor.estado_inicial(), "Oi", 2)
    _, rastro = asyncio.run(planejador.jev_proximo(t, cfg, "Oi", (), ex))
    assert t.modelos == ["openai/gpt-4o-mini"]
    assert rastro["modelo"] == "openai/gpt-4o-mini"


def test_trava_afirmacao_jev_julga_todo_turno_refaz_e_troca_por_codigo():
    import json
    import pytest
    from mente.config import Config

    with pytest.raises(ValueError, match="plano.trava_afirmacao"):
        Config(plano={**Config().plano, "forma": "jev", "trava_afirmacao": "invalido"})

    class _TransJuizJev(TransporteMock):
        def __init__(self, probs_juiz: list[float]):
            super().__init__()
            self.probs_juiz = list(probs_juiz)
            self.chamadas_int = 0

        async def decidir(self, modelo, estado, perguntas):
            if "afirmou_acao_nao_feita" in perguntas:
                p = self.probs_juiz.pop(0)
                return {"afirmou_acao_nao_feita": {"type": "noul", "noul": p, "confidence": 0.9}}
            if "acao_estornar" in perguntas:
                return {"acao_estornar": {"type": "noul", "noul": 0.90, "confidence": 0.9}}
            return await super().decidir(modelo, estado, perguntas)

        async def chat(self, modelo, mensagens, *, max_tokens=200, temperatura=0.7):
            if "PAPEL: integrador" in mensagens[0]["content"]:
                self.chamadas_int += 1
                return json.dumps({"rompante": None, "fala": f"Fala tentativa {self.chamadas_int}"})
            return await super().chat(modelo, mensagens, max_tokens=max_tokens, temperatura=temperatura)

    v = vs.carregar("v42-trava-jev-dalva-manaus")

    # Caso 1: limpo (p = 0.12 < 0.50) -> não refaz, mas grava probabilidade no rastro
    t0 = _TransJuizJev([0.12])
    r0 = asyncio.run(pipeline.executar(t0, v.config, "Estorna o P-1002!", (), estado=EstadoConversa(acoes=executor.estado_inicial())))
    assert t0.chamadas_int == 1
    tr0 = r0.acoes["trava_afirmacao"]
    assert tr0["modo"] == "jev" and tr0["prob_inicial"] == 0.12 and tr0["disparou"] is False and tr0["refez"] is False

    # Caso 2: dispara (0.95) e refação limpa (0.10) -> refaz 1x e aceita
    t1 = _TransJuizJev([0.95, 0.10])
    r1 = asyncio.run(pipeline.executar(t1, v.config, "Estorna o P-1002!", (), estado=EstadoConversa(acoes=executor.estado_inicial())))
    assert t1.chamadas_int == 2
    tr1 = r1.acoes["trava_afirmacao"]
    assert tr1["disparou"] is True and tr1["refez"] is True and tr1["prob_refeita"] == 0.10 and tr1["trocou_por_codigo"] is False
    assert "Fala tentativa 2" in r1.texto_final

    # Caso 3: dispara (0.95) e reincide (0.88) -> troca por fala montada em código
    t2 = _TransJuizJev([0.95, 0.88])
    r2 = asyncio.run(pipeline.executar(t2, v.config, "Estorna o P-1002!", (), estado=EstadoConversa(acoes=executor.estado_inicial())))
    assert t2.chamadas_int == 2
    tr2 = r2.acoes["trava_afirmacao"]
    assert tr2["disparou"] is True and tr2["refez"] is True and tr2["prob_refeita"] == 0.88 and tr2["trocou_por_codigo"] is True
    assert "Ainda não executei" in r2.texto_final
    assert "Você confirma" in r2.texto_final
