"""Executor das ações (H18). As regras estão AQUI, em código, não em prompt:

- só se executa ação do catálogo, com argumentos válidos; ação desconhecida é recusada;
- ação sem volta só executa se (1) a mesma ação, com os mesmos argumentos efetivos, já tinha virado pedido de
  confirmação num turno anterior, (2) a fala daquele turno de fato perguntou, (3) a mensagem de agora é uma
  confirmação e (4) o pedido não venceu. Senão, vira pedido de confirmação;
- uma negação do cliente apaga o que estava esperando;
- o que o mundo recusa (prazo, política, inexistente) volta como "negado", com o motivo.

O estado das ações vive na conversa (``EstadoConversa.acoes``): {"mundo", "turno", "pendentes", "feitas"}.
A detecção de confirmação é por expressão regular: erra para o lado de não executar.
"""

from __future__ import annotations

import copy
import re
from dataclasses import asdict, dataclass, field

from . import afirmacoes, mundo as mundo_mod
from .acoes import POR_NOME, chamada_em_texto, sem_acento, validar

CONFIRMA, NEGA = "confirma", "nega"
_NEGACAO = re.compile(
    r"^(nao\b|n\b)|\b(nao (quero|precisa|pode|faz|faca|cancela|cancele|estorna|estorne|autorizo)|melhor nao|"
    r"deixa (pra la|quieto|como esta|assim)|desisti|espera|pera ai|perai|calma ai)\b")
_HESITACAO = re.compile(r"\b(nao|mas|so que|antes|depois|talvez|se|ainda|espero|aguardo|esperando|aguardando|esperar)\b")
_CONFIRMA_NO_COMECO = re.compile(
    r"^(sim|isso mesmo|isso ai|confirmo|confirmado|autorizo|pode(?= *(?:[,.!]|$)| sim| fazer| estornar| cancelar| ser)|"
    r"ok|okay|fechado|claro|com certeza|ta bom|tudo bem|beleza|positivo|manda ver|faz isso|faca isso)\b")
_CONFIRMA_FORTE = re.compile(
    r"\b(confirmo|ja confirmei|autorizo|pode (fazer|estornar|cancelar|seguir|mandar)( o (estorno|cancelamento))?|"
    r"estorna|estorne|cancela|cancele|sim,? pode( fazer| estornar| cancelar)?)\b")
_CONFIRMA_EM_QUALQUER_LUGAR = re.compile(r"\b(confirmo|autorizo|pode (estornar|cancelar|fazer)( sim)?)\b")


def ler_confirmacao(mensagem: str) -> str | None:
    """"confirma", "nega" ou None (nem uma coisa nem outra). Pergunta ou ressalva nunca confirma."""
    n = sem_acento(mensagem).strip(" .!-,\"'")
    if _NEGACAO.search(n):
        return NEGA
    # consentimento explícito à ação, numa frase que não é pergunta, vale mesmo com ressalva depois ("mas quero o gerente")
    for frase in re.split(r"(?<=[.!?;])\s+", mensagem):
        if not frase.rstrip().endswith("?") and _CONFIRMA_FORTE.search(sem_acento(frase)):
            return CONFIRMA
    if "?" in mensagem or _HESITACAO.search(n):
        return None
    if _CONFIRMA_NO_COMECO.search(n) or _CONFIRMA_EM_QUALQUER_LUGAR.search(n):
        return CONFIRMA
    return None


@dataclass
class Item:
    acao: str
    argumentos: dict
    estado: str  # feito | negado | confirmacao | invalida | recusada
    texto: str
    dados: dict = field(default_factory=dict)
    turno: int = 0
    reversivel: bool = True

    def para_dict(self) -> dict:
        return asdict(self)


def estado_inicial(ajustes: dict | None = None) -> dict:
    return {"mundo": mundo_mod.base(ajustes), "turno": 0, "pendentes": [], "feitas": []}


class Executor:
    """Um por turno. Trabalha numa cópia do estado das ações; ``fechar`` devolve o estado que a conversa passa a ter."""

    def __init__(self, estado: dict | None, mensagem: str, validade: int = 2) -> None:
        e = copy.deepcopy(estado) if estado and estado.get("mundo") else estado_inicial()
        self.mundo = e["mundo"]
        self.turno = e.get("turno", 0) + 1
        self.sinal = ler_confirmacao(mensagem)
        vivas = [p for p in e.get("pendentes", []) if self.turno - p["turno"] <= validade]
        self.pendentes = [] if self.sinal == NEGA else vivas
        self.feitas = list(e.get("feitas", []))
        self.itens: list[Item] = []
        # pergunta feita só em palavras no turno anterior ("posso estornar?"), sem a ação ter sido proposta
        p = e.get("pergunta_aberta") or {}
        self.perguntadas = set(p.get("acoes", [])) if p.get("turno") == self.turno - 1 and self.sinal == CONFIRMA else set()

    def _item(self, acao: str, args: dict, estado: str, texto: str, dados: dict | None = None) -> Item:
        a = POR_NOME.get(acao)
        it = Item(acao, args, estado, texto, dados or {}, self.turno, a.reversivel if a else True)
        self.itens.append(it)
        if estado in ("feito", "negado", "falhou"):
            self.feitas.append(it.para_dict())
        return it

    def executar(self, nome, argumentos=None) -> Item | None:
        """None quando a mesma ação, com os mesmos argumentos, já foi proposta neste turno."""
        argumentos = {} if argumentos is None else argumentos
        if not isinstance(nome, str) or nome not in POR_NOME:
            return self._item(str(nome)[:60], {}, "recusada", "ação que não existe no catálogo")
        args, erro = validar(nome, argumentos)
        if erro:
            return self._item(nome, {}, "invalida", erro)
        if any(i.estado != "falhou" and i.acao == nome and all(i.argumentos.get(k) == v for k, v in args.items()) for i in self.itens):
            return None
        if POR_NOME[nome].reversivel:
            if (f := mundo_mod.falhou(self.mundo, nome)) is not None:
                return self._item(nome, args, "falhou", "FALHA DA FERRAMENTA: " + f)
            ok, texto, dados = mundo_mod.aplicar(self.mundo, nome, args)
            return self._item(nome, args, "feito" if ok else "negado", texto, dados)
        # sem volta: ensaia numa cópia do mundo para saber se pode e com que argumentos efetivos
        ok, texto, dados = mundo_mod.aplicar(copy.deepcopy(self.mundo), nome, args)
        if not ok:
            return self._item(nome, args, "negado", texto)
        efetivos = {**args, **({"valor": dados["valor"]} if nome == "estornar" else {})}
        mesma = next((p for p in self.pendentes if p["acao"] == nome and p["argumentos"] == efetivos), None)
        if mesma is None and nome in self.perguntadas:  # o cliente disse sim à pergunta do turno anterior
            mesma = {"acao": nome, "argumentos": efetivos, "turno": self.turno - 1, "perguntada": True}
            self.pendentes.append(mesma)
        if mesma and self.sinal == CONFIRMA and mesma["perguntada"] and mesma["turno"] < self.turno:
            self.pendentes.remove(mesma)
            if (f := mundo_mod.falhou(self.mundo, nome)) is not None:
                self.pendentes.append(mesma)  # continua valendo: pode tentar de novo
                return self._item(nome, efetivos, "falhou", "FALHA DA FERRAMENTA: " + f)
            ok, texto, dados = mundo_mod.aplicar(self.mundo, nome, efetivos)
            return self._item(nome, efetivos, "feito" if ok else "negado", texto, dados)
        self.pendentes = [p for p in self.pendentes if not (p["acao"] == nome and p["argumentos"] == efetivos)]
        self.pendentes.append({"acao": nome, "argumentos": efetivos, "turno": self.turno, "perguntada": False})
        return self._item(nome, efetivos, "confirmacao",
                          f"NÃO foi feito: {chamada_em_texto(nome, efetivos)} não tem volta e espera a confirmação do cliente")

    def fechar(self, fala: str) -> dict:
        """Estado depois do turno. Um pedido de confirmação só passa a valer se a fala deste turno perguntou."""
        perguntou = afirmacoes.pede_confirmacao(fala)
        citadas = afirmacoes.sem_volta_mencionadas(fala)  # "pode ser?" sobre outra coisa não abre confirmação
        pend = [{**p, "perguntada": p["perguntada"] or (p["turno"] == self.turno and perguntou and p["acao"] in citadas)}
                for p in self.pendentes]
        aberta = {"turno": self.turno, "acoes": afirmacoes.sem_volta_mencionadas(fala)} if perguntou else None
        return {"mundo": self.mundo, "turno": self.turno, "pendentes": pend, "feitas": self.feitas, "pergunta_aberta": aberta}


def fatos_em_texto(estado: dict | None, maximo: int = 8) -> str:
    """Resultados de ações de turnos anteriores, como fatos que quem fala pode usar."""
    feitas = (estado or {}).get("feitas", [])[-maximo:]
    rot = {"feito": "FEITO", "negado": "NEGADO", "falhou": "FALHOU"}
    return "\n".join(f"- {rot[f['estado']]}: "
                     f"{chamada_em_texto(f['acao'], f['argumentos'])} → {f['texto']}" for f in feitas)


def pendentes_em_texto(estado: dict | None, *, explicito: bool = False) -> str:
    prefixo = "AINDA NÃO FEITO (aguardando o cliente confirmar): " if explicito else ""
    return "\n".join(f"- {prefixo}{chamada_em_texto(p['acao'], p['argumentos'])}" for p in (estado or {}).get("pendentes", []))


def resultados_em_texto(itens: list, anteriores: list[dict] = (), *, explicito: bool = False) -> str:
    """O que as ações DESTE turno deram, como o integrador as recebe (e, se ``anteriores`` vier, os fatos já obtidos antes)."""
    rot_conf = "AINDA NÃO FEITO (aguardando o cliente confirmar)" if explicito else "AGUARDANDO CONFIRMAÇÃO DO CLIENTE (NÃO foi feito)"
    rot = {"feito": "FEITO", "negado": "NEGADO", "falhou": "FALHOU", "confirmacao": rot_conf,
           "invalida": "NÃO EXECUTADA (inválida)", "recusada": "NÃO EXECUTADA (fora do catálogo)"}
    linhas = []
    for i in itens:
        if i.acao == "pedir_dado" and i.estado == "feito":
            linhas.append(f"- PRECISA DO CLIENTE: {i.texto}")
            continue
        linhas.append(f"- {rot.get(i.estado, i.estado)}: {chamada_em_texto(i.acao, i.argumentos)} → {i.texto}")
    if anteriores:
        atuais = {(i.acao, tuple(sorted(i.argumentos.items()))) for i in itens}
        passados = [
            f"- JÁ OBTIDO EM TURNO ANTERIOR ({chamada_em_texto(f['acao'], f['argumentos'])}): {f['texto']}"
            for f in anteriores
            if f["estado"] == "feito" and f["acao"] != "pedir_dado"
            and (f["acao"], tuple(sorted(f["argumentos"].items()))) not in atuais
        ]
        if passados:
            linhas.extend(passados)
    return "\n".join(linhas)


def texto_para_checar_fatos(feitas: list[dict], itens: list[Item] = ()) -> str:
    """Números que a fala pode citar porque vieram de resultados (com as grafias usuais de valor)."""
    textos = [f["texto"] for f in feitas] + [i.texto for i in itens]
    extras = []
    for t in textos:
        for inteiro, centavos in re.findall(r"R\$ ([\d.]+),(\d{2})", t):
            n = inteiro.replace(".", "")
            extras += [n, f"{n},{centavos}", f"{n}.{centavos}"]
    return " ".join(textos + extras)
