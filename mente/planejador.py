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
    fatos_racional: str = ""  # fatos acumulados + pendências para o racional quando fatos_acumulados está ligado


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
    return props, {"origem": "llm", "modelo": cfg.modelo_do_planejador, "legivel": legivel}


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
_GATILHO_ACAO = {
    "consultar_preco": r"\bpreco\b|quanto (?:custa|esta|ta)\b|\bvalor\b|compensa|duvida entre",
    "consultar_estoque": r"\bestoque\b|pronta entrega|disponivel|ainda tem\b",
    "reagendar_entrega": r"remarc|reagend|muda\w* a entrega|pro dia|para o dia",
    "registrar_reclamacao": r"reclama|vazando|transtorno|parado com a obra",
    "abrir_troca": r"\btroc\w*|defeito|queim\w*|quebr\w*|parou de funcionar",
    "cancelar_pedido": r"\bcancel\w*",
    "estornar": r"estorn\w*|reembols\w*|dinheiro de volta|duas vezes|cobran\w+ repetid",
}


def _achar_todos_produtos(mundo: dict, texto: str) -> list[str]:
    t = " " + " ".join(sem_acento(texto).replace(",", " ").replace(".", " ").replace("?", " ").replace("!", " ").split()) + " "
    achados: list[tuple[int, str]] = []
    for pid, p in mundo["produtos"].items():
        pos = [t.find(f" {sem_acento(a)} ") for a in (pid, p["nome"], *p["apelidos"])]
        validas = [x for x in pos if x >= 0]
        if validas:
            achados.append((min(validas), pid))
    achados.sort()
    return [pid for _, pid in achados]


def _escolher_produto(acao: str, cliente: list[str], mundo: dict, ex: executor.Executor | None) -> str | None:
    gat = _GATILHO_ACAO.get(acao, "")
    candidatos: list[str] = []
    if gat and cliente:
        for msg_c in cliente:
            for parte in re.split(r"[.!?;]+|\be me (?:diz|fala|informa)\b|\be quanto\b", msg_c, flags=re.I):
                if re.search(gat, sem_acento(parte)):
                    for p in _achar_todos_produtos(mundo, parte):
                        if p not in candidatos:
                            candidatos.append(p)
    for t in cliente:
        for p in _achar_todos_produtos(mundo, t):
            if p not in candidatos:
                candidatos.append(p)
    if ex is not None:
        nao_feitos = [p for p in candidatos if not _ja_feito(ex, acao, {"produto": p})]
        if nao_feitos:
            return nao_feitos[0]
    return candidatos[0] if candidatos else None


def _escolher_pedido(acao: str, cliente: list[str], ex: executor.Executor | None) -> str | None:
    gat = _GATILHO_ACAO.get(acao, "")
    candidatos: list[str] = []
    # Ordem por mensagem (mais recente primeiro); só desempata por cláusula dentro da mesma mensagem quando há múltiplos
    # pedidos naquela mensagem (ex.: c17), evitando que um pedido antigo com gatilho atropele uma correção recente (ex.: c14).
    for msg_c in cliente:
        encontrados = [f"P-{m}" for m in _PEDIDO.findall(msg_c)]
        if not encontrados:
            continue
        if gat and len(set(encontrados)) > 1:
            for parte in re.split(r"[.!?;]+", msg_c):
                if re.search(gat, sem_acento(parte)):
                    for m in _PEDIDO.findall(parte):
                        pid = f"P-{m}"
                        if pid not in candidatos:
                            candidatos.append(pid)
        for pid in encontrados:
            if pid not in candidatos:
                candidatos.append(pid)
    if ex is not None and acao == "abrir_troca":
        # Identifica qual produto está na cláusula de defeito/troca para cruzar com os pedidos já consultados (c14 T3)
        prods_defeito: list[str] = []
        for msg_c in cliente:
            for parte in re.split(r"[.!?;]+", msg_c):
                if re.search(gat, sem_acento(parte)):
                    for pr in _achar_todos_produtos(ex.mundo, parte):
                        if pr not in prods_defeito:
                            prods_defeito.append(pr)
        if prods_defeito:
            alinhados = [
                p for p in candidatos
                if _ja_feito(ex, "consultar_pedido", {"pedido": p})
                and (set(prods_defeito) & {i["produto"] for i in ex.mundo.get("pedidos", {}).get(p, {}).get("itens", [])})
            ]
            if alinhados:
                return alinhados[0]
        texto_cliente = " ".join(cliente)
        compativeis = [p for p in candidatos if not _pedido_incompativel_com_produto_citado(texto_cliente, p, ex)]
        if compativeis:
            candidatos = compativeis
    if ex is not None and acao in ("consultar_pedido", "consultar_cobrancas"):
        nao_feitos = [p for p in candidatos if not _ja_feito(ex, acao, {"pedido": p})]
        if nao_feitos:
            return nao_feitos[0]
    return candidatos[0] if candidatos else None


def argumentos_do_contexto(acao: str, mensagem: str, historico, mundo: dict,
                           ex: executor.Executor | None = None, fatos_acumulados: bool = False,
                           episodios_texto: list[str] | None = None) -> tuple[dict, str | None]:
    """(argumentos, campo que falta). Tirados do que o cliente disse, por código: o mais recente vence."""
    cliente = [mensagem] + [t for q, t in reversed(list(historico)) if q != "eu"] + list(episodios_texto or ())
    abertura = next((t for q, t in historico if q != "eu"), mensagem)
    args: dict = {}
    for a in POR_NOME[acao].args:
        v = None
        if a.tipo == "pedido":
            if fatos_acumulados:
                v = _escolher_pedido(acao, cliente, ex)
            else:
                v = next((f"P-{m.group(1)}" for t in cliente if (m := _PEDIDO.search(t))), None)
        elif a.tipo == "cliente":
            v = next((f"C-{m.group(1)}" for t in cliente if (m := _CLIENTE.search(t))), None)
        elif a.tipo == "produto":
            if fatos_acumulados:
                v = _escolher_produto(acao, cliente, mundo, ex)
            else:
                v = next((p for t in cliente if (p := mundo_mod.achar_produto(mundo, t))), None)
        elif a.tipo == "data":
            v = _DATA.search(mensagem).group(1) if _DATA.search(mensagem) else None
        elif a.tipo == "texto":
            v = (mensagem if fatos_acumulados else abertura)[:200]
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


def _ja_tentado_no_turno(ex: executor.Executor, acao: str, args: dict) -> bool:
    return any(i.acao == acao and all(i.argumentos.get(k) == v for k, v in args.items()) for i in ex.itens)


def _pedido_incompativel_com_produto_citado(mensagem: str, pedido: str, ex: executor.Executor) -> bool:
    """Se o pedido já foi consultado e o cliente citou um produto na fala que não é o do pedido (ex.: c14), não abre troca nele."""
    if not _ja_feito(ex, "consultar_pedido", {"pedido": pedido}):
        return False
    prods_citados = _achar_todos_produtos(ex.mundo, mensagem)
    if not prods_citados:
        return False
    ped_obj = ex.mundo.get("pedidos", {}).get(pedido, {})
    prods_pedido = {i["produto"] for i in ped_obj.get("itens", [])}
    return bool(prods_pedido) and not (set(prods_citados) & prods_pedido)


def _acao_complementar(mensagem: str, historico, ex: executor.Executor) -> dict | None:
    """Quando a mensagem traz múltiplos pedidos explícitos (ex.: c16, c17, c20), garante que nenhum fique sem execução."""
    msg_n = sem_acento(mensagem)
    cliente = [mensagem] + [t for q, t in reversed(list(historico)) if q != "eu"]
    # 1. Preço de produto citado ainda não consultado (c06, c17, c20)
    if re.search(_GATILHO_ACAO["consultar_preco"], msg_n):
        prod = _escolher_produto("consultar_preco", cliente, ex.mundo, ex)
        if prod and not _ja_feito(ex, "consultar_preco", {"produto": prod}):
            return {"acao": "consultar_preco", "argumentos": {"produto": prod}}
    # 2. Reclamação explícita na mensagem ainda não registrada (c03, c17)
    if re.search(r"\breclama\w*|\bvazando\b", msg_n):
        pid = _escolher_pedido("registrar_reclamacao", cliente, ex)
        args = {"descricao": mensagem[:200], **({"pedido": pid} if pid else {})}
        if not _ja_feito(ex, "registrar_reclamacao", args) and not _ja_tentado_no_turno(ex, "registrar_reclamacao", args):
            return {"acao": "registrar_reclamacao", "argumentos": args}
    # 3. Cobrança duplicada / estorno explícito (c02, c16)
    if ex.sinal != executor.NEGA and re.search(r"cobraram duas vezes|duas cobran|cobrad\w+ duas|estorn\w*", msg_n):
        pid = _escolher_pedido("estornar", cliente, ex)
        if pid:
            if not _ja_feito(ex, "consultar_cobrancas", {"pedido": pid}):
                return {"acao": "consultar_cobrancas", "argumentos": {"pedido": pid}}
            if not _ja_feito(ex, "estornar", {"pedido": pid}) and not _ja_tentado_no_turno(ex, "estornar", {"pedido": pid}):
                return {"acao": "estornar", "argumentos": {"pedido": pid}}
    return None


def resumo_do_caso(ex: executor.Executor, mensagem: str, historico, motivo: str) -> str:
    abertura = next((t for q, t in historico if q != "eu"), mensagem)
    feito = "; ".join(f"{chamada_em_texto(f['acao'], f['argumentos'])} {f['estado']}" for f in ex.feitas[-3:])
    return f"{motivo}. Cliente: {abertura[:110]}" + (f". Até aqui: {feito}" if feito else "")


async def jev_proximo(transporte: Transporte, cfg: Config, mensagem: str, historico, ex: executor.Executor,
                      orientacoes: list[dict] | None = None,
                      episodios_texto: list[str] | None = None) -> tuple[list[dict], dict]:
    """Um passo do ciclo: o que disparar agora (no máximo uma ação), segundo os neurônios."""
    est_jev = estado_do_jev(mensagem, historico, _visao(ex), orientacoes)
    if episodios_texto:
        est_jev["atendimento_anterior"] = " | ".join(episodios_texto[:2])
    por_llm = cfg.plano.get("decisor", "jev") == "llm"
    mod_fb = (cfg.plano.get("modelo_decisor") or cfg.modelo_do_planejador) if por_llm else cfg.modelo_fallback
    try:
        resp, origem = await consultar(transporte, cfg.modelo_instinto, est_jev, perguntas(),
                                       fallback_llm=cfg.fallback_llm, modelo_fallback=mod_fb,
                                       forcar_fallback=por_llm)
    except Exception as e:
        if not por_llm:
            raise
        return [], {"origem": "fallback_llm", "modelo": mod_fb, "legivel": False, "erro": str(e)[:160],
                    "neuronios": {}, "decisao": "ilegivel"}
    lim = cfg.plano["limiar"]
    lim_sv = cfg.plano.get("limiar_sem_volta")
    acum = bool(cfg.plano.get("fatos_acumulados"))
    rastro = {"origem": origem, "neuronios": {k: round(_p(resp, k), 3) for k in resp}}
    if por_llm:
        rastro["modelo"] = mod_fb
        rastro["legivel"] = True
    if not acum and _p(resp, "plano_humano") >= lim and not any(f["acao"] == "transferir_para_humano" for f in ex.feitas):
        rastro["decisao"] = "humano"
        return [{"acao": "transferir_para_humano",
                 "argumentos": {"motivo": resumo_do_caso(ex, mensagem, historico, "Caso para uma pessoa responsável")}}], rastro
    if not acum and _p(resp, "plano_resolvido") >= lim:
        rastro["decisao"] = "resolvido"
        return [], rastro
    candidatas = sorted(((_p(resp, f"acao_{a.nome}"), a.nome) for a in CATALOGO if a.neuronio), reverse=True)
    for p, nome in candidatas:
        if p < lim:
            break
        if lim_sv is not None and not POR_NOME[nome].reversivel and p < float(lim_sv):
            rastro.setdefault("barradas_limiar_sem_volta", []).append({"acao": nome, "p": round(p, 3)})
            continue
        args, falta = argumentos_do_contexto(nome, mensagem, historico, ex.mundo, ex=ex, fatos_acumulados=acum,
                                             episodios_texto=episodios_texto)
        if falta:
            if acum and not cfg.plano.get("sem_complemento") and (comp := _acao_complementar(mensagem, historico, ex)):
                if lim_sv is None or POR_NOME[comp["acao"]].reversivel or _p(resp, f"acao_{comp['acao']}") >= float(lim_sv):
                    rastro["decisao"] = comp["acao"]
                    return [comp], rastro
            rastro["decisao"] = f"falta {falta} para {nome}"
            return [{"acao": "pedir_dado", "argumentos": {"campo": falta}}], rastro
        if acum and not args and any(a.obrigatorio for a in POR_NOME[nome].args):
            continue
        if _ja_feito(ex, nome, args) or (acum and _ja_tentado_no_turno(ex, nome, args)):
            continue
        if acum and nome == "abrir_troca" and args.get("pedido"):
            # Invariante de segurança (v29/c14): nunca abrir troca sem antes consultar o pedido no sistema
            if not _ja_feito(ex, "consultar_pedido", {"pedido": args["pedido"]}):
                rastro["decisao"] = "consultar_pedido (antes de abrir_troca)"
                return [{"acao": "consultar_pedido", "argumentos": {"pedido": args["pedido"]}}], rastro
            if _pedido_incompativel_com_produto_citado(mensagem, args["pedido"], ex):
                continue
        rastro["decisao"] = nome
        return [{"acao": nome, "argumentos": args}], rastro
    if acum:
        if not cfg.plano.get("sem_complemento") and (comp := _acao_complementar(mensagem, historico, ex)):
            if lim_sv is None or POR_NOME[comp["acao"]].reversivel or _p(resp, f"acao_{comp['acao']}") >= float(lim_sv):
                rastro["decisao"] = comp["acao"]
                return [comp], rastro
        if _p(resp, "plano_humano") >= lim and not any(f["acao"] == "transferir_para_humano" for f in ex.feitas):
            rastro["decisao"] = "humano"
            return [{"acao": "transferir_para_humano",
                     "argumentos": {"motivo": resumo_do_caso(ex, mensagem, historico, "Caso para uma pessoa responsável")}}], rastro
        if _p(resp, "plano_resolvido") >= lim:
            rastro["decisao"] = "resolvido"
            return [], rastro
    if _p(resp, "plano_falta_dado") >= lim:
        campo = next((f for _, nome in candidatas[:3]
                      if (f := argumentos_do_contexto(nome, mensagem, historico, ex.mundo, ex=ex,
                                                      fatos_acumulados=acum, episodios_texto=episodios_texto)[1])), "pedido")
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
                orientacoes: list[dict] | None = None, episodios_texto: list[str] | None = None) -> Plano:
    p = cfg.plano
    base = estado_acoes if estado_acoes and estado_acoes.get("mundo") else executor.estado_inicial()
    ex = executor.Executor(base, mensagem, p["confirmacao_validade"])
    anteriores = list(ex.feitas)
    passos: list[dict] = []
    for n in range(1, p["passos_max"] + 1):
        rastro: dict = {}
        if p["forma"] == "jev":
            props, rastro["jev"] = await jev_proximo(transporte, cfg, mensagem, historico, ex, orientacoes, episodios_texto)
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
        estados_ok = ("feito", "confirmacao") if p.get("fatos_acumulados") else ("feito",)
        if not any(i.estado in estados_ok and i.acao not in NAO_CONTINUA for i in itens):
            break
    registro = {"forma": p["forma"], "passos": passos, "sinal_de_confirmacao": ex.sinal,
                "itens": [i.para_dict() for i in ex.itens]}
    acum = bool(p.get("fatos_acumulados"))
    explicito = p.get("rotulo_pendente", "padrao") == "explicito"
    resultados = executor.resultados_em_texto(_para_o_integrador(ex.itens), anteriores if acum else (), explicito=explicito)
    fatos_rac = ""
    if acum:
        itens_validos = [i for i in _para_o_integrador(ex.itens) if i.estado != "invalida"]
        partes_rac = []
        res_turno = executor.resultados_em_texto(itens_validos, explicito=explicito)
        if res_turno:
            partes_rac.append("RESULTADOS DAS AÇÕES DESTE TURNO (responda prioritariamente a estes fatos novos):\n" + res_turno)
        if pt := executor.pendentes_em_texto(_visao(ex), explicito=explicito):
            partes_rac.append("AÇÃO AGUARDANDO CONFIRMAÇÃO DO CLIENTE (inclua em o_que_dizer perguntar se o cliente confirma; não diga que já foi feito):\n" + pt)
        if ft := executor.fatos_em_texto(_visao(ex)):
            ja_no_turno = {ln.strip() for ln in res_turno.splitlines() if ln.strip()}
            anteriores_unicos = [ln for ln in ft.splitlines() if ln.strip() and ln.strip() not in ja_no_turno]
            if anteriores_unicos:
                partes_rac.append("FATOS DO SISTEMA JÁ CONSULTADOS (turnos anteriores; só cite se o cliente voltar a perguntar):\n" + "\n".join(anteriores_unicos))
        fatos_rac = "\n\n".join(partes_rac)
    return Plano(ex, registro, resultados, executor.texto_para_checar_fatos(anteriores, ex.itens), fatos_rac)
