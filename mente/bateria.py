"""Baterias de teste: frases soltas (``testes/frases.txt``), conversas curtas (``testes/conversas.json``), o catálogo de
situações (``testes/catalogo.json``, famílias de ``docs/catalogo-de-situacoes.md``) e as conversas longas
(``testes/longas.json``, no formato do catálogo, em que os assuntos voltam muitos turnos depois: ``retornos``).

O catálogo anota, por turno e por persona, as memórias que um leitor marcaria como relevantes (``memorias``). É o
gabarito da taxa de memória relevante: foi escrito junto com a bateria, antes de qualquer rodada com modelo, e não foi
conferido por uma segunda pessoa. Persona ausente no turno = turno sem anotação para ela; lista vazia = nenhuma
lembrança deveria acender.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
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
    familia: str = ""  # família do catálogo de situações
    memorias: list = field(default_factory=list)  # por turno: {persona: [ids das memórias relevantes]}
    retornos: dict = field(default_factory=dict)  # {turno: turno anterior cujo assunto ele retoma}, contados de 1

    def esperadas(self, turno: int, persona: str) -> list[str] | None:
        """O gabarito do turno para a persona; None quando não há anotação."""
        if not persona or turno >= len(self.memorias) or persona not in self.memorias[turno]:
            return None
        return list(self.memorias[turno][persona])

    def retorno(self, turno: int) -> int | None:
        """Para o turno (contado de 0), o turno (contado de 1) cujo assunto ele retoma; None se não é um retorno."""
        return self.retornos.get(turno + 1)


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


def _anotadas(arquivo: str) -> list[Item]:
    """Bateria no formato do catálogo: família, gabarito de memória por turno e, opcionalmente, os retornos."""
    dados = json.loads((pasta_testes() / arquivo).read_text(encoding="utf-8"))
    out = []
    for c in dados:
        if not c.get("turnos") or not c.get("familia"):
            raise ErroMente(f"item de {arquivo} sem turnos ou sem família: {c.get('id')}")
        if len(c.get("memorias", c["turnos"])) != len(c["turnos"]):
            raise ErroMente(f"item de {arquivo} com gabarito de tamanho diferente dos turnos: {c.get('id')}")
        retornos = {int(k): int(v) for k, v in c.get("retornos", {}).items()}
        if any(not 1 <= origem < turno <= len(c["turnos"]) for turno, origem in retornos.items()):
            raise ErroMente(f"item de {arquivo} com retorno fora da conversa: {c.get('id')}")
        out.append(Item(c["id"], c.get("descricao", ""), list(c["turnos"]), c.get("sonda"), bool(c.get("fora_do_mundo")),
                        c["familia"], list(c.get("memorias", [])), retornos))
    return out


def catalogo() -> list[Item]:
    return _anotadas("catalogo.json")


def longas() -> list[Item]:
    return _anotadas("longas.json")


def carregar(nome: str) -> list[Item]:
    """``nome``: "frases", "conversas", "fora-do-mundo", "todas" (essas três), "catalogo" ou "longas" (as duas fora de
    "todas"); várias, separadas por vírgula."""
    itens: list[Item] = []
    for parte in nome.split(","):
        parte = parte.strip()
        if parte in ("frases", "todas"):
            itens += frases()
        if parte in ("conversas", "todas"):
            itens += conversas()
        if parte in ("fora-do-mundo", "todas"):
            itens += fora_do_mundo()
        if parte == "catalogo":
            itens += catalogo()
        if parte == "longas":
            itens += longas()
        if parte not in ("frases", "conversas", "fora-do-mundo", "todas", "catalogo", "longas"):
            raise ErroMente(f"bateria desconhecida: {parte!r} (use frases, conversas, fora-do-mundo, todas, catalogo ou longas)")
    vistos = set()
    return [i for i in itens if not (i.id in vistos or vistos.add(i.id))]


def total_de_turnos(itens: list[Item]) -> int:
    return sum(len(i.turnos) for i in itens)
