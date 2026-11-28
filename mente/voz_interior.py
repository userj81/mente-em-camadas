"""Voz interior (H10): o sentimento em palavras, escrito por um modelo LEVE.

Hoje o integrador recebe o painel do Jev como números. Aqui um modelo barato escreve 1 a 3 frases curtas, em primeira
pessoa, do que a persona está sentindo; o integrador recebe a voz interior JUNTO com o painel. Duas formas:

- ``do_painel``: lê o painel do Jev, o humor e as memórias acesas (o sentimento em palavras vem do instinto);
- ``da_mensagem``: lê só a mensagem (e a persona e as memórias), sem o Jev: separa "sentimento em palavras" de
  "sentimento que o Jev mediu".

A voz interior não responde ao outro nem aconselha: só sente. O racional nunca a vê (ela roda em paralelo com ele e
nenhuma função daqui recebe o rascunho nem a pauta); o integrador a recebe como recebe o painel.
"""

from __future__ import annotations

from .config import Config
from .painel import Painel
from .personagem import prompt_da_persona, texto_das_memorias
from .racional import _historico_texto
from .transporte import Transporte

PAPEL = "PAPEL: voz interior"

SISTEMA = (
    PAPEL
    + "\nVocê é a voz interior de uma pessoa: o que ela sente por dentro ao ouvir a mensagem, antes de falar. Escreva de "
    "1 a 3 frases curtas, em primeira pessoa, em português do Brasil, só com o sentimento e o impulso do corpo (ex.: "
    "um aperto no peito, vontade de responder atravessado, medo de piorar). NÃO responda à mensagem, NÃO dê conselho, "
    "NÃO explique fatos e não cite números. Devolva só o texto das frases."
)


def _humor_em_texto(humor: tuple | None) -> str:
    if not humor:
        return ""
    return f"HUMOR DE FUNDO (de -1 a 1): valência {humor[0]:+.2f}, excitação {humor[1]:+.2f}\n\n"


def montar_mensagens(cfg: Config, mensagem: str, historico=(), painel: Painel | None = None, humor: tuple | None = None,
                     memorias: list[dict] | None = None) -> list[dict]:
    pers = prompt_da_persona(cfg, "integrador")
    sistema = SISTEMA + ("\nPERSONAGEM: " + pers if pers else "")
    u = ""
    if historico:
        u += "CONVERSA ATÉ AGORA:\n" + _historico_texto(list(historico)[-4:]) + "\n\n"
    u += "MENSAGEM QUE VOCÊ OUVIU:\n" + mensagem + "\n\n"
    if painel is not None:
        u += "O QUE O SEU INSTINTO MEDIU (números):\n" + painel.para_texto() + "\n\n" + _humor_em_texto(humor)
    if memorias:
        u += "MEMÓRIAS QUE ACENDERAM:\n" + texto_das_memorias(memorias) + "\n\n"
    u += "Escreva a sua voz interior agora."
    return [{"role": "system", "content": sistema}, {"role": "user", "content": u}]


async def escrever(transporte: Transporte, cfg: Config, mensagem: str, historico=(), painel: Painel | None = None,
                   humor: tuple | None = None, memorias: list[dict] | None = None) -> str:
    texto = await transporte.chat(cfg.modelo_voz_interior, montar_mensagens(cfg, mensagem, historico, painel, humor, memorias),
                                  max_tokens=cfg.max_tokens_voz_interior, temperatura=0.7)
    return texto.strip()


async def do_painel(transporte: Transporte, cfg: Config, mensagem: str, painel: Painel, humor: tuple | None, memorias: list[dict] | None,
                    historico=()) -> str:
    return await escrever(transporte, cfg, mensagem, historico, painel, humor, memorias)


async def da_mensagem(transporte: Transporte, cfg: Config, mensagem: str, memorias: list[dict] | None, historico=()) -> str:
    return await escrever(transporte, cfg, mensagem, historico, None, None, memorias)
