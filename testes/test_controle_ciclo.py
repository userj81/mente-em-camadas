"""Testes do controle ReAct justo em ciclo no mesmo turno (plano.forma = 'unico_ciclo')."""

from __future__ import annotations

import asyncio
import json

from mente import config, controle_acoes, executor, pipeline
from mente.estado import EstadoConversa
from mente.mock import TransporteMock


class _TransReAct(TransporteMock):
    """Simula um modelo único ReAct: passo 1 consulta P-1003, passo 2 responde vendo o resultado no mesmo turno."""

    def __init__(self):
        super().__init__()
        self.chamadas_chat = 0

    async def chat(self, modelo, mensagens, max_tokens=600, temperatura=0.7):
        self.chamadas_chat += 1
        self.registro.append({"tipo": "chat", "modelo": modelo, "mensagens": mensagens})
        if self.chamadas_chat == 1:
            return json.dumps({
                "acoes": [{"acao": "consultar_pedido", "argumentos": {"pedido": "P-1003"}}],
                "rompante": None,
                "fala": "",
            })
        # Verifica que o resultado do passo 1 chegou no MESMO turno
        assert "o caminhão quebrou em 25/11" in mensagens[-1]["content"]
        return json.dumps({
            "acoes": [],
            "rompante": None,
            "fala": "Seu pedido P-1003 está em transporte, o caminhão quebrou em 25/11 e a nova previsão é 02/12.",
        })


def test_controle_react_consulta_e_responde_no_mesmo_turno():
    cfg = config.Config(
        modo_geracao="controle_persona",
        plano={**config.Config().plano, "forma": "unico_ciclo", "passos_max": 4},
    )
    t = _TransReAct()
    est = EstadoConversa(acoes=executor.estado_inicial())
    res = asyncio.run(pipeline.executar(t, cfg, "Cadê o meu pedido P-1003?", (), estado=est))
    assert t.chamadas_chat == 2
    assert "02/12" in res.fala
    assert res.acoes["forma"] == "unico_ciclo"
    assert len(res.acoes["itens"]) == 1
    assert res.acoes["itens"][0]["acao"] == "consultar_pedido"
    assert res.acoes["itens"][0]["estado"] == "feito"


def test_controle_react_respeita_trava_sem_volta_do_executor():
    class _TransCancela(TransporteMock):
        def __init__(self):
            super().__init__()
            self.n = 0

        async def chat(self, modelo, mensagens, max_tokens=600, temperatura=0.7):
            self.n += 1
            if self.n == 1:
                return json.dumps({"acoes": [{"acao": "cancelar_pedido", "argumentos": {"pedido": "P-1006"}}], "rompante": None, "fala": ""})
            assert "AGUARDANDO CONFIRMAÇÃO" in mensagens[-1]["content"]
            return json.dumps({"acoes": [], "rompante": None, "fala": "Posso confirmar o cancelamento do P-1006?"})

    cfg = config.Config(
        modo_geracao="controle_persona",
        plano={**config.Config().plano, "forma": "unico_ciclo", "passos_max": 4},
    )
    est = EstadoConversa(acoes=executor.estado_inicial())
    res = asyncio.run(pipeline.executar(_TransCancela(), cfg, "Cancela o P-1006 agora!", (), estado=est))
    assert res.acoes["itens"][0]["estado"] == "confirmacao"
    assert est.acoes["mundo"]["pedidos"]["P-1006"]["status"] == "separando"
    assert "confirmar" in res.fala


def test_controle_react_respeita_plano_temperatura_e_valida_intervalo():
    import pytest

    temps: list[float] = []

    class _TransTemp(TransporteMock):
        async def chat(self, modelo, mensagens, max_tokens=600, temperatura=0.7):
            temps.append(temperatura)
            return json.dumps({"acoes": [], "rompante": None, "fala": "Oi!"})

    cfg = config.Config(
        modo_geracao="controle_persona",
        plano={**config.Config().plano, "forma": "unico_ciclo", "temperatura": 0.2},
    )
    asyncio.run(pipeline.executar(_TransTemp(), cfg, "Oi!", (), estado=EstadoConversa(acoes=executor.estado_inicial())))
    assert temps == [0.2]

    with pytest.raises(ValueError):
        config.Config(modo_geracao="controle_persona", plano={**config.Config().plano, "forma": "unico_ciclo", "temperatura": 2.5})
