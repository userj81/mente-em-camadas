"""Monta dados/cena.json a partir dos conceitos e do que a Rede real devolveu (dados/turnos.json).
Reconstrói quem foi tocado no pulso pela mesma regra do rede.ex: sementes + os 8 primeiros do grupo de cada semente."""
import json, pathlib, sys
raiz = pathlib.Path(__file__).resolve().parent
conc = json.loads((raiz.parent.parent / "conceitos" / "conceitos-v2.json").read_text())
itens = conc.get("conceitos") or conc.get("itens")
ids = [i["palavra"] for i in itens]
grupo = [i.get("grupo") or i.get("carga", {}).get("emocao", "geral") for i in itens]
por_grupo = {}
for p, g in zip(ids, grupo):
    por_grupo.setdefault(g, []).append(p)
turnos = json.loads((raiz / "dados" / "turnos.json").read_text())
saida = {"ids": ids, "grupos": grupo, "turnos": []}
restos = {}
for t in turnos["turnos"]:
    sem = t["sementes"]
    tocados = {k: "turno anterior" for k in restos if k not in sem}
    for s in sem:
        tocados[s] = None
    for s in sem:
        g = grupo[ids.index(s)]
        for v in por_grupo[g][:8]:
            if v != s and v not in sem:
                tocados.setdefault(v, s)
    cand = {c["id"]: c for c in t["rede"]["candidatos_jev"]}
    # persistência do rede.ex: diretos que passaram ficam para o turno seguinte com a × 0,15 se ≥ 0,05
    restos = {c["id"]: c["ativacao"] for c in t["rede"]["candidatos_jev"]
              if c["via"] == "direto" and c["ativacao"] * 0.15 >= 0.05}
    saida["turnos"].append({
        "texto": t["texto"], "sementes": list(sem),
        "tocados": [{"id": k, "de": v, "passa": k in cand, "a": cand[k]["ativacao"] if k in cand else 0}
                    for k, v in tocados.items()],
        "candidatos": list(t["rede"]["candidatos_jev"]),
        "avaliados": t["rede"]["avaliados"], "tempo_ms": t["rede"]["tempo_ms"],
        "humor": t["humor"],
    })
    print(t["texto"], "reconstruído", len(tocados), "· Rede disse", t["rede"]["avaliados"],
          "· candidatos fora dos tocados:", [k for k in cand if k not in tocados])
(raiz / "dados" / "cena.json").write_text(json.dumps(saida, ensure_ascii=False))
