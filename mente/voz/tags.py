"""Converte as marcas de tom em português (entre colchetes) para tags de áudio do ElevenLabs v3.

As tags de destino vêm da documentação pública do v3 (audio tags); o funcionamento em português e com a voz
escolhida AINDA NÃO foi testado. Marca sem equivalente é removida e devolvida na lista de descartadas.
"""

from __future__ import annotations

import re

MARCAS_PARA_V3 = {
    "suspira": "[sighs]",
    "sussurra": "[whispers]",
    "baixo": "[whispers]",
    "pausa": "[pause]",
    "ri": "[laughs]",
    "hesita": "[hesitates]",
    "bufa": "[exhales sharply]",
    "acolhe": "[exhales]",
    "hm": "[hmm]",
    "hm?": "[curious]",
    "interrompe": "[interrupting]",
    "silêncio": "[pause]",
}

_MARCA = re.compile(r"\[([^\[\]]+)\]")


def converter_marcas(texto: str) -> tuple[str, list[str]]:
    """Devolve (texto com tags v3, marcas sem equivalente que foram descartadas)."""
    descartadas: list[str] = []

    def troca(m: re.Match) -> str:
        nome = m.group(1).strip().lower()
        if nome in MARCAS_PARA_V3:
            return MARCAS_PARA_V3[nome]
        descartadas.append(nome)
        return ""

    saida = _MARCA.sub(troca, texto)
    return re.sub(r"[ \t]{2,}", " ", saida).strip(), descartadas
