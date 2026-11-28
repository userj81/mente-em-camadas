"""Portão: decide o modo de saída. Regulado (padrão) ou rompante.

Fórmula base: urgência >= θ E conflito. Fórmula relativa (estudo): urgência − controle >= θ E conflito.
"""

from __future__ import annotations

from .conflito import Nota
from .painel import Painel

REGULADO = "regulado"
ROMPANTE = "rompante"


def decidir_modo(painel: Painel, nota: Nota, theta: float, limiar_conflito: float, controle: float = 0.0) -> str:
    """``controle`` = 0 reproduz a fórmula base."""
    if painel.urgencia() - controle >= theta and nota.conflito(limiar_conflito):
        return ROMPANTE
    return REGULADO
