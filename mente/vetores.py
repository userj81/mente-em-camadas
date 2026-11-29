"""Vetores: cosseno e o cache em disco dos embeddings (``saidas/``, fora do git).

Cada texto é embedado uma vez só por modelo: a chave é ``sha256(modelo + texto)``. O backend de mentira usa um arquivo
de cache separado, para que um vetor falso nunca seja lido por uma rodada com modelo de verdade.
"""

from __future__ import annotations

import hashlib
import math
import operator
import sqlite3
from array import array

from . import db

_ESQUEMA = "CREATE TABLE IF NOT EXISTS embeddings (chave TEXT PRIMARY KEY, modelo TEXT, vetor BLOB)"
_BLOCO = 400  # chaves por consulta (limite de parâmetros do SQLite)


def chave(modelo: str, texto: str) -> str:
    return hashlib.sha256(f"{modelo}\x00{texto}".encode("utf-8")).hexdigest()


def _conectar(arquivo: str) -> sqlite3.Connection:
    con = sqlite3.connect(db.pasta_saidas() / arquivo, timeout=30)
    con.execute(_ESQUEMA)
    return con


def ler_cache(arquivo: str, modelo: str, textos: list[str]) -> dict[str, list[float]]:
    """``{texto: vetor}`` só dos textos que já estão no cache."""
    por_chave = {chave(modelo, t): t for t in textos}
    chaves = list(por_chave)
    out: dict[str, list[float]] = {}
    con = _conectar(arquivo)
    try:
        for i in range(0, len(chaves), _BLOCO):
            bloco = chaves[i : i + _BLOCO]
            q = f"SELECT chave, vetor FROM embeddings WHERE chave IN ({','.join('?' * len(bloco))})"
            for k, blob in con.execute(q, bloco):
                out[por_chave[k]] = array("f", blob).tolist()
    finally:
        con.close()
    return out


def gravar_cache(arquivo: str, modelo: str, vetores: dict[str, list[float]]) -> None:
    con = _conectar(arquivo)
    try:
        with con:
            con.executemany(
                "INSERT OR REPLACE INTO embeddings (chave, modelo, vetor) VALUES (?,?,?)",
                [(chave(modelo, t), modelo, array("f", v).tobytes()) for t, v in vetores.items()],
            )
    finally:
        con.close()


def normalizar(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v] if n else list(v)


# math.sumprod existe a partir do Python 3.12; o projeto aceita 3.11.
_sumprod = getattr(math, "sumprod", None) or (lambda a, b: sum(map(operator.mul, a, b)))


def produto(a: list[float], b: list[float]) -> float:
    """Produto interno; com vetores normalizados, é o cosseno."""
    if len(a) != len(b):
        raise ValueError(f"vetores de dimensões diferentes: {len(a)} e {len(b)}")
    return _sumprod(a, b)


def cosseno(a: list[float], b: list[float]) -> float:
    return produto(normalizar(a), normalizar(b))
