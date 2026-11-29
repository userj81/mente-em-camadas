"""Ativação e foco (``banco_conceitos = true``): o que a mensagem acende, e o que disso fica em foco.

1. A mensagem e cada palavra relevante dela viram vetores e acendem os conceitos vizinhos (``abas_k`` por consulta).
   Vizinho = similaridade pelo menos ``abas_limiar`` desvios-padrão acima da média daquela consulta contra o banco
   inteiro: o limiar é relativo porque a escala do cosseno muda de um modelo de embedding para outro.
2. A ativação se propaga UM passo: cada conceito aceso direto passa ``ativação × similaridade × abas_decaimento`` aos
   seus vizinhos. Memórias da persona acendem do mesmo jeito (direto pelas consultas, ou pelos conceitos acesos).
3. Competição: ficam em foco as ``abas_n`` (4) com maior ativação × intensidade afetiva.
4. O Jev roda o painel para cada aba (mensagem + aba), em paralelo; o painel final mistura o da mensagem com a média
   dos das abas, ponderada pela pontuação, com peso ``alfa_abas``.

Com alguma peça das sinapses que aprendem ligada (H14, ``sinapses.py``), a competição do passo 3 passa por ela, com o
que a conversa aprendeu nos turnos anteriores.

Com ``conceitos_busca = "jev"`` os passos 1 a 3 mudam: cada conceito do banco é um neurônio (uma pergunta de sim ou não
ao Jev), acende quem passa de ``conceitos_minimo`` e as ``abas_n`` mais prováveis ficam em foco, sem propagação, sem
abas de memória e sem intensidade afetiva na disputa. Duas chaves opcionais (H16):

- ``conceitos_camadas``: antes dos neurônios, uma pergunta por grupo da lista; só disparam os dos grupos acesos;
- ``abas_inibir_parecidos``: o conceito escolhido abafa os parecidos (cosseno entre os embeddings dos conceitos).

A ativação não lê rascunho, pauta nem painel; o racional nunca recebe nada daqui.
"""

from __future__ import annotations

import asyncio
import math
import random
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Callable

from . import conceitos as banco_mod, memoria
from .config import Config
from .instinto import estado_da_mensagem
from .jev import consultar
from .painel import REFLEXOS, Painel, painel_de_respostas, perguntas_do_painel
from .transporte import Transporte
from .vetores import normalizar, produto

# Palavras de função e muito genéricas (sem acento): não acendem conceitos por conta própria.
PARADAS = set(
    "a ai ainda ao aos aquela aquele aqueles aquilo as ate com como da das de dela dele deles demais depois do dos e ela "
    "elas ele eles em entao entre era eram essa essas esse esses esta estao estava estavam estou eu foi foram ha isso isto "
    "ja la lhe lhes mais mas me mesmo meu meus minha minhas muito muita na nao nas nem no nos nossa nosso num numa o os ou "
    "para pela pelas pelo pelos por porque pra pro qual quais quando que quem se sem sempre ser sera seu seus so sobre sou "
    "sua suas tambem tem tenho ter teu teus ti tinha to toda todas todo todos tu tua tuas um uma umas uns vai vao voce "
    "voces vou ne ta tava vc coisa coisas gente aqui ali agora hoje ontem amanha fazer faz fez feito dizer diz disse sei "
    "sabe pode posso consigo quer quero vez vezes dia dias bem bom boa tipo tao nada tudo algo alguem ninguem".split()
)
_PALAVRA = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*", re.UNICODE)


def _sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def palavras_relevantes(mensagem: str, maximo: int = 12) -> list[str]:
    """Palavras com conteúdo, em minúsculas, com acento, sem repetição, na ordem da mensagem."""
    saida: list[str] = []
    for p in _PALAVRA.findall(mensagem.lower()):
        if len(p) >= 3 and _sem_acento(p) not in PARADAS and p not in saida:
            saida.append(p)
    return saida[:maximo]


@dataclass
class Espaco:
    """Itens (conceitos ou memórias) com os seus vetores normalizados; os vizinhos de cada item ficam guardados."""

    itens: list[dict]
    vetores: list[list[float]]
    _guardados: dict = field(default_factory=dict)

    def vizinhos(self, vetor: list[float], k: int, limiar: float, fora: int | None = None) -> list[tuple[int, float]]:
        """``(índice, similaridade)`` dos até ``k`` itens com similaridade >= média + ``limiar`` desvios (e > 0).
        ``vetor`` normalizado. Sem dispersão (todos iguais, ou um item só) nada se destaca e nada acende."""
        sims = [(i, produto(vetor, v)) for i, v in enumerate(self.vetores) if i != fora]
        if not sims:
            return []
        media = sum(s for _, s in sims) / len(sims)
        desvio = math.sqrt(sum((s - media) ** 2 for _, s in sims) / len(sims))
        if desvio < 1e-9:
            return []
        corte = media + limiar * desvio
        perto = [(i, s) for i, s in sims if s >= corte and s > 0]
        perto.sort(key=lambda x: (-x[1], x[0]))
        return perto[:k]

    def vizinhos_do_item(self, indice: int, k: int, limiar: float) -> list[tuple[int, float]]:
        chave = (indice, k, limiar)
        if chave not in self._guardados:
            self._guardados[chave] = self.vizinhos(self.vetores[indice], k, limiar, fora=indice)
        return self._guardados[chave]


async def espaco_de_conceitos(transporte: Transporte, cfg: Config) -> tuple[Espaco, str]:
    """O banco vetorizado (uma vez por transporte) e o hash do arquivo de cargas usado."""
    chave = ("conceitos", cfg.conceitos_id, cfg.modelo_embedding)
    if chave not in transporte.memo:
        banco = banco_mod.carregar_banco(cfg.conceitos_id, sintetico_permitido=transporte.sintetico)
        vet = await transporte.embedar(cfg.modelo_embedding, [i["palavra"] for i in banco.itens])
        transporte.memo[chave] = (Espaco(banco.itens, [normalizar(v) for v in vet]), banco.sha256)
    return transporte.memo[chave]


async def espaco_de_memorias(transporte: Transporte, cfg: Config) -> Espaco | None:
    if cfg.memorias != "ligadas" or not cfg.memorias_banco:
        return None
    vet = await transporte.embedar(cfg.modelo_embedding, [memoria.texto_para_embedar(m) for m in cfg.memorias_banco])
    return Espaco(cfg.memorias_banco, [normalizar(v) for v in vet])


def textos_das_consultas(cfg: Config, mensagem: str) -> list[str]:
    return list(dict.fromkeys([mensagem] + palavras_relevantes(mensagem, cfg.abas_palavras_max)))


async def consultas(transporte: Transporte, cfg: Config, mensagem: str) -> list[tuple[str, list[float]]]:
    """``(rótulo, vetor normalizado)`` da mensagem inteira e de cada palavra relevante, num pedido só."""
    textos = textos_das_consultas(cfg, mensagem)
    vet = await transporte.embedar(cfg.modelo_embedding, textos)
    return [("mensagem" if i == 0 else f"palavra: {t}", normalizar(v)) for i, (t, v) in enumerate(zip(textos, vet))]


def polaridade(valencia: float) -> str:
    return "agradável" if valencia > 0.25 else "pesado" if valencia < -0.25 else "morno"


def _sentimento(emocao: str | None, valencia: float) -> str:
    return f"{emocao}, {polaridade(valencia)}" if emocao and emocao != "neutro" else polaridade(valencia)


def ativar(cfg: Config, consultas_: list[tuple[str, list[float]]], conceitos: Espaco, memorias: Espaco | None = None) -> list[dict]:
    """Tudo o que acendeu, com ``ativacao``, ``intensidade`` e ``via`` (de onde veio a maior ativação)."""
    k, lim, dec = cfg.abas_k, cfg.abas_limiar, cfg.abas_decaimento
    ac: dict[int, tuple[float, str]] = {}
    am: dict[int, tuple[float, str]] = {}

    def acender(onde: dict, i: int, a: float, via: str) -> None:
        if a > onde.get(i, (0.0, ""))[0]:
            onde[i] = (a, via)

    for rotulo, v in consultas_:
        for i, s in conceitos.vizinhos(v, k, lim):
            acender(ac, i, s, rotulo)
        if memorias:
            for i, s in memorias.vizinhos(v, k, lim):
                acender(am, i, s, rotulo)
    diretos = dict(ac)  # um passo só: quem acendeu pela propagação não propaga
    for i, (a, _) in sorted(diretos.items()):
        via = f"vizinho de: {conceitos.itens[i]['palavra']}"
        for j, s in conceitos.vizinhos_do_item(i, k, lim):
            acender(ac, j, a * s * dec, via)
        if memorias:
            for j, s in memorias.vizinhos(conceitos.vetores[i], k, lim):
                acender(am, j, a * s * dec, via)

    saida = [_conceito(conceitos.itens[i], a, via) for i, (a, via) in ac.items()]
    saida += [_memoria(memorias.itens[i], a, via) for i, (a, via) in am.items()]
    return saida


def _conceito(item: dict, a: float, via: str) -> dict:
    c = item["carga"]
    return {"tipo": "conceito", "id": item["palavra"], "texto": item["palavra"], "ativacao": a,
            "intensidade": float(c["intensidade"]), "valencia": float(c["valencia"]),
            "sentimento": _sentimento(c.get("emocao"), float(c["valencia"])), "via": via}


def _memoria(m: dict, a: float, via: str) -> dict:
    emocoes = m.get("emocoes") or {}
    return {"tipo": "memoria", "id": m["id"], "texto": m["texto"], "quando": m.get("quando", ""), "ativacao": a,
            "intensidade": float(m["intensidade"]), "valencia": float(m["valencia"]),
            "sentimento": _sentimento(max(emocoes, key=emocoes.get) if emocoes else None, float(m["valencia"])),
            "via": via}


def buscador(conceitos: Espaco, memorias: Espaco | None) -> Callable[[str], dict | None]:
    """Devolve o item (sem ativação) de uma chave ``tipo:id``: é como as sinapses aprendidas trazem de volta o que a
    mensagem não acendeu. Chave que não existe no banco nem na persona devolve None."""
    indice = {f"conceito:{i['palavra']}": (_conceito, i) for i in conceitos.itens}
    indice.update({f"memoria:{m['id']}": (_memoria, m) for m in (memorias.itens if memorias else [])})

    def item_de(k: str) -> dict | None:
        if k not in indice:
            return None
        montar, item = indice[k]
        return montar(item, 0.0, "")

    return item_de


def competir(cands: list[dict], n: int = 4) -> list[dict]:
    """As ``n`` com maior ativação × intensidade afetiva (as de pontuação zero não entram)."""
    com = [{**c, "pontuacao": c["ativacao"] * c["intensidade"]} for c in cands]
    com = [c for c in com if c["pontuacao"] > 0]
    com.sort(key=lambda c: (-c["pontuacao"], c["tipo"], c["id"]))
    return [{**c, "ativacao": round(c["ativacao"], 4), "pontuacao": round(c["pontuacao"], 4)} for c in com[:n]]


async def candidatas(transporte: Transporte, cfg: Config, consultas_: list[tuple[str, list[float]]]) -> list[dict]:
    espaco, _ = await espaco_de_conceitos(transporte, cfg)
    return ativar(cfg, consultas_, espaco, await espaco_de_memorias(transporte, cfg))


def perguntas_dos_neuronios(palavras: list[str]) -> dict:
    return {f"n{i}": {"type": "noul", "instructions": f'Essa fala faz a pessoa que ouve pensar diretamente em "{p}"?'}
            for i, p in enumerate(palavras)}


async def _chances(transporte: Transporte, cfg: Config, mensagem: str, itens: list, perguntas_de: Callable[[list], dict],
                   prefixo: str) -> list[float]:
    """A chance de "sim" de cada item, em chamadas paralelas de até ``conceitos_por_chamada`` perguntas."""
    estado = {"mensagem_recebida": mensagem}  # só a fala: nem histórico, nem rascunho, nem painel
    n = cfg.conceitos_por_chamada

    async def um(lote: list) -> list[float]:
        resp, _ = await consultar(transporte, cfg.modelo_instinto, estado, perguntas_de(lote),
                                  fallback_llm=cfg.fallback_llm, modelo_fallback=cfg.modelo_fallback)
        return [float(resp.get(f"{prefixo}{k}", {}).get("noul", 0.0)) for k in range(len(lote))]

    tarefas = [asyncio.ensure_future(um(itens[i : i + n])) for i in range(0, len(itens), n)]
    try:
        return [p for lote in await asyncio.gather(*tarefas) for p in lote]
    except BaseException:
        for t in tarefas:
            t.cancel()
        raise


async def neuronios(transporte: Transporte, cfg: Config, mensagem: str, itens: list[dict]) -> list[dict]:
    """Cada conceito é um neurônio: o Jev diz a chance de ele acender com a fala. Acendem os que passam do mínimo."""
    chances = await _chances(transporte, cfg, mensagem, itens,
                             lambda lote: perguntas_dos_neuronios([i["palavra"] for i in lote]), "n")
    return [_conceito(item, p, "neurônio") for item, p in zip(itens, chances) if p >= cfg.conceitos_minimo]


def exemplos_do_grupo(palavras: list[str], n: int) -> list[str]:
    """Até ``n`` palavras espaçadas por igual ao longo do grupo (as primeiras sozinhas cobririam só um pedaço dele)."""
    return list(palavras) if len(palavras) <= n else [palavras[i * len(palavras) // n] for i in range(n)]


def perguntas_dos_grupos(grupos: list[tuple[str, list[str]]], exemplos: int) -> dict:
    return {f"g{i}": {"type": "noul", "instructions": (
        f'Essa fala faz a pessoa que ouve pensar em algum assunto do tema "{nome}" '
        f'(por exemplo: {", ".join(exemplos_do_grupo(palavras, exemplos))})?')}
        for i, (nome, palavras) in enumerate(grupos)}


async def camadas(transporte: Transporte, cfg: Config, mensagem: str, itens: list[dict]) -> tuple[list[dict], dict]:
    """Primeira camada: o Jev diz quais temas (grupos da lista) a fala acende. Devolve os itens do banco dos grupos
    acesos, na ordem do banco, e o resumo para o rastro."""
    grupos = banco_mod.ler_grupos(cfg.conceitos_id)
    chances = await _chances(transporte, cfg, mensagem, grupos,
                             lambda lote: perguntas_dos_grupos(lote, cfg.camadas_exemplos), "g")
    acesos = [(nome, palavras, p) for (nome, palavras), p in zip(grupos, chances) if p >= cfg.camadas_minimo]
    acesos = sorted(acesos, key=lambda g: (-g[2], g[0]))[: cfg.camadas_grupos_max]
    dentro = {p for _, palavras, _ in acesos for p in palavras}
    escolhidos = [i for i in itens if i["palavra"] in dentro]
    return escolhidos, {"grupos": len(grupos), "acesos": [{"grupo": n, "chance": round(p, 4)} for n, _, p in acesos],
                        "neuronios": len(escolhidos)}


def mais_acesos(cands: list[dict], n: int) -> list[dict]:
    """Os ``n`` neurônios mais prováveis (a intensidade afetiva não entra: foi assim que se mediu)."""
    ordem = sorted(cands, key=lambda c: (-c["ativacao"], c["id"]))[:n]
    return [{**c, "ativacao": round(c["ativacao"], 4), "pontuacao": round(c["ativacao"], 4)} for c in ordem]


async def parecidos(transporte: Transporte, cfg: Config) -> tuple[dict[str, list[float]], float | None]:
    """(vetor de cada conceito do banco, corte de semelhança). O corte é relativo, porque a escala do cosseno muda com o
    modelo de embedding: média + ``abas_parecidos_limiar`` desvios das semelhanças numa amostra fixa (semente 0) de pares
    de conceitos do banco. Sem dispersão não há corte (None) e nada é abafado."""
    espaco, _ = await espaco_de_conceitos(transporte, cfg)
    chave = ("parecidos", cfg.conceitos_id, cfg.modelo_embedding, cfg.abas_parecidos_limiar, cfg.abas_parecidos_amostra)
    if chave not in transporte.memo:
        sorteio, n, corte = random.Random(0), len(espaco.itens), None
        if n >= 2:
            pares = (sorteio.sample(range(n), 2) for _ in range(cfg.abas_parecidos_amostra))
            sims = [produto(espaco.vetores[i], espaco.vetores[j]) for i, j in pares]
            media = sum(sims) / len(sims)
            desvio = math.sqrt(sum((s - media) ** 2 for s in sims) / len(sims))
            if desvio >= 1e-9:
                corte = media + cfg.abas_parecidos_limiar * desvio
        transporte.memo[chave] = ({i["palavra"]: v for i, v in zip(espaco.itens, espaco.vetores)}, corte)
    return transporte.memo[chave]


def sem_parecidos(cands: list[dict], n: int, vetores: dict[str, list[float]], corte: float | None) -> tuple[list[dict], list[dict]]:
    """Inibição entre neurônios: do mais provável ao menos, entra quem não é parecido (cosseno >= ``corte``) com nenhum
    já escolhido. Devolve (até ``n`` abas, os abafados no caminho). Podem sobrar menos de ``n`` abas: o abafado não
    volta para completar."""
    escolhidos: list[dict] = []
    abafados: list[dict] = []
    for c in sorted(cands, key=lambda c: (-c["ativacao"], c["id"])):
        if len(escolhidos) == n:
            break
        perto = None
        if corte is not None and c["id"] in vetores:
            perto = max(((produto(vetores[c["id"]], vetores[e["id"]]), e["id"]) for e in escolhidos if e["id"] in vetores),
                        default=None)
        if perto is not None and perto[0] >= corte:
            abafados.append({"conceito": c["id"], "por": perto[1], "semelhanca": round(perto[0], 4),
                             "ativacao": round(c["ativacao"], 4)})
        else:
            escolhidos.append(c)
    return mais_acesos(escolhidos, n), abafados


async def _abas_por_neuronio(transporte: Transporte, cfg: Config, mensagem: str, aprendido: dict,
                             ao_acender: Callable[[list[dict]], None] | None) -> tuple[list[dict], dict]:
    banco = banco_mod.carregar_banco(cfg.conceitos_id, sintetico_permitido=transporte.sintetico)
    itens, extra = banco.itens, {}
    if cfg.conceitos_camadas:
        itens, extra["camadas"] = await camadas(transporte, cfg, mensagem, itens)
    cands = await neuronios(transporte, cfg, mensagem, itens)
    if ao_acender is not None:
        ao_acender(cands)
    resumo = {"consultas": [], "acesos": len(cands), "banco_sha256": banco.sha256, **extra}
    escolher, relatar = mais_acesos, None
    if cfg.abas_inibir_parecidos:
        vetores, corte = await parecidos(transporte, cfg)

        def escolher(cs: list[dict], n: int) -> list[dict]:
            return sem_parecidos(cs, n, vetores, corte)[0]

        def relatar(cs: list[dict]) -> dict:
            abafados = sem_parecidos(cs, cfg.abas_n, vetores, corte)[1]
            return {"corte": None if corte is None else round(corte, 4), "n_abafados": len(abafados),
                    "abafados": abafados[:10]}

    if not cfg.sinapses_ligadas:
        if relatar is not None:
            resumo["parecidos"] = relatar(cands)
        return escolher(cands, cfg.abas_n), resumo
    from . import sinapses

    # a disputa é a dos neurônios (só a ativação), também dentro das sinapses; o item zerado pela inibição não abre aba
    competicao = sinapses.Competicao(pontos=lambda c: c["ativacao"],
                                     escolher=lambda cs, n: escolher([c for c in cs if c["ativacao"] > 0], n),
                                     relatar=relatar)
    item_de = buscador(Espaco(banco.itens, []), None)  # só os itens: o que a conversa guardou volta sem embedding
    abas, novo, rastro = sinapses.aplicar(cfg, cands, aprendido, item_de, competicao)
    if relatar is not None:
        resumo["parecidos"] = rastro.pop("parecidos")
    return abas, {**resumo, "aprendizado": (novo, rastro)}


async def _abas_por_elixir_jev(transporte: Transporte, cfg: Config, mensagem: str, aprendido: dict,
                               ao_acender: Callable[[list[dict]], None] | None) -> tuple[list[dict], dict]:
    """H14+H16 em escala: pré-filtro sináptico local no motor Elixir/OTP (< 1 ms) + 1 chamada única ao Jev."""
    from . import ponte_elixir

    espaco, sha = await espaco_de_conceitos(transporte, cfg)
    q = normalizar((await transporte.embedar(cfg.modelo_embedding, [mensagem]))[0])
    sims = sorted(((produto(q, v), i) for i, v in enumerate(espaco.vetores)), reverse=True)[:12]
    sementes = {espaco.itens[i]["palavra"]: max(0.05, float(s)) for s, i in sims}
    por_palavra = {it["palavra"]: it for it in espaco.itens}

    ponte = ponte_elixir.instancia()
    elixir_meta: dict = {"motor": "fallback_python"}
    if not transporte.sintetico and ponte.disponivel():
        arq = banco_mod.caminho_banco(cfg.conceitos_id)
        ponte.carregar_conceitos(arq)
        pulso = await asyncio.to_thread(ponte.pulso, sementes, min(24, cfg.conceitos_por_chamada))
        itens_quentes = [por_palavra[c["id"]] for c in pulso["candidatos"] if c["id"] in por_palavra]
        elixir_meta = {
            "motor": "elixir_otp",
            "total_nos": pulso["total_nos"],
            "tempo_ms": pulso["tempo_ms"],
            "sinapses_hebb": pulso["sinapses_hebb"],
            "candidatos": len(itens_quentes),
        }
    else:
        itens_quentes = [espaco.itens[i] for _, i in sims[: min(24, len(sims))]]

    cands = await neuronios(transporte, cfg, mensagem, itens_quentes)
    if ao_acender is not None:
        ao_acender(cands)
    resumo = {"consultas": [], "acesos": len(cands), "banco_sha256": sha, "elixir": elixir_meta}
    escolher = mais_acesos
    if cfg.abas_inibir_parecidos:
        vetores, corte = await parecidos(transporte, cfg)
        escolher = lambda cs, n: sem_parecidos(cs, n, vetores, corte)[0]  # noqa: E731
    return escolher(cands, cfg.abas_n), resumo


async def abrir_abas(transporte: Transporte, cfg: Config, mensagem: str, aprendido: dict | None = None,
                     ao_acender: Callable[[list[dict]], None] | None = None) -> tuple[list[dict], dict]:
    """Devolve (abas em foco, resumo para o rastro). Sem nenhuma peça das sinapses que aprendem ligada, as abas são as
    das ligações fixas. Com alguma, o resumo traz também ``aprendizado``: o par (o que a conversa passa a ter
    aprendido, rastro das sinapses). ``aprendido`` é o que veio dos turnos anteriores e não é alterado.
    ``ao_acender`` recebe tudo o que a mensagem acendeu (é como a medição conta os conceitos)."""
    if cfg.conceitos_busca == "jev":
        return await _abas_por_neuronio(transporte, cfg, mensagem, aprendido or {}, ao_acender)
    if cfg.conceitos_busca == "elixir_jev":
        return await _abas_por_elixir_jev(transporte, cfg, mensagem, aprendido or {}, ao_acender)
    cons = await consultas(transporte, cfg, mensagem)
    cands = await candidatas(transporte, cfg, cons)
    if ao_acender is not None:
        ao_acender(cands)
    espaco, sha = await espaco_de_conceitos(transporte, cfg)
    resumo = {"consultas": [r for r, _ in cons], "acesos": len(cands), "banco_sha256": sha}
    if not cfg.sinapses_ligadas:
        return competir(cands, cfg.abas_n), resumo
    from . import sinapses  # ele importa ``competir`` daqui: no topo o import seria circular

    item_de = buscador(espaco, await espaco_de_memorias(transporte, cfg))
    abas, novo, rastro = sinapses.aplicar(cfg, cands, aprendido or {}, item_de)
    return abas, {**resumo, "aprendizado": (novo, rastro)}


# ---------------- painel das abas ----------------
def estado_da_aba(estado_msg: dict, aba: dict) -> dict:
    """O mesmo estado do painel da mensagem mais a ideia em foco. Conceito vai só com o nome (o Jev julga a carga no
    contexto); lembrança vai com texto, valência e intensidade."""
    if aba["tipo"] == "memoria":
        foco = {"tipo": "lembranca", "texto": aba["texto"], "valencia": aba["valencia"], "intensidade": aba["intensidade"]}
    else:
        foco = {"tipo": "ideia", "texto": aba["texto"]}
    return {**estado_msg, "ideia_em_foco": foco}


async def sentir_abas(transporte: Transporte, cfg: Config, mensagem: str, historico, memorias_resumo: dict,
                      abas: list[dict]) -> list[tuple[Painel, str]]:
    """Um painel por aba, todas as chamadas em paralelo."""
    base = estado_da_mensagem(mensagem, historico, memorias=memorias_resumo)
    perguntas = perguntas_do_painel("aba", cfg.painel_formato, cfg.instinto_conteudo)

    async def uma(aba: dict) -> tuple[Painel, str]:
        resp, origem = await consultar(transporte, cfg.modelo_instinto, estado_da_aba(base, aba), perguntas,
                                       fallback_llm=cfg.fallback_llm, modelo_fallback=cfg.modelo_fallback)
        return painel_de_respostas(resp), origem

    tarefas = [asyncio.ensure_future(uma(a)) for a in abas]
    try:
        return list(await asyncio.gather(*tarefas))
    except BaseException:
        for t in tarefas:
            t.cancel()
        raise


def misturar(painel: Painel, paineis: list[Painel], pesos: list[float], alfa: float) -> Painel:
    """``(1 - alfa) · mensagem + alfa · média ponderada das abas``, nas escalas e nas distribuições de escolha.
    Sem abas, devolve o próprio painel da mensagem. O ``cru`` continua sendo o da mensagem."""
    if not paineis:
        return painel
    total = sum(pesos)
    w = [p / total for p in pesos] if total > 0 else [1 / len(paineis)] * len(paineis)

    def num(campo: str) -> float:
        media = sum(wi * getattr(p, campo) for wi, p in zip(w, paineis))
        return (1 - alfa) * getattr(painel, campo) + alfa * media

    def dist(p: Painel, escolha: str, probs: str, chaves) -> dict:
        d = {k: float(getattr(p, probs).get(k, 0.0)) for k in chaves}
        soma = sum(d.values())
        if soma <= 0:
            return {k: 1.0 if getattr(p, escolha) == k else 0.0 for k in chaves}
        return {k: v / soma for k, v in d.items()}

    def escolhas(escolha: str, probs: str) -> tuple[str, dict]:
        chaves = list(dict.fromkeys(k for p in [painel, *paineis] for k in [*getattr(p, probs), getattr(p, escolha)] if k))
        base = dist(painel, escolha, probs, chaves)
        das_abas = [dist(p, escolha, probs, chaves) for p in paineis]
        final = {k: (1 - alfa) * base[k] + alfa * sum(wi * d[k] for wi, d in zip(w, das_abas)) for k in chaves}
        return max(final, key=final.get), final

    campos = ("ameaca", "raiva", "afeto", "curiosidade", "vergonha", "provocar", "responder_ja", "valencia", "excitacao")
    mudancas = {c: num(c) for c in campos}
    ref_chaves = list(REFLEXOS)
    base = dist(painel, "reflexo", "reflexo_probs", ref_chaves)
    das = [dist(p, "reflexo", "reflexo_probs", ref_chaves) for p in paineis]
    ref = {k: (1 - alfa) * base[k] + alfa * sum(wi * d[k] for wi, d in zip(w, das)) for k in ref_chaves}
    escolhido = max(ref, key=ref.get)
    mudancas.update(reflexo=escolhido, reflexo_prob=ref[escolhido], reflexo_probs=ref)
    for escolha, probs in (("emocao", "emocao_probs"), ("intuicao", "intuicao_probs")):
        if getattr(painel, escolha):
            mudancas[escolha], mudancas[probs] = escolhas(escolha, probs)
    return painel.com(**mudancas)


async def aquecer(transporte: Transporte, cfg: Config, mensagens: list[str]) -> None:
    """Embeda de uma vez, em lotes, tudo o que uma bateria vai pedir (banco, memórias, mensagens e palavras): menos
    pedidos a um modelo gratuito com limite de taxa. O que já está no cache não é pedido de novo."""
    usa_memorias = cfg.memorias == "ligadas" and (cfg.memorias_busca == "vetorial" or cfg.banco_conceitos)
    textos: list[str] = []
    por_vetor = cfg.banco_conceitos and cfg.conceitos_busca in ("embedding", "elixir_jev")
    if por_vetor or (cfg.banco_conceitos and cfg.abas_inibir_parecidos):  # a inibição de parecidos compara conceitos
        banco = banco_mod.carregar_banco(cfg.conceitos_id, sintetico_permitido=transporte.sintetico)
        textos += [i["palavra"] for i in banco.itens]
    if usa_memorias:
        textos += [memoria.texto_para_embedar(m) for m in cfg.memorias_banco]
    if por_vetor:
        textos += [t for m in mensagens for t in textos_das_consultas(cfg, m)]
    elif usa_memorias:
        textos += mensagens
    if textos:
        await transporte.embedar(cfg.modelo_embedding, textos)
    if cfg.banco_conceitos and cfg.abas_inibir_parecidos:
        await parecidos(transporte, cfg)  # o corte é calculado uma vez, antes dos turnos
