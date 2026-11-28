"""Calibra juízes de máquina contra votos humanos nos mesmos pares.

Cada par que a pessoa votou (sem empate) é julgado por cada juiz nas duas ordens (fala 1 e fala 2 trocadas), para o viés
de posição não contar. O juiz "acerta" quando o vencedor dele é o mesmo do humano. Veredito dividido entre as duas ordens
conta como empate do juiz.

    python -m mente.calibrar --pares pares.json --votos votos.json --juizes juiz-v1,juiz-v2 --backend gateway --teto 0.05

Os pares são os do arquivo da página de voto (id, antes, mensagem, fala1, fala2). Os votos: {"votos": {id: 1|2|0}}.
Nenhum gabarito é preciso: humano e juiz falam de "fala 1" e "fala 2" do mesmo par.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
from pathlib import Path

from . import juiz as juiz_mod
from .transporte import criar_transporte


def _ic95(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - m, 3), round(c + m, 3))


def _semente_ab(base: str) -> str:
    k = 0
    while juiz_mod.ordem(f"{base}#{k}") != "ab":
        k += 1
    return f"{base}#{k}"


async def calibrar(pares: list[dict], votos: dict[str, int], juizes: list[str], transporte) -> dict:
    por_id = {p["id"]: p for p in pares}
    alvo = [(pid, v) for pid, v in votos.items() if v in (1, 2) and pid in por_id]
    saida: dict = {"n_votos_decididos": len(alvo), "juizes": {}}
    for jid in juizes:
        jz = juiz_mod.carregar(jid)
        acertos = divididos = erros = 0
        detalhe = []
        for pid, humano in alvo:
            p = por_id[pid]
            vencedores = []
            for passo in ("1", "2"):
                # força as duas ordens: a = fala1 no passo 1, a = fala2 no passo 2. A semente é escolhida para o
                # julgar() não embaralhar de novo (ordem "ab" = a aparece como FALA 1).
                semente = _semente_ab(f"{pid}|{passo}")
                fa, fb = (p["fala1"], p["fala2"]) if passo == "1" else (p["fala2"], p["fala1"])
                try:
                    r = await juiz_mod.julgar(transporte, jz, p["mensagem"], fa, fb, semente, p.get("antes") or None)
                except Exception as e:  # noqa: BLE001
                    erros += 1
                    detalhe.append({"id": pid, "erro": str(e)[:120]})
                    break
                ganhou_a = r["vencedor"] == "a"
                if r["vencedor"] == "empate":
                    vencedores.append(0)
                elif passo == "1":
                    vencedores.append(1 if ganhou_a else 2)
                else:
                    vencedores.append(2 if ganhou_a else 1)
            if len(vencedores) < 2:
                continue
            final = vencedores[0] if vencedores[0] == vencedores[1] else 0
            if final == 0:
                divididos += 1
            elif final == humano:
                acertos += 1
            detalhe.append({"id": pid, "humano": humano, "juiz": final, "ordens": vencedores})
        n = len(alvo) - erros
        saida["juizes"][jid] = {
            "concordancia": round(acertos / n, 3) if n else None,
            "ic95": _ic95(acertos, n),
            "acertos": acertos, "divididos_entre_ordens": divididos, "discordou": n - acertos - divididos,
            "erros": erros, "detalhe": detalhe,
        }
    saida["custo_usd"] = round(transporte.custo_total, 6)
    return saida


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m mente.calibrar")
    ap.add_argument("--pares", required=True)
    ap.add_argument("--votos", required=True)
    ap.add_argument("--juizes", required=True)
    ap.add_argument("--backend", choices=["mock", "openrouter", "gateway"], default="mock")
    ap.add_argument("--teto", type=float, default=0.05)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    pares = json.loads(Path(a.pares).read_text(encoding="utf-8"))
    pares = pares["pares"] if isinstance(pares, dict) else pares
    v = json.loads(Path(a.votos).read_text(encoding="utf-8"))
    votos = v.get("votos", v)
    tr = criar_transporte(a.backend, teto_usd=a.teto)
    r = asyncio.run(calibrar(pares, {k: int(x) for k, x in votos.items()}, [j.strip() for j in a.juizes.split(",")], tr))
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    print(f"votos humanos decididos: {r['n_votos_decididos']}")
    for jid, x in r["juizes"].items():
        print(f"{jid}: concordância {x['concordancia']} IC95 {x['ic95']} · acertos {x['acertos']} · "
              f"divididos entre ordens {x['divididos_entre_ordens']} · discordou {x['discordou']} · erros {x['erros']}")
    print(f"custo US$ {r['custo_usd']}")


if __name__ == "__main__":
    main()
