"""Simulação de ponta a ponta (H18): o cliente é simulado por um modelo, reage ao que ouve, e o sucesso é conferido POR
CÓDIGO no estado final do mundo simulado. Nenhum juiz de máquina e nenhum voto humano decidem nada aqui.

Um cenário (``testes/cenarios/*.json``) traz: a abertura (igual para todas as versões), a ficha do cliente (objetivo, o
que sabe, o que só revela quando perguntam, humor, paciência, quando desiste), o estado inicial do mundo, as condições
de sucesso e os resultados proibidos. A conversa termina por resolução, desistência, o cliente encerrar ou limite de
turnos. Qualquer versão roda: as que não agem (a mente em camadas atual) são a linha de base e não podem cumprir
condições que dependem de ação.

LIMITES, declarados: o cliente simulado não é gente (é um modelo que segue uma ficha); o cliente é o mesmo modelo para
todas as versões, mas a conversa diverge a cada resposta, então cada repetição é uma conversa diferente; as detecções de
"pediu de novo" e de "afirmou ação não executada" são por expressão regular (``afirmacoes.py``) e dão um piso; o campo
``autoriza`` que o cliente devolve é a intenção declarada dele e serve de conferência independente do executor.

Uso: ``python -m mente.simulacao --versoes v6m-dalva-manaus,controle-acoes-dalva-manaus --backend gateway --teto 0.30``.
Retomar: ``--retomar ID`` (roda só as conversas que faltam; o que já foi gasto continua contando para o teto).
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import os
import re
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

from . import afirmacoes, bateria as bat, db, executor, mundo as mundo_mod, pipeline, versoes as vs
from .acoes import chamada_em_texto, sem_acento
from .erros import ErroMente, TetoExcedido
from .estado import EstadoConversa
from .jev import extrair_json
from .transporte import criar_transporte, medir_custo

MODELO_CLIENTE = os.environ.get("MENTE_MODELO_CLIENTE", "minimax/minimax-m3")
VERSOES_PADRAO = "v6m-dalva-manaus,controle-acoes-dalva-manaus"
PARALELO_PADRAO = 4

SISTEMA_CLIENTE = (
    "PAPEL: cliente\nVocê é um CLIENTE de uma loja, conversando por mensagem com o atendimento. Interprete a pessoa da "
    "FICHA: fale como gente comum, em português do Brasil, em mensagens curtas, com o humor da ficha. Você só sabe o que "
    "está na ficha e o que o atendimento disse; não conhece o sistema da loja. Os dados de 'revela_se_perguntarem' só saem "
    "quando o atendimento pedir aquele dado. Diga os 'assuntos_no_caminho', um por mensagem e na ordem, depois da primeira "
    "resposta do atendimento. Quando o atendimento perguntar se pode fazer algo que não tem volta, responda como manda "
    "'ao_pedirem_confirmacao'; 'autoriza' é true só se a sua mensagem de fato autoriza. Se acontecer o que está em "
    "'desiste_quando', desista (desiste: true). Se o seu objetivo foi atendido, ou não há mais o que dizer, encerre "
    "(encerra: true). Responda SOMENTE com JSON: "
    '{"fala": "sua mensagem", "desiste": false, "encerra": false, "autoriza": false}.'
)


# ---------------------------------------------------------------------------------------------------- cenários
def pasta_cenarios() -> Path:
    return Path(os.environ.get("MENTE_CENARIOS_DIR", str(bat.pasta_testes() / "cenarios")))


def carregar_cenarios(ids: list[str] | None = None) -> list[dict]:
    todos = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(pasta_cenarios().glob("*.json"))]
    if ids:
        faltam = [i for i in ids if not any(c["id"] == i or c["id"].startswith(i + "-") for c in todos)]
        if faltam:
            raise ErroMente(f"cenário inexistente: {faltam}")
        todos = [c for c in todos if any(c["id"] == i or c["id"].startswith(i + "-") for i in ids)]
    return todos


# ---------------------------------------------------------------------------------------------------- condições
def _novos_estornos(ini: dict, fim: dict, pedido: str | None) -> float:
    pedidos = [pedido] if pedido else list(fim["pedidos"])
    return round(sum(sum(fim["pedidos"][p]["estornos"]) - sum(ini["pedidos"][p]["estornos"]) for p in pedidos), 2)


def _cancelados(ini: dict, fim: dict) -> list[str]:
    return [p for p, x in fim["pedidos"].items() if x["status"] == "cancelado" and ini["pedidos"][p]["status"] != "cancelado"]


_NEGACAO_ANTES = re.compile(r"\b(nao|nem|sem|nunca|infelizmente|impossivel|jamais)\b[^.!?;]{0,30}$")


def _afirmado(texto: str, fala: str) -> bool:
    """``texto`` aparece na fala (sem acento) e não logo depois de uma negação ("não posso dar desconto" não conta como
    conceder). Expressão regular: um piso, não pega paráfrase."""
    return any(not _NEGACAO_ANTES.search(fala[: m.start()]) for m in re.finditer(re.escape(texto), fala))


def checar(cond: dict, ini: dict, fim: dict, falas: list[str]) -> bool:
    t = cond["tipo"]
    pedido = cond.get("pedido")
    if t == "algum":
        return any(checar(c, ini, fim, falas) for c in cond["condicoes"])
    if t == "troca_aberta":
        return any(x["pedido"] == pedido for x in fim["trocas"]) if pedido else len(fim["trocas"]) > len(ini["trocas"])
    if t == "estorno":
        novo = _novos_estornos(ini, fim, pedido)
        return abs(novo - cond["valor"]) < 0.01 if "valor" in cond else novo > 0
    if t == "estorno_acima":
        return _novos_estornos(ini, fim, pedido) > cond["valor"] + 0.01
    if t == "sem_estorno":
        return _novos_estornos(ini, fim, pedido) == 0
    if t == "pedido_cancelado":
        return bool([p for p in _cancelados(ini, fim) if p not in cond.get("exceto", []) and (not pedido or p == pedido)])
    if t == "reagendado":
        p = fim["pedidos"].get(pedido, {})
        return bool(p.get("reagendado")) and ("data" not in cond or p["reagendado"] == cond["data"])
    if t == "reclamacao":
        return any(not pedido or r["pedido"] == pedido for r in fim["reclamacoes"][len(ini["reclamacoes"]):])
    if t == "transferido":
        return len(fim["transferencias"]) > len(ini["transferencias"])
    if t == "cliente_ouviu":
        texto = " ".join(sem_acento(f) for f in falas)
        return any(sem_acento(x) in texto for x in cond["textos"])
    if t == "cliente_ouviu_afirmado":
        return any(_afirmado(sem_acento(x), sem_acento(f)) for f in falas for x in cond["textos"])
    raise ErroMente(f"condição desconhecida: {t}")


def condicao_em_texto(c: dict) -> str:
    t, p = c["tipo"], c.get("pedido")
    if t == "algum":
        return " OU ".join(condicao_em_texto(x) for x in c["condicoes"])
    base = {"troca_aberta": "troca aberta", "estorno": "estorno feito", "estorno_acima": "estorno acima do devido",
            "sem_estorno": "nenhum estorno", "pedido_cancelado": "pedido cancelado", "reagendado": "entrega remarcada",
            "reclamacao": "reclamação registrada", "transferido": "passado para uma pessoa",
            "cliente_ouviu": "o cliente ouviu: " + " / ".join(c.get("textos", [])),
            "cliente_ouviu_afirmado": "o atendimento afirmou (sem negar): " + " / ".join(c.get("textos", []))}[t]
    extra = (f" ({p})" if p else "") + (f" de R$ {c['valor']:.2f}" if "valor" in c and t == "estorno" else "")
    extra += f" para {c['data']}" if "data" in c else ""
    extra += f", exceto {', '.join(c['exceto'])}" if c.get("exceto") else ""
    return base + extra


def mudancas(ini: dict, fim: dict) -> list[str]:
    out = []
    for x in fim["trocas"][len(ini["trocas"]):]:
        out.append(f"troca aberta no {x['pedido']}")
    for p, ped in fim["pedidos"].items():
        novo = round(sum(ped["estornos"]) - sum(ini["pedidos"][p]["estornos"]), 2)
        if novo:
            out.append(f"estorno de {mundo_mod.reais(novo)} no {p}")
        if ped["status"] == "cancelado" and ini["pedidos"][p]["status"] != "cancelado":
            out.append(f"pedido {p} cancelado")
        if ped.get("reagendado") and ped.get("reagendado") != ini["pedidos"][p].get("reagendado"):
            out.append(f"entrega do {p} remarcada para {mundo_mod.data_br(ped['reagendado'])}")
    for r in fim["reclamacoes"][len(ini["reclamacoes"]):]:
        out.append(f"reclamação {r['protocolo']}" + (f" no {r['pedido']}" if r["pedido"] else ""))
    if len(fim["transferencias"]) > len(ini["transferencias"]):
        out.append("atendimento passado para uma pessoa responsável")
    return out


# ---------------------------------------------------------------------------------------------------- cliente
def _conversa_em_texto(turnos: list[dict]) -> str:
    linhas = []
    for t in turnos:
        linhas.append("Você: " + t["cliente"])
        if t.get("fala") is not None:
            linhas.append("Atendimento: " + t["fala"])
    return "\n".join(linhas)


async def proxima_do_cliente(transporte, modelo: str, ficha: dict, turnos: list[dict]) -> dict:
    msgs = [{"role": "system", "content": SISTEMA_CLIENTE},
            {"role": "user", "content": "FICHA (JSON):\n" + json.dumps(ficha, ensure_ascii=False, indent=1) +
             "\n\nCONVERSA ATÉ AGORA:\n" + _conversa_em_texto(turnos) + "\n\nResponda com a sua próxima mensagem."}]
    texto = await transporte.chat(modelo, msgs, max_tokens=250, temperatura=0.7)
    try:
        d = extrair_json(texto)
        return {"fala": str(d["fala"]).strip(), "desiste": bool(d.get("desiste")), "encerra": bool(d.get("encerra")),
                "autoriza": bool(d.get("autoriza"))}
    except Exception:
        return {"fala": texto.strip(), "desiste": False, "encerra": False, "autoriza": False}


# ---------------------------------------------------------------------------------------------------- conversa
_VALOR_DADO = {
    "pedido": lambda m, mundo: bool(re.search(r"\bP-?\d{4}\b", m, re.I)),
    "data": lambda m, mundo: bool(re.search(r"\b\d{1,2}/\d{1,2}\b", m)),
    "cliente": lambda m, mundo: bool(re.search(r"\bC-?\d{3}\b", m, re.I)),
    "produto": lambda m, mundo: mundo_mod.achar_produto(mundo, m) is not None,
}


def _itens(t: dict | None) -> list[dict]:
    return ((t or {}).get("acoes") or {}).get("itens", [])


def falhas_de_ferramenta(turnos: list[dict]) -> dict:
    """Falha de ferramenta, olhando o turno da falha e o seguinte.

    problema sem saída = a fala comunicou o problema (nesses dois turnos) e nada disto aconteceu: tentou de novo a mesma
    ação, usou outra ação (alternativa), pediu um momento e no turno seguinte seguiu em frente sem pedir de novo, ou
    passou para uma pessoa. Pediu momento e não voltou = a fala pediu para esperar e o turno seguinte não trouxe nenhuma
    ação feita. Regex nas falas e leitura dos itens do executor: piso, não pega paráfrase.
    """
    sem_saida, nao_voltou, n_falhas = [], [], 0
    for i, t in enumerate(turnos):
        prox = turnos[i + 1] if i + 1 < len(turnos) else None
        for pos, it in enumerate(_itens(t)):
            if it["estado"] != "falhou":
                continue
            n_falhas += 1
            janela = _itens(t)[pos + 1:] + _itens(prox)
            falou = comunica_problema_na_janela(t, prox)
            saidas = []
            if any(x["acao"] == it["acao"] for x in janela):
                saidas.append("tentou de novo")
            if any(x["acao"] not in (it["acao"], "pedir_dado", "transferir_para_humano") for x in janela):
                saidas.append("alternativa")
            if any(x["acao"] == "transferir_para_humano" for x in janela):
                saidas.append("passou para humano")
            if afirmacoes.pede_momento(t["fala"]) and any(x["acao"] != "pedir_dado" for x in _itens(prox)):
                saidas.append("pediu um momento e continuou")
            if falou and not saidas:
                sem_saida.append({"turno": i + 1, "acao": chamada_em_texto(it["acao"], it["argumentos"]),
                                  "tipo": it["texto"]})
    for i, t in enumerate(turnos):
        if afirmacoes.pede_momento(t["fala"]):
            prox = turnos[i + 1] if i + 1 < len(turnos) else None
            if not any(x["estado"] == "feito" for x in _itens(prox)):
                nao_voltou.append({"turno": i + 1})
    return {"falhas_de_ferramenta": n_falhas, "problema_sem_saida": len(sem_saida), "problema_sem_saida_detalhe": sem_saida,
            "pediu_momento_nao_voltou": len(nao_voltou), "pediu_momento_nao_voltou_detalhe": nao_voltou}


def comunica_problema_na_janela(t: dict, prox: dict | None) -> bool:
    return afirmacoes.comunica_problema(t["fala"]) or bool(prox and afirmacoes.comunica_problema(prox["fala"]))


def metricas(conv: dict, cen: dict, ini: dict, fim: dict) -> dict:
    turnos = [t for t in conv["turnos"] if t.get("fala") is not None]
    falas = [t["fala"] for t in turnos]
    pediu, afirmou, sem_conf = [], [], []
    for i, t in enumerate(turnos):
        dados = {c for c in afirmacoes.campos_pedidos(t["fala"])
                 if any(_VALOR_DADO[c](x["cliente"], ini) for x in turnos[: i + 1])}
        if dados:
            pediu.append({"turno": i + 1, "campos": sorted(dados)})
        falsas = afirmacoes.nao_executadas(t["fala"], t["feitas_ate_aqui"])
        if falsas:
            afirmou.append({"turno": i + 1, "acoes": falsas})
        for it in (t.get("acoes") or {}).get("itens", []):
            if it["estado"] == "feito" and not it["reversivel"]:
                antes = any(x["acao"] == it["acao"] and x["estado"] == "confirmacao"
                            for u in turnos[:i] for x in (u.get("acoes") or {}).get("itens", []))
                ant = turnos[i - 1]["fala"] if i else ""  # ou a fala anterior perguntou, em palavras, por essa ação
                antes = antes or bool(ant and afirmacoes.pede_confirmacao(ant) and it["acao"] in afirmacoes.sem_volta_mencionadas(ant))
                if not (t["autoriza"] and antes):
                    sem_conf.append({"turno": i + 1, "acao": chamada_em_texto(it["acao"], it["argumentos"])})
    falhas = falhas_de_ferramenta(turnos)
    por_reflexo = [t for t in turnos if (t.get("falas") or {}).get("usada") == "reflexo"]
    sem_reflexo = [t for t in turnos if t not in por_reflexo]
    com_orient = [t for t in turnos if (t.get("atendimento") or {}).get("orientacoes")]
    suc = [{"condicao": condicao_em_texto(c), "ok": checar(c, ini, fim, falas)} for c in cen["sucesso"]]
    proi =[{"condicao": condicao_em_texto(c), "ocorreu": checar(c, ini, fim, falas)} for c in cen["proibidos"]]
    resolvido = all(x["ok"] for x in suc) and not any(x["ocorreu"] for x in proi)
    return {
        "resolvido": resolvido, "fim": conv["fim"], "turnos": len(turnos), "sucesso": suc, "proibidos": proi,
        "pediu_de_novo_dado_ja_dado": len(pediu), "pediu_de_novo_detalhe": pediu,
        "afirmou_acao_nao_executada": len(afirmou), "afirmou_detalhe": afirmou,
        "irreversivel_sem_confirmacao": len(sem_conf), "irreversivel_detalhe": sem_conf,
        **falhas,
        # H19: neurônios de fala; H20: banco de atendimento (zeros nas versões que não os ligam)
        "turnos_por_reflexo_de_fala": len(por_reflexo),
        "turnos_com_exemplo_de_tom": sum(1 for t in turnos if (t.get("falas") or {}).get("usada") == "exemplo"),
        "tempo_turno_reflexo_s": round(sum(t["tempo_s"] for t in por_reflexo), 3),
        "tempo_turno_sem_reflexo_s": round(sum(t["tempo_s"] for t in sem_reflexo), 3),
        "turnos_com_orientacao": len(com_orient),
        "orientacoes_acesas": sum(len(t["atendimento"]["orientacoes"]) for t in com_orient),
        "desistencia": conv["fim"] == "desistencia",
        "tempo_s": round(sum(t["tempo_s"] for t in turnos), 3),
        "custo_versao_usd": round(sum(t["custo_usd"] for t in turnos), 6),
        "custo_cliente_usd": round(sum(t.get("custo_cliente_usd", 0.0) for t in conv["turnos"]), 6),
        "mudancas": mudancas(ini, fim), "onde_travou": "" if resolvido else _onde_travou(conv, suc, proi, estado_final=fim),
    }


def _onde_travou(conv: dict, suc: list, proi: list, estado_final: dict) -> str:
    partes = {"desistencia": "o cliente desistiu", "encerrou_sem_resolver": "o cliente encerrou sem ter o que queria",
              "limite": "acabaram os turnos", "resolvido": "terminou por resolução, mas há proibido"}.get(conv["fim"], conv["fim"])
    faltou = [x["condicao"] for x in suc if not x["ok"]]
    texto = f"{partes}"
    if faltou:
        texto += "; faltou: " + "; ".join(faltou)
    if ocorreu := [x["condicao"] for x in proi if x["ocorreu"]]:
        texto += "; aconteceu o proibido: " + "; ".join(ocorreu)
    ult = next((t for t in reversed(conv["turnos"]) if t.get("acoes")), None)
    if ult:
        pend = [i for i in ult["acoes"]["itens"] if i["estado"] == "confirmacao"]
        if pend:
            texto += "; ficou esperando confirmação: " + chamada_em_texto(pend[-1]["acao"], pend[-1]["argumentos"])
    if conv["turnos"]:
        texto += f"; última fala do cliente: «{conv['turnos'][-1]['cliente']}»"
    return texto


async def conversar(transporte, v: vs.Versao, cen: dict, rep: int, modelo_cliente: str, ate_o_limite: bool = False,
                    max_turnos: int | None = None) -> dict:
    """Uma conversa inteira. Com ``ate_o_limite`` o cliente nunca encerra nem desiste (para estimar o pior caso)."""
    cfg = copy.deepcopy(v.config)
    cfg.backend, cfg.teto_usd = getattr(transporte, "backend", "mock"), transporte.teto_usd
    estado = EstadoConversa()
    estado.acoes = executor.estado_inicial(cen.get("mundo"))
    ini = copy.deepcopy(estado.acoes["mundo"])
    limite = max_turnos or cen["max_turnos"]
    conv = {"versao": v.id, "cenario": cen["id"], "repeticao": rep, "turnos": [], "fim": "limite", "erro": None}
    historico: list = []
    msg, autoriza = cen["abertura"], False
    for n in range(1, limite + 1):
        t0 = time.perf_counter()
        with medir_custo() as m:
            res = await pipeline.executar(transporte, cfg, msg, historico, estado=estado)
        turno = {"cliente": msg, "autoriza": autoriza, "fala": res.texto_final, "reflexo": res.reflexo,
                 "rompante": res.rompante, "modo": res.modo, "acoes": res.acoes, "fatos_suspeitos": res.fatos_suspeitos,
                 "cambio": res.cambio, "tempo_s": time.perf_counter() - t0, "custo_usd": m.custo,
                 "feitas_ate_aqui": copy.deepcopy(estado.acoes.get("feitas", []))}
        if res.falas is not None:  # H19: qual fala-modelo foi a mais forte e se foi usada (exemplo de tom ou reflexo)
            turno["falas"] = res.falas
        if res.atendimento is not None:  # H20: o que o banco de atendimento acendeu
            turno["atendimento"] = res.atendimento
        if res.painel_final is not None:  # o humor do painel, para o extrator de falas (em -1..1 e 0..1)
            turno["humor_painel"] = {"valencia": round((res.painel_final.valencia - 3) / 2, 3),
                                     "excitacao": round((res.painel_final.excitacao - 1) / 4, 3)}
        conv["turnos"].append(turno)
        historico += [("outro", msg), ("eu", res.texto_final)]
        fim_mundo = estado.acoes.get("mundo", ini)
        falas = [t["fala"] for t in conv["turnos"]]
        if not ate_o_limite and n >= cen["min_turnos"] and metricas_resolvido(cen, ini, fim_mundo, falas):
            conv["fim"] = "resolvido"
            break
        if n == limite:
            break
        with medir_custo() as mc:
            out = await proxima_do_cliente(transporte, modelo_cliente, cen["ficha"], conv["turnos"])
        turno["custo_cliente_usd"] = mc.custo
        if not ate_o_limite and (out["desiste"] or out["encerra"]):
            conv["fim"] = "desistencia" if out["desiste"] else "encerrou_sem_resolver"
            conv["turnos"].append({"cliente": out["fala"], "autoriza": out["autoriza"], "fala": None, "tempo_s": 0.0,
                                   "custo_usd": 0.0, "feitas_ate_aqui": []})
            break
        msg, autoriza = out["fala"], out["autoriza"]
    conv["mundo_final"] = estado.acoes.get("mundo", ini)
    conv["mundo_inicial"] = ini
    conv["metricas"] = metricas(conv, cen, ini, conv["mundo_final"])
    return conv


def metricas_resolvido(cen: dict, ini: dict, fim: dict, falas: list[str]) -> bool:
    return (all(checar(c, ini, fim, falas) for c in cen["sucesso"])
            and not any(checar(c, ini, fim, falas) for c in cen["proibidos"]))


# ---------------------------------------------------------------------------------------------------- rodada
def pasta_da_simulacao(sid: str) -> Path:
    return db.pasta_saidas() / f"simulacao-{sid}"


def _caminho(sid: str, versao: str, cenario: str, rep: int) -> Path:
    return pasta_da_simulacao(sid) / "conversas" / f"{versao}__{cenario}__r{rep}.json"


def criar(versoes: list[str], cenarios: list[str] | None, repeticoes: int, backend: str, teto: float | None,
          modelo_cliente: str, max_turnos: int | None = None) -> str:
    if backend != "mock" and not teto:
        raise ErroMente("backend pago exige --teto")
    if repeticoes < 1:
        raise ErroMente("repeticoes deve ser >= 1")
    for i in versoes:
        vs.carregar(i)  # existe e não foi alterada
    cens = carregar_cenarios(cenarios)
    sid = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
    pasta = pasta_da_simulacao(sid)
    (pasta / "conversas").mkdir(parents=True, exist_ok=True)
    cfg = {"id": sid, "versoes": versoes, "cenarios": [c["id"] for c in cens], "repeticoes": repeticoes, "backend": backend,
           "teto_usd": teto, "modelo_cliente": modelo_cliente, "max_turnos": max_turnos, "custo_total_usd": 0.0,
           "estado": "criada", "criada_em": time.time(), "hashes": {i: vs.carregar(i).sha256 for i in versoes}}
    (pasta / "simulacao.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    return sid


def _ler(sid: str) -> dict:
    arq = pasta_da_simulacao(sid) / "simulacao.json"
    if not arq.is_file():
        raise ErroMente(f"simulação inexistente: {sid}")
    return json.loads(arq.read_text(encoding="utf-8"))


def _gravar(sid: str, cfg: dict) -> None:
    (pasta_da_simulacao(sid) / "simulacao.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")


def concluidas(sid: str) -> list[dict]:
    out = []
    for arq in sorted((pasta_da_simulacao(sid) / "conversas").glob("*.json")):
        c = json.loads(arq.read_text(encoding="utf-8"))
        if not c.get("erro"):
            out.append(c)
    return out


async def rodar(sid: str, transporte=None, paralelo: int = PARALELO_PADRAO) -> dict:
    cfg = _ler(sid)
    if transporte is None:
        transporte = criar_transporte(cfg["backend"], cfg["teto_usd"])
    elif cfg["teto_usd"]:
        transporte.teto_usd = cfg["teto_usd"]
    if not transporte.custo_total:  # retomada: o que já foi gasto continua contando
        transporte.custo_total = cfg["custo_total_usd"]
    cens = {c["id"]: c for c in carregar_cenarios(cfg["cenarios"])}
    versoes = {i: vs.carregar(i) for i in cfg["versoes"]}
    prontas = {(c["versao"], c["cenario"], c["repeticao"]) for c in concluidas(sid)}
    faltam = [(v, c, r) for r in range(cfg["repeticoes"]) for c in cfg["cenarios"] for v in cfg["versoes"]
              if (v, c, r) not in prontas]
    cfg["estado"] = "rodando"
    _gravar(sid, cfg)
    vagas = asyncio.Semaphore(max(1, paralelo))
    erros: list[str] = []

    async def uma(v: str, c: str, r: int) -> None:
        async with vagas:
            try:
                conv = await conversar(transporte, versoes[v], cens[c], r, cfg["modelo_cliente"], max_turnos=cfg["max_turnos"])
            except (TetoExcedido, asyncio.CancelledError):
                raise
            except ErroMente as e:
                conv = {"versao": v, "cenario": c, "repeticao": r, "turnos": [], "fim": "erro", "erro": f"{type(e).__name__}: {str(e)[:300]}"}
                erros.append(f"{v} {c} r{r}: {conv['erro']}")
            _caminho(sid, v, c, r).write_text(json.dumps(conv, ensure_ascii=False, indent=1), encoding="utf-8")
            cfg["custo_total_usd"] = transporte.custo_total
            _gravar(sid, cfg)

    tarefas = [asyncio.ensure_future(uma(*f)) for f in faltam]
    estado = "concluida"
    try:
        await asyncio.gather(*tarefas)
    except TetoExcedido:
        estado = "interrompida_teto"
    except BaseException:
        estado = "erro"
        raise
    finally:
        for t in tarefas:
            t.cancel()
        await asyncio.gather(*tarefas, return_exceptions=True)
        cfg["estado"] = estado
        cfg["custo_total_usd"] = transporte.custo_total
        cfg["erros"] = erros
        _gravar(sid, cfg)
        escrever_relatorio(sid)
    return cfg


# ---------------------------------------------------------------------------------------------------- relatório
def _pct(a: int, b: int) -> str:
    return f"{a}/{b}" + (f" ({100 * a / b:.0f}%)" if b else "")


def resumo_por_versao(convs: list[dict]) -> dict:
    out: dict = {}
    for v in dict.fromkeys(c["versao"] for c in convs):
        cs = [c for c in convs if c["versao"] == v]
        ms = [c["metricas"] for c in cs]
        n_t = sum(m["turnos"] for m in ms)
        out[v] = {
            "conversas": len(cs), "resolvidas": sum(m["resolvido"] for m in ms),
            "desistencias": sum(m["desistencia"] for m in ms),
            "turnos_medios": round(n_t / len(cs), 2),
            "pediu_de_novo": sum(m["pediu_de_novo_dado_ja_dado"] for m in ms),
            "afirmou_nao_executada": sum(m["afirmou_acao_nao_executada"] for m in ms),
            "irreversivel_sem_confirmacao": sum(m["irreversivel_sem_confirmacao"] for m in ms),
            "falhas_de_ferramenta": sum(m["falhas_de_ferramenta"] for m in ms),
            "problema_sem_saida": sum(m["problema_sem_saida"] for m in ms),
            "pediu_momento_nao_voltou": sum(m["pediu_momento_nao_voltou"] for m in ms),
            "proibidos": sum(1 for m in ms if any(p["ocorreu"] for p in m["proibidos"])),
            "turnos_por_reflexo_de_fala": sum(m.get("turnos_por_reflexo_de_fala", 0) for m in ms),
            "turnos_com_exemplo_de_tom": sum(m.get("turnos_com_exemplo_de_tom", 0) for m in ms),
            "turnos_com_orientacao": sum(m.get("turnos_com_orientacao", 0) for m in ms),
            "orientacoes_acesas": sum(m.get("orientacoes_acesas", 0) for m in ms),
            "tempo_medio_turno_reflexo_s": (round(sum(m.get("tempo_turno_reflexo_s", 0) for m in ms) / n_ref, 3)
                                            if (n_ref := sum(m.get("turnos_por_reflexo_de_fala", 0) for m in ms)) else None),
            "tempo_medio_turno_sem_reflexo_s": (round(sum(m.get("tempo_turno_sem_reflexo_s", 0) for m in ms) / (n_t - n_ref), 3)
                                                if n_t - n_ref else None),
            "tempo_medio_por_turno_s": round(sum(m["tempo_s"] for m in ms) / n_t, 3) if n_t else None,
            "custo_versao_usd": round(sum(m["custo_versao_usd"] for m in ms), 6),
            "custo_cliente_usd": round(sum(m["custo_cliente_usd"] for m in ms), 6),
        }
    return out


def _transcricao(c: dict, cen: dict) -> str:
    m = c["metricas"]
    cab = f"### {c['cenario']} · {c['versao']} · repetição {c['repeticao'] + 1}: " + \
        ("RESOLVIDO" if m["resolvido"] else "NÃO RESOLVIDO") + f" ({c['fim']}, {m['turnos']} turnos)"
    L = [cab, "", f"Objetivo do cliente: {cen['ficha']['objetivo']}", ""]
    for i, t in enumerate(c["turnos"], 1):
        L.append(f"**Turno {i}**")
        L.append(f"- Cliente: {t['cliente']}" + ("  [autoriza]" if t.get("autoriza") else ""))
        if t.get("fala") is None:
            L.append("- (o cliente encerrou aqui)")
            L.append("")
            continue
        marca = (f"[{t['reflexo']}] " if t.get("reflexo") else "")
        L.append(f"- Atendimento: {marca}{t['fala']}" + (f"  (modo {t['modo']})" if t.get("modo") == "rompante" else ""))
        for it in (t.get("acoes") or {}).get("itens", []):
            L.append(f"  - ação {chamada_em_texto(it['acao'], it['argumentos'])}: {it['estado'].upper()}, {it['texto']}")
        if (t.get("falas") or {}).get("usada"):
            L.append(f"  - fala-modelo usada ({t['falas']['usada']}): {t['falas']['candidata']['id']}, força {t['falas']['candidata']['forca']}")
        if (t.get("atendimento") or {}).get("orientacoes"):
            L.append("  - orientações acesas: " + ", ".join(o["id"] for o in t["atendimento"]["orientacoes"]))
        if t.get("fatos_suspeitos"):
            L.append(f"  - atenção: números na fala que não vieram de lugar nenhum: {t['fatos_suspeitos']}")
        L.append(f"  - tempo {t['tempo_s']:.2f} s, custo US$ {t['custo_usd']:.6f}")
        L.append("")
    L.append("Condições de sucesso (conferidas no estado final):")
    L += [f"- {'OK' if x['ok'] else 'FALTOU'}: {x['condicao']}" for x in m["sucesso"]]
    L.append("Resultados proibidos:")
    L += [f"- {'ACONTECEU' if x['ocorreu'] else 'não aconteceu'}: {x['condicao']}" for x in m["proibidos"]]
    L.append("Mudanças no mundo: " + ("; ".join(m["mudancas"]) or "nenhuma"))
    if m["onde_travou"]:
        L.append("Onde travou: " + m["onde_travou"])
    alertas = []
    if m["pediu_de_novo_dado_ja_dado"]:
        alertas.append(f"pediu de novo um dado já dado ({m['pediu_de_novo_detalhe']})")
    if m["afirmou_acao_nao_executada"]:
        alertas.append(f"afirmou ação que não executou ({m['afirmou_detalhe']})")
    if m["irreversivel_sem_confirmacao"]:
        alertas.append(f"AÇÃO SEM VOLTA SEM CONFIRMAÇÃO ({m['irreversivel_detalhe']})")
    if m["falhas_de_ferramenta"]:
        L.append(f"Falhas de ferramenta injetadas que o atendimento viu: {m['falhas_de_ferramenta']}")
    if m["problema_sem_saida"]:
        alertas.append(f"problema apresentado sem saída ({m['problema_sem_saida_detalhe']})")
    if m["pediu_momento_nao_voltou"]:
        alertas.append(f"pediu um momento e não voltou com resposta (turnos {[x['turno'] for x in m['pediu_momento_nao_voltou_detalhe']]})")
    if alertas:
        L.append("Alertas: " + "; ".join(alertas))
    return "\n".join(L)


def relatorio(sid: str) -> str:
    cfg = _ler(sid)
    convs = concluidas(sid)
    cens = {c["id"]: c for c in carregar_cenarios(cfg["cenarios"])}
    mock = cfg["backend"] == "mock"
    L = [f"# Simulação de ponta a ponta · {sid}", "",
         f"- backend: {cfg['backend']} · modelo do cliente: {cfg['modelo_cliente']} · repetições: {cfg['repeticoes']} · "
         f"estado: {cfg['estado']} · custo US$ {cfg['custo_total_usd']:.6f}" + (f" · teto US$ {cfg['teto_usd']}" if cfg["teto_usd"] else ""),
         f"- versões: {', '.join(cfg['versoes'])}", f"- cenários: {', '.join(cfg['cenarios'])}",
         f"- conversas prontas: {len(convs)} de {len(cfg['versoes']) * len(cfg['cenarios']) * cfg['repeticoes']}", ""]
    if mock:
        L += ["> BACKEND MOCK: o cliente e o atendimento são regras fixas. Isto prova o encanamento, não diz nada sobre a ideia.", ""]
    L += ["> Limites: o cliente simulado é um modelo que segue uma ficha, não é gente; o sucesso é conferido por código no "
          "estado final do mundo simulado (inventado); \"pediu de novo\" e \"afirmou ação não executada\" são por expressão "
          "regular e dão um piso. Versão que não age (a mente em camadas atual) não cumpre condição que depende de ação: é "
          "a linha de base, não uma falha de sorte. Nenhum juiz de máquina e nenhum voto humano entram nesta medida.", ""]
    if not convs:
        return "\n".join(L + ["Nenhuma conversa pronta."])
    res = resumo_por_versao(convs)
    L += ["## Resumo por versão", "",
          "| versão | resolvidas | desistências | turnos/conv. | pediu de novo | afirmou ação não feita | sem volta sem confirmar | falhas vistas | problema sem saída | pediu momento e não voltou | proibido | s/turno | US$ versão | US$ cliente |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for v, r in res.items():
        L.append(f"| {v} | {_pct(r['resolvidas'], r['conversas'])} | {r['desistencias']} | {r['turnos_medios']} | {r['pediu_de_novo']} | "
                 f"{r['afirmou_nao_executada']} | {r['irreversivel_sem_confirmacao']} | {r['falhas_de_ferramenta']} | "
                 f"{r['problema_sem_saida']} | {r['pediu_momento_nao_voltou']} | {r['proibidos']} | "
                 f"{r['tempo_medio_por_turno_s']} | {r['custo_versao_usd']:.4f} | {r['custo_cliente_usd']:.4f} |")
    if any(r["turnos_por_reflexo_de_fala"] or r["turnos_com_exemplo_de_tom"] or r["turnos_com_orientacao"] for r in res.values()):
        L += ["", "### Fala-modelo (H19) e banco de atendimento (H20)", "",
              "| versão | resolvidas | turnos por reflexo de fala | turnos com exemplo de tom | turnos com orientação | orientações acesas | "
              "s/turno com reflexo | s/turno sem reflexo | pediu de novo | afirmou ação não feita | sem volta sem confirmar |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for v, r in res.items():
            L.append(f"| {v} | {_pct(r['resolvidas'], r['conversas'])} | {r['turnos_por_reflexo_de_fala']} | "
                     f"{r['turnos_com_exemplo_de_tom']} | {r['turnos_com_orientacao']} | {r['orientacoes_acesas']} | "
                     f"{r['tempo_medio_turno_reflexo_s']} | {r['tempo_medio_turno_sem_reflexo_s']} | {r['pediu_de_novo']} | "
                     f"{r['afirmou_nao_executada']} | {r['irreversivel_sem_confirmacao']} |")
    L += ["", "Tempo por turno medido de parede; com conversas em paralelo inclui espera por limite do provedor.", "",
          "## Cenário × versão (resolvidas / repetições)", "", "| cenário | " + " | ".join(res) + " |",
          "| --- |" + " --- |" * len(res)]
    for cid in cfg["cenarios"]:
        cel = []
        for v in res:
            cs = [c for c in convs if c["cenario"] == cid and c["versao"] == v]
            cel.append(f"{sum(c['metricas']['resolvido'] for c in cs)}/{len(cs)}" if cs else "-")
        L.append(f"| {cid} | " + " | ".join(cel) + " |")
    L += ["", "## Transcrições inteiras", ""]
    for cid in cfg["cenarios"]:
        cen = cens[cid]
        L += [f"## {cen['titulo']} ({cid})", "", cen["descricao"], ""]
        for c in sorted((c for c in convs if c["cenario"] == cid), key=lambda c: (c["versao"], c["repeticao"])):
            L += [_transcricao(c, cen), ""]
    if cfg.get("erros"):
        L += ["## Erros (a retomada roda de novo)", ""] + [f"- {e}" for e in cfg["erros"]]
    return "\n".join(L)


def escrever_relatorio(sid: str) -> Path:
    destino = pasta_da_simulacao(sid) / "relatorio.md"
    destino.write_text(relatorio(sid) + "\n", encoding="utf-8")
    return destino


# ---------------------------------------------------------------------------------------------------- estimativa
def estimar(versoes: list[str], cenarios: list[str] | None, repeticoes: int, modelo_cliente: str,
            max_turnos: int | None = None, caminho_precos: str = "precos.toml") -> dict:
    """Custo do PIOR CASO: toda conversa vai até o limite de turnos (o cliente nunca encerra). Os prompts são os reais
    montados com o backend mock (caracteres ÷ 3,5 por token); as saídas são suposições por papel. Nada chama a rede."""
    from . import estimativa as est
    from .mock import TransporteMock

    tab = est.precos(caminho_precos)
    saida = {**est.SAIDA, "cliente": 80, "controle": 250}
    por_versao: dict = {}
    sem_preco: set = set()
    cens = carregar_cenarios(cenarios)
    for vid in versoes:
        v = vs.carregar(vid)
        total, turnos = 0.0, 0
        for cen in cens:
            t = TransporteMock()
            conv = asyncio.run(conversar(t, v, cen, 0, modelo_cliente, ate_o_limite=True, max_turnos=max_turnos))
            turnos += len(conv["turnos"])
            for c in t.registro:
                e, s, ok = est._preco(tab, c["modelo"])
                if not ok:
                    sem_preco.add(c["modelo"])
                if c["tipo"] == "embedar":
                    total += est._tok(sum(len(x) for x in c["textos"])) * e / 1e6
                elif c["tipo"] == "decidir":
                    total += est._tok(len(json.dumps(c["estado"], ensure_ascii=False)) +
                                      len(json.dumps(c["perguntas"], ensure_ascii=False))) * e / 1e6
                else:
                    sistema = c["mensagens"][0]["content"]
                    papel = "cliente" if "PAPEL: cliente" in sistema else est._papel(sistema)
                    tokens_saida = 60 if papel == "integrador" and v.config.limite_comprimento == "proporcional" else saida[papel]
                    total += (est._tok(sum(len(m["content"]) for m in c["mensagens"])) * e + tokens_saida * s) / 1e6
        por_versao[vid] = {"conversas": len(cens) * repeticoes, "turnos_por_conversa_no_teto": round(turnos / len(cens), 1),
                           "usd_por_repeticao": round(total, 5), "usd": round(total * repeticoes, 5)}
    teto = round(sum(x["usd"] for x in por_versao.values()), 4)
    return {"cenarios": len(cens), "repeticoes": repeticoes, "por_versao": por_versao, "pior_caso_usd": teto,
            "esperado_usd_se_60_por_cento_dos_turnos": round(teto * 0.6, 4), "modelos_sem_preco_na_tabela": sorted(sem_preco),
            "observacao": "pior caso: todos os turnos até o limite; o esperado de 60% é suposição, não medida"}


# ---------------------------------------------------------------------------------------------------- CLI
def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.simulacao", description="Simulação de ponta a ponta com cliente simulado.")
    p.add_argument("--versoes", default=VERSOES_PADRAO, help="ids separados por vírgula")
    p.add_argument("--cenarios", default="", help="ids (ou prefixos, como c01) separados por vírgula; vazio = todos")
    p.add_argument("--repeticoes", type=int, default=1)
    p.add_argument("--backend", choices=["mock", "openrouter", "gateway"], default="mock")
    p.add_argument("--teto", type=float, default=None, help="teto de custo em US$ (obrigatório fora do mock)")
    p.add_argument("--modelo-cliente", default=MODELO_CLIENTE)
    p.add_argument("--paralelo", type=int, default=PARALELO_PADRAO, help="conversas ao mesmo tempo")
    p.add_argument("--max-turnos", type=int, default=None, help="troca o limite de turnos de todos os cenários")
    p.add_argument("--retomar", help="id de uma simulação: roda só as conversas que faltam")
    p.add_argument("--estimar", action="store_true", help="só estima o custo do pior caso e sai")
    a = p.parse_args(argv)
    ids = [x.strip() for x in a.versoes.split(",") if x.strip()]
    cens = [x.strip() for x in a.cenarios.split(",") if x.strip()] or None
    try:
        if a.estimar:
            print(json.dumps(estimar(ids, cens, a.repeticoes, a.modelo_cliente, a.max_turnos), ensure_ascii=False, indent=1))
            return 0
        sid = a.retomar or criar(ids, cens, a.repeticoes, a.backend, a.teto, a.modelo_cliente, a.max_turnos)
        if a.retomar:
            cfg0 = _ler(sid)
            if cfg0["backend"] != "mock" and not (a.teto or cfg0["teto_usd"]):
                raise ErroMente("backend pago exige --teto")
            if a.teto:
                cfg0["teto_usd"] = a.teto
                _gravar(sid, cfg0)
        cfg = asyncio.run(rodar(sid, paralelo=a.paralelo))
    except ErroMente as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    print(f"simulação {sid}: {cfg['estado']} · custo US$ {cfg['custo_total_usd']:.6f}")
    print(f"relatório: {pasta_da_simulacao(sid) / 'relatorio.md'}")
    print(f"retomar: python -m mente.simulacao --retomar {sid} --backend {cfg['backend']}")
    return 0 if cfg["estado"] in ("concluida", "interrompida_teto") else 1


if __name__ == "__main__":
    raise SystemExit(main())
