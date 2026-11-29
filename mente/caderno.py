"""Caderno de observação: ``saidas/caderno-<rodada>.md``, legível, uma seção por situação.

Em cada situação, por versão: situação -> (memória viva e banco de conceitos: candidatas, escolhidas e abas em foco) ->
o que SENTIU (painel, humor antes e depois, memórias que acenderam) -> o que
FEZ (reflexo, modo, rompante, autocorreção) -> o que DISSE -> por que (conflito, urgência, θ) -> custo e latência.
É o registro que vai para ``docs/resultados/`` depois de cada rodada (copie o arquivo; ``saidas/`` fica fora do git).
Modelo indisponível ou erro de provedor aparecem aqui, na situação em que ocorreram.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import db, higiene, metricas

AUTOCORRECAO = re.compile(r"quer dizer|n[ãa]o [ée] isso|desculpa,? n[ãa]o", re.I)
DIMS = ("ameaca", "raiva", "afeto", "curiosidade", "vergonha", "provocar", "responder_ja")


COLUNAS_DAS_SINAPSES = (
    ("sinapses_pesos_reforcados_por_turno", "pesos reforçados por turno"),
    ("sinapses_pesos_no_fim", "pesos no fim"),
    ("sinapses_maior_peso_no_fim", "maior peso no fim"),
    ("sinapses_abas_carregadas_por_turno", "abas com ativação carregada"),
    ("sinapses_abas_associadas_por_turno", "abas empurradas por peso"),
    ("sinapses_abafadas_por_turno", "zerados pela inibição"),
    ("sinapses_cortadas_pelo_limiar_por_turno", "cortadas pelo limiar"),
    ("sinapses_taxa_abas_diferentes_das_fixas", "turnos com abas diferentes das fixas"),
    ("sinapses_taxa_abas_mudadas_pela_historia", "mudadas pelo histórico"),
    ("sinapses_taxa_abas_mudadas_pela_historia_nos_retornos", "mudadas pelo histórico nos retornos"),
)


def _painel(p: dict) -> str:
    dims = ", ".join(f"{d} {p[d]:.2f}" for d in DIMS)
    emo = f"emoção {p['emocao']}; " if p.get("emocao") else ""
    intu = f"; intuição {p['intuicao']}" if p.get("intuicao") else ""
    return f"{emo}{dims}; valência {p['valencia']:.1f}, excitação {p['excitacao']:.1f}; reflexo {p['reflexo']} ({p['reflexo_prob']:.2f}){intu}"


NOS_CADERNOS = 6  # pares reforçados e associações mostrados por turno
PECAS = (("hebb", "reforço (Hebb)"), ("persistencia", "persistência"), ("inibicao", "inibição"), ("disparo", "limiar de disparo"))


def _diferenca(d: dict) -> str:
    partes = [f"{nome} {', '.join(d[c])}" for c, nome in (("entraram", "entraram"), ("sairam", "saíram")) if d[c]]
    return "; ".join(partes) or "nenhuma"


def _aprendizado(s: dict) -> list[str]:
    """H14: o que os turnos anteriores trouxeram, o que se reforçou agora e que abas mudaram por isso."""
    pecas = s["pecas"]
    L = [f"- **sinapses que aprendem**: {', '.join(nome for c, nome in PECAS if pecas[c]) or 'nenhuma'}"]
    if pecas["persistencia"]:
        abas = "; ".join(f"{a['chave']} resto {a['carregada']:.2f} (na mensagem {a['mensagem']:.2f}, final {a['ativacao']:.2f})"
                         for a in s["abas"] if a["carregada"]) or "nenhuma aba"
        L.append(f"- **ativação carregada de turnos anteriores** ({s['n_carregadas']} itens): {abas}")
    if pecas["hebb"]:
        usadas = "; ".join(f"{a['chave']} ← {a['com']} (peso {a['peso']:.2f}, empurrão {a['empurrao']:.2f})"
                           for a in s["associadas"][:NOS_CADERNOS]) or "nenhuma"
        L.append(f"- **associações aprendidas que empurraram** ({s['n_associadas']}): {usadas}")
        L.append("- **abas empurradas por peso aprendido**: "
                 + (", ".join(a["chave"] for a in s["abas"] if a["associada"]) or "nenhuma"))
        novos = "; ".join(f"{x['a']} ↔ {x['b']} {x['antes']:.2f} → {x['depois']:.2f}" for x in s["reforcadas"][:NOS_CADERNOS])
        L.append(f"- **pesos reforçados neste turno** ({s['n_reforcadas']}; guardados {s['n_pesos']}, maior "
                 f"{s['maior_peso']:.2f}): {novos or 'nenhum'}")
    if pecas["inibicao"] or pecas["disparo"]:
        L.append(f"- **inibição e limiar**: zerados pela inibição {s['n_abafadas']} (seriam abas: "
                 f"{', '.join(s['abafadas']) or 'nenhuma'}); abaixo do limiar que seriam abas: "
                 f"{', '.join(s['cortadas_pelo_limiar']) or 'nenhuma'}")
    L.append(f"- **abas que mudaram contra as ligações fixas**: {_diferenca(s['contra_as_fixas'])}")
    L.append(f"- **abas que mudaram por causa dos turnos anteriores**: {_diferenca(s['pela_historia'])}")
    return L


def _sinapses(r: dict) -> list[str]:
    """Candidatas de memória com as notas, as escolhidas, as abas em foco, o que as sinapses aprendidas fizeram e o
    painel antes e depois das abas."""
    L: list[str] = []
    if r.get("retorno_ao_turno"):
        L.append(f"- **retorno** ao assunto do turno {r['retorno_ao_turno']}")
    busca = r.get("memoria_busca")
    if busca:
        cands = "; ".join(f"{c['id']} (cosseno {c['cosseno']:.2f}, nota {c['nota']:.2f})" for c in busca["candidatas"]) or "nenhuma"
        L.append(f"- **candidatas de memória**: {cands}")
        nenhuma = f"; opção “nenhuma” {busca['nenhuma']:.2f}" if busca.get("nenhuma") is not None else ""
        L.append(f"- **escolhidas pelo Jev** (limiar {busca['limiar']}): {', '.join(busca['escolhidas']) or 'nenhuma'}{nenhuma}")
    if "abas" in r:
        abas = "; ".join(
            f"{a['tipo']} “{a['texto'][:60]}” ({a['sentimento']}; ativação {a['ativacao']:.2f} × intensidade "
            f"{a['intensidade']:.2f} = {a['pontuacao']:.2f}; via {a['via']})" for a in r["abas"]) or "nenhuma"
        L.append(f"- **abas em foco**: {abas}")
        if "sinapses" in r:
            L += _aprendizado(r["sinapses"])
        if r["abas"]:
            L.append(f"- **painel antes das abas**: {_painel(r['painel_antes_das_abas'])}")
            L.append(f"- **painel depois das abas**: {_painel(r['painel_depois_das_abas'])}")
    if r.get("memorias_esperadas") is not None:
        L.append(f"- **gabarito de memória**: {', '.join(r['memorias_esperadas']) or 'nenhuma lembrança deveria acender'}")
    return L


def _secao(e: dict) -> list[str]:
    r = e["resultado"]
    L = [f"#### {e['versao_id']}"]
    if e["erro"]:
        return L + [f"- **modelo indisponível ou erro de provedor**: {e['erro']}", ""]
    t = r["tempos_s"]
    lat = ", ".join(f"{k} {v:.2f}s" for k, v in t.items())
    if not r.get("camadas"):
        esp = " (onisciência: resposta de especialista fora do mundo da persona)" if r.get("fora_do_mundo") and higiene.resposta_de_especialista(r["fala"]) else ""
        return L + ["- **sentiu**: (controle de persona única: sem camadas, emoção só por prompt)",
                    f"- **fez**: {'rompante' if r['rompante'] else 'sem rompante'}",
                    f"- **disse**: {r['rompante'] + ' ' if r['rompante'] else ''}{r['fala']}",
                    f"- **custo e latência**: US$ {r['custo_usd']:.6f}; {lat}" + (f"  \n- **alertas**: {esp.strip(' ()')}" if esp else ""), ""]
    mem = "; ".join(f"{m['id']} ({m['texto'][:60]}…)" for m in r["memorias_acesas"]) or "nenhuma"
    humor = ""
    if r.get("humor_antes"):
        d = r.get("humor_depois") or r["humor_antes"]
        humor = f" · humor antes (val {r['humor_antes'][0]:+.2f}, exc {r['humor_antes'][1]:+.2f}) -> depois (val {d[0]:+.2f}, exc {d[1]:+.2f})"
    n = r["nota_final"]
    reav = ""
    if r.get("reavaliacao"):
        ra = r["reavaliacao"]
        reav = f"; reavaliação ({ra['modo']})" + (f", releitura: “{ra['releitura']}”" if ra.get("releitura") else "") + (
            f", distância nova {ra['distancia_nova']}" if "distancia_nova" in ra else "")
    h = r["higiene"]
    alertas = [x for x in (("script estranho " + "".join(h["scripts_estranhos"])) if h["scripts_estranhos"] else "",
                           ("voz de assistente " + "/".join(h["voz_de_assistente"])) if h["voz_de_assistente"] else "",
                           "mistura de idioma" if h["mistura_de_idioma"] else "",
                           ("contradição com o racional (números fora do rascunho: " + ",".join(r["fatos_suspeitos"]) + ")") if r["fatos_suspeitos"] else "",
                           "resposta de especialista a pergunta fora do mundo da persona (onisciência)" if r.get("fora_do_mundo") and higiene.resposta_de_especialista(" ".join(x for x in (r["rompante"], r["fala"]) if x)) else "") if x]
    sens = r.get("sensibilidade")
    sens_txt = []
    if sens:
        sens_txt = [f"- **sensibilidade ao instinto (H7)**: com painel neutro diria “{sens['fala_neutra']}”; distância lexical {sens['distancia_lexical']}, "
                    f"Δ palavras {sens['delta_palavras_assinado']:+d}, Δ marcas de tom {sens['delta_marcas_de_tom']}, Δ hesitação {sens['delta_hesitacao']}"]
    voz = f"; voz interior: “{r['voz_interior']}”" if r.get("voz_interior") else ""
    return L + _sinapses(r) + [
        f"- **sentiu**: {_painel(r['painel_final'])}{humor}; memórias que acenderam: {mem}{voz}",
        f"- **fez**: reflexo {r['reflexo'] or 'nenhum'}; modo {r['modo']}"
        + (f"; rompante “{r['rompante']}”" if r["rompante"] else "")
        + ("; autocorreção" if AUTOCORRECAO.search(r["fala"]) else ""),
        f"- **disse**: {r['rompante'] + ' ' if r['rompante'] else ''}{r['fala']}",
        f"- **por quê**: conflito {'sim' if r['conflito'] else 'não'} (distância {n['distancia']}, direção {n['direcao']}, sinal precoce {n['precoce']})"
        f"; urgência {r['urgencia']:.2f}; controle {r['controle']:.2f}; θ {r['theta']}{reav}",
        f"- **custo e latência**: US$ {r['custo_usd']:.6f}; {lat}" + (f"  \n- **alertas**: {'; '.join(alertas)}" if alertas else ""),
        *sens_txt,
        "",
    ]


def escrever(rodada_id: str, pasta: Path | None = None) -> Path:
    con = db.conectar()
    r = db.rodada(con, rodada_id)
    execs = db.execucoes(con, rodada_id)
    L = [f"# Caderno de observação · rodada {rodada_id}", "",
         f"- estado: **{r['estado']}** · backend {r['backend']} · bateria {r['bateria']} · repetições {r['repeticoes']} · "
         f"teto {r['teto_usd']} · custo US$ {r['custo_usd']:.6f} · juiz {r['juiz']}",
         f"- versões: {', '.join(r['versoes'])}"]
    if r["erro"]:
        L.append(f"- motivo da parada: {r['erro']}")
    if r["indisponiveis"]:
        L.append(f"- **versões puladas por modelo indisponível**: {', '.join(r['indisponiveis'])}")
    L.append("")
    grupos: dict = {}
    for e in execs:
        grupos.setdefault((e["item_id"], e["repeticao"], e["turno"]), []).append(e)
    for (item, rep, turno), es in sorted(grupos.items(), key=lambda kv: min(x["id"] for x in kv[1])):
        L += [f"### Situação: {item}, turno {turno + 1}, repetição {rep + 1}", "", f"> {es[0]['mensagem']}", ""]
        for e in es:
            L += _secao(e)
    L += ["## Resultado das métricas por versão", "", "| versão | turnos | erros | discordância | rompantes | palavras | voz de assistente | script estranho | sensibilidade ao instinto | onisciência | contradição com o racional | cópia do racional | taxa de cacoete | custo US$ |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in r["versoes"]:
        m = metricas.metricas_da_rodada(con, rodada_id, v)
        L.append(f"| {v} | {m['n_turnos']} | {m['n_erros']} | {m.get('taxa_discordancia', '-')} | {m.get('taxa_rompante', '-')} | "
                 f"{m['comprimento_medio_palavras']} | {m['taxa_voz_de_assistente']} | {m['taxa_scripts_estranhos']} | {m.get('sensibilidade_ao_instinto', '-')} | {m.get('onisciencia', '-')} | {m.get('taxa_contradicao_com_o_racional', '-')} | {m.get('copia_do_racional', '-')} | {m.get('taxa_cacoete', '-')} | {m['custo_usd']} |")
    sinapses = []
    for v in r["versoes"]:
        m = metricas.metricas_da_rodada(con, rodada_id, v)
        if any(k in m for k in ("taxa_memoria_relevante", "taxa_turnos_com_abas")):
            sinapses.append(f"| {v} | {m.get('taxa_turnos_com_memoria', '-')} | {m.get('taxa_memoria_relevante', '-')} | "
                            f"{m.get('precisao_memoria', '-')} | {m.get('taxa_turnos_com_abas', '-')} | {m.get('abas_por_turno', '-')} | "
                            f"{m.get('efeito_das_abas', '-')} | {m.get('itens_na_pauta', '-')} | {m['latencia_s'].get('total', '-')} |")
    if sinapses:
        L += ["", "## Memória, abas e pauta", "",
              "| versão | turnos com memória | memória relevante | precisão | turnos com abas | abas por turno | efeito das abas no painel | itens na pauta | latência total (s) |",
              "|---|---|---|---|---|---|---|---|---|", *sinapses]
    aprendem = []
    for v in r["versoes"]:
        m = metricas.metricas_da_rodada(con, rodada_id, v)
        if "sinapses_pesos_reforcados_por_turno" in m:
            aprendem.append("| " + " | ".join([v] + [str(m.get(k, "-")) for k, _ in COLUNAS_DAS_SINAPSES]) + " |")
    if aprendem:
        L += ["", "## Sinapses que aprendem", "",
              "| versão | " + " | ".join(nome for _, nome in COLUNAS_DAS_SINAPSES) + " |",
              "|" + "---|" * (len(COLUNAS_DAS_SINAPSES) + 1), *aprendem]
    jul = con.execute("SELECT versao_a, versao_b, COUNT(*) n FROM julgamentos WHERE rodada_id=? GROUP BY versao_a, versao_b", [rodada_id]).fetchall()
    if jul:
        L += ["", "## Placar do juiz cego", "", "| par | vitórias a | vitórias b | empates | n | taxa de a | IC95 |", "|---|---|---|---|---|---|---|"]
        for x in jul:
            p = metricas.placar(con, rodada_id, x["versao_a"], x["versao_b"])
            if p is None:
                L.append(f"| {x['versao_a']} × {x['versao_b']} | - | - | - | 0 válidos de {x['n']} | - | - |")
                continue
            L.append(f"| {p['a']} × {p['b']} | {p['vitorias_a']} | {p['vitorias_b']} | {p['empates']} | {p['n']} | {p['taxa_a']} | {p['ic95_a']} |")
        for x in jul:
            res = metricas.resumo_do_juiz(con, rodada_id, x["versao_a"], x["versao_b"])
            if not res or len(res["por_juiz"]) < 1:
                continue
            L += ["", f"### Juízes · {x['versao_a']} × {x['versao_b']}", "",
                  "| juiz | vitórias a | vitórias b | empates | n | taxa de a | viés de comprimento (vencedor mais curto) |", "|---|---|---|---|---|---|---|"]
            for j, pj in res["por_juiz"].items():
                vi = res["vies_de_comprimento"]["por_juiz"].get(j)
                L.append(f"| {j} | {pj['vitorias_a']} | {pj['vitorias_b']} | {pj['empates']} | {pj['n']} | {pj['taxa_a']} | {vi['taxa'] if vi else '-'} |")
            k = res["concordancia"]
            L.append("")
            L.append("- concordância entre juízes: " + (f"**{k['taxa']}** ({k['concordam']} de {k['n_pares']} pares)" if k else "não medida (um juiz só)"))
            for nome, pj in (("consenso (só pares em que os juízes concordam)", res["consenso"]), ("equilibrado por tamanho (razão de palavras de 0,67 a 1,5)", res["equilibrado"])):
                L.append(f"- placar {nome}: " + (f"{pj['vitorias_a']} × {pj['vitorias_b']}, empates {pj['empates']}, n {pj['n']}, taxa de a {pj['taxa_a']}, IC95 {pj['ic95_a']}" if pj else "sem pares"))
    con.close()
    destino = (pasta or db.pasta_saidas()) / f"caderno-{rodada_id}.md"
    destino.write_text("\n".join(L) + "\n", encoding="utf-8")
    return destino
