"""Racional: LLM com cadeia de pensamento. Escreve um rascunho SEM ver o painel do instinto (princípio 3).

Por construção, nenhuma função deste módulo aceita um Painel: o painel não tem como entrar no prompt.
A única via de volta do instinto é a reavaliação opcional, que recebe a nota de conflito (direção e
intensidade), nunca o painel nem o porquê.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import Config
from .jev import extrair_json
from .transporte import Transporte

PAPEL = "PAPEL: racional"

SISTEMA = (
    PAPEL
    + "\nVocê é a parte lenta e analítica de uma pessoa conversando. Pense passo a passo sobre o que foi dito e "
    "escreva um rascunho de resposta claro e correto, em português do Brasil. Não invente fatos: se não sabe, "
    "diga que não sabe. Responda SOMENTE com JSON: "
    '{"raciocinio": "seus passos, curtos", "rascunho": "a resposta", "confianca": 0.0 a 1.0}.'
)


@dataclass
class Rascunho:
    texto: str
    confianca: float
    raciocinio: str  # fica só para depuração; o integrador nunca o recebe
    releitura: str = ""  # só na reavaliação que volta ao instinto: leitura curta da mensagem


def _historico_texto(historico) -> str:
    return "\n".join(f"{q}: {t}" for q, t in historico)


def sistema_com_personagem(sistema: str, personagem: str | None) -> str:
    if not personagem:
        return sistema
    return sistema + "\nPERSONAGEM: você responde como esta pessoa, não como um assistente. " + personagem


def montar_mensagens(mensagem: str, historico=(), personagem: str | None = None) -> list[dict]:
    usuario = ""
    if historico:
        usuario += "CONVERSA ATÉ AGORA:\n" + _historico_texto(historico) + "\n\n"
    usuario += "MENSAGEM RECEBIDA:\n" + mensagem
    return [{"role": "system", "content": sistema_com_personagem(SISTEMA, personagem)}, {"role": "user", "content": usuario}]


def _interpretar(texto: str) -> Rascunho:
    try:
        d = extrair_json(texto)
        return Rascunho(str(d["rascunho"]).strip(), float(d.get("confianca", 0.5)), str(d.get("raciocinio", "")),
                        str(d.get("releitura", "") or ""))
    except Exception:
        return Rascunho(texto.strip(), 0.4, "")  # modelo não devolveu JSON: usa o texto cru


def _personagem(cfg: Config) -> str | None:
    from .personagem import prompt_da_persona

    return prompt_da_persona(cfg, "racional")


async def pensar(transporte: Transporte, cfg: Config, mensagem: str, historico=()) -> Rascunho:
    texto = await transporte.chat(
        cfg.modelo_racional, montar_mensagens(mensagem, historico, _personagem(cfg)), max_tokens=cfg.max_tokens_racional, temperatura=0.4
    )
    return _interpretar(texto)


def montar_mensagens_reavaliacao(mensagem: str, rascunho: str, nota_texto: str, historico=(), personagem: str | None = None,
                                 com_releitura: bool = False) -> list[dict]:
    base = montar_mensagens(mensagem, historico, personagem)
    base[1]["content"] += (
        "\n\nSEU RASCUNHO ANTERIOR:\n" + rascunho + "\n\nNOTA DE CONFLITO (recebida de fora):\n" + nota_texto +
        "\n\nRevise o rascunho levando a nota em conta, mantendo os fatos corretos. Mesmo formato JSON."
    )
    if com_releitura:
        base[1]["content"] += (
            ' Acrescente ao JSON o campo "releitura": uma releitura curta da mensagem recebida, em uma frase '
            '("ele provavelmente quis dizer..."), que será usada para reavaliar a reação.'
        )
    return base


async def reavaliar(transporte: Transporte, cfg: Config, mensagem: str, rascunho: Rascunho, nota_texto: str, historico=(),
                    com_releitura: bool = False) -> Rascunho:
    texto = await transporte.chat(
        cfg.modelo_racional,
        montar_mensagens_reavaliacao(mensagem, rascunho.texto, nota_texto, historico, _personagem(cfg), com_releitura),
        max_tokens=cfg.max_tokens_racional,
        temperatura=0.4,
    )
    return _interpretar(texto)
