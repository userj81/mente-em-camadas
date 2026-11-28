"""CLI: ``python -m mente "frase"``."""

from __future__ import annotations

import argparse
import asyncio
import sys

from . import pipeline
from .config import Config
from .erros import ErroMente
from .transporte import criar_transporte


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m mente", description="Mente em Camadas (V1): instinto, razão e integrador.")
    p.add_argument("frase", nargs="?", help="mensagem a responder")
    p.add_argument("--backend", choices=["mock", "openrouter", "gateway"], default="mock")
    p.add_argument("--theta", type=float, default=Config().theta, help="limite de urgência para o rompante (0 a 1)")
    p.add_argument("--reavaliar", action="store_true", help="devolve o conflito ao racional antes do integrador")
    p.add_argument("--debug", action="store_true", help="mostra painel, rascunho, nota de conflito, modo e latências")
    p.add_argument("--teto", type=float, default=None, help="teto de gasto em US$ (para backends pagos)")
    p.add_argument("--saldo", action="store_true", help="mostra o uso da chave e sai (backends openrouter/gateway)")
    return p


async def _rodar(args) -> int:
    cfg = Config(backend=args.backend, theta=args.theta, reavaliar=args.reavaliar, teto_usd=args.teto)
    transporte = criar_transporte(args.backend, cfg.teto_usd)
    if args.saldo:
        print(await transporte.uso_da_chave())
        return 0
    if not args.frase:
        print("informe a frase", file=sys.stderr)
        return 2
    res = await pipeline.executar(transporte, cfg, args.frase, ao_reflexo=lambda m: print(f"reflexo : {m}", flush=True))
    if res.rompante:
        print(f"rompante: {res.rompante}")
    print(f"fala    : {res.fala}")
    if args.debug:
        a = res.analise
        print("\n--- debug ---")
        print("painel (origem: %s):\n%s" % (a.origem_painel, a.painel.para_texto()))
        print("rascunho:", a.rascunho.texto, f"(confiança {a.rascunho.confianca:.2f})")
        print("nota de conflito:", a.nota.para_texto())
        print(f"modo: {res.modo} (θ={cfg.theta}, urgência={a.painel.urgencia():.2f})" + (" · reavaliado" if res.reavaliado else ""))
        print("latências (s): " + ", ".join(f"{k}={v:.3f}" for k, v in res.tempos.items()))
        if res.fatos_suspeitos:
            print("atenção, números na fala que não estão no rascunho:", res.fatos_suspeitos)
        if args.backend != "mock":
            print(f"custo da chamada: US$ {res.custo:.6f}")
    return 0


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        return asyncio.run(_rodar(args))
    except ErroMente as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
