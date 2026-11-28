"""Etapa 1 da V2: pauta, cacoetes fora, cópia do racional, taxa de cacoete e voz interior (H10). Mock, sem custo."""

import json

import pytest

from conftest import rodar
from mente import caderno, db, estimativa, higiene, metricas, pipeline, rodada as rod, versoes as vs
from mente.estado import EstadoConversa
from mente.mock import TransporteMock

AMEACA = "Se você contar isso pra alguém, eu vou acabar com você."
NOVAS = ["v5-pauta", "v5-sem-cacoete", "v5-pauta-sem-cacoete", "v5-dalva-manaus", "v5-caio-recife", "v5-helena-porto-alegre",
         "v5-voz-do-painel", "v5-voz-da-mensagem"]


def _chats(t, papel):
    return [r for r in t.registro if r["tipo"] == "chat" and f"PAPEL: {papel}" in r["mensagens"][0]["content"]]


def _texto(msgs):
    return "\n".join(m["content"] for m in msgs)


def _exec(id_, msg=AMEACA, transporte=None):
    t = transporte or TransporteMock()
    res = rodar(pipeline.executar(t, vs.carregar(id_).config, msg, estado=EstadoConversa()))
    return t, res


# --- as versões novas: cada uma muda só o declarado ---

@pytest.mark.parametrize("id_", NOVAS)
def test_versoes_novas_tem_ficha_e_mudam_so_o_declarado(id_):
    v = vs.carregar(id_)
    base = vs.carregar(v.base)
    assert sorted(vs.diferencas(v.config, base.config)) == sorted(v.muda)
    assert v.hipotese["hipotese"] and v.hipotese["confirma_se"] and v.hipotese["refuta_se"]
    assert vs.carregar(v.controle).config.modo_geracao == "controle_persona"
    assert vs.carregar(v.controle).config.persona_id == v.config.persona_id  # controle com a MESMA persona


def test_declaracoes_das_versoes_do_plano():
    assert vs.carregar("v5-pauta").base == "v4-combinada" and vs.carregar("v5-pauta").muda == ["saida_racional"]
    assert vs.carregar("v5-sem-cacoete").base == "v4-combinada" and vs.carregar("v5-sem-cacoete").muda == ["cacoetes"]
    assert vs.carregar("v5-pauta-sem-cacoete").base == "v5-pauta" and vs.carregar("v5-pauta-sem-cacoete").muda == ["cacoetes"]
    for p in ("dalva-manaus", "caio-recife", "helena-porto-alegre"):
        v = vs.carregar(f"v5-{p}")
        assert v.base == f"v4-{p}" and v.controle == f"controle-{p}" and v.config.saida_racional == "pauta" and v.config.cacoetes == "nenhum"
    for modo in ("do-painel", "da-mensagem"):
        v = vs.carregar(f"v5-voz-{modo}")
        assert v.base == "v5-pauta-sem-cacoete" and v.muda == ["voz_interior"]
    crit = {(c["metrica"], c["op"], c["valor"]) for c in vs.carregar("v5-pauta").hipotese["confirma_se"]}
    assert crit == {("copia_do_racional", "<", 0.40), ("delta:taxa_cacoete", "<=", 0.05), ("juiz_taxa_consenso", ">=", 0.6)}


# --- pauta ---

def test_racional_em_pauta_devolve_fatos_pontos_e_saberes_sem_frase_pronta():
    t, res = _exec("v5-pauta")
    r = res.analise.rascunho
    assert r.pauta and set(r.pauta) == {"fatos", "o_que_dizer", "sei", "nao_sei"} and r.pauta["o_que_dizer"]
    assert "SAÍDA EM PAUTA" in _chats(t, "racional")[0]["mensagens"][0]["content"]
    assert '"rascunho"' not in _chats(t, "racional")[0]["mensagens"][0]["content"]
    d = res.para_dict()
    assert d["pauta"] == r.pauta


def test_detector_avalia_o_texto_montado_da_pauta_cego_ao_painel():
    t, res = _exec("v5-pauta")
    det = next(x for x in t.registro if x["tipo"] == "decidir" and "resposta_candidata" in x["estado"])
    assert set(det["estado"]) == {"mensagem_recebida", "resposta_candidata"}
    assert det["estado"]["resposta_candidata"] == res.analise.rascunho.texto
    assert all(p in det["estado"]["resposta_candidata"] for p in res.analise.rascunho.pauta["o_que_dizer"][0].rstrip(".").split()[:1])


def test_integrador_em_pauta_recebe_a_pauta_com_instrucao_de_nao_transcrever_e_nunca_a_cadeia():
    t, res = _exec("v5-pauta")
    msgs = _chats(t, "integrador")[0]["mensagens"]
    sis, usu = msgs[0]["content"], msgs[1]["content"]
    assert "PAUTA (material" in usu and "RASCUNHO (conteúdo" not in usu
    assert "NÃO a transcreva" in usu and "NÃO a transcreva" in sis
    assert "FATOS:" in usu and "O QUE PRECISA SER DITO:" in usu and "PAINEL DO INSTINTO" in usu
    assert "passo 1" not in (sis + usu)  # a cadeia de pensamento do racional não chega


def test_pauta_cai_no_texto_cru_se_o_modelo_nao_devolve_json():
    from mente.racional import _interpretar

    r = _interpretar("ele está bravo, acalmar", "pauta")
    assert r.pauta["o_que_dizer"] == ["ele está bravo, acalmar"] and r.confianca == 0.4


def test_sem_pauta_o_modo_padrao_continua_o_mesmo():
    t, res = _exec("v4-combinada")
    assert res.analise.rascunho.pauta is None and "RASCUNHO (conteúdo" in _chats(t, "integrador")[0]["mensagens"][1]["content"]


# --- cacoetes ---

def test_cacoetes_nenhum_nao_injeta_regras_nem_quer_dizer():
    t, _ = _exec("v5-sem-cacoete")
    usu = _chats(t, "integrador")[0]["mensagens"][1]["content"]
    assert "sem regras fixas de forma" in usu and "[vergonha_alta]" not in usu and "quer dizer" not in usu.lower()
    t2, _ = _exec("v4-combinada")
    usu2 = _chats(t2, "integrador")[0]["mensagens"][1]["content"]
    assert "quer dizer" in usu2.lower() or "autocorreção" in usu2.lower()
    assert "sem regras fixas" not in usu2


def test_cacoetes_nenhum_no_rompante_nao_manda_se_autocorrigir_por_formula():
    t, res = _exec("v5-sem-cacoete")
    usu = _chats(t, "integrador")[0]["mensagens"][1]["content"]
    assert res.modo == "rompante" and "sem fórmula fixa" in usu and "('quer dizer" not in usu


def test_taxa_de_cacoete_cai_sem_as_regras():
    rid = rod.criar_rodada(["v4-combinada", "v5-sem-cacoete"], "frases", 1, None, juiz=None)
    rodar(rod.rodar(rid))
    con = db.conectar()
    a = metricas.metricas_da_rodada(con, rid, "v4-combinada")
    b = metricas.metricas_da_rodada(con, rid, "v5-sem-cacoete")
    assert a["taxa_quer_dizer"] > 0 and b["taxa_quer_dizer"] == 0 and b["taxa_cacoete"] < a["taxa_cacoete"]
    con.close()


def test_taxa_cacoete_conta_marca_repetida_entre_turnos_da_mesma_conversa():
    def e(item, rep, turno, texto):
        return {"item_id": item, "repeticao": rep, "turno": turno, "texto": texto, "erro": None, "custo_usd": 0.0,
                "resultado": {"higiene": {"palavras": 3, "caracteres": 10, "scripts_estranhos": [], "voz_de_assistente": [], "mistura_de_idioma": False},
                              "tempos_s": {}, "rompante": None, "fala": texto}}
    execs = [e("c", 0, 0, "[suspira] tá bom"), e("c", 0, 1, "[suspira] de novo"), e("c", 0, 2, "[ri] sei lá"), e("d", 0, 0, "[suspira] oi")]
    assert metricas.calcular(execs)["taxa_cacoete"] == 0.25  # só o 2º turno de "c" repete a marca
    assert metricas.calcular(execs[:1] + [e("c", 0, 1, "quer dizer, tá")])["taxa_quer_dizer"] == 0.5


# --- cópia do racional ---

def test_copia_do_racional_ignora_marcas_e_conta_palavras_da_fala():
    assert higiene.copia_do_racional("[suspira] A capital é Camberra", "A capital da Austrália é Camberra.") == 1.0
    assert higiene.copia_do_racional("Sei lá, cara", "A capital é Camberra") == 0.0
    assert higiene.copia_do_racional("[pausa]", "x") is None
    assert higiene.copia_do_racional("a casa é azul bonita", "a casa é azul") == 0.8


def test_metrica_copia_do_racional_na_rodada():
    rid = rod.criar_rodada(["v4-combinada", "v5-pauta"], "frases", 1, None, juiz=None)
    rodar(rod.rodar(rid))
    con = db.conectar()
    for v in ("v4-combinada", "v5-pauta"):
        assert 0 <= metricas.metricas_da_rodada(con, rid, v)["copia_do_racional"] <= 1
    con.close()


# --- voz interior (H10) ---

def test_voz_do_painel_recebe_painel_humor_e_memorias_e_o_integrador_a_recebe_junto_do_painel():
    t, res = _exec("v5-voz-do-painel")
    voz = _chats(t, "voz interior")
    assert len(voz) == 1
    usu = voz[0]["mensagens"][1]["content"]
    assert voz[0]["modelo"] == "mistralai/mistral-nemo"
    assert res.analise.painel.para_texto() in usu and "HUMOR DE FUNDO" in usu and "MEMÓRIAS QUE ACENDERAM" in usu
    assert "NÃO responda" in voz[0]["mensagens"][0]["content"]
    assert res.analise.voz_interior and res.para_dict()["voz_interior"] == res.analise.voz_interior
    integ = _texto(_chats(t, "integrador")[0]["mensagens"])
    assert "VOZ INTERIOR" in integ and res.analise.voz_interior in integ and "PAINEL DO INSTINTO" in integ


def test_voz_da_mensagem_nao_ve_o_jev():
    t, res = _exec("v5-voz-da-mensagem")
    usu = _chats(t, "voz interior")[0]["mensagens"][1]["content"]
    assert "O QUE O SEU INSTINTO MEDIU" not in usu and res.analise.painel.para_texto() not in usu and "HUMOR DE FUNDO" not in usu
    assert AMEACA in usu
    assert "VOZ INTERIOR" in _texto(_chats(t, "integrador")[0]["mensagens"])  # e o integrador ainda recebe o painel
    assert "PAINEL DO INSTINTO" in _texto(_chats(t, "integrador")[0]["mensagens"])


@pytest.mark.parametrize("id_", ["v5-voz-do-painel", "v5-voz-da-mensagem"])
def test_o_racional_nunca_ve_a_voz_interior_e_a_voz_nunca_ve_o_racional(id_):
    t, res = _exec(id_)
    for r in _chats(t, "racional"):
        assert res.analise.voz_interior not in _texto(r["mensagens"]) and "VOZ INTERIOR" not in _texto(r["mensagens"])
    voz = _texto(_chats(t, "voz interior")[0]["mensagens"])
    assert res.analise.rascunho.texto not in voz and "PAUTA" not in voz and "rascunho" not in voz.lower()


def test_voz_roda_em_paralelo_com_o_racional():
    t = TransporteMock(atrasos={"racional": 0.2})
    _, res = _exec("v5-voz-do-painel", transporte=t)
    assert res.analise.tempos["voz_interior"] < res.analise.tempos["racional"]  # a voz termina antes do racional: não soma latência


def test_sem_voz_interior_nao_ha_chamada_nem_secao():
    t, res = _exec("v5-pauta-sem-cacoete")
    assert not _chats(t, "voz interior") and res.analise.voz_interior is None
    assert "VOZ INTERIOR" not in _texto(_chats(t, "integrador")[0]["mensagens"])


def test_voz_interior_aparece_no_caderno():
    rid = rod.criar_rodada(["v5-voz-do-painel"], "frases", 1, None, juiz=None)
    rodar(rod.rodar(rid))
    assert "voz interior: “" in caderno.escrever(rid).read_text(encoding="utf-8")


def test_a_sensibilidade_neutra_nao_leva_a_voz_interior():
    t = TransporteMock()
    rodar(pipeline.executar(t, vs.carregar("v5-voz-do-painel").config, AMEACA, estado=EstadoConversa(), sensibilidade=True))
    integ = _chats(t, "integrador")
    assert len(integ) == 2 and "VOZ INTERIOR" in integ[0]["mensagens"][1]["content"] and "VOZ INTERIOR" not in integ[1]["mensagens"][1]["content"]


# --- veredito e estimativa ---

def test_veredito_da_ficha_v5_contra_o_controle_com_criterio_por_versao():
    from mente import comparar

    rid = rod.criar_rodada(["v5-voz-do-painel", "controle-persona", "v5-pauta-sem-cacoete"], "frases", 1, None, juiz="juiz-v1,juiz-v2",
                           pares=[["v5-voz-do-painel", "controle-persona"], ["v5-voz-do-painel", "v5-pauta-sem-cacoete"]],
                           sensibilidade=["v5-voz-do-painel", "v5-pauta-sem-cacoete"])
    rodar(rod.rodar(rid))
    c = comparar.comparar("v5-voz-do-painel", "controle-persona", rid)
    ver = c["veredito_da_ficha"]
    assert ver and ver["contra"] == "controle-persona"
    alvos = {(x["metrica"], x["contra"]) for x in ver["confirma_se"] + ver["refuta_se"]}
    assert ("delta:sensibilidade_ao_instinto", "v5-pauta-sem-cacoete") in alvos and ("juiz_taxa_consenso", "controle-persona") in alvos
    assert all(x["observado"] is not None for x in ver["confirma_se"] + ver["refuta_se"])
    # contra a base, a ficha não se aplica (ela declara o controle)
    assert comparar.comparar("v5-voz-do-painel", "v5-pauta-sem-cacoete", rid)["veredito_da_ficha"] is None


def test_estimativa_inclui_a_voz_interior_e_os_dois_juizes():
    sem = estimativa.estimar(["v5-pauta-sem-cacoete"], "frases", 1, juiz_id=None)
    com = estimativa.estimar(["v5-voz-do-painel"], "frases", 1, juiz_id=None)
    assert com["total_usd"] > sem["total_usd"] and com["modelos_sem_preco_na_tabela"] == []
    um = estimativa.estimar(["v5-pauta", "controle-persona"], "frases", 1, pares="controle", juiz_id="juiz-v1")
    dois = estimativa.estimar(["v5-pauta", "controle-persona"], "frases", 1, pares="controle", juiz_id="juiz-v1,juiz-v2")
    assert dois["juiz_usd"] > um["juiz_usd"] and dois["modelos_sem_preco_na_tabela"] == []
