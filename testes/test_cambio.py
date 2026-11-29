"""Testes do Câmbio Automático em duas marchas (H26 — mente/cambio.py)."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from mente import cambio, config, conflito, executor, pipeline
from mente.estado import EstadoConversa
from mente.mock import TransporteMock
from mente.painel import Painel
from mente.portao import ROMPANTE


def _cfg_cambio(**extra):
    return config.Config(
        modo_geracao="camadas",
        modelo_racional="mistralai/mistral-nemo",
        modelo_integrador="mistralai/mistral-nemo",
        via_rapida="pauta_do_plano",
        saida_racional="pauta",
        conflito_intencao=True,
        plano={**config.Config().plano, "forma": "jev", "fatos_acumulados": True},
        cambio={
            "ativo": True,
            "modelo_grande": "openai/gpt-4o",
            "limiar_conflito": 0.35,
            "limiar_tensao": 0.60,
            "subir_sem_via_rapida": True,
            "subir_em_rompante": True,
            "subir_em_negacao": True,
            **extra,
        },
    )


def _painel(raiva=0.1, ameaca=0.1, vergonha=0.1, valencia=3.2, excitacao=2.2):
    return Painel(ameaca, raiva, 0.4, 0.4, vergonha, 0.1, 0.2, "acolher", 0.5, valencia, excitacao)


def test_cambio_fica_em_primeira_marcha_em_turno_limpo_via_rapida():
    cfg = _cfg_cambio()
    plano_ok = SimpleNamespace(registro={"itens": [{"acao": "consultar_preco", "estado": "feito"}]})
    dec = cambio.decidir_integrador(cfg, _painel(), conflito.Nota(0.1, "sem_conflito"), "regulado", plano_ok, usou_via_rapida=True)
    assert dec["marcha"] == 1
    assert dec["modelo"] == "mistralai/mistral-nemo"
    assert dec["motivos"] == []


def test_cambio_sobe_para_segunda_marcha_em_tensao_rompante_negacao_e_sem_via_rapida():
    cfg = _cfg_cambio()
    plano_ok = SimpleNamespace(registro={"itens": [{"acao": "consultar_pedido", "estado": "feito"}]})
    # Tensão emocional alta
    d1 = cambio.decidir_integrador(cfg, _painel(raiva=0.8), conflito.Nota(0.1, "sem_conflito"), "regulado", plano_ok, True)
    assert d1["marcha"] == 2 and d1["modelo"] == "openai/gpt-4o" and "tensao_emocional" in d1["motivos"]
    # Rompante
    d2 = cambio.decidir_integrador(cfg, _painel(), conflito.Nota(0.1, "sem_conflito"), ROMPANTE, plano_ok, True)
    assert d2["marcha"] == 2 and "rompante" in d2["motivos"]
    # Ação negada / sensível
    plano_neg = SimpleNamespace(registro={"itens": [{"acao": "estornar", "estado": "negado"}]})
    d3 = cambio.decidir_integrador(cfg, _painel(), conflito.Nota(0.1, "sem_conflito"), "regulado", plano_neg, True)
    assert d3["marcha"] == 2 and "acao_negada_ou_falhou" in d3["motivos"]
    # Caso aberto sem via_rapida (conversa relacional / ambígua)
    d4 = cambio.decidir_integrador(cfg, _painel(), conflito.Nota(0.1, "sem_conflito"), "regulado", None, False)
    assert d4["marcha"] == 2 and "sem_via_rapida" in d4["motivos"]


def test_pipeline_aciona_modelo_certo_conforme_marcha():
    cfg = _cfg_cambio()
    # Turno relacional aberto (sem ações -> sem via_rapida) -> 2ª marcha (gpt-4o)
    t_aberto = TransporteMock()
    r_aberto = asyncio.run(pipeline.executar(t_aberto, cfg, "Oi, só passei pra dar um alô hoje!", (), estado=EstadoConversa(acoes=executor.estado_inicial())))
    assert r_aberto.cambio is not None
    assert r_aberto.cambio["marcha"] == 2
    assert r_aberto.cambio["modelo"] == "openai/gpt-4o"
    modelos_chat = [c["modelo"] for c in t_aberto.registro if c["tipo"] == "chat"]
    assert "openai/gpt-4o" in modelos_chat

    # Turno simples na via_rapida (consulta de preço sem raiva) -> 1ª marcha (mistral-nemo)
    class _TransPreco(TransporteMock):
        async def decidir(self, modelo, estado, perguntas):
            if "acao_consultar_preco" in perguntas:
                return {"acao_consultar_preco": {"type": "noul", "noul": 0.95, "confidence": 0.9}}
            return await super().decidir(modelo, estado, perguntas)

    t_simples = _TransPreco()
    r_simples = asyncio.run(pipeline.executar(t_simples, cfg, "Quanto custa o saco de cimento hoje?", (), estado=EstadoConversa(acoes=executor.estado_inicial())))
    assert r_simples.cambio is not None
    assert r_simples.cambio["marcha"] == 1
    assert r_simples.cambio["modelo"] == "mistralai/mistral-nemo"
    chats_s = [c["modelo"] for c in t_simples.registro if c["tipo"] == "chat"]
    assert chats_s == ["mistralai/mistral-nemo"]


def test_config_rejeita_cambio_sem_modelo_grande_ou_fora_de_camadas():
    with pytest.raises(ValueError):
        config.Config(modo_geracao="camadas", cambio={"ativo": True, "modelo_grande": ""})
    with pytest.raises(ValueError):
        config.Config(modo_geracao="controle_persona", cambio={"ativo": True, "modelo_grande": "openai/gpt-4o"})
