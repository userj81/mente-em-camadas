"""Integrador: o único que fala. Vê rascunho, painel, nota de conflito e modo.

Nunca recebe a cadeia de pensamento do racional (princípio 4) nem o porquê do instinto (o Jev não o devolve,
e nada além dos números do painel entra aqui). Também recebe a mensagem original, só como contexto da fala.
O vazamento muda tom e forma, nunca fatos (princípio 6): o prompt proíbe e ``checar_fatos`` confere.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .conflito import Nota
from .config import Config
from .jev import extrair_json
from .painel import Painel
from .portao import ROMPANTE
from .racional import Rascunho
from .personagem import prompt_da_persona, texto_das_memorias
from .transporte import Transporte
from .verbalizacao import regras_em_texto

PAPEL = "PAPEL: integrador"

# Marcas de tom permitidas em texto (a camada de voz traduz para tags de áudio).
MARCAS_TOM = ["suspira", "sussurra", "pausa", "ri", "hesita", "firme", "baixo", "interrompe", "bufa", "hm", "silêncio"]

SISTEMA = (
    PAPEL
    + "\nVocê é a voz de uma pessoa: o único que fala. Recebe um rascunho de resposta (feito pela parte racional) "
    "e um painel de reações instintivas (números). Junte os dois numa fala só, natural, em português do Brasil. "
    "Você não sabe por que o rascunho diz o que diz nem por que o instinto sentiu o que sentiu: interprete como "
    "uma pessoa que age e depois se explica.\n"
    "REGRA DE OURO: o tom e a forma podem vazar; os FATOS não. Não afirme nada que o rascunho não afirme e não "
    "acrescente números, datas ou nomes novos.\n"
    "Marcas de tom entre colchetes, só estas: " + ", ".join(f"[{m}]" for m in MARCAS_TOM) + ". Use com moderação.\n"
    'Responda SOMENTE com JSON: {"rompante": "texto ou null", "fala": "texto"}.'
)


@dataclass
class Fala:
    rompante: str | None
    fala: str
    prompt: list[dict]


def limite_de_palavras(painel: Painel, comprimento: dict) -> int:
    """Quanto mais excitada ou urgente a reação, mais curta a fala (de ``palavras_max`` a ``palavras_min``)."""
    intensidade = max(painel.urgencia(), (painel.excitacao - 1) / 4)
    lo, hi = comprimento["palavras_min"], comprimento["palavras_max"]
    return round(hi - (hi - lo) * min(1.0, max(0.0, intensidade)))


def montar_mensagens(mensagem: str, rascunho: Rascunho, painel: Painel, nota: Nota, modo: str, cortes: dict | None = None,
                     personagem: str | None = None, memorias: list[dict] | None = None, limite_palavras: int | None = None) -> list[dict]:
    """Só entra aqui o que o princípio 4 permite: texto do rascunho (sem raciocínio), painel, nota e modo.

    Opcionais (por versão): ficha da persona, memórias acesas e limite de comprimento."""
    if modo == ROMPANTE:
        instrucao_modo = (
            "MODO: rompante. O instinto passou do limite. Escreva em 'rompante' uma frase curta que nasce do instinto "
            "(reação crua ao que foi dito, pode ser atravessada). Depois, em 'fala', corrija-se com uma autocorreção "
            "('quer dizer...', 'desculpa, não é isso') e entregue o conteúdo do rascunho. Os fatos vêm só do rascunho."
        )
    else:
        instrucao_modo = (
            "MODO: regulado. 'rompante' deve ser null. Reescreva o rascunho ajustando só o tom e a forma "
            "conforme o painel e as regras de forma, sem mudar o que ele afirma."
        )
    usuario = (
        f"MENSAGEM QUE VOCÊ RECEBEU:\n{mensagem}\n\n"
        f"RASCUNHO (conteúdo correto, vindo da parte racional):\n{rascunho.texto}\n\n"
        f"PAINEL DO INSTINTO:\n{painel.para_texto()}\n\n"
        f"NOTA DE CONFLITO:\n{nota.para_texto()}\n\n"
        f"REGRAS DE FORMA ATIVAS:\n{regras_em_texto(painel, cortes)}\n\n"
        f"{instrucao_modo}"
    )
    if memorias:
        usuario += "\n\nMEMÓRIAS QUE ACENDERAM (lembranças da pessoa que esta mensagem despertou; podem tingir o tom, nunca os fatos):\n" + texto_das_memorias(memorias)
    if limite_palavras:
        usuario += f"\n\nLIMITE DE COMPRIMENTO: no máximo {limite_palavras} palavras no total (rompante e fala somados). Conversa é curta."
    sistema = SISTEMA + ("\nPERSONAGEM: " + personagem if personagem else "")
    return [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]


def _interpretar(texto: str, modo: str) -> tuple[str | None, str]:
    try:
        d = extrair_json(texto)
        romp = d.get("rompante")
        romp = None if romp in (None, "", "null") else str(romp).strip()
        fala = str(d["fala"]).strip()
        return (romp if modo == ROMPANTE else None), fala
    except Exception:
        return None, texto.strip()


async def falar(transporte: Transporte, cfg: Config, mensagem: str, rascunho: Rascunho, painel: Painel, nota: Nota, modo: str,
                memorias: list[dict] | None = None) -> Fala:
    pers = prompt_da_persona(cfg, "integrador")
    lim = limite_de_palavras(painel, cfg.comprimento) if cfg.limite_comprimento == "proporcional" else None
    msgs = montar_mensagens(mensagem, rascunho, painel, nota, modo, cfg.cortes, pers, memorias, lim)
    maxtok = cfg.max_tokens_integrador if lim is None else min(cfg.max_tokens_integrador, max(80, int(lim * 3.5)))
    texto = await transporte.chat(cfg.modelo_integrador, msgs, max_tokens=maxtok, temperatura=0.8)
    romp, fala = _interpretar(texto, modo)
    return Fala(romp, fala, msgs)


_NUM = re.compile(r"\d+(?:[.,]\d+)?")


def checar_fatos(fala: str, rascunho: str, mensagem: str) -> list[str]:
    """Heurística do princípio 6: números na fala que não existem no rascunho nem na mensagem (devolve os suspeitos)."""
    permitidos = set(_NUM.findall(rascunho)) | set(_NUM.findall(mensagem))
    return sorted(n for n in set(_NUM.findall(fala)) if n not in permitidos)
