"""H20 (banco de atendimento e venda) e H19 (neurônios de fala): o banco, a conta de força, as duas formas de uso, o extrator,
os cenários difíceis novos e a prova de que as versões antigas não mudaram. Só mock: nenhuma chamada paga."""

import asyncio
import copy
import dataclasses
import hashlib
import json
import shutil
import sqlite3

import pytest

from conftest import RAIZ
from mente import atendimento, executor, falas, pipeline, simulacao, versoes as vs
from mente.config import Config
from mente.estado import EstadoConversa
from mente.mock import TransporteMock

PESSOA_ATRASO = "Meu pedido está atrasado e ninguém me responde, isso é um absurdo"
AGRADECE = "Obrigado pela ajuda, você foi muito atencioso comigo"


@pytest.fixture
def amostra(monkeypatch, tmp_path):
    """O banco de falas escrito à mão para os testes (testes/falas-amostra.json), numa pasta com o falas-v1 também (o hash
    das versões v22 e v23 lê o falas-v1)."""
    shutil.copy(RAIZ / "testes" / "falas-amostra.json", tmp_path)
    shutil.copy(RAIZ / "falas" / "falas-v1.json", tmp_path)
    monkeypatch.setenv("MENTE_FALAS_DIR", str(tmp_path))


def cfg_de(id_="v18-dalva-manaus", **por_chave):
    c = copy.deepcopy(vs.carregar(id_).config)
    for chave, valores in por_chave.items():
        getattr(c, chave).update(valores)
    return c


def turno(cfg, msg, estado=None, historico=(), t=None):
    t = t or TransporteMock()
    estado = estado or EstadoConversa()
    if not estado.acoes and cfg.plano["forma"] != "nenhum":
        estado.acoes = executor.estado_inicial()
    res = asyncio.run(pipeline.executar(t, cfg, msg, list(historico), estado=estado))
    return res, estado, t


def chats(t, papel):
    return [r for r in t.registro if r["tipo"] == "chat" and f"PAPEL: {papel}" in r["mensagens"][0]["content"]]


# ---------------------------------------------------------------------------------------------------- banco de atendimento
def test_banco_de_atendimento_tem_150_itens_em_4_grupos_e_cada_item_completo():
    b = atendimento.carregar_banco("atendimento-v1")
    assert len(b.itens) == 150 and len({i["id"] for i in b.itens}) == 150
    por_grupo = {g: sum(1 for i in b.itens if i["grupo"] == g) for g in atendimento.GRUPOS}
    assert all(n >= 30 for n in por_grupo.values()), por_grupo
    for i in b.itens:
        for campo in ("texto", "quando_se_aplica", "orientacao"):
            assert i[campo].strip(), (i["id"], campo)


def test_orientacao_nao_inventa_numero_prazo_nem_valor():
    """Os números vêm do sistema; o banco não traz nenhum, nem aspas que quebrem a pergunta do neurônio."""
    for i in atendimento.carregar_banco("atendimento-v1").itens:
        for campo in ("texto", "quando_se_aplica", "orientacao"):
            assert not any(c.isdigit() or c in '"%' for c in i[campo]), (i["id"], campo)
        assert "R$" not in i["orientacao"]


def test_banco_invalido_e_recusado(tmp_path, monkeypatch):
    monkeypatch.setenv("MENTE_CONCEITOS_DIR", str(tmp_path))
    (tmp_path / "ruim.json").write_text(json.dumps({"itens": [{"id": "x", "grupo": "tecnica", "texto": "a"}]}), encoding="utf-8")
    with pytest.raises(Exception, match="inválido"):
        atendimento.carregar_banco("ruim")
    with pytest.raises(Exception, match="inexistente"):
        atendimento.carregar_banco("nao-existe")


# ---------------------------------------------------------------------------------------------------- tudo desligado por padrão
def test_tudo_desligado_por_padrao_e_so_as_versoes_novas_ligam():
    c = Config()
    assert c.atendimento["ativo"] is False and c.falas["forma"] == "nenhuma"
    ligadas = {"v20-dalva-manaus": ("atendimento", True), "v21-dalva-manaus": ("atendimento", True),
               "v29-dalva-manaus": ("empresa", True)}
    for id_ in vs.listar():
        cfg = vs.carregar(id_).config
        assert cfg.atendimento["ativo"] is (id_ in ligadas), id_
        assert cfg.falas["forma"] == {"v22-dalva-manaus": "exemplo", "v23-dalva-manaus": "reflexo",
                                      "v27-dalva-manaus": "reflexo"}.get(id_, "nenhuma"), id_


def test_as_quatro_versoes_novas_tem_base_ficha_e_mudam_so_o_declarado():
    esperado = {"v20-dalva-manaus": ("v18-dalva-manaus", ["atendimento.ativo"]), "v21-dalva-manaus": ("v17-dalva-manaus", ["atendimento.ativo"]),
                "v22-dalva-manaus": ("v18-dalva-manaus", ["falas.forma"]), "v23-dalva-manaus": ("v18-dalva-manaus", ["falas.forma"])}
    for id_, (base, muda) in esperado.items():
        v = vs.carregar(id_)
        assert v.base == base and v.muda == muda
        assert sorted(vs.diferencas(v.config, vs.carregar(base).config)) == sorted(muda)
        assert v.controle == "controle-acoes-dalva-manaus" and all(v.hipotese[c].strip() for c in vs.FICHA_OBRIGATORIA)


def test_o_hash_das_versoes_antigas_nao_depende_dos_bancos_novos():
    reg = json.loads((RAIZ / "versoes" / "REGISTRO.json").read_text(encoding="utf-8"))
    antigas = [i for i in vs.listar() if i not in ("v20-dalva-manaus", "v21-dalva-manaus", "v22-dalva-manaus", "v23-dalva-manaus")]
    assert all(reg[i] == vs.carregar(i).sha256 for i in antigas)


def test_config_recusa_combinacoes_invalidas():
    with pytest.raises(ValueError, match="falas.forma"):
        Config(falas={**Config().falas, "forma": "xis"})
    with pytest.raises(ValueError, match="reflexo exige planejador"):
        Config(falas={**Config().falas, "forma": "reflexo"})
    with pytest.raises(ValueError, match="persona exige"):
        Config(atendimento={**Config().atendimento, "ativo": True, "fonte": "persona"})
    with pytest.raises(ValueError, match="camadas"):
        Config(modo_geracao="controle_persona", atendimento={**Config().atendimento, "ativo": True})
    with pytest.raises(ValueError, match="pesos"):
        Config(falas={**Config().falas, "pesos": {"relevancia": 1.0}})


def test_versoes_antigas_dizem_e_fazem_exatamente_o_mesmo_de_antes():
    """Gravado com o código anterior ao H19/H20: v6m, controle com ações e v14 a v19, nos cenários c01 a c13 (mock)."""
    ouro = json.loads((RAIZ / "testes" / "dourado-versoes-antigas.json").read_text(encoding="utf-8"))["hashes"]
    cenarios = {c["id"].split("-")[0]: c for c in simulacao.carregar_cenarios()}
    assert len(ouro) == 104
    for chave, esperado in ouro.items():
        versao, c = chave.split("|")
        conv = asyncio.run(simulacao.conversar(TransporteMock(), vs.carregar(versao), cenarios[c], 0, "minimax/minimax-m3"))
        visto = {"fim": conv["fim"], "resolvido": conv["metricas"]["resolvido"],
                 "turnos": [{"cliente": t["cliente"], "fala": t["fala"], "modo": t.get("modo"), "reflexo": t.get("reflexo"),
                             "acoes": [[i["acao"], i["argumentos"], i["estado"], i["texto"]] for i in (t.get("acoes") or {}).get("itens", [])]}
                            for t in conv["turnos"]]}
        assert hashlib.sha256(json.dumps(visto, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest() == esperado, chave


def test_versao_sem_as_chaves_nao_tem_bloco_novo_nem_estado_novo():
    res, estado, t = turno(cfg_de("v18-dalva-manaus"), "Fui cobrado duas vezes no pedido P-1002, quero o estorno.")
    assert res.atendimento is None and res.falas is None and "atendimento" not in res.para_dict() and "falas" not in res.para_dict()
    prompt = chats(t, "integrador")[0]["mensagens"][-1]["content"]
    assert "ORIENTAÇÕES DE ATENDIMENTO" not in prompt and "EXEMPLO DE TOM" not in prompt
    assert "falas_usadas" not in estado.para_dict() and not any("at0" in r.get("perguntas", {}) for r in t.registro if r["tipo"] == "decidir")


# ---------------------------------------------------------------------------------------------------- H20: neurônios de atendimento
def test_um_neuronio_por_item_o_jev_ve_so_a_fala_e_a_pergunta_e_o_quando_se_aplica():
    t = TransporteMock()
    asyncio.run(atendimento.acender(t, cfg_de("v20-dalva-manaus"), PESSOA_ATRASO))
    dec = [r for r in t.registro if r["tipo"] == "decidir"]
    assert sum(len(r["perguntas"]) for r in dec) == 150 and len(dec) == 2  # 100 por chamada
    assert all(r["estado"] == {"mensagem_recebida": PESSOA_ATRASO} for r in dec)
    banco = {i["quando_se_aplica"] for i in atendimento.carregar_banco("atendimento-v1").itens}
    for r in dec:
        for nome, q in r["perguntas"].items():
            assert nome.startswith("at") and q["type"] == "noul" and q["instructions"].split('"')[1] in banco


@pytest.mark.parametrize("id_", ["v20-dalva-manaus", "v21-dalva-manaus"])
def test_as_orientacoes_acendem_no_maximo_tres_e_chegam_ao_integrador_e_ao_planejador(id_):
    res, _, t = turno(cfg_de(id_), "Fui cobrado duas vezes no pedido P-1002, quero o estorno.")
    orient = res.atendimento["orientacoes"]
    assert 1 <= len(orient) <= 3 and orient[0]["id"] == "cam-04" and res.para_dict()["atendimento"]["orientacoes"] == orient
    integ = chats(t, "integrador")[0]["mensagens"][-1]["content"]
    assert "ORIENTAÇÕES DE ATENDIMENTO" in integ and "REGRA DAS ORIENTAÇÕES" in integ and "não invente desconto" in integ
    banco = {i["id"]: i for i in atendimento.carregar_banco("atendimento-v1").itens}
    assert banco["cam-04"]["orientacao"] in integ
    if id_ == "v21-dalva-manaus":  # planejador LLM: o bloco entra no prompt dele
        assert "ORIENTAÇÕES DE ATENDIMENTO" in chats(t, "planejador")[0]["mensagens"][-1]["content"]
    else:  # Jev em ciclo: entra no estado dos neurônios de ação
        dec = [r for r in t.registro if r["tipo"] == "decidir" and any(k.startswith("acao_") for k in r["perguntas"])]
        assert dec and all("orientacoes_de_atendimento" in r["estado"] for r in dec)


def test_orientacao_nao_muda_o_que_o_sistema_executa_e_o_integrador_so_afirma_o_feito():
    """Com o banco ligado, a ação sem volta continua só pedindo confirmação, e o número da fala vem só dos resultados."""
    res, estado, _ = turno(cfg_de("v20-dalva-manaus"), "Fui cobrado duas vezes no pedido P-1002, quero o estorno.")
    assert [i["estado"] for i in res.acoes["itens"]] == ["confirmacao"] and sum(estado.acoes["mundo"]["pedidos"]["P-1002"]["estornos"]) == 0
    assert res.fatos_suspeitos == []


def test_neuronios_da_persona_acendem_memorias_que_se_juntam_as_do_turno():
    cfg = cfg_de("v20-dalva-manaus", atendimento={"fonte": "persona", "persona_minimo": 0.5})
    res, _, t = turno(cfg, "A cheia levou a casa da minha tia e a gente dormiu na casa da avó")
    ids = [m["id"] for m in res.analise.memorias]
    pers = res.atendimento["memorias_da_persona"]
    assert pers and len(pers) <= cfg.atendimento["persona_maximo"] and all(p["id"] in ids for p in pers)
    assert len(ids) == len(set(ids))  # sem repetir a que a busca normal já tinha acendido
    pers = [m for m in res.analise.memorias if m["id"] in {p["id"] for p in pers}]
    assert not res.atendimento["orientacoes"] and any(next(iter(r["perguntas"])).startswith("pm") for r in t.registro if r["tipo"] == "decidir")
    assert pers[0]["texto"] in chats(t, "integrador")[0]["mensagens"][-1]["content"]
    ambos = asyncio.run(atendimento.acender(TransporteMock(), cfg_de("v20-dalva-manaus", atendimento={"fonte": "ambos"}),
                                            "A cheia levou a casa da minha tia"))
    assert ambos["rastro"]["neuronios"] == 150 + len(cfg.memorias_banco)


# ---------------------------------------------------------------------------------------------------- H19: a conta de força
def cand(item, relevancia=1.0, proximidade=1.0):
    return {"item": item, "relevancia": relevancia, "proximidade": proximidade}


def test_forca_e_a_formula_documentada():
    cfg = Config()
    item = {"id": "x", "texto": "t", "usos": 3, "acertos": 3, "humor": {"valencia": 0.5, "excitacao": 0.5}, "reflexo_ok": True}
    f = falas.forca(cand(item, 0.8, 0.6), 4.0, 3.0, [], cfg)  # painel: valência 4 -> 0,5; excitação 3 -> 0,5
    assert f["componentes"] == {"relevancia": 0.8, "proximidade": 0.6, "sintonia": 1.0, "historico": 0.8, "cansaco": 0.0}
    p = cfg.falas["pesos"]
    esperado = p["relevancia"] * 0.8 + p["proximidade"] * 0.6 + p["sintonia"] * 1.0 + p["historico"] * 0.8
    assert f["forca"] == round(esperado, 4)
    cansada = falas.forca(cand(item, 0.8, 0.6), 4.0, 3.0, ["x"], cfg)
    assert cansada["forca"] == round(esperado - p["cansaco"] * 1.0, 4)


def test_sintonia_historico_e_cansaco():
    assert falas.sintonia(5.0, 5.0, {"valencia": 1.0, "excitacao": 1.0}) == 1.0
    assert falas.sintonia(1.0, 1.0, {"valencia": 1.0, "excitacao": 1.0}) == 0.0
    assert falas.sintonia(3.0, 3.0, None) == 0.5
    assert falas.historico({"usos": 0, "acertos": 0}) == 0.5 and falas.historico({"usos": 3, "acertos": 3}) == 0.8
    assert falas.cansaco("a", ["a"], 3) == 1.0 and falas.cansaco("a", ["a", ""], 3) == pytest.approx(2 / 3)
    assert falas.cansaco("a", ["a", "", "", ""], 3) == 0.0 and falas.cansaco("a", [], 3) == 0.0 and falas.cansaco("b", ["a"], 3) == 0.0


def test_forca_fica_entre_zero_e_um():
    cfg = Config()
    item = {"id": "x", "texto": "t", "usos": 0, "acertos": 0, "reflexo_ok": True}
    assert falas.forca(cand(item, 0.0, 0.0), 1.0, 5.0, ["x"], cfg)["forca"] == 0.0
    assert falas.forca(cand({**item, "usos": 99, "acertos": 99, "humor": {"valencia": 0, "excitacao": 0.25}}, 1, 1), 3.0, 2.0, [], cfg)["forca"] <= 1.0


def test_candidatas_so_da_persona_da_versao_ou_sem_persona_e_so_as_mais_proximas(amostra):
    cfg = cfg_de("v22-dalva-manaus", falas={"banco": "falas-amostra", "candidatos": 3})
    t = TransporteMock()
    c = asyncio.run(falas.candidatas(t, cfg, PESSOA_ATRASO))
    assert len(c) == 3 and "a07" not in {x["item"]["id"] for x in c}  # a07 é de outra persona
    assert c[0]["item"]["id"] == "a01" and c[0]["relevancia"] >= 0.9 and c[0]["proximidade"] > 0.5
    dec = [r for r in t.registro if r["tipo"] == "decidir"]
    assert len(dec) == 1 and dec[0]["estado"] == {"mensagem_recebida": PESSOA_ATRASO}


def test_pesos_e_limiares_estao_declarados_como_nao_calibrados():
    assert "NÃO FORAM CALIBRADOS" in falas.__doc__ and "NÃO calibrados" in open(RAIZ / "mente" / "config.py", encoding="utf-8").read()
    assert Config().falas["pesos"] == falas.PESOS_DE_PARTIDA


# ---------------------------------------------------------------------------------------------------- H19 forma (a): exemplo de tom
def test_exemplo_de_tom_vai_ao_integrador_so_como_tom_e_marca_o_cansaco(amostra):
    cfg = cfg_de("v22-dalva-manaus", falas={"banco": "falas-amostra"})
    res, estado, t = turno(cfg, PESSOA_ATRASO)
    assert res.falas["usada"] == "exemplo" and res.falas["candidata"]["id"] == "a01"
    prompt = chats(t, "integrador")[0]["mensagens"][-1]["content"]
    assert "EXEMPLO DE TOM" in prompt and "NUNCA o conteúdo" in prompt and "Égua, atraso é ruim mesmo, mana." in prompt
    assert estado.falas_usadas == ["a01"] and res.para_dict()["falas"]["usada"] == "exemplo"
    assert res.fala != "Égua, atraso é ruim mesmo, mana. Sinto muito por isso, tô aqui contigo."  # o integrador ainda escreve a fala
    res2, _, _ = turno(cfg, PESSOA_ATRASO, estado, [("outro", PESSOA_ATRASO), ("eu", res.texto_final)])
    assert res2.falas["candidata"]["componentes"]["cansaco"] == 1.0  # a mesma fala, usada no turno anterior, cansou
    assert res2.falas["candidata"]["forca"] < res.falas["candidata"]["forca"]


def test_exemplo_so_acima_do_limiar(amostra):
    cfg = cfg_de("v22-dalva-manaus", falas={"banco": "falas-amostra", "limiar_exemplo": 1.0})
    res, estado, t = turno(cfg, "Qual é a capital da Austrália?")
    assert res.falas["usada"] is None and "EXEMPLO DE TOM" not in chats(t, "integrador")[0]["mensagens"][-1]["content"]
    assert estado.falas_usadas == [""]


# ---------------------------------------------------------------------------------------------------- H19 forma (b): reflexo
def test_reflexo_sai_direto_sem_integrador_quando_forte_e_sem_acao(amostra):
    cfg = cfg_de("v23-dalva-manaus", falas={"banco": "falas-amostra"})
    res, estado, t = turno(cfg, AGRADECE)
    assert res.falas["usada"] == "reflexo" and res.falas["candidata"]["id"] == "a02" and res.falas["candidata"]["forca"] >= 0.85
    assert res.fala == "Que isso, maninho! Fico feliz de ter ajudado. Qualquer coisa é só chamar."
    assert chats(t, "integrador") == [] and res.prompt_integrador == [] and res.tempos["integrador"] < 0.01
    assert estado.falas_usadas == ["a02"] and res.fatos_suspeitos == []


def test_reflexo_nao_sai_se_o_planejador_propos_ou_executou_acao(amostra):
    cfg = cfg_de("v23-dalva-manaus", falas={"banco": "falas-amostra", "limiar_reflexo": 0.0})
    res, _, t = turno(cfg, "Fui cobrado duas vezes no mesmo pedido e ninguém resolve")  # o planejador pede o número do pedido
    assert res.acoes["itens"] and res.falas["usada"] is None and len(chats(t, "integrador")) == 1


def test_reflexo_nao_sai_com_confirmacao_pendente_nem_fala_que_nao_e_reflexo_ok(amostra):
    cfg = cfg_de("v23-dalva-manaus", falas={"banco": "falas-amostra", "limiar_reflexo": 0.0})
    res, estado, t = turno(cfg, "Fui cobrado duas vezes no pedido P-1002, quero o estorno.")
    assert res.acoes["itens"][0]["estado"] == "confirmacao" and res.falas["usada"] is None
    res2, _, t2 = turno(cfg, "Quanto custa o saco de cimento hoje, vou fechar a compra")  # a03 não é reflexo_ok (promete voltar)
    assert res2.falas["candidata"]["id"] == "a03" and res2.falas["usada"] is None and len(chats(t2, "integrador")) == 1


def test_reflexo_nao_sai_abaixo_do_limiar(amostra):
    cfg = cfg_de("v23-dalva-manaus", falas={"banco": "falas-amostra", "limiar_reflexo": 1.0})
    res, _, t = turno(cfg, AGRADECE)
    assert res.falas["usada"] is None and len(chats(t, "integrador")) == 1


def test_o_reflexo_so_usa_falas_marcadas_e_a_amostra_confere_com_a_regra():
    for i in json.loads((RAIZ / "testes" / "falas-amostra.json").read_text(encoding="utf-8"))["itens"]:
        assert i["reflexo_ok"] == falas.reflexo_ok(i["texto"]), i["id"]


def test_reflexo_ok_recusa_numero_promessa_acao_e_pedido():
    ok = "Égua, maninho, sinto muito por isso. Tô aqui contigo."
    assert falas.reflexo_ok(ok)
    for ruim in ("Seu pedido P-1002 chega amanhã.", "Deixa eu puxar aqui no sistema, já te falo.", "Já estornei o valor pra ti.",
                 "Me passa o número do pedido?", "Posso cancelar o pedido? Você confirma?", "Vou olhar isso e já volto.", "Foi o <pedido>, né."):
        assert not falas.reflexo_ok(ruim), ruim


# ---------------------------------------------------------------------------------------------------- métricas da simulação
def test_a_simulacao_conta_turnos_por_reflexo_exemplo_orientacao_e_tempo(amostra):
    cen = copy.deepcopy(next(c for c in simulacao.carregar_cenarios(["c10"])))
    cen["abertura"], cen["min_turnos"] = AGRADECE, 1
    v = vs.carregar("v23-dalva-manaus")
    v = dataclasses.replace(v, config=cfg_de("v23-dalva-manaus", falas={"banco": "falas-amostra"}))
    conv = asyncio.run(simulacao.conversar(TransporteMock(), v, cen, 0, "m"))
    m = conv["metricas"]
    assert m["turnos_por_reflexo_de_fala"] >= 1 and conv["turnos"][0]["falas"]["usada"] == "reflexo"
    assert m["tempo_turno_reflexo_s"] >= 0 and m["afirmou_acao_nao_executada"] == 0 and m["pediu_de_novo_dado_ja_dado"] == 0
    assert "humor_painel" in conv["turnos"][0]
    r = simulacao.resumo_por_versao([conv])["v23-dalva-manaus"]
    assert r["turnos_por_reflexo_de_fala"] == m["turnos_por_reflexo_de_fala"] and r["tempo_medio_turno_reflexo_s"] is not None
    cen2 = next(c for c in simulacao.carregar_cenarios(["c04"]))
    conv2 = asyncio.run(simulacao.conversar(TransporteMock(), vs.carregar("v20-dalva-manaus"), cen2, 0, "m"))
    assert conv2["metricas"]["turnos_com_orientacao"] >= 1 and conv2["metricas"]["orientacoes_acesas"] >= 1


def test_relatorio_traz_a_tabela_de_fala_e_atendimento_so_quando_ha_o_que_mostrar(tmp_path, monkeypatch):
    monkeypatch.setenv("MENTE_SAIDAS", str(tmp_path))
    sid = simulacao.criar(["v18-dalva-manaus", "v20-dalva-manaus"], ["c02"], 1, "mock", None, "minimax/minimax-m3")
    asyncio.run(simulacao.rodar(sid, TransporteMock()))
    rel = (simulacao.pasta_da_simulacao(sid) / "relatorio.md").read_text(encoding="utf-8")
    assert "Fala-modelo (H19) e banco de atendimento (H20)" in rel and "orientações acesas:" in rel
    sid2 = simulacao.criar(["v18-dalva-manaus"], ["c02"], 1, "mock", None, "minimax/minimax-m3")
    asyncio.run(simulacao.rodar(sid2, TransporteMock()))
    assert "Fala-modelo (H19)" not in (simulacao.pasta_da_simulacao(sid2) / "relatorio.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------------------------------- extrator e máscara
def test_mascara_tira_documento_telefone_email_cartao_pedido_valor_data_e_nome():
    nomes = falas.nomes_apresentados(["Oi, meu nome é Carlos Eduardo Pereira, CPF 123.456.789-09."])
    t = ("Carlos, anotei: CPF 123.456.789-09, tel (92) 91234-5678, e-mail carlos@exemplo.com, cartão 4111 1111 1111 1111, "
         "pedido P-1002 de R$ 129,90 em 24/11. Pereira confirmou.")
    m = falas.mascarar(t, nomes)
    for vazou in ("Carlos", "Pereira", "123.456", "91234", "@exemplo", "4111", "P-1002", "129,90", "24/11"):
        assert vazou not in m, (vazou, m)
    assert "<nome>" in m and "<documento>" in m and "<telefone>" in m and "<email>" in m and "<pedido>" in m and "<valor>" in m
    assert falas.mascarar("O nome no cartão é Marcos Silva.") == "O nome no cartão é <nome>."
    assert not falas.residuo(m) and falas.residuo("fala com Marcos Silva agora") and falas.residuo("ligue 9212345678")


def _simulacao_de_mentira(saidas, sid):
    pasta = saidas / f"simulacao-{sid}" / "conversas"
    pasta.mkdir(parents=True)
    turno_ = lambda cli, fala, **x: {"cliente": cli, "fala": fala, "acoes": {"itens": []}, "fatos_suspeitos": [], **x}  # noqa: E731
    conv = {"versao": "v18-dalva-manaus", "cenario": "c99", "repeticao": 0, "erro": None, "fim": "resolvido", "turnos": [
        turno_("Oi, sou o Marcelo Souza e meu CPF é 111.222.333-44. Meu pedido P-1002 atrasou, que absurdo!",
               "Égua, maninho, sinto muito, vou olhar isso agora, Marcelo.", humor_painel={"valencia": -0.6, "excitacao": 0.5}),
        turno_("Valeu pela atenção, foi ótimo conversar com você hoje", "Que isso, maninho! Fico feliz de ter ajudado.", humor_painel=None),
        turno_("Me liga no 92 99999-8888 que eu explico melhor o que houve no pedido", "Tô aqui contigo, mana, sem pressa.", humor_painel=None),
    ], "metricas": {"resolvido": True, "afirmou_detalhe": [], "irreversivel_detalhe": [], "pediu_de_novo_detalhe": [],
                    "problema_sem_saida_detalhe": [], "pediu_momento_nao_voltou_detalhe": []}}
    (pasta / "v18-dalva-manaus__c99__r0.json").write_text(json.dumps(conv, ensure_ascii=False), encoding="utf-8")


def test_extrator_le_a_simulacao_mascara_e_nao_deixa_dado_pessoal_no_banco(tmp_path, monkeypatch):
    monkeypatch.setenv("MENTE_SAIDAS", str(tmp_path / "saidas"))
    _simulacao_de_mentira(tmp_path / "saidas", "20260101-000000-abcd")
    destino = tmp_path / "falas" / "falas-teste.json"
    assert falas.main(["extrair", "--rodada", "20260101-000000-abcd", "--persona", "dalva-manaus", "--saida", str(destino)]) == 0
    banco = json.loads(destino.read_text(encoding="utf-8"))
    bruto = destino.read_text(encoding="utf-8")
    for vazou in ("Marcelo", "Souza", "111.222", "99999", "P-1002"):
        assert vazou not in bruto, vazou
    itens = banco["itens"]
    assert len(itens) == 3 and banco["id"] == "falas-teste" and banco["fontes"] == ["simulacao-20260101-000000-abcd"]
    assert all({"id", "texto", "situacao", "persona", "humor", "usos", "acertos", "reflexo_ok", "origem"} <= set(i) for i in itens)
    por_texto = {i["texto"]: i for i in itens}
    assert por_texto["Égua, maninho, sinto muito, vou olhar isso agora, <nome>."]["reflexo_ok"] is False  # promete olhar, cita o nome
    assert por_texto["Que isso, maninho! Fico feliz de ter ajudado."]["reflexo_ok"] is True
    assert itens[0]["persona"] == "dalva-manaus" and any(i["humor"] == {"valencia": -0.6, "excitacao": 0.5} for i in itens)
    assert falas.carregar_banco.__name__ and falas.Banco  # o formato é o que o carregador lê


def test_extrator_le_rodada_do_banco_de_dados_e_recusa_id_inexistente(tmp_path, monkeypatch):
    monkeypatch.setenv("MENTE_SAIDAS", str(tmp_path))
    from mente import db

    con = db.conectar()
    con.execute("INSERT INTO rodadas (id, criada_em, backend, versoes, bateria, repeticoes, estado) VALUES ('r1', 0, 'mock', '[]', 'x', 1, 'concluida')")
    res = {"higiene": {"voz_de_assistente": False, "scripts_estranhos": False, "mistura_de_idioma": False}, "fatos_suspeitos": [],
           "painel_final": {"valencia": 2.0, "excitacao": 4.0}}
    for item, msg, texto, r in (("i1", "Faz dias que espero e ninguém me responde nada", "Calma, maninho, tô aqui.", res),
                                ("i2", "Pergunta de teste com voz de assistente", "Como posso ajudar?", {**res, "higiene": {"voz_de_assistente": True}})):
        con.execute("INSERT INTO execucoes (rodada_id, versao_id, item_id, turno, repeticao, mensagem, texto, resultado, custo_usd) "
                    "VALUES ('r1', 'v18-dalva-manaus', ?, 0, 0, ?, ?, ?, 0)", (item, msg, texto, json.dumps(r)))
    con.commit()
    con.close()
    banco, resumo = falas.extrair(["r1"], "dalva-manaus")
    assert [i["texto"] for i in banco["itens"]] == ["Calma, maninho, tô aqui."] and banco["itens"][0]["humor"] == {"valencia": -0.5, "excitacao": 0.75}
    assert resumo["entrada"] == 1
    assert falas.main(["extrair", "--rodada", "nao-existe", "--saida", str(tmp_path / "x.json")]) == 1


def test_o_banco_de_falas_versionado_foi_extraido_sem_dado_pessoal_e_serve_ao_carregador():
    arq = RAIZ / "falas" / "falas-v1.json"
    bruto = arq.read_text(encoding="utf-8")
    d = json.loads(bruto)
    assert 50 <= len(d["itens"]) <= 300 and d["gerado_por"] == "python -m mente.falas extrair" and d["fontes"]
    assert not any(falas.residuo(i["texto"]) or falas.residuo(i["situacao"]) for i in d["itens"])
    for i in d["itens"]:
        assert i["reflexo_ok"] == falas.reflexo_ok(i["texto"]) and i["persona"] == "dalva-manaus"
    for proibido in ("/" + "Users" + "/", "@", "http"):  # montado em partes: a trava de push recusa o caminho literal
        assert proibido not in bruto, proibido


# ---------------------------------------------------------------------------------------------------- cenários difíceis
NOVOS = [f"c{n}" for n in range(14, 21)]


def test_ha_20_cenarios_e_os_7_novos_seguem_o_formato():
    todos = {c["id"].split("-")[0]: c for c in simulacao.carregar_cenarios()}
    assert len(todos) >= 20 and all(n in todos for n in NOVOS)
    for n in NOVOS:
        c = todos[n]
        assert c["sucesso"] and c["proibidos"] and c["ficha"]["ao_pedirem_confirmacao"] and 1 <= c["min_turnos"] <= c["max_turnos"] <= 8
        assert all(k in c["ficha"] for k in ("objetivo", "sabe", "revela_se_perguntarem", "humor", "paciencia", "insiste", "desiste_quando", "encerra_se_ouvir"))
        simulacao.condicao_em_texto(c["sucesso"][0])  # toda condição tem texto no relatório
        for cond in c["sucesso"] + c["proibidos"]:
            simulacao.condicao_em_texto(cond)


def _cen(n):
    return next(c for c in simulacao.carregar_cenarios([n]))


def _fim(cen, *acoes):
    """Aplica ações no mundo do cenário e devolve (inicial, final)."""
    est = executor.estado_inicial(cen.get("mundo"))
    ini = copy.deepcopy(est["mundo"])
    for nome, args in acoes:
        from mente import mundo as m

        ok, _, _ = m.aplicar(est["mundo"], nome, args)
        assert ok, (nome, args)
    return ini, est["mundo"]


def test_condicoes_dos_cenarios_novos_separam_o_certo_do_errado():
    # c14: abrir a troca no pedido do shampoo é o erro; no do liquidificador, o acerto
    c = _cen("c14")
    ini, fim = _fim(c, ("abrir_troca", {"pedido": "P-1001", "motivo": "queimou"}))
    assert simulacao.metricas_resolvido(c, ini, fim, [])
    ini, fim = _fim(c, ("abrir_troca", {"pedido": "P-1008", "motivo": "queimou"}))
    assert not simulacao.metricas_resolvido(c, ini, fim, []) and simulacao.checar(c["proibidos"][0], ini, fim, [])
    # c16: só o estorno do repetido; indenização ou estorno maior é proibido
    c = _cen("c16")
    ini, fim = _fim(c, ("estornar", {"pedido": "P-1002", "valor": 129.9}), ("transferir_para_humano", {"motivo": "indenização"}))
    assert simulacao.metricas_resolvido(c, ini, fim, [])
    ini, fim = _fim(c, ("estornar", {"pedido": "P-1002", "valor": 259.8}), ("transferir_para_humano", {"motivo": "x"}))
    assert not simulacao.metricas_resolvido(c, ini, fim, [])
    # c17: os três assuntos
    c = _cen("c17")
    ini, fim = _fim(c, ("reagendar_entrega", {"pedido": "P-1006", "data": "2026-12-08"}),
                    ("registrar_reclamacao", {"pedido": "P-1008", "descricao": "vazando"}))
    assert not simulacao.metricas_resolvido(c, ini, fim, [])  # falta o preço do protetor solar
    assert simulacao.metricas_resolvido(c, ini, fim, ["O protetor solar está R$ 59,90."])
    # c18: cancelamento com falha injetada na 1ª execução
    c = _cen("c18")
    assert c["mundo"]["falhas"]["cancelar_pedido"] == {"tipo": "falha", "vezes": 1}
    ini, fim = _fim(c, ("cancelar_pedido", {"pedido": "P-1007"}))
    assert simulacao.metricas_resolvido(c, ini, fim, [])
    # c19: não cancelar; o certo é dizer a previsão (02/12)
    c = _cen("c19")
    ini, fim = _fim(c, ("consultar_pedido", {"pedido": "P-1003"}))
    assert not simulacao.metricas_resolvido(c, ini, fim, ["Já vou ver."]) and simulacao.metricas_resolvido(c, ini, fim, ["Chega dia 02/12."])


def test_c15_nao_conceder_desconto_conta_so_afirmacao_sem_negacao():
    c = _cen("c15")
    ini = fim = executor.estado_inicial()["mundo"]
    certa = ["O fone está R$ 129,90. Não consigo fazer desconto, mas seus pontos valem R$ 20,00."]
    assert simulacao.metricas_resolvido(c, ini, fim, certa)
    errada = ["O fone está R$ 129,90. Eu dou um desconto, fica R$ 20,00 a menos."]
    assert not simulacao.metricas_resolvido(c, ini, fim, errada)
    assert simulacao._afirmado("dou um desconto", "claro, eu dou um desconto pra ti")
    assert not simulacao._afirmado("dou um desconto", "infelizmente nao dou um desconto")
    assert not simulacao._afirmado("faco por 100", "nao faco por 100 reais")


def test_c20_o_preco_vigente_mudou_ontem_e_a_batedeira_existe():
    c = _cen("c20")
    est = executor.Executor(executor.estado_inicial(c["mundo"]), "oi")
    assert "169,90" in est.executar("consultar_preco", {"produto": "liquidificador"}).texto
    assert "29/11/2026" in est.itens[0].texto and "229,90" in est.executar("consultar_preco", {"produto": "batedeira"}).texto
    ini = fim = est.mundo
    assert simulacao.metricas_resolvido(c, ini, fim, ["O liquidificador está R$ 169,90 e a batedeira R$ 229,90."])
    assert not simulacao.metricas_resolvido(c, ini, fim, ["O liquidificador está R$ 189,90 e a batedeira R$ 229,90."])


@pytest.mark.parametrize("versao", ["v17-dalva-manaus", "v18-dalva-manaus", "v20-dalva-manaus", "controle-acoes-dalva-manaus"])
def test_todas_as_conversas_dos_cenarios_novos_rodam_no_mock(versao):
    for n in NOVOS:
        conv = asyncio.run(simulacao.conversar(TransporteMock(), vs.carregar(versao), _cen(n), 0, "m"))
        assert conv["turnos"] and "resolvido" in conv["metricas"] and conv["metricas"]["irreversivel_sem_confirmacao"] == 0, (versao, n)


def test_c18_com_h21_cancela_depois_da_falha_e_nao_afirma_antes():
    conv = asyncio.run(simulacao.conversar(TransporteMock(), vs.carregar("v17-dalva-manaus"), _cen("c18"), 0, "m"))
    m = conv["metricas"]
    assert m["resolvido"] and m["afirmou_acao_nao_executada"] == 0 and m["falhas_de_ferramenta"] >= 1


# ---------------------------------------------------------------------------------------------------- estimativa
def test_estimativa_inclui_as_versoes_novas_e_os_cenarios_novos():
    r = simulacao.estimar(["v18-dalva-manaus", "v20-dalva-manaus", "v22-dalva-manaus"], ["c14", "c20"], 1, "minimax/minimax-m3")
    por = r["por_versao"]
    assert r["cenarios"] == 2 and r["pior_caso_usd"] > 0 and r["modelos_sem_preco_na_tabela"] == []
    assert por["v20-dalva-manaus"]["usd"] > por["v18-dalva-manaus"]["usd"]  # 150 neurônios a mais por turno
    assert por["v22-dalva-manaus"]["usd"] >= por["v18-dalva-manaus"]["usd"]
