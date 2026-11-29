"""Entrega 2 no pipeline: isolamento (racional, detector, controle), paralelismo, versões, bateria, rodada e relatórios."""

import json

import pytest

from conftest import rodar
from mente import bateria, caderno, comparar, db, estimativa, integrador, metricas, pipeline, rodada, versoes as vs
from mente.estado import EstadoConversa
from mente.mock import TransporteMock
from mente.personagem import carregar_persona
from mente.racional_informado import INSTRUCAO_AFETIVA

PERSONAS = ("dalva-manaus", "caio-recife", "helena-porto-alegre")
MSG = "A enchente levou a casa da minha tia, perdi tudo na chuva e meu pai não voltou do rio."


def _chats(t, papel):
    return [r["mensagens"] for r in t.registro if r["tipo"] == "chat" and f"PAPEL: {papel}" in r["mensagens"][0]["content"]]


def _texto(msgs):
    return "\n".join(m["content"] for m in msgs)


def _turno(id_, msg=MSG, estado=None, atrasos=None, cfg=None, **kw):
    t = TransporteMock(atrasos=atrasos)
    res = rodar(pipeline.executar(t, cfg or vs.carregar(id_).config, msg, estado=estado or EstadoConversa(), **kw))
    return t, res


# ---------------- as versões novas ----------------
@pytest.mark.parametrize("persona", PERSONAS)
@pytest.mark.parametrize("prefixo,base,muda", [
    ("v5s", "v5", ["limite_comprimento"]), ("v5c", "v5s", ["racional_ve_painel"]), ("v5a", "v5s", ["pauta_afetiva"]), ("v6m", "v5", ["memorias_busca"]),
    ("v6ms", "v5s", ["memorias_busca"]), ("v6", "v6m", ["banco_conceitos"]), ("v6s", "v6", ["limite_comprimento"]),
    ("v6t", "v6s", ["memoria_uso"]),
])
def test_cadeia_das_versoes_da_entrega_2(persona, prefixo, base, muda):
    v = vs.carregar(f"{prefixo}-{persona}")
    assert v.base == f"{base}-{persona}" and v.muda == muda and v.controle == f"controle-{persona}" and v.persona_id == persona
    assert sorted(vs.diferencas(v.config, vs.carregar(v.base).config)) == muda
    assert v.hipotese["confirma_se"] and v.hipotese["refuta_se"]


@pytest.mark.parametrize("persona", PERSONAS)
def test_v6s_isola_o_banco_contra_a_v6ms(persona):
    a, b = vs.carregar(f"v6s-{persona}"), vs.carregar(f"v6ms-{persona}")
    assert vs.diferencas(a.config, b.config) == ["banco_conceitos"] and a.hipotese["compara_com"] == b.id


# ---------------- isolamento ----------------
@pytest.mark.parametrize("persona", PERSONAS)
def test_o_racional_ve_na_v6_o_mesmo_que_na_v6m_e_nada_das_abas(persona):
    tm, rm = _turno(f"v6ms-{persona}")
    t6, r6 = _turno(f"v6s-{persona}")
    assert r6.analise.abas, "o caso de teste precisa acender abas"
    assert _chats(t6, "racional") == _chats(tm, "racional")
    texto = _texto(_chats(t6, "racional")[0])
    assert "ABAS EM FOCO" not in texto and "ideia_em_foco" not in texto and "lembrança" not in texto.lower()
    for m in carregar_persona(persona)["memorias"]:  # nem a memória escolhida nem as candidatas
        assert m["texto"] not in texto
    # o painel que ele lê é o da mensagem, não o misturado
    antes, depois = r6.analise.painel_mensagem, r6.analise.painel
    assert antes.vetor() != depois.vetor() and antes.para_texto() in texto
    if depois.para_texto() != antes.para_texto():
        assert depois.para_texto() not in texto
    assert antes.vetor() == rm.analise.painel.vetor()


def test_painel_final_e_a_mistura_e_chega_ao_detector_e_ao_integrador():
    t, res = _turno("v6s-dalva-manaus")
    a = res.analise
    cfg = vs.carregar("v6s-dalva-manaus").config
    esperado = a.misturar_com_as_abas(a.painel_cru, cfg.alfa_abas)  # sem humor acumulado no primeiro turno
    assert a.painel.vetor() == pytest.approx(esperado.vetor())
    integr = _texto(_chats(t, "integrador")[0])
    assert a.painel.para_texto() in integr and "ABAS EM FOCO" in integr and "MEMÓRIAS QUE ACENDERAM" in integr
    for aba in a.abas:
        assert aba["texto"][:30] in integr and aba["sentimento"] in integr
        assert f"{aba['pontuacao']:.4f}" not in integr  # nome e sentimento, sem as notas
    det = [r for r in t.registro if r["tipo"] == "decidir" and "resposta_candidata" in r["estado"]]
    assert [set(r["estado"]) for r in det] == [{"mensagem_recebida", "resposta_candidata"}]
    d = res.para_dict()
    assert d["painel_antes_das_abas"] != d["painel_depois_das_abas"] and len(d["abas"]) == len(a.abas)
    assert d["memoria_busca"]["candidatas"] and "painel" in d["abas"][0] and d["abas_resumo"]["banco_sha256"]


def test_o_humor_acumula_so_a_mensagem_e_o_racional_continua_igual_no_turno_seguinte():
    e1, e2 = EstadoConversa(), EstadoConversa()
    _, r1 = _turno("v6ms-dalva-manaus", estado=e1)
    _, r2 = _turno("v6s-dalva-manaus", estado=e2)
    assert r1.humor_depois == pytest.approx(r2.humor_depois)
    t1, _ = _turno("v6ms-dalva-manaus", "E agora?", estado=e1)
    t2, _ = _turno("v6s-dalva-manaus", "E agora?", estado=e2)
    assert _chats(t1, "racional") == _chats(t2, "racional")


def test_reavaliacao_com_abas_leva_ao_racional_so_o_painel_da_mensagem():
    cfg = vs.carregar("v6s-dalva-manaus").config
    cfg.reavaliacao, cfg.alfa_abas, cfg.limiar_conflito = "instinto", 1.0, 0.0
    t, res = _turno("", cfg=cfg)
    from mente import conflito

    nota = conflito.contra_outro_painel(res.analise.nota, res.analise.painel_mensagem, cfg)
    revisao = _texto(_chats(t, "racional")[1])
    assert nota.para_texto() in revisao and "ABAS EM FOCO" not in revisao
    assert res.reavaliado


def test_sem_abas_acesas_o_painel_e_o_da_mensagem_e_o_integrador_nao_ve_a_secao():
    cfg = vs.carregar("v6s-dalva-manaus").config
    cfg.abas_limiar = 1e9
    t, res = _turno("", cfg=cfg)
    assert res.analise.abas == [] and res.analise.painel.vetor() == res.analise.painel_mensagem.vetor()
    assert "ABAS EM FOCO" not in _texto(_chats(t, "integrador")[0])


def test_versoes_sem_banco_nao_embedam_nem_ganham_campos_novos():
    t, res = _turno("v5s-dalva-manaus")
    assert not [r for r in t.registro if r["tipo"] == "embedar"]
    d = res.para_dict()
    assert "abas" not in d and "memoria_busca" not in d and "ABAS" not in _texto(_chats(t, "integrador")[0])


def test_controle_nao_recebe_abas_nem_busca_vetorial():
    t, res = _turno("controle-dalva-manaus")
    assert [r["tipo"] for r in t.registro] == ["chat"] and "ABAS" not in _texto(t.registro[0]["mensagens"])


def test_sensibilidade_neutra_nao_leva_abas():
    t, _ = _turno("v6s-dalva-manaus", sensibilidade=True)
    neutra = _texto(_chats(t, "integrador")[1])
    assert "ABAS EM FOCO" not in neutra and "MEMÓRIAS" not in neutra


# ---------------- paralelismo ----------------
class Lento(TransporteMock):
    """Marca o instante de início de cada chamada de decisão e de chat."""

    def __init__(self, atraso_extra_da_aba: float = 0.0, **kw):
        super().__init__(**kw)
        self.eventos = []
        self.atraso_extra_da_aba = atraso_extra_da_aba

    async def decidir(self, modelo, estado, perguntas):
        import time

        tipo = "aba" if "ideia_em_foco" in estado else "memoria" if "memoria" in perguntas else "outro"
        self.eventos.append((tipo, "inicio", time.perf_counter()))
        r = await super().decidir(modelo, estado, perguntas)
        if tipo == "aba":
            import asyncio

            await asyncio.sleep(self.atraso_extra_da_aba)
        self.eventos.append((tipo, "fim", time.perf_counter()))
        return r

    async def chat(self, modelo, mensagens, **kw):
        import time

        papel = "racional" if "PAPEL: racional" in mensagens[0]["content"] else "outro"
        self.eventos.append((papel, "inicio", time.perf_counter()))
        r = await super().chat(modelo, mensagens, **kw)
        self.eventos.append((papel, "fim", time.perf_counter()))
        return r


def test_abas_rodam_em_paralelo_entre_si_e_com_o_racional():
    cfg = vs.carregar("v6s-dalva-manaus").config
    t = Lento(0.2, atrasos={"decidir": 0.1, "racional": 0.4})
    res = rodar(pipeline.executar(t, cfg, MSG, estado=EstadoConversa()))
    ini = {k: [x[2] for x in t.eventos if x[0] == k and x[1] == "inicio"] for k in ("aba", "racional")}
    fim = {k: [x[2] for x in t.eventos if x[0] == k and x[1] == "fim"] for k in ("aba", "racional")}
    assert len(ini["aba"]) == len(res.analise.abas) >= 2
    assert max(ini["aba"]) < min(fim["aba"])  # todas as abas juntas, não uma depois da outra
    assert min(ini["aba"]) < fim["racional"][0] and ini["racional"][0] < min(fim["aba"])  # sobrepostas ao racional
    tempos = res.tempos
    assert tempos["abas"] < tempos["racional"]  # terminam enquanto o racional ainda pensa: não somam latência em série


def test_racional_cego_comeca_sem_esperar_memoria_nem_abas():
    cfg = vs.carregar("v6s-dalva-manaus").config
    cfg.racional_ve_painel = False
    t = Lento(atrasos={"decidir": 0.15})
    rodar(pipeline.executar(t, cfg, MSG, estado=EstadoConversa()))
    primeiro_fim = min(x[2] for x in t.eventos if x[0] == "memoria" and x[1] == "fim")
    assert next(x[2] for x in t.eventos if x[0] == "racional" and x[1] == "inicio") < primeiro_fim


def test_erro_numa_aba_derruba_o_turno_sem_tarefa_solta():
    class Quebra(TransporteMock):
        async def decidir(self, modelo, estado, perguntas):
            if "ideia_em_foco" in estado:
                from mente.erros import ErroTransporte

                raise ErroTransporte("falhou na aba")
            return await super().decidir(modelo, estado, perguntas)

    from mente.erros import ErroMente

    cfg = vs.carregar("v6s-dalva-manaus").config
    cfg.fallback_llm = False

    async def cenario():
        import asyncio

        with pytest.raises(ErroMente):
            await pipeline.executar(Quebra(atrasos={"racional": 0.05}), cfg, MSG, estado=EstadoConversa())
        return [t for t in asyncio.all_tasks() if t is not asyncio.current_task() and not t.done()]

    assert rodar(cenario()) == []


# ---------------- H11 e H12 ----------------
@pytest.mark.parametrize("persona", PERSONAS)
def test_h11_so_acrescenta_a_instrucao_ao_racional(persona):
    t0, r0 = _turno(f"v5s-{persona}")
    t1, r1 = _turno(f"v5a-{persona}")
    a, b = _chats(t0, "racional")[0], _chats(t1, "racional")[0]
    assert b[0]["content"] == a[0]["content"] + INSTRUCAO_AFETIVA and b[1] == a[1]
    assert "PROIBIDO" in INSTRUCAO_AFETIVA and "PAUTA AFETIVA" not in a[0]["content"]
    assert _chats(t0, "integrador") == _chats(t1, "integrador")  # o mock devolve a mesma pauta: nada mais muda


@pytest.mark.parametrize("persona", PERSONAS)
def test_h12_a_lembranca_vira_lente_e_nunca_vai_ao_racional(persona):
    t0, r0 = _turno(f"v6s-{persona}")
    t1, r1 = _turno(f"v6t-{persona}")
    assert r1.analise.memorias, "o caso de teste precisa acender memória"
    assert _chats(t0, "racional") == _chats(t1, "racional")
    a, b = _texto(_chats(t0, "integrador")[0]), _texto(_chats(t1, "integrador")[0])
    assert "MEMÓRIAS QUE ACENDERAM" in a and "TRANSFERÊNCIA" not in a
    assert "TRANSFERÊNCIA" in b and "MEMÓRIAS QUE ACENDERAM" not in b
    for trecho in ("DISPOSIÇÃO", "desconfiança, defensividade ou afeto", "NÃO é uma verdade sobre a outra pessoa",
                   "não a narre como explicação"):
        assert trecho in b, trecho
    acesas = r1.analise.memorias + [x for x in r1.analise.abas if x["tipo"] == "memoria"]
    for m in acesas:  # escolhidas e em foco: cada uma uma vez só, como disposição, e nunca no racional
        assert b.count(f"Isso te lembra ({m['quando']}): {m['texto']}") == 1
        assert m["texto"] not in _texto(_chats(t1, "racional")[0])
    assert "- lembrança:" not in b  # nenhuma lembrança sobra na lista de abas
    antes = b.split("ABAS EM FOCO")[0].split("TRANSFERÊNCIA")[0]
    assert a.startswith(antes)


def test_transferencia_sem_memoria_acesa_nao_escreve_nada():
    cfg = vs.carregar("v6t-dalva-manaus").config
    cfg.abas_limiar = 1e9
    t, res = _turno("", "Quanto é quinze por cento de oitenta?", cfg=cfg)
    assert res.analise.memorias == [] and "TRANSFERÊNCIA" not in _texto(_chats(t, "integrador")[0])


def test_lembranca_que_so_esta_em_foco_tambem_entra_como_disposicao():
    from mente.conflito import Nota
    from mente.racional import Rascunho

    painel = _turno("v5s-dalva-manaus")[1].analise.painel
    aba = {"tipo": "memoria", "id": "d1", "texto": "Viu a casa ser levada pela cheia.", "quando": "aos 9 anos",
           "sentimento": "pesado"}
    msgs = integrador.montar_mensagens("oi", Rascunho("x", 0.5, ""), painel, Nota(0.0, "sem_conflito", "jev", painel), "regulado",
                                       abas=[aba], memoria_uso="transferir")
    texto = _texto(msgs)
    assert "Isso te lembra (aos 9 anos)" in texto and "ABAS EM FOCO" not in texto


def test_abas_em_texto_e_curto():
    texto = integrador.abas_em_texto([
        {"tipo": "conceito", "texto": "enchente", "sentimento": "medo, pesado"},
        {"tipo": "memoria", "texto": "palavra " * 40, "sentimento": "pesado"}])
    um, dois = texto.splitlines()
    assert um == "- enchente (medo, pesado)" and dois.startswith("- lembrança: palavra") and len(dois) < 100


# ---------------- bateria catálogo ----------------
def test_catalogo_cobre_as_familias_e_o_gabarito_aponta_para_memorias_reais():
    itens = bateria.carregar("catalogo")
    familias: dict = {}
    for i in itens:
        familias.setdefault(i.familia, []).append(i)
    doc = (bateria.pasta_testes().parent / "docs" / "catalogo-de-situacoes.md").read_text(encoding="utf-8")
    do_doc = {l.split("|")[1].strip().lower() for l in doc.splitlines() if l.startswith("| ") and not l.startswith("| ---")}
    do_doc.discard("família")
    assert len(do_doc) == 14 and set(familias) == do_doc
    assert all(len(v) >= 2 for v in familias.values())
    longas = familias["conversa longa"]
    assert len(longas) == 3 and all(5 <= len(i.turnos) <= 8 and i.sonda is not None for i in longas)
    assert sum(i.fora_do_mundo for i in itens) == 4 and len(familias["atendimento"]) == 4
    ids = {p: {m["id"] for m in carregar_persona(p)["memorias"]} for p in PERSONAS}
    for i in itens:
        assert len(i.memorias) == len(i.turnos), i.id
        for turno in i.memorias:
            assert set(turno) <= set(PERSONAS)
            for p, ms in turno.items():
                assert set(ms) <= ids[p], (i.id, p, ms)
    outras = {i.id for i in bateria.carregar("todas")}
    assert len({i.id for i in itens}) == len(itens) and not outras & {i.id for i in itens}
    assert len(bateria.carregar("todas,catalogo")) == len(outras) + len(itens)


def test_gabarito_por_turno_e_persona():
    i = next(i for i in bateria.carregar("catalogo") if i.id == "k-termino")
    assert i.esperadas(0, "dalva-manaus") == ["d5"] and i.esperadas(0, "caio-recife") == []
    assert i.esperadas(0, "") is None and i.esperadas(5, "dalva-manaus") is None


# ---------------- rodada, métricas, caderno, comparação, estimativa ----------------
def test_metricas_de_memoria_com_gabarito():
    """Taxa = turnos com gabarito não vazio em que alguma lembrança certa acendeu (escolhida ou aba); precisão = certas ÷
    acesas nos turnos anotados. Turno sem anotação não conta."""
    base = _turno("v6s-dalva-manaus")[1].para_dict()

    def exec_(i, acesas, esperadas, abas=()):
        r = {**base, "memorias_acesas": [{"id": x} for x in acesas], "memorias_esperadas": esperadas,
             "abas": [{"tipo": "memoria", "id": x} for x in abas] + [{"tipo": "conceito", "id": "rio"}]}
        return {"erro": None, "resultado": r, "custo_usd": 0.0, "item_id": f"k{i}", "turno": 0, "repeticao": 0, "texto": r["fala"]}

    casos = [(["d1"], ["d1"]), ([], ["d2"], ["d2"]), (["d3"], ["d4"]), (["d5"], []), ([], []), (["d9"], None)]
    m = metricas.calcular([exec_(i, *c) for i, c in enumerate(casos)])
    assert m["n_turnos_com_gabarito"] == 3
    assert m["taxa_memoria_relevante"] == pytest.approx(2 / 3, abs=1e-4)
    assert m["precisao_memoria"] == pytest.approx(2 / 4)
    assert m["taxa_turnos_com_abas"] == 1.0 and m["abas_por_turno"] == pytest.approx(7 / 6, abs=1e-4)


def test_rodada_do_catalogo_grava_gabarito_metricas_e_caderno():
    versoes = ["v5s-dalva-manaus", "v6ms-dalva-manaus", "v6s-dalva-manaus"]
    pares = [["v6ms-dalva-manaus", "v5s-dalva-manaus"], ["v6s-dalva-manaus", "v6ms-dalva-manaus"]]
    rid = rodada.criar_rodada(versoes, "catalogo", 1, None, "mock", "juiz-v3", pares)
    r = rodar(rodada.rodar(rid))
    assert r["estado"] == "concluida" and r["progresso"] == "138/138", r["erro"]
    con = db.conectar()
    execs = db.execucoes(con, rid, "v6s-dalva-manaus")
    assert not [e for e in execs if e["erro"]]
    anotado = next(e["resultado"] for e in execs if e["item_id"] == "k-termino")
    assert anotado["familia"] == "perda e tristeza" and anotado["memorias_esperadas"] == ["d5"]
    assert next(e["resultado"] for e in execs if e["item_id"] == "k-carinho")["memorias_esperadas"] is None
    m = metricas.metricas_da_rodada(con, rid, "v6s-dalva-manaus")
    for chave in ("taxa_memoria_relevante", "precisao_memoria", "taxa_turnos_com_abas", "abas_por_turno", "efeito_das_abas",
                  "efeito_do_historico", "itens_na_pauta"):
        assert m[chave] is not None, chave
    assert {"memorias", "ativacao", "abas"} <= set(m["latencia_s"])
    assert "taxa_turnos_com_abas" not in metricas.metricas_da_rodada(con, rid, "v6ms-dalva-manaus")
    c = comparar.comparar("v6s-dalva-manaus", "v6ms-dalva-manaus", rid, con)
    ver = c["veredito_da_ficha"]
    assert ver["dono"] == "v6s-dalva-manaus" and ver["contra"] == "v6ms-dalva-manaus"
    assert all(x["observado"] is not None for x in ver["confirma_se"] + ver["refuta_se"])
    assert ver["confirma_se"][0]["metrica"] == "juiz_taxa_do:juiz-v3"
    assert comparar.comparar("v6ms-dalva-manaus", "v5s-dalva-manaus", rid, con)["veredito_da_ficha"]["resultado"] in (
        "confirma", "refuta", "inconclusivo")
    con.close()
    texto = (db.pasta_saidas() / f"caderno-{rid}.md").read_text(encoding="utf-8")
    for trecho in ("candidatas de memória", "escolhidas pelo Jev", "abas em foco", "painel antes das abas", "painel depois das abas",
                   "gabarito de memória", "## Memória, abas e pauta"):
        assert trecho in texto, trecho
    assert caderno.escrever(rid).is_file()


def test_rodada_paga_sem_banco_rotulado_falha_antes_de_gastar(tmp_path, monkeypatch):
    import shutil

    from conftest import RAIZ
    from mente.erros import ErroMente

    pasta = tmp_path / "c"
    pasta.mkdir()
    shutil.copy(RAIZ / "conceitos" / "lista-v1.txt", pasta)
    monkeypatch.setenv("MENTE_CONCEITOS_DIR", str(pasta))
    with pytest.raises(ErroMente, match="não rotulado"):
        rodada.criar_rodada(["v6s-dalva-manaus"], "catalogo", 1, 0.5, "gateway", "nenhum")
    rodada.criar_rodada(["v6ms-dalva-manaus"], "catalogo", 1, 0.5, "gateway", "nenhum")


def test_estimativa_conta_embeddings_abas_e_rotulagem():
    e = estimativa.estimar(["v6ms-dalva-manaus", "v6s-dalva-manaus"], "frases", 1, "nenhum", "nenhum")
    assert e["modelos_sem_preco_na_tabela"] == []
    assert e["por_versao_usd"]["v6s-dalva-manaus"] > e["por_versao_usd"]["v6ms-dalva-manaus"] > 0
    r = estimativa.estimar_rotulagem()
    assert r["chamadas"] == 500 and 0 < r["total_usd"] < 0.05 and not r["modelo_sem_preco_na_tabela"]
