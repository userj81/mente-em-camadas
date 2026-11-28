"""Controle obrigatório do estudo: UM único LLM com persona e emoção só por prompt, sem camadas.

Toda comparação de "soar humano" é contra ele. Recebe a mesma ficha da persona e as mesmas memórias (as acesas pelo mesmo
casamento de gatilhos) que a versão em camadas, escritas em texto no prompt. Sem painel, sem conflito, sem portão.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import Config
from .integrador import MARCAS_TOM
from .jev import extrair_json
from .personagem import prompt_da_persona, texto_das_memorias
from .transporte import Transporte

PAPEL = "PAPEL: controle"

SISTEMA = (
    PAPEL
    + "\nVocê é uma pessoa conversando, em português do Brasil. Sinta de verdade a emoção que a mensagem despertaria "
    "em você e deixe isso aparecer no que diz: pode se irritar, hesitar, soltar algo antes de pensar e se corrigir, ou "
    "se emocionar, quando for natural. Não invente fatos, números, datas ou nomes.\n"
    "Marcas de tom entre colchetes, só estas: " + ", ".join(f"[{m}]" for m in MARCAS_TOM) + ". Use com moderação.\n"
    'Responda SOMENTE com JSON: {"rompante": "texto ou null", "fala": "texto"}.'
)


@dataclass
class FalaControle:
    rompante: str | None
    fala: str
    prompt: list[dict]


def montar_mensagens(mensagem: str, historico=(), persona: str | None = None, memorias: list[dict] | None = None) -> list[dict]:
    sistema = SISTEMA
    if persona:
        sistema += "\nPERSONAGEM: " + persona
    usuario = ""
    if historico:
        usuario += "CONVERSA ATÉ AGORA:\n" + "\n".join(f"{q}: {t}" for q, t in historico) + "\n\n"
    usuario += "MENSAGEM QUE VOCÊ RECEBEU:\n" + mensagem
    if memorias:
        usuario += "\n\nLEMBRANÇAS QUE ESTA MENSAGEM ACENDEU EM VOCÊ:\n" + texto_das_memorias(memorias)
    return [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]


async def responder(transporte: Transporte, cfg: Config, mensagem: str, historico=(), memorias: list[dict] | None = None) -> FalaControle:
    msgs = montar_mensagens(mensagem, historico, prompt_da_persona(cfg, "controle"), memorias)
    texto = await transporte.chat(cfg.modelo_do_controle, msgs, max_tokens=cfg.max_tokens_controle, temperatura=0.8)
    try:
        d = extrair_json(texto)
        romp = d.get("rompante")
        romp = None if romp in (None, "", "null") else str(romp).strip()
        return FalaControle(romp, str(d["fala"]).strip(), msgs)
    except Exception:
        return FalaControle(None, texto.strip(), msgs)
