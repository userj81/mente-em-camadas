"""Prosódia calculada -> pedido ao ElevenLabs (modelo ``eleven_v4``). Este módulo só monta o pedido; não chama a rede.

Medido em 29/11/2026 (ver ``voz-eleven.md``): o motor não tem controle numérico de tom. No ``eleven_v4`` a entonação
obedece a etiquetas de emoção no texto, em degraus (quanto mais forte a etiqueta, mais alto o tom), e a etiqueta pode
entrar no meio da frase. A velocidade numérica só obedece no ``eleven_multilingual_v2``; a estabilidade quase não muda
o que se mede. Por isso a razão matemática escolhe o DEGRAU: sinal × (1 − máscara × obediência da voz).
"""

from __future__ import annotations

import expressao as ex

MODELO = "eleven_v4"

# Sinal -> degraus (limiar mínimo, etiqueta), do mais forte para o mais fraco. Tom medido ao lado, em semitons.
DEGRAUS: dict[str, list[tuple[float, str]]] = {
    "raiva": [(0.85, "[furious, shouting]"),  # +6,9
              (0.65, "[angry]"),  # +5,5
              (0.40, "[annoyed]"),  # +4,6
              (0.15, "[slightly annoyed]")],  # +3,9
    "tristeza": [(0.50, "[sad]"),  # −1,7, melodia × 0,65
                 (0.20, "[a little sad]")],  # volume −3,1 dB
    "ameaca": [(0.50, "[scared]")],  # +1,3
    "afeto": [(0.75, "[happy]"),  # +1,1, melodia × 1,42
              (0.40, "[warm, affectionate]")],  # melodia × 1,26
}
CONTIDA = "[angry but holding it back, polite]"  # +3,8: a raiva que vaza por baixo da fala educada


def etiqueta(painel, m: float = 0.0, kappa: float = ex.VOZ_CONTROLABILIDADE) -> str:
    """Etiqueta do sinal dominante depois da máscara. Vazio = fala neutra."""
    s = ex.sinais(painel)
    resto = 1 - m * kappa
    nome = max(DEGRAUS, key=lambda k: s[k])
    cru, mostrado = s[nome], s[nome] * resto
    if nome == "raiva" and cru >= 0.65 and mostrado < 0.65 and m > 0.5:
        return CONTIDA
    for limiar, tag in DEGRAUS[nome]:
        if mostrado >= limiar:
            return tag
    return ""


def pedido(texto: str, painel, m: float = 0.0) -> dict:
    """Corpo do pedido para ``/v1/text-to-speech/{voz}/with-timestamps`` (a resposta traz o tempo de cada letra)."""
    tag = etiqueta(painel, m)
    return {"text": f"{tag} {texto}".strip(), "model_id": MODELO, "voice_settings": {"stability": 0.5}}
