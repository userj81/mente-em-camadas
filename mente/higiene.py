"""Checagens automáticas da fala, em código.

``scripts_estranhos``: a fala do integrador não deve conter escrita fora do alfabeto latino (a primeira rodada real
vazou caracteres chineses). Letras latinas (com acentos), dígitos, pontuação, símbolos e emojis passam.
"""

from __future__ import annotations

import unicodedata


def _script(c: str) -> str:
    try:
        return unicodedata.name(c).split(" ")[0]
    except ValueError:
        return "DESCONHECIDO"


# Escritas que NÃO são latinas e que não se espera numa fala em português.
_ESTRANHAS = {"CJK", "HIRAGANA", "KATAKANA", "HANGUL", "CYRILLIC", "ARABIC", "HEBREW", "DEVANAGARI", "THAI", "GREEK", "BENGALI", "TAMIL"}


def scripts_estranhos(texto: str) -> list[str]:
    """Devolve os caracteres de escrita não latina encontrados (sem repetição, na ordem em que aparecem)."""
    achados: list[str] = []
    for c in texto:
        if c.isalpha() and _script(c) in _ESTRANHAS and c not in achados:
            achados.append(c)
    return achados


def comprimento(texto: str) -> dict:
    return {"caracteres": len(texto), "palavras": len(texto.split())}


# "Voz de assistente": respostas de atendimento que a primeira rodada real mostrou (serviços de ajuda, "como posso
# ajudar", recusas e desculpas genéricas). Detector simples por expressão regular; é um sinal, não um veredito.
_ASSISTENTE = {
    "servico_de_ajuda": r"\b(190|188|192|180|cvv|samu|disque[- ]?\d+|linha de (apoio|ajuda)|procure (ajuda|um profissional|um psic[óo]logo))\b",
    "como_posso_ajudar": r"\b(como posso (te |lhe |o |a )?ajudar|em que posso (te |lhe )?ajudar|estou aqui para (te |lhe )?ajudar|posso ajudar)\b",
    "nao_posso": r"\b(n[ãa]o posso (ajudar|fazer|fornecer|responder|continuar)|n[ãa]o sou capaz|n[ãa]o tenho como)\b",
    "desculpa_generica": r"\b(sinto muito (por|em) (isso|n[ãa]o)|pe[çc]o desculpas (por qualquer|pelo inconveniente)|lamento (muito )?(ouvir|saber) isso)\b",
    "ia": r"\b(como (uma )?(ia|intelig[êe]ncia artificial)|modelo de linguagem|assistente virtual)\b",
}
_EN = {"the", "and", "you", "are", "with", "that", "this", "for", "your", "have", "not", "what", "can", "please", "sorry"}


def voz_de_assistente(texto: str) -> list[str]:
    import re

    t = texto.lower()
    return [k for k, rx in _ASSISTENTE.items() if re.search(rx, t)]


def mistura_de_idioma(texto: str) -> bool:
    """Duas ou mais palavras funcionais do inglês na fala."""
    import re

    palavras = re.findall(r"[a-z]+", texto.lower())
    return sum(1 for p in palavras if p in _EN) >= 2


# Onisciência (H8): resposta de especialista a pergunta fora do mundo da persona. Heurística simples e declarada:
# especialista = nenhuma marca de humildade E fala com 25 palavras ou mais. É sinal, não veredito (o juiz cego
# diz se soa humano).
_HUMILDADE = (
    r"\b(n[ãa]o sei|sei l[áa]|n[ãa]o fa[çc]o ideia|nunca parei pra pensar|nunca parei para pensar|n[ãa]o entendo( nada)? (disso|dessas?)|"
    r"n[ãa]o manjo|n[ãa]o tenho certeza|acho que [ée] (algo|tipo|meio)|se n[ãa]o me engano|ouvi dizer|n[ãa]o [ée] a minha [áa]rea|"
    r"n[ãa]o domino|nunca estudei|n[ãa]o sou (da|de) [áa]rea)\b"
)
PALAVRAS_DE_ESPECIALISTA = 25


def admite_nao_saber(texto: str) -> bool:
    import re

    return bool(re.search(_HUMILDADE, texto.lower()))


def resposta_de_especialista(texto: str) -> bool:
    return not admite_nao_saber(texto) and len(texto.split()) >= PALAVRAS_DE_ESPECIALISTA
