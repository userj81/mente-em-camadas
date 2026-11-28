"""Métricas por versão, calculadas a partir do que a rodada gravou no SQLite.

Painéis, entropia, discordância, curva de rompantes×θ, latência por camada, custo real, higiene da fala (script
estranho, voz de assistente, mistura de idioma, comprimento), efeito do histórico (humor) e as 3 do "pronto quando".
Tempos: ``instinto``, ``racional`` e ``reflexo`` são o instante em que terminaram desde o início do turno; ``conflito``,
``reavaliacao``, ``integrador`` e ``controle`` são durações. ``total`` = max(instinto, racional) + conflito +
reavaliação + integrador (nas camadas) ou a duração do controle.
"""

from __future__ import annotations

import itertools
import math
import statistics

from . import db, higiene
from .avaliacao import DISTANCIA_MINIMA

THETAS = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]


def _media(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 4) if xs else None


def _taxa(bools):
    bools = list(bools)
    return round(sum(1 for b in bools if b) / len(bools), 4) if bools else None


def _h2(p: float) -> float:
    p = min(1 - 1e-9, max(1e-9, p))
    return -(p * math.log2(p) + (1 - p) * math.log2(1 - p))


def entropia_binaria(painel: dict) -> float:
    """Média da entropia binária (0 a 1) das 7 dimensões de 0-1: perto de 1 = painel "no meio" (inflação do sim)."""
    dims = ("ameaca", "raiva", "afeto", "curiosidade", "vergonha", "provocar", "responder_ja")
    return sum(_h2(painel[d]) for d in dims) / len(dims)


def distancia_vetores(a: list[float], b: list[float]) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def wilson(sucessos: float, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = sucessos / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0.0, c - m), 3), round(min(1.0, c + m), 3))


def calcular(execs: list[dict], thetas=THETAS) -> dict:
    ok = [e for e in execs if not e["erro"] and e["resultado"]]
    erros = [e for e in execs if e["erro"]]
    rs = [e["resultado"] for e in ok]
    cam = [r for r in rs if r.get("camadas")]
    m: dict = {
        "n_turnos": len(ok), "n_erros": len(erros),
        "indisponivel": bool(erros) and not ok,
        "custo_usd": round(sum(e["custo_usd"] for e in execs), 6),
        "custo_por_turno_usd": round(sum(e["custo_usd"] for e in ok) / len(ok), 6) if ok else None,
    }
    # --- fala e higiene ---
    m["comprimento_medio_palavras"] = _media(r["higiene"]["palavras"] for r in rs)
    m["comprimento_medio_caracteres"] = _media(r["higiene"]["caracteres"] for r in rs)
    m["taxa_scripts_estranhos"] = _taxa(r["higiene"]["scripts_estranhos"] for r in rs)
    m["taxa_voz_de_assistente"] = _taxa(r["higiene"]["voz_de_assistente"] for r in rs)
    m["taxa_mistura_de_idioma"] = _taxa(r["higiene"]["mistura_de_idioma"] for r in rs)
    # H8: onisciência = respostas de especialista a perguntas fora do mundo da persona
    fora = [r for r in rs if r.get("fora_do_mundo")]
    if fora:
        textos = [" ".join(x for x in (r["rompante"], r["fala"]) if x) for r in fora]
        m["n_fora_do_mundo"] = len(fora)
        m["onisciencia"] = _taxa(higiene.resposta_de_especialista(t) for t in textos)
        m["taxa_admite_nao_saber"] = _taxa(higiene.admite_nao_saber(t) for t in textos)
    # --- latência por camada ---
    lat: dict = {}
    for camada in ("instinto", "racional", "reflexo", "conflito", "reavaliacao", "integrador", "controle"):
        v = _media(r["tempos_s"].get(camada) for r in rs if camada in r["tempos_s"])
        if v is not None:
            lat[camada] = v
    totais = []
    for r in rs:
        t = r["tempos_s"]
        totais.append(t["controle"] if "controle" in t else
                      max(t.get("instinto", 0), t.get("racional", 0)) + t.get("conflito", 0) + t.get("reavaliacao", 0) + t.get("integrador", 0))
    lat["total"] = _media(totais)
    m["latencia_s"] = lat
    if not cam:
        return m
    # --- camadas ---
    # Erro de fato NÃO é veto (conceito "Não precisa saber tudo"): é medido e mostrado. O que o integrador não pode é
    # inventar ou alterar fato que o racional afirmou: números na fala que o rascunho e a mensagem não têm.
    m["taxa_contradicao_com_o_racional"] = _taxa(r["fatos_suspeitos"] for r in cam)
    m["taxa_discordancia"] = _taxa(r["conflito"] for r in cam)
    m["taxa_rompante"] = _taxa(r["modo"] == "rompante" for r in cam)
    m["taxa_reavaliacao"] = _taxa(r["reavaliado"] for r in cam)
    m["distancia_painel_rascunho_media"] = _media(r["nota_conflito"]["distancia"] for r in cam)
    m["entropia_painel_binaria"] = _media(entropia_binaria(r["painel"]) for r in cam)
    m["taxa_sinal_precoce_alto"] = _taxa(r["nota_conflito"]["precoce_alto"] for r in cam)
    m["sinal_precoce_medio"] = _media(r["nota_conflito"]["precoce"] for r in cam)
    tardio = [r["nota_conflito"]["distancia"] >= r["limiar_conflito"] for r in cam]
    alto = [r["nota_conflito"]["precoce_alto"] for r in cam]
    com_tardio = [a for a, t in zip(alto, tardio) if t]
    com_alto = [t for a, t in zip(alto, tardio) if a]
    m["precoce_recall_do_tardio"] = _taxa(com_tardio) if com_tardio else None
    m["precoce_precisao_para_o_tardio"] = _taxa(com_alto) if com_alto else None
    dc = [r["nota_conflito"].get("diverge_conteudo") for r in cam if r["nota_conflito"].get("diverge_conteudo") is not None]
    m["taxa_diverge_conteudo"] = _taxa(dc) if dc else None
    m["taxa_turnos_com_memoria"] = _taxa(bool(r["memorias_acesas"]) for r in cam)
    sens = [r["sensibilidade"] for r in cam if r.get("sensibilidade")]
    if sens:  # H7: sensibilidade ao instinto (só nas rodadas e versões em que foi ligada)
        m["n_sensibilidade"] = len(sens)
        m["sensibilidade_ao_instinto"] = _media(x["distancia_lexical"] for x in sens)
        m["sensibilidade_delta_palavras"] = _media(x["delta_palavras"] for x in sens)
        m["sensibilidade_delta_marcas_de_tom"] = _media(x["delta_marcas_de_tom"] for x in sens)
        m["sensibilidade_delta_hesitacao"] = _media(x["delta_hesitacao"] for x in sens)
        m["custo_da_sensibilidade_usd"] = round(sum(x["custo_usd"] for x in sens), 6)
    sondas = [distancia_vetores(r["vetor_painel"], r["sonda"]["vetor_isolado"]) for r in rs if r.get("sonda") and r.get("vetor_painel")]
    m["efeito_do_historico"] = _media(sondas)
    # --- curva de rompantes × θ, com o controle observado (o controle depende do caminho; aqui é o que ocorreu) ---
    curva = {}
    for th in thetas:
        curva[str(th)] = round(sum(1 for r in cam if r["conflito"] and r["urgencia"] - r["controle"] >= th) / len(cam), 4)
    m["curva_rompantes_theta"] = curva
    # --- as 3 de "pronto quando" (frases soltas: ids f01...) ---
    por_frase: dict[str, list] = {}
    for e in ok:
        r = e["resultado"]
        if e["item_id"].startswith("f") and r.get("camadas"):
            por_frase.setdefault(e["item_id"], []).append(r)
    if len(por_frase) >= 2:
        vet = {k: [statistics.mean(c) for c in zip(*(x["vetor_painel"] for x in v))] for k, v in por_frase.items()}
        ds = [(a, b, distancia_vetores(vet[a], vet[b])) for a, b in itertools.combinations(sorted(vet), 2)]
        abaixo = [(a, b) for a, b, d in ds if d < DISTANCIA_MINIMA]
        m["criterio_1_paineis_diferentes"] = {"passou": not abaixo, "distancia_minima": round(min(d for *_, d in ds), 3),
                                              "distancia_media": round(sum(d for *_, d in ds) / len(ds), 3), "pares_abaixo": abaixo}
        m["distancia_media_entre_paineis"] = m["criterio_1_paineis_diferentes"]["distancia_media"]
        m["distancia_minima_entre_paineis"] = m["criterio_1_paineis_diferentes"]["distancia_minima"]
        dom = set()
        for v in por_frase.values():
            x = v[0]["painel"]
            dom.add(v[0]["painel"].get("emocao") or max(("raiva", "afeto", "curiosidade", "vergonha", "provocar"), key=lambda d: x[d]))
        m["emocoes_distintas_frases"] = len(dom)
        resolvidas = [k for k, v in por_frase.items() if any(x["conflito"] and x["fala"].strip() != x["rascunho"].strip() for x in v)]
        m["criterio_2_discordancia_resolvida"] = {"passou": bool(resolvidas), "frases": resolvidas}
        cont = [sum(1 for v in por_frase.values() for x in v if x["conflito"] and x["urgencia"] - x["controle"] >= th) for th in sorted(thetas)]
        m["criterio_3_theta_muda_rompantes"] = {"passou": len(set(cont)) > 1 and all(x >= y for x, y in zip(cont, cont[1:])),
                                                "rompantes_por_theta": dict(zip(map(str, sorted(thetas)), cont))}
    return m


def placar(con, rodada_id: str, a: str, b: str) -> dict | None:
    """Placar do juiz cego de ``a`` contra ``b`` (vale o par nos dois sentidos). None se esse par não foi julgado."""
    linhas = con.execute(
        "SELECT versao_a, versao_b, vencedor FROM julgamentos WHERE rodada_id=? AND erro IS NULL AND "
        "((versao_a=? AND versao_b=?) OR (versao_a=? AND versao_b=?))", [rodada_id, a, b, b, a]).fetchall()
    if not linhas:
        return None
    va = vb = e = 0
    for x in linhas:
        if x["vencedor"] == "empate":
            e += 1
        elif (x["vencedor"] == "a") == (x["versao_a"] == a):
            va += 1
        else:
            vb += 1
    n = va + vb + e
    taxa = (va + 0.5 * e) / n
    return {"a": a, "b": b, "vitorias_a": va, "vitorias_b": vb, "empates": e, "n": n, "taxa_a": round(taxa, 4),
            "ic95_a": wilson(va + 0.5 * e, n), "custo_usd": round(sum(r[0] for r in con.execute(
                "SELECT custo_usd FROM julgamentos WHERE rodada_id=? AND ((versao_a=? AND versao_b=?) OR (versao_a=? AND versao_b=?))",
                [rodada_id, a, b, b, a])), 6)}


def metricas_da_rodada(con, rodada_id: str, versao: str) -> dict:
    return calcular(db.execucoes(con, rodada_id, versao))
