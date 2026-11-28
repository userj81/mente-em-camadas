"""Verbalização: o painel vira forma por regras fixas (tabela do design). O integrador as aplica ao texto."""

from __future__ import annotations

from dataclasses import dataclass

from .painel import Painel


@dataclass(frozen=True)
class Regra:
    id: str
    quando: str
    efeito: str


# Limiares: sim/não em probabilidade (0 a 1); escalas de 1 a 5.
LIM_EXCITACAO_ALTA = 4.0
LIM_VALENCIA_BAIXA = 2.0
LIM_VERGONHA_ALTA = 0.6
LIM_AFETO_ALTO = 0.6

REGRAS = [
    Regra("excitacao_alta", "excitação alta", "frases curtas e ênfase em MAIÚSCULAS em uma ou duas palavras"),
    Regra("valencia_baixa", "valência baixa", "pausas, reticências e frases que ficam no meio"),
    Regra("vergonha_alta", "vergonha alta", "hesitação e autocorreção ('quer dizer...')"),
    Regra("afeto_alto", "afeto alto", "frases mais longas e calorosas"),
]


# Cortes configuráveis (Config.cortes). O Jev em lote infla o "sim" (pesquisa de Deußer et al.): não há 0,5 fixo.
CORTES_PADRAO = {
    "excitacao": LIM_EXCITACAO_ALTA,
    "valencia": LIM_VALENCIA_BAIXA,
    "vergonha": LIM_VERGONHA_ALTA,
    "afeto": LIM_AFETO_ALTO,
}


def regras_ativas(p: Painel, cortes: dict | None = None) -> list[Regra]:
    c = {**CORTES_PADRAO, **(cortes or {})}
    ativas = []
    if p.excitacao >= c["excitacao"]:
        ativas.append(REGRAS[0])
    if p.valencia <= c["valencia"]:
        ativas.append(REGRAS[1])
    if p.vergonha >= c["vergonha"]:
        ativas.append(REGRAS[2])
    if p.afeto >= c["afeto"]:
        ativas.append(REGRAS[3])
    return ativas


SEM_REGRAS = (
    "(sem regras fixas de forma: o painel decide. Deixe o tom e a forma nascerem do que a pessoa sente, do jeito que "
    "ela falaria. Não use marcas de tom nem autocorreção por hábito, e não repita a mesma marca de um turno para o outro.)"
)


def regras_em_texto(p: Painel, cortes: dict | None = None, cacoetes: str = "regras") -> str:
    if cacoetes == "nenhum":
        return SEM_REGRAS
    ativas = regras_ativas(p, cortes)
    if not ativas:
        return "(nenhuma regra de forma ativa: mantenha o tom do rascunho)"
    return "\n".join(f"- [{r.id}] {r.quando}: {r.efeito}" for r in ativas)
