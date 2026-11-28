"""Configuração da V1. Tudo ajustável por variável de ambiente ou flag da CLI."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(nome: str, padrao: str) -> str:
    return os.environ.get(nome, padrao)


@dataclass
class Config:
    backend: str = "mock"  # mock | openrouter | gateway
    theta: float = 0.75  # limite de urgência para o rompante
    limiar_conflito: float = 0.30  # distância mínima entre painel e rascunho para haver conflito (a calibrar)
    cortes: dict = field(default_factory=dict)  # cortes por dimensão da verbalização (ver verbalizacao.CORTES_PADRAO)
    reavaliar: bool = False  # devolve o conflito ao racional antes do integrador
    fallback_llm: bool = True  # se o Jev não responder, pergunta por LLM comum
    teto_usd: float | None = None  # trava de gasto acumulado (None = sem trava)
    modelo_instinto: str = field(default_factory=lambda: _env("MENTE_MODELO_INSTINTO", "typesafe/jev-1.14"))
    modelo_conflito: str = field(default_factory=lambda: _env("MENTE_MODELO_CONFLITO", "typesafe/jev-1.14"))
    modelo_racional: str = field(default_factory=lambda: _env("MENTE_MODELO_RACIONAL", "minimax/minimax-m3"))
    modelo_integrador: str = field(default_factory=lambda: _env("MENTE_MODELO_INTEGRADOR", "minimax/minimax-m3"))
    modelo_fallback: str = field(default_factory=lambda: _env("MENTE_MODELO_FALLBACK", "minimax/minimax-m3"))
    max_tokens_racional: int = 700
    max_tokens_integrador: int = 600
