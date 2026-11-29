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
    if p_rascunho is None:
        return detectar_precoce(painel, cfg)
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


def detectar_precoce(painel: Painel, cfg: Config) -> Nota:
    """Sinal precoce de conflito calculado em código (0 ms, sem chamada extra ao Jev): usado na via rápida (v26)."""
    precoce = painel.dispersao()
    alto = precoce >= cfg.limiar_precoce
    dirc = "diferente" if alto else "sem_conflito"
    return Nota(0.0, dirc, "precoce", None, precoce, True, alto, None)


def conflito_intencao_em_texto(painel: Painel, memorias: list[dict] | None, resultados: str | None) -> str:
    """H13: disposições em direções diferentes (impulso do instinto × dever da razão/sistema) e integração obrigatória."""
    res = resultados or ""
    if max(painel.raiva, painel.ameaca, painel.provocar) >= 0.35 or painel.reflexo == "ataque":
        vontade = "reagir com firmeza à pressão ou grosseria, defender-se e cortar o embate na hora"
    elif painel.afeto >= 0.40 or painel.reflexo == "acolher" or any(float(m.get("valencia", 0)) < -0.2 for m in (memorias or [])):
        vontade = "ceder por empatia, aliviar o aperto da pessoa e abrir exceção se dependesse só de você"
    elif painel.vergonha >= 0.30 or painel.reflexo in ("suspiro", "silencio"):
        vontade = "desculpar-se pelo transtorno, recuar do atrito e proteger a relação"
    elif painel.responder_ja >= 0.50 or painel.excitacao >= 3.2:
        vontade = "despachar tudo num impulso rápido e direto, sem formalidade"
    else:
        vontade = "levar a conversa pelo afeto e pela experiência pessoal, sem parecer sistema"

    if "AGUARDANDO CONFIRMAÇÃO" in res:
        dever = "frear a execução imediata, mostrar os valores exatos em R$ XX,XX e fazer a pergunta explícita de confirmação ao cliente (terminando com '?')"
    elif "NEGADO" in res or "transferir_para_humano" in res:
        dever = "sustentar o limite da regra da loja sem prometer exceção nem desconto, e passar o caso para uma pessoa responsável"
    elif "PRECISA DO CLIENTE" in res:
        dever = "conter a pressa e pedir diretamente o dado que falta para o sistema agir"
    else:
        dever = "entregar todos os fatos, valores exatos em R$ XX,XX (com centavos em algarismos) e datas DD/MM verificados no sistema, sem omitir nenhum item"

    return (
        "CONFLITO DE INTENÇÃO (H13 — duas vontades puxando você em direções opostas):\n"
        f"- IMPULSO DO INSTINTO: {vontade}.\n"
        f"- DEVER DA RAZÃO E DO SISTEMA: {dever}.\n"
        "INTEGRAÇÃO OBRIGATÓRIA: não apague esse atrito interno. Deixe o impulso transparecer no jeito humano de reagir "
        "(na empatia, na relutância em negar ou na firmeza diante de grito), mas faça o dever da razão prevalecer nos fatos: "
        "cumpra 100% do dever acima, escreva todo valor monetário com centavos em algarismos (ex.: R$ 20,00, R$ 129,90) e "
        "toda data como DD/MM, e se houver confirmação pendente pergunte claramente se pode fazer."
    )
