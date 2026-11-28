"""Sensibilidade ao instinto (H7): quanto a fala muda quando o painel é o real e quando é NEUTRO.

A mesma mensagem e o MESMO rascunho passam duas vezes pelo integrador, uma com o painel real (e as memórias acesas, o
modo e a nota de conflito reais) e outra com um painel neutro (valores médios, sem emoção dominante, sem memórias,
modo regulado, sem conflito). Quanto mais a fala muda, mais o sentimento manda na fala. Mede-se a diferença de
comprimento, de marcas de tom, de hesitações e a distância lexical (1 − Jaccard das palavras, sem acento).
"""

from __future__ import annotations

import re
import unicodedata

from .conflito import Nota
from .painel import Painel

_MARCAS = re.compile(r"\[[^\]]+\]")
_HESITACAO = re.compile(r"\[(hesita|pausa|hm|silêncio|interrompe)\]|\.\.\.|…|quer dizer|n[ãa]o [ée] isso", re.I)


def painel_neutro() -> Painel:
    """Valores médios: nenhuma dimensão marcada (0,5), valência e excitação no meio, reflexo disperso."""
    from .painel import REFLEXOS

    n = len(REFLEXOS)
    return Painel(0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, "pergunta", 1 / n, 3.0, 3.0, reflexo_probs={k: 1 / n for k in REFLEXOS})


def nota_neutra() -> Nota:
    return Nota(0.0, "sem_conflito")


def _palavras(t: str) -> set[str]:
    t = unicodedata.normalize("NFD", _MARCAS.sub(" ", t).lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return set(re.findall(r"[a-z0-9]+", t))


def distancia_lexical(a: str, b: str) -> float:
    pa, pb = _palavras(a), _palavras(b)
    if not pa and not pb:
        return 0.0
    return round(1 - len(pa & pb) / len(pa | pb), 4)


def medir(fala_real: str, fala_neutra: str) -> dict:
    """Diferenças entre a fala com o painel real e a fala com o painel neutro (em módulo, exceto onde indicado)."""
    pr, pn = len(fala_real.split()), len(fala_neutra.split())
    mr, mn = len(_MARCAS.findall(fala_real)), len(_MARCAS.findall(fala_neutra))
    hr, hn = len(_HESITACAO.findall(fala_real)), len(_HESITACAO.findall(fala_neutra))
    return {
        "fala_neutra": fala_neutra,
        "delta_palavras": abs(pr - pn), "delta_palavras_assinado": pr - pn,
        "delta_marcas_de_tom": abs(mr - mn), "delta_hesitacao": abs(hr - hn),
        "distancia_lexical": distancia_lexical(fala_real, fala_neutra),
    }
