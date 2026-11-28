import pytest

from conftest import rodar
from mente import transporte
from mente.erros import ErroTransporte, JevIndisponivel, TetoExcedido
from mente.mock import TransporteMock


def test_teto_bloqueia_chamada_nova():
    t = TransporteMock(teto_usd=0.5)
    t.custo_total = 0.5
    with pytest.raises(TetoExcedido):
        rodar(t.chat("m", [{"role": "system", "content": "PAPEL: racional"}, {"role": "user", "content": "x"}]))


def test_openrouter_exige_chave(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(ErroTransporte, match="OPENROUTER_API_KEY"):
        transporte.criar_transporte("openrouter")


def test_gateway_exige_variaveis(monkeypatch):
    monkeypatch.delenv("MENTE_GATEWAY_URL", raising=False)
    monkeypatch.delenv("MENTE_GATEWAY_TOKEN_FILE", raising=False)
    with pytest.raises(ErroTransporte, match="MENTE_GATEWAY_URL"):
        transporte.criar_transporte("gateway")


def test_gateway_monta_envelope_e_le_data(monkeypatch, tmp_path):
    arq = tmp_path / "token.env"
    arq.write_text("OUTRA=1\nMENTE_GATEWAY_TOKEN=segredo-de-teste\n")
    monkeypatch.setenv("MENTE_GATEWAY_URL", "http://gw.invalido")
    monkeypatch.setenv("MENTE_GATEWAY_TOKEN_FILE", str(arq))
    visto = {}

    def falso(url, metodo, corpo, cab):
        visto.update(url=url, corpo=corpo, cab=cab)
        return {"success": True, "status": 200, "data": {
            "answers": {"x": {"type": "noul", "noul": 0.5}}, "usage": {"input_tokens": 10, "output_tokens": 0, "cost": 0.0001}}}

    monkeypatch.setattr(transporte, "_http", falso)
    t = transporte.criar_transporte("gateway")
    r = rodar(t.decidir("typesafe/jev-1.14", {"mensagem": "oi"}, {"x": {"type": "noul", "instructions": "?"}}))
    assert r == {"x": {"type": "noul", "noul": 0.5}}
    assert visto["url"] == "http://gw.invalido/proxy"
    assert visto["corpo"]["service"] == "openrouter" and visto["corpo"]["endpoint"] == "/systemone"
    assert visto["corpo"]["body"]["model"] == "typesafe/jev-1.14"
    assert visto["cab"]["X-Proxy-Auth"] == "segredo-de-teste"
    assert t.custo_total == pytest.approx(0.0001)


def test_erro_http_na_decisao_vira_jev_indisponivel(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "chave-de-teste")

    def falso(url, metodo, corpo, cab):
        raise ErroTransporte("HTTP 404")

    monkeypatch.setattr(transporte, "_http", falso)
    t = transporte.criar_transporte("openrouter")
    with pytest.raises(JevIndisponivel):
        rodar(t.decidir("typesafe/jev-1.14", "x", {}))


def test_chat_tenta_de_novo_sem_reasoning(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "chave-de-teste")
    corpos = []

    def falso(url, metodo, corpo, cab):
        corpos.append(corpo)
        if "reasoning" in corpo:
            raise ErroTransporte("HTTP 400")
        return {"choices": [{"message": {"content": "oi"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 2, "cost": 0.00001}}

    monkeypatch.setattr(transporte, "_http", falso)
    t = transporte.criar_transporte("openrouter")
    assert rodar(t.chat("m", [{"role": "user", "content": "x"}])) == "oi"
    assert len(corpos) == 2 and "reasoning" not in corpos[1]
