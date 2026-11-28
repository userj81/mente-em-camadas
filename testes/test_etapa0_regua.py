"""Etapa 0 da V2: dois juízes, concordância, consenso, controle de comprimento e exportação para juiz humano (mock, sem custo)."""

import json

import pytest

from conftest import RAIZ, rodar
from mente import caderno, comparar, db, exportar_pares, importar_votos, metricas, rodada as rod
from mente.mock import TransporteMock

PAR = ["v1-base", "controle-sem-ficha"]


class DoisJuizes(TransporteMock):
    """O juiz-v1 (DeepSeek) sempre prefere a primeira fala; o juiz-v2 (Llama) prefere a mais curta."""

    async def chat(self, modelo, mensagens, max_tokens=600, temperatura=0.7):
        self.juiz_prefere = "primeira" if "deepseek" in modelo else "mais_curta"
        return await super().chat(modelo, mensagens, max_tokens, temperatura)


def _rodar(transporte=None, juiz="juiz-v1,juiz-v2", bateria="frases", versoes=PAR):
    rid = rod.criar_rodada(versoes, bateria, 1, None, juiz=juiz, pares="controle")
    rodar(rod.rodar(rid, transporte))
    return rid


def test_o_juiz_v2_e_de_outra_familia_e_pede_pessoa_de_verdade():
    from mente import juiz as juiz_mod

    v1, v2 = juiz_mod.carregar("juiz-v1"), juiz_mod.carregar("juiz-v2")
    assert v1.modelo.split("/")[0] != v2.modelo.split("/")[0]
    assert "PESSOA de verdade" in v2.prompt and "não qual está melhor escrita" in v2.prompt


def test_ids_dos_juizes():
    assert rod.ids_dos_juizes("juiz-v1,juiz-v2") == ["juiz-v1", "juiz-v2"]
    assert rod.ids_dos_juizes(["juiz-v1", "juiz-v1"]) == ["juiz-v1"]
    assert rod.ids_dos_juizes(None) == rod.ids_dos_juizes("nenhum") == []


def test_cada_juiz_julga_todos_os_pares_e_a_ordem_difere_entre_juizes():
    rid = _rodar(DoisJuizes())
    con = db.conectar()
    assert db.rodada(con, rid)["juiz"] == "juiz-v1,juiz-v2"
    for j in ("juiz-v1", "juiz-v2"):
        assert con.execute("SELECT COUNT(*) FROM julgamentos WHERE rodada_id=? AND juiz=?", [rid, j]).fetchone()[0] == 10
    ordens = {j: [r["ordem"] for r in con.execute("SELECT ordem FROM julgamentos WHERE rodada_id=? AND juiz=? ORDER BY id", [rid, j])]
              for j in ("juiz-v1", "juiz-v2")}
    assert ordens["juiz-v1"] != ordens["juiz-v2"]  # semente própria por juiz: o viés de posição não é compartilhado
    con.close()


def test_placar_por_juiz_concordancia_e_consenso():
    rid = _rodar(DoisJuizes())
    con = db.conectar()
    r = metricas.resumo_do_juiz(con, rid, *PAR)
    assert r["juizes"] == ["juiz-v1", "juiz-v2"]
    assert all(r["por_juiz"][j]["n"] == 10 for j in r["juizes"])
    k = r["concordancia"]
    assert k["n_pares"] == 10 and k["concordam"] <= 10 and k["taxa"] == round(k["concordam"] / 10, 4)
    assert r["consenso"] is None or r["consenso"]["n"] == k["concordam"]  # consenso = só pares em que concordam
    total = metricas.placar(con, rid, *PAR)
    assert total["n"] == 20  # sem filtro, os dois juízes juntos
    con.close()


def test_consenso_exige_dois_juizes():
    rid = _rodar(DoisJuizes(), juiz="juiz-v1")
    con = db.conectar()
    assert metricas.placar(con, rid, *PAR, filtro="consenso") is None
    assert metricas.concordancia(con, rid, *PAR) is None
    con.close()


def test_vies_de_comprimento_mede_a_fracao_em_que_o_vencedor_e_o_mais_curto():
    rid = _rodar(TransporteMock(juiz_prefere="mais_curta"), juiz="juiz-v1")
    con = db.conectar()
    v = metricas.vies_de_comprimento(con, rid, *PAR)
    assert v["n"] > 0 and v["taxa"] >= 0.8  # o mock sempre escolhe a mais curta (em caracteres)
    rid2 = _rodar(TransporteMock(juiz_prefere="primeira"), juiz="juiz-v1")
    v2 = metricas.vies_de_comprimento(con, rid2, *PAR)
    assert v2["taxa"] < v["taxa"]
    con.close()


def test_equilibrado_so_conta_pares_de_tamanho_parecido():
    ok = {"pa": 10, "pb": 12}
    assert metricas._equilibrado(ok)
    assert metricas._equilibrado({"pa": 10, "pb": 14}) and not metricas._equilibrado({"pa": 10, "pb": 15})  # 10/15 = 0,667 < 0,67
    assert metricas._equilibrado({"pa": 15, "pb": 10}) and not metricas._equilibrado({"pa": 16, "pb": 10})
    assert not metricas._equilibrado({"pa": 0, "pb": 5})
    rid = _rodar(DoisJuizes())
    con = db.conectar()
    eq, tot = metricas.placar(con, rid, *PAR, filtro="equilibrado"), metricas.placar(con, rid, *PAR)
    assert eq is None or eq["n"] <= tot["n"]
    con.close()


def test_consenso_unitario():
    L = lambda j, v: {"juiz": j, "chave": ("f01", 0, 0), "vencedor": v}  # noqa: E731
    assert len(metricas._consenso([L("a", "a"), L("b", "a")])) == 1
    assert metricas._consenso([L("a", "a"), L("b", "b")]) == []
    assert metricas._consenso([L("a", "a")]) == []
    assert len(metricas._consenso([L("a", "empate"), L("b", "empate")])) == 1


def test_comparar_e_caderno_trazem_placar_por_juiz_concordancia_e_consenso():
    rid = _rodar(DoisJuizes())
    c = comparar.comparar(*PAR, rid)
    assert c["juizes"]["concordancia"] is not None
    t = comparar.texto(c)
    assert "concordância entre juízes" in t and "placar consenso" in t and "viés de comprimento" in t and "juiz-v2" in t
    texto = caderno.escrever(rid).read_text(encoding="utf-8")
    assert "### Juízes" in texto and "concordância entre juízes" in texto and "consenso" in texto


def test_metricas_novas_na_rodada():
    rid = _rodar(DoisJuizes(), juiz=None)
    con = db.conectar()
    m = metricas.metricas_da_rodada(con, rid, "v1-base")
    assert m["taxa_cacoete"] is not None and "copia_do_racional" in m
    assert "copia_do_racional" not in metricas.metricas_da_rodada(con, rid, "controle-sem-ficha")  # controle não tem racional
    assert metricas.metricas_da_rodada(con, rid, "controle-sem-ficha")["taxa_cacoete"] is not None
    con.close()


# --- exportação para juiz humano ---

def _exportar(tmp_path, semente=0):
    rid = _rodar(DoisJuizes(), juiz=None)
    saida = tmp_path / "pares.json"
    rc = exportar_pares.main(["--rodada", rid, "--pares", ",".join(PAR), "--saida", str(saida), "--semente", str(semente)])
    assert rc == 0
    return rid, saida, exportar_pares.caminho_do_gabarito(saida)


def test_exportar_gera_pares_cegos_e_gabarito_separado(tmp_path):
    rid, saida, gab = _exportar(tmp_path)
    assert gab.name == "pares.json.gabarito.json" and gab.is_file()
    pares = json.loads(saida.read_text(encoding="utf-8"))
    g = json.loads(gab.read_text(encoding="utf-8"))
    assert len(pares["pares"]) == 10 and set(g["gabarito"]) == {p["id"] for p in pares["pares"]}
    bruto = saida.read_text(encoding="utf-8").lower()
    for proibido in ("v1-base", "controle", "versao", "versão", "minimax", "custo", "painel", "rompante", "camadas", rid.lower()):
        assert proibido not in bruto, proibido
    for p in pares["pares"]:
        assert set(p) == {"id", "mensagens_anteriores", "situacao", "fala_1", "fala_2"}
        assert p["id"].startswith("p") and not any(v in p["id"] for v in ("v1", "ctl"))
    for pid, x in g["gabarito"].items():
        assert {x["versao_1"], x["versao_2"]} == set(PAR)
    assert len({x["versao_1"] for x in g["gabarito"].values()}) == 2  # a ordem é embaralhada


def test_exportar_ordem_depende_da_semente_e_o_gabarito_nunca_vai_nos_pares(tmp_path):
    _, s0, g0 = _exportar(tmp_path / "a")
    _, s1, g1 = _exportar(tmp_path / "b", semente=7)
    o0 = {p["situacao"]: p["fala_1"] for p in json.loads(s0.read_text(encoding="utf-8"))["pares"]}
    o1 = {p["situacao"]: p["fala_1"] for p in json.loads(s1.read_text(encoding="utf-8"))["pares"]}
    assert o0 != o1
    assert "gabarito" not in s0.read_text(encoding="utf-8")


def test_importar_votos_calcula_o_placar_humano(tmp_path):
    _, saida, gab = _exportar(tmp_path)
    pares = json.loads(saida.read_text(encoding="utf-8"))["pares"]
    g = json.loads(gab.read_text(encoding="utf-8"))
    votos = [{"id": p["id"], "voto": 1, "votante": "ana"} for p in pares] + [{"id": "inexistente", "voto": 1}, {"id": pares[0]["id"], "voto": 9}]
    r = importar_votos.calcular(votos, g)
    esperado_a = sum(1 for x in g["gabarito"].values() if x["versao_1"] == "controle-sem-ficha")  # a ordem alfabética do par
    placar = r["placares"]["controle-sem-ficha × v1-base"]["placar"]
    assert placar["n"] == 10 and placar["vitorias_a"] == esperado_a and placar["vitorias_a"] + placar["vitorias_b"] == 10
    assert r["descartados"] == 2 and r["votos_validos"] == 10
    assert r["concordancia_entre_votantes"] is None  # um votante só
    dois = votos[:10] + [{"id": p["id"], "voto": 2, "votante": "bia"} for p in pares]
    assert importar_votos.calcular(dois, g)["concordancia_entre_votantes"]["taxa"] == 0.0
    # pelo CLI
    v = tmp_path / "votos.json"
    v.write_text(json.dumps({"votos": votos[:10]}), encoding="utf-8")
    assert importar_votos.main(["--votos", str(v), "--gabarito", str(gab)]) == 0
