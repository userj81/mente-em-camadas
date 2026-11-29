"""Boca: tempo de cada letra (devolvido pelo motor de voz) -> formas de boca no padrão ARKit.

Simplificação declarada: a forma sai da LETRA, não do som. Serve para a boca acompanhar a fala; um mapa de sons do
português fica para depois. Etiquetas entre colchetes não são faladas e são ignoradas.
"""

from __future__ import annotations

import unicodedata

_LADOS = lambda nome, v: {f"{nome}Left": v, f"{nome}Right": v}  # noqa: E731

FORMAS: dict[str, dict[str, float]] = {
    "a": {"jawOpen": 0.36},
    "e": {"jawOpen": 0.22, **_LADOS("mouthStretch", 0.18)},
    "i": {"jawOpen": 0.10, **_LADOS("mouthStretch", 0.30)},
    "o": {"jawOpen": 0.26, "mouthFunnel": 0.38},
    "u": {"jawOpen": 0.10, "mouthPucker": 0.45},
    "m": _LADOS("mouthPress", 0.4),
    "b": _LADOS("mouthPress", 0.4),
    "p": _LADOS("mouthPress", 0.4),
    "f": {"jawOpen": 0.06, "mouthRollLower": 0.35},
    "v": {"jawOpen": 0.06, "mouthRollLower": 0.35},
}
CONSOANTE = {"jawOpen": 0.08}
PAUSA_S = 0.15  # silêncio maior que isso fecha a boca


def _letra(c: str) -> str:
    return unicodedata.normalize("NFD", c.lower())[0]


def boca(alinhamento: dict) -> list[dict]:
    """Quadros-chave {"t": segundos, "blendshapes": {...}}; a página interpola entre eles."""
    chaves: list[dict] = [{"t": 0.0, "blendshapes": {}}]
    dentro, fim_anterior = False, 0.0
    for c, ini, fim in zip(alinhamento["characters"], alinhamento["character_start_times_seconds"],
                           alinhamento["character_end_times_seconds"]):
        if c == "[":
            dentro = True
        if dentro:
            dentro = c != "]"
            fim_anterior = fim
            continue
        letra = _letra(c)
        if not letra.isalpha():
            continue
        if ini - fim_anterior > PAUSA_S:
            chaves.append({"t": round(fim_anterior + 0.06, 3), "blendshapes": {}})
            chaves.append({"t": round(ini - 0.04, 3), "blendshapes": {}})
        chaves.append({"t": round((ini + fim) / 2, 3), "blendshapes": FORMAS.get(letra, CONSOANTE)})
        fim_anterior = fim
    chaves.append({"t": round(fim_anterior + 0.12, 3), "blendshapes": {}})
    return chaves
