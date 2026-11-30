"""Orquestrador de ferramentas e chamadas de API guiado por política (camada motora segura).

Em vez de deixar um LLM chamar APIs em loop sequencial cego, o código orquestra cada chamada com
regras explícitas, mensuráveis e auditáveis:

1. **Portão de política antes da rede (0 ms):**
   - catálogo fechado (ação fora do catálogo → ``recusada``);
   - validação/normalização de argumentos em código (inválido → ``invalida``);
   - limiar calibrado por risco (``leitura`` ≥ 0,50; ``escrita`` ≥ 0,60; ``sem_volta`` ≥ 0,70);
   - pré-condição de domínio em código antes de bater na API (falha → ``negado``);
   - confirmação explícita obrigatória para ações ``sem_volta`` (sem confirmação → ``confirmacao``).
2. **Leituras especulativas em paralelo (``asyncio.gather``):**
   - cache TTL em memória para dados quase estáticos (catálogo, preços, políticas);
   - singleflight: chamadas simultâneas para a mesma chave de leitura fazem só 1 ida à rede;
   - retry curto automático **somente** em leitura.
3. **Escritas protegidas e idempotentes:**
   - executadas em ordem após as leituras;
   - chave de idempotência determinística por ``(conversa, turno, ação, argumentos)`` (evita
     cobrança/agendamento duplicado em reenvio de webhook);
   - nunca faz retry cego de escrita após erro/timeout (devolve ``falhou`` com honestidade).
4. **Resiliência para sistemas externos frágeis:**
   - timeout rígido por ferramenta;
   - semáforo opcional por ferramenta (rate-limit de concorrência para proteger ERPs);
   - circuit breaker por ferramenta (abre após N falhas seguidas e falha rápido sem empilhar fila).
"""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal

ModoAPI = Literal["leitura", "escrita", "sem_volta"]
EstadoAPI = Literal[
    "feito",
    "negado",
    "confirmacao",
    "bloqueado_limiar",
    "invalida",
    "recusada",
    "falhou",
    "circuito_aberto",
]

LIMIAR_PADRAO: dict[ModoAPI, float] = {
    "leitura": 0.50,
    "escrita": 0.60,
    "sem_volta": 0.70,
}


def _chave_canonica(acao: str, args: dict[str, Any]) -> str:
    corpo = json.dumps({"acao": acao, "args": args}, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(corpo.encode("utf-8")).hexdigest()[:24]


def gerar_chave_idempotencia(conversa_id: str, turno: int, acao: str, args: dict[str, Any]) -> str:
    corpo = json.dumps(
        {"conversa": conversa_id, "turno": turno, "acao": acao, "args": args},
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(corpo.encode("utf-8")).hexdigest()[:24]


@dataclass(frozen=True)
class RetornoFerramenta:
    """Retorno estruturado do adaptador de API (HTTP, banco, ERP)."""

    ok: bool
    texto: str
    dados: dict[str, Any] = field(default_factory=dict)
    negado: bool = False  # True = regra de negócio recusou (não conta como falha de infraestrutura/circuito)


@dataclass(frozen=True)
class FerramentaAPI:
    """Declaração fechada de uma ferramenta/endpoint gerenciada pelo orquestrador."""

    nome: str
    modo: ModoAPI
    chamar: Callable[[dict[str, Any], str | None], Awaitable[RetornoFerramenta] | RetornoFerramenta]
    validar: Callable[[dict[str, Any]], tuple[dict[str, Any], str | None]] | None = None
    pre_condicao: Callable[[dict[str, Any], dict[str, Any]], str | None] | None = None
    limiar_minimo: float | None = None
    cache_ttl_s: float = 0.0
    timeout_s: float = 3.0
    retries_leitura: int = 1
    backoff_retry_s: float = 0.05
    falhas_circuito: int = 3
    janela_circuito_s: float = 30.0
    max_concorrencia: int = 0

    @property
    def limiar_efetivo(self) -> float:
        return LIMIAR_PADRAO[self.modo] if self.limiar_minimo is None else self.limiar_minimo


@dataclass(frozen=True)
class PropostaAPI:
    """Uma ação proposta pelo decisor calibrado (Jev ou classificador local) para o turno."""

    acao: str
    argumentos: dict[str, Any] = field(default_factory=dict)
    probabilidade: float = 1.0
    chave_idempotencia: str | None = None


@dataclass
class ResultadoAPI:
    """Resultado auditável de cada proposta, pronto para o integrador e para o rastro."""

    acao: str
    argumentos: dict[str, Any]
    estado: EstadoAPI
    texto: str
    dados: dict[str, Any] = field(default_factory=dict)
    probabilidade: float = 1.0
    de_cache: bool = False
    duplicata_evitada: bool = False
    tentativas: int = 0
    tempo_ms: float = 0.0
    chave_idempotencia: str | None = None

    def para_fato(self) -> str:
        rot = {
            "feito": "FEITO",
            "negado": "NEGADO",
            "confirmacao": "AINDA NÃO FEITO (aguardando confirmação do cliente)",
            "bloqueado_limiar": "NÃO EXECUTADA (confiança abaixo do limiar)",
            "invalida": "NÃO EXECUTADA (argumento inválido)",
            "recusada": "NÃO EXECUTADA (fora do catálogo)",
            "falhou": "FALHOU (ferramenta indisponível — NÃO afirmar que foi feito)",
            "circuito_aberto": "FALHOU (serviço em proteção temporária — NÃO afirmar que foi feito)",
        }[self.estado]
        args_txt = ", ".join(f"{k}={v}" for k, v in sorted(self.argumentos.items()))
        chamada = f"{self.acao}({args_txt})"
        return f"- {rot}: {chamada} → {self.texto}"


@dataclass
class _EstadoCircuito:
    falhas_seguidas: int = 0
    aberto_ate: float = 0.0


@dataclass
class EstadoConfirmacoes:
    """Estado por conversa das confirmações pendentes de ações ``sem_volta``."""

    pendentes: dict[str, dict[str, Any]] = field(default_factory=dict)

    def limpar_expiradas(self, turno_atual: int, validade: int = 2) -> None:
        expiradas = [k for k, v in self.pendentes.items() if turno_atual - v["turno"] > validade]
        for k in expiradas:
            del self.pendentes[k]

    def limpar_todas(self) -> None:
        self.pendentes.clear()

    def registrar(self, acao: str, args: dict[str, Any], turno: int, perguntada: bool = False) -> str:
        chave = _chave_canonica(acao, args)
        self.pendentes[chave] = {"acao": acao, "argumentos": dict(args), "turno": turno, "perguntada": perguntada}
        return chave

    def marcar_perguntadas(self, turno: int, acoes_citadas: set[str] | None = None) -> None:
        for p in self.pendentes.values():
            if p["turno"] == turno and (acoes_citadas is None or p["acao"] in acoes_citadas):
                p["perguntada"] = True

    def consumir_se_confirmada(self, acao: str, args: dict[str, Any], turno: int, sinal: str | None) -> bool:
        chave = _chave_canonica(acao, args)
        pend = self.pendentes.get(chave)
        if pend and sinal == "confirma" and pend["perguntada"] and pend["turno"] < turno:
            del self.pendentes[chave]
            return True
        return False


class OrquestradorAPI:
    """Executa lotes de ``PropostaAPI`` com política em código, paralelismo, cache, idempotência e circuit breaker."""

    def __init__(
        self,
        ferramentas: list[FerramentaAPI] | tuple[FerramentaAPI, ...],
        *,
        relogio: Callable[[], float] = time.monotonic,
        validade_confirmacao: int = 2,
    ) -> None:
        self._ferramentas: dict[str, FerramentaAPI] = {f.nome: f for f in ferramentas}
        self._relogio = relogio
        self._validade_confirmacao = validade_confirmacao
        self._cache: dict[str, tuple[float, RetornoFerramenta]] = {}
        self._em_voo: dict[str, asyncio.Future[RetornoFerramenta]] = {}
        self._idempotencia: dict[str, ResultadoAPI] = {}
        self._circuitos: dict[str, _EstadoCircuito] = {f.nome: _EstadoCircuito() for f in ferramentas}
        self._semaforos: dict[str, asyncio.Semaphore] = {}
        self._stats: dict[str, float] = {
            "propostas": 0,
            "chamadas_rede": 0,
            "hits_cache": 0,
            "hits_singleflight": 0,
            "bloqueios_limiar": 0,
            "confirmacoes_pedidas": 0,
            "idempotencia_evitou_duplicata": 0,
            "falhas": 0,
            "circuitos_abertos": 0,
            "economia_paralelo_ms": 0.0,
        }

    def telemetria(self) -> dict[str, Any]:
        return {k: (round(v, 2) if isinstance(v, float) else int(v)) for k, v in self._stats.items()}

    def _obter_semaforo(self, f: FerramentaAPI) -> asyncio.Semaphore | None:
        if f.max_concorrencia <= 0:
            return None
        sem = self._semaforos.get(f.nome)
        if sem is None:
            sem = asyncio.Semaphore(f.max_concorrencia)
            self._semaforos[f.nome] = sem
        return sem

    def _circuito_aberto(self, nome: str) -> bool:
        c = self._circuitos[nome]
        return c.aberto_ate > self._relogio()

    def _registrar_sucesso_infra(self, nome: str) -> None:
        c = self._circuitos[nome]
        c.falhas_seguidas = 0
        c.aberto_ate = 0.0

    def _registrar_falha_infra(self, f: FerramentaAPI) -> None:
        c = self._circuitos[f.nome]
        c.falhas_seguidas += 1
        if f.falhas_circuito > 0 and c.falhas_seguidas >= f.falhas_circuito:
            c.aberto_ate = self._relogio() + f.janela_circuito_s

    async def _invocar_com_timeout(
        self, f: FerramentaAPI, args: dict[str, Any], chave_idemp: str | None
    ) -> RetornoFerramenta:
        sem = self._obter_semaforo(f)

        async def _rodar() -> RetornoFerramenta:
            self._stats["chamadas_rede"] += 1
            res = f.chamar(args, chave_idemp)
            if inspect.isawaitable(res):
                return await res
            return res

        if sem is not None:
            async with sem:
                return await asyncio.wait_for(_rodar(), timeout=f.timeout_s)
        return await asyncio.wait_for(_rodar(), timeout=f.timeout_s)

    async def _executar_leitura(self, f: FerramentaAPI, prop: PropostaAPI, args: dict[str, Any]) -> ResultadoAPI:
        t0 = self._relogio()
        chave_cache = _chave_canonica(f.nome, args)

        if f.cache_ttl_s > 0:
            entrada = self._cache.get(chave_cache)
            if entrada is not None and entrada[0] > self._relogio():
                self._stats["hits_cache"] += 1
                ret = entrada[1]
                return ResultadoAPI(
                    acao=f.nome,
                    argumentos=args,
                    estado="feito" if ret.ok else "negado",
                    texto=ret.texto,
                    dados=dict(ret.dados),
                    probabilidade=prop.probabilidade,
                    de_cache=True,
                    tentativas=0,
                    tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                )
            fut_existente = self._em_voo.get(chave_cache)
            if fut_existente is not None:
                self._stats["hits_singleflight"] += 1
                try:
                    ret = await asyncio.shield(fut_existente)
                    return ResultadoAPI(
                        acao=f.nome,
                        argumentos=args,
                        estado="feito" if ret.ok else "negado",
                        texto=ret.texto,
                        dados=dict(ret.dados),
                        probabilidade=prop.probabilidade,
                        de_cache=True,
                        tentativas=0,
                        tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                    )
                except Exception as exc:  # noqa: BLE001
                    return ResultadoAPI(
                        acao=f.nome,
                        argumentos=args,
                        estado="falhou",
                        texto=f"falha compartilhada na consulta: {type(exc).__name__}",
                        probabilidade=prop.probabilidade,
                        tentativas=0,
                        tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                    )

        if self._circuito_aberto(f.nome):
            self._stats["circuitos_abertos"] += 1
            return ResultadoAPI(
                acao=f.nome,
                argumentos=args,
                estado="circuito_aberto",
                texto="serviço em pausa temporária após falhas seguidas; tente novamente em instantes",
                probabilidade=prop.probabilidade,
                tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
            )

        fut_proprio: asyncio.Future[RetornoFerramenta] | None = None
        if f.cache_ttl_s > 0:
            fut_proprio = asyncio.get_running_loop().create_future()
            self._em_voo[chave_cache] = fut_proprio

        ultimo_erro = ""
        tentativas = 0
        try:
            max_tent = 1 + max(0, f.retries_leitura)
            for tent in range(1, max_tent + 1):
                tentativas = tent
                try:
                    ret = await self._invocar_com_timeout(f, args, None)
                    self._registrar_sucesso_infra(f.nome)
                    if f.cache_ttl_s > 0 and ret.ok:
                        self._cache[chave_cache] = (self._relogio() + f.cache_ttl_s, ret)
                    if fut_proprio is not None and not fut_proprio.done():
                        fut_proprio.set_result(ret)
                    return ResultadoAPI(
                        acao=f.nome,
                        argumentos=args,
                        estado="feito" if ret.ok else "negado",
                        texto=ret.texto,
                        dados=dict(ret.dados),
                        probabilidade=prop.probabilidade,
                        tentativas=tentativas,
                        tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                    )
                except asyncio.TimeoutError:
                    ultimo_erro = f"timeout após {f.timeout_s:.2f}s"
                    self._registrar_falha_infra(f)
                except Exception as exc:  # noqa: BLE001
                    ultimo_erro = f"{type(exc).__name__}: {str(exc)[:120]}"
                    self._registrar_falha_infra(f)
                if tent < max_tent and not self._circuito_aberto(f.nome) and f.backoff_retry_s > 0:
                    await asyncio.sleep(f.backoff_retry_s * tent)

            self._stats["falhas"] += 1
            err = RuntimeError(ultimo_erro or "falha desconhecida")
            if fut_proprio is not None and not fut_proprio.done():
                fut_proprio.set_exception(err)
                fut_proprio.exception()  # evita aviso "Future exception was never retrieved" se não houver outros waiters
            return ResultadoAPI(
                acao=f.nome,
                argumentos=args,
                estado="falhou",
                texto=f"falha ao consultar serviço ({ultimo_erro})",
                probabilidade=prop.probabilidade,
                tentativas=tentativas,
                tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
            )
        finally:
            if fut_proprio is not None and self._em_voo.get(chave_cache) is fut_proprio:
                del self._em_voo[chave_cache]

    async def _executar_escrita(
        self,
        f: FerramentaAPI,
        prop: PropostaAPI,
        args: dict[str, Any],
        *,
        conversa_id: str,
        turno: int,
        contexto: dict[str, Any],
        confirmacoes: EstadoConfirmacoes,
        sinal_confirmacao: str | None,
    ) -> ResultadoAPI:
        t0 = self._relogio()
        chave_idemp = prop.chave_idempotencia or gerar_chave_idempotencia(conversa_id, turno, f.nome, args)

        # Idempotência antes de tudo: reenvio de webhook/turno repetido nunca executa escrita duas vezes
        anterior = self._idempotencia.get(chave_idemp)
        if anterior is not None:
            self._stats["idempotencia_evitou_duplicata"] += 1
            return ResultadoAPI(
                acao=anterior.acao,
                argumentos=dict(anterior.argumentos),
                estado=anterior.estado,
                texto=anterior.texto,
                dados=dict(anterior.dados),
                probabilidade=prop.probabilidade,
                duplicata_evitada=True,
                tentativas=0,
                tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                chave_idempotencia=chave_idemp,
            )

        if f.pre_condicao is not None:
            motivo_negado = f.pre_condicao(args, contexto)
            if motivo_negado:
                return ResultadoAPI(
                    acao=f.nome,
                    argumentos=args,
                    estado="negado",
                    texto=motivo_negado,
                    probabilidade=prop.probabilidade,
                    tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                    chave_idempotencia=chave_idemp,
                )

        if f.modo == "sem_volta":
            confirmada = confirmacoes.consumir_se_confirmada(f.nome, args, turno, sinal_confirmacao)
            if not confirmada:
                confirmacoes.registrar(f.nome, args, turno, perguntada=False)
                self._stats["confirmacoes_pedidas"] += 1
                return ResultadoAPI(
                    acao=f.nome,
                    argumentos=args,
                    estado="confirmacao",
                    texto=f"ação sem volta ({f.nome}) aguarda confirmação explícita do cliente antes de executar",
                    probabilidade=prop.probabilidade,
                    tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                    chave_idempotencia=chave_idemp,
                )

        if self._circuito_aberto(f.nome):
            self._stats["circuitos_abertos"] += 1
            return ResultadoAPI(
                acao=f.nome,
                argumentos=args,
                estado="circuito_aberto",
                texto="serviço em pausa temporária após falhas seguidas; operação não foi realizada",
                probabilidade=prop.probabilidade,
                tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                chave_idempotencia=chave_idemp,
            )

        # Escrita nunca faz retry cego após erro/timeout para não duplicar efeito no sistema externo
        try:
            ret = await self._invocar_com_timeout(f, args, chave_idemp)
            self._registrar_sucesso_infra(f.nome)
            res = ResultadoAPI(
                acao=f.nome,
                argumentos=args,
                estado="feito" if ret.ok else "negado",
                texto=ret.texto,
                dados=dict(ret.dados),
                probabilidade=prop.probabilidade,
                tentativas=1,
                tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                chave_idempotencia=chave_idemp,
            )
            if ret.ok:
                self._idempotencia[chave_idemp] = res
            return res
        except asyncio.TimeoutError:
            self._registrar_falha_infra(f)
            self._stats["falhas"] += 1
            if f.modo == "sem_volta":
                # devolve à fila de pendentes (já perguntada) para o cliente poder autorizar nova tentativa sem reconfirmar do zero
                confirmacoes.registrar(f.nome, args, turno - 1, perguntada=True)
            return ResultadoAPI(
                acao=f.nome,
                argumentos=args,
                estado="falhou",
                texto=f"timeout após {f.timeout_s:.2f}s — operação não confirmada pelo serviço",
                probabilidade=prop.probabilidade,
                tentativas=1,
                tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                chave_idempotencia=chave_idemp,
            )
        except Exception as exc:  # noqa: BLE001
            self._registrar_falha_infra(f)
            self._stats["falhas"] += 1
            if f.modo == "sem_volta":
                confirmacoes.registrar(f.nome, args, turno - 1, perguntada=True)
            return ResultadoAPI(
                acao=f.nome,
                argumentos=args,
                estado="falhou",
                texto=f"erro no serviço ({type(exc).__name__}: {str(exc)[:120]}) — operação não realizada",
                probabilidade=prop.probabilidade,
                tentativas=1,
                tempo_ms=round((self._relogio() - t0) * 1000.0, 2),
                chave_idempotencia=chave_idemp,
            )

    async def executar_lote(
        self,
        propostas: list[PropostaAPI],
        *,
        conversa_id: str,
        turno: int,
        contexto: dict[str, Any] | None = None,
        confirmacoes: EstadoConfirmacoes | None = None,
        sinal_confirmacao: str | None = None,
    ) -> list[ResultadoAPI]:
        """Orquestra todas as propostas de um turno: valida em código, paraleliza leituras e serializa escritas."""
        ctx = dict(contexto or {})
        conf = confirmacoes if confirmacoes is not None else EstadoConfirmacoes()
        conf.limpar_expiradas(turno, self._validade_confirmacao)
        if sinal_confirmacao == "nega":
            conf.limpar_todas()

        resultados: list[ResultadoAPI | None] = [None] * len(propostas)
        leituras: list[tuple[int, FerramentaAPI, PropostaAPI, dict[str, Any]]] = []
        escritas: list[tuple[int, FerramentaAPI, PropostaAPI, dict[str, Any]]] = []
        vistos_no_turno: set[str] = set()

        for idx, prop in enumerate(propostas):
            self._stats["propostas"] += 1
            f = self._ferramentas.get(prop.acao)
            if f is None:
                resultados[idx] = ResultadoAPI(
                    acao=str(prop.acao)[:60],
                    argumentos={},
                    estado="recusada",
                    texto="ação não existe no catálogo fechado de ferramentas",
                    probabilidade=prop.probabilidade,
                )
                continue

            if f.validar is not None:
                args, erro = f.validar(dict(prop.argumentos))
                if erro:
                    resultados[idx] = ResultadoAPI(
                        acao=f.nome,
                        argumentos={},
                        estado="invalida",
                        texto=erro,
                        probabilidade=prop.probabilidade,
                    )
                    continue
            else:
                args = dict(prop.argumentos)

            chave_turno = _chave_canonica(f.nome, args)
            if chave_turno in vistos_no_turno:
                # mesma ação + mesmos argumentos repetidos no mesmo lote: ignora duplicata silenciosamente
                continue
            vistos_no_turno.add(chave_turno)

            if prop.probabilidade < f.limiar_efetivo:
                self._stats["bloqueios_limiar"] += 1
                resultados[idx] = ResultadoAPI(
                    acao=f.nome,
                    argumentos=args,
                    estado="bloqueado_limiar",
                    texto=f"probabilidade {prop.probabilidade:.2f} abaixo do limiar {f.limiar_efetivo:.2f} ({f.modo})",
                    probabilidade=prop.probabilidade,
                )
                continue

            if f.modo == "leitura":
                leituras.append((idx, f, prop, args))
            else:
                escritas.append((idx, f, prop, args))

        # 1) Leituras em paralelo (asyncio.gather)
        if leituras:
            t_lote = self._relogio()
            res_leituras = await asyncio.gather(
                *(self._executar_leitura(f, prop, args) for _, f, prop, args in leituras)
            )
            dur_lote_ms = (self._relogio() - t_lote) * 1000.0
            soma_ind_ms = sum(r.tempo_ms for r in res_leituras)
            if len(res_leituras) > 1 and soma_ind_ms > dur_lote_ms:
                self._stats["economia_paralelo_ms"] += soma_ind_ms - dur_lote_ms
            for (idx, _, _, _), res in zip(leituras, res_leituras):
                resultados[idx] = res
                if res.estado == "feito":
                    ctx.setdefault("leituras", {})[res.acao] = res.dados

        # 2) Escritas em ordem determinística (já enxergando o contexto atualizado pelas leituras)
        for idx, f, prop, args in escritas:
            resultados[idx] = await self._executar_escrita(
                f,
                prop,
                args,
                conversa_id=conversa_id,
                turno=turno,
                contexto=ctx,
                confirmacoes=conf,
                sinal_confirmacao=sinal_confirmacao,
            )

        return [r for r in resultados if r is not None]


def resultados_para_integrador(resultados: list[ResultadoAPI]) -> str:
    """Formata o lote de resultados de API como fatos explícitos para o modelo redator."""
    return "\n".join(r.para_fato() for r in resultados)
