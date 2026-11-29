"""Razão matemática de expressão facial e de entonação (bancada face e voz).

Entra o painel do instinto (as mesmas dimensões de ``mente.painel.Painel``) e o controle disponível; saem a intensidade
de cada unidade de ação da face (AU do FACS, 0 a 1) e os desvios de prosódia em relação à voz de base da persona.

Tudo aqui é modelo de referência: as DIREÇÕES vêm da literatura citada em ``estudo.md``; as MAGNITUDES (pesos, ganhos,
constantes de tempo) são propostas da bancada, a calibrar por experimento. Sem dependências e sem chamada a modelo.
"""

from __future__ import annotations

import math

# AU -> (nome, músculo, controlabilidade voluntária de 0 a 1).
# A ordem da controlabilidade segue os "músculos confiáveis" de Ekman (2003); os valores são proposta da bancada (F2).
AUS: dict[str, tuple[str, str, float]] = {
    "AU1": ("sobe a parte interna da sobrancelha", "frontal, parte medial", 0.30),
    "AU2": ("sobe a parte externa da sobrancelha", "frontal, parte lateral", 0.50),
    "AU4": ("baixa e junta as sobrancelhas", "corrugador do supercílio, prócero", 0.50),
    "AU5": ("sobe a pálpebra superior", "levantador da pálpebra superior", 0.60),
    "AU6": ("sobe a bochecha", "orbicular do olho, parte orbital", 0.40),
    "AU7": ("aperta as pálpebras", "orbicular do olho, parte palpebral", 0.60),
    "AU9": ("franze o nariz", "levantador do lábio superior e da asa do nariz", 0.60),
    "AU12": ("puxa o canto da boca para cima", "zigomático maior", 0.95),
    "AU14": ("covinha, aperta o canto da boca", "bucinador", 0.80),
    "AU15": ("baixa o canto da boca", "depressor do ângulo da boca", 0.30),
    "AU17": ("sobe o queixo", "mentual", 0.60),
    "AU20": ("estica os lábios para os lados", "risório", 0.40),
    "AU23": ("afina os lábios", "orbicular da boca", 0.40),
    "AU24": ("pressiona os lábios", "orbicular da boca", 0.80),
    "AU25": ("separa os lábios", "relaxa o mentual e o orbicular da boca", 0.95),
    "AU26": ("solta o queixo", "relaxa o masseter e o temporal", 0.95),
    "AU54": ("cabeça para baixo", "flexores do pescoço", 0.90),
    "AU64": ("olhar para baixo", "reto inferior do olho", 0.80),
}

# Sinal afetivo -> pesos por AU (protótipos do EMFACS onde existem; "hipótese" onde a literatura não fixa).
PESOS: dict[str, dict[str, float]] = {
    "ameaca": {"AU1": 0.8, "AU2": 0.6, "AU4": 0.5, "AU5": 0.9, "AU7": 0.3, "AU20": 0.7, "AU26": 0.4},  # medo
    "raiva": {"AU4": 1.0, "AU5": 0.4, "AU7": 0.8, "AU23": 0.7, "AU24": 0.5, "AU17": 0.3},
    "afeto": {"AU6": 0.8, "AU12": 1.0, "AU25": 0.3},  # sorriso de Duchenne
    "curiosidade": {"AU1": 0.4, "AU2": 0.5, "AU5": 0.3},  # hipótese
    "vergonha": {"AU64": 0.8, "AU54": 0.7, "AU24": 0.5, "AU14": 0.3, "AU12": 0.3},  # Keltner (1995)
    "provocar": {"AU14": 0.6, "AU12": 0.5, "AU2": 0.3},  # hipótese (meio sorriso; na face real, de um lado só)
    "tristeza": {"AU1": 0.6, "AU4": 0.4, "AU15": 0.7, "AU17": 0.3},
    "desprazer": {"AU4": 0.4},  # corrugador cresce em linha com a valência negativa (Larsen et al. 2003)
    "prazer": {"AU12": 0.4},  # zigomático só responde do lado positivo
}

VOZ_CONTROLABILIDADE = 0.6  # a voz vaza mais que a boca e menos que a testa: hipótese F4

PROSODIA_NEUTRA = {"f0_st": 0.0, "amplitude_f0": 1.0, "intensidade_db": 0.0, "ritmo": 1.0, "contorno": 0.0}
_ADITIVOS = ("f0_st", "intensidade_db", "contorno")  # somam; os outros são razões e se misturam em logaritmo


def _lim(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def sinais(painel) -> dict[str, float]:
    """Sinais afetivos de 0 a 1 tirados do painel. A tristeza não existe no painel e é derivada (hipótese F5)."""
    v = _lim((painel.valencia - 3) / 2, -1.0, 1.0)
    a = _lim((painel.excitacao - 1) / 4)
    s = {n: _lim(getattr(painel, n)) for n in ("ameaca", "raiva", "afeto", "curiosidade", "vergonha", "provocar")}
    s["tristeza"] = max(0.0, -v) * (1 - a) * (1 - max(s["raiva"], s["ameaca"]))
    s["desprazer"] = max(0.0, -v)
    s["prazer"] = max(0.0, v) ** 2
    s["excitacao"] = a
    s["responder_ja"] = _lim(getattr(painel, "responder_ja", 0.0))
    return s


def face_sentida(painel) -> dict[str, float]:
    """Face que o instinto produz sozinho: AU_k = min(1, ganho · Σ peso_kj · sinal_j), ganho = 0,5 + 0,5 · excitação."""
    s = sinais(painel)
    ganho = 0.5 + 0.5 * s["excitacao"]
    soma = {au: 0.0 for au in AUS}
    for sinal, pesos in PESOS.items():
        for au, w in pesos.items():
            soma[au] += w * s[sinal]
    return {au: _lim(ganho * x) for au, x in soma.items()}


def mascara(controle: float, t: float, t_racional: float, tau: float = 0.3) -> float:
    """Quanto da regra de exibição já tomou a face no instante t (0 a 1). Antes de o racional chegar, zero."""
    if t < t_racional:
        return 0.0
    return _lim(controle) * (1 - math.exp(-(t - t_racional) / tau))


def face_mostrada(sentida: dict[str, float], exibicao: dict[str, float], m: float) -> dict[str, float]:
    """Mistura por músculo: mostrada_k = sentida_k · (1 − m·κ_k) + exibição_k · m·κ_k."""
    saida = {}
    for au, (_, _, kappa) in AUS.items():
        peso = m * kappa
        saida[au] = sentida.get(au, 0.0) * (1 - peso) + exibicao.get(au, 0.0) * peso
    return saida


def vazamento(sentida: dict[str, float], controle: float) -> float:
    """Fração da face sentida que sobra depois de a máscara assentar: Σ F_k·(1 − c·κ_k) / Σ F_k."""
    total = sum(sentida.values())
    if total == 0:
        return 0.0
    return sum(f * (1 - _lim(controle) * AUS[au][2]) for au, f in sentida.items()) / total


def passo(atual: dict[str, float], alvo: dict[str, float], dt: float, tau_sobe: float = 0.25,
          tau_desce: float = 0.60) -> dict[str, float]:
    """Um passo de tempo do músculo (primeira ordem): sobe rápido, solta devagar."""
    saida = {}
    for k, x in atual.items():
        y = alvo.get(k, 0.0)
        tau = tau_sobe if y > x else tau_desce
        saida[k] = x + (y - x) * (1 - math.exp(-dt / tau))
    return saida


def prosodia_sentida(painel) -> dict[str, float]:
    """Desvios da voz em relação à base da persona. f0 em semitons, intensidade em dB, amplitude e ritmo em razão."""
    s = sinais(painel)
    e = 2 * s["excitacao"] - 1  # excitação centrada, de −1 a 1
    return {
        "f0_st": 3.0 * e + 1.5 * s["ameaca"] + 0.5 * s["afeto"] - 1.5 * s["tristeza"],
        "amplitude_f0": 2 ** (0.8 * e) * (1 - 0.5 * s["ameaca"]) * (1 - 0.4 * s["tristeza"]) * (1 + 0.3 * s["raiva"]),
        "intensidade_db": 5.0 * e + 3.0 * s["raiva"] - 2.0 * s["ameaca"] - 3.0 * s["tristeza"] - 2.0 * s["vergonha"],
        "ritmo": 2 ** (0.35 * e) * (1 - 0.2 * s["tristeza"]) * (1 + 0.15 * s["responder_ja"]),
        "contorno": _lim(s["curiosidade"] + 0.5 * s["afeto"] + 0.3 * s["raiva"] - s["tristeza"] - 0.5 * s["vergonha"],
                         -1.0, 1.0),  # positivo = final que sobe; negativo = final que cai
    }


def prosodia_mostrada(sentida: dict[str, float], exibicao: dict[str, float], m: float,
                      kappa: float = VOZ_CONTROLABILIDADE) -> dict[str, float]:
    """A mesma mistura da face, aplicada à voz. Razões (amplitude, ritmo) se misturam em logaritmo."""
    peso = m * kappa
    saida = {}
    for k, x in sentida.items():
        y = exibicao.get(k, PROSODIA_NEUTRA[k])
        if k in _ADITIVOS:
            saida[k] = x * (1 - peso) + y * peso
        else:
            saida[k] = math.exp(math.log(x) * (1 - peso) + math.log(y) * peso)
    return saida


def em_hertz(prosodia: dict[str, float], f0_base_hz: float) -> float:
    """f0 = base · 2^(semitons / 12): 12 semitons dobram a frequência."""
    return f0_base_hz * 2 ** (prosodia["f0_st"] / 12)
