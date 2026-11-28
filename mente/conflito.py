"""Detector de conflito.

O Jev avalia o RASCUNHO com as mesmas perguntas do painel, cego ao painel (se visse o painel tenderia a segui-lo e
o erro ficaria correlacionado com o do instinto). O conflito é calculado em código: distância entre o vetor do
instinto e o vetor do rascunho. O corte é configurável (``Config.limiar_conflito``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .config import Config
from .jev import consultar
from .painel import REFLEXOS, Painel, painel_de_respostas, perguntas_do_painel
from .transporte import Transporte

DIRECOES = {
    "frio_demais": "o rascunho é mais frio ou distante do que o estado emocional pede",
    "quente_demais": "o rascunho é mais caloroso ou entusiasmado do que o estado emocional pede",
    "brando_demais": "o rascunho é brando demais diante de ameaça, raiva ou provocação sentidas",
    "diferente": "o rascunho expressa um estado diferente do sentido, sem direção clara",
    "sem_conflito": "o rascunho combina com o estado emocional",
}

DIFERENCA_DIRECAO = 0.15


@dataclass
class Nota:
    distancia: float  # 0 a 1; maior = mais conflito
    direcao: str  # chave de DIRECOES
    origem: str = "jev"
    painel_rascunho: Painel | None = field(default=None, repr=False)  # só para o rastro; nunca vai ao integrador

    def conflito(self, limiar: float) -> bool:
        return self.distancia >= limiar and self.direcao != "sem_conflito"

    def para_texto(self) -> str:
        return f"distância entre o que o instinto sentiu e o que o rascunho expressa: {self.distancia:.2f}; direção: {DIRECOES[self.direcao]}"

    def para_dict(self) -> dict:
        d = {"distancia": round(self.distancia, 3), "direcao": self.direcao, "origem": self.origem}
        if self.painel_rascunho is not None:
            d["painel_do_rascunho"] = self.painel_rascunho.para_dict()
        return d


def distancia(a: Painel, b: Painel) -> float:
    """Raiz da média dos quadrados das diferenças nas 9 dimensões escalares + variação total do reflexo (0 a 1)."""
    dif = [x - y for x, y in zip(a.escalares(), b.escalares())]
    ra = {k: a.reflexo_probs.get(k, 1.0 if a.reflexo == k else 0.0) for k in REFLEXOS}
    rb = {k: b.reflexo_probs.get(k, 1.0 if b.reflexo == k else 0.0) for k in REFLEXOS}
    dif.append(0.5 * sum(abs(ra[k] - rb[k]) for k in REFLEXOS))
    return math.sqrt(sum(d * d for d in dif) / len(dif))


def direcao(instinto: Painel, rascunho: Painel) -> str:
    neg = lambda p: (p.ameaca + p.raiva + p.provocar) / 3  # noqa: E731
    if neg(instinto) - neg(rascunho) >= DIFERENCA_DIRECAO:
        return "brando_demais"
    if instinto.afeto - rascunho.afeto >= DIFERENCA_DIRECAO:
        return "frio_demais"
    if rascunho.afeto - instinto.afeto >= DIFERENCA_DIRECAO or rascunho.valencia - instinto.valencia >= 1.0:
        return "quente_demais"
    return "diferente"


async def detectar(transporte: Transporte, cfg: Config, mensagem: str, rascunho: str, painel: Painel) -> Nota:
    """``painel`` (do instinto) fica só no cálculo local: nunca é enviado ao Jev."""
    estado = {"mensagem_recebida": mensagem, "resposta_candidata": rascunho}
    resp, origem = await consultar(
        transporte,
        cfg.modelo_conflito,
        estado,
        perguntas_do_painel("rascunho"),
        fallback_llm=cfg.fallback_llm,
        modelo_fallback=cfg.modelo_fallback,
    )
    p_rascunho = painel_de_respostas(resp)
    dist = distancia(painel, p_rascunho)
    dirc = direcao(painel, p_rascunho) if dist >= cfg.limiar_conflito else "sem_conflito"
    return Nota(dist, dirc, origem, p_rascunho)
