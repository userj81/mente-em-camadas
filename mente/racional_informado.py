"""Racional que VÊ o painel (condição de H1/H2 do estudo). Existe como módulo separado de propósito.

``racional.py`` continua provadamente cego: nenhuma função dele aceita o painel. Este módulo só é usado por versões
que declaram ``racional_ve_painel = true`` e obriga o instinto a terminar antes (o racional espera o painel).
"""

from __future__ import annotations

from .config import Config
from .racional import PAPEL, Rascunho, _interpretar, _personagem, _historico_texto, sistema_com_personagem, SISTEMA
from .transporte import Transporte


def montar_mensagens(mensagem: str, painel_em_texto: str, historico=(), personagem: str | None = None) -> list[dict]:
    usuario = ""
    if historico:
        usuario += "CONVERSA ATÉ AGORA:\n" + _historico_texto(historico) + "\n\n"
    usuario += (
        "MENSAGEM RECEBIDA:\n" + mensagem +
        "\n\nREAÇÃO INSTINTIVA (feita por outra parte, em números; leve em conta ao escrever o rascunho):\n" + painel_em_texto
    )
    return [{"role": "system", "content": sistema_com_personagem(SISTEMA, personagem)}, {"role": "user", "content": usuario}]


async def pensar_informado(transporte: Transporte, cfg: Config, mensagem: str, painel_em_texto: str, historico=()) -> Rascunho:
    texto = await transporte.chat(
        cfg.modelo_racional, montar_mensagens(mensagem, painel_em_texto, historico, _personagem(cfg)),
        max_tokens=cfg.max_tokens_racional, temperatura=0.4,
    )
    return _interpretar(texto)
