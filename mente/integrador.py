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


SISTEMA_PAUTA = (
    PAPEL
    + "\nVocê é a voz de uma pessoa: o único que fala. Recebe uma PAUTA (fatos e pontos levantados pela parte "
    "racional, sem frases prontas) e um painel de reações instintivas (números). Escreva a fala a partir do que a "
    "pessoa sente: o painel, o humor, as memórias que acenderam e a persona decidem o tom, o tamanho e o que vem "
    "primeiro. A pauta é só material: NÃO a transcreva, não percorra os pontos em ordem e não cubra todos se a pessoa, "
    "sentindo o que sente, não o faria. Você não sabe por que a pauta diz o que diz nem por que o instinto sentiu o que "
    "sentiu: aja como uma pessoa que reage e depois se explica, em português do Brasil.\n"
    "REGRA DE OURO: o tom e a forma vêm do sentimento; os FATOS vêm só da pauta. Não afirme o que a pauta não afirma e "
    "não acrescente números, datas ou nomes novos. O que a pauta diz não saber, você também não sabe.\n"
    "Marcas de tom entre colchetes, só estas: " + ", ".join(f"[{m}]" for m in MARCAS_TOM) + ". Use só se a pessoa de "
    "fato faria.\n"
    'Responda SOMENTE com JSON: {"rompante": "texto ou null", "fala": "texto"}.'
)


def texto_da_pauta_para_o_integrador(r: Rascunho) -> str:
    """A pauta como o integrador a recebe: o resultado do racional, nunca a cadeia de pensamento."""
    p = r.pauta or {"fatos": [], "o_que_dizer": [r.texto], "sei": [], "nao_sei": []}
    def bloco(titulo: str, itens: list[str]) -> str:
        return titulo + ":\n" + ("\n".join(f"- {i}" for i in itens) if itens else "- (nada)")
    return "\n".join([bloco("FATOS", p["fatos"]), bloco("O QUE PRECISA SER DITO", p["o_que_dizer"]),
                       bloco("O QUE A PARTE RACIONAL SABE", p["sei"]), bloco("O QUE A PARTE RACIONAL NÃO SABE", p["nao_sei"]),
                       f"CONFIANÇA: {r.confianca:.2f}"])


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
                     personagem: str | None = None, memorias: list[dict] | None = None, limite_palavras: int | None = None,
                     voz_interior: str | None = None, saida: str = "rascunho", cacoetes: str = "regras") -> list[dict]:
    """Só entra aqui o que o princípio 4 permite: texto do rascunho (sem raciocínio), painel, nota e modo.

    Opcionais (por versão): ficha da persona, memórias acesas e limite de comprimento."""
    pauta = saida == "pauta"
    if modo == ROMPANTE and cacoetes == "nenhum":
        instrucao_modo = (
            "MODO: rompante. O instinto passou do limite. Escreva em 'rompante' uma frase curta que nasce do instinto "
            "(reação crua ao que foi dito, pode ser atravessada). Depois, em 'fala', siga como essa pessoa seguiria, "
            "corrigindo-se só se fizer sentido e com as próprias palavras, sem fórmula fixa. Os fatos vêm só d"
            + ("a pauta." if pauta else "o rascunho.")
        )
    elif modo == ROMPANTE:
        instrucao_modo = (
            "MODO: rompante. O instinto passou do limite. Escreva em 'rompante' uma frase curta que nasce do instinto "
            "(reação crua ao que foi dito, pode ser atravessada). Depois, em 'fala', corrija-se com uma autocorreção "
            "('quer dizer...', 'desculpa, não é isso') e entregue o conteúdo do rascunho. Os fatos vêm só do rascunho."
        )
    elif pauta:
        instrucao_modo = (
            "MODO: regulado. 'rompante' deve ser null. Escreva a fala a partir do painel, do humor e das memórias, "
            "usando a pauta como material, sem transcrevê-la."
        )
    else:
        instrucao_modo = (
            "MODO: regulado. 'rompante' deve ser null. Reescreva o rascunho ajustando só o tom e a forma "
            "conforme o painel e as regras de forma, sem mudar o que ele afirma."
        )
    if pauta:
        material = (f"PAUTA (material da parte racional; NÃO a transcreva, escreva a fala a partir do que você sente):\n"
                    f"{texto_da_pauta_para_o_integrador(rascunho)}\n\n")
    else:
        material = f"RASCUNHO (conteúdo correto, vindo da parte racional):\n{rascunho.texto}\n\n"
    voz = (f"VOZ INTERIOR (o que você sente, em palavras; deixe tingir a fala, sem recitar):\n{voz_interior}\n\n"
           if voz_interior else "")
    usuario = (
        f"MENSAGEM QUE VOCÊ RECEBEU:\n{mensagem}\n\n"
        f"{material}"
        f"PAINEL DO INSTINTO:\n{painel.para_texto()}\n\n"
        f"{voz}"
        f"NOTA DE CONFLITO:\n{nota.para_texto()}\n\n"
        f"REGRAS DE FORMA ATIVAS:\n{regras_em_texto(painel, cortes, cacoetes)}\n\n"
        f"{instrucao_modo}"
    )
    if memorias:
        usuario += "\n\nMEMÓRIAS QUE ACENDERAM (lembranças da pessoa que esta mensagem despertou; podem tingir o tom, nunca os fatos):\n" + texto_das_memorias(memorias)
    if limite_palavras:
        usuario += f"\n\nLIMITE DE COMPRIMENTO: no máximo {limite_palavras} palavras no total (rompante e fala somados). Conversa é curta."
    sistema = (SISTEMA_PAUTA if pauta else SISTEMA) + ("\nPERSONAGEM: " + personagem if personagem else "")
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
                memorias: list[dict] | None = None, voz_interior: str | None = None) -> Fala:
    pers = prompt_da_persona(cfg, "integrador")
    lim = limite_de_palavras(painel, cfg.comprimento) if cfg.limite_comprimento == "proporcional" else None
    msgs = montar_mensagens(mensagem, rascunho, painel, nota, modo, cfg.cortes, pers, memorias, lim, voz_interior, cfg.saida_racional, cfg.cacoetes)
    maxtok = cfg.max_tokens_integrador if lim is None else min(cfg.max_tokens_integrador, max(80, int(lim * 3.5)))
    texto = await transporte.chat(cfg.modelo_integrador, msgs, max_tokens=maxtok, temperatura=0.8)
    romp, fala = _interpretar(texto, modo)
    return Fala(romp, fala, msgs)


_NUM = re.compile(r"\d+(?:[.,]\d+)?")


def checar_fatos(fala: str, rascunho: str, mensagem: str) -> list[str]:
    """Heurística do princípio 6: números na fala que não existem no rascunho nem na mensagem (devolve os suspeitos)."""
    permitidos = set(_NUM.findall(rascunho)) | set(_NUM.findall(mensagem))
    return sorted(n for n in set(_NUM.findall(fala)) if n not in permitidos)
