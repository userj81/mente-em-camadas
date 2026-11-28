"""Importa os votos de juízes humanos e calcula o placar humano.

Uso: ``python -m mente.importar_votos --votos votos.json --gabarito pares.json.gabarito.json``.

Formato dos votos: lista (ou ``{"votos": [...]}``) de ``{"id": "...", "voto": 1 | 2 | "empate", "votante": "opcional"}``.
Vários votantes no mesmo par entram todos no placar; com ``votante``, mede-se também a concordância entre votantes.
Voto de id que não está no gabarito, ou com valor inválido, é recusado e contado em ``descartados``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .erros import ErroMente
from .metricas import FAIXA_EQUILIBRADA, wilson

VALIDOS = {"1": 1, "2": 2, "empate": "empate"}


def _ler(caminho: str):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ErroMente(f"não consegui ler {caminho}: {e}") from e


def _placar(linhas: list[dict], a: str, b: str) -> dict | None:
    if not linhas:
        return None
    va = sum(1 for x in linhas if x["vencedor"] == a)
    vb = sum(1 for x in linhas if x["vencedor"] == b)
    e = len(linhas) - va - vb
    n = len(linhas)
    return {"a": a, "b": b, "vitorias_a": va, "vitorias_b": vb, "empates": e, "n": n,
            "taxa_a": round((va + 0.5 * e) / n, 4), "ic95_a": wilson(va + 0.5 * e, n)}


def calcular(votos, gabarito: dict) -> dict:
    votos = votos.get("votos", []) if isinstance(votos, dict) else votos
    gab = gabarito["gabarito"] if "gabarito" in gabarito else gabarito
    linhas, descartados = [], 0
    for v in votos:
        g = gab.get(str(v.get("id")))
        voto = VALIDOS.get(str(v.get("voto")).strip().lower())
        if g is None or voto is None:
            descartados += 1
            continue
        venc = "empate" if voto == "empate" else g[f"versao_{voto}"]
        linhas.append({"id": v["id"], "votante": v.get("votante"), "vencedor": venc, "par": tuple(sorted((g["versao_1"], g["versao_2"]))),
                       "palavras": {g["versao_1"]: g["palavras_1"], g["versao_2"]: g["palavras_2"]}})
    placares = {}
    for par in sorted({x["par"] for x in linhas}):
        a, b = par
        do_par = [x for x in linhas if x["par"] == par]

        def equilibrado(x) -> bool:
            pa, pb = x["palavras"][a], x["palavras"][b]
            return bool(pa and pb) and FAIXA_EQUILIBRADA[0] <= pa / pb <= FAIXA_EQUILIBRADA[1]

        decididos = [x for x in do_par if x["vencedor"] != "empate" and x["palavras"][a] != x["palavras"][b]]
        curtas = sum(1 for x in decididos if x["palavras"][x["vencedor"]] < min(v for k, v in x["palavras"].items() if k != x["vencedor"]))
        placares[f"{a} × {b}"] = {
            "placar": _placar(do_par, a, b),
            "equilibrado": _placar([x for x in do_par if equilibrado(x)], a, b),
            "vies_de_comprimento": {"n": len(decididos), "taxa": round(curtas / len(decididos), 4)} if decididos else None,
        }
    por_id: dict = {}
    for x in linhas:
        if x["votante"]:
            por_id.setdefault(x["id"], []).append(x)
    multi = [v for v in por_id.values() if len({y["votante"] for y in v}) >= 2]
    conc = {"n_pares": len(multi), "taxa": round(sum(1 for v in multi if len({y["vencedor"] for y in v}) == 1) / len(multi), 4)} if multi else None
    return {"votos_validos": len(linhas), "descartados": descartados, "placares": placares, "concordancia_entre_votantes": conc}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.importar_votos")
    p.add_argument("--votos", required=True)
    p.add_argument("--gabarito", required=True)
    a = p.parse_args(argv)
    try:
        r = calcular(_ler(a.votos), _ler(a.gabarito))
    except (ErroMente, KeyError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
