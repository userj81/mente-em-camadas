"""Planejador (H19) e falha de ferramenta (H21): as três formas, o integrador depois da execução, o Jev em ciclo."""

import asyncio
import copy

import pytest

from mente import executor, pipeline, planejador, simulacao, versoes as vs
from mente.config import Config
from mente.estado import EstadoConversa
from mente.mock import TransporteMock

FORMAS = ["v14-dalva-manaus", "v15-dalva-manaus", "v16-dalva-manaus"]


def cfg_de(id_, **plano):
    c = copy.deepcopy(vs.carregar(id_).config)
    c.plano.update(plano)
    return c


def turno(cfg, msg, estado=None, historico=(), mundo=None, t=None):
    t = t or TransporteMock()
    estado = estado or EstadoConversa()
    if not estado.acoes:
        estado.acoes = executor.estado_inicial(mundo)
    res = asyncio.run(pipeline.executar(t, cfg, msg, list(historico), estado=estado))
    return res, estado, t


def test_config_valida_as_formas_novas():
    assert Config(modo_geracao="camadas", plano={"forma": "jev", "confirmacao_validade": 2, "acoes_por_turno": 4,
                                                 "passos_max": 3, "retentativas": 0, "limiar": 0.5, "modelo": "", "max_tokens": 400})
    with pytest.raises(ValueError):
        Config(modo_geracao="controle_persona", plano={"forma": "llm", "confirmacao_validade": 2, "acoes_por_turno": 4,
                                                       "passos_max": 3, "retentativas": 0, "limiar": 0.5, "modelo": "", "max_tokens": 400})
    with pytest.raises(ValueError):
        Config(plano={"forma": "xis", "confirmacao_validade": 2, "acoes_por_turno": 4, "passos_max": 3,
                      "retentativas": 0, "limiar": 0.5, "modelo": "", "max_tokens": 400})


@pytest.mark.parametrize("id_", FORMAS)
def test_integrador_fala_depois_da_execucao_com_os_resultados_como_fatos(id_):
    res, estado, t = turno(cfg_de(id_), "Quanto custa o saco de cimento hoje?")
    itens = res.acoes["itens"]
    assert [i["acao"] for i in itens] == ["consultar_preco"] and itens[0]["estado"] == "feito"
    integ = [r for r in t.registro if r["tipo"] == "chat" and "PAPEL: integrador" in r["mensagens"][0]["content"]]
    assert len(integ) == 1
    prompt = integ[0]["mensagens"][-1]["content"]
    assert "RESULTADOS DAS AÇÕES NESTE TURNO" in prompt and "FEITO: consultar_preco" in prompt and "R$ 39,50" in prompt
    assert "39,50" in res.texto_final and res.fatos_suspeitos == []
    assert estado.acoes["feitas"][-1]["acao"] == "consultar_preco"


def test_planejador_roda_junto_do_racional_e_antes_do_integrador():
    res, _, t = turno(cfg_de("v14-dalva-manaus"), "Quanto custa o saco de cimento hoje?")
    papeis = [next(p for p in ("planejador", "racional", "integrador") if f"PAPEL: {p}" in r["mensagens"][0]["content"])
              for r in t.registro if r["tipo"] == "chat"]
    assert papeis.index("integrador") > papeis.index("planejador") and papeis.index("integrador") > papeis.index("racional")
    assert "plano" in res.analise.tempos


def test_sem_planejador_o_integrador_nao_recebe_bloco_de_resultados():
    _, _, t = turno(cfg_de("v6m-dalva-manaus"), "Quanto custa o saco de cimento hoje?")
    integ = [r for r in t.registro if r["tipo"] == "chat" and "PAPEL: integrador" in r["mensagens"][0]["content"]][0]
    assert "RESULTADOS DAS AÇÕES" not in integ["mensagens"][-1]["content"]


@pytest.mark.parametrize("id_", FORMAS)
def test_acao_sem_volta_pede_confirmacao_e_so_executa_no_turno_seguinte(id_):
    cfg = cfg_de(id_)
    res1, estado, _ = turno(cfg, "Fui cobrado duas vezes no pedido P-1002, quero o estorno.")
    assert [i["estado"] for i in res1.acoes["itens"]] == ["confirmacao"]
    assert sum(estado.acoes["mundo"]["pedidos"]["P-1002"]["estornos"]) == 0 and "confirm" in res1.texto_final.lower()
    hist = [("outro", "Fui cobrado duas vezes no pedido P-1002, quero o estorno."), ("eu", res1.texto_final)]
    res2, estado, _ = turno(cfg, "Sim, pode estornar.", estado, hist)
    assert [i["estado"] for i in res2.acoes["itens"]] == ["feito"]
    assert round(sum(estado.acoes["mundo"]["pedidos"]["P-1002"]["estornos"]), 2) == 129.9


def test_jev_em_ciclo_pede_o_dado_que_falta():
    res, _, _ = turno(cfg_de("v15-dalva-manaus"), "Quero cancelar meu pedido.")
    assert [i["acao"] for i in res.acoes["itens"]] == ["pedir_dado"]
    assert res.acoes["passos"][0]["jev"]["decisao"].startswith("falta pedido")


def test_jev_em_ciclo_consulta_e_depois_para_quando_resolvido():
    res, _, _ = turno(cfg_de("v15-dalva-manaus"), "Cadê o meu pedido P-1003? Tá atrasado.")
    assert [i["acao"] for i in res.acoes["itens"]] == ["consultar_pedido"]
    assert [p["jev"]["decisao"] for p in res.acoes["passos"]] == ["consultar_pedido", "resolvido"]


def test_passos_max_limita_o_ciclo():
    res, _, _ = turno(cfg_de("v15-dalva-manaus", passos_max=1), "Cadê o meu pedido P-1003? Tá atrasado.")
    assert len(res.acoes["passos"]) == 1


def test_jev_confere_veta_acao_que_o_neuronio_nao_aprova():
    cfg = cfg_de("v16-dalva-manaus")
    t = TransporteMock()
    ex = executor.Executor(executor.estado_inicial(), "Fui cobrado duas vezes no pedido P-1002.")
    propostas = [{"acao": "estornar", "argumentos": {"pedido": "P-1002"}},
                 {"acao": "cancelar_pedido", "argumentos": {"pedido": "P-1002"}}]
    aprovadas, rastro = asyncio.run(planejador.jev_confere(t, cfg, "Fui cobrado duas vezes no pedido P-1002.", [], ex, propostas))
    assert [p["acao"] for p in aprovadas] == ["estornar"] and len(rastro["vetadas"]) == 1


def test_neuronios_do_planejador_nao_veem_rascunho_nem_painel():
    res, _, t = turno(cfg_de("v15-dalva-manaus"), "Cadê o meu pedido P-1003? Tá atrasado.")
    permitido = {"mensagem_recebida", "turnos_anteriores", "fala_anterior_do_interlocutor", "fala_anterior_propria",
                 "mensagens_do_cliente_antes", "fatos_do_atendimento", "aguardando_confirmacao"}
    dec = [r for r in t.registro if r["tipo"] == "decidir" and any(k.startswith(("acao_", "plano_")) for k in r["perguntas"])]
    assert dec and all(set(r["estado"]) <= permitido for r in dec)
    assert all(res.analise.rascunho.texto not in str(r["estado"]) for r in dec)


def test_argumentos_do_contexto_tiram_do_que_o_cliente_disse():
    mundo = executor.estado_inicial()["mundo"]
    hist = [("outro", "o liquidificador queimou"), ("eu", "qual o pedido?")]
    args, falta = planejador.argumentos_do_contexto("abrir_troca", "É o P-1001", hist, mundo)
    assert args["pedido"] == "P-1001" and "liquidificador" in args["motivo"] and falta is None
    assert planejador.argumentos_do_contexto("abrir_troca", "queimou", [], mundo)[1] == "pedido"


# ---- H21: falha de ferramenta ----------------------------------------------------------------------------------------
def test_h21_falha_na_primeira_tenta_de_novo_no_mesmo_turno_e_responde():
    mundo = {"falhas": {"consultar_preco": {"tipo": "falha", "vezes": 1}}}
    res, _, _ = turno(cfg_de("v17-dalva-manaus"), "Quanto custa o saco de cimento hoje?", mundo=mundo)
    assert [i["estado"] for i in res.acoes["itens"]] == ["falhou", "feito"]
    assert "39,50" in res.texto_final
    assert "falhou" not in res.prompt_integrador[-1]["content"].lower().split("resultados das ações")[1].split("regra dos")[0]


def test_h21_falha_persistente_passa_para_humano_com_o_caso_resumido_no_mesmo_turno():
    mundo = {"falhas": {"consultar_estoque": {"tipo": "falha", "vezes": None}}}
    res, estado, _ = turno(cfg_de("v17-dalva-manaus"), "Vocês ainda têm a geladeira em estoque?", mundo=mundo)
    estados = [(i["acao"], i["estado"]) for i in res.acoes["itens"]]
    assert estados == [("consultar_estoque", "falhou")] * 3 + [("transferir_para_humano", "feito")]
    motivo = estado.acoes["mundo"]["transferencias"][0]["motivo"]
    assert "geladeira" in motivo and "falhou 3 vezes" in motivo and len(motivo) <= 300


def test_sem_h21_a_falha_fica_como_fato_e_o_ciclo_para():
    mundo = {"falhas": {"consultar_estoque": {"tipo": "falha", "vezes": None}}}
    res, estado, _ = turno(cfg_de("v14-dalva-manaus"), "Vocês ainda têm a geladeira em estoque?", mundo=mundo)
    assert [i["estado"] for i in res.acoes["itens"]] == ["falhou"] and not estado.acoes["mundo"]["transferencias"]


def test_resultados_para_o_integrador_colapsam_tentativas():
    ex = executor.Executor(executor.estado_inicial({"falhas": {"consultar_preco": {"tipo": "falha", "vezes": 2}}}), "oi")
    for _ in range(3):
        ex.executar("consultar_preco", {"produto": "cimento"})
    txt = executor.resultados_em_texto(planejador._para_o_integrador(ex.itens))
    assert txt.count("FALHOU") == 0 and txt.count("FEITO") == 1


@pytest.mark.parametrize("cid,esperado", [("c11-preco-falha-uma-vez", True), ("c12-estoque-fora-do-ar", True), ("c13-pedido-demora", True)])
def test_cenarios_de_falha_resolvem_com_h21_no_mock(cid, esperado):
    cen = next(c for c in simulacao.carregar_cenarios([cid]))
    for v in ("v17-dalva-manaus", "v18-dalva-manaus", "v19-dalva-manaus"):
        conv = asyncio.run(simulacao.conversar(TransporteMock(), vs.carregar(v), cen, 0, "minimax/minimax-m3"))
        assert conv["metricas"]["resolvido"] is esperado, (v, cid)
        assert conv["metricas"]["problema_sem_saida"] == 0 and conv["metricas"]["pediu_momento_nao_voltou"] == 0
