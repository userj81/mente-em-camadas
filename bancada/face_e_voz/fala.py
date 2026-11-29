"""Articulação: a boca movida pelo som do português, não pela letra, com cada parte no seu tempo.

Três passos, todos calculados:

1. ``fonemas``: o texto alinhado ao áudio vira sons do português do Brasil com início e fim (regras de leitura:
   "que" é /ki/, "casa" tem /z/, "não" é nasal, "gente" termina em /tchi/, "h" é mudo).
2. ``trilha``: cada som pede uma posição a três articuladores (mandíbula, arredondar, esticar). O valor em cada
   instante é a média das posições pedidas pelos sons vizinhos, pesada pela dominância de cada um e pela distância no
   tempo (modelo de coarticulação de Cohen e Massaro, 1993). Vogal arredondada domina o lábio e se antecipa: em "tu" a
   boca já faz bico durante o "t". Consoante como /k/ quase não domina e herda a forma da vizinha.
3. Fechamentos obrigatórios: em /p/, /b/ e /m/ os lábios se tocam; em /f/ e /v/ o lábio de baixo encosta nos dentes.
   Não entram na média: são impostos, com rampa rápida, porque é o que o olho mais cobra.

As posições por som e as constantes de tempo são propostas da bancada, a calibrar contra vídeo de fala real.
"""

from __future__ import annotations

import math

VOGAIS = set("aeiouáàâãéêíóôõúü")
FRENTE = set("eiéêí")  # vogais que mudam o som de c, g, qu, gu

# som -> (mandíbula, arredondar, esticar) e dominância em cada um (0 a 1)
ALVOS: dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]] = {
    "a": ((0.58, 0.00, 0.10), (1.0, 0.7, 0.5)), "E": ((0.44, 0.00, 0.30), (1.0, 0.7, 0.7)),
    "e": ((0.32, 0.00, 0.38), (1.0, 0.7, 0.8)), "i": ((0.16, 0.00, 0.62), (1.0, 0.8, 1.0)),
    "O": ((0.44, 0.48, 0.00), (1.0, 1.0, 0.7)), "o": ((0.32, 0.62, 0.00), (1.0, 1.0, 0.7)),
    "u": ((0.16, 0.88, 0.00), (1.0, 1.0, 0.8)),
    "A~": ((0.42, 0.00, 0.08), (1.0, 0.7, 0.5)), "E~": ((0.28, 0.00, 0.32), (1.0, 0.7, 0.8)),
    "I~": ((0.15, 0.00, 0.55), (1.0, 0.8, 1.0)), "O~": ((0.30, 0.58, 0.00), (1.0, 1.0, 0.7)),
    "U~": ((0.15, 0.85, 0.00), (1.0, 1.0, 0.8)),
    "w": ((0.15, 0.80, 0.00), (0.6, 1.0, 0.6)), "j": ((0.13, 0.00, 0.50), (0.6, 0.6, 0.8)),
    "p": ((0.05, 0.00, 0.00), (1.0, 0.1, 0.1)), "b": ((0.05, 0.00, 0.00), (1.0, 0.1, 0.1)),
    "m": ((0.05, 0.00, 0.00), (1.0, 0.1, 0.1)),
    "f": ((0.10, 0.00, 0.10), (0.9, 0.2, 0.2)), "v": ((0.10, 0.00, 0.10), (0.9, 0.2, 0.2)),
    "t": ((0.12, 0.00, 0.10), (0.6, 0.1, 0.1)), "d": ((0.12, 0.00, 0.10), (0.6, 0.1, 0.1)),
    "n": ((0.12, 0.00, 0.10), (0.6, 0.1, 0.1)), "l": ((0.16, 0.00, 0.10), (0.5, 0.1, 0.1)),
    "s": ((0.06, 0.00, 0.30), (0.9, 0.2, 0.4)), "z": ((0.06, 0.00, 0.30), (0.9, 0.2, 0.4)),
    "S": ((0.10, 0.50, 0.00), (0.8, 0.8, 0.5)), "Z": ((0.10, 0.50, 0.00), (0.8, 0.8, 0.5)),
    "tS": ((0.10, 0.40, 0.00), (0.8, 0.7, 0.5)), "dZ": ((0.10, 0.40, 0.00), (0.8, 0.7, 0.5)),
    "k": ((0.20, 0.00, 0.00), (0.25, 0.05, 0.05)), "g": ((0.20, 0.00, 0.00), (0.25, 0.05, 0.05)),
    "r": ((0.15, 0.00, 0.00), (0.25, 0.05, 0.05)), "R": ((0.20, 0.00, 0.00), (0.25, 0.05, 0.05)),
    "L": ((0.12, 0.00, 0.20), (0.5, 0.1, 0.3)), "N": ((0.12, 0.00, 0.20), (0.5, 0.1, 0.3)),
}
LABIOS_FECHAM = {"p", "b", "m"}
LABIO_NOS_DENTES = {"f", "v"}
PONTA_DA_LINGUA = {"t", "d", "n", "l"}
# quanto cada articulador "enxerga" para a frente (antecipa) e para trás (carrega), em segundos
ALCANCE = {"mandibula": (0.055, 0.055), "arredondar": (0.120, 0.070), "esticar": (0.080, 0.060)}
PAUSA_S = 0.18
_VOGAL = {"a": "a", "á": "a", "à": "a", "â": "a", "ã": "A~", "é": "E", "ê": "e", "e": "e", "í": "i", "i": "i",
          "ó": "O", "ô": "o", "õ": "O~", "o": "o", "ú": "u", "ü": "u", "u": "u"}
_NASAL = {"a": "A~", "E": "E~", "e": "E~", "i": "I~", "O": "O~", "o": "O~", "u": "U~", "A~": "A~", "O~": "O~"}
_DIRETA = {"b": "b", "d": "d", "f": "f", "j": "Z", "k": "k", "m": "m", "n": "n", "p": "p", "q": "k", "t": "t",
           "v": "v", "w": "w", "x": "S", "y": "i", "ç": "s"}


def sons_da_palavra(palavra: str) -> list[tuple[str, list[int]]]:
    """Sons de uma palavra e, para cada um, as posições das letras que o formam."""
    p, sons, i = palavra.lower(), [], 0
    n = len(p)

    def final_atono(k: int) -> bool:  # "e" ou "o" no fim da palavra (com ou sem "s"), sem acento
        return k == n - 1 or (k == n - 2 and p[-1] == "s")

    while i < n:
        c, nx, n2, ant = p[i], p[i + 1:i + 2], p[i + 2:i + 3], p[i - 1:i] if i else ""
        par = c + nx
        if not c.isalpha() or c == "h":
            i += 1
        elif par in ("ch", "lh", "nh", "rr", "ss"):
            sons.append(({"ch": "S", "lh": "L", "nh": "N", "rr": "R", "ss": "s"}[par], [i, i + 1]))
            i += 2
        elif par == "qu" or (par == "gu" and n2 in FRENTE):
            som = "k" if c == "q" else "g"
            if n2 in FRENTE:
                sons.append((som, [i, i + 1]))
            else:
                sons += [(som, [i]), ("w", [i + 1])]
            i += 2
        elif par in ("sc", "xc") and n2 and n2 in FRENTE:
            sons.append(("s", [i, i + 1]))
            i += 2
        elif par in ("ão", "ãe", "õe"):
            sons += [("A~" if c == "ã" else "O~", [i]), ("w" if nx == "o" else "j", [i + 1])]
            i += 2
        elif c in VOGAIS:
            som = _VOGAL[c]
            if c in "eo" and final_atono(i):
                som = "i" if c == "e" else "u"
            nasal = nx and nx in "mn" and n2 != "h" and (not n2 or n2 not in VOGAIS)
            if nasal:
                sons.append((_NASAL[som], [i, i + 1]))
                i += 2
            else:
                sons.append((som, [i]))
                i += 1
        else:
            chia = nx and (nx in "ií" or (nx == "e" and final_atono(i + 1)))
            if c in "td" and chia:
                som = "tS" if c == "t" else "dZ"
            elif c == "s":
                som = "z" if ant and ant in VOGAIS and nx and nx in VOGAIS else "s"
            elif c == "z":
                som = "s" if i == n - 1 else "z"
            elif c == "r":
                som = "r" if ant and ant in VOGAIS and nx and nx in VOGAIS else "R"
            elif c == "l":
                som = "l" if nx and (nx in VOGAIS or nx == "h") else "w"
            elif c in "cg":
                frente = bool(nx) and nx in FRENTE
                som = ("s" if frente else "k") if c == "c" else ("Z" if frente else "g")
            else:
                som = _DIRETA.get(c, "k")
            sons.append((som, [i]))
            i += 1
    return sons


def fonemas(alinhamento: dict) -> list[dict]:
    """Sons com início e fim, a partir do alinhamento letra a letra. Ignora as etiquetas entre colchetes."""
    letras, dentro = [], False
    for c, ini, fim in zip(alinhamento["characters"], alinhamento["character_start_times_seconds"],
                           alinhamento["character_end_times_seconds"]):
        if c == "[":
            dentro = True
        if dentro:
            dentro = c != "]"
            letras.append((" ", ini, fim))
        else:
            letras.append((c, ini, fim))
    saida, i = [], 0
    while i < len(letras):
        if not (letras[i][0].isalpha()):
            i += 1
            continue
        j = i
        while j < len(letras) and (letras[j][0].isalpha()):
            j += 1
        for som, pos in sons_da_palavra("".join(x[0] for x in letras[i:j])):
            saida.append({"som": som, "ini": letras[i + pos[0]][1], "fim": letras[i + pos[-1]][2]})
        i = j
    return saida


def _janela(t: float, sobe: float, cheio: float, fim: float, desce: float) -> float:
    """0 antes de ``sobe``, 1 entre ``cheio`` e ``fim``, 0 depois de ``desce``; rampas em S."""
    if t <= sobe or t >= desce:
        return 0.0
    x = (t - sobe) / (cheio - sobe) if t < cheio else ((desce - t) / (desce - fim) if t > fim else 1.0)
    return x * x * (3 - 2 * x)


def trilha(fones: list[dict], duracao: float, fps: int = 30) -> list[dict]:
    """A boca quadro a quadro: canais do rosto mais ``_fecha`` (0 a 1, lábios obrigados a se tocar)."""
    pontos = []  # (centro, alvos, dominâncias); silêncio é um som de boca em repouso
    repouso = ((0.0, 0.0, 0.0), (1.0, 0.6, 0.6))
    anterior = None
    for f in fones:
        if anterior is None:
            pontos.append((f["ini"] - 0.14, *repouso))
        elif f["ini"] - anterior["fim"] > PAUSA_S:
            pontos += [(anterior["fim"] + 0.10, *repouso), (f["ini"] - 0.10, *repouso)]
        pontos.append(((f["ini"] + f["fim"]) / 2, *ALVOS[f["som"]]))
        anterior = f
    if anterior:
        pontos.append((anterior["fim"] + 0.16, *repouso))
    quadros = []
    for q in range(int(duracao * fps) + 1):
        t = q / fps
        valor = []
        for k, nome in enumerate(("mandibula", "arredondar", "esticar")):
            antes, depois = ALCANCE[nome]
            num = den = 0.0
            for centro, alvo, dom in pontos:
                d = centro - t  # positivo: o som ainda vem (antecipação)
                if abs(d) > 0.6:
                    continue
                peso = dom[k] * math.exp(-abs(d) / (antes if d > 0 else depois))
                num += peso * alvo[k]
                den += peso
            valor.append(num / den if den > 1e-9 else 0.0)
        mand, arred, estic = valor
        fecha = dentes = ponta = 0.0
        for f in fones:
            if abs(f["ini"] - t) > 0.4:
                continue
            a = f["ini"] - 0.005
            b = max(f["fim"] - 0.015, a + 0.07)  # pelo menos 70 ms com o contato feito
            if f["som"] in LABIOS_FECHAM:
                fecha = max(fecha, _janela(t, a - 0.045, a, b, b + 0.04))
            elif f["som"] in LABIO_NOS_DENTES:
                dentes = max(dentes, _janela(t, a - 0.05, a, b, b + 0.05))
            elif f["som"] in PONTA_DA_LINGUA:
                ponta = max(ponta, _janela(t, a - 0.04, a, b, b + 0.05))
        solto = 1 - arred
        b_ = {
            "jawOpen": 0.78 * mand,
            "mouthFunnel": 0.55 * arred, "mouthPucker": 0.55 * arred * arred,
            "mouthStretchLeft": 0.32 * estic, "mouthStretchRight": 0.32 * estic,
            "mouthSmileLeft": 0.14 * estic, "mouthSmileRight": 0.14 * estic,
            "mouthUpperUpLeft": 0.16 * mand * solto + 0.25 * dentes, "mouthUpperUpRight": 0.16 * mand * solto + 0.25 * dentes,
            "mouthLowerDownLeft": 0.30 * mand * solto * (1 - dentes), "mouthLowerDownRight": 0.30 * mand * solto * (1 - dentes),
            "mouthRollLower": 0.70 * dentes + 0.25 * fecha, "mouthRollUpper": 0.20 * fecha,
            "mouthPressLeft": 0.40 * fecha, "mouthPressRight": 0.40 * fecha,
            "tongueOut": 0.12 * ponta * mand,
        }
        quadro = {n: round(v, 4) for n, v in b_.items() if v > 0.003}
        quadro["_fecha"] = round(fecha, 3)
        quadros.append(quadro)
    return quadros
