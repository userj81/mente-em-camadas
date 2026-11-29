"""Mede só a ativação (o que cada mensagem acende e que abas abre) em várias versões, com as mesmas mensagens.

Nenhum outro modelo é chamado: nem painel, nem racional, nem integrador, nem juiz. A amostra sai das baterias por
sorteio com semente fixa, então a mesma linha de comando mede sempre as mesmas mensagens. Cada mensagem é medida
sozinha, sem histórico: nas versões com sinapses que aprendem, o aprendizado não aparece aqui (é medido na rodada).

O relatório (markdown, em ``saidas/``) traz, por versão: conceitos acesos, as abas de cada mensagem lado a lado, a
redundância entre as abas (semelhança média, por cosseno dos embeddings das próprias abas, com o mesmo modelo para todas
as versões), conceitos distintos, tempo e custo. O resumo considera só as mensagens medidas em todas as versões.

Uso:
  python -m mente.medir_neuronios --estimar                              # custo estimado, sem rede
  python -m mente.medir_neuronios --backend gateway --teto 0.35          # mede (o teto é obrigatório fora do mock)
  python -m mente.medir_neuronios                                        # mock: só testa o encanamento
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import datetime as dt
import itertools
import json
import random
import statistics
import sys
import time
from pathlib import Path

from . import ativacao, bateria as bat, conceitos, db, estimativa, versoes as vs
from .erros import ErroMente, TetoExcedido
from .mock import TransporteMock
from .transporte import Transporte, criar_transporte, medir_custo
from .vetores import cosseno

VERSOES_PADRAO = "v8-dalva-manaus,v10-dalva-manaus,v11-dalva-manaus,v12-dalva-manaus"
BATERIA_PADRAO = "catalogo,longas"
MENSAGENS_PADRAO = 40


def amostra(bateria: str = BATERIA_PADRAO, n: int = MENSAGENS_PADRAO, semente: int = 0) -> list[dict]:
    """Até ``n`` mensagens distintas da bateria, sorteadas com ``semente`` e mantidas na ordem da bateria."""
    if n < 1:
        raise ErroMente("a amostra precisa de ao menos uma mensagem")
    todas: dict[str, str] = {}
    for item in bat.carregar(bateria):
        for t, msg in enumerate(item.turnos, 1):
            todas.setdefault(msg, f"{item.id}/{t}")
    pares = list(todas.items())
    if n < len(pares):
        pares = [pares[i] for i in sorted(random.Random(semente).sample(range(len(pares)), n))]
    return [{"origem": origem, "mensagem": msg} for msg, origem in pares]


def carregar_versoes(ids: list[str], sintetico: bool) -> list[vs.Versao]:
    """Valida tudo antes de gastar: versões com banco de conceitos e bancos rotulados (fora do mock)."""
    if not ids or len(set(ids)) != len(ids):
        raise ErroMente("informe versões diferentes, separadas por vírgula")
    carregadas = [vs.carregar(i) for i in ids]
    for v in carregadas:
        if not v.config.banco_conceitos:
            raise ErroMente(f"a versão {v.id} não tem banco de conceitos: não há ativação para medir")
        conceitos.carregar_banco(v.config.conceitos_id, sintetico_permitido=sintetico)
    return carregadas


async def _uma(transporte: Transporte, cfg, mensagem: str) -> dict:
    acesos: list[dict] = []
    with medir_custo() as medidor:
        t = time.perf_counter()
        abas, resumo = await ativacao.abrir_abas(transporte, cfg, mensagem, ao_acender=acesos.extend)
        tempo = time.perf_counter() - t
    conceitos_acesos = sorted(c["id"] for c in acesos if c["tipo"] == "conceito")  # memórias acesas não contam
    return {"abas": [{"tipo": a["tipo"], "id": a["id"], "texto": a["texto"], "ativacao": a["ativacao"]} for a in abas],
            "n_acesos": len(conceitos_acesos), "acesos": conceitos_acesos,
            "tempo_s": tempo, "custo_usd": medidor.custo, "parecidos": resumo.get("parecidos"),
            "camadas": resumo.get("camadas")}


async def redundancia(transporte: Transporte, modelo: str, abas: list[dict]) -> float | None:
    """Semelhança média entre todos os pares de abas; None com menos de duas."""
    if len(abas) < 2:
        return None
    vetores = await transporte.embedar(modelo, [a["texto"] for a in abas])
    sims = [cosseno(a, b) for a, b in itertools.combinations(vetores, 2)]
    return sum(sims) / len(sims)


async def medir(transporte: Transporte, carregadas: list[vs.Versao], mensagens: list[dict]) -> dict:
    """Uma mensagem por vez e uma versão por vez (o tempo de uma não disputa com o da outra; dentro de cada uma as
    chamadas são paralelas, como numa rodada). O teto interrompe e o que já foi medido fica."""
    configs = {v.id: copy.deepcopy(v.config) for v in carregadas}
    modelo = carregadas[0].config.modelo_embedding
    linhas: list[dict] = []
    interrompida, preparo = None, 0.0
    try:
        with medir_custo() as m_prep:
            for cfg in configs.values():  # embeddings do banco (e das mensagens, na busca por vetor) antes do relógio
                await ativacao.aquecer(transporte, cfg, [m["mensagem"] for m in mensagens])
        preparo = m_prep.custo
        for m in mensagens:
            linha = {**m, "versoes": {}}
            linhas.append(linha)
            for vid, cfg in configs.items():
                try:
                    r = await _uma(transporte, cfg, m["mensagem"])
                    r["redundancia"] = await redundancia(transporte, modelo, r["abas"])
                except TetoExcedido:
                    raise
                except ErroMente as e:
                    r = {"erro": f"{type(e).__name__}: {str(e)[:200]}"}
                linha["versoes"][vid] = r
    except TetoExcedido as e:
        interrompida = str(e)
    return {"linhas": linhas, "interrompida": interrompida, "preparo_usd": preparo, "custo_total_usd": transporte.custo_total}


# ---------------- resumo ----------------
def _media(xs) -> float | None:
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def comparaveis(medida: dict, ids: list[str]) -> list[dict]:
    """As mensagens medidas sem erro em todas as versões: só elas entram no resumo."""
    return [l for l in medida["linhas"] if all(i in l["versoes"] and "erro" not in l["versoes"][i] for i in ids)]


def resumir(medida: dict, carregadas: list[vs.Versao]) -> dict:
    ids = [v.id for v in carregadas]
    linhas = comparaveis(medida, ids)
    saida = {}
    for v in carregadas:
        rs = [l["versoes"][v.id] for l in linhas]
        erros = sum(1 for l in medida["linhas"] if "erro" in l["versoes"].get(v.id, {}))
        r = {"mensagens": len(rs), "erros": erros}
        if rs:
            tempos = [x["tempo_s"] for x in rs]
            na_base = [(l["versoes"][v.base]["abas"], l["versoes"][v.id]["abas"]) for l in linhas] if v.base in ids else []
            total_base = sum(len(b) for b, _ in na_base)
            comuns = sum(len({(a["tipo"], a["id"]) for a in b} & {(a["tipo"], a["id"]) for a in n}) for b, n in na_base)
            r.update(
                acesos_media=_media(x["n_acesos"] for x in rs),
                acesos_min=min(x["n_acesos"] for x in rs), acesos_max=max(x["n_acesos"] for x in rs),
                abas_media=_media(len(x["abas"]) for x in rs),
                redundancia=_media(x["redundancia"] for x in rs),
                mensagens_com_duas_abas=sum(1 for x in rs if x["redundancia"] is not None),
                distintos_nas_abas=len({(a["tipo"], a["id"]) for x in rs for a in x["abas"]}),
                distintos_acesos=len({c for x in rs for c in x["acesos"]}),
                base=v.base if na_base else None, comuns_com_a_base=comuns / total_base if total_base else None,
                tempo_mediana_s=statistics.median(tempos), tempo_max_s=max(tempos),
                custo_total_usd=sum(x["custo_usd"] for x in rs), custo_por_mensagem_usd=_media(x["custo_usd"] for x in rs),
                corte_parecidos=next((x["parecidos"]["corte"] for x in rs if x["parecidos"]), None),
                abafados_media=_media(x["parecidos"]["n_abafados"] for x in rs if x["parecidos"]),
                temas_media=_media(len(x["camadas"]["acesos"]) for x in rs if x["camadas"]),
                neuronios_media=_media(x["camadas"]["neuronios"] for x in rs if x["camadas"]),
            )
        saida[v.id] = r
    return saida


# ---------------- relatório ----------------
LINHAS_DO_RESUMO = (
    ("mensagens", "mensagens no resumo", "d"), ("erros", "mensagens com erro", "d"),
    ("acesos_media", "conceitos acesos por mensagem (média)", ".1f"), ("acesos_min", "acesos: mínimo", "d"),
    ("acesos_max", "acesos: máximo", "d"), ("abas_media", "abas por mensagem", ".2f"),
    ("redundancia", "redundância: semelhança média entre as abas", ".3f"),
    ("mensagens_com_duas_abas", "mensagens com 2 abas ou mais (base da redundância)", "d"),
    ("distintos_nas_abas", "conceitos distintos que ocuparam abas", "d"),
    ("distintos_acesos", "conceitos distintos acesos", "d"),
    ("base", "versão de base medida junto", "s"), ("comuns_com_a_base", "abas da base também abertas aqui", ".0%"),
    ("tempo_mediana_s", "tempo por mensagem, mediana (s)", ".2f"), ("tempo_max_s", "tempo máximo (s)", ".2f"),
    ("custo_por_mensagem_usd", "custo por mensagem (US$)", ".6f"), ("custo_total_usd", "custo das mensagens do resumo (US$)", ".5f"),
    ("corte_parecidos", "corte de semelhança da inibição", ".3f"), ("abafados_media", "abafados por mensagem", ".2f"),
    ("temas_media", "temas acesos por mensagem", ".2f"), ("neuronios_media", "neurônios consultados nas camadas", ".0f"),
)


def _celula(texto: str) -> str:
    return texto.replace("|", "\\|").replace("\n", " ")


def _tabela(cabecalho: list[str], linhas: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(cabecalho) + " |", "|" + "---|" * len(cabecalho),
            *("| " + " | ".join(_celula(c) for c in l) + " |" for l in linhas)]


def _nomes(ids: list[str]) -> dict[str, str]:
    """O prefixo da versão (v8, v10...) quando ele basta para distinguir; senão o id inteiro."""
    curtos = [i.split("-")[0] for i in ids]
    return dict(zip(ids, curtos if len(set(curtos)) == len(ids) else ids))


def relatorio(medida: dict, carregadas: list[vs.Versao], parametros: dict, sintetico: bool) -> str:
    ids = [v.id for v in carregadas]
    nome = _nomes(ids)
    resumo = resumir(medida, carregadas)
    L = [f"# Medição da ativação · {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}", ""]
    if sintetico:
        L += ["**Backend mock: todos os números abaixo são sintéticos. Servem só para testar o encanamento.**", ""]
    if medida["interrompida"]:
        L += [f"**Medição interrompida pelo teto de custo:** {medida['interrompida']}", ""]
    L += [f"- backend: {parametros['backend']}; teto: {parametros['teto'] if parametros['teto'] is not None else 'sem teto'}",
          f"- amostra: {parametros['mensagens']} mensagens da bateria `{parametros['bateria']}`, semente {parametros['semente']}",
          f"- versões: {', '.join(ids)}",
          f"- modelo dos neurônios: {', '.join(sorted({v.config.modelo_instinto for v in carregadas}))}; "
          f"modelo de embedding: {carregadas[0].config.modelo_embedding}",
          f"- custo total: US$ {medida['custo_total_usd']:.5f} (inclui preparo, US$ {medida['preparo_usd']:.5f}, e os embeddings "
          "da redundância)"]
    if any(v.config.sinapses_ligadas for v in carregadas):
        L.append("- mensagens medidas soltas: nas versões com sinapses que aprendem não há turno anterior para carregar")
    L += ["", "## Resumo por versão", ""]
    linhas = []
    for chave, rotulo, formato in LINHAS_DO_RESUMO:
        valores = [resumo[i].get(chave) for i in ids]
        if all(x is None for x in valores):
            continue
        linhas.append([rotulo] + ["-" if x is None else nome.get(x, x) if formato == "s" else format(x, formato) for x in valores])
    L += _tabela(["medida"] + [nome[i] for i in ids], linhas)

    def abas(r: dict | None) -> str:
        if r is None:
            return "não medida"
        if "erro" in r:
            return "erro: " + r["erro"]
        return ", ".join(f"{a['texto'][:50]} ({a['ativacao']:.2f})" for a in r["abas"]) or "nenhuma"

    L += ["", "## Abas por mensagem, lado a lado", ""]
    L += _tabela(["mensagem"] + [nome[i] for i in ids],
                 [[f"{l['origem']}: {l['mensagem']}"] + [abas(l["versoes"].get(i)) for i in ids] for l in medida["linhas"]])
    for campo, titulo, formatar in (
        ("camadas", "Temas acesos (camadas)",
         lambda x: ", ".join(f"{g['grupo']} ({g['chance']:.2f})" for g in x["acesos"]) or "nenhum"),
        ("parecidos", "Abafados por semelhança (até 10 por mensagem)",
         lambda x: "; ".join(f"{a['conceito']} por {a['por']} ({a['semelhanca']:.3f})" for a in x["abafados"]) or "nenhum"),
    ):
        com = [i for i in ids if any(l["versoes"].get(i, {}).get(campo) for l in medida["linhas"])]
        if com:
            L += ["", f"## {titulo}", ""]
            L += _tabela(["mensagem"] + [nome[i] for i in com],
                         [[l["origem"]] + [formatar(r[campo]) if (r := l["versoes"].get(i, {})).get(campo) else "-" for i in com]
                          for l in medida["linhas"]])
    return "\n".join(L) + "\n"


# ---------------- estimativa ----------------
async def _estimar(carregadas: list[vs.Versao], mensagens: list[dict], tab: dict) -> dict:
    por_versao, sem_preco = {}, set()
    for v in carregadas:
        t = TransporteMock()
        cfg = copy.deepcopy(v.config)
        estimativa.teto_de_chamadas(cfg)
        for m in mensagens:
            await ativacao.abrir_abas(t, cfg, m["mensagem"])
        decisoes = [c for c in t.registro if c["tipo"] == "decidir"]
        custo, faltam = estimativa.custo_do_registro(decisoes, tab, cfg)
        sem_preco |= faltam
        textos = []  # embeddings que a versão pede (calculados aqui, estejam ou não no cache do mock)
        if cfg.conceitos_busca == "embedding" or cfg.abas_inibir_parecidos:
            textos += conceitos.ler_lista(cfg.conceitos_id)
        if cfg.conceitos_busca == "embedding":
            textos += [x for m in mensagens for x in ativacao.textos_das_consultas(cfg, m["mensagem"])]
        emb, faltam = estimativa.custo_do_registro([{"tipo": "embedar", "modelo": cfg.modelo_embedding, "textos": textos}]
                                                   if textos else [], tab, cfg)
        sem_preco |= faltam
        por_versao[v.id] = {"chamadas": len(decisoes), "decisoes_usd": round(custo, 5), "embeddings_usd": round(emb, 6),
                            "total_usd": round(custo + emb, 5), "por_mensagem_usd": round((custo + emb) / len(mensagens), 6)}
    return {"mensagens": len(mensagens), "por_versao": por_versao,
            "total_usd": round(sum(x["total_usd"] for x in por_versao.values()), 4),
            "modelos_sem_preco_na_tabela": sorted(sem_preco),
            "observacao": "teto de chamadas (camadas com todos os temas permitidos acesos); os embeddings da redundância "
                          "são desprezíveis e não entram"}


def estimar(versoes: list[str], bateria: str = BATERIA_PADRAO, n: int = MENSAGENS_PADRAO, semente: int = 0,
            caminho_precos: str = "precos.toml") -> dict:
    """Custo estimado da medição, sem rede."""
    carregadas = carregar_versoes(versoes, sintetico=True)
    return asyncio.run(_estimar(carregadas, amostra(bateria, n, semente), estimativa.precos(caminho_precos)))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.medir_neuronios",
                                description="Mede só a ativação de várias versões nas mesmas mensagens.")
    p.add_argument("--versoes", default=VERSOES_PADRAO, help="ids separados por vírgula")
    p.add_argument("--bateria", default=BATERIA_PADRAO)
    p.add_argument("--mensagens", type=int, default=MENSAGENS_PADRAO)
    p.add_argument("--semente", type=int, default=0)
    p.add_argument("--backend", choices=["mock", "openrouter", "gateway"], default="mock")
    p.add_argument("--teto", type=float, default=None, help="teto de custo em US$ (obrigatório fora do mock)")
    p.add_argument("--saida", default=None, help="relatório markdown (padrão: saidas/neuronios-<data>.md)")
    p.add_argument("--estimar", action="store_true", help="só o custo estimado, sem rede")
    a = p.parse_args(argv)
    ids = [x.strip() for x in a.versoes.split(",") if x.strip()]
    try:
        if a.estimar:
            e = estimar(ids, a.bateria, a.mensagens, a.semente)
            print(json.dumps(e, ensure_ascii=False, indent=1))
            if a.teto is not None:
                print("cabe no teto" if e["total_usd"] <= a.teto
                      else f"NÃO cabe: estimativa US$ {e['total_usd']} > teto US$ {a.teto}")
            return 0
        if a.backend != "mock" and not (a.teto and a.teto > 0):
            print("erro: backend pago exige --teto", file=sys.stderr)
            return 2
        sintetico = a.backend == "mock"
        carregadas = carregar_versoes(ids, sintetico)
        mensagens = amostra(a.bateria, a.mensagens, a.semente)
        medida = asyncio.run(medir(criar_transporte(a.backend, a.teto), carregadas, mensagens))
    except ErroMente as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    saida = Path(a.saida) if a.saida else db.pasta_saidas() / f"neuronios-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
    saida.parent.mkdir(parents=True, exist_ok=True)
    parametros = {"backend": a.backend, "teto": a.teto, "mensagens": len(mensagens), "bateria": a.bateria, "semente": a.semente}
    saida.write_text(relatorio(medida, carregadas, parametros, sintetico), encoding="utf-8")
    medidas = len(comparaveis(medida, ids))
    print(f"relatório em {saida}: {medidas} de {len(mensagens)} mensagens medidas em todas as versões, "
          f"custo US$ {medida['custo_total_usd']:.6f}"
          + (f" · interrompida: {medida['interrompida']}" if medida["interrompida"] else ""))
    return 0 if not medida["interrompida"] and medidas == len(mensagens) else 1


if __name__ == "__main__":
    raise SystemExit(main())
