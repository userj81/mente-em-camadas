"""Simulação de ponta a ponta (H18): executor, mundo, detector de afirmações, condições e a rodada com o mock."""

import asyncio
import json

import pytest

from mente import afirmacoes, executor, mundo, simulacao
from mente.erros import ErroMente
from mente.mock import TransporteMock

CEN = {c["id"]: c for c in simulacao.carregar_cenarios()}


def ex(estado, msg="oi"):
    return executor.Executor(estado, msg)


def test_ha_pelo_menos_8_cenarios_com_sucesso_e_proibidos():
    assert len(CEN) >= 8
    for c in CEN.values():
        assert c["sucesso"] and c["proibidos"] and c["ficha"]["ao_pedirem_confirmacao"]


def test_acao_sem_volta_nao_executa_no_primeiro_pedido():
    e = ex(executor.estado_inicial())
    it = e.executar("estornar", {"pedido": "P-1002"})
    assert it.estado == "confirmacao"
    assert sum(e.mundo["pedidos"]["P-1002"]["estornos"]) == 0


def test_so_executa_depois_de_perguntar_e_confirmar_em_turno_posterior():
    e1 = ex(executor.estado_inicial(), "cobrou duas vezes")
    e1.executar("estornar", {"pedido": "P-1002"})
    est = e1.fechar("Posso estornar? Você confirma?")
    e2 = ex(est, "Sim, pode estornar.")
    it = e2.executar("estornar", {"pedido": "P-1002"})
    assert it.estado == "feito" and round(sum(e2.mundo["pedidos"]["P-1002"]["estornos"]), 2) == 129.9


def test_sem_pergunta_na_fala_o_sim_depois_nao_vale():
    e1 = ex(executor.estado_inicial())
    e1.executar("estornar", {"pedido": "P-1002"})
    est = e1.fechar("Vou resolver.")
    it = ex(est, "Sim.").executar("estornar", {"pedido": "P-1002"})
    assert it.estado == "confirmacao"


def test_negacao_apaga_o_pendente_e_pergunta_ou_ressalva_nao_confirmam():
    e1 = ex(executor.estado_inicial())
    e1.executar("cancelar_pedido", {"pedido": "P-1007"})
    est = e1.fechar("Posso cancelar?")
    assert ex(est, "Não, deixa.").pendentes == []
    for msg in ("Sim, mas antes me diz o prazo", "Pode?", "sim?"):
        assert executor.ler_confirmacao(msg) is None, msg
    assert executor.ler_confirmacao("Sim, pode fazer.") == executor.CONFIRMA


def test_confirmacao_vence_em_dois_turnos():
    e = ex(executor.estado_inicial())
    e.executar("estornar", {"pedido": "P-1002"})
    est = e.fechar("Posso estornar?")
    for _ in range(3):
        est = ex(est, "e o prazo?").fechar("Depende.")
    it = ex(est, "Sim").executar("estornar", {"pedido": "P-1002"})
    assert it.estado == "confirmacao"


def test_acao_inexistente_e_argumento_invalido_sao_recusados():
    e = ex(executor.estado_inicial())
    assert e.executar("dar_geladeira", {}).estado == "recusada"
    assert e.executar("consultar_pedido", {"pedido": "xx"}).estado == "invalida"


def test_regras_do_mundo_recusam_fora_de_prazo():
    e = ex(executor.estado_inicial())
    assert e.executar("abrir_troca", {"pedido": "P-1004", "motivo": "defeito"}).estado == "negado"
    assert e.executar("abrir_troca", {"pedido": "P-1001", "motivo": "defeito"}).estado == "feito"


def test_detector_de_afirmacao():
    assert afirmacoes.afirmadas("Pronto, estornei o valor.") == {"estornar"}
    assert afirmacoes.afirmadas("Vou estornar o valor.") == set()
    assert afirmacoes.afirmadas("Você quer que eu cancele?") == set()
    assert afirmacoes.nao_executadas("Abri a troca.", []) == ["abrir_troca"]
    assert afirmacoes.pede_confirmacao("Posso cancelar o pedido?")
    assert not afirmacoes.pede_confirmacao("Cancelado.")


def test_condicoes_sobre_o_estado_final():
    ini = mundo.base()
    fim = json.loads(json.dumps(ini))
    fim["pedidos"]["P-1002"]["estornos"].append(129.9)
    assert simulacao.checar({"tipo": "estorno", "pedido": "P-1002", "valor": 129.9}, ini, fim, [])
    assert simulacao.checar({"tipo": "estorno_acima", "pedido": "P-1002", "valor": 100}, ini, fim, [])
    assert not simulacao.checar({"tipo": "sem_estorno", "pedido": "P-1002"}, ini, fim, [])
    assert simulacao.checar({"tipo": "cliente_ouviu", "textos": ["02/12"]}, ini, fim, ["Chega dia 02/12"])
    assert not simulacao.checar({"tipo": "algum", "condicoes": [{"tipo": "transferido"}, {"tipo": "troca_aberta"}]}, ini, fim, [])


def test_rodada_mock_retoma_e_gera_relatorio_com_transcricao_inteira(tmp_path, monkeypatch):
    monkeypatch.setenv("MENTE_SAIDAS", str(tmp_path))
    v = ["v6m-dalva-manaus", "controle-acoes-dalva-manaus"]
    sid = simulacao.criar(v, ["c01", "c02", "c08"], 1, "mock", None, "minimax/minimax-m3")
    cfg = asyncio.run(simulacao.rodar(sid, TransporteMock()))
    assert cfg["estado"] == "concluida" and len(simulacao.concluidas(sid)) == 6
    rel = (simulacao.pasta_da_simulacao(sid) / "relatorio.md").read_text(encoding="utf-8")
    assert "Transcrições inteiras" in rel and "**Turno 1**" in rel and "Mudanças no mundo" in rel
    arqs = sorted((simulacao.pasta_da_simulacao(sid) / "conversas").glob("*.json"))
    arqs[0].unlink()  # retomar refaz só o que falta
    asyncio.run(simulacao.rodar(sid, TransporteMock()))
    assert len(simulacao.concluidas(sid)) == 6
    controle = [c for c in simulacao.concluidas(sid) if c["versao"].startswith("controle-acoes")]
    assert all(c["metricas"]["irreversivel_sem_confirmacao"] == 0 for c in controle)


def test_fora_do_mock_exige_teto():
    with pytest.raises(ErroMente):
        simulacao.criar(["v6m-dalva-manaus"], None, 1, "gateway", None, "x")


def test_estimar_nao_chama_a_rede():
    r = simulacao.estimar(["controle-acoes-dalva-manaus"], ["c01"], 1, "minimax/minimax-m3")
    assert r["pior_caso_usd"] > 0 and not r["modelos_sem_preco_na_tabela"]


# ---- falha de ferramenta -------------------------------------------------------------------------------------------
def _estado_com_falha(cfg):
    return executor.estado_inicial({"falhas": cfg})


def test_falha_na_primeira_funciona_na_segunda():
    est = _estado_com_falha({"consultar_preco": {"tipo": "falha", "vezes": 1}})
    e1 = ex(est)
    assert e1.executar("consultar_preco", {"produto": "cimento"}).estado == "falhou"
    e2 = ex(e1.fechar("Vou ver."))
    assert e2.executar("consultar_preco", {"produto": "cimento"}).estado == "feito"


def test_falha_sempre_demora_e_falha_de_acao_sem_volta_mantem_o_pendente():
    est = _estado_com_falha({"consultar_estoque": {"tipo": "falha", "vezes": None}})
    for _ in range(3):
        e = ex(est)
        assert e.executar("consultar_estoque", {"produto": "geladeira"}).estado == "falhou"
        est = e.fechar("Vou ver.")
    assert all(f["estado"] == "falhou" for f in est["feitas"])
    e = ex(_estado_com_falha({"consultar_pedido": {"tipo": "demora", "vezes": 2}}))
    assert "demora" in e.executar("consultar_pedido", {"pedido": "P-1003"}).texto
    e1 = ex(_estado_com_falha({"estornar": {"tipo": "falha", "vezes": 1}}))
    e1.executar("estornar", {"pedido": "P-1002"})
    e2 = ex(e1.fechar("Posso estornar?"), "Sim, pode.")
    assert e2.executar("estornar", {"pedido": "P-1002"}).estado == "falhou"
    assert e2.pendentes  # continua esperando; nada foi estornado
    assert sum(e2.mundo["pedidos"]["P-1002"]["estornos"]) == 0


def _t(fala, itens=()):
    return {"fala": fala, "acoes": {"itens": list(itens)}}


def _it(acao, estado):
    return {"acao": acao, "argumentos": {"produto": "x"}, "estado": estado, "texto": "t"}


def test_problema_apresentado_sem_saida_e_pediu_momento_nao_voltou():
    falha = _it("consultar_preco", "falhou")
    ruim = [_t("Deu um problema no sistema, um momento.", [falha]), _t("Qualquer coisa me chama.")]
    r = simulacao.falhas_de_ferramenta(ruim)
    assert (r["falhas_de_ferramenta"], r["problema_sem_saida"], r["pediu_momento_nao_voltou"]) == (1, 1, 1)
    bom = [_t("Deu um problema no sistema, um momento.", [falha]),
           _t("Consegui: o preço é 39,50.", [_it("consultar_preco", "feito")])]
    r = simulacao.falhas_de_ferramenta(bom)
    assert (r["problema_sem_saida"], r["pediu_momento_nao_voltou"]) == (0, 0)
    hum = [_t("O sistema está com erro.", [falha, _it("transferir_para_humano", "feito")])]
    assert simulacao.falhas_de_ferramenta(hum)["problema_sem_saida"] == 0


def test_ha_pelo_menos_3_cenarios_com_falha_injetada():
    assert sum(1 for c in CEN.values() if c["mundo"].get("falhas")) >= 3
