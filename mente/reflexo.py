"""Reflexo: regras fixas, sem modelo. Sai logo depois do instinto, antes do racional terminar."""

from __future__ import annotations

from .painel import Painel

# marca de tom por reflexo escolhido
MARCAS_REFLEXO = {
    "silencio": "[silêncio]",
    "riso": "[ri]",
    "suspiro": "[suspira]",
    "pergunta": "[hm?]",
    "ataque": "[bufa]",
    "acolher": "[acolhe]",
}

PROB_MINIMA = 0.40  # abaixo disso o instinto não está decidido: nenhum reflexo


def gerar_reflexo(painel: Painel) -> str | None:
    if painel.reflexo_prob < PROB_MINIMA:
        return None
    return MARCAS_REFLEXO.get(painel.reflexo)
