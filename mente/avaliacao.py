"""Avaliação da V1: roda as frases de teste e mede os 3 critérios de "Pronto quando".

Uso: ``python -m mente.avaliacao --backend mock`` (ou openrouter/gateway). Salva em ``saidas/`` (fora do git).

Eficiência: instinto, racional e conflito não dependem de θ, então rodam uma vez por frase; para varrer θ só o
portão é reavaliado. O integrador roda uma vez por frase, no θ principal.
"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import time
from datetime import datetime
from pathlib import Path

from . import pipeline
from .config import Config
from .erros import ErroMente
from .portao import ROMPANTE, decidir_modo
from .transporte import criar_transporte

DISTANCIA_MINIMA = 0.10  # distância média por dimensão entre dois painéis para contarem como "diferentes"


def ler_frases(caminho: Path) -> list[str]:
    return [l.strip() for l in caminho.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]


def distancias(vetores: list[list[float]]) -> list[tuple[int, int, float]]:
    out = []
    for i, j in itertools.combinations(range(len(vetores)), 2):
        d = sum(abs(a - b) for a, b in zip(vetores[i], vetores[j])) / len(vetores[i])
        out.append((i, j, d))
    return out


def criterios(resultados: list[pipeline.Resultado], analises: list[pipeline.Analise], thetas: list[float], limiar: float) -> dict:
    dist = distancias([a.painel.vetor() for a in analises])
    minima = min(d for *_, d in dist)
    media = sum(d for *_, d in dist) / len(dist)
    pares_iguais = [(i + 1, j + 1) for i, j, d in dist if d < DISTANCIA_MINIMA]
    c1 = {"passou": not pares_iguais, "distancia_minima": round(minima, 3), "distancia_media": round(media, 3),
          "pares_abaixo_do_minimo": pares_iguais, "limite": DISTANCIA_MINIMA}

    resolvidas = [
        i + 1 for i, r in enumerate(resultados)
        if r.analise.nota.conflito(limiar) and r.fala.strip() != r.analise.rascunho.texto.strip()
    ]
    c2 = {"passou": bool(resolvidas), "frases_com_conflito_resolvido": resolvidas}

    por_theta = {
        str(t): sum(1 for a in analises if decidir_modo(a.painel, a.nota, t, limiar) == ROMPANTE) for t in thetas
    }
    contagens = [por_theta[str(t)] for t in sorted(thetas)]
    monotono = all(x >= y for x, y in zip(contagens, contagens[1:]))
    c3 = {"passou": len(set(contagens)) > 1 and monotono, "rompantes_por_theta": por_theta}
    return {"1_paineis_diferentes": c1, "2_discordancia_resolvida": c2, "3_theta_muda_rompantes": c3}


async def avaliar(cfg: Config, frases: list[str], thetas: list[float]) -> dict:
    transporte = criar_transporte(cfg.backend, cfg.teto_usd)
    analises, resultados = [], []
    for f in frases:
        a = await pipeline.analisar(transporte, cfg, f)
        analises.append(a)
        resultados.append(await pipeline.falar(transporte, cfg, a))
        print(f"  ok: {f[:60]}  (gasto acumulado US$ {transporte.custo_total:.6f})", flush=True)
    crit = criterios(resultados, analises, thetas, cfg.limiar_conflito)
    return {
        "backend": cfg.backend, "theta": cfg.theta, "thetas": thetas,
        "modelos": {"instinto": cfg.modelo_instinto, "racional": cfg.modelo_racional, "integrador": cfg.modelo_integrador},
        "custo_total_usd": round(transporte.custo_total, 6),
        "chamadas": transporte.chamadas,
        "frases": [r.para_dict() for r in resultados],
        "criterios": crit,
    }


def resumo(rel: dict) -> str:
    linhas = [f"# Avaliação V1 · backend {rel['backend']} · θ {rel['theta']} · custo US$ {rel['custo_total_usd']}", ""]
    for i, f in enumerate(rel["frases"], 1):
        linhas += [
            f"## {i}. {f['mensagem']}", f"- reflexo: {f['reflexo']}  | modo: {f['modo']}  | conflito (distância): {f['nota_conflito']['distancia']} ({f['nota_conflito']['direcao']})",
            f"- rascunho: {f['rascunho']}",
        ]
        if f["rompante"]:
            linhas.append(f"- rompante: {f['rompante']}")
        linhas.append(f"- fala: {f['fala']}\n")
    linhas += ["## Critérios", "```json", json.dumps(rel["criterios"], ensure_ascii=False, indent=1), "```"]
    return "\n".join(linhas)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.avaliacao")
    p.add_argument("--backend", choices=["mock", "openrouter", "gateway"], default="mock")
    p.add_argument("--frases", default="testes/frases.txt")
    p.add_argument("--theta", type=float, default=Config().theta)
    p.add_argument("--thetas", default="0.3,0.5,0.7,0.9", help="lista de θ para o critério 3")
    p.add_argument("--teto", type=float, default=None, help="teto de gasto em US$")
    p.add_argument("--saida", default="saidas")
    a = p.parse_args(argv)
    thetas = [float(x) for x in a.thetas.split(",")]
    cfg = Config(backend=a.backend, theta=a.theta, teto_usd=a.teto)
    frases = ler_frases(Path(a.frases))
    try:
        rel = asyncio.run(avaliar(cfg, frases, thetas))
    except ErroMente as e:
        print(f"erro: {e}")
        return 1
    pasta = Path(a.saida)
    pasta.mkdir(exist_ok=True)
    base = pasta / f"avaliacao-{a.backend}-{datetime.now():%Y%m%d-%H%M%S}"
    base.with_suffix(".json").write_text(json.dumps(rel, ensure_ascii=False, indent=1), encoding="utf-8")
    base.with_suffix(".md").write_text(resumo(rel), encoding="utf-8")
    print(resumo(rel))
    print(f"\nsalvo em {base}.json e .md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
