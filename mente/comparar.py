"""Comparação lado a lado de duas versões numa rodada: métricas, deltas, placar do juiz cego, custo e veredito da ficha.

Uso sem servidor: ``python -m mente.comparar --a v2-humor-persistente --b v1-base [--rodada ID]``.
O veredito aplica à letra os critérios que a ficha de hipótese da versão declarou ANTES de rodar
(``[[hipotese.confirma_se]]`` e ``[[hipotese.refuta_se]]``); sem critério numérico declarado, devolve "sem critério".
"""

from __future__ import annotations

import argparse
import json
import operator
import sys

from . import db, metricas, versoes as vs
from .erros import ErroMente

_OPS = {">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt}


def _achatar(d: dict, prefixo: str = "") -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, dict) and not (k.startswith("criterio_")):
            out.update(_achatar(v, f"{prefixo}{k}."))
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out[prefixo + k] = v
        elif isinstance(v, bool):
            out[prefixo + k] = float(v)
    return out


def rodada_padrao(con, a: str, b: str) -> str:
    for r in con.execute("SELECT id, versoes FROM rodadas WHERE estado IN ('concluida','interrompida_teto') ORDER BY criada_em DESC"):
        if a in json.loads(r["versoes"]) and b in json.loads(r["versoes"]):
            return r["id"]
    raise ErroMente(f"nenhuma rodada concluída contém {a} e {b}")


def _valor(metrica: str, dono: str, contra: str, planos: dict, con, rid: str):
    if metrica.startswith("delta:"):
        x, y = planos[dono].get(metrica[6:]), planos[contra].get(metrica[6:])
        return None if x is None or y is None else x - y
    if metrica == "juiz_taxa":
        p = metricas.placar(con, rid, dono, contra)
        return p["taxa_a"] if p else None
    if metrica.startswith("juiz_taxa_vs:"):
        p = metricas.placar(con, rid, dono, metrica.split(":", 1)[1])
        return p["taxa_a"] if p else None
    return planos[dono].get(metrica)


def veredito(con, rid: str, dono: str, contra: str, planos: dict) -> dict:
    h = vs.carregar(dono).hipotese
    def avaliar(crits):
        out = []
        for c in crits:
            obs = _valor(c["metrica"], dono, contra, planos, con, rid)
            out.append({"metrica": c["metrica"], "op": c["op"], "valor": c["valor"], "observado": obs,
                        "ok": None if obs is None else bool(_OPS[c["op"]](obs, c["valor"]))})
        return out

    conf, ref = avaliar(h.get("confirma_se", [])), avaliar(h.get("refuta_se", []))
    if not conf and not ref:
        res = "sem critério numérico declarado"
    elif any(c["ok"] is None for c in conf + ref):
        res = "inconclusivo (métrica sem dado nesta rodada)"
    elif ref and any(c["ok"] for c in ref) and not (conf and all(c["ok"] for c in conf)):
        res = "refuta"
    elif conf and all(c["ok"] for c in conf) and not any(c["ok"] for c in ref):
        res = "confirma"
    else:
        res = "inconclusivo"
    return {"dono": dono, "contra": contra, "hipotese": h["hipotese"], "resultado": res, "confirma_se": conf, "refuta_se": ref}


def comparar(a: str, b: str, rodada: str | None = None, con=None) -> dict:
    fechar = con is None
    con = con or db.conectar()
    try:
        rid = rodada or rodada_padrao(con, a, b)
        r = db.rodada(con, rid)
        if r is None:
            raise ErroMente(f"rodada inexistente: {rid}")
        for v in (a, b):
            if v not in r["versoes"]:
                raise ErroMente(f"a versão {v} não está na rodada {rid}")
        ma, mb = metricas.metricas_da_rodada(con, rid, a), metricas.metricas_da_rodada(con, rid, b)
        pa, pb = _achatar(ma), _achatar(mb)
        deltas = {k: round(pa[k] - pb[k], 4) for k in pa if k in pb}
        pl = metricas.placar(con, rid, a, b)
        ver = None
        for dono, contra in ((a, b), (b, a)):
            if vs.carregar(dono).base == contra:
                ver = veredito(con, rid, dono, contra, {a: pa, b: pb})
                break
        return {
            "rodada": rid, "estado_da_rodada": r["estado"], "a": a, "b": b,
            "metricas": {a: ma, b: mb}, "delta_a_menos_b": deltas, "placar_do_juiz": pl,
            "juiz_nao_rodou_para_este_par": pl is None,
            "custo_usd": {a: ma["custo_usd"], b: mb["custo_usd"], "juiz_deste_par": pl["custo_usd"] if pl else 0.0},
            "veredito_da_ficha": ver,
        }
    finally:
        if fechar:
            con.close()


def texto(c: dict) -> str:
    a, b = c["a"], c["b"]
    pa, pb = _achatar(c["metricas"][a]), _achatar(c["metricas"][b])
    linhas = [f"# {a} × {b}  (rodada {c['rodada']}, {c['estado_da_rodada']})", "", f"{'métrica':44} {a[:20]:>20} {b[:20]:>20} {'Δ':>10}"]
    for k in sorted(set(pa) | set(pb)):
        x, y = pa.get(k), pb.get(k)
        d = "" if x is None or y is None else f"{x - y:+.4f}"
        linhas.append(f"{k:44} {'-' if x is None else x:>20} {'-' if y is None else y:>20} {d:>10}")
    p = c["placar_do_juiz"]
    linhas += ["", "juiz cego: " + (f"{a} {p['vitorias_a']} × {p['vitorias_b']} {b} (empates {p['empates']}, n={p['n']}, "
                                    f"taxa de {a} {p['taxa_a']}, IC95 {p['ic95_a']})" if p else "este par não foi julgado nesta rodada")]
    v = c["veredito_da_ficha"]
    if v:
        linhas += ["", f"ficha de {v['dono']} (contra {v['contra']}): {v['resultado']}"]
        linhas += [f"  - {x['metrica']} {x['op']} {x['valor']}: observado {x['observado']} -> {x['ok']}" for x in v["confirma_se"] + v["refuta_se"]]
    linhas += ["", f"custo US$ {c['custo_usd']}"]
    return "\n".join(linhas)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.comparar")
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--rodada", default=None)
    p.add_argument("--json", action="store_true")
    x = p.parse_args(argv)
    try:
        c = comparar(x.a, x.b, x.rodada)
    except ErroMente as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    print(json.dumps(c, ensure_ascii=False, indent=1) if x.json else texto(c))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
