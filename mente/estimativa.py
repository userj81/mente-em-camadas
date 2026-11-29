"""Estimativa de custo de uma rodada ANTES de gastar: tokens × preço.

Os tokens de entrada saem dos prompts reais montados pelo pipeline com o backend mock (caracteres ÷ 3,5, heurística para
português); os de saída são suposições por papel (``SAIDA``). Com banco de conceitos, o limiar de ativação é zerado na
estimativa, para que todas as ``abas_n`` abas sejam contadas em todo turno (teto de chamadas); pelo mesmo motivo, a
inibição e o limiar de disparo das sinapses e a inibição de parecidos, que só tiram abas, ficam desligados nela, e nas
camadas todos os ``camadas_grupos_max`` grupos contam como acesos. A rotulagem do banco é
estimada à parte (``estimar_rotulagem``) e não entra no total da rodada. Os preços vêm de ``precos.toml`` (com a fonte de cada um).
Modelo sem preço na tabela custa o maior preço conhecido (conservador). Nada aqui chama a rede.

Uso: ``python -m mente.estimativa --versoes a,b --bateria todas --repeticoes 1 --teto 0.50``.
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import tomllib
from pathlib import Path

from . import bateria as bat, conceitos, juiz as juiz_mod, rodada as rod, versoes as vs
from .config import Config
from .estado import EstadoConversa
from .mock import TransporteMock
from . import pipeline

CARACTERES_POR_TOKEN = 3.5
SAIDA = {"racional": 250, "integrador": 200, "controle": 200, "planejador": 120, "juiz": 80, "voz": 60, "fallback": 300}  # tokens de saída supostos
FALA_TOKENS = 120  # tamanho suposto de uma fala real, para o prompt do juiz
FALA_TOKENS_CURTA = 40
CUSTO_MEDIDO_V1_POR_TURNO = 0.000589  # primeira rodada real da V1 (gateway, 10 frases = US$ 0,004916 / 10 ≈ 0,00049; 0,000589 reportado)


def precos(caminho: str = "precos.toml") -> dict:
    return tomllib.loads(Path(caminho).read_text(encoding="utf-8"))["modelos"]


def _tok(chars: int) -> float:
    return chars / CARACTERES_POR_TOKEN


def _preco(tab: dict, modelo: str) -> tuple[float, float, bool]:
    if modelo in tab:
        return tab[modelo]["entrada"], tab[modelo]["saida"], True
    return max(m["entrada"] for m in tab.values()), max(m["saida"] for m in tab.values()), False


def _papel(sistema: str) -> str:
    if "PAPEL: voz interior" in sistema:
        return "voz"
    for p in ("racional", "integrador", "controle", "planejador", "juiz"):
        if f"PAPEL: {p}" in sistema:
            return p
    return "fallback"


def teto_de_chamadas(cfg: Config) -> None:
    """Ajusta a configuração (uma cópia) para o mock fazer o máximo de chamadas que a versão pode fazer."""
    if cfg.banco_conceitos:
        cfg.abas_limiar = -1e9  # teto: todas as abas em foco em todo turno
        cfg.sinapses_inibicao = cfg.sinapses_disparo = False  # as duas peças só tiram abas
        cfg.abas_parecidos_limiar = 1e9  # a inibição de parecidos também só tira abas
        cfg.camadas_minimo = 0.0  # camadas: sempre camadas_grupos_max grupos acesos


def custo_do_registro(registro: list[dict], tab: dict, cfg: Config) -> tuple[float, set]:
    """(custo estimado, modelos sem preço) das chamadas que o mock registrou: tokens de entrada pelos caracteres, saída
    suposta por papel."""
    custo, sem_preco = 0.0, set()
    for c in registro:
        if c["tipo"] == "embedar":
            e, s, ok = _preco(tab, c["modelo"])
            custo += _tok(sum(len(x) for x in c["textos"])) * e / 1e6
        elif c["tipo"] == "decidir":
            ent = _tok(len(json.dumps(c["estado"], ensure_ascii=False)) + len(json.dumps(c["perguntas"], ensure_ascii=False)))
            e, s, ok = _preco(tab, c["modelo"])
            custo += ent * e / 1e6
        else:
            papel = _papel(c["mensagens"][0]["content"])
            ent = _tok(sum(len(m["content"]) for m in c["mensagens"]))
            saida = SAIDA[papel]
            if papel == "integrador" and cfg.limite_comprimento == "proporcional":
                saida = 60  # fala curta por construção
            e, s, ok = _preco(tab, c["modelo"])
            custo += (ent * e + saida * s) / 1e6
        if not ok:
            sem_preco.add(c["modelo"])
    return custo, sem_preco


async def _turnos_da_versao(cfg: Config, itens, tab: dict, sensibilidade: bool = False) -> dict:
    """Custo estimado de 1 repetição da bateria nesta versão (sem juiz)."""
    t = TransporteMock()
    teto_de_chamadas(cfg)
    for item in itens:
        estado, hist = EstadoConversa(), []
        for msg in item.turnos:
            r = await pipeline.executar(t, cfg, msg, hist, estado=estado, sensibilidade=sensibilidade)
            hist += [("outro", msg), ("eu", r.texto_final)]
    custo, sem_preco = custo_do_registro(t.registro, tab, cfg)
    return {"custo": custo, "chamadas": len(t.registro), "sem_preco": sem_preco}


def estimar_rotulagem(id_: str = "v1", caminho_precos: str = "precos.toml", modelo: str | None = None,
                      reaproveitar: str | None = None) -> dict:
    """Custo de pedir ao Jev a carga de cada palavra da lista (uma chamada por palavra; só a entrada é cobrada).
    ``reaproveitar``: desconta as palavras que aquele banco já rotulou com o mesmo modelo."""
    tab = precos(caminho_precos)
    modelo = modelo or Config().modelo_instinto
    palavras = conceitos.ler_lista(id_)
    desconto = {}
    if reaproveitar:
        antigos = conceitos.itens_reaproveitaveis(reaproveitar, modelo)
        desconto = {"reaproveitadas": sum(1 for p in palavras if p in antigos)}
        palavras = [p for p in palavras if p not in antigos]
    perguntas = len(json.dumps(conceitos.perguntas(), ensure_ascii=False))
    tokens = sum(_tok(len(json.dumps(conceitos.estado_da_palavra(p), ensure_ascii=False)) + perguntas) for p in palavras)
    e, _, ok = _preco(tab, modelo)
    return {"chamadas": len(palavras), **desconto, "modelo": modelo, "tokens_de_entrada_estimados": round(tokens),
            "total_usd": round(tokens * e / 1e6, 5), "modelo_sem_preco_na_tabela": not ok}


def estimar(versoes: list[str], bateria: str, repeticoes: int, pares="ambos", juiz_id: "str | list[str] | None" = "juiz-v1", caminho_precos: str = "precos.toml",
            sensibilidade=False) -> dict:
    tab = precos(caminho_precos)
    itens = bat.carregar(bateria)
    turnos = bat.total_de_turnos(itens)
    carregadas = {i: vs.carregar(i) for i in versoes}
    por_versao, sem_preco = {}, set()
    for i, v in carregadas.items():
        sens = sensibilidade is True or (isinstance(sensibilidade, list) and i in sensibilidade)
        r = asyncio.run(_turnos_da_versao(copy.deepcopy(v.config), itens, tab, sens))
        por_versao[i] = r["custo"] * repeticoes
        sem_preco |= r["sem_preco"]
    juiz_custo, n_pares = 0.0, 0
    for jid in rod.ids_dos_juizes(juiz_id):
        jz = juiz_mod.carregar(jid)
        e, s, ok = _preco(tab, jz.modelo)
        if not ok:
            sem_preco.add(jz.modelo)
        for a, b in rod.resolver_pares(carregadas, pares):
            n_pares += 1
            curta = carregadas[a].config.limite_comprimento == "proporcional"
            fala = FALA_TOKENS_CURTA if curta else FALA_TOKENS
            ent = _tok(len(jz.prompt)) + _tok(120) + fala + FALA_TOKENS
            juiz_custo += (ent * e + SAIDA["juiz"] * s) / 1e6 * turnos * repeticoes
    total = sum(por_versao.values()) + juiz_custo
    return {"turnos_por_repeticao": turnos, "repeticoes": repeticoes, "por_versao_usd": {k: round(v, 5) for k, v in por_versao.items()},
            "juiz_usd": round(juiz_custo, 5), "pares_julgados": n_pares, "total_usd": round(total, 4),
            "modelos_sem_preco_na_tabela": sorted(sem_preco)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.estimativa")
    p.add_argument("--versoes", required=True)
    p.add_argument("--bateria", default="todas")
    p.add_argument("--repeticoes", type=int, default=1)
    p.add_argument("--pares", default="ambos")
    p.add_argument("--juizes", "--juiz", dest="juizes", default="juiz-v1", help="ids separados por vírgula, ou nenhum")
    p.add_argument("--teto", type=float, default=None)
    p.add_argument("--sensibilidade", default="nenhuma", help="nenhuma | todas | ids separados por vírgula")
    a = p.parse_args(argv)
    sens = False if a.sensibilidade == "nenhuma" else True if a.sensibilidade == "todas" else a.sensibilidade.split(",")
    e = estimar(a.versoes.split(","), a.bateria, a.repeticoes, rod.interpretar_pares(a.pares), a.juizes, sensibilidade=sens)
    print(json.dumps(e, ensure_ascii=False, indent=1))
    if a.teto is not None:
        print("cabe no teto" if e["total_usd"] <= a.teto else f"NÃO cabe: estimativa US$ {e['total_usd']} > teto US$ {a.teto}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
