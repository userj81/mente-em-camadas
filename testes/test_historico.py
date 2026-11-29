"""H22: máscara do histórico, recusa de saída dentro do repositório, formato do banco da empresa e o banco como fonte do
atendimento. Só mock e dados falsos de propósito: nenhuma chamada paga, nenhuma rede."""

import asyncio
import json
import socket
import urllib.request

import pytest

from conftest import RAIZ
from mente import atendimento, falas, historico, pipeline, versoes as vs
from mente.config import Config
from mente.erros import ErroMente
from mente.estado import EstadoConversa
from mente.mascara import CANARIOS, Mascara, autoteste
from mente.mock import TransporteMock

EXEMPLO = RAIZ / "exemplos" / "historico-ficticio"

# tudo o que o histórico inventado traz de dado pessoal: nada disto pode sobrar no texto mascarado
FALSOS = ["marcos.lima@example.com", "bruna.souza@example.com", "paulo.ribeiro@example.com", "joao.pedro@example.com",
          "123.456.789-00", "98765432100", "111.222.333-44", "12.345.678/0001-90", "99999-0000", "99999 0001",
          "4111 1111 1111 1111", "4242", "BR123456789BR", "PED-2026-0042", "52107", "48213", "51020", "53310", "Acácias", "Avenida Brasil",
          "69000-000", "289,90", "389,90", "129,00", "Marcos", "Vinícius", "Fernanda", "Costa Alves", "Rodrigo", "Tavares", "Larissa", "Medeiros",
          "Camila", "Rafael", "bloco B", "apto 4"]


@pytest.fixture
def mascarado(tmp_path):
    saida = tmp_path / "mascarado"
    rel = historico.importar(str(EXEMPLO), str(saida))
    return saida, rel


@pytest.fixture
def sem_rede(monkeypatch):
    def proibido(*a, **k):
        raise AssertionError("chamada de rede")
    monkeypatch.setattr(socket.socket, "connect", proibido)
    monkeypatch.setattr(urllib.request, "urlopen", proibido)


# ---------------------------------------------------------------------------------------------------- máscara
def test_mascara_pega_todos_os_padroes_do_exemplo(mascarado, sem_rede):
    saida, rel = mascarado
    texto = (saida / historico.ARQ_MASCARADO).read_text(encoding="utf-8")
    sobrou = [f for f in FALSOS if f in texto]
    assert not sobrou, sobrou
    assert "Loja Brisa" in texto  # o termo mantido pela empresa não vira nome
    assert rel["residuos_apos"] == 0 and rel["autoteste"] == "passou" and rel["mensagens_removidas_por_residuo"] == 0
    for categoria in ("email", "cpf", "cnpj", "cartao", "valor", "pedido", "rastreio", "cep", "telefone", "endereco", "nome"):
        assert rel["mascaras_aplicadas"].get(categoria, 0) > 0, categoria
    assert rel["conversas"] == 54 and 40 <= rel["conversas"] <= 60


def test_importar_nao_usa_rede(sem_rede, tmp_path):
    historico.importar(str(EXEMPLO), str(tmp_path / "s"))


def test_o_relatorio_nao_guarda_dado_pessoal(mascarado):
    saida, _ = mascarado
    for arq in saida.iterdir():
        t = arq.read_text(encoding="utf-8")
        assert not any(f in t for f in FALSOS), arq.name


@pytest.mark.parametrize("texto,proibidos", CANARIOS)
def test_canarios(texto, proibidos):
    m = Mascara()
    m.aprender(texto)
    saida = m.mascarar(texto)
    assert not [p for p in proibidos if p.lower() in saida.lower()], saida
    assert m.residuos(saida) == []


def test_autoteste_passa():
    assert autoteste() == []


@pytest.mark.parametrize("texto,proibidos", [
    ("Fala com a Maria que ela resolve", ["Maria"]),                                  # nome da lista, sem apresentação
    ("então o João Pedro de Souza Lima vai buscar", ["João", "Souza", "Lima"]),       # nome composto
    ("cpf: 123 456 789 00", ["789 00"]),                                              # cpf com espaços, pela palavra cpf
    ("telefone 92999990000 e 9 9999-0000", ["92999990000", "9999-0000"]),             # sem formatação e sem DDD
    ("manda pra rua dos Andradas n° 45 fundos", ["Andradas"]),                        # número com n°
    ("Av. Getúlio Vargas, 200, bloco 2, bairro Nossa Senhora", ["Vargas", "bloco 2", "Nossa Senhora"]),
    ("pedido nº A-99123 e ped 88123456", ["99123", "88123456"]),
    ("cartão terminado em 1234, validade 08/30", ["1234", "08/30"]),
    ("meu e-mail: Fulana.Teste@Empresa.COM.BR", ["Fulana", "Empresa"]),
    ("me chamo bia e sou a Taís Mendonça Rocha", ["Taís", "Mendonça"]),
    ("segue www.exemplo.com.br/pedido/123 e https://exemplo.com/x", ["exemplo.com"]),
    ("valor de 1500 reais, ou R$1.500,00", ["1500", "1.500"]),
    ("nascido em 03/04/1985, dia 2026-03-04", ["1985", "2026-03-04"]),
])
def test_mascara_casos_dificeis(texto, proibidos):
    m = Mascara()
    m.aprender(texto)
    saida = m.mascarar(texto)
    assert not [p for p in proibidos if p.lower() in saida.lower()], saida
    assert m.residuos(saida) == [], saida


def test_mascara_nao_estraga_o_texto_comum():
    m = Mascara(["Loja Brisa"])
    for t in ["O tênis de corrida chegou em 3 dias, tamanho 41, 26,5 cm.", "Bom dia! Tudo bem? Qualquer coisa é só chamar.",
              "Boa Tarde, quero a mochila de 40 litros.", "A Loja Brisa tem troca sem custo."]:
        assert m.mascarar(t) == t


def test_nome_aprendido_em_uma_conversa_vale_nas_outras():
    m = Mascara()
    m.aprender("Meu nome é Zuleide Barroso Quintela")
    assert m.mascarar("a Zuleide ligou e o Quintela também") == "a <nome> ligou e o <nome> também"


def test_residuo_remove_a_mensagem_inteira(tmp_path):
    ent = tmp_path / "ent"
    ent.mkdir()
    (ent / "c.jsonl").write_text(json.dumps({"conversa": "x", "autor": "cliente", "texto": "Mande para Pereira Zacarias Quintino", "data": "2026-01-02T10:00:00"}) + "\n"
                                 + json.dumps({"conversa": "x", "autor": "atendente", "texto": "Certo, anotado.", "data": "2026-01-02T10:01:00"}) + "\n", encoding="utf-8")
    # "Pereira" é sobrenome comum, mas "Zacarias Quintino" depois de "Mande para" vira par de nomes: mascarado, sem resíduo
    rel = historico.importar(str(ent), str(tmp_path / "s"))
    t = (tmp_path / "s" / historico.ARQ_MASCARADO).read_text(encoding="utf-8")
    assert "Zacarias" not in t and "Quintino" not in t and rel["residuos_apos"] == 0


# ---------------------------------------------------------------------------------------------------- leitura
def test_le_jsonl_e_csv_e_conta_linhas_invalidas(tmp_path):
    ent = tmp_path / "ent"
    ent.mkdir()
    (ent / "a.jsonl").write_text('{"conversa":"1","autor":"Cliente","texto":"oi","data":"2026-02-01"}\nnão é json\n'
                                 '{"conversa":"1","autor":"robô","texto":"x"}\n', encoding="utf-8")
    (ent / "b.csv").write_text('conversa,autor,texto,data\n1,atendente,"Oi, tudo bem?",2026-02-01\n2,cliente,,2026-02-02\n', encoding="utf-8")
    convs, resumo = historico.ler_conversas(ent)
    assert [m["autor"] for m in convs["1"]] == ["cliente", "atendente"] and convs["1"][1]["texto"] == "Oi, tudo bem?"
    assert resumo["linhas_invalidas"] == 3 and resumo["arquivos"] == 2


def test_entrada_sem_arquivo_ou_sem_mensagem_valida_e_recusada(tmp_path):
    (tmp_path / "vazia").mkdir()
    with pytest.raises(ErroMente, match="nem .csv"):
        historico.ler_conversas(tmp_path / "vazia")
    (tmp_path / "ruim").mkdir()
    (tmp_path / "ruim" / "a.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ErroMente, match="nenhuma mensagem válida"):
        historico.ler_conversas(tmp_path / "ruim")


# ---------------------------------------------------------------------------------------------------- recusa dentro do repositório
def test_recusa_saida_dentro_do_repositorio(tmp_path):
    for destino in (RAIZ / "saidas" / "historico", RAIZ / "mente" / "x", RAIZ, EXEMPLO.parent / "outro", RAIZ / "docs" / ".." / "qualquer"):
        with pytest.raises(ErroMente, match="repositório"):
            historico.validar_pasta(destino, "a saída")
    git = tmp_path / "outro-repo"
    (git / ".git").mkdir(parents=True)
    with pytest.raises(ErroMente, match="repositório"):
        historico.validar_pasta(git / "dados", "a saída")
    assert historico.validar_pasta(tmp_path / "fora", "a saída") == (tmp_path / "fora").resolve()
    assert historico.validar_pasta(EXEMPLO / "saida", "a saída")


def test_importar_recusa_e_nao_cria_nada(tmp_path, capsys):
    alvo = RAIZ / "saidas" / "historico-recusado"
    assert historico.main(["importar", "--entrada", str(EXEMPLO), "--saida", str(alvo)]) == 1
    assert "repositório" in capsys.readouterr().err and not alvo.exists()
    # o dado de empresa também não pode estar dentro de um repositório
    assert historico.main(["importar", "--entrada", str(RAIZ / "docs"), "--saida", str(tmp_path / "s")]) == 1
    assert not (tmp_path / "s").exists()


def test_extrair_recusa_saida_no_repositorio(mascarado, capsys):
    saida, _ = mascarado
    assert historico.main(["extrair", "--entrada", str(saida), "--saida", str(RAIZ / "saidas" / "banco.json")]) == 1
    assert not (RAIZ / "saidas" / "banco.json").exists()


# ---------------------------------------------------------------------------------------------------- extração
def test_extrair_so_aceita_pasta_mascarada_e_intacta(mascarado, tmp_path):
    saida, _ = mascarado
    with pytest.raises(ErroMente, match="gravada por `importar`"):
        historico.carregar_mascarado(str(tmp_path))
    arq = saida / historico.ARQ_MASCARADO
    arq.write_text(arq.read_text(encoding="utf-8") + json.dumps({"conversa": "c0001", "autor": "cliente", "texto": "ok", "mes": ""}) + "\n", encoding="utf-8")
    with pytest.raises(ErroMente, match="hash diferente"):
        historico.carregar_mascarado(str(saida))


def test_extrair_recusa_texto_com_residuo_mesmo_com_hash_certo(mascarado):
    saida, rel = mascarado
    arq = saida / historico.ARQ_MASCARADO
    corpo = arq.read_text(encoding="utf-8") + json.dumps({"conversa": "c0001", "autor": "cliente", "texto": "meu email é a@b.com", "mes": ""}) + "\n"
    arq.write_text(corpo, encoding="utf-8")
    import hashlib
    rel["saida_sha256"] = hashlib.sha256(corpo.encode("utf-8")).hexdigest()
    (saida / historico.ARQ_RELATORIO).write_text(json.dumps(rel), encoding="utf-8")
    with pytest.raises(ErroMente, match="resíduo"):
        historico.carregar_mascarado(str(saida))


def test_backend_pago_exige_teto_e_nao_chama_rede(mascarado, tmp_path, sem_rede, capsys):
    saida, _ = mascarado
    assert historico.main(["extrair", "--entrada", str(saida), "--saida", str(tmp_path / "b.json"), "--backend", "gateway"]) == 1
    assert "teto" in capsys.readouterr().err and not (tmp_path / "b.json").exists()


def test_estimar_nao_chama_rede_nem_exige_teto(mascarado, sem_rede, capsys):
    saida, _ = mascarado
    assert historico.main(["extrair", "--entrada", str(saida), "--estimar", "--backend", "gateway"]) == 0
    est = json.loads(capsys.readouterr().out)
    assert est["pior_caso_usd"] > 0 and est["conversas"] == 54 and est["chamadas_de_extracao"] >= 1 and "suposicoes" in est


@pytest.fixture
def banco(mascarado, tmp_path):
    saida, _ = mascarado
    destino = tmp_path / "banco" / "banco-da-loja.json"
    assert historico.main(["extrair", "--entrada", str(saida), "--saida", str(destino)]) == 0
    return destino


def test_o_banco_tem_o_formato_do_banco_de_atendimento(banco):
    b = atendimento.carregar_arquivo(banco, banco.stem)  # a mesma validação do banco geral
    assert len(b.itens) >= 10 and {i["grupo"] for i in b.itens} <= set(atendimento.GRUPOS)
    textos = {i["texto"] for i in b.itens}
    assert {"Produto: tênis de corrida", "Problema: atraso na entrega", "Objeção: preço alto"} <= textos
    # o que aparece menos que o mínimo não entra (a meia de compressão, a desconfiança, o "achei mais barato")
    assert not any("meia" in t or "desconfiança" in t or "mais barato" in t for t in textos)
    for i in b.itens:
        assert i["contagem"]["conversas"] >= historico.MINIMO_PADRAO and i["contagem"]["conversas"] <= i["contagem"]["de"] == 54
        assert i["exemplo"].strip()
        for campo in ("texto", "quando_se_aplica", "orientacao"):  # sem número, aspas nem valor, como o banco geral
            assert not any(c.isdigit() or c in '"%<>' for c in i[campo]) and "R$" not in i[campo], (i["id"], campo)
        assert not any(f in json.dumps(i, ensure_ascii=False) for f in FALSOS)
    assert any("resolvidas" in i["contagem"] for i in b.itens)


def test_a_contagem_e_feita_em_codigo_sobre_o_texto(banco, mascarado):
    saida, _ = mascarado
    convs, _ = historico.carregar_mascarado(str(saida))
    item = next(i for i in json.loads(banco.read_text(encoding="utf-8"))["itens"] if i["texto"] == "Objeção: vou pensar")
    reais = sum(1 for msgs in convs.values() if any(m["autor"] == "cliente" and "vou pensar" in m["texto"].lower() for m in msgs))
    assert item["contagem"]["conversas"] >= reais - 1 and item["exemplo"] in {m["texto"] for ms in convs.values() for m in ms}


def test_banco_de_falas_da_casa(banco):
    f = banco.parent / f"{banco.stem}-falas.json"
    dados = json.loads(f.read_text(encoding="utf-8"))
    assert dados["itens"] and all(i["texto"] and i["situacao"] and i["reflexo_ok"] is False and i["persona"] == "" for i in dados["itens"])
    assert not any(x in json.dumps(dados, ensure_ascii=False) for x in FALSOS)
    import os
    os.environ["MENTE_FALAS_DIR"] = str(banco.parent)
    try:
        assert len(falas.carregar_banco(f.stem).itens) == len(dados["itens"])  # carrega como o banco de falas do projeto
    finally:
        del os.environ["MENTE_FALAS_DIR"]


class _ModeloQueInventa(TransporteMock):
    """Devolve um item com trecho que não existe, outro com número na resolução e um válido."""

    async def chat(self, modelo, mensagens, max_tokens=600, temperatura=0.7):
        if "PAPEL: extrator de histórico" in mensagens[0]["content"]:
            ids = [l[4:].strip() for l in mensagens[-1]["content"].splitlines() if l.startswith("### ")]
            itens = [{"tipo": "problema", "rotulo": "cliente pede viagem grátis", "trecho": "quero uma viagem de graça para Paris", "resolucao": "Dar a viagem."},
                     {"tipo": "problema", "rotulo": "atraso", "trecho": "Meu pedido está atrasado", "resolucao": "Prometer entrega em 3 dias."}]
            return json.dumps({"conversas": [{"conversa": c, "itens": itens} for c in ids]})
        return await super().chat(modelo, mensagens, max_tokens, temperatura)


def test_o_que_o_modelo_inventa_nao_entra(mascarado):
    saida, rel = mascarado
    convs, _ = historico.carregar_mascarado(str(saida))
    banco, _, resumo = asyncio.run(historico._extrair(_ModeloQueInventa(), "m", convs, rel, 1, 8, 2, 10, "x"))
    textos = {i["texto"] for i in banco["itens"]}
    assert not any("viagem" in t for t in textos)  # trecho inexistente: descartado
    assert resumo["descartes"]["trecho_nao_existe_na_conversa"] > 0
    # o trecho "Meu pedido está atrasado" existe em UMA conversa; a resolução com número é recusada e o rótulo fica sem orientação
    assert "Problema: atraso" not in textos and resumo["descartes"]["resolucao_com_numero_ou_marca"] >= 1


# ---------------------------------------------------------------------------------------------------- entra como fonte do atendimento
def test_config_aceita_empresa_e_recusa_o_resto():
    Config(atendimento={**Config().atendimento, "fonte": "empresa:/algum/lugar.json"})
    for ruim in ("empresa:", "empresa:  ", "empresas:x", "outra"):
        with pytest.raises(ValueError, match="atendimento.fonte"):
            Config(atendimento={**Config().atendimento, "fonte": ruim})


def test_o_banco_da_empresa_acende_como_fonte_do_atendimento(banco):
    cfg = Config(atendimento={**Config().atendimento, "ativo": True, "fonte": f"empresa:{banco}", "minimo": 0.25})
    res = asyncio.run(atendimento.acender(TransporteMock(), cfg, "Meu pedido está atrasado, a entrega não chegou e o rastreio parou"))
    assert res["rastro"]["banco"] == banco.stem and res["rastro"]["neuronios"] == len(atendimento.carregar_arquivo(banco, "x").itens)
    assert res["orientacoes"] and all(o["id"].startswith("emp-") for o in res["orientacoes"])
    assert "atraso" in " ".join(o["texto"] for o in res["orientacoes"]).lower()
    assert atendimento.orientacoes_em_texto(res["orientacoes"]).startswith("- Quando ")


def test_a_orientacao_da_empresa_chega_ao_integrador(banco):
    cfg = Config(atendimento={**Config().atendimento, "ativo": True, "fonte": f"empresa:{banco}", "minimo": 0.25})
    t = TransporteMock()
    asyncio.run(pipeline.executar(t, cfg, "Meu pedido está atrasado, a entrega não chegou e o rastreio parou", [], estado=EstadoConversa()))
    prompts = [r["mensagens"][-1]["content"] for r in t.registro if r["tipo"] == "chat" and "PAPEL: integrador" in r["mensagens"][0]["content"]]
    assert prompts and "ORIENTAÇÕES DE ATENDIMENTO" in prompts[0]


def test_o_hash_da_versao_acompanha_o_banco_da_empresa(banco, tmp_path):
    cfg = Config(atendimento={**Config().atendimento, "ativo": True, "fonte": f"empresa:{banco}"})
    antes = vs._hash("x", b"a", "", "", vs._bancos_extras(cfg))
    banco.write_text(banco.read_text(encoding="utf-8").replace("\n", "\n "), encoding="utf-8")
    assert vs._hash("x", b"a", "", "", vs._bancos_extras(cfg)) != antes


def test_empresa_inexistente_da_erro_claro(tmp_path):
    cfg = Config(atendimento={**Config().atendimento, "ativo": True, "fonte": f"empresa:{tmp_path / 'nao-existe.json'}"})
    with pytest.raises(ErroMente, match="inexistente"):
        asyncio.run(atendimento.acender(TransporteMock(), cfg, "oi"))


# ---------------------------------------------------------------------------------------------------- o exemplo versionado
def test_o_exemplo_versionado_esta_em_dia(tmp_path):
    """Refazer o exemplo no mock dá byte a byte o que está em exemplos/historico-ficticio/saida."""
    historico.importar(str(EXEMPLO), str(tmp_path / "m"))
    assert historico.main(["extrair", "--entrada", str(tmp_path / "m"), "--saida", str(tmp_path / "banco-da-loja.json")]) == 0
    guardado = EXEMPLO / "saida"
    for rel in ("banco-da-loja.json", "banco-da-loja-falas.json"):
        assert (tmp_path / rel).read_bytes() == (guardado / rel).read_bytes(), rel
    for arq in (tmp_path / "m").iterdir():
        assert arq.read_bytes() == (guardado / "mascarado" / arq.name).read_bytes(), arq.name
