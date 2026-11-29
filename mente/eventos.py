"""Publicador de eventos de turno (contrato v0 — bancada face e voz).

Emite em JSON Lines e/ou SSE local (127.0.0.1) os cinco momentos de cada turno:
  1. ``mensagem``  (t = 0.0)
  2. ``instinto``  (painel de 9 dimensões + reflexo)
  3. ``racional``  (controle 0..1 + conflito 0..1)
  4. ``fala``      (texto + rompante bool)
  5. ``fim``       (fechamento do turno)

Desligado por padrão no pipeline: quando não passado, nenhum arquivo é aberto e
nenhum servidor é iniciado, sem alterar qualquer resultado de bateria ou teste.
"""

from __future__ import annotations

import json
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HOST = "127.0.0.1"  # fixo: nunca escuta fora de localhost
VERSAO_CONTRATO = 0
DIMS_PAINEL = (
    "ameaca", "raiva", "afeto", "curiosidade", "vergonha",
    "provocar", "responder_ja", "valencia", "excitacao",
)


def _r3(v: float) -> float:
    return round(float(v), 3)


def painel_para_evento(painel: Any) -> dict[str, float]:
    return {k: _r3(getattr(painel, k)) for k in DIMS_PAINEL}


def limpar_reflexo(marca: str | None) -> str | None:
    if not marca:
        return None
    s = str(marca).strip().strip("[]").strip()
    return s or None


def ev_mensagem(turno: int, t: float, texto: str) -> dict:
    return {"v": VERSAO_CONTRATO, "tipo": "mensagem", "turno": int(turno), "t": _r3(t), "texto": str(texto)}


def ev_instinto(turno: int, t: float, painel: Any, reflexo: str | None, sinapses: list[dict] | None = None) -> dict:
    ev: dict[str, Any] = {
        "v": VERSAO_CONTRATO,
        "tipo": "instinto",
        "turno": int(turno),
        "t": _r3(t),
        "painel": painel_para_evento(painel),
        "reflexo": limpar_reflexo(reflexo),
    }
    if sinapses:
        ev["sinapses"] = sinapses
    return ev


def ev_racional(turno: int, t: float, controle: float, conflito: float,
                acao: list[dict] | None = None, sinapses: list[dict] | None = None) -> dict:
    ev: dict[str, Any] = {
        "v": VERSAO_CONTRATO,
        "tipo": "racional",
        "turno": int(turno),
        "t": _r3(t),
        "controle": _r3(max(0.0, min(1.0, controle))),
        "conflito": _r3(max(0.0, min(1.0, conflito))),
    }
    if acao:
        ev["acao"] = acao
    if sinapses:
        ev["sinapses"] = sinapses
    return ev


def ev_fala(turno: int, t: float, texto: str, rompante: bool) -> dict:
    return {
        "v": VERSAO_CONTRATO,
        "tipo": "fala",
        "turno": int(turno),
        "t": _r3(t),
        "texto": str(texto),
        "rompante": bool(rompante),
    }


def ev_fim(turno: int, t: float, humor: tuple[float, float] | None = None) -> dict:
    ev: dict[str, Any] = {"v": VERSAO_CONTRATO, "tipo": "fim", "turno": int(turno), "t": _r3(t)}
    if humor is not None:
        ev["humor"] = {"valencia": _r3(humor[0]), "excitacao": _r3(humor[1])}
    return ev


class PublicadorEventos:
    """Publica eventos de turno para arquivo .jsonl, fila em memória e/ou assinantes SSE locais."""

    def __init__(self, arquivo: str | Path | None = None, guardar_historico: bool = True) -> None:
        self._arquivo = Path(arquivo) if arquivo else None
        if self._arquivo is not None:
            self._arquivo.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._assinantes: list[queue.Queue[str | None]] = []
        self._guardar = guardar_historico
        self.historico: list[dict] = []
        self.total_publicados: int = 0

    def assinar(self) -> queue.Queue[str | None]:
        q: queue.Queue[str | None] = queue.Queue(maxsize=256)
        with self._lock:
            self._assinantes.append(q)
        return q

    def cancelar(self, q: queue.Queue[str | None]) -> None:
        with self._lock:
            if q in self._assinantes:
                self._assinantes.remove(q)

    @property
    def total_assinantes(self) -> int:
        with self._lock:
            return len(self._assinantes)

    def emitir(self, evento: dict) -> dict:
        linha = json.dumps(evento, ensure_ascii=False)
        with self._lock:
            self.total_publicados += 1
            if self._guardar:
                self.historico.append(evento)
                if len(self.historico) > 500:
                    self.historico = self.historico[-500:]
            if self._arquivo is not None:
                with self._arquivo.open("a", encoding="utf-8") as f:
                    f.write(linha + "\n")
                    f.flush()
            for q in list(self._assinantes):
                try:
                    q.put_nowait(linha)
                except queue.Full:
                    pass
        return evento

    def fechar(self) -> None:
        with self._lock:
            for q in list(self._assinantes):
                try:
                    q.put_nowait(None)
                except queue.Full:
                    pass
            self._assinantes.clear()


def servir_sse(handler: BaseHTTPRequestHandler, pub: PublicadorEventos,
               timeout_ping: float = 15.0, max_eventos: int | None = None) -> None:
    """Atende um GET /eventos em formato text/event-stream até o cliente desconectar."""
    q = pub.assinar()
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
    handler.send_header("Cache-Control", "no-cache")
    handler.send_header("Connection", "keep-alive")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    enviados = 0
    try:
        handler.wfile.write(b": conectado\n\n")
        handler.wfile.flush()
        while max_eventos is None or enviados < max_eventos:
            try:
                linha = q.get(timeout=timeout_ping)
            except queue.Empty:
                handler.wfile.write(b": ping\n\n")
                handler.wfile.flush()
                continue
            if linha is None:
                break
            handler.wfile.write(f"data: {linha}\n\n".encode("utf-8"))
            handler.wfile.flush()
            enviados += 1
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
    finally:
        pub.cancelar(q)


class ServidorEventosSSE:
    """Servidor HTTP local dedicado (só 127.0.0.1) para SSE em GET /eventos e GET /saude."""

    def __init__(self, pub: PublicadorEventos, porta: int = 8792) -> None:
        self.pub = pub
        self._srv = ThreadingHTTPServer((HOST, porta), self._fazer_handler())
        self.porta = self._srv.server_address[1]
        self._thread = threading.Thread(target=self._srv.serve_forever, name=f"eventos-sse-{self.porta}", daemon=True)

    def _fazer_handler(self):
        pub = self.pub

        class _H(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                if self.path.startswith("/eventos"):
                    servir_sse(self, pub)
                    return
                if self.path.startswith("/saude"):
                    corpo = json.dumps({
                        "ok": True,
                        "v": VERSAO_CONTRATO,
                        "assinantes": pub.total_assinantes,
                        "publicados": pub.total_publicados,
                    }).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Content-Length", str(len(corpo)))
                    self.end_headers()
                    self.wfile.write(corpo)
                    return
                self.send_response(404)
                self.end_headers()

            def log_message(self, *a):
                pass

        return _H

    def iniciar(self) -> "ServidorEventosSSE":
        self._thread.start()
        return self

    def parar(self) -> None:
        self.pub.fechar()
        self._srv.shutdown()
        self._srv.server_close()
