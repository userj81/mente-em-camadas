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
    precoce: float = 0.0  # sinal precoce (dispersão do painel), sempre registrado
    precoce_ativo: bool = False  # só vale como conflito na versão de dois tempos
    precoce_alto: bool = False
    diverge_conteudo: bool | None = None  # H3: intuição do instinto difere da do rascunho (None = não medido)

    def conflito(self, limiar: float) -> bool:
        tardio = self.distancia >= limiar and self.direcao != "sem_conflito"
        return tardio or (self.precoce_ativo and self.precoce_alto)

    def para_texto(self) -> str:
        return f"distância entre o que o instinto sentiu e o que o rascunho expressa: {self.distancia:.2f}; direção: {DIRECOES[self.direcao]}"

    def para_dict(self) -> dict:
        d = {"distancia": round(self.distancia, 3), "direcao": self.direcao, "origem": self.origem,
             "precoce": round(self.precoce, 3), "precoce_alto": self.precoce_alto}
        if self.diverge_conteudo is not None:
            d["diverge_conteudo"] = self.diverge_conteudo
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


def contra_outro_painel(nota: Nota, painel: Painel, cfg: Config) -> Nota:
    """A mesma leitura do rascunho comparada com outro painel do instinto (só cálculo, nenhuma chamada)."""
    p_rascunho = nota.painel_rascunho
    dist = distancia(painel, p_rascunho)
    dirc = direcao(painel, p_rascunho) if dist >= cfg.limiar_conflito else "sem_conflito"
    precoce = painel.dispersao()
    alto = precoce >= cfg.limiar_precoce
    if nota.precoce_ativo and alto and dirc == "sem_conflito":
        dirc = "diferente"
    diverge = painel.intuicao != p_rascunho.intuicao if painel.intuicao and p_rascunho.intuicao else None
    return Nota(dist, dirc, nota.origem, p_rascunho, precoce, nota.precoce_ativo, alto, diverge)


async def detectar(transporte: Transporte, cfg: Config, mensagem: str, rascunho: str, painel: Painel) -> Nota:
    """``painel`` (do instinto) fica só no cálculo local: nunca é enviado ao Jev.

    O sinal precoce (dispersão do painel) é calculado sempre e registrado; só conta como conflito se
    ``cfg.conflito_modo == "dois_tempos"``.
    """
    estado = {"mensagem_recebida": mensagem, "resposta_candidata": rascunho}
    resp, origem = await consultar(
        transporte,
        cfg.modelo_conflito,
        estado,
        perguntas_do_painel("rascunho", cfg.painel_formato, cfg.instinto_conteudo),
        fallback_llm=cfg.fallback_llm,
        modelo_fallback=cfg.modelo_fallback,
    )
    p_rascunho = painel_de_respostas(resp)
    dist = distancia(painel, p_rascunho)
    dirc = direcao(painel, p_rascunho) if dist >= cfg.limiar_conflito else "sem_conflito"
    precoce = painel.dispersao()
    alto = precoce >= cfg.limiar_precoce
    ativo = cfg.conflito_modo == "dois_tempos"
    if ativo and alto and dirc == "sem_conflito":
        dirc = "diferente"  # só o sinal precoce acusou: sem direção clara
    diverge = None
    if painel.intuicao and p_rascunho.intuicao:
        diverge = painel.intuicao != p_rascunho.intuicao
    return Nota(dist, dirc, origem, p_rascunho, precoce, ativo, alto, diverge)
