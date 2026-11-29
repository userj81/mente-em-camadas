"""Entrega 2, peça por peça (backend mock): embeddings e cache, memória viva, banco de conceitos, ativação e mistura."""

import asyncio
import io
import json
import shutil
import urllib.error

import pytest

from conftest import RAIZ, rodar
from mente import ativacao, conceitos, db, memoria, pipeline, transporte, versoes as vs
from mente.config import Config
from mente.erros import ErroMente, ErroTransporte, TetoExcedido
from mente.mock import TransporteMock
from mente.painel import PERGUNTAS_SIM_NAO, painel_de_respostas, perguntas_do_painel
from mente.vetores import cosseno

EMB = "nvidia/nemotron-3.5-embed-1b:free"


def _embeds(t):
    return [r for r in t.registro if r["tipo"] == "embedar"]


# ---------------- embeddings ----------------
def test_textos_com_palavras_em_comum_ficam_proximos_no_mock():
    t = TransporteMock()
    a, b, c = rodar(t.embedar(EMB, ["a enchente levou a casa", "perdi a casa na enchente", "juros do cartão de crédito"]))
    assert cosseno(a, b) > 0.4 > cosseno(a, c)
    assert rodar(TransporteMock().embedar("outro-modelo", ["a enchente levou a casa"]))[0] == pytest.approx(a)


def test_cada_texto_e_embedado_uma_vez_so_mesmo_em_outro_transporte():
    t = TransporteMock()
    um = rodar(t.embedar(EMB, ["oi", "tchau", "oi"]))
    assert len(um) == 3 and um[0] == pytest.approx(um[2])
    assert _embeds(t)[0]["textos"] == ["oi", "tchau"]
    rodar(t.embedar(EMB, ["tchau", "oi"]))
    assert len(_embeds(t)) == 1
    t2 = TransporteMock()
    dois = rodar(t2.embedar(EMB, ["oi", "novo"]))
    assert _embeds(t2)[0]["textos"] == ["novo"] and dois[0] == pytest.approx(um[0], abs=1e-6)
    assert (db.pasta_saidas() / "embeddings-mock.db").is_file()
    assert not (db.pasta_saidas() / "embeddings.db").exists()  # vetor de mentira não vai para o cache de verdade


def test_pedidos_vao_em_lotes_e_chamadas_simultaneas_nao_repetem(monkeypatch):
    monkeypatch.setattr(transporte, "LOTE_EMBEDDINGS", 2)
    t = TransporteMock()

    async def duas():
        return await asyncio.gather(t.embedar(EMB, ["a1", "a2", "a3"]), t.embedar(EMB, ["a3", "a1", "a4"]))

    rodar(duas())
    enviados = [x for r in _embeds(t) for x in r["textos"]]
    assert sorted(enviados) == ["a1", "a2", "a3", "a4"] and all(len(r["textos"]) <= 2 for r in _embeds(t))


def test_teto_vale_para_embeddings():
    t = TransporteMock(teto_usd=0.1)
    t.custo_total = 0.1
    with pytest.raises(TetoExcedido):
        rodar(t.embedar(EMB, ["texto ainda sem cache"]))


def _openrouter(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "chave-de-teste")
    monkeypatch.setattr(transporte, "ESPERA_BASE_S", 0.0)
    return transporte.criar_transporte("openrouter")


def test_embeddings_http_ordena_pelo_indice_e_conta_o_custo(monkeypatch):
    visto = []

    def falso(url, metodo, corpo, cab):
        visto.append((url, corpo))
        return {"data": [{"index": 1, "embedding": [0, 1]}, {"index": 0, "embedding": [1, 0]}],
                "usage": {"prompt_tokens": 7, "cost": 0.00002}}

    monkeypatch.setattr(transporte, "_http", falso)
    t = _openrouter(monkeypatch)
    assert rodar(t.embedar(EMB, ["primeiro", "segundo"])) == [[1.0, 0.0], [0.0, 1.0]]
    assert visto[0][0].endswith("/embeddings")
    assert visto[0][1] == {"model": EMB, "input": ["primeiro", "segundo"], "encoding_format": "float"}
    assert t.custo_total == pytest.approx(0.00002) and t.chamadas[0]["tipo"] == "embedding"


def test_limite_de_taxa_no_corpo_espera_e_tenta_de_novo(monkeypatch):
    respostas = [{"error": {"code": 429, "message": "devagar"}}, {"data": [{"index": 0, "embedding": [1.0]}]}]
    monkeypatch.setattr(transporte, "_http", lambda *a: respostas.pop(0))
    assert rodar(_openrouter(monkeypatch).embedar(EMB, ["x"])) == [[1.0]]
    assert not respostas


@pytest.mark.parametrize("resposta", [{"error": {"code": 400, "message": "não"}}, {"data": []}, {"oi": 1},
                                      {"data": [{"index": 0, "embedding": []}]}])
def test_resposta_ruim_de_embeddings_falha_alto_e_nao_entra_no_cache(monkeypatch, resposta):
    monkeypatch.setattr(transporte, "_http", lambda *a: resposta)
    t = _openrouter(monkeypatch)
    with pytest.raises(ErroTransporte):
        rodar(t.embedar(EMB, ["y"]))
    monkeypatch.setattr(transporte, "_http", lambda *a: {"data": [{"index": 0, "embedding": [2.0]}]})
    assert rodar(t.embedar(EMB, ["y"])) == [[2.0]]


def test_gateway_repete_limite_de_taxa_embrulhado(monkeypatch, tmp_path):
    arq = tmp_path / "token.env"
    arq.write_text("MENTE_GATEWAY_TOKEN=segredo-de-teste\n")
    monkeypatch.setenv("MENTE_GATEWAY_URL", "http://gw.invalido")
    monkeypatch.setenv("MENTE_GATEWAY_TOKEN_FILE", str(arq))
    monkeypatch.setattr(transporte.time, "sleep", lambda s: None)
    respostas = [{"success": False, "status": 429, "data": "limite"},
                 {"success": True, "status": 200, "data": {"data": [{"index": 0, "embedding": [1.0]}]}}]
    envelopes = []

    def falso(url, metodo, corpo, cab):
        envelopes.append(corpo)
        return respostas.pop(0)

    monkeypatch.setattr(transporte, "_http", falso)
    t = transporte.criar_transporte("gateway")
    assert rodar(t.embedar(EMB, ["z"])) == [[1.0]]
    assert len(envelopes) == 2 and envelopes[0]["endpoint"] == "/embeddings"
    monkeypatch.setattr(transporte, "_http", lambda *a: {"success": False, "status": 403, "data": "não"})
    with pytest.raises(ErroTransporte, match="403"):
        rodar(t.embedar(EMB, ["outro"]))


def test_retry_after_do_provedor_e_respeitado(monkeypatch):
    esperas = []
    monkeypatch.setattr(transporte.time, "sleep", esperas.append)
    monkeypatch.setattr(transporte, "ESPERA_BASE_S", 2.0)
    falhas = [urllib.error.HTTPError("u", 429, "x", {"Retry-After": "17"}, io.BytesIO(b"{}"))]

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def falso(req, timeout):
        if falhas:
            raise falhas.pop(0)
        return Resp(b'{"ok": 1}')

    monkeypatch.setattr(transporte.urllib.request, "urlopen", falso)
    assert transporte._http("http://x", "POST", {}, {}) == {"ok": 1}
    assert esperas == [17.0]
    assert transporte._espera(3) == 8.0 and transporte._espera(1, "9999") == transporte.ESPERA_MAXIMA_S
    assert transporte._espera(2, "Wed, 21 Oct 2026 07:28:00 GMT") == 4.0


# ---------------- memória viva ----------------
def _v6m():
    return vs.carregar("v6m-dalva-manaus").config


def test_seis_candidatas_por_sentido_uma_escolha_e_no_maximo_duas():
    cfg, t = _v6m(), TransporteMock()
    escolhidas, rastro = rodar(memoria.escolher(t, cfg, "A enchente levou a casa toda, perdi tudo na chuva"))
    assert len(rastro["candidatas"]) == 6 and rastro["modo"] == "vetorial"
    cos = [c["cosseno"] for c in rastro["candidatas"]]
    assert cos == sorted(cos, reverse=True)
    assert "d1" in rastro["escolhidas"] and 1 <= len(escolhidas) <= 2
    assert all(m["pontuacao"] >= cfg.memorias_limiar and "relevancia" in m for m in escolhidas)
    dec = [r for r in t.registro if r["tipo"] == "decidir"]
    assert len(dec) == 1  # uma pergunta de escolha, não uma chamada por candidata
    assert set(dec[0]["estado"]) == {"mensagem_recebida"}
    q = dec[0]["perguntas"]["memoria"]
    assert q["type"] == "choice" and set(q["criteria"]) == {c["id"] for c in rastro["candidatas"]} | {"nenhuma"}


def test_mensagem_sem_relacao_nao_acende_memoria_e_o_limiar_corta():
    cfg, t = _v6m(), TransporteMock()
    escolhidas, rastro = rodar(memoria.escolher(t, cfg, "Quanto é quinze por cento de oitenta?"))
    assert escolhidas == [] and rastro["nenhuma"] > cfg.memorias_limiar
    cfg.memorias_limiar = 0.0
    assert len(rodar(memoria.escolher(t, cfg, "Quanto é quinze por cento de oitenta?"))[0]) == cfg.memorias_max


def test_jev_sem_resposta_de_memoria_e_erro():
    class Mudo(TransporteMock):
        @staticmethod
        def _escolher_memoria(mensagem, criterios):
            return {}

    with pytest.raises(ErroMente, match="memória"):
        rodar(memoria.escolher(Mudo(), _v6m(), "perdi tudo"))


# ---------------- banco de conceitos ----------------
def test_lista_tem_cerca_de_500_conceitos_sem_repeticao():
    palavras = conceitos.ler_lista("v1")
    linhas = [l.strip() for l in conceitos.caminho_lista("v1").read_text(encoding="utf-8").splitlines()]
    assert 480 <= len(palavras) <= 520
    assert len([l for l in linhas if l and not l.startswith("#")]) == len(palavras)
    for secao in ("emoção", "relações", "trabalho", "atendimento", "corpo", "casa", "dinheiro", "perda", "conquista", "conflito"):
        assert f"# {secao}" in linhas


def test_perguntas_do_conceito_sao_um_subconjunto_declarado_do_painel():
    q = conceitos.perguntas()
    painel = perguntas_do_painel("mensagem", "choice_score", "nenhum")
    assert set(q) <= set(painel) and set(q) == {"emocao", "valencia", "excitacao"}
    for k in q:
        assert q[k]["type"] == painel[k]["type"] and q[k]["criteria"] == painel[k]["criteria"]


@pytest.fixture
def pasta_conceitos(tmp_path, monkeypatch):
    pasta = tmp_path / "conceitos"
    pasta.mkdir()
    (pasta / "lista-v1.txt").write_text("# teste\nalegria\nluto\nboleto\ncasa\nchefe\n", encoding="utf-8")
    monkeypatch.setenv("MENTE_CONCEITOS_DIR", str(pasta))
    return pasta


class DeVerdade(TransporteMock):
    """Mock que se apresenta como modelo de verdade, para testar as travas do banco."""

    sintetico = False


def test_rotulagem_uma_palavra_por_chamada_retoma_e_nao_paga_duas_vezes(pasta_conceitos, tmp_path):
    saida = tmp_path / "banco.json"
    t = TransporteMock(custo_por_chamada=0.01, teto_usd=0.025)
    r = rodar(conceitos.rotular(t, "typesafe/jev-1.14", saida=saida, concorrencia=1))
    assert r["novas"] == 3 and r["pendentes"] == 2 and r["estado"].startswith("incompleto: teto")
    assert len(json.loads(saida.read_text(encoding="utf-8"))["conceitos"]) == 3  # o que foi pago está gravado
    t2 = TransporteMock()
    r2 = rodar(conceitos.rotular(t2, "typesafe/jev-1.14", saida=saida))
    assert r2["estado"] == "completo" and r2["ja_rotuladas"] == 3 and r2["novas"] == 2
    dec = [x for x in t2.registro if x["tipo"] == "decidir"]
    assert [set(x["estado"]) for x in dec] == [{"palavra_ou_expressao"}] * 2
    item = json.loads(saida.read_text(encoding="utf-8"))["conceitos"][0]
    assert set(item) == {"palavra", "carga", "modelo", "data"} and item["modelo"] == "mock"
    c = item["carga"]
    assert -1 <= c["valencia"] <= 1 and 0 <= c["excitacao"] <= 1
    assert c["intensidade"] == pytest.approx((abs(c["valencia"]) + c["excitacao"]) / 2, abs=1e-3)


def test_falhas_seguidas_param_a_rotulagem(pasta_conceitos, tmp_path, monkeypatch):
    monkeypatch.setattr(conceitos, "FALHAS_SEGUIDAS_PARA_PARAR", 2)
    class Fora(TransporteMock):
        async def decidir(self, modelo, estado, perguntas):
            raise ErroTransporte("provedor fora do ar")

    r = rodar(conceitos.rotular(Fora(), "m", saida=tmp_path / "x.json", concorrencia=1))
    assert r["falhas"] == 2 and r["pendentes"] == 5 and "falhas seguidas" in r["estado"]
    assert not (tmp_path / "x.json").exists()


def test_banco_de_verdade_exige_arquivo_completo_sem_mock_e_imutavel(pasta_conceitos, tmp_path):
    with pytest.raises(ErroMente, match="não rotulado"):
        conceitos.carregar_banco("v1")
    banco = conceitos.caminho_banco("v1")
    rodar(conceitos.rotular(TransporteMock(), "jev", saida=banco))
    with pytest.raises(ErroMente, match="mock"):
        conceitos.carregar_banco("v1")
    banco.unlink()
    rodar(conceitos.rotular(DeVerdade(), "jev", saida=banco))
    d = json.loads(banco.read_text(encoding="utf-8"))
    banco.write_text(json.dumps({**d, "conceitos": d["conceitos"][:-1]}, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ErroMente, match="incompleto"):
        conceitos.carregar_banco("v1")
    assert not (pasta_conceitos / "REGISTRO.json").exists()
    banco.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    b = conceitos.carregar_banco("v1")
    assert not b.sintetico and json.loads((pasta_conceitos / "REGISTRO.json").read_text())["v1"] == b.sha256
    d["conceitos"][0]["carga"]["valencia"] = 0.123
    banco.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(conceitos.BancoAlterado):
        conceitos.carregar_banco("v1")


def test_nao_mistura_rotulos_de_modelos_diferentes(pasta_conceitos, tmp_path):
    saida = tmp_path / "b.json"
    rodar(conceitos.rotular(DeVerdade(), "jev-a", saida=saida))
    with pytest.raises(ErroMente, match="outro modelo"):
        rodar(conceitos.rotular(DeVerdade(), "jev-b", saida=saida))


def test_cli_do_banco(pasta_conceitos, capsys):
    assert conceitos.main(["rotular", "--mock"]) == 0
    assert not conceitos.caminho_banco("v1").exists()  # o mock nunca escreve o banco do projeto
    assert (db.pasta_saidas() / "conceitos-v1-mock.json").is_file()
    assert conceitos.main(["rotular", "--mock", "--saida", str(conceitos.caminho_banco("v1"))]) == 2
    assert conceitos.main(["rotular", "--backend", "gateway"]) == 2  # pago sem teto
    capsys.readouterr()
    assert conceitos.main(["estimar"]) == 0
    assert json.loads(capsys.readouterr().out)["chamadas"] == 5


def test_sem_arquivo_o_mock_usa_cargas_sinteticas_e_o_de_verdade_nao():
    b = conceitos.carregar_banco("v1", sintetico_permitido=True)
    if not conceitos.caminho_banco("v1").is_file():
        assert b.sintetico and b.sha256.startswith("sintetico-")
    assert len(b.itens) == len(conceitos.ler_lista("v1"))


# ---------------- ativação e mistura ----------------
def test_palavras_relevantes():
    p = ativacao.palavras_relevantes("Eu já falei que NÃO quero a sua ajuda, a ajuda não! Me deixa em paz 123.", 12)
    assert p == ["falei", "ajuda", "deixa", "paz"]
    assert len(ativacao.palavras_relevantes(" ".join(f"termo{c}{d}" for c in "abcde" for d in "abcde"), 4)) == 4


def _espaco(vetores, intensidades, nomes):
    itens = [{"palavra": n, "carga": {"intensidade": i, "valencia": -0.5, "emocao": "tristeza"}} for n, i in zip(nomes, intensidades)]
    return ativacao.Espaco(itens, [ativacao.normalizar(v) for v in vetores])


def _cfg_ativacao(**kw):
    return Config(abas_k=1, abas_limiar=0.5, abas_decaimento=0.5, **kw)


def test_propagacao_de_um_passo_com_decaimento():
    # consulta = A; A é vizinho de B, B de C. Um passo só: B acende por A, C não.
    e = _espaco([[1, 0, 0, 0], [0.8, 0.6, 0, 0], [0, 0.8, 0.6, 0], [0, 0, 0, 1]], [1, 1, 1, 1], "ABCD")
    cands = ativacao.ativar(_cfg_ativacao(), [("mensagem", [1.0, 0, 0, 0])], e)
    por_nome = {c["texto"]: c for c in cands}
    assert set(por_nome) == {"A", "B"}
    assert por_nome["A"]["ativacao"] == pytest.approx(1.0) and por_nome["A"]["via"] == "mensagem"
    assert por_nome["B"]["ativacao"] == pytest.approx(1.0 * 0.8 * 0.5) and por_nome["B"]["via"] == "vizinho de: A"


def test_memorias_acendem_pela_consulta_e_pelo_conceito():
    e = _espaco([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [1, 1, 1], "ABC")
    mems = ativacao.Espaco(
        [{"id": "m1", "texto": "lembrança um", "intensidade": 0.9, "valencia": -0.9},
         {"id": "m2", "texto": "lembrança dois", "intensidade": 0.5, "valencia": 0.5, "emocoes": {"afeto": 0.8}}],
        [ativacao.normalizar([0.6, 0.8, 0]), ativacao.normalizar([0, 0, 1])])
    cands = ativacao.ativar(_cfg_ativacao(), [("mensagem", [1.0, 0, 0])], e, mems)
    m = [c for c in cands if c["tipo"] == "memoria"]
    assert [c["id"] for c in m] == ["m1"] and m[0]["sentimento"] == "pesado" and m[0]["ativacao"] == pytest.approx(0.6)


def test_competicao_por_ativacao_vezes_intensidade():
    base = {"tipo": "conceito", "valencia": 0, "sentimento": "morno", "via": "mensagem"}
    cands = [{**base, "id": n, "texto": n, "ativacao": a, "intensidade": i}
             for n, a, i in (("forte-calmo", 0.9, 0.1), ("fraco-intenso", 0.4, 0.9), ("medio", 0.5, 0.5), ("zero", 0.9, 0.0),
                             ("a", 0.8, 0.8), ("b", 0.7, 0.7), ("c", 0.2, 0.2))]
    abas = ativacao.competir(cands, 4)
    assert [x["id"] for x in abas] == ["a", "b", "fraco-intenso", "medio"]
    assert abas[0]["pontuacao"] == pytest.approx(0.64)
    assert "zero" not in [x["id"] for x in ativacao.competir(cands, 10)]


def test_sem_dispersao_nada_acende():
    e = _espaco([[1, 0], [1, 0], [1, 0]], [1, 1, 1], "ABC")
    assert ativacao.ativar(_cfg_ativacao(), [("mensagem", [1.0, 0.0])], e) == []


def _painel(valor, reflexo, valencia):
    r = {k: {"type": "noul", "noul": valor} for k in PERGUNTAS_SIM_NAO}
    r["reflexo"] = {"choice": reflexo, "probabilities": {reflexo: 1.0}}
    r["valencia"], r["excitacao"] = {"score": valencia - 1}, {"score": valencia - 1}
    return painel_de_respostas(r)


def test_mistura_com_alfa_e_pesos():
    msg = _painel(0.2, "silencio", 3)
    a, b = _painel(1.0, "ataque", 5), _painel(0.6, "ataque", 1)
    m = ativacao.misturar(msg, [a, b], [3.0, 1.0], 0.4)
    media = (3 * 1.0 + 1 * 0.6) / 4
    assert m.ameaca == pytest.approx(0.6 * 0.2 + 0.4 * media)
    assert m.valencia == pytest.approx(0.6 * 3 + 0.4 * (3 * 5 + 1) / 4)
    assert m.reflexo == "silencio" and m.reflexo_prob == pytest.approx(0.6)
    forte = ativacao.misturar(msg, [a, b], [3.0, 1.0], 0.9)
    assert forte.reflexo == "ataque" and forte.reflexo_prob == pytest.approx(0.9)
    assert ativacao.misturar(msg, [], [], 0.4) is msg
    assert ativacao.misturar(msg, [a], [1.0], 0.0).vetor() == pytest.approx(msg.vetor())


def test_painel_de_aba_leva_a_mensagem_e_a_ideia_em_foco():
    cfg, t = vs.carregar("v6-dalva-manaus").config, TransporteMock()
    cfg.abas_limiar = 0.0
    abas, resumo = rodar(ativacao.abrir_abas(t, cfg, "Perdi a casa na enchente"))
    assert 1 <= len(abas) <= 4 and resumo["acesos"] >= len(abas) and resumo["banco_sha256"]
    assert not [r for r in t.registro if r["tipo"] == "decidir"]  # ativar e competir não chama o Jev
    paineis = rodar(ativacao.sentir_abas(t, cfg, "Perdi a casa na enchente", (), {}, abas))
    dec = [r for r in t.registro if r["tipo"] == "decidir"]
    assert len(paineis) == len(dec) == len(abas)
    for d, aba in zip(dec, abas):
        assert set(d["estado"]) == {"mensagem_recebida", "ideia_em_foco"}
        assert d["estado"]["ideia_em_foco"]["texto"] == aba["texto"]
        assert all(q["instructions"].startswith("Considere que") for q in d["perguntas"].values())


def test_aquecimento_deixa_os_turnos_sem_pedido_de_embedding():
    cfg, t = vs.carregar("v6-dalva-manaus").config, TransporteMock()
    msgs = ["Perdi a casa na enchente", "Que horas abre?"]
    rodar(ativacao.aquecer(t, cfg, msgs))
    n = len(_embeds(t))
    for m in msgs:
        rodar(pipeline.executar(t, cfg, m))
    assert len(_embeds(t)) == n
    t2 = TransporteMock()
    rodar(ativacao.aquecer(t2, vs.carregar("v5-dalva-manaus").config, msgs))
    assert not t2.registro


# ---------------- config e versão ----------------
@pytest.mark.parametrize("opcoes", [
    {"banco_conceitos": True, "modo_geracao": "controle_persona"},
    {"memoria_uso": "transferir", "modo_geracao": "controle_persona"},
    {"pauta_afetiva": True},
    {"pauta_afetiva": True, "racional_ve_painel": True},
    {"pauta_afetiva": True, "racional_ve_painel": True, "saida_racional": "pauta", "reavaliacao": "racional"},
    {"alfa_abas": 1.5}, {"abas_n": 0}, {"memorias_busca": "xis"}, {"memoria_uso": "xis"},
])
def test_combinacoes_invalidas(opcoes):
    with pytest.raises(ValueError):
        Config(**opcoes)


def test_lista_de_conceitos_entra_no_hash_so_das_versoes_com_banco(tmp_path, monkeypatch):
    pasta = tmp_path / "c"
    shutil.copytree(RAIZ / "conceitos", pasta)
    monkeypatch.setenv("MENTE_CONCEITOS_DIR", str(pasta))
    with (pasta / "lista-v1.txt").open("a", encoding="utf-8") as f:
        f.write("palavra nova\n")
    vs.carregar("v6m-dalva-manaus")
    with pytest.raises(vs.VersaoAlterada):
        vs.carregar("v6-dalva-manaus")
