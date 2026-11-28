"""Portão: decide o modo de saída. Regulado (padrão) ou rompante (urgência >= θ E conflito)."""

from __future__ import annotations

from .conflito import Nota
from .painel import Painel

REGULADO = "regulado"
ROMPANTE = "rompante"


def decidir_modo(painel: Painel, nota: Nota, theta: float, limiar_conflito: float) -> str:
    if painel.urgencia() >= theta and nota.conflito(limiar_conflito):
        return ROMPANTE
    return REGULADO
