"""H14, sinapses que aprendem: as quatro peças, uma a uma, o estado da conversa, as versões v7, a bateria longas e os
relatórios (backend mock)."""

import copy
import dataclasses
import json

import pytest

from conftest import rodar
from mente import ativacao, bateria, comparar, db, estimativa, exportar_pares, metricas, pipeline, rodada, sinapses, versoes as vs
from mente.config import Config
from mente.estado import EstadoConversa
from mente.mock import TransporteMock
from mente.personagem import carregar_persona

PERSONAS = ("dalva-manaus", "caio-recife", "helena-porto-alegre")
CHAVES = ("sinapses_hebb", "sinapses_persistencia", "sinapses_inibicao", "sinapses_disparo")
A, B, C, D = "conceito:a", "conceito:b", "conceito:c", "conceito:d"


def _cfg(**kw) -> Config:
    return Config(banco_conceitos=True, **kw)


def _item(nome, ativ=0.0, intensidade=1.0):
    return {"tipo": "conceito", "id": nome, "texto": nome, "ativacao": ativ, "intensidade": intensidade, "valencia": 0.0,
            "sentimento": "morno", "via": "mensagem"}


def _banco(intensidades=None):
    intensidades = intensidades or {}

    def item_de(k):
        nome = k.split(":", 1)[1]
        return None if nome == "sumiu" else _item(nome, 0.0, intensidades.get(nome, 1.0))

    return item_de


def _turno(cfg, acesos, aprendido=None):
    return sinapses.aplicar(cfg, [_item(*x) for x in acesos], aprendido or {}, _banco())


def _nomes(abas):
    return [a["id"] for a in abas]


# ---------------- reforço (Hebb) ----------------
def test_o_que_acende_junto_se_reforca_na_proporcao_da_forca():
    cfg = _cfg(sinapses_hebb=True)
    _, novo, rastro = _turno(cfg, [("a", 0.8), ("b", 0.8), ("c", 0.4)])
    pesos = novo["pesos"]
    assert pesos[f"{A}|{B}"] == pytest.approx(cfg.hebb_taxa * cfg.hebb_teto)  # os dois no máximo do conjunto
    assert pesos[f"{A}|{C}"] == pytest.approx(cfg.hebb_taxa * 0.5 * cfg.hebb_teto)
    assert rastro["n_reforcadas"] == 3 and rastro["n_pesos"] == 3 and "ativacao" not in novo


def test_peso_tem_teto_esquece_e_e_apagado_abaixo_do_minimo():
    cfg = _cfg(sinapses_hebb=True, hebb_esquecimento=0.0)
    estado = {}
    for _ in range(40):
        _, estado, _ = _turno(cfg, [("a", 0.9), ("b", 0.9)], estado)
        assert estado["pesos"][f"{A}|{B}"] <= cfg.hebb_teto
    assert estado["pesos"][f"{A}|{B}"] == pytest.approx(cfg.hebb_teto, abs=1e-4)
    cfg = _cfg(sinapses_hebb=True, hebb_esquecimento=0.5)
    _, e1, _ = _turno(cfg, [("c", 0.9), ("d", 0.9)], {"pesos": {f"{A}|{B}": 0.4, f"{A}|{C}": 0.03}})
    assert e1["pesos"][f"{A}|{B}"] == pytest.approx(0.2)  # não acendeu: só esquece
    assert f"{A}|{C}" not in e1["pesos"]  # 0,015 fica abaixo de hebb_minimo


def test_quem_acende_empurra_o_parceiro_aprendido_um_passo_so():
    cfg = _cfg(sinapses_hebb=True, hebb_esquecimento=0.0)
    aprendido = {"pesos": {f"{A}|{B}": 0.5, f"{B}|{C}": 0.8}}
    abas, novo, rastro = _turno(cfg, [("a", 0.6)], aprendido)
    assert _nomes(abas) == ["a", "b"]  # c é parceiro de b, que não foi aceso pela mensagem
    b = abas[1]
    assert b["ativacao"] == pytest.approx(0.3) and b["via"] == "associação aprendida com: a"
    assert rastro["abas"][1]["associada"] == {"com": A, "peso": 0.5, "empurrao": 0.3} and rastro["abas"][1]["mensagem"] == 0
    assert rastro["pela_historia"] == {"entraram": [B], "sairam": []} == rastro["contra_as_fixas"]
    assert novo["pesos"] == aprendido["pesos"] and rastro["n_reforcadas"] == 0  # o empurrado não reforça o próprio peso


def test_empurrao_soma_sem_passar_de_um_e_chave_que_sumiu_e_ignorada():
    cfg = _cfg(sinapses_hebb=True, hebb_teto=1.0)
    abas, _, _ = _turno(cfg, [("a", 0.9), ("b", 0.5)], {"pesos": {f"{A}|{B}": 1.0, f"{A}|conceito:sumiu": 1.0}})
    assert _nomes(abas) == ["b", "a"] or _nomes(abas) == ["a", "b"]
    por_nome = {a["id"]: a["ativacao"] for a in abas}
    assert por_nome["b"] == pytest.approx(0.5 + 0.5 * 0.9) and por_nome["a"] == pytest.approx(0.9 + 0.1 * 0.5)


# ---------------- persistência ----------------
def test_ativacao_passa_ao_turno_seguinte_decai_e_apaga():
    cfg = _cfg(sinapses_persistencia=True, persistencia_decaimento=0.5, persistencia_minimo=0.1)
    _, e1, _ = _turno(cfg, [("a", 0.8)])
    assert e1 == {"ativacao": {A: 0.8}}
    abas, e2, r2 = _turno(cfg, [("b", 0.3)], e1)
    assert _nomes(abas) == ["a", "b"] and abas[0]["ativacao"] == pytest.approx(0.4)
    assert abas[0]["via"] == "carregada de turnos anteriores" and r2["pela_historia"]["entraram"] == [A]
    assert e2["ativacao"] == {A: 0.4, B: 0.3}
    abas, e3, _ = _turno(cfg, [], e2)
    assert _nomes(abas) == ["a", "b"] and e3["ativacao"] == {A: 0.2}  # b: 0,15 não valeria 0,1 no turno seguinte
    abas, e4, _ = _turno(cfg, [], e3)
    assert abas[0]["ativacao"] == pytest.approx(0.1) and e4 == {}
    assert _turno(cfg, [], e4)[0] == []


def test_o_que_volta_a_acender_soma_com_o_resto():
    cfg = _cfg(sinapses_persistencia=True)
    abas, _, rastro = _turno(cfg, [("a", 0.5)], {"ativacao": {A: 0.8}})
    assert abas[0]["ativacao"] == pytest.approx(0.5 + 0.5 * 0.4) and abas[0]["via"] == "mensagem"
    assert rastro["abas"][0]["carregada"] == 0.4


def test_persistencia_guarda_so_os_mais_fortes():
    cfg = _cfg(sinapses_persistencia=True, persistencia_max=2)
    _, e, _ = sinapses.aplicar(cfg, [_item("a", 0.9, 0.1), _item("b", 0.5), _item("c", 0.4)], {}, _banco())
    assert list(e["ativacao"]) == [B, C]


def test_o_empurrao_do_peso_nao_se_acumula_entre_turnos():
    cfg = _cfg(sinapses_persistencia=True, sinapses_hebb=True)
    _, e, _ = _turno(cfg, [("a", 0.8)], {"pesos": {f"{A}|{B}": 0.8}})
    assert list(e["ativacao"]) == [A]


# ---------------- inibição e limiar ----------------
def test_o_forte_abafa_o_fraco():
    cfg = _cfg(sinapses_inibicao=True, inibicao_forca=0.5)
    abas, novo, rastro = _turno(cfg, [("a", 0.9), ("b", 0.6), ("c", 0.2)])
    assert _nomes(abas) == ["a", "b"] and novo == {}
    assert abas[0]["ativacao"] == 0.9  # o mais forte não perde nada
    assert abas[1]["ativacao"] == pytest.approx(0.6 - 0.5 * 0.3)
    assert rastro["n_abafadas"] == 1 and rastro["abafadas"] == [C] and rastro["contra_as_fixas"]["sairam"] == [C]
    assert rastro["pela_historia"] == {"entraram": [], "sairam": []}


def test_o_carregado_fraco_tambem_e_abafado():
    cfg = _cfg(sinapses_inibicao=True, sinapses_persistencia=True, inibicao_forca=0.5)
    abas, e, _ = _turno(cfg, [("a", 0.9)], {"ativacao": {B: 0.4}})
    assert _nomes(abas) == ["a"] and list(e["ativacao"]) == [A]


def test_so_vira_aba_o_que_passa_do_limiar():
    cfg = _cfg(sinapses_disparo=True, disparo_limiar=0.3)
    abas, _, rastro = sinapses.aplicar(cfg, [_item("a", 0.8), _item("b", 0.8, 0.3), _item("c", 0.3)], {}, _banco())
    assert _nomes(abas) == ["a", "c"] and rastro["cortadas_pelo_limiar"] == [B]
    abas, _, rastro = _turno(cfg, [("a", 0.1), ("b", 0.2)])
    assert abas == [] and rastro["cortadas_pelo_limiar"] == [B, A]


def test_nunca_passa_de_abas_n():
    cfg = _cfg(**{c: True for c in CHAVES})
    estado = {}
    for t in range(6):
        abas, estado, _ = _turno(cfg, [(f"n{t}-{i}", 0.7) for i in range(9)], estado)
        assert len(abas) == cfg.abas_n


def test_nao_altera_o_que_recebe_e_o_estado_sobrevive_a_ida_e_volta_em_json():
    cfg = _cfg(**{c: True for c in CHAVES})
    _, e1, _ = _turno(cfg, [("a", 0.8), ("b", 0.7)])
    acesos = [_item("c", 0.6), _item("a", 0.2)]
    antes_a, antes_e = copy.deepcopy(acesos), copy.deepcopy(e1)
    um = sinapses.aplicar(cfg, acesos, e1, _banco())
    assert acesos == antes_a and e1 == antes_e
    assert sinapses.aplicar(cfg, acesos, json.loads(json.dumps(e1)), _banco()) == um


# ---------------- configuração e versões ----------------
def test_chaves_desligadas_por_padrao_e_exigem_o_banco():
    c = Config()
    assert not any(getattr(c, k) for k in CHAVES) and not c.sinapses_ligadas
    for k in CHAVES:
        assert _cfg(**{k: True}).sinapses_ligadas
        with pytest.raises(ValueError, match="banco_conceitos"):
            Config(**{k: True})
    for ruim in ({"hebb_teto": 1.5}, {"persistencia_decaimento": -0.1}, {"disparo_limiar": 2}, {"hebb_conjunto": 1},
                 {"inibicao_forca": -1}, {"persistencia_max": 0}):
        with pytest.raises(ValueError):
            _cfg(**ruim)


@pytest.mark.parametrize("persona", PERSONAS)
def test_v7_liga_as_quatro_pecas_sobre_a_v6(persona):
    v = vs.carregar(f"v7-{persona}")
    assert v.base == f"v6-{persona}" and v.persona_id == persona and v.controle == f"controle-{persona}"
    assert v.muda == sorted(CHAVES) == sorted(vs.diferencas(v.config, vs.carregar(v.base).config))
    assert all(getattr(v.config, k) for k in CHAVES) and v.hipotese["refuta_se"] and "H14" in v.hipotese["hipotese"]
    # os parâmetros estão escritos no arquivo: mudar um padrão no código não muda a versão registrada
    nomes = [f.name for f in dataclasses.fields(Config)
             if f.name.startswith(("hebb_", "persistencia_", "inibicao_", "disparo_"))]
    assert len(nomes) == 11 and set(nomes) <= set(v.dados["config"])


# ---------------- pipeline e estado da conversa ----------------
def _conversa(cfg, msgs):
    t, estado, hist, saida = TransporteMock(), EstadoConversa(), [], []
    for m in msgs:
        r = rodar(pipeline.executar(t, cfg, m, hist, estado=estado))
        hist += [("outro", m), ("eu", r.texto_final)]
        d = r.para_dict()
        d.pop("tempos_s")
        saida.append(d)
    return t, estado, saida


def _msgs(id_="l-agua"):
    return next(i for i in bateria.carregar("longas") if i.id == id_).turnos


def test_com_as_quatro_chaves_desligadas_a_v7_e_a_v6():
    v7 = vs.carregar("v7-dalva-manaus").config
    for k in CHAVES:
        setattr(v7, k, False)
    t7, e7, s7 = _conversa(v7, _msgs()[:6])
    t6, e6, s6 = _conversa(vs.carregar("v6-dalva-manaus").config, _msgs()[:6])
    assert json.dumps(s7, ensure_ascii=False) == json.dumps(s6, ensure_ascii=False)
    assert e7.para_dict() == e6.para_dict() and "sinapses" not in e7.para_dict() and e7.sinapses == {}
    assert all("sinapses" not in d for d in s7)
    for t in (t7, t6):  # o cache já guardou os embeddings da primeira conversa; o resto tem de ser igual
        t.registro = [r for r in t.registro if r["tipo"] != "embedar"]
    assert t7.registro == t6.registro


@pytest.mark.parametrize("chave", CHAVES)
def test_cada_peca_roda_sozinha_no_pipeline(chave):
    cfg = vs.carregar("v6-dalva-manaus").config
    setattr(cfg, chave, True)
    _, estado, saida = _conversa(cfg, _msgs()[:5])
    assert [k for k, v in saida[-1]["sinapses"]["pecas"].items() if v] == [chave.removeprefix("sinapses_")]
    esperado = {"sinapses_hebb": {"pesos"}, "sinapses_persistencia": {"ativacao"}}.get(chave, set())
    assert set(estado.sinapses) == esperado
    for d in saida:
        s = d["sinapses"]
        if chave != "sinapses_persistencia":
            assert s["n_carregadas"] == 0
        if chave != "sinapses_hebb":
            assert s["n_associadas"] == s["n_reforcadas"] == s["n_pesos"] == 0
        if chave != "sinapses_inibicao":
            assert s["n_abafadas"] == 0
        if chave != "sinapses_disparo":
            assert s["cortadas_pelo_limiar"] == []
        if chave in ("sinapses_inibicao", "sinapses_disparo"):  # não dependem de turnos anteriores
            assert s["pela_historia"] == {"entraram": [], "sairam": []}


@pytest.mark.parametrize("persona", PERSONAS)
def test_v7_aprende_na_conversa_sem_chamada_a_mais(persona):
    cfg = vs.carregar(f"v7-{persona}").config
    msgs = _msgs()
    t, estado, saida = _conversa(cfg, msgs)
    assert estado.sinapses["pesos"] and estado.sinapses["ativacao"]
    assert saida[0]["sinapses"]["pela_historia"] == {"entraram": [], "sairam": []}  # nada aprendido ainda
    assert any(d["sinapses"]["n_associadas"] for d in saida[1:]) and any(d["sinapses"]["n_carregadas"] for d in saida[1:])
    assert any(d["sinapses"]["pela_historia"]["entraram"] for d in saida[1:])
    chamadas_de_aba = [r for r in t.registro if r["tipo"] == "decidir" and "ideia_em_foco" in r["estado"]]
    assert len(chamadas_de_aba) == sum(len(d["abas"]) for d in saida) <= cfg.abas_n * len(msgs)
    assert all(len(d["abas"]) <= cfg.abas_n for d in saida)
    assert all("aprendizado" not in d["abas_resumo"] for d in saida)
    json.dumps(saida, ensure_ascii=False)


def test_as_abas_fixas_do_rastro_sao_as_que_a_v6_abre():
    msgs = _msgs()[:8]
    _, _, s7 = _conversa(vs.carregar("v7-dalva-manaus").config, msgs)
    _, _, s6 = _conversa(vs.carregar("v6-dalva-manaus").config, msgs)
    for a, b in zip(s7, s6):
        assert a["sinapses"]["abas_fixas"] == [f"{x['tipo']}:{x['id']}" for x in b["abas"]]
    # o racional não recebe nada das abas: no primeiro turno as duas versões mandam o mesmo prompt
    assert s7[0]["rascunho"] == s6[0]["rascunho"]


def test_estado_vai_e_volta_e_a_conversa_continua_igual():
    cfg = vs.carregar("v7-dalva-manaus").config
    msgs = _msgs()[:6]
    _, _, direto = _conversa(cfg, msgs)
    estado, hist = EstadoConversa(), []
    for m, esperado in zip(msgs, direto):
        estado = EstadoConversa.de_dict(json.loads(json.dumps(estado.para_dict())))  # como a API guarda a conversa
        r = rodar(pipeline.executar(TransporteMock(), cfg, m, hist, estado=estado))
        hist += [("outro", m), ("eu", r.texto_final)]
        assert r.para_dict()["sinapses"] == esperado["sinapses"]


def test_aprende_so_quando_o_turno_termina_e_nao_duas_vezes():
    cfg = vs.carregar("v7-dalva-manaus").config
    t, estado = TransporteMock(), EstadoConversa()
    a = rodar(pipeline.analisar(t, cfg, _msgs()[1], estado=estado))
    assert estado.sinapses == {} and a.sinapses_depois
    rodar(pipeline.falar(t, cfg, a, estado))
    um = copy.deepcopy(estado.sinapses)
    rodar(pipeline.falar(t, cfg, a, estado))
    assert estado.sinapses == um == a.sinapses_depois


def test_item_guardado_que_nao_existe_mais_e_ignorado():
    cfg = vs.carregar("v7-dalva-manaus").config
    estado = EstadoConversa(sinapses={"ativacao": {"memoria:zz": 0.9, "conceito:não existe": 0.9},
                                      "pesos": {"conceito:não existe|memoria:zz": 0.8}})
    r = rodar(pipeline.executar(TransporteMock(), cfg, _msgs()[1], estado=estado))
    assert not [a for a in r.analise.abas if a["id"] in ("zz", "não existe")]


def test_buscador_devolve_o_item_sem_ativacao():
    cfg = vs.carregar("v7-dalva-manaus").config
    t = TransporteMock()

    async def cenario():
        espaco, _ = await ativacao.espaco_de_conceitos(t, cfg)
        return ativacao.buscador(espaco, await ativacao.espaco_de_memorias(t, cfg)), espaco

    item_de, espaco = rodar(cenario())
    m = item_de("memoria:d1")
    assert m["ativacao"] == 0.0 and m["texto"] == carregar_persona("dalva-manaus")["memorias"][0]["texto"] and m["quando"]
    assert item_de(f"conceito:{espaco.itens[0]['palavra']}")["tipo"] == "conceito" and item_de("memoria:x") is None


# ---------------- bateria longas ----------------
def test_longas_tem_conversas_compridas_com_assuntos_que_voltam():
    itens = bateria.carregar("longas")
    assert len(itens) >= 4 and len({i.id for i in itens}) == len(itens)
    ids = {p: {m["id"] for m in carregar_persona(p)["memorias"]} for p in PERSONAS}
    for i in itens:
        assert i.familia == "conversa longa" and len(i.turnos) >= 15 and len(i.memorias) == len(i.turnos)
        assert len(i.retornos) >= 5 and max(t - o for t, o in i.retornos.items()) >= 10
        assert min(t - o for t, o in i.retornos.items()) >= 5
        assert all(i.retorno(t - 1) == o for t, o in i.retornos.items()) and i.retorno(0) is None
        for turno in i.memorias:
            assert set(turno) == set(PERSONAS)
            for p, ms in turno.items():
                assert set(ms) <= ids[p], (i.id, p, ms)
    outras = {i.id for i in bateria.carregar("todas,catalogo")}
    assert not outras & {i.id for i in itens}
    assert len(bateria.carregar("catalogo,longas")) == len(bateria.carregar("catalogo")) + len(itens)


def test_retorno_fora_da_conversa_e_recusado(tmp_path, monkeypatch):
    from mente.erros import ErroMente

    (tmp_path / "longas.json").write_text(json.dumps([{"id": "x", "familia": "f", "turnos": ["a", "b"],
                                                       "retornos": {"2": 2}}]), encoding="utf-8")
    monkeypatch.setenv("MENTE_TESTES_DIR", str(tmp_path))
    with pytest.raises(ErroMente, match="retorno"):
        bateria.carregar("longas")


# ---------------- rodada, métricas, caderno, comparação, exportação, estimativa ----------------
def _sem_tempos(execs):
    saida = {}
    for e in execs:
        d = dict(e["resultado"])
        d.pop("tempos_s")
        saida[(e["versao_id"], e["item_id"], e["turno"])] = json.dumps(d, ensure_ascii=False, sort_keys=True)
    return saida


def test_rodada_longas_em_paralelo_reproduz_a_em_serie_com_metricas_e_caderno():
    versoes = ["v6-dalva-manaus", "v7-dalva-manaus"]
    resultados = []
    for paralelo in (1, 8):
        rid = rodada.criar_rodada(versoes, "longas", 1, None, "mock", "nenhum", "nenhum")
        r = rodar(rodada.rodar(rid, paralelo=paralelo))
        assert r["estado"] == "concluida" and r["progresso"] == "120/120", r["erro"]
        con = db.conectar()
        resultados.append(_sem_tempos(db.execucoes(con, rid)))
        con.close()
    assert resultados[0] == resultados[1]

    con = db.conectar()
    m7 = metricas.metricas_da_rodada(con, rid, "v7-dalva-manaus")
    m6 = metricas.metricas_da_rodada(con, rid, "v6-dalva-manaus")
    novas = [k for k in m7 if k.startswith("sinapses_")]
    assert len(novas) == 10 and all(m7[k] is not None for k in novas) and not [k for k in m6 if k.startswith("sinapses_")]
    assert m7["sinapses_pesos_reforcados_por_turno"] > 0 and m7["sinapses_abas_carregadas_por_turno"] > 0
    assert m7["sinapses_taxa_abas_mudadas_pela_historia"] > 0
    assert m6["taxa_memoria_relevante_nos_retornos"] is not None and m7["taxa_memoria_relevante_nos_retornos"] is not None

    v = comparar.comparar("v7-dalva-manaus", "v6-dalva-manaus", rid, con)["veredito_da_ficha"]
    assert v["dono"] == "v7-dalva-manaus" and v["contra"] == "v6-dalva-manaus" and not v["confirma_se"]
    assert v["refuta_se"][0]["observado"] == m7["sinapses_taxa_abas_mudadas_pela_historia"]
    assert v["resultado"] in ("refuta", "inconclusivo")  # a máquina nunca confirma: falta o voto humano

    cegos, gab = exportar_pares.exportar(rid, [("v7-dalva-manaus", "v6-dalva-manaus")], 0, con, so_retornos=True)
    retornos = sum(len(i.retornos) for i in bateria.carregar("longas"))
    assert len(cegos["pares"]) == len(gab["gabarito"]) == retornos
    todos, _ = exportar_pares.exportar(rid, [("v7-dalva-manaus", "v6-dalva-manaus")], 0, con)
    assert len(todos["pares"]) == 60
    con.close()

    texto = (db.pasta_saidas() / f"caderno-{rid}.md").read_text(encoding="utf-8")
    for trecho in ("**retorno** ao assunto do turno", "sinapses que aprendem", "ativação carregada de turnos anteriores",
                   "associações aprendidas que empurraram", "pesos reforçados neste turno", "inibição e limiar",
                   "abas que mudaram contra as ligações fixas", "abas que mudaram por causa dos turnos anteriores",
                   "## Sinapses que aprendem"):
        assert trecho in texto, trecho


def test_estimativa_da_v7_e_o_teto_da_v6():
    e = estimativa.estimar(["v6-dalva-manaus", "v7-dalva-manaus"], "longas", 1, "nenhum", "nenhum")
    v6, v7 = e["por_versao_usd"]["v6-dalva-manaus"], e["por_versao_usd"]["v7-dalva-manaus"]
    assert e["juiz_usd"] == 0 and v7 == pytest.approx(v6, rel=0.02)
