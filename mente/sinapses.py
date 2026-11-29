"""Sinapses que aprendem com o uso (H14): o que a conversa aprende muda o que acende nos turnos seguintes.

Sobre os itens que a mensagem acendeu (``ativacao.ativar``, as ligações fixas), quatro peças, cada uma com a sua chave:

1. ``sinapses_persistencia``: a ativação dos turnos anteriores continua acesa, com decaimento, e se soma à nova;
2. ``sinapses_hebb``: um peso se reforça entre itens que acendem juntos (com teto e esquecimento) e, depois, quem
   acende empurra o parceiro, um passo só;
3. ``sinapses_inibicao``: entre os concorrentes, o forte abafa o fraco;
4. ``sinapses_disparo``: só vira aba (e chamada ao Jev) o que passa do limiar.

Tudo é conta local sobre o que já foi calculado: nenhuma chamada a modelo, e o teto de abas por turno continua
``abas_n``. O que foi aprendido entra e sai por parâmetro (vive em ``EstadoConversa.sinapses``): nada é global, e a
mesma conversa dá sempre o mesmo resultado, com qualquer número de conversas em paralelo.

Somar ativação usa ``a + (1 − a) · b``, que cresce com as duas parcelas e nunca passa de 1.

A disputa pelas abas vem de fora (``Competicao``): por vetor, a pontuação é ativação × intensidade afetiva; com os
conceitos acesos por neurônios do Jev é só a ativação, como nas ligações fixas daquele modo.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Callable

from .ativacao import competir
from .config import Config

SEPARADOR = "|"  # entre as duas chaves de um par; não aparece em conceito nem em id de memória
NO_RASTRO = 10  # itens por lista no rastro (as contagens são sempre completas)
CASAS = 6  # casas guardadas no estado


def chave(item: dict) -> str:
    return f"{item['tipo']}:{item['id']}"


def par(a: str, b: str) -> str:
    return SEPARADOR.join(sorted((a, b)))


def _somar(a: float, b: float) -> float:
    return a + (1.0 - a) * min(1.0, max(0.0, b))


def _pontos(item: dict) -> float:
    return item["ativacao"] * item["intensidade"]


@dataclass(frozen=True)
class Competicao:
    """Como os itens disputam as abas: a pontuação de um item, a escolha das ``n`` abas e, opcionalmente, um relato do
    que a escolha deixou de fora (entra no rastro como ``parecidos``)."""

    pontos: Callable[[dict], float]
    escolher: Callable[[list[dict], int], list[dict]]
    relatar: Callable[[list[dict]], dict] | None = None


POR_INTENSIDADE = Competicao(_pontos, competir)


def _selecionar(cfg: Config, acesos: list[dict], aprendido: dict, item_de: Callable[[str], dict | None],
                comp: Competicao) -> dict:
    """As quatro peças sobre os acesos de um turno, sem aprender nada. ``item_de`` devolve o item (sem ativação) de uma
    chave que a mensagem não acendeu, ou None se ele não existe mais."""
    itens = {chave(c): dict(c) for c in acesos}

    def trazer(k: str, via: str) -> dict | None:
        if k not in itens:
            novo = item_de(k)
            if novo is None:
                return None
            itens[k] = {**novo, "ativacao": 0.0, "via": via}
        return itens[k]

    carregada: dict[str, float] = {}
    if cfg.sinapses_persistencia:
        for k, a in sorted(aprendido.get("ativacao", {}).items()):
            resto = cfg.persistencia_decaimento * a
            if resto <= 0 or resto < cfg.persistencia_minimo:
                continue
            item = trazer(k, "carregada de turnos anteriores")
            if item is not None:
                item["ativacao"] = _somar(item["ativacao"], resto)
                carregada[k] = resto
    # o que a mensagem e o carregado acenderam, antes do empurrão dos pesos: é daqui que se aprende e se persiste
    evidencia = {k: c["ativacao"] for k, c in itens.items()}

    associada: dict[str, dict] = {}
    if cfg.sinapses_hebb:
        melhor: dict[str, tuple[float, str, float]] = {}  # destino -> (empurrão, origem, peso): vale o maior
        for p, w in sorted(aprendido.get("pesos", {}).items()):
            x, y = p.split(SEPARADOR)
            for origem, destino in ((x, y), (y, x)):
                empurrao = evidencia.get(origem, 0.0) * w * cfg.hebb_ganho
                if empurrao > melhor.get(destino, (0.0,))[0]:
                    melhor[destino] = (empurrao, origem, w)
        for destino, (empurrao, origem, w) in sorted(melhor.items()):
            if empurrao < cfg.hebb_minimo:
                continue
            item = trazer(destino, f"associação aprendida com: {origem.split(':', 1)[1]}")
            if item is not None:
                item["ativacao"] = _somar(item["ativacao"], empurrao)
                associada[destino] = {"com": origem, "peso": round(w, 4), "empurrao": round(min(1.0, empurrao), 4)}

    fator = {k: 1.0 for k in itens}
    abafadas: list[str] = []
    n_abafadas = 0
    if cfg.sinapses_inibicao and itens:
        antes = {k: comp.pontos(c) for k, c in itens.items()}
        topo = max(antes.values())
        for k, s in antes.items():
            perda = cfg.inibicao_forca * (topo - s)
            fator[k] = max(0.0, s - perda) / s if s > 0 else (0.0 if perda > 0 else 1.0)
        n_abafadas = sum(1 for k, s in antes.items() if s > 0 and fator[k] == 0)
        abafadas = [chave(c) for c in comp.escolher(list(itens.values()), cfg.abas_n) if fator[chave(c)] == 0]
    finais = [{**c, "ativacao": c["ativacao"] * fator[k]} for k, c in itens.items()]

    passam, cortadas = finais, []
    if cfg.sinapses_disparo:
        passam = [c for c in finais if comp.pontos(c) >= cfg.disparo_limiar]
        passaram = {chave(c) for c in passam}
        cortadas = [chave(c) for c in comp.escolher(finais, cfg.abas_n) if chave(c) not in passaram]
    return {"abas": comp.escolher(passam, cfg.abas_n), "itens": itens, "passam": passam, "evidencia": evidencia, "fator": fator,
            "carregada": carregada, "associada": associada, "abafadas": abafadas, "n_abafadas": n_abafadas,
            "cortadas": cortadas}


def _reforcar(cfg: Config, pesos: dict, sel: dict, comp: Competicao) -> tuple[dict, list[dict]]:
    """Regra de Hebb: todo peso esquece um pouco; os pares que acenderam juntos neste turno se reforçam.

    Acendem juntos os até ``hebb_conjunto`` itens de maior pontuação que passaram (do limiar, se ligado) e foram acesos
    pela mensagem ou pelo carregado: item que só chegou pelo empurrão de um peso não reforça o próprio peso. A força de
    cada um é relativa à maior do conjunto (a escala do cosseno muda com o modelo de embedding):
    ``w ← w + taxa · x_i · x_j · (teto − w)``."""
    novos = {p: w * (1 - cfg.hebb_esquecimento) for p, w in sorted(pesos.items())}
    novos = {p: w for p, w in novos.items() if w >= cfg.hebb_minimo}
    evidencia = sel["evidencia"]
    juntos = [c for c in sel["passam"] if comp.pontos(c) > 0 and evidencia.get(chave(c), 0.0) > 0]
    juntos = sorted(juntos, key=lambda c: (-comp.pontos(c), chave(c)))[: cfg.hebb_conjunto]
    ks = sorted(chave(c) for c in juntos)
    if len(ks) < 2:
        return novos, []
    topo = max(evidencia[k] for k in ks)
    reforcadas = []
    for a, b in itertools.combinations(ks, 2):
        p = par(a, b)
        antes = novos.get(p, 0.0)
        depois = antes + cfg.hebb_taxa * (evidencia[a] / topo) * (evidencia[b] / topo) * max(0.0, cfg.hebb_teto - antes)
        depois = min(cfg.hebb_teto, depois)
        if depois > antes and depois >= cfg.hebb_minimo:
            novos[p] = depois
            reforcadas.append({"a": a, "b": b, "antes": round(antes, 4), "depois": round(depois, 4)})
    reforcadas.sort(key=lambda r: (-(r["depois"] - r["antes"]), r["a"], r["b"]))
    return novos, reforcadas


def _persistir(cfg: Config, sel: dict, comp: Competicao) -> dict:
    """O que fica aceso para o turno seguinte: a ativação da mensagem e do carregado, depois da inibição. O empurrão
    dos pesos não se acumula (é recalculado a cada turno). Ficam só os que ainda vão valer o mínimo no turno seguinte,
    até ``persistencia_max``, os de maior pontuação."""
    restos = {k: a * sel["fator"][k] for k, a in sel["evidencia"].items()}
    vivos = [(k, a) for k, a in restos.items() if a > 0 and a * cfg.persistencia_decaimento >= cfg.persistencia_minimo]
    vivos.sort(key=lambda x: (-comp.pontos({**sel["itens"][x[0]], "ativacao": x[1]}), -x[1], x[0]))
    return {k: round(a, CASAS) for k, a in vivos[: cfg.persistencia_max]}


def _mudancas(abas: list[dict], referencia: list[dict]) -> dict:
    a, b = [chave(c) for c in abas], [chave(c) for c in referencia]
    return {"entraram": [k for k in a if k not in b], "sairam": [k for k in b if k not in a]}


def aplicar(cfg: Config, acesos: list[dict], aprendido: dict, item_de: Callable[[str], dict | None],
            comp: Competicao = POR_INTENSIDADE) -> tuple[list[dict], dict, dict]:
    """Um turno: devolve (abas em foco, o que a conversa passa a ter aprendido, rastro). Não altera ``aprendido``."""
    sel = _selecionar(cfg, acesos, aprendido, item_de, comp)
    novo: dict = {}
    reforcadas: list[dict] = []
    if cfg.sinapses_hebb:
        pesos, reforcadas = _reforcar(cfg, aprendido.get("pesos", {}), sel, comp)
        if pesos:
            novo["pesos"] = {p: round(w, CASAS) for p, w in pesos.items()}
    if cfg.sinapses_persistencia:
        vivos = _persistir(cfg, sel, comp)
        if vivos:
            novo["ativacao"] = vivos

    da_mensagem = {chave(c): c["ativacao"] for c in acesos}
    fixas = comp.escolher(acesos, cfg.abas_n)  # o que as ligações fixas abririam com esta mensagem
    sem_historia = _selecionar(cfg, acesos, {}, item_de, comp)["abas"]  # as mesmas peças, sem os turnos anteriores
    pesos_depois = novo.get("pesos", {})
    carregadas = sorted(sel["carregada"].items(), key=lambda x: (-x[1], x[0]))
    associadas = sorted(sel["associada"].items(), key=lambda x: (-x[1]["empurrao"], x[0]))
    rastro = {
        "pecas": {"hebb": cfg.sinapses_hebb, "persistencia": cfg.sinapses_persistencia,
                  "inibicao": cfg.sinapses_inibicao, "disparo": cfg.sinapses_disparo},
        "abas": [{"chave": chave(c), "mensagem": round(da_mensagem.get(chave(c), 0.0), 4),
                  "carregada": round(sel["carregada"].get(chave(c), 0.0), 4), "associada": sel["associada"].get(chave(c)),
                  "fator_inibicao": round(sel["fator"][chave(c)], 4), "ativacao": c["ativacao"]} for c in sel["abas"]],
        "n_carregadas": len(carregadas),
        "carregadas": [{"chave": k, "carregada": round(v, 4)} for k, v in carregadas[:NO_RASTRO]],
        "n_associadas": len(associadas),
        "associadas": [{"chave": k, **v} for k, v in associadas[:NO_RASTRO]],
        "n_abafadas": sel["n_abafadas"], "abafadas": sel["abafadas"], "cortadas_pelo_limiar": sel["cortadas"],
        "n_reforcadas": len(reforcadas), "reforcadas": reforcadas,
        "n_pesos": len(pesos_depois), "maior_peso": round(max(pesos_depois.values(), default=0.0), 4),
        "abas_fixas": [chave(c) for c in fixas],
        "contra_as_fixas": _mudancas(sel["abas"], fixas),
        "pela_historia": _mudancas(sel["abas"], sem_historia),
    }
    if comp.relatar is not None:
        rastro["parecidos"] = comp.relatar(sel["passam"])
    return sel["abas"], novo, rastro
