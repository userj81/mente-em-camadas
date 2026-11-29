"""Banco de atendimento e venda (H20): um segundo banco de neurônios do Jev, ao lado do banco geral de conceitos.

Cada item de ``conceitos/atendimento-<id>.json`` tem ``texto`` (o nome da técnica, do caminho ou da objeção),
``quando_se_aplica`` (a situação em que vale) e ``orientacao`` (o que fazer, sem prometer o que a política do mundo
simulado não permite e sem inventar desconto, prazo ou regra). Os grupos são: técnica de atendimento, caminho de
resolução, objeção de venda (com a forma de responder) e recuperação de falha.

Um neurônio por item: a pergunta ao Jev é se ``quando_se_aplica`` vale para a fala do cliente. Acendem os que passam de
``atendimento.minimo``; os ``atendimento.maximo`` (3) mais prováveis viram "orientações de atendimento" e chegam ao
integrador e ao planejador. Orientação NÃO é fato: o que foi feito vem dos resultados das ações e o que a loja permite vem
da política consultada; por isso o banco não tem número, prazo nem valor (um teste confere).

``atendimento.fonte`` escolhe de onde vêm os neurônios: o banco ("atendimento"), as memórias da persona usadas como
neurônios ("persona": uma pergunta por memória, e as que acendem se juntam às memórias acesas do turno) ou os dois. Com
``"empresa:<caminho>"`` o banco é o arquivo gerado por ``python -m mente.historico extrair`` (H22), no mesmo formato, e
``atendimento.banco`` não é usado.

O Jev vê só a fala do cliente (nem histórico, nem rascunho, nem painel), como nos neurônios de conceitos.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from . import conceitos as conceitos_mod
from .config import Config
from .erros import ErroMente
from .jev import consultar
from .transporte import Transporte

GRUPOS = ("tecnica", "caminho", "objecao", "recuperacao")
CAMPOS = ("id", "grupo", "texto", "quando_se_aplica", "orientacao")


@dataclass
class Banco:
    id: str
    itens: list[dict]
    sha256: str


def caminho_banco(id_: str = "atendimento-v1") -> Path:
    return conceitos_mod.pasta_conceitos() / f"{id_}.json"


PREFIXO_EMPRESA = "empresa:"


def caminho_empresa(fonte: str) -> Path:
    """O arquivo do banco da empresa em ``atendimento.fonte = "empresa:<caminho>"``."""
    return Path(fonte[len(PREFIXO_EMPRESA):]).expanduser()


def carregar_banco(id_: str = "atendimento-v1") -> Banco:
    return carregar_arquivo(caminho_banco(id_), id_)


def carregar_arquivo(arq: Path, id_: str) -> Banco:
    if not arq.is_file():
        raise ErroMente(f"banco de atendimento inexistente: {arq.name}")
    bruto = arq.read_bytes()
    itens = json.loads(bruto.decode("utf-8")).get("itens", [])
    vistos: set[str] = set()
    for i in itens:
        faltam = [c for c in CAMPOS if not str(i.get(c, "")).strip()]
        if faltam or i["grupo"] not in GRUPOS or i["id"] in vistos:
            raise ErroMente(f"item inválido no banco de atendimento ({i.get('id')!r}): sem {faltam}, grupo ou id repetido")
        vistos.add(i["id"])
    return Banco(id_, itens, hashlib.sha256(bruto).hexdigest())


def _pergunta(situacao: str) -> dict:
    return {"type": "noul", "instructions": f'A situação a seguir vale para essa fala do cliente? "{situacao}"'}


def situacao_da_memoria(m: dict) -> str:
    gatilhos = ", ".join(m.get("gatilhos", []))
    return f"o assunto toca algo como: {m['texto']}" + (f" (palavras ligadas: {gatilhos})" if gatilhos else "")


async def _chances(transporte: Transporte, cfg: Config, mensagem: str, situacoes: list[str], prefixo: str) -> list[float]:
    """A chance de "sim" de cada situação, em chamadas paralelas de até ``atendimento.por_chamada`` perguntas."""
    n = cfg.atendimento["por_chamada"]
    estado = {"mensagem_recebida": mensagem}

    async def um(lote: list[str]) -> list[float]:
        perguntas = {f"{prefixo}{k}": _pergunta(s) for k, s in enumerate(lote)}
        resp, _ = await consultar(transporte, cfg.modelo_instinto, estado, perguntas,
                                  fallback_llm=cfg.fallback_llm, modelo_fallback=cfg.modelo_fallback)
        return [float(resp.get(f"{prefixo}{k}", {}).get("noul", 0.0)) for k in range(len(lote))]

    tarefas = [asyncio.ensure_future(um(situacoes[i : i + n])) for i in range(0, len(situacoes), n)]
    try:
        return [p for lote in await asyncio.gather(*tarefas) for p in lote]
    except BaseException:
        for t in tarefas:
            t.cancel()
        raise


async def acender(transporte: Transporte, cfg: Config, mensagem: str) -> dict:
    """``{"orientacoes": [...], "memorias": [...], "rastro": {...}}``: o que a fala do cliente acendeu.

    ``orientacoes`` (até ``maximo``): itens do banco com ``probabilidade``; ``memorias`` (até ``persona_maximo``): memórias
    da persona acesas como neurônios, com ``pontuacao`` e ``relevancia`` = a probabilidade (mesmo formato das memórias
    acesas do turno)."""
    a = cfg.atendimento
    if a["fonte"].startswith(PREFIXO_EMPRESA):
        arq = caminho_empresa(a["fonte"])
        banco = carregar_arquivo(arq, arq.stem)
    else:
        banco = carregar_banco(a["banco"]) if a["fonte"] in ("atendimento", "ambos") else None
    persona = cfg.memorias_banco if a["fonte"] in ("persona", "ambos") else []
    t_banco = asyncio.ensure_future(_chances(transporte, cfg, mensagem, [i["quando_se_aplica"] for i in banco.itens], "at")
                                    if banco else _vazio())
    t_pers = asyncio.ensure_future(_chances(transporte, cfg, mensagem, [situacao_da_memoria(m) for m in persona], "pm")
                                   if persona else _vazio())
    try:
        p_banco, p_pers = await t_banco, await t_pers
    except BaseException:
        t_banco.cancel()
        t_pers.cancel()
        raise
    orient = []
    if banco:
        acesos = [(p, i) for p, i in zip(p_banco, banco.itens) if p >= a["minimo"]]
        acesos.sort(key=lambda x: (-x[0], x[1]["id"]))
        orient = [{**i, "probabilidade": round(p, 4)} for p, i in acesos[: a["maximo"]]]
        n_acesos = len(acesos)
    else:
        n_acesos = 0
    mem = []
    if persona:
        acesas = [(p, m) for p, m in zip(p_pers, persona) if p >= a["persona_minimo"]]
        acesas.sort(key=lambda x: (-x[0], x[1]["id"]))
        mem = [{**m, "relevancia": round(p, 4), "pontuacao": round(p, 4), "via": "neurônio da persona"}
               for p, m in acesas[: a["persona_maximo"]]]
    rastro = {"banco": banco.id if banco else None, "banco_sha256": banco.sha256 if banco else None,
              "neuronios": len(p_banco) + len(p_pers), "acesos_no_banco": n_acesos,
              "orientacoes": [{"id": o["id"], "grupo": o["grupo"], "probabilidade": o["probabilidade"]} for o in orient],
              "memorias_da_persona": [{"id": m["id"], "probabilidade": m["relevancia"]} for m in mem]}
    return {"orientacoes": orient, "memorias": mem, "rastro": rastro}


async def _vazio() -> list[float]:
    return []


def orientacoes_em_texto(orientacoes: list[dict]) -> str:
    """Como o integrador e o planejador recebem as orientações: a situação e o que fazer, sem probabilidade."""
    return "\n".join(f"- Quando {o['quando_se_aplica']}: {o['orientacao']}" for o in orientacoes)
