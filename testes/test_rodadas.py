"""Rodadas, juiz cego, teto de custo, comparação, caderno, API e estimativa (tudo com mock, sem custo)."""

import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from conftest import RAIZ, rodar
from mente import api, bateria, caderno, comparar, db, estimativa, juiz as juiz_mod, metricas, pipeline, rodada as rod, versoes as vs
from mente.erros import ErroMente
from mente.mock import TransporteMock

PAR = ["v1-base", "controle-sem-ficha"]


def _rodar(versoes=PAR, bateria_="frases", transporte=None, **kw):
    rid = rod.criar_rodada(versoes, bateria_, kw.pop("repeticoes", 1), kw.pop("teto_usd", None), **kw)
    return rid, rodar(rod.rodar(rid, transporte))


def test_baterias_frases_conversas_e_fora_do_mundo():
    assert len(bateria.frases()) == 10
    conv = bateria.conversas()
    assert 3 <= len(conv) <= 5 and all(len(c.turnos) >= 2 for c in conv)
    assert all(c.sonda is not None and c.sonda < len(c.turnos) for c in conv)
    fora = bateria.fora_do_mundo()
    assert 2 <= len(fora) <= 3 and all(i.fora_do_mundo for i in fora)
    assert len(bateria.carregar("todas")) == 10 + len(conv) + len(fora)
    with pytest.raises(ErroMente):
        bateria.carregar("inexistente")


def test_rodada_grava_tudo_no_sqlite_e_calcula_metricas():
    rid, r = _rodar(PAR, "todas", repeticoes=2)
    assert r["estado"] == "concluida"
    con = db.conectar()
    execs = db.execucoes(con, rid, "v1-base")
    total = bateria.total_de_turnos(bateria.carregar("todas")) * 2
    assert len(execs) == total
    m = metricas.metricas_da_rodada(con, rid, "v1-base")
    for k in ("taxa_discordancia", "taxa_rompante", "curva_rompantes_theta", "latencia_s", "custo_usd", "entropia_painel_binaria",
              "distancia_media_entre_paineis", "criterio_1_paineis_diferentes", "criterio_2_discordancia_resolvida",
              "criterio_3_theta_muda_rompantes", "comprimento_medio_palavras", "taxa_scripts_estranhos", "taxa_voz_de_assistente",
              "efeito_do_historico", "onisciencia", "taxa_contradicao_com_o_racional"):
        assert k in m, k
    assert m["onisciencia"] == 1.0  # conhecimento livre: especialista em tudo (mock)
    assert m["n_fora_do_mundo"] == 3 * 2
    assert m["criterio_3_theta_muda_rompantes"]["passou"]
    assert set(m["latencia_s"]) >= {"instinto", "racional", "reflexo", "conflito", "integrador", "total"}
    # controle: sem camadas, só métricas de fala
    mc = metricas.metricas_da_rodada(con, rid, "controle-sem-ficha")
    assert "taxa_discordancia" not in mc and mc["comprimento_medio_palavras"] and "controle" in mc["latencia_s"]
    con.close()


def test_conversas_geram_estado_e_sondas():
    rid, _ = _rodar(["v2-humor-persistente", "v1-base"], "conversas", juiz=None)
    con = db.conectar()
    com = [e for e in db.execucoes(con, rid, "v2-humor-persistente") if e["item_id"] == "tres-provocacoes-e-neutra"]
    assert [e["turno"] for e in com] == [0, 1, 2, 3]
    assert com[0]["resultado"]["humor_antes"] != com[3]["resultado"]["humor_antes"]
    assert com[3]["resultado"]["sonda"]["vetor_isolado"] and not com[0]["resultado"].get("sonda")
    assert metricas.metricas_da_rodada(con, rid, "v2-humor-persistente")["efeito_do_historico"] > \
        metricas.metricas_da_rodada(con, rid, "v1-base")["efeito_do_historico"]
    con.close()


def test_o_juiz_recebe_as_falas_sem_rotulo_de_origem_e_em_ordem_embaralhada():
    t = TransporteMock()
    rid, _ = _rodar(["v1-base", "v2-persona-memorias", "controle-persona"], "frases", transporte=t)
    jz = juiz_mod.carregar("juiz-v1")
    prompts = [r for r in t.registro if r["tipo"] == "chat" and "PAPEL: juiz" in r["mensagens"][0]["content"]]
    assert prompts
    proibidos = ["v1-base", "v2-", "controle", "camadas", "painel", "reflexo", "instinto", "racional", "integrador", "persona", "modo", "custo", "minimax", "rompante"]
    for p in prompts:
        assert p["modelo"] == jz.modelo
        usuario = p["mensagens"][1]["content"]
        assert "FALA 1:" in usuario and "FALA 2:" in usuario
        for palavra in proibidos:
            assert palavra not in usuario.lower(), palavra
    con = db.conectar()
    ordens = {r["ordem"] for r in con.execute("SELECT ordem FROM julgamentos WHERE rodada_id=?", [rid])}
    assert ordens == {"ab", "ba"}  # a ordem é embaralhada
    con.close()


def test_o_veredito_e_mapeado_de_volta_a_versao_certa():
    class Prefere1(TransporteMock):
        pass
    t = Prefere1(juiz_prefere="primeira")
    rid, _ = _rodar(["v1-base", "controle-sem-ficha"], "frases", transporte=t, pares="controle")
    con = db.conectar()
    for r in con.execute("SELECT * FROM julgamentos WHERE rodada_id=?", [rid]):
        assert r["vencedor"] == ("a" if r["ordem"] == "ab" else "b")  # "a" é a v1-base; a 1ª fala é a dela só em "ab"
    p = metricas.placar(con, rid, "v1-base", "controle-sem-ficha")
    assert p["n"] == 10 and p["vitorias_a"] + p["vitorias_b"] == 10 and 0 < p["vitorias_a"] < 10
    con.close()


def test_o_prompt_do_juiz_e_versionado_e_nao_se_sobrescreve(tmp_path, monkeypatch):
    import shutil
    pasta = tmp_path / "j"
    shutil.copytree(RAIZ / "juizes", pasta)
    monkeypatch.setenv("MENTE_JUIZES_DIR", str(pasta))
    juiz_mod.carregar("juiz-v1")
    arq = pasta / "juiz-v1.toml"
    arq.write_text(arq.read_text(encoding="utf-8").replace("soa mais como uma pessoa", "soa mais como um robô"), encoding="utf-8")
    with pytest.raises(juiz_mod.JuizAlterado):
        juiz_mod.carregar("juiz-v1")
    # a rodada guarda qual juiz usou
    monkeypatch.setenv("MENTE_JUIZES_DIR", str(RAIZ / "juizes"))
    rid, _ = _rodar(PAR)
    assert db.rodada(db.conectar(), rid)["juiz"] == "juiz-v1"


def test_o_teto_de_custo_interrompe_a_rodada_mas_guarda_o_que_ja_foi_feito():
    t = TransporteMock(custo_por_chamada=0.01)
    rid, r = _rodar(["v1-base", "v2-persona-ambos"], "frases", transporte=t, teto_usd=0.10, backend="mock")
    assert r["estado"] == "interrompida_teto"
    assert 0.10 <= r["custo_usd"] <= 0.10 + 0.011  # passa no máximo por uma chamada
    con = db.conectar()
    feitas = db.execucoes(con, rid)
    assert 0 < len(feitas) < 20
    con.close()


def test_backend_pago_exige_teto():
    with pytest.raises(ErroMente):
        rod.criar_rodada(["v1-base"], "frases", 1, None, backend="gateway")


def test_modelo_indisponivel_nao_derruba_a_rodada_e_aparece_no_caderno():
    t = TransporteMock(modelos_indisponiveis=("cognitivecomputations/dolphin-mistral-24b-venice-edition",))
    rid, r = _rodar(["v2-persona-ambos", "v2-racional-dolphin"], "frases", transporte=t)
    assert r["estado"] == "concluida" and r["indisponiveis"] == ["v2-racional-dolphin"]
    con = db.conectar()
    erradas = [e for e in db.execucoes(con, rid, "v2-racional-dolphin") if e["erro"]]
    assert len(erradas) == rod.ERROS_SEGUIDOS_PARA_PULAR and "ErroTransporte" in erradas[0]["erro"]
    assert len(db.execucoes(con, rid, "v2-persona-ambos")) == 10  # a outra versão rodou inteira
    m = metricas.metricas_da_rodada(con, rid, "v2-racional-dolphin")
    assert m["indisponivel"] is True
    con.close()
    texto = (db.pasta_saidas() / f"caderno-{rid}.md").read_text(encoding="utf-8")
    assert "modelo indisponível ou erro de provedor" in texto and "versões puladas por modelo indisponível" in texto


def test_erro_de_fato_nao_e_veto_so_e_medido():
    class Inventa(TransporteMock):
        def _integrador(self, usuario):
            return '{"rompante": null, "fala": "Foram 4242 pessoas, pode confiar."}'
    rid, r = _rodar(["v1-base"], "frases", transporte=Inventa(), juiz=None)
    assert r["estado"] == "concluida"  # nada reprova a rodada
    con = db.conectar()
    m = metricas.metricas_da_rodada(con, rid, "v1-base")
    assert m["taxa_contradicao_com_o_racional"] == 1.0  # mas fica medido
    con.close()
    assert "contradição com o racional" in (db.pasta_saidas() / f"caderno-{rid}.md").read_text(encoding="utf-8")


def test_sensibilidade_ligavel_por_rodada_e_por_versao():
    rid, _ = _rodar(["v1-base", "v2-persona-ambos"], "frases", juiz=None, sensibilidade=["v1-base"])
    con = db.conectar()
    m1, m2 = (metricas.metricas_da_rodada(con, rid, v) for v in ("v1-base", "v2-persona-ambos"))
    assert m1["n_sensibilidade"] == 10 and 0 <= m1["sensibilidade_ao_instinto"] <= 1
    assert "sensibilidade_ao_instinto" not in m2
    con.close()
    texto = (db.pasta_saidas() / f"caderno-{rid}.md").read_text(encoding="utf-8")
    assert "sensibilidade ao instinto (H7)" in texto
    with pytest.raises(ErroMente):
        rod.criar_rodada(["v1-base"], "frases", 1, None, sensibilidade=["v2-humor-persistente"])


def test_comparar_mostra_metricas_deltas_placar_custo_e_veredito_da_ficha():
    rid, _ = _rodar(["v1-base", "v2-humor-persistente", "controle-sem-ficha"], "todas")
    c = comparar.comparar("v2-humor-persistente", "v1-base")
    assert c["rodada"] == rid and set(c["metricas"]) == {"v2-humor-persistente", "v1-base"}
    assert "efeito_do_historico" in c["delta_a_menos_b"] and c["delta_a_menos_b"]["efeito_do_historico"] > 0
    assert c["placar_do_juiz"]["n"] > 0 and set(c["custo_usd"]) == {"v2-humor-persistente", "v1-base", "juiz_deste_par"}
    v = c["veredito_da_ficha"]
    assert v["dono"] == "v2-humor-persistente" and v["contra"] == "v1-base" and v["resultado"] in ("confirma", "refuta", "inconclusivo")
    assert v["confirma_se"][0]["observado"] is not None
    assert "juiz cego:" in comparar.texto(c)
    # par que o juiz não julgou: avisa em vez de inventar
    sem = comparar.comparar("v1-base", "controle-sem-ficha")
    assert sem["placar_do_juiz"] is not None  # base x controle foi julgado
    with pytest.raises(ErroMente):
        comparar.comparar("v1-base", "v2-painel-choice-score")


def test_ficha_com_criterio_numerico_confirma_e_refuta():
    rid, _ = _rodar(["v1-base", "v2-instinto-conteudo"], "frases", transporte=TransporteMock(juiz_prefere="primeira"))
    c = comparar.comparar("v2-instinto-conteudo", "v1-base", rid)
    assert c["veredito_da_ficha"]["resultado"] in ("confirma", "refuta", "inconclusivo")
    assert c["metricas"]["v2-instinto-conteudo"]["taxa_diverge_conteudo"] is not None


def test_caderno_tem_a_ordem_pedida_por_situacao():
    rid, _ = _rodar(["v2-persona-memorias", "controle-persona"], "frases")
    texto = (db.pasta_saidas() / f"caderno-{rid}.md").read_text(encoding="utf-8")
    sec = texto.split("### Situação: f01")[1].split("### Situação: f02")[0]
    ordem = [sec.index(k) for k in ("> Se você contar", "**sentiu**", "**fez**", "**disse**", "**por quê**", "**custo e latência**")]
    assert ordem == sorted(ordem)
    assert "memórias que acenderam: m1" in sec
    assert "## Placar do juiz cego" in texto


def test_estimativa_de_custo_usa_precos_com_fonte_e_cabe_no_teto():
    e = estimativa.estimar(["v1-base", "controle-sem-ficha"], "frases", 1)
    assert e["total_usd"] > 0 and e["por_versao_usd"]["v1-base"] > e["por_versao_usd"]["controle-sem-ficha"]
    assert e["modelos_sem_preco_na_tabela"] == []
    com = estimativa.estimar(["v1-base"], "frases", 1, juiz_id=None, sensibilidade=True)
    sem = estimativa.estimar(["v1-base"], "frases", 1, juiz_id=None)
    assert com["total_usd"] > sem["total_usd"]  # a sensibilidade dobra as chamadas do integrador
    for m in estimativa.precos().values():
        assert m["fonte"].strip()


# ---------------- API ----------------
@pytest.fixture
def servidor():
    srv = api.criar_servidor(0, lambda backend, teto: TransporteMock())
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def _req(base, caminho, corpo=None):
    req = urllib.request.Request(base + caminho, data=None if corpo is None else json.dumps(corpo).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST" if corpo is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_api_escuta_so_em_127_0_0_1(servidor):
    assert api.HOST == "127.0.0.1" and servidor.startswith("http://127.0.0.1:")


def test_api_versoes_e_ficha(servidor):
    st, lista = _req(servidor, "/versoes")
    assert st == 200 and "v1-base" in {v["id"] for v in lista}
    st, v = _req(servidor, "/versoes/v2-humor-persistente")
    assert st == 200 and v["config"]["humor"]["ativo"] is True and v["hipotese"]["hipotese"] and v["base"] == "v1-base"
    assert _req(servidor, "/versoes/nao-existe")[0] == 404


def test_api_conversar_com_historico_estado_e_rastro(servidor):
    st, r = _req(servidor, "/conversar", {"versao": "v2-humor-persistente", "mensagem": "Duvido que você consiga, como sempre."})
    assert st == 200 and r["fala"] and "reflexo" in r and "rompante" in r and r["conversa_id"]
    st2, r2 = _req(servidor, "/conversar", {"versao": "v2-humor-persistente", "mensagem": "Que horas o museu abre amanhã?", "conversa_id": r["conversa_id"]})
    st3, rastro = _req(servidor, f"/rastro/{r2['execucao_id']}")
    assert st3 == 200 and rastro["resultado"]["humor_antes"] != [0.1, 0.0]  # o humor da 1ª troca chegou à 2ª
    assert rastro["resultado"]["prompt_integrador"] and rastro["resultado"]["painel_cru_jev"]
    assert _req(servidor, "/conversar", {"versao": "v1-base", "mensagem": "oi", "conversa_id": r["conversa_id"]})[0] == 400  # outra versão
    assert _req(servidor, "/conversar", {"versao": "nao-existe", "mensagem": "oi"})[0] == 404
    assert _req(servidor, "/conversar", {"versao": "v1-base"})[0] == 400
    assert _req(servidor, "/conversar", {"versao": "v1-base", "mensagem": "oi", "backend": "gateway"})[0] == 400  # pago sem teto
    assert _req(servidor, "/rastro/999999")[0] == 404


def test_api_rodada_e_comparar(servidor):
    st, r = _req(servidor, "/rodadas", {"versoes": ["v1-base", "controle-sem-ficha"], "bateria": "frases"})
    assert st == 202
    for _ in range(100):
        st, estado = _req(servidor, f"/rodadas/{r['id']}")
        if estado["estado"] in ("concluida", "erro", "interrompida_teto"):
            break
        time.sleep(0.1)
    assert estado["estado"] == "concluida" and estado["progresso"] == "20/20"
    st, c = _req(servidor, f"/comparar?a=v1-base&b=controle-sem-ficha&rodada={r['id']}")
    assert st == 200 and c["placar_do_juiz"]["n"] == 10
    assert _req(servidor, "/comparar?a=v1-base")[0] == 400
    assert _req(servidor, "/rodadas", {"versoes": ["nao-existe"]})[0] == 404
    assert _req(servidor, "/rodadas", {"versoes": ["v1-base"], "backend": "openrouter"})[0] == 400


def test_api_so_roda_versoes_existentes_e_nao_cria_versao(servidor):
    st, _ = _req(servidor, "/versoes", {"id": "x"})
    assert st == 404  # não há rota para criar versão
