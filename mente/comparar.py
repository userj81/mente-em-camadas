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
        x, y = (planos.get(dono) or {}).get(metrica[6:]), (planos.get(contra) or {}).get(metrica[6:])
        return None if x is None or y is None else x - y
    if metrica == "juiz_taxa":
        p = metricas.placar(con, rid, dono, contra)
        return p["taxa_a"] if p else None
    if metrica.startswith("juiz_taxa_do:"):  # só os votos de um juiz
        p = metricas.placar(con, rid, dono, contra, juiz=metrica.split(":", 1)[1])
        return p["taxa_a"] if p else None
    if metrica in ("juiz_taxa_consenso", "juiz_taxa_equilibrado"):  # Etapa 0: só pares em que os juízes concordam / de tamanho parecido
        p = metricas.placar(con, rid, dono, contra, filtro=metrica.rsplit("_", 1)[1])
        return p["taxa_a"] if p else None
    if metrica.startswith("juiz_taxa_consenso_vs:"):
        p = metricas.placar(con, rid, dono, metrica.split(":", 1)[1], filtro="consenso")
        return p["taxa_a"] if p else None
    if metrica == "juiz_concordancia":
        c = metricas.concordancia(con, rid, dono, contra)
        return c["taxa"] if c else None
    if metrica == "juiz_vies_de_comprimento":
        c = metricas.vies_de_comprimento(con, rid, dono, contra)
        return c["taxa"] if c else None
    if metrica.startswith("juiz_taxa_vs:"):
        p = metricas.placar(con, rid, dono, metrica.split(":", 1)[1])
        return p["taxa_a"] if p else None
    return planos[dono].get(metrica)


def veredito(con, rid: str, dono: str, contra: str, planos: dict) -> dict:
    v_ = vs.carregar(dono)
    h = v_.hipotese
    na_rodada = db.rodada(con, rid)["versoes"]

    def avaliar(crits):
        out = []
        for c in crits:
            # critério com ``contra = "base" | "controle" | <id de versão>`` vale contra essa versão; sem a chave, contra o par
            pedido = c.get("contra")
            alvo = {"base": v_.base, "controle": v_.controle}.get(pedido, pedido or contra)
            if alvo not in planos and alvo in na_rodada:
                planos[alvo] = _achatar(metricas.metricas_da_rodada(con, rid, alvo))
            obs = _valor(c["metrica"], dono, alvo, planos, con, rid) if alvo in na_rodada else None
            out.append({"metrica": c["metrica"], "contra": alvo, "op": c["op"], "valor": c["valor"], "observado": obs,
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
            v_ = vs.carregar(dono)
            # a ficha diz contra quem vale: padrão a base; ``contra = "controle"`` na [hipotese] manda comparar com o
            # controle, e ``compara_com = <id>`` com outra versão (quando a base não é quem isola o efeito)
            alvo = v_.hipotese.get("compara_com") or (v_.controle if v_.hipotese.get("contra") == "controle" else v_.base)
            if alvo == contra:
                ver = veredito(con, rid, dono, contra, {a: pa, b: pb})
                break
        return {
            "rodada": rid, "estado_da_rodada": r["estado"], "a": a, "b": b,
            "metricas": {a: ma, b: mb}, "delta_a_menos_b": deltas, "placar_do_juiz": pl, "juizes": metricas.resumo_do_juiz(con, rid, a, b),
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
    r = c.get("juizes")
    if r:
        linhas.append(f"juízes: {', '.join(r['juizes'])}")
        for j, x in r["por_juiz"].items():
            linhas.append(f"  {j}: {a} {x['vitorias_a']} × {x['vitorias_b']} {b} (empates {x['empates']}, n={x['n']}, taxa de {a} {x['taxa_a']})")
        k = r["concordancia"]
        linhas.append("  concordância entre juízes: " + (f"{k['taxa']} ({k['concordam']} de {k['n_pares']} pares)" if k else "não medida (um juiz só)"))
        for nome, x in (("consenso", r["consenso"]), ("equilibrado por tamanho", r["equilibrado"])):
            linhas.append(f"  placar {nome}: " + (f"taxa de {a} {x['taxa_a']} (n={x['n']}, IC95 {x['ic95_a']})" if x else "sem pares"))
        vi = r["vies_de_comprimento"]["geral"]
        linhas.append("  viés de comprimento (vencedor é o mais curto): " + (f"{vi['taxa']} (n={vi['n']})" if vi else "não medido"))
    v = c["veredito_da_ficha"]
    if v:
        linhas += ["", f"ficha de {v['dono']} (contra {v['contra']}): {v['resultado']}"]
        linhas += [f"  - {x['metrica']} (contra {x['contra']}) {x['op']} {x['valor']}: observado {x['observado']} -> {x['ok']}" for x in v["confirma_se"] + v["refuta_se"]]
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
