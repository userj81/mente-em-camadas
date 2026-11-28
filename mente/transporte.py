"""Camada de transporte plugável: mock (testes), openrouter (direto) e gateway (proxy compatível).

Interface única, usada por todos os papéis:
  - ``decidir``: chamada de decisão (Jev): estado + perguntas -> respostas com probabilidades.
  - ``chat``: chamada de LLM comum -> texto.
Cada transporte soma o custo informado em ``usage.cost`` e respeita um teto opcional.
"""

from __future__ import annotations

import asyncio
import json
import time
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from . import jev
from .erros import ErroTransporte, JevIndisponivel, TetoExcedido

BASE_OPENROUTER = "https://openrouter.ai/api/v1"


@dataclass
class Uso:
    entrada: int = 0
    saida: int = 0
    custo: float = 0.0


class Transporte:
    """Base: contabiliza custo e aplica o teto."""

    def __init__(self, teto_usd: float | None = None) -> None:
        self.teto_usd = teto_usd
        self.custo_total = 0.0
        self.chamadas: list[dict] = []

    def _antes(self) -> None:
        if self.teto_usd is not None and self.custo_total >= self.teto_usd:
            raise TetoExcedido(f"teto de US$ {self.teto_usd:.4f} atingido (gasto US$ {self.custo_total:.6f})")

    def _depois(self, tipo: str, modelo: str, uso: Uso) -> None:
        self.custo_total += uso.custo
        self.chamadas.append(
            {"tipo": tipo, "modelo": modelo, "entrada": uso.entrada, "saida": uso.saida, "custo": uso.custo}
        )

    async def decidir(self, modelo: str, estado, perguntas: dict) -> dict:
        """Devolve o dicionário ``answers`` no formato do Jev."""
        raise NotImplementedError

    async def chat(self, modelo: str, mensagens: list[dict], max_tokens: int = 600, temperatura: float = 0.7) -> str:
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

    async def uso_da_chave(self) -> dict:
        resp = await self._chamar("GET", "/key")
        return resp.get("data", resp)


TENTATIVAS_REDE = int(os.environ.get("MENTE_TENTATIVAS_REDE", "6"))
ESPERA_BASE_S = float(os.environ.get("MENTE_ESPERA_BASE_S", "2"))


def _transitorio(codigo: int | None) -> bool:
    """Erros que passam sozinhos: limite de taxa, falha do servidor ou do gateway, queda de rede (codigo None)."""
    return codigo is None or codigo == 429 or codigo >= 500


def _http(url: str, metodo: str, corpo: dict | None, cabecalhos: dict) -> dict:
    """Uma chamada HTTP com novas tentativas em erro transitório (espera 2, 4, 8, 16, 32 s por padrão).

    Uma queda de rede de poucos segundos não pode derrubar uma rodada inteira: na primeira bateria real, 2 s sem rede
    fizeram 14 versões serem puladas. Erro definitivo (400, 401, 403, 404) sai na hora.
    """
    dados = json.dumps(corpo).encode() if corpo is not None else None
    ultimo: ErroTransporte | None = None
    for tentativa in range(TENTATIVAS_REDE):
        if tentativa:
            time.sleep(ESPERA_BASE_S * 2 ** (tentativa - 1))
        req = urllib.request.Request(url, data=dados, headers=cabecalhos, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            detalhe = e.read()[:300].decode("utf-8", "replace")
            ultimo = ErroTransporte(f"HTTP {e.code}: {detalhe}")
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
        resp = _http(self._url + "/proxy", "POST", envelope, cab)
        if isinstance(resp, dict) and resp.get("success") is False:
            raise ErroTransporte(f"gateway: status {resp.get('status')}: {str(resp.get('data'))[:300]}")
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
