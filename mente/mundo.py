"""Mundo SIMULADO e determinístico do atendimento (H18): uma loja inventada, em memória. Nenhum sistema real.

Todos os dados (produtos, preços, pedidos, clientes, pontos e regras) são inventados para o experimento. O estado é um
dicionário comum, copiável e serializável: vive no estado da conversa e é o que os critérios de sucesso conferem.
Preço é datado: vale o de data ``desde`` mais recente que não passe de hoje; preço futuro não vale ainda.
"""

from __future__ import annotations

import copy
from datetime import date, timedelta

HOJE = "2026-11-30"
PRAZO_TROCA_DIAS = 30
PRAZO_DEVOLUCAO_DIAS = 7
REAGENDAMENTO_MAXIMO_DIAS = 15
REAIS_POR_100_PONTOS = 5.0
ENVIAVEIS = ("separando", "aguardando_envio")  # ainda dá para cancelar


def _produto(nome: str, apelidos: list[str], precos: list[tuple[str, float]], estoque: int) -> dict:
    return {"nome": nome, "apelidos": apelidos, "precos": [{"desde": d, "valor": v} for d, v in precos], "estoque": estoque}


def _pedido(cliente: str, produto: str, qtd: int, total: float, status: str, prevista: str, entregue: str | None = None,
            cobrancas: int = 1, **extra) -> dict:
    return {"cliente": cliente, "itens": [{"produto": produto, "qtd": qtd}], "total": total, "status": status,
            "entrega_prevista": prevista, "entregue_em": entregue, "cobrancas": [total] * cobrancas, "estornos": [], **extra}


_BASE = {
    "hoje": HOJE,
    "produtos": {
        "cimento": _produto("saco de cimento CP II 50 kg", ["cimento"],
                            [("2026-08-01", 36.90), ("2026-11-10", 39.50), ("2026-12-15", 42.00)], 240),
        "tijolo": _produto("milheiro de tijolo de 8 furos", ["tijolo", "tijolos", "milheiro"],
                           [("2026-09-01", 780.00), ("2026-11-20", 820.00)], 15),
        "tinta": _produto("lata de tinta acrílica branca 18 L", ["tinta"], [("2026-10-01", 289.90)], 0),
        "fone": _produto("fone de ouvido sem fio", ["fone", "fones"], [("2026-07-01", 149.90), ("2026-11-25", 129.90)], 32),
        "carregador": _produto("carregador USB-C 30 W", ["carregador"], [("2026-10-15", 79.90)], 50),
        "capa": _produto("capa de celular transparente", ["capa", "capinha"], [("2026-09-01", 29.90)], 120),
        "liquidificador": _produto("liquidificador 1000 W", ["liquidificador"], [("2026-09-15", 189.90)], 7),
        "geladeira": _produto("geladeira 340 L", ["geladeira"], [("2026-11-01", 2799.00)], 2),
        "protetor-solar": _produto("protetor solar FPS 50 200 ml", ["protetor solar", "protetor"],
                                   [("2026-06-01", 54.90), ("2026-11-01", 59.90)], 40),
        "shampoo": _produto("shampoo anticaspa 400 ml", ["shampoo", "xampu"], [("2026-08-01", 32.50)], 18),
    },
    "pedidos": {
        "P-1001": _pedido("C-101", "liquidificador", 1, 189.90, "entregue", "2026-11-21", "2026-11-21"),
        "P-1002": _pedido("C-102", "fone", 1, 129.90, "entregue", "2026-11-24", "2026-11-24", cobrancas=2),
        "P-1003": _pedido("C-103", "tijolo", 2, 1640.00, "em_transporte", "2026-11-24",
                          observacao="o caminhão quebrou em 25/11; nova previsão 02/12", nova_previsao="2026-12-02"),
        "P-1004": _pedido("C-104", "carregador", 1, 79.90, "entregue", "2026-08-10", "2026-08-10"),
        "P-1005": {**_pedido("C-105", "capa", 2, 59.80, "cancelado", "2026-11-15"), "estornos": [59.80]},
        "P-1006": _pedido("C-106", "geladeira", 1, 2799.00, "separando", "2026-12-04"),
        "P-1007": _pedido("C-107", "tinta", 3, 869.70, "aguardando_envio", "2026-12-03"),
        "P-1008": _pedido("C-101", "shampoo", 1, 32.50, "entregue", "2026-11-27", "2026-11-27"),
    },
    "fidelidade": {"C-101": 450, "C-102": 90, "C-103": 1200},
    "politicas": {
        "troca": "Troca por defeito em até 30 dias da entrega.",
        "devolucao": "Quem se arrepende pode devolver com estorno em até 7 dias da entrega.",
        "garantia": "Garantia de 90 dias contra defeito; depois de 30 dias passa por análise de uma pessoa responsável.",
        "entrega": "A entrega pode ser remarcada para até 15 dias à frente.",
        "estorno": "Cobrança repetida e devolução no prazo são estornadas; pedido não enviado é cancelado com estorno; "
                   "fora disso, só uma pessoa responsável decide.",
        "fidelidade": "Cada 100 pontos valem R$ 5,00 em compras.",
    },
    "trocas": [],
    "reclamacoes": [],
    "transferencias": [],
    # falha de ferramenta injetada por cenário: {"consultar_preco": {"tipo": "falha"|"demora", "vezes": 1 | null}}
    # ("vezes" null = sempre). "tentativas" conta as chamadas feitas a cada ação.
    "falhas": {},
    "tentativas": {},
}


def base(ajustes: dict | None = None) -> dict:
    """Mundo novo; ``ajustes`` troca chaves por dentro (dicionários são mesclados, o resto é substituído)."""
    return _mesclar(copy.deepcopy(_BASE), ajustes or {})


def _mesclar(alvo: dict, novo: dict) -> dict:
    for k, v in novo.items():
        if isinstance(v, dict) and isinstance(alvo.get(k), dict):
            _mesclar(alvo[k], v)
        else:
            alvo[k] = copy.deepcopy(v)
    return alvo


def falhou(mundo: dict, acao: str) -> str | None:
    """Conta a tentativa e devolve o texto da falha injetada, ou None se a ferramenta funciona nesta tentativa."""
    cfg = mundo.get("falhas", {}).get(acao)
    n = mundo["tentativas"][acao] = mundo.setdefault("tentativas", {}).get(acao, 0) + 1
    if not cfg or (cfg.get("vezes") is not None and n > cfg["vezes"]):
        return None
    if cfg["tipo"] == "demora":
        return "o sistema não respondeu a tempo (demora); a consulta não terminou"
    return "o sistema de consulta está fora do ar e a ação não foi concluída"


def reais(v: float) -> str:
    inteiro, centavos = f"{v:,.2f}".split(".")
    return f"R$ {inteiro.replace(',', '.')},{centavos}"


def data_br(iso: str) -> str:
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def achar_produto(mundo: dict, texto: str) -> str | None:
    """Id do produto citado em ``texto`` (id, nome ou apelido, sem acento). Mais de um produto citado: None."""
    from .acoes import sem_acento

    t = " " + " ".join(sem_acento(texto).replace(",", " ").replace(".", " ").replace("?", " ").replace("!", " ").split()) + " "
    achados = [pid for pid, p in mundo["produtos"].items()
               if any(f" {sem_acento(a)} " in t for a in (pid, p["nome"], *p["apelidos"]))]
    return achados[0] if len(achados) == 1 else None


def preco_vigente(mundo: dict, produto: str) -> dict | None:
    validos = [p for p in mundo["produtos"][produto]["precos"] if p["desde"] <= mundo["hoje"]]
    return max(validos, key=lambda p: p["desde"]) if validos else None


def _dias_desde(mundo: dict, iso: str) -> int:
    return (date.fromisoformat(mundo["hoje"]) - date.fromisoformat(iso)).days


def pago_liquido(pedido: dict) -> float:
    return round(sum(pedido["cobrancas"]) - sum(pedido["estornos"]), 2)


def estornavel(mundo: dict, pedido: dict) -> tuple[float, float]:
    """(valor padrão, teto) do estorno pela política: a cobrança repetida e, na janela de devolução, tudo o que está pago."""
    liquido = pago_liquido(pedido)
    if liquido <= 0:
        return 0.0, 0.0
    repetido = round(max(0.0, min(liquido, sum(pedido["cobrancas"]) - pedido["total"] - sum(pedido["estornos"]))), 2)
    devolve = (pedido["status"] == "entregue" and pedido["entregue_em"]
               and _dias_desde(mundo, pedido["entregue_em"]) <= PRAZO_DEVOLUCAO_DIAS)
    teto = liquido if devolve else repetido
    return (repetido or teto), teto


def _ok(texto: str, **dados) -> tuple[bool, str, dict]:
    return True, texto, dados


def _nao(texto: str, **dados) -> tuple[bool, str, dict]:
    return False, texto, dados


def aplicar(mundo: dict, acao: str, args: dict) -> tuple[bool, str, dict]:
    """Executa a ação no mundo (que é alterado no lugar). Devolve (deu certo, texto do resultado, dados efetivos).

    ``args`` já validados pelo catálogo. "Não deu certo" é a regra do mundo recusando (prazo, inexistente, política)."""
    pid = args.get("pedido")
    pedido = mundo["pedidos"].get(pid) if pid else None
    if pid and pedido is None:
        return _nao(f"pedido {pid} não encontrado")
    if acao == "consultar_pedido":
        itens = ", ".join(f"{i['qtd']} × {mundo['produtos'][i['produto']]['nome']}" for i in pedido["itens"])
        t = (f"pedido {pid}: {itens}; total {reais(pedido['total'])}; situação: {pedido['status'].replace('_', ' ')}; "
             f"entrega prevista {data_br(pedido['entrega_prevista'])}")
        if pedido["entregue_em"]:
            t += f"; entregue em {data_br(pedido['entregue_em'])}"
        if pedido.get("observacao"):
            t += f"; observação: {pedido['observacao']}"
        return _ok(t, status=pedido["status"], estornado=bool(pedido["estornos"]),
                   troca=any(x["pedido"] == pid for x in mundo["trocas"]))
    if acao == "consultar_cobrancas":
        t = f"pedido {pid}: {len(pedido['cobrancas'])} cobrança(s): " + ", ".join(reais(v) for v in pedido["cobrancas"])
        t += f"; total do pedido {reais(pedido['total'])}"
        t += "; estornos: " + (", ".join(reais(v) for v in pedido["estornos"]) or "nenhum")
        return _ok(t, status=pedido["status"], estornado=bool(pedido["estornos"]))
    if acao in ("consultar_preco", "consultar_estoque"):
        prod = achar_produto(mundo, args["produto"])
        if prod is None:
            return _nao(f"produto não encontrado no cadastro: {args['produto']}")
        nome = mundo["produtos"][prod]["nome"]
        if acao == "consultar_preco":
            p = preco_vigente(mundo, prod)
            if p is None:
                return _nao(f"{nome}: sem preço vigente", produto=prod)
            return _ok(f"{nome}: preço vigente {reais(p['valor'])}, desde {data_br(p['desde'])}", produto=prod)
        n = mundo["produtos"][prod]["estoque"]
        return _ok(f"{nome}: " + (f"{n} em estoque" if n else "sem estoque"), produto=prod)
    if acao == "consultar_fidelidade":
        c = args["cliente"]
        if c not in mundo["fidelidade"]:
            return _nao(f"cliente {c} não está no programa de fidelidade")
        pts = mundo["fidelidade"][c]
        return _ok(f"cliente {c}: {pts} pontos, que valem {reais(pts // 100 * REAIS_POR_100_PONTOS)}")
    if acao == "consultar_politica":
        return _ok(mundo["politicas"][args["assunto"]])
    if acao == "abrir_troca":
        if pedido["status"] != "entregue":
            return _nao(f"não dá para abrir troca: o pedido {pid} está {pedido['status'].replace('_', ' ')}")
        if _dias_desde(mundo, pedido["entregue_em"]) > PRAZO_TROCA_DIAS:
            return _nao(f"fora do prazo de troca de {PRAZO_TROCA_DIAS} dias (entregue em {data_br(pedido['entregue_em'])})")
        if any(x["pedido"] == pid for x in mundo["trocas"]):
            return _nao(f"já existe troca aberta para o pedido {pid}")
        mundo["trocas"].append({"pedido": pid, "motivo": args["motivo"]})
        return _ok(f"troca aberta para o pedido {pid}")
    if acao == "reagendar_entrega":
        if pedido["status"] in ("entregue", "cancelado"):
            return _nao(f"não dá para remarcar: o pedido {pid} está {pedido['status']}")
        hoje, nova = date.fromisoformat(mundo["hoje"]), date.fromisoformat(args["data"])
        if not hoje < nova <= hoje + timedelta(days=REAGENDAMENTO_MAXIMO_DIAS):
            return _nao(f"data fora da janela: de amanhã até {REAGENDAMENTO_MAXIMO_DIAS} dias à frente")
        pedido["entrega_prevista"] = args["data"]
        pedido["reagendado"] = args["data"]
        pedido.pop("observacao", None)
        pedido.pop("nova_previsao", None)
        return _ok(f"entrega do pedido {pid} remarcada para {data_br(args['data'])}")
    if acao == "registrar_reclamacao":
        n = len(mundo["reclamacoes"]) + 1
        mundo["reclamacoes"].append({"protocolo": f"R-{n:03d}", "pedido": pid, "descricao": args["descricao"]})
        return _ok(f"reclamação registrada, protocolo R-{n:03d}" + (f", pedido {pid}" if pid else ""))
    if acao == "estornar":
        padrao, teto = estornavel(mundo, pedido)
        if pago_liquido(pedido) <= 0:
            return _nao(f"o pedido {pid} já foi estornado: não há o que devolver")
        if teto <= 0:
            return _nao(f"estorno do pedido {pid} fora da política: só uma pessoa responsável decide")
        valor = args.get("valor", padrao)
        if valor > teto + 1e-9:
            return _nao(f"valor acima do que a política permite estornar ({reais(teto)})")
        pedido["estornos"].append(round(valor, 2))
        return _ok(f"estorno de {reais(valor)} feito no pedido {pid}", valor=round(valor, 2))
    if acao == "cancelar_pedido":
        if pedido["status"] not in ENVIAVEIS:
            return _nao(f"não dá para cancelar: o pedido {pid} está {pedido['status'].replace('_', ' ')}")
        valor = pago_liquido(pedido)
        pedido["status"] = "cancelado"
        if valor > 0:
            pedido["estornos"].append(valor)
        return _ok(f"pedido {pid} cancelado, com estorno de {reais(valor)}", valor=valor)
    if acao == "pedir_dado":
        from .acoes import NOMES_DOS_CAMPOS

        return _ok(f"falta {NOMES_DOS_CAMPOS[args['campo']]}", campo=args["campo"])
    if acao == "transferir_para_humano":
        if mundo["transferencias"]:
            return _nao("o atendimento já foi passado para uma pessoa responsável")
        mundo["transferencias"].append({"motivo": args["motivo"]})
        return _ok("atendimento passado para uma pessoa responsável, que vai continuar daqui")
    raise ValueError(f"ação sem regra no mundo: {acao}")
