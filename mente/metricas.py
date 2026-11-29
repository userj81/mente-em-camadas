"""Métricas por versão, calculadas a partir do que a rodada gravou no SQLite.

Painéis, entropia, discordância, curva de rompantes×θ, latência por camada, custo real, higiene da fala (script
estranho, voz de assistente, mistura de idioma, comprimento), efeito do histórico (humor) e as 3 do "pronto quando".
Tempos: ``instinto``, ``racional``, ``reflexo``, ``memorias``, ``ativacao`` e ``abas`` são o instante em que terminaram
desde o início do turno; ``conflito``, ``reavaliacao``, ``integrador`` e ``controle`` são durações. ``total`` =
max(instinto, racional, voz interior, abas) + conflito + reavaliação + integrador (nas camadas) ou a duração do controle.

Memória relevante (só com gabarito, bateria ``catalogo``): acesas = memórias escolhidas ∪ memórias em foco como aba.
``taxa_memoria_relevante`` = turnos em que alguma memória do gabarito acendeu ÷ turnos com gabarito não vazio.
``precisao_memoria`` = acesas que estão no gabarito ÷ acesas, nos turnos anotados (gabarito vazio inclusive).
``taxa_memoria_relevante_nos_retornos`` é a mesma taxa só nos turnos que a bateria marca como retorno a um assunto.

Sinapses que aprendem (H14, só nas versões com alguma peça ligada). Contam do 2º turno em diante o que depende de
turnos anteriores (no 1º não há nada aprendido):
- ``sinapses_pesos_reforcados_por_turno``: pares que ganharam peso; ``sinapses_pesos_no_fim`` e
  ``sinapses_maior_peso_no_fim``: média, entre as conversas, no último turno de cada uma;
- ``sinapses_abas_carregadas_por_turno`` (2º em diante): abas em foco com ativação vinda de turnos anteriores;
- ``sinapses_abas_associadas_por_turno`` (2º em diante): abas empurradas por um peso aprendido;
- ``sinapses_abafadas_por_turno``: itens que a inibição zerou; ``sinapses_cortadas_pelo_limiar_por_turno``: itens que
  seriam abas e ficaram abaixo do limiar de disparo;
- ``sinapses_taxa_abas_diferentes_das_fixas``: turnos em que as abas não são as que as ligações fixas abririam com a
  mesma mensagem;
- ``sinapses_taxa_abas_mudadas_pela_historia`` (2º em diante; ``..._nos_retornos``): turnos em que as abas não são as
  que as mesmas peças abririam sem nada dos turnos anteriores.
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


def _memorias_acesas(r: dict) -> set[str]:
    return {x["id"] for x in r.get("memorias_acesas", [])} | {a["id"] for a in r.get("abas", []) if a["tipo"] == "memoria"}


def _mudou(diferenca: dict) -> bool:
    return bool(diferenca["entraram"] or diferenca["sairam"])


def _das_sinapses(ok: list[dict]) -> dict:
    turnos = [(e, e["resultado"]["sinapses"]) for e in ok if "sinapses" in e["resultado"]]
    if not turnos:
        return {}
    depois = [(e, s) for e, s in turnos if e["turno"] > 0]
    fim: dict = {}
    for e, s in turnos:
        chave = (e["item_id"], e["repeticao"])
        if chave not in fim or e["turno"] >= fim[chave][0]:
            fim[chave] = (e["turno"], s)
    com = lambda s, campo: sum(1 for a in s["abas"] if a[campo])  # noqa: E731
    m = {
        "sinapses_pesos_reforcados_por_turno": _media(s["n_reforcadas"] for _, s in turnos),
        "sinapses_pesos_no_fim": _media(s["n_pesos"] for _, s in fim.values()),
        "sinapses_maior_peso_no_fim": _media(s["maior_peso"] for _, s in fim.values()),
        "sinapses_abas_carregadas_por_turno": _media(com(s, "carregada") for _, s in depois),
        "sinapses_abas_associadas_por_turno": _media(com(s, "associada") for _, s in depois),
        "sinapses_abafadas_por_turno": _media(s["n_abafadas"] for _, s in turnos),
        "sinapses_cortadas_pelo_limiar_por_turno": _media(len(s["cortadas_pelo_limiar"]) for _, s in turnos),
        "sinapses_taxa_abas_diferentes_das_fixas": _taxa(_mudou(s["contra_as_fixas"]) for _, s in turnos),
        "sinapses_taxa_abas_mudadas_pela_historia": _taxa(_mudou(s["pela_historia"]) for _, s in depois),
    }
    retornos = [s for e, s in depois if e["resultado"].get("retorno_ao_turno")]
    if retornos:
        m["sinapses_taxa_abas_mudadas_pela_historia_nos_retornos"] = _taxa(_mudou(s["pela_historia"]) for s in retornos)
    return m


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
    # --- cacoete: "quer dizer" ou a mesma marca de tom no turno seguinte da mesma conversa ---
    conversas: dict = {}
    for e in ok:
        conversas.setdefault((e["item_id"], e["repeticao"]), []).append((e["turno"], e["texto"] or ""))
    cacoetes, quer_dizer = [], []
    for turnos in conversas.values():
        anterior: set = set()
        for _, txt in sorted(turnos):
            marcas = higiene.marcas(txt)
            qd = higiene.tem_quer_dizer(txt)
            quer_dizer.append(qd)
            cacoetes.append(qd or bool(marcas & anterior))
            anterior = marcas
    m["taxa_cacoete"] = _taxa(cacoetes)
    m["taxa_quer_dizer"] = _taxa(quer_dizer)
    # --- latência por camada ---
    lat: dict = {}
    for camada in ("memorias", "instinto", "racional", "voz_interior", "ativacao", "abas", "reflexo", "conflito", "reavaliacao",
                   "integrador", "controle"):
        v = _media(r["tempos_s"].get(camada) for r in rs if camada in r["tempos_s"])
        if v is not None:
            lat[camada] = v
    totais = []
    for r in rs:
        t = r["tempos_s"]
        totais.append(t["controle"] if "controle" in t else
                      max(t.get("instinto", 0), t.get("racional", 0), t.get("voz_interior", 0), t.get("abas", 0))
                      + t.get("conflito", 0) + t.get("reavaliacao", 0) + t.get("integrador", 0))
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
    anotados = [(_memorias_acesas(r), set(r["memorias_esperadas"])) for r in cam if r.get("memorias_esperadas") is not None]
    if anotados:
        com_gabarito = [bool(a & g) for a, g in anotados if g]
        acesas = sum(len(a) for a, _ in anotados)
        m["n_turnos_com_gabarito"] = len(com_gabarito)
        m["taxa_memoria_relevante"] = _taxa(com_gabarito) if com_gabarito else None
        m["precisao_memoria"] = round(sum(len(a & g) for a, g in anotados) / acesas, 4) if acesas else None
    nos_retornos = [bool(_memorias_acesas(r) & set(r["memorias_esperadas"])) for r in cam
                    if r.get("retorno_ao_turno") and r.get("memorias_esperadas")]
    if nos_retornos:
        m["taxa_memoria_relevante_nos_retornos"] = _taxa(nos_retornos)
    com_banco = [r for r in cam if "abas" in r]
    if com_banco:
        m["taxa_turnos_com_abas"] = _taxa(bool(r["abas"]) for r in com_banco)
        m["abas_por_turno"] = _media(len(r["abas"]) for r in com_banco)
        m["efeito_das_abas"] = _media(distancia_vetores(r["vetor_painel_mensagem"], r["vetor_painel"]) for r in com_banco if r["abas"])
    m.update(_das_sinapses([e for e in ok if e["resultado"].get("camadas")]))
    pautas = [r["pauta"] for r in cam if r.get("pauta")]
    if pautas:  # descritivo: quantos fatos e pontos a pauta leva (H11: a emoção seleciona e omite?)
        m["itens_na_pauta"] = _media(len(p.get("fatos", [])) + len(p.get("o_que_dizer", [])) for p in pautas)
    copias = []
    for r in cam:  # quanto da fala (sem marcas) vem das palavras do rascunho ou da pauta
        pauta = r.get("pauta") or {}
        fonte = " ".join([r["rascunho"], *pauta.get("sei", []), *pauta.get("nao_sei", [])])
        copias.append(higiene.copia_do_racional(" ".join(x for x in (r["rompante"], r["fala"]) if x), fonte))
    m["copia_do_racional"] = _media(copias)
    sens = [r["sensibilidade"] for r in cam if r.get("sensibilidade")]
    if sens:  # H7: sensibilidade ao instinto (só nas rodadas e versões em que foi ligada)
        m["n_sensibilidade"] = len(sens)
        m["sensibilidade_ao_instinto"] = _media(x["distancia_lexical"] for x in sens)
        m["sensibilidade_delta_palavras"] = _media(x["delta_palavras"] for x in sens)
        m["sensibilidade_delta_marcas_de_tom"] = _media(x["delta_marcas_de_tom"] for x in sens)
        m["sensibilidade_delta_hesitacao"] = _media(x["delta_hesitacao"] for x in sens)
        m["custo_da_sensibilidade_usd"] = round(sum(x["custo_usd"] for x in sens), 6)
    # com abas, o efeito do histórico é medido no painel só da mensagem (a sonda isolada também não tem abas)
    sondas = [distancia_vetores(r.get("vetor_painel_mensagem") or r["vetor_painel"], r["sonda"]["vetor_isolado"])
              for r in rs if r.get("sonda") and r.get("vetor_painel")]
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


FAIXA_EQUILIBRADA = (0.67, 1.5)  # razão de palavras entre as duas falas dentro da qual o par conta como de tamanho parecido


def _linhas_julgadas(con, rodada_id: str, a: str, b: str, juiz: str | None = None) -> list[dict]:
    """Julgamentos válidos do par {a, b}, normalizados: ``vencedor`` é "a", "b" ou "empate" em relação às versões pedidas."""
    q = ("SELECT j.versao_a, j.versao_b, j.vencedor, j.juiz, j.item_id, j.turno, j.repeticao, ea.texto AS ta, eb.texto AS tb "
         "FROM julgamentos j JOIN execucoes ea ON ea.id=j.execucao_a JOIN execucoes eb ON eb.id=j.execucao_b "
         "WHERE j.rodada_id=? AND j.erro IS NULL AND j.vencedor IS NOT NULL AND "
         "((j.versao_a=? AND j.versao_b=?) OR (j.versao_a=? AND j.versao_b=?))")
    args = [rodada_id, a, b, b, a]
    if juiz:
        q += " AND j.juiz=?"
        args.append(juiz)
    out = []
    for x in con.execute(q + " ORDER BY j.id", args):
        direto = x["versao_a"] == a
        if x["vencedor"] == "empate":
            v = "empate"
        else:
            v = "a" if (x["vencedor"] == "a") == direto else "b"
        ta, tb = (x["ta"], x["tb"]) if direto else (x["tb"], x["ta"])
        out.append({"juiz": x["juiz"], "chave": (x["item_id"], x["turno"], x["repeticao"]), "vencedor": v,
                    "pa": len(higiene.palavras_da_fala(ta or "")), "pb": len(higiene.palavras_da_fala(tb or ""))})
    return out


def _equilibrado(linha: dict) -> bool:
    if not linha["pa"] or not linha["pb"]:
        return False
    return FAIXA_EQUILIBRADA[0] <= linha["pa"] / linha["pb"] <= FAIXA_EQUILIBRADA[1]


def _consenso(linhas: list[dict]) -> list[dict]:
    """Pares em que dois ou mais juízes votaram e todos deram o mesmo veredito (uma linha por par)."""
    por_par: dict = {}
    for x in linhas:
        por_par.setdefault(x["chave"], []).append(x)
    return [v[0] for v in por_par.values() if len({y["juiz"] for y in v}) >= 2 and len({y["vencedor"] for y in v}) == 1]


def _contar(linhas: list[dict], a: str, b: str) -> dict | None:
    if not linhas:
        return None
    va = sum(1 for x in linhas if x["vencedor"] == "a")
    vb = sum(1 for x in linhas if x["vencedor"] == "b")
    e = len(linhas) - va - vb
    n = len(linhas)
    taxa = (va + 0.5 * e) / n
    return {"a": a, "b": b, "vitorias_a": va, "vitorias_b": vb, "empates": e, "n": n, "taxa_a": round(taxa, 4),
            "ic95_a": wilson(va + 0.5 * e, n)}


def placar(con, rodada_id: str, a: str, b: str, juiz: str | None = None, filtro: str | None = None) -> dict | None:
    """Placar do juiz cego de ``a`` contra ``b`` (vale o par nos dois sentidos). None se esse par não foi julgado.

    ``juiz``: só os votos de um juiz (padrão: todos os juízes da rodada juntos). ``filtro``: "equilibrado" (só pares cuja
    razão de palavras entre as duas falas está em 0,67 a 1,5), "consenso" (só pares em que os juízes concordam; exige
    dois ou mais juízes) ou "consenso+equilibrado"."""
    linhas = _linhas_julgadas(con, rodada_id, a, b, juiz)
    fs = (filtro or "").split("+")
    if "consenso" in fs:
        linhas = _consenso(linhas)
    if "equilibrado" in fs:
        linhas = [x for x in linhas if _equilibrado(x)]
    r = _contar(linhas, a, b)
    if r is None:
        return None
    r["custo_usd"] = round(sum(x[0] for x in con.execute(
        "SELECT custo_usd FROM julgamentos WHERE rodada_id=? AND ((versao_a=? AND versao_b=?) OR (versao_a=? AND versao_b=?))"
        + (" AND juiz=?" if juiz else ""), [rodada_id, a, b, b, a] + ([juiz] if juiz else []))), 6)
    return r


def juizes_da_rodada(con, rodada_id: str, a: str, b: str) -> list[str]:
    return sorted({x["juiz"] for x in _linhas_julgadas(con, rodada_id, a, b) if x["juiz"]})


def concordancia(con, rodada_id: str, a: str, b: str) -> dict | None:
    """Entre os pares julgados por dois ou mais juízes: fração em que todos deram o mesmo vencedor (empate conta como veredito)."""
    por_par: dict = {}
    for x in _linhas_julgadas(con, rodada_id, a, b):
        por_par.setdefault(x["chave"], []).append(x)
    multi = [v for v in por_par.values() if len({y["juiz"] for y in v}) >= 2]
    if not multi:
        return None
    ok = sum(1 for v in multi if len({y["vencedor"] for y in v}) == 1)
    por_dupla: dict = {}
    for v in multi:
        for i, x in enumerate(v):
            for y in v[i + 1:]:
                if x["juiz"] != y["juiz"]:
                    d = por_dupla.setdefault("|".join(sorted((x["juiz"], y["juiz"]))), [0, 0])
                    d[0] += x["vencedor"] == y["vencedor"]
                    d[1] += 1
    return {"n_pares": len(multi), "concordam": ok, "taxa": round(ok / len(multi), 4),
            "por_dupla": {k: round(v[0] / v[1], 4) for k, v in por_dupla.items()}}


def vies_de_comprimento(con, rodada_id: str, a: str, b: str, juiz: str | None = None) -> dict | None:
    """Fração dos pares decididos (sem empate e de tamanhos diferentes) em que o vencedor é a fala mais curta."""
    linhas = [x for x in _linhas_julgadas(con, rodada_id, a, b, juiz) if x["vencedor"] != "empate" and x["pa"] != x["pb"]]
    if not linhas:
        return None
    curtas = sum(1 for x in linhas if (x["vencedor"] == "a") == (x["pa"] < x["pb"]))
    return {"n": len(linhas), "vencedor_mais_curto": curtas, "taxa": round(curtas / len(linhas), 4)}


def resumo_do_juiz(con, rodada_id: str, a: str, b: str) -> dict | None:
    """Tudo o que a Etapa 0 mede num par: placar por juiz, concordância, placar de consenso, placar equilibrado por
    tamanho e viés de comprimento. None se o par não foi julgado."""
    juizes = juizes_da_rodada(con, rodada_id, a, b)
    if not juizes:
        return None
    return {
        "juizes": juizes,
        "por_juiz": {j: placar(con, rodada_id, a, b, juiz=j) for j in juizes},
        "concordancia": concordancia(con, rodada_id, a, b),
        "consenso": placar(con, rodada_id, a, b, filtro="consenso"),
        "equilibrado": placar(con, rodada_id, a, b, filtro="equilibrado"),
        "equilibrado_por_juiz": {j: placar(con, rodada_id, a, b, juiz=j, filtro="equilibrado") for j in juizes},
        "vies_de_comprimento": {"geral": vies_de_comprimento(con, rodada_id, a, b),
                                "por_juiz": {j: vies_de_comprimento(con, rodada_id, a, b, j) for j in juizes}},
    }


def metricas_da_rodada(con, rodada_id: str, versao: str) -> dict:
    return calcular(db.execucoes(con, rodada_id, versao))
