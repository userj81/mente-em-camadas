"""Juiz cego por LLM: recebe pares de falas (sem origem, ordem embaralhada) e escolhe a que soa mais humana.

O juiz é configurável (``juizes/<id>.toml``: modelo, temperatura, prompt) e o prompt fica versionado: arquivo registrado
em ``juizes/REGISTRO.json`` não pode ser alterado (mudança = juiz novo). Ao juiz só chegam a situação e as duas falas
(rompante + fala). Nada de id de versão, reflexo, painel, custo ou modo: nada que denuncie a origem.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .erros import ErroMente
from .jev import extrair_json
from .transporte import Transporte


class JuizAlterado(ErroMente):
    pass


@dataclass
class Juiz:
    id: str
    modelo: str
    temperatura: float
    max_tokens: int
    prompt: str
    sha256: str


def pasta_juizes() -> Path:
    return Path(os.environ.get("MENTE_JUIZES_DIR", "juizes"))


def carregar(id_: str) -> Juiz:
    arq = pasta_juizes() / f"{id_}.toml"
    if not arq.is_file():
        raise ErroMente(f"juiz inexistente: {id_}")
    bruto = arq.read_bytes()
    d = tomllib.loads(bruto.decode("utf-8"))
    if d.get("id") != id_ or not str(d.get("prompt", "")).strip() or not d.get("modelo"):
        raise ErroMente(f"juiz {id_} inválido (id, modelo e prompt são obrigatórios)")
    sha = hashlib.sha256(bruto).hexdigest()
    reg_p = pasta_juizes() / "REGISTRO.json"
    reg = json.loads(reg_p.read_text(encoding="utf-8")) if reg_p.is_file() else {}
    if id_ in reg and reg[id_] != sha:
        raise JuizAlterado(f"o juiz {id_} já foi registrado e o arquivo mudou; crie um juiz novo com outro id")
    if id_ not in reg:
        reg[id_] = sha
        reg_p.write_text(json.dumps(reg, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return Juiz(id_, d["modelo"], float(d.get("temperatura", 0.0)), int(d.get("max_tokens", 250)), d["prompt"], sha)


def montar_mensagens(juiz: Juiz, situacao: str, fala1: str, fala2: str, anteriores: list[str] | None = None) -> list[dict]:
    ctx = ""
    if anteriores:
        ctx = "MENSAGENS ANTERIORES DA OUTRA PESSOA:\n" + "\n".join(f"- {m}" for m in anteriores) + "\n\n"
    usuario = f"{ctx}SITUAÇÃO (o que a outra pessoa acabou de dizer):\n{situacao}\n\nFALA 1:\n{fala1}\n\nFALA 2:\n{fala2}\n"
    return [{"role": "system", "content": juiz.prompt}, {"role": "user", "content": usuario}]


def ordem(semente: str) -> str:
    """"ab" = a fica como FALA 1; "ba" = b fica como FALA 1. Determinística por semente (reprodutível)."""
    return "ab" if random.Random(semente).random() < 0.5 else "ba"


async def julgar(transporte: Transporte, juiz: Juiz, situacao: str, fala_a: str, fala_b: str, semente: str,
                 anteriores: list[str] | None = None) -> dict:
    """Devolve {"vencedor": "a"|"b"|"empate", "justificativa", "ordem"}; o juiz só viu FALA 1 e FALA 2."""
    o = ordem(semente)
    f1, f2 = (fala_a, fala_b) if o == "ab" else (fala_b, fala_a)
    texto = await transporte.chat(juiz.modelo, montar_mensagens(juiz, situacao, f1, f2, anteriores),
                                  max_tokens=juiz.max_tokens, temperatura=juiz.temperatura)
    d = extrair_json(texto)
    v = str(d.get("vencedor", "")).strip().lower()
    if v in ("1", "2"):
        vencedor = ("a" if v == "1" else "b") if o == "ab" else ("b" if v == "1" else "a")
    elif v == "empate":
        vencedor = "empate"
    else:
        raise ErroMente(f"veredito do juiz ilegível: {texto[:120]!r}")
    return {"vencedor": vencedor, "justificativa": str(d.get("justificativa", ""))[:400], "ordem": o}
