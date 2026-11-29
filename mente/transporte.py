"""Camada de transporte plugável: mock (testes), openrouter (direto) e gateway (proxy compatível).

Interface única, usada por todos os papéis:
  - ``decidir``: chamada de decisão (Jev): estado + perguntas -> respostas com probabilidades.
  - ``chat``: chamada de LLM comum -> texto.
  - ``embedar``: textos -> vetores, em lotes e com cache em disco (cada texto é embedado uma vez só).
Cada transporte soma o custo informado em ``usage.cost`` e respeita um teto opcional.
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import json
import time
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from . import jev, vetores
from .erros import ErroTransporte, JevIndisponivel, TetoExcedido

BASE_OPENROUTER = "https://openrouter.ai/api/v1"

# Medidores abertos no contexto atual. Cada conversa em paralelo tem o seu contexto, então o custo de um turno não
# soma o que as outras gastaram no mesmo intervalo.
_MEDIDORES: contextvars.ContextVar[tuple] = contextvars.ContextVar("medidores", default=())


@dataclass
class Medidor:
    custo: float = 0.0


@contextlib.contextmanager
def medir_custo():
    """Soma o custo das chamadas feitas dentro do bloco (e das tarefas criadas nele)."""
    m = Medidor()
    marca = _MEDIDORES.set(_MEDIDORES.get() + (m,))
    try:
        yield m
    finally:
        _MEDIDORES.reset(marca)


@dataclass
class Uso:
    entrada: int = 0
    saida: int = 0
    custo: float = 0.0


class Transporte:
    """Base: contabiliza custo, aplica o teto e guarda os embeddings em cache."""

    arquivo_cache_embeddings = "embeddings.db"  # em saidas/; o mock usa outro arquivo
    sintetico = False  # True só no mock: nada do que ele devolve é medida de modelo

    def __init__(self, teto_usd: float | None = None) -> None:
        self.teto_usd = teto_usd
        self.custo_total = 0.0
        self.chamadas: list[dict] = []
        self.memo: dict = {}  # estruturas que valem enquanto o transporte vive (ex.: o banco de conceitos vetorizado)
        self._trava: tuple | None = None  # (laço, trava): evita embedar o mesmo texto duas vezes em paralelo

    def _antes(self) -> None:
        if self.teto_usd is not None and self.custo_total >= self.teto_usd:
            raise TetoExcedido(f"teto de US$ {self.teto_usd:.4f} atingido (gasto US$ {self.custo_total:.6f})")

    def _depois(self, tipo: str, modelo: str, uso: Uso) -> None:
        self.custo_total += uso.custo
        for m in _MEDIDORES.get():
            m.custo += uso.custo
        self.chamadas.append(
            {"tipo": tipo, "modelo": modelo, "entrada": uso.entrada, "saida": uso.saida, "custo": uso.custo}
        )

    async def decidir(self, modelo: str, estado, perguntas: dict) -> dict:
        """Devolve o dicionário ``answers`` no formato do Jev."""
        raise NotImplementedError

    async def chat(self, modelo: str, mensagens: list[dict], max_tokens: int = 600, temperatura: float = 0.7) -> str:
        raise NotImplementedError

    async def embedar(self, modelo: str, textos: list[str]) -> list[list[float]]:
        """Um vetor por texto, na ordem pedida. Só o que não está no cache vai ao provedor, em lotes de
        ``LOTE_EMBEDDINGS``; cada lote é gravado assim que chega (uma falha no meio não perde o que já veio)."""
        textos = list(textos)
        if not textos:
            return []
        laco = asyncio.get_running_loop()
        if self._trava is None or self._trava[0] is not laco:
            self._trava = (laco, asyncio.Lock())
        async with self._trava[1]:
            unicos = list(dict.fromkeys(textos))
            tem = vetores.ler_cache(self.arquivo_cache_embeddings, modelo, unicos)
            faltam = [x for x in unicos if x not in tem]
            for i in range(0, len(faltam), LOTE_EMBEDDINGS):
                lote = faltam[i : i + LOTE_EMBEDDINGS]
                self._antes()
                novos, uso = await self._embedar_lote(modelo, lote)
                self._depois("embedding", modelo, uso)
                if len(novos) != len(lote):
                    raise ErroTransporte(f"o provedor devolveu {len(novos)} vetores para {len(lote)} textos")
                par = dict(zip(lote, novos))
                vetores.gravar_cache(self.arquivo_cache_embeddings, modelo, par)
                tem.update(par)
            return [tem[x] for x in textos]

    async def _embedar_lote(self, modelo: str, textos: list[str]) -> tuple[list[list[float]], Uso]:
        raise NotImplementedError

    async def uso_da_chave(self) -> dict:
        raise NotImplementedError


class _TransporteHttp(Transporte):
    """Lógica comum de OpenRouter direto e gateway: só muda como a requisição é enviada."""

    def _enviar(self, metodo: str, caminho: str, corpo: dict | None) -> dict:  # bloqueante
        raise NotImplementedError

    async def _chamar(self, metodo: str, caminho: str, corpo: dict | None = None) -> dict:
        return await asyncio.to_thread(self._enviar, metodo, caminho, corpo)

    @staticmethod
    def _uso(resp: dict) -> Uso:
        u = resp.get("usage") or {}
        return Uso(
            entrada=int(u.get("input_tokens", u.get("prompt_tokens", 0)) or 0),
            saida=int(u.get("output_tokens", u.get("completion_tokens", 0)) or 0),
            custo=float(u.get("cost") or 0.0),
        )

    async def decidir(self, modelo: str, estado, perguntas: dict) -> dict:
        self._antes()
        try:
            resp = await self._chamar("POST", jev.caminho(), jev.montar_requisicao(modelo, estado, perguntas))
        except ErroTransporte as e:
            raise JevIndisponivel(str(e)) from e
        self._depois("decisao", modelo, self._uso(resp))
        return jev.interpretar_resposta(resp)

    async def chat(self, modelo: str, mensagens: list[dict], max_tokens: int = 600, temperatura: float = 0.7) -> str:
        self._antes()
        corpo = {
            "model": modelo,
            "messages": mensagens,
            "max_tokens": max_tokens,
            "temperature": temperatura,
            "reasoning": {"enabled": False},
        }
        try:
            resp = await self._chamar("POST", "/chat/completions", corpo)
        except ErroTransporte:
            # alguns modelos recusam o parâmetro de raciocínio; tenta de novo sem ele
            corpo.pop("reasoning")
            resp = await self._chamar("POST", "/chat/completions", corpo)
        self._depois("chat", modelo, self._uso(resp))
        try:
            return resp["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as e:
            raise ErroTransporte(f"resposta de chat inesperada: {str(resp)[:200]}") from e

    async def _embedar_lote(self, modelo: str, textos: list[str]) -> tuple[list[list[float]], Uso]:
        corpo = {"model": modelo, "input": textos, "encoding_format": "float"}
        for tentativa in range(TENTATIVAS_REDE):
            resp = await self._chamar("POST", "/embeddings", corpo)
            erro = resp.get("error")
            if not erro:
                break
            # o limite de taxa pode vir dentro do corpo, com status 200: mesma regra de espera
            codigo = erro.get("code") if isinstance(erro, dict) else None
            if not (isinstance(codigo, int) and _transitorio(codigo)) or tentativa == TENTATIVAS_REDE - 1:
                raise ErroTransporte(f"embeddings: {str(erro)[:300]}")
            await asyncio.sleep(_espera(tentativa + 1))
        try:
            itens = sorted(resp["data"], key=lambda d: d.get("index", 0))
            saida = [[float(x) for x in d["embedding"]] for d in itens]
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            raise ErroTransporte(f"resposta de embeddings inesperada: {str(resp)[:200]}") from e
        if any(not v for v in saida):
            raise ErroTransporte("o provedor devolveu um vetor vazio")
        return saida, self._uso(resp)

    async def uso_da_chave(self) -> dict:
        resp = await self._chamar("GET", "/key")
        return resp.get("data", resp)


TENTATIVAS_REDE = int(os.environ.get("MENTE_TENTATIVAS_REDE", "6"))
ESPERA_BASE_S = float(os.environ.get("MENTE_ESPERA_BASE_S", "2"))
ESPERA_MAXIMA_S = 90.0  # teto para o Retry-After pedido pelo provedor
LOTE_EMBEDDINGS = int(os.environ.get("MENTE_LOTE_EMBEDDINGS", "64"))


def _transitorio(codigo: int | None) -> bool:
    """Erros que passam sozinhos: limite de taxa, falha do servidor ou do gateway, queda de rede (codigo None)."""
    return codigo is None or codigo == 429 or codigo >= 500


def _espera(tentativa: int, pedido: str | None = None) -> float:
    """Segundos antes da tentativa ``tentativa`` (1, 2, ...): dobra a cada vez; um ``Retry-After`` maior prevalece."""
    base = ESPERA_BASE_S * 2 ** (tentativa - 1)
    try:
        return max(base, min(float(pedido), ESPERA_MAXIMA_S)) if pedido else base
    except ValueError:  # Retry-After em formato de data: fica a espera crescente
        return base


def _http(url: str, metodo: str, corpo: dict | None, cabecalhos: dict) -> dict:
    """Uma chamada HTTP com novas tentativas em erro transitório (espera 2, 4, 8, 16, 32 s por padrão).

    Uma queda de rede de poucos segundos não pode derrubar uma rodada inteira: na primeira bateria real, 2 s sem rede
    fizeram 14 versões serem puladas. Erro definitivo (400, 401, 403, 404) sai na hora.
    """
    dados = json.dumps(corpo).encode() if corpo is not None else None
    ultimo: ErroTransporte | None = None
    pedido: str | None = None  # Retry-After da última resposta
    for tentativa in range(TENTATIVAS_REDE):
        if tentativa:
            time.sleep(_espera(tentativa, pedido))
        pedido = None
        req = urllib.request.Request(url, data=dados, headers=cabecalhos, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            detalhe = e.read()[:300].decode("utf-8", "replace")
            ultimo = ErroTransporte(f"HTTP {e.code}: {detalhe}")
            pedido = e.headers.get("Retry-After") if e.headers else None
            if not _transitorio(e.code):
                raise ultimo from e
        except (urllib.error.URLError, TimeoutError) as e:
            ultimo = ErroTransporte(f"falha de rede: {e}")
        except json.JSONDecodeError as e:
            raise ErroTransporte(f"resposta não é JSON: {e}") from e
    raise ultimo or ErroTransporte("falha de rede sem detalhe")


class TransporteOpenRouter(_TransporteHttp):
    """OpenRouter direto. Lê OPENROUTER_API_KEY do ambiente; a chave nunca vai para a linha de comando."""

    def __init__(self, teto_usd: float | None = None, chave: str | None = None, base: str = BASE_OPENROUTER) -> None:
        super().__init__(teto_usd)
        self._chave = chave or os.environ.get("OPENROUTER_API_KEY", "")
        if not self._chave:
            raise ErroTransporte("defina OPENROUTER_API_KEY para usar o backend openrouter")
        self._base = base.rstrip("/")

    def _enviar(self, metodo, caminho, corpo):
        cab = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._chave}",
            "X-Title": "Mente em Camadas",
        }
        return _http(jev.url_do_caminho(self._base, caminho), metodo, corpo, cab)


class TransporteGateway(_TransporteHttp):
    """Proxy compatível: ``POST {URL}/proxy`` com service/method/endpoint/body; a resposta vem em ``.data``.

    Variáveis: MENTE_GATEWAY_URL e MENTE_GATEWAY_TOKEN_FILE (arquivo com ``CHAVE=valor`` ou só o token);
    MENTE_GATEWAY_TOKEN_VAR (nome da chave dentro do arquivo, padrão MENTE_GATEWAY_TOKEN).
    """

    def __init__(self, teto_usd: float | None = None) -> None:
        super().__init__(teto_usd)
        self._url = os.environ.get("MENTE_GATEWAY_URL", "").rstrip("/")
        arq = os.environ.get("MENTE_GATEWAY_TOKEN_FILE", "")
        if not self._url or not arq:
            raise ErroTransporte("defina MENTE_GATEWAY_URL e MENTE_GATEWAY_TOKEN_FILE para o backend gateway")
        self._token = self._ler_token(Path(arq).expanduser(), os.environ.get("MENTE_GATEWAY_TOKEN_VAR", "MENTE_GATEWAY_TOKEN"))

    @staticmethod
    def _ler_token(arquivo: Path, nome: str) -> str:
        texto = arquivo.read_text().strip()
        for linha in texto.splitlines():
            if linha.startswith(nome + "="):
                return linha.split("=", 1)[1].strip()
        if "=" not in texto and "\n" not in texto:
            return texto
        raise ErroTransporte(f"chave {nome} não encontrada no arquivo de token")

    def _enviar(self, metodo, caminho, corpo):
        envelope = {"service": "openrouter", "method": metodo, "endpoint": caminho, "body": corpo or {}}
        cab = {"Content-Type": "application/json", "X-Proxy-Auth": self._token}
        for tentativa in range(TENTATIVAS_REDE):
            resp = _http(self._url + "/proxy", "POST", envelope, cab)
            if not (isinstance(resp, dict) and resp.get("success") is False):
                break
            # o gateway pode embrulhar um limite de taxa do provedor numa resposta 200: mesma regra de espera
            status = resp.get("status")
            if not (isinstance(status, int) and _transitorio(status)) or tentativa == TENTATIVAS_REDE - 1:
                raise ErroTransporte(f"gateway: status {status}: {str(resp.get('data'))[:300]}")
            time.sleep(_espera(tentativa + 1))
        dados = resp.get("data", resp) if isinstance(resp, dict) else resp
        if not isinstance(dados, dict):
            raise ErroTransporte("gateway devolveu corpo inesperado")
        return dados


def criar_transporte(backend: str, teto_usd: float | None = None, **opcoes) -> Transporte:
    if backend == "mock":
        from .mock import TransporteMock

        return TransporteMock(teto_usd=teto_usd, **opcoes)
    if backend == "openrouter":
        return TransporteOpenRouter(teto_usd=teto_usd)
    if backend == "gateway":
        return TransporteGateway(teto_usd=teto_usd)
    raise ErroTransporte(f"backend desconhecido: {backend}")
