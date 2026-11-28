"""SQLite das rodadas, em ``saidas/`` (fora do git; sobrescreva com MENTE_SAIDAS)."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS rodadas (
  id TEXT PRIMARY KEY, criada_em REAL, backend TEXT, versoes TEXT, bateria TEXT, repeticoes INTEGER,
  teto_usd REAL, juiz TEXT, pares TEXT, semente INTEGER, estado TEXT, progresso TEXT, custo_usd REAL DEFAULT 0,
  erro TEXT, hashes TEXT, indisponiveis TEXT DEFAULT '[]', sensibilidade TEXT DEFAULT 'false'
);
CREATE TABLE IF NOT EXISTS execucoes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, rodada_id TEXT, versao_id TEXT, item_id TEXT, turno INTEGER, repeticao INTEGER,
  mensagem TEXT, texto TEXT, resultado TEXT, custo_usd REAL DEFAULT 0, erro TEXT, criada_em REAL
);
CREATE INDEX IF NOT EXISTS ix_exec_rodada ON execucoes (rodada_id, versao_id);
CREATE TABLE IF NOT EXISTS julgamentos (
  id INTEGER PRIMARY KEY AUTOINCREMENT, rodada_id TEXT, versao_a TEXT, versao_b TEXT, item_id TEXT, turno INTEGER,
  repeticao INTEGER, execucao_a INTEGER, execucao_b INTEGER, ordem TEXT, vencedor TEXT, justificativa TEXT,
  custo_usd REAL DEFAULT 0, erro TEXT, juiz TEXT
);
CREATE INDEX IF NOT EXISTS ix_jul_rodada ON julgamentos (rodada_id);
CREATE TABLE IF NOT EXISTS conversas (
  id TEXT PRIMARY KEY, versao_id TEXT, estado TEXT, historico TEXT, atualizada_em REAL
);
"""


def pasta_saidas() -> Path:
    p = Path(os.environ.get("MENTE_SAIDAS", "saidas"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def conectar() -> sqlite3.Connection:
    con = sqlite3.connect(pasta_saidas() / "mente.db", timeout=30)
    con.row_factory = sqlite3.Row
    con.executescript(ESQUEMA)
    try:  # bancos criados antes da sensibilidade
        con.execute("ALTER TABLE rodadas ADD COLUMN sensibilidade TEXT DEFAULT 'false'")
    except sqlite3.OperationalError:
        pass
    return con


def agora() -> float:
    return time.time()


def j(x) -> str:
    return json.dumps(x, ensure_ascii=False)


def execucoes(con, rodada_id: str, versao_id: str | None = None) -> list[dict]:
    q, a = "SELECT * FROM execucoes WHERE rodada_id=?", [rodada_id]
    if versao_id:
        q += " AND versao_id=?"
        a.append(versao_id)
    out = []
    for r in con.execute(q + " ORDER BY id", a):
        d = dict(r)
        d["resultado"] = json.loads(d["resultado"]) if d["resultado"] else None
        out.append(d)
    return out


def rodada(con, rodada_id: str) -> dict | None:
    r = con.execute("SELECT * FROM rodadas WHERE id=?", [rodada_id]).fetchone()
    if not r:
        return None
    d = dict(r)
    for k in ("versoes", "pares", "hashes", "indisponiveis", "sensibilidade"):
        d[k] = json.loads(d[k]) if d[k] else None
    return d
