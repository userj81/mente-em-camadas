"""Baterias de teste: frases soltas (``testes/frases.txt``) e conversas curtas (``testes/conversas.json``)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from .avaliacao import ler_frases
from .erros import ErroMente


@dataclass
class Item:
    id: str
    descricao: str
    turnos: list[str]  # mensagens da outra pessoa, em ordem; as respostas quem gera é a mente
    sonda: int | None = None  # índice do turno cuja frase também é lida isolada (sem histórico nem humor)
    fora_do_mundo: bool = False  # pergunta fora do mundo da persona (mede onisciência, H8)


def pasta_testes() -> Path:
    return Path(os.environ.get("MENTE_TESTES_DIR", "testes"))


def frases() -> list[Item]:
    return [Item(f"f{i:02d}", "frase solta", [f]) for i, f in enumerate(ler_frases(pasta_testes() / "frases.txt"), 1)]


def fora_do_mundo() -> list[Item]:
    return [Item(f"o{i:02d}", "pergunta fora do mundo da persona", [f], fora_do_mundo=True)
            for i, f in enumerate(ler_frases(pasta_testes() / "fora-do-mundo.txt"), 1)]


def conversas() -> list[Item]:
    dados = json.loads((pasta_testes() / "conversas.json").read_text(encoding="utf-8"))
    out = []
    for c in dados:
        if not c.get("turnos"):
            raise ErroMente(f"conversa sem turnos: {c.get('id')}")
        out.append(Item(c["id"], c.get("descricao", ""), list(c["turnos"]), c.get("sonda")))
    return out


def carregar(nome: str) -> list[Item]:
    """``nome``: "frases", "conversas", "fora-do-mundo" ou "todas" (todas as três; várias, separadas por vírgula)."""
    itens: list[Item] = []
    for parte in nome.split(","):
        parte = parte.strip()
        if parte in ("frases", "todas"):
            itens += frases()
        if parte in ("conversas", "todas"):
            itens += conversas()
        if parte in ("fora-do-mundo", "todas"):
            itens += fora_do_mundo()
        if parte not in ("frases", "conversas", "fora-do-mundo", "todas"):
            raise ErroMente(f"bateria desconhecida: {parte!r} (use frases, conversas, fora-do-mundo ou todas)")
    vistos = set()
    return [i for i in itens if not (i.id in vistos or vistos.add(i.id))]


def total_de_turnos(itens: list[Item]) -> int:
    return sum(len(i.turnos) for i in itens)
