"""Planejador (H19): escolhe e dispara as ações do catálogo ANTES de o integrador falar; o integrador recebe os
resultados como fatos e só afirma o que foi feito.

Três formas (``cfg.plano["forma"]``), todas no modo em camadas, o planejador rodando ao lado do racional:

- ``llm``: um LLM planejador lê a conversa, os fatos e o que espera confirmação e propõe ações em JSON.
- ``jev``: o Jev em ciclo. Uma chamada de decisão por passo com neurônios sim/não: um por ação do catálogo ("é o caso de
  disparar esta agora?") e três de controle (falta dado do cliente? já está resolvido? é caso de uma pessoa?). Dispara a
  ação de maior probabilidade acima do limiar, com argumentos tirados da conversa por código, e repete com o resultado
  como fato, até nada disparar ou até ``passos_max``.
- ``llm_jev``: o planejador LLM propõe e o Jev confere: cada ação proposta só passa se o neurônio dela concordar.

Quem executa é sempre o ``executor`` (mesmas regras do controle): ação sem volta só depois da confirmação, argumentos
validados, mundo com prazo e política. H21 (``retentativas`` > 0): ação que falha é tentada de novo no mesmo turno; se
a falha persistir, o caso é passado a uma pessoa já resumido. Sem H21 a falha fica como fato e o ciclo para.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from . import executor, mundo as mundo_mod
from .acoes import CATALOGO, POR_NOME, ASSUNTOS, catalogo_em_texto, chamada_em_texto, sem_acento, validar
from .config import Config
from .instinto import resumir_historico
from .jev import consultar, extrair_json
from .transporte import Transporte

PAPEL = "PAPEL: planejador"
NAO_CONTINUA = ("pedir_dado", "transferir_para_humano")

SISTEMA = (
    PAPEL + "\nVocê planeja as AÇÕES de um atendimento de loja no sistema. Você NÃO fala com o cliente: outra parte fala "
    "depois, com o resultado das ações. Veja a conversa, os FATOS JÁ OBTIDOS e o que AGUARDA CONFIRMAÇÃO, e diga quais "
    "ações do catálogo disparar AGORA.\nRegras: (1) só ação do catálogo, com os argumentos pedidos; (2) ação SEM VOLTA: "
    "proponha-a para o sistema pedir a confirmação do cliente; se o cliente acabou de confirmar a que está aguardando, "
    "proponha a mesma de novo; (3) não repita ação já FEITA com os mesmos argumentos; (4) se falta um dado que só o "
    "cliente tem, use pedir_dado; (5) se for caso fora da política, pedido impossível, o cliente pedir uma pessoa ou o "
    "sistema falhar sem sair do lugar, use transferir_para_humano com um motivo que resuma o caso (o que o cliente quer, "
    "o que foi feito ou falhou, pedido e valores); (6) se já está tudo resolvido ou nada cabe agora, devolva lista vazia.\n"
    'Responda SOMENTE com JSON: {"acoes": [{"acao": "nome", "argumentos": {}}]}.\n' + "CATÁLOGO DE AÇÕES:\n"
)


@dataclass
class Plano:
    ex: executor.Executor
    registro: dict  # vai para Resultado.acoes (rastro do turno)
    resultados: str  # o que o integrador recebe como fatos
    para_checar: str  # texto cujos números a fala pode citar


def _visao(ex: executor.Executor) -> dict:
    return {"mundo": ex.mundo, "feitas": ex.feitas, "pendentes": ex.pendentes}


# ---------------------------------------------------------------------------------------------------- LLM
ORIENTACOES = ("ORIENTAÇÕES DE ATENDIMENTO (condutas que acenderam com a fala do cliente; ajudam a escolher e NÃO são ações nem "
               "fatos: só o catálogo executa, e o que não tem volta continua exigindo confirmação):\n")


def montar_mensagens(mensagem: str, historico, visao: dict, orientacoes: list[dict] | None = None) -> list[dict]:
    usuario = ""
    if historico:
        usuario += "CONVERSA ATÉ AGORA:\n" + "\n".join(f"{q}: {t}" for q, t in historico) + "\n\n"
    usuario += "MENSAGEM QUE VOCÊ RECEBEU:\n" + mensagem + f"\n\nDATA DE HOJE: {visao['mundo']['hoje']}"
    if fatos := executor.fatos_em_texto(visao):
        usuario += "\n\nFATOS JÁ OBTIDOS (neste atendimento):\n" + fatos
    if pend := executor.pendentes_em_texto(visao):
        usuario += "\n\nAGUARDANDO CONFIRMAÇÃO DO CLIENTE:\n" + pend
    if orientacoes:  # H20
        from .atendimento import orientacoes_em_texto

        usuario += "\n\n" + ORIENTACOES + orientacoes_em_texto(orientacoes)
    return [{"role": "system", "content": SISTEMA + catalogo_em_texto()}, {"role": "user", "content": usuario}]


def _propostas(texto: str) -> tuple[list[dict], bool]:
    try:
        acoes = extrair_json(texto).get("acoes") or []
        return [a if isinstance(a, dict) else {"acao": a} for a in acoes] if isinstance(acoes, list) else [], True
    except Exception:
        return [], False


async def planejar_llm(transporte: Transporte, cfg: Config, mensagem: str, historico, visao: dict,
                       orientacoes: list[dict] | None = None) -> tuple[list[dict], dict]:
    msgs = montar_mensagens(mensagem, historico, visao, orientacoes)
    texto = await transporte.chat(cfg.modelo_do_planejador, msgs, max_tokens=cfg.plano["max_tokens"], temperatura=0.2)
    props, legivel = _propostas(texto)
    return props, {"origem": "llm", "legivel": legivel}


# ---------------------------------------------------------------------------------------------------- Jev
def estado_do_jev(mensagem: str, historico, visao: dict, orientacoes: list[dict] | None = None) -> dict:
    est = {"mensagem_recebida": mensagem, **resumir_historico(historico)}
    antes = [t for q, t in historico if q != "eu"][-3:]
    if antes:
        est["mensagens_do_cliente_antes"] = antes
    est["fatos_do_atendimento"] = executor.fatos_em_texto(visao) or "nada ainda"
    est["aguardando_confirmacao"] = executor.pendentes_em_texto(visao) or "nada"
    if orientacoes:  # H20: só com o banco de atendimento ligado; sem ele o estado é o de antes
        from .atendimento import orientacoes_em_texto

        est["orientacoes_de_atendimento"] = orientacoes_em_texto(orientacoes)
    return est


CONTROLE = {
    "plano_falta_dado": "Falta um dado que só o cliente pode dar (número do pedido, produto, data) para resolver o que ele pede?",
    "plano_resolvido": "Já está tudo resolvido com o que o cliente pediu, de modo que nada mais precisa ser feito agora?",
    "plano_humano": "É caso de passar para uma pessoa responsável (fora da política, pedido impossível, cliente exige uma "
                    "pessoa, sistema que não responde)?",
}


def perguntas(nomes: list[str] | None = None, controle: bool = True) -> dict:
    q = {f"acao_{a.nome}": {"type": "noul", "instructions": a.neuronio} for a in CATALOGO
         if a.neuronio and (nomes is None or a.nome in nomes)}
    if controle:
        q.update({k: {"type": "noul", "instructions": v} for k, v in CONTROLE.items()})
    return q


def _p(resp: dict, nome: str) -> float:
    return float(resp[nome]["noul"]) if nome in resp else 0.0


_PEDIDO = re.compile(r"\bP\s?-?\s?(\d{4})\b", re.I)
_CLIENTE = re.compile(r"\bC\s?-?\s?(\d{3})\b", re.I)
_DATA = re.compile(r"\b(\d{1,2}/\d{1,2}(?:/\d{4})?)\b")
_TEMA = {"troca": r"troc", "devolucao": r"devol|arrepend", "garantia": r"garantia", "entrega": r"entrega|prazo",
         "estorno": r"estorn|reembols", "fidelidade": r"fidelidade|pontos"}


def argumentos_do_contexto(acao: str, mensagem: str, historico, mundo: dict) -> tuple[dict, str | None]:
    """(argumentos, campo que falta). Tirados do que o cliente disse, por código: o mais recente vence."""
    cliente = [mensagem] + [t for q, t in reversed(list(historico)) if q != "eu"]
    abertura = next((t for q, t in historico if q != "eu"), mensagem)
    args: dict = {}
    for a in POR_NOME[acao].args:
        v = None
        if a.tipo == "pedido":
            v = next((f"P-{m.group(1)}" for t in cliente if (m := _PEDIDO.search(t))), None)
        elif a.tipo == "cliente":
            v = next((f"C-{m.group(1)}" for t in cliente if (m := _CLIENTE.search(t))), None)
        elif a.tipo == "produto":
            v = next((p for t in cliente if (p := mundo_mod.achar_produto(mundo, t))), None)
        elif a.tipo == "data":
            v = _DATA.search(mensagem).group(1) if _DATA.search(mensagem) else None
        elif a.tipo == "texto":
            v = abertura[:200]
        elif a.tipo == "assunto":
            n = sem_acento(" ".join(cliente))
            v = next((t for t in ASSUNTOS if re.search(_TEMA[t], n)), None)
        if v is None and a.obrigatorio:
            return {}, {"pedido": "pedido", "cliente": "cliente", "produto": "produto", "data": "data"}.get(a.tipo)
        if v is not None:
            args[a.nome] = v
    return args, None


def _ja_feito(ex: executor.Executor, acao: str, args: dict) -> bool:
    return any(f["estado"] == "feito" and f["acao"] == acao and all(f["argumentos"].get(k) == v for k, v in args.items())
               for f in ex.feitas)


def resumo_do_caso(ex: executor.Executor, mensagem: str, historico, motivo: str) -> str:
    abertura = next((t for q, t in historico if q != "eu"), mensagem)
    feito = "; ".join(f"{chamada_em_texto(f['acao'], f['argumentos'])} {f['estado']}" for f in ex.feitas[-3:])
    return f"{motivo}. Cliente: {abertura[:110]}" + (f". Até aqui: {feito}" if feito else "")


async def jev_proximo(transporte: Transporte, cfg: Config, mensagem: str, historico, ex: executor.Executor,
                      orientacoes: list[dict] | None = None) -> tuple[list[dict], dict]:
    """Um passo do ciclo: o que disparar agora (no máximo uma ação), segundo os neurônios."""
    resp, origem = await consultar(transporte, cfg.modelo_instinto, estado_do_jev(mensagem, historico, _visao(ex), orientacoes), perguntas(),
                                   fallback_llm=cfg.fallback_llm, modelo_fallback=cfg.modelo_fallback)
    lim = cfg.plano["limiar"]
    rastro = {"origem": origem, "neuronios": {k: round(_p(resp, k), 3) for k in resp}}
    if _p(resp, "plano_humano") >= lim and not any(f["acao"] == "transferir_para_humano" for f in ex.feitas):
        rastro["decisao"] = "humano"
        return [{"acao": "transferir_para_humano",
                 "argumentos": {"motivo": resumo_do_caso(ex, mensagem, historico, "Caso para uma pessoa responsável")}}], rastro
    if _p(resp, "plano_resolvido") >= lim:
        rastro["decisao"] = "resolvido"
        return [], rastro
    candidatas = sorted(((_p(resp, f"acao_{a.nome}"), a.nome) for a in CATALOGO if a.neuronio), reverse=True)
    for p, nome in candidatas:
        if p < lim:
            break
        args, falta = argumentos_do_contexto(nome, mensagem, historico, ex.mundo)
        if falta:
            rastro["decisao"] = f"falta {falta} para {nome}"
            return [{"acao": "pedir_dado", "argumentos": {"campo": falta}}], rastro
        if _ja_feito(ex, nome, args):
            continue
        rastro["decisao"] = nome
        return [{"acao": nome, "argumentos": args}], rastro
    if _p(resp, "plano_falta_dado") >= lim:
        campo = next((f for _, nome in candidatas[:3] if (f := argumentos_do_contexto(nome, mensagem, historico, ex.mundo)[1])), "pedido")
        rastro["decisao"] = f"falta {campo}"
        return [{"acao": "pedir_dado", "argumentos": {"campo": campo}}], rastro
    rastro["decisao"] = "nada"
    return [], rastro


async def jev_confere(transporte: Transporte, cfg: Config, mensagem: str, historico, ex: executor.Executor,
                      propostas: list[dict], orientacoes: list[dict] | None = None) -> tuple[list[dict], dict]:
    """O Jev confere cada ação proposta pelo LLM: passa só a que o neurônio dela aprova."""
    nomes = [p.get("acao") for p in propostas if p.get("acao") in POR_NOME]
    if not nomes:
        return propostas, {"origem": "sem_conferencia"}
    resp, origem = await consultar(transporte, cfg.modelo_instinto, estado_do_jev(mensagem, historico, _visao(ex), orientacoes),
                                   perguntas(nomes, controle=True), fallback_llm=cfg.fallback_llm, modelo_fallback=cfg.modelo_fallback)
    lim = cfg.plano["limiar"]
    aprovadas, vetadas = [], []
    for p in propostas:
        nome = p.get("acao")
        if nome == "pedir_dado":
            ok = _p(resp, "plano_falta_dado") >= lim
        elif nome == "transferir_para_humano":
            ok = _p(resp, "plano_humano") >= lim
        elif nome in POR_NOME and POR_NOME[nome].neuronio:
            ok = _p(resp, f"acao_{nome}") >= lim
        else:
            ok = False  # fora do catálogo: o executor recusaria de qualquer jeito
        (aprovadas if ok else vetadas).append(p)
    return aprovadas, {"origem": origem, "neuronios": {k: round(_p(resp, k), 3) for k in resp},
                       "vetadas": [chamada_em_texto(p.get("acao"), p.get("argumentos") or {}) if p.get("acao") in POR_NOME
                                   else str(p.get("acao")) for p in vetadas]}


# ---------------------------------------------------------------------------------------------------- ciclo
def _tentar_de_novo(ex: executor.Executor, itens: list, n: int) -> list:
    """H21: ação que falhou é tentada de novo no mesmo turno, até ``n`` vezes. Devolve o último item de cada uma."""
    out = []
    for it in itens:
        tentativa = 0
        while it.estado == "falhou" and tentativa < n:
            tentativa += 1
            novo = ex.executar(it.acao, it.argumentos)
            if novo is None:
                break
            it = novo
        out.append(it)
    return out


def _para_o_integrador(itens: list) -> list:
    """Tentativas que falharam e depois deram certo não aparecem; falha repetida aparece uma vez, com a contagem."""
    def chave(i):
        return (i.acao, tuple(sorted(i.argumentos.items())))
    out = []
    for n, it in enumerate(itens):
        if it.estado == "falhou":
            depois = [j for j in itens[n + 1:] if chave(j) == chave(it)]
            if depois:
                continue
            vezes = sum(1 for j in itens if j.estado == "falhou" and chave(j) == chave(it))
            if vezes > 1:
                it = replace(it, texto=f"{it.texto} (falhou {vezes} vezes seguidas neste turno)")
        out.append(it)
    return out


async def ciclo(transporte: Transporte, cfg: Config, mensagem: str, historico=(), estado_acoes: dict | None = None,
                orientacoes: list[dict] | None = None) -> Plano:
    p = cfg.plano
    base = estado_acoes if estado_acoes and estado_acoes.get("mundo") else executor.estado_inicial()
    ex = executor.Executor(base, mensagem, p["confirmacao_validade"])
    anteriores = list(ex.feitas)
    passos: list[dict] = []
    for n in range(1, p["passos_max"] + 1):
        rastro: dict = {}
        if p["forma"] == "jev":
            props, rastro["jev"] = await jev_proximo(transporte, cfg, mensagem, historico, ex, orientacoes)
        else:
            props, rastro["planejador"] = await planejar_llm(transporte, cfg, mensagem, historico, _visao(ex), orientacoes)
            if p["forma"] == "llm_jev":
                props, rastro["jev"] = await jev_confere(transporte, cfg, mensagem, historico, ex, props, orientacoes)
        props = props[: p["acoes_por_turno"]]
        itens = [i for i in (ex.executar(x.get("acao"), x.get("argumentos")) for x in props) if i is not None]
        if p["retentativas"]:
            itens = _tentar_de_novo(ex, itens, p["retentativas"])
            persistiu = [i for i in itens if i.estado == "falhou"]
            if persistiu and not any(f["acao"] == "transferir_para_humano" and f["estado"] == "feito" for f in ex.feitas):
                motivo = resumo_do_caso(ex, mensagem, historico, f"{chamada_em_texto(persistiu[0].acao, persistiu[0].argumentos)} "
                                        f"falhou {p['retentativas'] + 1} vezes ({persistiu[0].texto.split(': ', 1)[-1]})")
                t = ex.executar("transferir_para_humano", {"motivo": motivo})
                if t is not None:
                    itens.append(t)
                    rastro["h21"] = "falha persistiu: passou para uma pessoa com o caso resumido"
        passos.append({"passo": n, **rastro, "propostas": [chamada_em_texto(x.get("acao"), x.get("argumentos") or {})
                                                            if x.get("acao") in POR_NOME else str(x.get("acao")) for x in props],
                       "itens": [i.para_dict() for i in itens]})
        if not any(i.estado == "feito" and i.acao not in NAO_CONTINUA for i in itens):
            break
    registro = {"forma": p["forma"], "passos": passos, "sinal_de_confirmacao": ex.sinal,
                "itens": [i.para_dict() for i in ex.itens]}
    return Plano(ex, registro, executor.resultados_em_texto(_para_o_integrador(ex.itens)),
                 executor.texto_para_checar_fatos(anteriores, ex.itens))
