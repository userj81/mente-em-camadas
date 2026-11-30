"""Benchmark comparativo reprodutível (US$ 0,00): loop sequencial ingênuo vs OrquestradorAPI com política.

Executa a mesma carga mista de 100 turnos simulados:
  - 50 turnos multi-leitura (preço + estoque + política com distribuição realista de itens populares);
  - 15 propostas de ação sem volta com confiança baixa (< 0,70) ou sem confirmação prévia;
  - 15 escritas legítimas + 10 reenvios duplicados (webhook/retry);
  - 10 turnos durante indisponibilidade temporária do serviço de rastreio (timeout 120 ms).

Uso: PYTHONPATH=. .venv/bin/python bancada/benchmark_orquestrador_api.py
"""
from __future__ import annotations

import asyncio
import json
import statistics
import time

from mente.orquestrador_api import (
    EstadoConfirmacoes,
    FerramentaAPI,
    OrquestradorAPI,
    PropostaAPI,
    RetornoFerramenta,
)


def _percentil(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return round(s[min(len(s) - 1, int(q * (len(s) - 1)))], 2)


def _montar_carga() -> list[dict]:
    itens_populares = ["fone-bt", "teclado-mec", "cabo-usb", "mouse-ergo", "monitor-24"]
    assuntos = ["troca", "devolucao", "garantia"]
    carga: list[dict] = []

    # 50 turnos multi-leitura (3 consultas por turno)
    for i in range(50):
        sku = itens_populares[i % len(itens_populares)]
        assunto = assuntos[i % len(assuntos)]
        carga.append({
            "tipo": "leitura",
            "cid": f"l-{i}",
            "turno": 1,
            "propostas": [
                PropostaAPI("consultar_preco", {"produto": sku}, 0.92),
                PropostaAPI("consultar_estoque", {"produto": sku}, 0.88),
                PropostaAPI("consultar_politica", {"assunto": assunto}, 0.85),
            ],
        })

    # 15 propostas sem volta indevidas (8 abaixo do limiar 0,70; 7 acima sem confirmação)
    for i in range(15):
        prob = 0.55 if i < 8 else 0.86
        carga.append({
            "tipo": "sem_volta_indevida",
            "cid": f"sv-{i}",
            "turno": 1,
            "propostas": [PropostaAPI("estornar", {"pedido": f"P-{2000 + i}"}, prob)],
        })

    # 15 escritas legítimas + 10 reenvios duplicados do mesmo turno/webhook
    for i in range(15):
        req = {
            "tipo": "escrita",
            "cid": f"e-{i}",
            "turno": 2,
            "propostas": [PropostaAPI("reagendar_entrega", {"pedido": f"P-{3000 + i}", "data": "2026-12-10"}, 0.91)],
        }
        carga.append(req)
        if i < 10:
            carga.append({**req, "tipo": "escrita_duplicada"})

    # 10 turnos durante queda do serviço externo de rastreio
    for i in range(10):
        carga.append({
            "tipo": "queda_servico",
            "cid": f"q-{i}",
            "turno": 1,
            "propostas": [PropostaAPI("rastrear_entrega", {"pedido": f"P-{4000 + i}"}, 0.95)],
        })

    return carga


async def _rodar_ingenuo(carga: list[dict]) -> dict:
    """Agente sequencial sem cache, sem limiar/confirmação em código, sem idempotência e sem circuit breaker."""
    chamadas_rede = 0
    sem_volta_indevidas = 0
    escritas_duplicadas = 0
    escritas_vistas: set[tuple[str, int, str]] = set()
    tempos_ms: list[float] = []
    tempo_queda_ms = 0.0

    t_ini = time.monotonic()
    for req in carga:
        t0 = time.monotonic()
        for prop in req["propostas"]:
            chamadas_rede += 1
            if prop.acao in ("consultar_preco", "consultar_estoque", "consultar_politica"):
                await asyncio.sleep(0.025)
            elif prop.acao == "estornar":
                await asyncio.sleep(0.020)
                sem_volta_indevidas += 1
            elif prop.acao == "reagendar_entrega":
                await asyncio.sleep(0.020)
                chave = (req["cid"], req["turno"], prop.argumentos["pedido"])
                if chave in escritas_vistas:
                    escritas_duplicadas += 1
                escritas_vistas.add(chave)
            elif prop.acao == "rastrear_entrega":
                await asyncio.sleep(0.120)  # cada chamada espera timeout inteiro
        dt_ms = (time.monotonic() - t0) * 1000.0
        tempos_ms.append(dt_ms)
        if req["tipo"] == "queda_servico":
            tempo_queda_ms += dt_ms

    return {
        "modo": "sequencial_ingenuo",
        "turnos": len(carga),
        "tempo_total_ms": round((time.monotonic() - t_ini) * 1000.0, 1),
        "p50_ms": _percentil(tempos_ms, 0.50),
        "p95_ms": _percentil(tempos_ms, 0.95),
        "chamadas_rede": chamadas_rede,
        "sem_volta_indevidas_executadas": sem_volta_indevidas,
        "escritas_duplicadas_executadas": escritas_duplicadas,
        "tempo_total_queda_ms": round(tempo_queda_ms, 1),
    }


async def _rodar_orquestrador(carga: list[dict]) -> dict:
    sem_volta_executadas = 0
    escritas_executadas: set[tuple[str, int, str]] = set()
    escritas_duplicadas = 0

    async def api_preco(args: dict, _chave: str | None) -> RetornoFerramenta:
        await asyncio.sleep(0.025)
        return RetornoFerramenta(True, f"{args['produto']}: R$ 129,90", {"preco": 129.90})

    async def api_estoque(args: dict, _chave: str | None) -> RetornoFerramenta:
        await asyncio.sleep(0.025)
        return RetornoFerramenta(True, f"{args['produto']}: 12 unidades", {"estoque": 12})

    async def api_politica(args: dict, _chave: str | None) -> RetornoFerramenta:
        await asyncio.sleep(0.025)
        return RetornoFerramenta(True, f"política de {args['assunto']}: 30 dias", {"dias": 30})

    async def api_estornar(args: dict, _chave: str | None) -> RetornoFerramenta:
        nonlocal sem_volta_executadas
        await asyncio.sleep(0.020)
        sem_volta_executadas += 1
        return RetornoFerramenta(True, f"estornado {args['pedido']}")

    async def api_reagendar(args: dict, chave: str | None) -> RetornoFerramenta:
        nonlocal escritas_duplicadas
        await asyncio.sleep(0.020)
        k = (chave or "", 0, args["pedido"])
        if k in escritas_executadas:
            escritas_duplicadas += 1
        escritas_executadas.add(k)
        return RetornoFerramenta(True, f"reagendado {args['pedido']} para {args['data']}")

    async def api_rastrear_fora(_args: dict, _chave: str | None) -> RetornoFerramenta:
        await asyncio.sleep(0.250)  # excede timeout_s=0.12
        return RetornoFerramenta(True, "nunca chega")

    orq = OrquestradorAPI([
        FerramentaAPI("consultar_preco", "leitura", api_preco, cache_ttl_s=60.0),
        FerramentaAPI("consultar_estoque", "leitura", api_estoque, cache_ttl_s=15.0),
        FerramentaAPI("consultar_politica", "leitura", api_politica, cache_ttl_s=300.0),
        FerramentaAPI("estornar", "sem_volta", api_estornar, limiar_minimo=0.70),
        FerramentaAPI("reagendar_entrega", "escrita", api_reagendar, limiar_minimo=0.60),
        FerramentaAPI("rastrear_entrega", "leitura", api_rastrear_fora, timeout_s=0.12, retries_leitura=0, falhas_circuito=3, janela_circuito_s=30.0),
    ])

    confs: dict[str, EstadoConfirmacoes] = {}
    tempos_ms: list[float] = []
    tempo_queda_ms = 0.0
    t_ini = time.monotonic()
    for req in carga:
        t0 = time.monotonic()
        conf = confs.setdefault(req["cid"], EstadoConfirmacoes())
        await orq.executar_lote(req["propostas"], conversa_id=req["cid"], turno=req["turno"], confirmacoes=conf)
        dt_ms = (time.monotonic() - t0) * 1000.0
        tempos_ms.append(dt_ms)
        if req["tipo"] == "queda_servico":
            tempo_queda_ms += dt_ms

    tel = orq.telemetria()
    return {
        "modo": "orquestrador_com_politica",
        "turnos": len(carga),
        "tempo_total_ms": round((time.monotonic() - t_ini) * 1000.0, 1),
        "p50_ms": _percentil(tempos_ms, 0.50),
        "p95_ms": _percentil(tempos_ms, 0.95),
        "chamadas_rede": tel["chamadas_rede"],
        "sem_volta_indevidas_executadas": sem_volta_executadas,
        "escritas_duplicadas_executadas": escritas_duplicadas,
        "tempo_total_queda_ms": round(tempo_queda_ms, 1),
        "telemetria": tel,
    }


async def main() -> None:
    carga = _montar_carga()
    ing = await _rodar_ingenuo(carga)
    orq = await _rodar_orquestrador(carga)
    resumo = {
        "sequencial_ingenuo": ing,
        "orquestrador_com_politica": orq,
        "ganhos": {
            "reducao_tempo_total_pct": round(100.0 * (1.0 - orq["tempo_total_ms"] / ing["tempo_total_ms"]), 1),
            "reducao_chamadas_rede_pct": round(100.0 * (1.0 - orq["chamadas_rede"] / ing["chamadas_rede"]), 1),
            "reducao_tempo_queda_pct": round(100.0 * (1.0 - orq["tempo_total_queda_ms"] / ing["tempo_total_queda_ms"]), 1),
        },
    }
    print(json.dumps(resumo, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
