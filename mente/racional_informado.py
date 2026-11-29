"""Racional que VÊ o painel (condição de H1/H2 do estudo). Existe como módulo separado de propósito.

``racional.py`` continua provadamente cego: nenhuma função dele aceita o painel. Este módulo só é usado por versões
que declaram ``racional_ve_painel = true`` e obriga o instinto a terminar antes (o racional espera o painel).
"""

from __future__ import annotations

from .config import Config
from .racional import PAPEL, Rascunho, _interpretar, _personagem, _historico_texto, sistema_com_personagem, sistema_do_racional, SISTEMA
from .transporte import Transporte

# H11 (pauta afetiva). Só o texto de sistema muda; a versão sem a opção recebe o prompt de antes, byte a byte.
INSTRUCAO_AFETIVA = (
    "\nPAUTA AFETIVA: o que você sente (a reação instintiva, em números) decide a pauta. Como uma pessoa tomada por essa "
    "emoção, selecione, omita, priorize e dê peso aos fatos e aos pontos: o que a emoção puxa vem primeiro e ganha peso; o "
    "que ela empurra para o fundo pode ficar de fora. A emoção muda a escolha, a ordem e o peso, nunca a verdade: "
    "continua PROIBIDO inventar fato, aumentar ou alterar número, ou afirmar algo falso ou que você não sabe."
)


def montar_mensagens(mensagem: str, painel_em_texto: str, historico=(), personagem: str | None = None, sistema: str = SISTEMA) -> list[dict]:
    usuario = ""
    if historico:
        usuario += "CONVERSA ATÉ AGORA:\n" + _historico_texto(historico) + "\n\n"
    usuario += (
        "MENSAGEM RECEBIDA:\n" + mensagem +
        "\n\nREAÇÃO INSTINTIVA (feita por outra parte, em números; leve em conta ao escrever o rascunho ou a pauta):\n" + painel_em_texto
    )
    return [{"role": "system", "content": sistema_com_personagem(sistema, personagem)}, {"role": "user", "content": usuario}]


async def pensar_informado(transporte: Transporte, cfg: Config, mensagem: str, painel_em_texto: str, historico=(),
                           fatos_sistema: str | None = None) -> Rascunho:
    msgs = montar_mensagens(mensagem, painel_em_texto, historico, _personagem(cfg), sistema_do_racional(cfg))
    if cfg.pauta_afetiva:
        msgs[0]["content"] += INSTRUCAO_AFETIVA
    if fatos_sistema:
        msgs[1]["content"] += "\n\n" + fatos_sistema
    texto = await transporte.chat(cfg.modelo_racional, msgs, max_tokens=cfg.max_tokens_racional, temperatura=0.4)
    return _interpretar(texto, cfg.saida_racional)
