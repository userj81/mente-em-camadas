"""Rejulga as falas de uma rodada já feita com outro juiz, sem gerar nada de novo.

    python -m mente.rejulgar --rodada <id> --juizes juiz-v3 --pares controle --backend gateway --teto 0.10

Os julgamentos novos entram na mesma rodada, marcados com o id do juiz; o `comparar` mostra o placar por juiz.
Par já julgado por aquele juiz é pulado, então rodar de novo depois de um teto retoma de onde parou.
"""
from __future__ import annotations

import argparse
import asyncio

from . import db
from .erros import ErroMente
from .rodada import _julgar
from .erros import TetoExcedido
from .transporte import criar_transporte


async def rejulgar(rid: str, juizes: str, pares: str, transporte) -> dict:
    con = db.conectar()
    r = db.rodada(con, rid)
    if r is None:
        raise ErroMente(f"rodada inexistente: {rid}")
    r = dict(r)
    r["juiz"], r["pares"] = juizes, pares
    estado = "concluido"
    try:
        await _julgar(con, rid, r, transporte)
    except TetoExcedido as e:
        estado = f"interrompido pelo teto: {e}"
    con.close()
    return {"rodada": rid, "juizes": juizes, "estado": estado, "custo_usd": round(transporte.custo_total, 6)}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m mente.rejulgar")
    ap.add_argument("--rodada", required=True)
    ap.add_argument("--juizes", required=True)
    ap.add_argument("--pares", default="controle", help="como em mente.rodada: ambos | controle | contra | a:b,c:d")
    ap.add_argument("--backend", choices=["mock", "openrouter", "gateway"], default="mock")
    ap.add_argument("--teto", type=float, required=True)
    a = ap.parse_args(argv)
    print(asyncio.run(rejulgar(a.rodada, a.juizes, a.pares, criar_transporte(a.backend, teto_usd=a.teto))))


if __name__ == "__main__":
    main()
