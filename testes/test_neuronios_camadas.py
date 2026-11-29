"""H16 e H17 (backend mock): lista v2, reaproveitamento de rótulos, inibição entre neurônios parecidos, camadas,
sinapses que aprendem sobre os neurônios, abas só no estado e a medição da ativação."""

import hashlib
import itertools
import json

import pytest

from conftest import rodar
from mente import ativacao, conceitos, estimativa, medir_neuronios as medir, pipeline, sinapses, versoes as vs
from mente.config import Config
from mente.erros import ErroMente, ErroTransporte
from mente.estado import EstadoConversa
from mente.mock import TransporteMock
from mente.vetores import cosseno

PERSONAS = ("dalva-manaus", "caio-recife", "helena-porto-alegre")
FALA = "A água já está batendo na porta."
FALAS = (FALA, "Meu pai faleceu na quarta-feira.", "Que horas a farmácia fecha no sábado?")


def _cfg(versao, **opcoes):
    cfg = vs.carregar(f"{versao}-dalva-manaus").config
    for chave, valor in opcoes.items():
        setattr(cfg, chave, valor)
    return cfg


def _decisoes(t, prefixo):
    return [c for c in t.registro if c["tipo"] == "decidir" and f"{prefixo}0" in c["perguntas"]]


_CACHES = itertools.count()


def _conversa(cfg, falas=FALAS, transporte=TransporteMock):
    t, estado, historico, saidas = transporte(), EstadoConversa(), [], []
    t.arquivo_cache_embeddings = f"embeddings-{next(_CACHES)}.db"  # cada conversa pede os seus vetores
    for fala in falas:
        r = rodar(pipeline.executar(t, cfg, fala, historico, estado=estado))
        historico += [("outro", fala), ("eu", r.texto_final)]
        saidas.append(r.para_dict())
    return t, estado, saidas


def _chamadas(t):
    """As chamadas sem depender da ordem em que as paralelas chegaram."""
    return sorted(json.dumps(c, ensure_ascii=False, sort_keys=True) for c in t.registro)


# ---------------- lista v2 ----------------
def test_lista_v2_tem_cerca_de_2000_conceitos_sem_duplicata_e_contem_a_v1():
    brutas = [l.strip() for l in conceitos.caminho_lista("v2").read_text(encoding="utf-8").splitlines()]
    palavras = [l for l in brutas if l and not l.startswith("#")]
    assert len(palavras) == len({p.casefold() for p in palavras}), "há conceito repetido"
    assert 1900 <= len(palavras) <= 2300
    assert set(conceitos.ler_lista("v1")) <= set(palavras)


@pytest.mark.parametrize("id_", ["v1", "v2"])
def test_grupos_cobrem_a_lista_inteira_na_ordem(id_):
    grupos = conceitos.ler_grupos(id_)
    assert [p for _, palavras in grupos for p in palavras] == conceitos.ler_lista(id_)
    nomes = [n for n, _ in grupos]
    assert len(set(nomes)) == len(nomes) and "sem grupo" not in nomes and all(p for _, p in grupos)
    assert len(grupos) >= (40 if id_ == "v2" else 10)


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    p = tmp_path / "conceitos"
    p.mkdir()
    (p / "lista-v1.txt").write_text("# cabeçalho\n\n# casa\nsofá\nboleto\n\n# gente\nchefe\nsofá\n", encoding="utf-8")
    (p / "lista-v2.txt").write_text("# casa\nsofá\nboleto\nrede\n# gente\nchefe\nvizinho\n", encoding="utf-8")
    monkeypatch.setenv("MENTE_CONCEITOS_DIR", str(p))
    return p


def test_nome_do_grupo_e_o_comentario_colado_na_palavra(pasta):
    assert conceitos.ler_grupos("v1") == [("casa", ["sofá", "boleto"]), ("gente", ["chefe"])]


# ---------------- reaproveitar rótulos ----------------
class DeVerdade(TransporteMock):
    """Mock que se apresenta como modelo de verdade, para o rótulo levar o nome do modelo."""

    sintetico = False


def test_rotular_v2_reaproveita_a_v1_sem_chamada(pasta):
    rodar(conceitos.rotular(DeVerdade(), "jev", "v1", data="2026-01-01"))
    antigo = conceitos.carregar_banco("v1")  # registra o hash, como numa rodada paga
    t = DeVerdade()
    r = rodar(conceitos.rotular(t, "jev", "v2", reaproveitar="v1"))
    assert r["estado"] == "completo" and r["reaproveitadas"] == 3 and r["novas"] == 2 and r["ja_rotuladas"] == 0
    assert sorted(c["estado"]["palavra_ou_expressao"] for c in t.registro) == ["rede", "vizinho"]
    novo = {i["palavra"]: i for i in conceitos.carregar_banco("v2").itens}
    for item in antigo.itens:
        copia = dict(novo[item["palavra"]])
        assert copia.pop("origem") == "conceitos-v1" and copia == item  # mesma carga, modelo e data
    assert "origem" not in novo["rede"]
    t2 = DeVerdade()  # retoma: nada a pagar nem a copiar
    r2 = rodar(conceitos.rotular(t2, "jev", "v2", reaproveitar="v1"))
    assert r2["ja_rotuladas"] == 5 and r2["reaproveitadas"] == 0 and not t2.registro


def test_rotulo_de_outro_modelo_ou_de_banco_alterado_nao_e_reaproveitado(pasta):
    with pytest.raises(ErroMente, match="falta conceitos-v1.json"):
        conceitos.itens_reaproveitaveis("v1", "jev")
    rodar(conceitos.rotular(DeVerdade(), "jev-antigo", "v1"))
    assert conceitos.itens_reaproveitaveis("v1", "jev-novo") == {}
    assert conceitos.itens_reaproveitaveis("v1", "mock") == {}  # nem o mock herda carga de verdade
    conceitos.carregar_banco("v1")
    arq = conceitos.caminho_banco("v1")
    corpo = json.loads(arq.read_text(encoding="utf-8"))
    arq.write_text(json.dumps({**corpo, "perguntas": ["outra"]}, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ErroMente, match="outras perguntas"):
        conceitos.itens_reaproveitaveis("v1", "jev-antigo")
    corpo["conceitos"][0]["carga"]["valencia"] = 0.123
    arq.write_text(json.dumps(corpo, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(conceitos.BancoAlterado):
        conceitos.itens_reaproveitaveis("v1", "jev-antigo")


def test_estimativa_da_v2_desconta_o_que_a_v1_ja_pagou(capsys):
    tudo = estimativa.estimar_rotulagem("v2")
    assert "reaproveitadas" not in tudo and tudo["chamadas"] == len(conceitos.ler_lista("v2"))
    assert conceitos.main(["estimar", "--id", "v2", "--reaproveitar", "v1"]) == 0
    resto = json.loads(capsys.readouterr().out)
    assert resto["reaproveitadas"] == 500 and resto["chamadas"] == tudo["chamadas"] - 500
    assert 0 < resto["total_usd"] < tudo["total_usd"] < 0.05


# ---------------- configuração e versões ----------------
@pytest.mark.parametrize("opcoes", [
    {"abas_inibir_parecidos": True},
    {"banco_conceitos": True, "abas_inibir_parecidos": True},  # só no modo "jev"
    {"banco_conceitos": True, "conceitos_camadas": True},
    {"abas_na_fala": False},
    {"abas_parecidos_amostra": 1}, {"camadas_minimo": 1.5}, {"camadas_grupos_max": 0}, {"camadas_exemplos": 0},
])
def test_combinacoes_invalidas_das_chaves_novas(opcoes):
    with pytest.raises(ValueError):
        Config(**opcoes)


def test_chaves_novas_desligadas_por_padrao():
    c = Config()
    assert c.abas_na_fala and not c.abas_inibir_parecidos and not c.conceitos_camadas


MUDANCAS = {
    "v9": ("v8", ["disparo_limiar", "sinapses_disparo", "sinapses_hebb", "sinapses_inibicao", "sinapses_persistencia"]),
    "v10": ("v8", ["conceitos_id"]),
    "v11": ("v10", ["abas_inibir_parecidos"]),
    "v12": ("v11", ["conceitos_camadas"]),
    "v13": ("v8", ["abas_na_fala"]),
}


@pytest.mark.parametrize("persona", PERSONAS)
@pytest.mark.parametrize("versao", sorted(MUDANCAS))
def test_versoes_novas_mudam_so_o_declarado(versao, persona):
    base, mudancas = MUDANCAS[versao]
    v = vs.carregar(f"{versao}-{persona}")
    assert v.base == f"{base}-{persona}" and v.persona_id == persona
    assert sorted(vs.diferencas(v.config, vs.carregar(v.base).config)) == mudancas


@pytest.mark.parametrize("nova,base,desligar", [
    ("v9", "v8", {"sinapses_hebb": False, "sinapses_persistencia": False, "sinapses_inibicao": False,
                  "sinapses_disparo": False}),
    ("v11", "v10", {"abas_inibir_parecidos": False}),
    ("v12", "v11", {"conceitos_camadas": False}),
    ("v13", "v8", {"abas_na_fala": True}),
])
def test_com_a_chave_desligada_a_versao_e_a_base(nova, base, desligar):
    t_nova, e_nova, s_nova = _conversa(_cfg(nova, **desligar), FALAS[:2])
    t_base, e_base, s_base = _conversa(_cfg(base), FALAS[:2])
    assert _chamadas(t_nova) == _chamadas(t_base)
    assert [(s["rompante"], s["fala"]) for s in s_nova] == [(s["rompante"], s["fala"]) for s in s_base]
    assert [s["abas_resumo"] for s in s_nova] == [s["abas_resumo"] for s in s_base]
    assert e_nova.sinapses == e_base.sinapses


# ---------------- inibição entre parecidos ----------------
def _cand(nome, ativacao_):
    return {"tipo": "conceito", "id": nome, "texto": nome, "ativacao": ativacao_, "intensidade": 0.5}


VETORES = {"luto": [1.0, 0.0, 0.0], "perda": [0.96, 0.28, 0.0], "morte": [0.99, 0.141, 0.0], "boleto": [0.0, 1.0, 0.0],
           "praia": [0.0, 0.0, 1.0]}
CANDS = [_cand("praia", 0.6), _cand("luto", 0.99), _cand("morte", 0.98), _cand("perda", 0.97), _cand("boleto", 0.7)]


def test_o_escolhido_abafa_os_parecidos():
    abas, abafados = ativacao.sem_parecidos(CANDS, 3, VETORES, 0.9)
    assert [a["id"] for a in abas] == ["luto", "boleto", "praia"]
    assert [(a["conceito"], a["por"]) for a in abafados] == [("morte", "luto"), ("perda", "luto")]
    assert all(a["pontuacao"] == a["ativacao"] for a in abas)


def test_abafado_nao_volta_para_completar_e_sem_corte_nada_muda():
    abas, abafados = ativacao.sem_parecidos(CANDS[:4], 4, VETORES, 0.9)
    assert [a["id"] for a in abas] == ["luto", "praia"] and len(abafados) == 2
    assert ativacao.sem_parecidos(CANDS, 4, VETORES, None) == (ativacao.mais_acesos(CANDS, 4), [])
    assert ativacao.sem_parecidos(CANDS, 4, {}, 0.9)[0] == ativacao.mais_acesos(CANDS, 4)


class Agrupados(TransporteMock):
    """Vetores de mentira em dois blocos: conceitos do mesmo bloco são quase iguais (há o que abafar)."""

    arquivo_cache_embeddings = "embeddings-blocos.db"

    async def _embedar_lote(self, modelo, textos):
        _, uso = await super()._embedar_lote(modelo, textos)
        vetores = []
        for texto in textos:
            h = hashlib.md5(texto.encode("utf-8")).digest()
            v = [0.0] * 5
            v[h[0] % 2], v[2 + h[1] % 3] = 1.0, 0.2
            vetores.append(v)
        return vetores, uso


def test_corte_e_relativo_ao_banco_e_sempre_o_mesmo():
    cfg = _cfg("v11")
    _, corte = rodar(ativacao.parecidos(TransporteMock(), cfg))
    assert corte is not None and corte == pytest.approx(rodar(ativacao.parecidos(TransporteMock(), cfg))[1], abs=1e-6)
    cfg.abas_parecidos_limiar = 4.0
    assert rodar(ativacao.parecidos(TransporteMock(), cfg))[1] > corte


def test_banco_sem_dispersao_nao_tem_corte(request):
    class Iguais(TransporteMock):
        async def _embedar_lote(self, modelo, textos):
            vetores, uso = await super()._embedar_lote(modelo, textos)
            return [vetores[0]] * len(textos), uso

    cfg = _cfg("v11", modelo_embedding="modelo-de-vetores-iguais")
    request.getfixturevalue("pasta")  # banco pequeno, só depois de carregar a versão (o hash dela inclui a lista)
    assert rodar(ativacao.parecidos(Iguais(), cfg))[1] is None


def test_abas_da_v11_nao_se_parecem_e_as_perguntas_sao_as_da_v10():
    cfg, t, t10 = _cfg("v11"), Agrupados(), TransporteMock()
    cfg.abas_parecidos_limiar = 0.5
    abafados = 0
    for fala in FALAS:
        abas, resumo = rodar(ativacao.abrir_abas(t, cfg, fala))
        rodar(ativacao.abrir_abas(t10, _cfg("v10"), fala))
        vetores, corte = rodar(ativacao.parecidos(t, cfg))
        for i, a in enumerate(abas):
            assert all(cosseno(vetores[a["id"]], vetores[b["id"]]) < corte for b in abas[:i])
        assert resumo["parecidos"]["corte"] == round(corte, 4) and len(resumo["parecidos"]["abafados"]) <= 10
        abafados += resumo["parecidos"]["n_abafados"]
    assert abafados > 0
    assert _chamadas(TransporteSo(t, "decidir")) == _chamadas(TransporteSo(t10, "decidir"))


class TransporteSo:
    def __init__(self, t, tipo):
        self.registro = [c for c in t.registro if c["tipo"] == tipo]


def test_aquecimento_da_v11_vetoriza_o_banco_e_o_da_v10_nao():
    for versao, esperado in (("v10", 0), ("v11", len(conceitos.ler_lista("v2")))):
        t = TransporteMock()
        t.arquivo_cache_embeddings = f"embeddings-{versao}.db"
        rodar(ativacao.aquecer(t, _cfg(versao, memorias="desligadas"), [FALA]))
        assert sum(len(c["textos"]) for c in t.registro if c["tipo"] == "embedar") == esperado


# ---------------- camadas ----------------
def test_temas_primeiro_e_so_os_neuronios_dos_temas_acesos():
    cfg, t = _cfg("v12", abas_inibir_parecidos=False), TransporteMock()
    abas, resumo = rodar(ativacao.abrir_abas(t, cfg, FALA))
    grupos = dict(conceitos.ler_grupos("v2"))
    temas, neuronios = _decisoes(t, "g"), _decisoes(t, "n")
    assert t.registro.index(temas[-1]) < t.registro.index(neuronios[0])
    assert sum(len(c["perguntas"]) for c in temas) == len(grupos)
    assert all(c["estado"] == {"mensagem_recebida": FALA} for c in temas + neuronios)
    acesos = [g["grupo"] for g in resumo["camadas"]["acesos"]]
    assert 1 <= len(acesos) <= cfg.camadas_grupos_max
    assert all(g["chance"] >= cfg.camadas_minimo for g in resumo["camadas"]["acesos"])
    esperados = sum(len(grupos[g]) for g in acesos)
    assert sum(len(c["perguntas"]) for c in neuronios) == esperados == resumo["camadas"]["neuronios"]
    assert esperados < len(conceitos.ler_lista("v2")) / 3
    de_dentro = {p for g in acesos for p in grupos[g]}
    assert abas and all(a["id"] in de_dentro for a in abas)


def test_nenhum_tema_aceso_nao_dispara_neuronio():
    cfg, t = _cfg("v12", camadas_minimo=1.0), TransporteMock()
    abas, resumo = rodar(ativacao.abrir_abas(t, cfg, FALA))
    assert abas == [] and resumo["acesos"] == 0 and resumo["camadas"]["neuronios"] == 0 and not _decisoes(t, "n")


def test_pergunta_do_tema_leva_exemplos_do_grupo_inteiro():
    assert ativacao.exemplos_do_grupo(list("abcdefgh"), 4) == ["a", "c", "e", "g"]
    assert ativacao.exemplos_do_grupo(["a", "b"], 6) == ["a", "b"]
    q = ativacao.perguntas_dos_grupos([("casa", ["sofá", "rede", "pia"])], 2)
    assert list(q) == ["g0"] and q["g0"]["type"] == "noul"
    assert '"casa"' in q["g0"]["instructions"] and "sofá, rede" in q["g0"]["instructions"]


# ---------------- sinapses sobre os neurônios ----------------
def test_v9_carrega_o_aprendido_de_um_turno_para_o_outro():
    t, estado, saidas = _conversa(_cfg("v9"))
    t8, estado8, _ = _conversa(_cfg("v8"))
    assert _chamadas(TransporteSo(t, "embedar")) == _chamadas(TransporteSo(t8, "embedar"))  # as peças não vetorizam nada
    assert [c["perguntas"] for c in _decisoes(t, "n")] == [c["perguntas"] for c in _decisoes(t8, "n")]
    assert estado.sinapses.get("pesos") and estado.sinapses.get("ativacao") and not estado8.sinapses
    rastros = [s["sinapses"] for s in saidas]
    assert rastros[0]["n_carregadas"] == 0 and rastros[1]["n_carregadas"] > 0
    assert all(len(s["abas"]) <= 4 for s in saidas)
    assert all(a["pontuacao"] == pytest.approx(a["ativacao"], abs=1e-4) for s in saidas for a in s["abas"])


def test_sinapses_com_neuronios_disputam_pela_ativacao():
    cfg = _cfg("v9", sinapses_hebb=False, sinapses_persistencia=False)
    comp = sinapses.Competicao(pontos=lambda c: c["ativacao"],
                               escolher=lambda cs, n: ativacao.mais_acesos([c for c in cs if c["ativacao"] > 0], n))
    acesos = [{**_cand(n, a), "intensidade": i} for n, a, i in (("calmo", 1.0, 0.0), ("medio", 0.8, 0.9), ("fraco", 0.1, 1.0))]
    abas, novo, rastro = sinapses.aplicar(cfg, acesos, {}, {}.get, comp)
    assert [a["id"] for a in abas] == ["calmo", "medio"] and novo == {}  # o fraco é zerado pela inibição entre concorrentes
    assert "parecidos" not in rastro


def test_sinapses_e_inibicao_de_parecidos_juntas():
    cfg = _cfg("v11", abas_parecidos_limiar=0.5, sinapses_hebb=True, sinapses_persistencia=True,
               sinapses_inibicao=True, sinapses_disparo=True, disparo_limiar=0.25)
    t, estado, saidas = _conversa(cfg, transporte=Agrupados)
    vetores, corte = rodar(ativacao.parecidos(t, cfg))
    assert estado.sinapses
    for s in saidas:
        abas = s["abas"]
        assert "parecidos" in s["abas_resumo"] and "parecidos" not in s["sinapses"]
        assert all(cosseno(vetores[a["id"]], vetores[b["id"]]) < corte for i, a in enumerate(abas) for b in abas[:i])
    assert sum(s["abas_resumo"]["parecidos"]["n_abafados"] for s in saidas) > 0


# ---------------- H17: abas só no estado ----------------
def test_v13_muda_o_painel_como_a_v8_e_nao_diz_as_abas_a_quem_fala():
    t, _, saidas = _conversa(_cfg("v13"), FALAS[:1])
    t8, _, saidas8 = _conversa(_cfg("v8"), FALAS[:1])
    assert _chamadas(TransporteSo(t, "decidir")) == _chamadas(TransporteSo(t8, "decidir"))
    a, a8 = saidas[0], saidas8[0]
    assert a["abas"] == a8["abas"] and a["abas"]
    assert a["painel_depois_das_abas"] == a8["painel_depois_das_abas"] != a["painel_antes_das_abas"]
    chats = [c["mensagens"] for c in t.registro if c["tipo"] == "chat"]
    chats8 = [c["mensagens"] for c in t8.registro if c["tipo"] == "chat"]
    assert len(chats) == len(chats8)
    diferentes = [(m, m8) for m, m8 in zip(chats, chats8) if m != m8]
    assert len(diferentes) == 1  # só o integrador
    dito, dito8 = diferentes[0][0][1]["content"], diferentes[0][1][1]["content"]
    assert "ABAS EM FOCO" in dito8 and "ABAS EM FOCO" not in dito
    inicio = dito8.index("\n\nABAS EM FOCO")
    fim = dito8.find("\n\nLIMITE DE COMPRIMENTO", inicio)
    assert dito == dito8[:inicio] + (dito8[fim:] if fim >= 0 else "")


# ---------------- medição ----------------
def test_amostra_e_fixa_e_na_ordem_das_baterias():
    a = medir.amostra(n=40)
    assert len(a) == 40 == len({m["mensagem"] for m in a}) and a == medir.amostra(n=40)
    assert a != medir.amostra(n=40, semente=1)
    todas = [m["mensagem"] for m in medir.amostra(n=10_000)]
    assert [todas.index(m["mensagem"]) for m in a] == sorted(todas.index(m["mensagem"]) for m in a)
    with pytest.raises(ErroMente):
        medir.amostra(n=0)


def test_medicao_no_mock_grava_o_relatorio_e_so_chama_a_ativacao(tmp_path, capsys, monkeypatch):
    t = TransporteMock()
    monkeypatch.setattr(medir, "criar_transporte", lambda *a: t)
    saida = tmp_path / "r.md"
    assert medir.main(["--mensagens", "3", "--saida", str(saida)]) == 0
    texto = saida.read_text(encoding="utf-8")
    assert "sintéticos" in texto and "| medida | v8 | v10 | v11 | v12 |" in texto
    for trecho in ("conceitos acesos por mensagem", "redundância", "conceitos distintos", "tempo por mensagem",
                   "custo por mensagem", "Abas por mensagem, lado a lado", "Temas acesos", "Abafados por semelhança"):
        assert trecho in texto
    assert {c["tipo"] for c in t.registro} == {"decidir", "embedar"}  # nenhum outro modelo
    assert all("n0" in c["perguntas"] or "g0" in c["perguntas"] for c in t.registro if c["tipo"] == "decidir")
    assert "3 de 3 mensagens" in capsys.readouterr().out


def test_medicao_resume_abas_redundancia_e_conceitos():
    carregadas = medir.carregar_versoes(["v8-dalva-manaus", "v12-dalva-manaus"], True)
    mensagens = medir.amostra(n=2)
    medida = rodar(medir.medir(TransporteMock(custo_por_chamada=0.001), carregadas, mensagens))
    r = medir.resumir(medida, carregadas)
    v8, v12 = r["v8-dalva-manaus"], r["v12-dalva-manaus"]
    assert v8["mensagens"] == 2 and v8["custo_por_mensagem_usd"] == pytest.approx(0.005)
    assert v12["custo_por_mensagem_usd"] <= 0.006 + 1e-9 and v12["temas_media"] >= 1
    assert v8["redundancia"] is not None and -1 <= v8["redundancia"] <= 1
    assert 0 < v8["distintos_nas_abas"] <= 8 and v8["distintos_acesos"] > v8["distintos_nas_abas"]
    assert v12["base"] is None  # a base (v11) não foi medida junto


def test_teto_interrompe_a_medicao_e_o_relatorio_diz():
    carregadas = medir.carregar_versoes(["v8-dalva-manaus"], True)
    t = TransporteMock(custo_por_chamada=0.001, teto_usd=0.007)
    medida = rodar(medir.medir(t, carregadas, medir.amostra(n=4)))
    assert medida["interrompida"] and medir.resumir(medida, carregadas)["v8-dalva-manaus"]["mensagens"] == 1
    params = {"backend": "mock", "teto": 0.007, "mensagens": 4, "bateria": "catalogo", "semente": 0}
    texto = medir.relatorio(medida, carregadas, params, True)
    assert "interrompida pelo teto" in texto and "não medida" in texto


def test_erro_de_uma_versao_fica_registrado_e_sai_do_resumo():
    class FalhaNosTemas(TransporteMock):
        async def decidir(self, modelo, estado, perguntas):
            if "g0" in perguntas:
                raise ErroTransporte("provedor fora do ar")
            return await super().decidir(modelo, estado, perguntas)

    carregadas = medir.carregar_versoes(["v8-dalva-manaus", "v12-dalva-manaus"], True)
    medida = rodar(medir.medir(FalhaNosTemas(), carregadas, medir.amostra(n=2)))
    r = medir.resumir(medida, carregadas)
    assert r["v12-dalva-manaus"] == {"mensagens": 0, "erros": 2} and r["v8-dalva-manaus"]["mensagens"] == 0
    assert "erro: ErroTransporte" in medir.relatorio(
        medida, carregadas, {"backend": "mock", "teto": None, "mensagens": 2, "bateria": "catalogo", "semente": 0}, True)


def test_medicao_paga_exige_teto_e_versao_sem_banco_e_recusada(capsys):
    assert medir.main(["--backend", "gateway"]) == 2
    assert medir.main(["--backend", "gateway", "--teto", "0"]) == 2
    assert medir.main(["--versoes", "v5-dalva-manaus", "--mensagens", "1"]) == 1
    assert "não tem banco de conceitos" in capsys.readouterr().err


def test_medicao_paga_para_antes_de_gastar_se_o_banco_nao_foi_rotulado(capsys, monkeypatch):
    if conceitos.caminho_banco("v2").is_file():
        pytest.skip("o banco v2 já foi rotulado")
    monkeypatch.setattr(medir, "criar_transporte", lambda *a: pytest.fail("não era para criar transporte"))
    assert medir.main(["--backend", "gateway", "--teto", "0.35"]) == 1
    assert "não rotulado" in capsys.readouterr().err


def test_estimativa_da_medicao(capsys):
    e = medir.estimar([f"{v}-dalva-manaus" for v in ("v8", "v10", "v11", "v12")], n=10)
    p = e["por_versao"]
    assert p["v8-dalva-manaus"]["chamadas"] == 50 and p["v10-dalva-manaus"]["chamadas"] == 210
    assert p["v12-dalva-manaus"]["chamadas"] <= 70 and p["v12-dalva-manaus"]["total_usd"] < p["v11-dalva-manaus"]["total_usd"] / 2
    assert p["v11-dalva-manaus"]["embeddings_usd"] > 0 == p["v10-dalva-manaus"]["embeddings_usd"]
    assert e["modelos_sem_preco_na_tabela"] == []
    assert medir.main(["--estimar", "--mensagens", "2", "--teto", "1"]) == 0
    assert "cabe no teto" in capsys.readouterr().out
