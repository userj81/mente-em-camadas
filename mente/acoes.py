"""Catálogo FECHADO de ações do atendimento (H18). Cada ação declara os argumentos e se tem volta.

Nada fora daqui é executado. A validação dos argumentos é código: argumento desconhecido, ausente ou fora do formato
torna a proposta inválida. As regras do mundo (prazo, política, estoque) ficam em ``mundo.py``; a regra da confirmação,
em ``executor.py``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

ASSUNTOS = ("troca", "devolucao", "garantia", "entrega", "estorno", "fidelidade")
CAMPOS_PEDIVEIS = ("pedido", "produto", "motivo", "data", "cliente")
NOMES_DOS_CAMPOS = {
    "pedido": "o número do pedido", "produto": "qual é o produto", "motivo": "o motivo", "data": "a data desejada",
    "cliente": "o código de cliente",
}


@dataclass(frozen=True)
class Arg:
    nome: str
    tipo: str  # pedido | cliente | texto | produto | valor | data | assunto | campo
    descricao: str
    obrigatorio: bool = True


@dataclass(frozen=True)
class Acao:
    nome: str
    descricao: str
    args: tuple[Arg, ...]
    reversivel: bool = True
    leitura: bool = False  # só consulta: não muda o mundo
    neuronio: str = ""  # a pergunta de sim ou não do neurônio de ação (forma "só Jev")


def _pedido(obrigatorio: bool = True) -> Arg:
    return Arg("pedido", "pedido", "número do pedido, no formato P-0000", obrigatorio)


_PRODUTO = Arg("produto", "produto", "nome do produto")

CATALOGO: tuple[Acao, ...] = (
    Acao("consultar_pedido", "Consulta a situação, os itens e as datas de um pedido.", (_pedido(),), leitura=True,
         neuronio="Para resolver agora, é preciso consultar a situação ou a entrega de um pedido?"),
    Acao("consultar_cobrancas", "Consulta as cobranças e os estornos de um pedido.", (_pedido(),), leitura=True,
         neuronio="Para resolver agora, é preciso consultar as cobranças de um pedido (valor cobrado, cobrança repetida)?"),
    Acao("consultar_preco", "Consulta o preço vigente de um produto, com a data desde quando vale.", (_PRODUTO,), leitura=True,
         neuronio="Para resolver agora, é preciso consultar o preço de um produto?"),
    Acao("consultar_estoque", "Consulta se há um produto em estoque.", (_PRODUTO,), leitura=True,
         neuronio="Para resolver agora, é preciso consultar se há um produto em estoque?"),
    Acao("consultar_fidelidade", "Consulta os pontos do programa de fidelidade de um cliente.",
         (Arg("cliente", "cliente", "código de cliente, no formato C-000"),), leitura=True,
         neuronio="Para resolver agora, é preciso consultar os pontos de fidelidade do cliente?"),
    Acao("consultar_politica", "Consulta a regra da loja sobre um assunto.",
         (Arg("assunto", "assunto", "um de: " + ", ".join(ASSUNTOS)),), leitura=True,
         neuronio="Para resolver agora, é preciso consultar uma regra da loja (prazo de troca, devolução, garantia)?"),
    Acao("abrir_troca", "Abre um pedido de troca por defeito.", (_pedido(), Arg("motivo", "texto", "o defeito ou o motivo")),
         neuronio="O cliente quer trocar um produto e é o caso de abrir a troca agora?"),
    Acao("reagendar_entrega", "Remarca a data de entrega de um pedido ainda não entregue.",
         (_pedido(), Arg("data", "data", "nova data, AAAA-MM-DD ou DD/MM")),
         neuronio="O cliente quer mudar a data da entrega e é o caso de remarcar agora?"),
    Acao("registrar_reclamacao", "Registra uma reclamação formal.",
         (Arg("descricao", "texto", "o que aconteceu"), _pedido(obrigatorio=False)),
         neuronio="É o caso de registrar uma reclamação formal agora?"),
    Acao("estornar", "Devolve dinheiro de um pedido (sem volta). Sem valor, estorna o que a política permite.",
         (_pedido(), Arg("valor", "valor", "valor em reais", obrigatorio=False)), reversivel=False,
         neuronio="O cliente quer o dinheiro de volta e é o caso de fazer o estorno agora?"),
    Acao("cancelar_pedido", "Cancela um pedido ainda não enviado, com estorno automático (sem volta).", (_pedido(),),
         reversivel=False, neuronio="O cliente quer cancelar um pedido e é o caso de cancelar agora?"),
    Acao("pedir_dado", "Pede ao cliente um dado que falta para resolver.",
         (Arg("campo", "campo", "um de: " + ", ".join(CAMPOS_PEDIVEIS)),)),
    Acao("transferir_para_humano", "Passa o atendimento para uma pessoa responsável.",
         (Arg("motivo", "texto", "por que passar"),)),
)

POR_NOME: dict[str, Acao] = {a.nome: a for a in CATALOGO}
LIMITE_TEXTO = 300


def sem_acento(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def normalizar_pedido(v) -> str | None:
    m = re.fullmatch(r"\s*(?:pedido\s*)?(?:p\s*[-–]?\s*)?(\d{4})\s*", sem_acento(v))
    return f"P-{m.group(1)}" if m else None


def normalizar_cliente(v) -> str | None:
    m = re.fullmatch(r"\s*c\s*[-–]?\s*(\d{3})\s*", sem_acento(v))
    return f"C-{m.group(1)}" if m else None


def normalizar_data(v, ano: int = 2026, mes_atual: int = 11) -> str | None:
    """``AAAA-MM-DD`` fica; ``DD/MM`` ganha o ano (o seguinte, se o mês já passou)."""
    t = str(v).strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        a, mm, d = (int(x) for x in m.groups())
    else:
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", t)
        if not m:
            return None
        d, mm = int(m.group(1)), int(m.group(2))
        a = int(m.group(3)) if m.group(3) else (ano if mm >= mes_atual else ano + 1)
    try:
        from datetime import date

        return date(a, mm, d).isoformat()
    except ValueError:
        return None


def normalizar_valor(v) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        x = float(v)
    else:
        t = sem_acento(v).replace("r$", "").strip()
        if "," in t:
            t = t.replace(".", "").replace(",", ".")
        try:
            x = float(t)
        except ValueError:
            return None
    return round(x, 2) if 0 < x < 1e9 else None


def _normalizar(arg: Arg, valor) -> object | None:
    if arg.tipo == "pedido":
        return normalizar_pedido(valor)
    if arg.tipo == "cliente":
        return normalizar_cliente(valor)
    if arg.tipo == "data":
        return normalizar_data(valor)
    if arg.tipo == "valor":
        return normalizar_valor(valor)
    if not isinstance(valor, str):
        return None
    t = " ".join(valor.split())
    if not t:
        return None
    if arg.tipo == "assunto":
        t = sem_acento(t)
        return t if t in ASSUNTOS else None
    if arg.tipo == "campo":
        t = sem_acento(t)
        return t if t in CAMPOS_PEDIVEIS else None
    return t[:LIMITE_TEXTO]


def validar(nome: str, argumentos) -> tuple[dict, str | None]:
    """(argumentos normalizados, erro). ``nome`` deve existir no catálogo. Valor vazio de opcional é ignorado."""
    acao = POR_NOME[nome]
    if not isinstance(argumentos, dict):
        return {}, "argumentos não são um objeto"
    conhecidos = {a.nome for a in acao.args}
    extras = sorted(str(k) for k in argumentos if k not in conhecidos)
    if extras:
        return {}, "argumento desconhecido: " + ", ".join(extras)
    out: dict = {}
    for a in acao.args:
        bruto = argumentos.get(a.nome)
        if bruto is None or (isinstance(bruto, str) and not bruto.strip()):
            if a.obrigatorio:
                return {}, f"falta o argumento {a.nome}"
            continue
        v = _normalizar(a, bruto)
        if v is None:
            return {}, f"argumento {a.nome} inválido: {str(bruto)[:60]!r}"
        out[a.nome] = v
    return out, None


def catalogo_em_texto() -> str:
    """O catálogo como o planejador e o controle o recebem (o mesmo texto para os dois)."""
    linhas = []
    for a in CATALOGO:
        args = "; ".join(f"{x.nome}{'' if x.obrigatorio else ' (opcional)'}: {x.descricao}" for x in a.args)
        volta = "" if a.reversivel else " [SEM VOLTA: exige confirmação do cliente]"
        linhas.append(f"- {a.nome}{volta}: {a.descricao} Argumentos: {args}.")
    return "\n".join(linhas)


def chamada_em_texto(nome: str, argumentos: dict) -> str:
    return f"{nome}(" + ", ".join(f"{k}={v}" for k, v in argumentos.items()) + ")"
