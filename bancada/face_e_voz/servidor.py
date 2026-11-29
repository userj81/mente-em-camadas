"""Servidor local da página do rosto (só 127.0.0.1, biblioteca padrão).

Uso:
  python servidor.py                                                  # modo bancada (porta 8791)
  python servidor.py --porta 8791 --eventos-url http://127.0.0.1:8792/eventos --mente-url http://127.0.0.1:8787

No modo conectado, a ``PonteCerebro`` consome o stream SSE v0 da mente (``mente/eventos.py``),
alimenta a ``CamadaMotora`` contínua a 30 Hz e transmite os quadros vivos (``GET /api/fluxo``)
para a página do rosto 3D, gerando áudio ao vivo quando o teto de voz está configurado.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import threading
import time
import urllib.request
import wave
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))

import boca as bc  # noqa: E402
import expressao as ex  # noqa: E402
import fala as fa  # noqa: E402
import falar as fl  # noqa: E402
import motora as mo  # noqa: E402
import musculos as mu  # noqa: E402
import ponte_3d as p3  # noqa: E402
import vida as vd  # noqa: E402
import voz_eleven as ve  # noqa: E402

AUDIOS = AQUI.parent.parent / "saidas" / "voz-eleven"
AO_VIVO = AUDIOS / "ao-vivo"
CENAS = AQUI.parent.parent / "saidas" / "cenas"
CAMPOS = ("ameaca", "raiva", "afeto", "curiosidade", "vergonha", "provocar", "responder_ja", "valencia", "excitacao")
FRASE = "Olha, eu entendo o que você está dizendo, mas isso não foi o que a gente combinou ontem."
SORRISO_EDUCADO = {"AU12": 0.5}
T_INSTINTO, T_RACIONAL, T_FALA = 0.35, 1.0, 1.3


def _p(**k):
    base = dict(ameaca=0.0, raiva=0.0, afeto=0.0, curiosidade=0.0, vergonha=0.0, provocar=0.0, responder_ja=0.0,
                valencia=3.0, excitacao=3.0)
    base.update(k)
    return base


# chave -> (rótulo, painel, controle, face de exibição, arquivo de áudio)
ESTADOS = {
    "neutro": ("Neutro", _p(), 0.8, {}, "v4-neutro"),
    "irritada": ("Levemente irritada", _p(raiva=0.3, valencia=2.4, excitacao=3.6), 0.6, {}, "v4-raiva1-slightly-annoyed"),
    "raiva": ("Raiva, sem controle", _p(raiva=0.8, ameaca=0.2, responder_ja=0.9, valencia=1.5, excitacao=4.6), 0.1, {},
              "v4-angry"),
    "furiosa": ("Furiosa", _p(raiva=1.0, responder_ja=1.0, valencia=1.0, excitacao=5.0), 0.0, {},
                "v4-raiva4-furious-shouting"),
    "contida": ("Raiva segurada", _p(raiva=0.8, ameaca=0.2, responder_ja=0.9, valencia=1.5, excitacao=4.6), 1.0,
                SORRISO_EDUCADO, "v4-contida"),
    "tristeza": ("Tristeza", _p(valencia=1.2, excitacao=1.4), 0.5, {}, "v4-sad"),
    "afeto": ("Afeto", _p(afeto=0.9, valencia=4.6, excitacao=3.6), 0.2, {}, "v4-happy"),
    "carinho": ("Carinho", _p(afeto=0.5, valencia=4.0, excitacao=2.6), 0.5, {}, "v4-afeto-warm"),
    "medo": ("Medo", _p(ameaca=0.9, valencia=1.5, excitacao=4.5), 0.3, {}, "v4-medo-terrified"),
    "curiosa": ("Curiosidade", _p(curiosidade=0.8, valencia=3.6, excitacao=3.6), 0.4, {}, "v4-curious"),
}


def _wav(caminho: Path) -> float:
    with wave.open(str(caminho)) as w:
        return w.getnframes() / w.getframerate()


def _limpar_texto_voz(texto: str) -> str:
    """Remove marcas de tom entre colchetes ([suspira], [ri]) antes de enviar ao sintetizador."""
    import re

    limpo = re.sub(r"\[[^\]\n]{1,24}\]\s*", "", texto or "").strip()
    limpo = " ".join(limpo.split())
    if len(limpo) > fl.MAX_POR_FALA:
        limpo = limpo[: fl.MAX_POR_FALA - 1].rsplit(" ", 1)[0] + "."
    return limpo


def montar(rotulo: str, texto: str, painel_d: dict, controle: float, exibicao: dict, wav: Path | None,
           alinhamento: dict | None, url_audio: str | None) -> dict:
    painel = SimpleNamespace(**painel_d)
    dur_audio = _wav(wav) if wav else 0.0
    duracao = T_FALA + (dur_audio or 22.0) + 0.8
    sentida = ex.face_sentida(painel)
    tempos = {"instinto": T_INSTINTO, "racional": T_RACIONAL, "fala": T_FALA, "fim": round(duracao, 2)}
    chaves = bc.boca(alinhamento) if alinhamento else []
    pausas = [c["t"] for c in chaves[1:-1] if not c["blendshapes"]][::2]
    base = list(p3.quadros(painel, exibicao, controle, T_INSTINTO, T_RACIONAL, duracao))
    fones = fa.fonemas(alinhamento) if alinhamento else []
    boca = fa.trilha(fones, dur_audio + 0.3) if fones else None
    quadros = vd.animar(base, chaves, vd.envelope(str(wav)) if wav else [], painel, tempos, pausas, boca_por_quadro=boca)
    return {
        "rotulo": rotulo, "texto": texto, "painel": painel_d, "controle": controle,
        "vazamento": round(ex.vazamento(sentida, controle), 3),
        "etiqueta": ve.etiqueta(painel, ex.mascara(controle, 10.0, T_RACIONAL)),
        "prosodia": {k: round(v, 2) for k, v in ex.prosodia_sentida(painel).items()},
        "sentida": {au: round(v, 3) for au, v in sentida.items() if v > 0.01},
        "tempos": tempos,
        "audio": url_audio if wav else None,
        "quadros": quadros,  # já com boca, olhar, piscar e cabeça (vida.py)
    }


def turno(chave: str) -> dict:
    rotulo, painel_d, controle, exibicao, arquivo = ESTADOS[chave]
    wav, alin = AUDIOS / f"{arquivo}.wav", AUDIOS / f"{arquivo}.json"
    tem = wav.exists() and alin.exists()
    t = montar(rotulo, FRASE, painel_d, controle, exibicao, wav if tem else None,
               json.loads(alin.read_text()) if tem else None, f"/audio/{arquivo}.wav")
    return {"estado": chave, "educada": bool(exibicao), **t}


def _entrada(corpo: dict) -> tuple[dict, float, dict]:
    """Painel, controle e face de exibição vindos da página, com os limites aplicados."""
    bruto = corpo.get("painel") or {}
    painel = {}
    for k in CAMPOS:
        lo, hi = (1.0, 5.0) if k in ("valencia", "excitacao") else (0.0, 1.0)
        painel[k] = min(hi, max(lo, float(bruto.get(k, 3.0 if lo else 0.0))))
    controle = min(1.0, max(0.0, float(corpo.get("controle", 0.5))))
    return painel, controle, SORRISO_EDUCADO if corpo.get("educada") else {}


def previa(corpo: dict) -> dict:
    """Só a face, sem voz e sem custo."""
    painel, controle, exibicao = _entrada(corpo)
    return {**montar("Ajuste manual", "", painel, controle, exibicao, None, None, None), "segurar": True}


def ao_vivo(corpo: dict) -> dict:
    """Face e voz gerada na hora para o texto digitado."""
    painel, controle, exibicao = _entrada(corpo)
    texto = " ".join(str(corpo.get("texto", "")).split())
    if not texto:
        raise fl.SemVoz("Escreva a frase que o rosto vai dizer.")
    m = ex.mascara(controle, 10.0, T_RACIONAL)
    r = fl.falar(ve.pedido(texto, SimpleNamespace(**painel), m), AO_VIVO)
    t = montar("Ao vivo", texto, painel, controle, exibicao, AO_VIVO / r["arquivo"], r["alinhamento"],
               f"/audio/ao-vivo/{r['arquivo']}")
    return {**t, "novo": r["novo"], "saldo": fl.saldo(AO_VIVO)}


class PonteCerebro:
    """Liga o fluxo SSE v0 da mente à CamadaMotora (30 Hz) e transmite quadros vivos para a página."""

    def __init__(self, eventos_url: str = "", mente_url: str = "", versao_padrao: str = "v32-dalva-manaus",
                 fps: int = 30, usar_voz: bool = True) -> None:
        self.eventos_url = eventos_url.strip()
        self.mente_url = mente_url.strip().rstrip("/")
        self.versao_padrao = versao_padrao
        self.fps = fps
        self.usar_voz = usar_voz
        self.motora = mo.CamadaMotora(fps=fps)
        self._lock = threading.Lock()
        self._assinantes: list[queue.Queue[str | None]] = []
        self._parar = threading.Event()
        self._sse_conectado = False
        self.eventos_recebidos = 0
        self.ultima_meta: dict = {
            "tipo": "meta",
            "fase": "repouso",
            "texto": "",
            "audio": None,
            "painel": vars(self.motora.painel),
            "controle": self.motora.controle_alvo,
            "vazamento": 0.0,
            "etiqueta": None,
            "prosodia": ex.PROSODIA_NEUTRA,
            "sentida": {},
        }
        self._th_motor: threading.Thread | None = None
        self._th_sse: threading.Thread | None = None

    def iniciar(self) -> "PonteCerebro":
        if self._th_motor is None:
            self._th_motor = threading.Thread(target=self._loop_motor, name="camada-motora-30hz", daemon=True)
            self._th_motor.start()
        if self.eventos_url and self._th_sse is None:
            self._th_sse = threading.Thread(target=self._loop_sse, name="consumidor-sse-mente", daemon=True)
            self._th_sse.start()
        return self

    def parar(self) -> None:
        self._parar.set()
        with self._lock:
            for q in list(self._assinantes):
                try:
                    q.put_nowait(None)
                except queue.Full:
                    pass
            self._assinantes.clear()

    def assinar(self) -> queue.Queue[str | None]:
        q: queue.Queue[str | None] = queue.Queue(maxsize=90)
        with self._lock:
            self._assinantes.append(q)
            meta_txt = json.dumps(self.ultima_meta, ensure_ascii=False)
        q.put_nowait(meta_txt)
        return q

    def cancelar(self, q: queue.Queue[str | None]) -> None:
        with self._lock:
            if q in self._assinantes:
                self._assinantes.remove(q)

    def _publicar(self, obj: dict) -> None:
        linha = json.dumps(obj, ensure_ascii=False)
        with self._lock:
            for q in list(self._assinantes):
                try:
                    q.put_nowait(linha)
                except queue.Full:
                    try:
                        q.get_nowait()
                        q.put_nowait(linha)
                    except queue.Empty:
                        pass

    def processar_evento(self, evento: dict) -> dict:
        """Recebe um evento v0 (do SSE ou de POST /api/evento), gera áudio na fala se ligado e atualiza a motora."""
        tipo = evento.get("tipo")
        url_audio: str | None = None
        alinhamento: dict | None = None
        env: list[float] | None = None
        dur_audio: float | None = None
        erro_voz: str | None = None

        if tipo == "fala" and self.usar_voz:
            texto_voz = _limpar_texto_voz(str(evento.get("texto", "")))
            if texto_voz and fl.saldo(AO_VIVO)["ligada"]:
                with self._lock:
                    painel_copia = SimpleNamespace(**vars(self.motora.painel))
                    m_copia = self.motora.mascara_atual
                try:
                    r = fl.falar(ve.pedido(texto_voz, painel_copia, m_copia), AO_VIVO)
                    wav_path = AO_VIVO / r["arquivo"]
                    url_audio = f"/audio/ao-vivo/{r['arquivo']}"
                    alinhamento = r["alinhamento"]
                    env = vd.envelope(str(wav_path))
                    dur_audio = _wav(wav_path)
                except fl.SemVoz as e:
                    erro_voz = str(e)

        with self._lock:
            self.eventos_recebidos += 1
            if tipo == "fala":
                self.motora.receber(evento, alinhamento=alinhamento, envelope=env, duracao_audio=dur_audio)
            else:
                self.motora.receber(evento)
            p = self.motora.painel
            sentida_aus = mu.para_aus(self.motora.via_emocional)
            meta = {
                "tipo": "meta",
                "evento": tipo,
                "turno": self.motora.turno_atual,
                "fase": self.motora.fase,
                "texto": self.motora.texto_fala if tipo in ("fala", "fim") else (evento.get("texto", "") if tipo == "mensagem" else self.ultima_meta.get("texto", "")),
                "mensagem_usuario": evento.get("texto", "") if tipo == "mensagem" else self.ultima_meta.get("mensagem_usuario", ""),
                "audio": url_audio,
                "rompante": bool(evento.get("rompante", False)) if tipo == "fala" else False,
                "painel": {k: round(float(getattr(p, k)), 3) for k in CAMPOS},
                "controle": round(self.motora.controle_alvo, 3),
                "conflito": round(self.motora.conflito_atual, 3),
                "vazamento": round(mu.vazamento(self.motora.via_emocional, self.motora.controle_alvo), 3),
                "etiqueta": ve.etiqueta(p, self.motora.mascara_atual),
                "prosodia": {k: round(v, 2) for k, v in ex.prosodia_sentida(p).items()},
                "sentida": {au: round(v, 3) for au, v in sentida_aus.items() if v > 0.01},
                "saldo": fl.saldo(AO_VIVO),
            }
            if erro_voz:
                meta["erro_voz"] = erro_voz
            self.ultima_meta = meta

        self._publicar(meta)
        return meta

    def _loop_motor(self) -> None:
        dt = 1.0 / self.fps
        while not self._parar.is_set():
            t_ini = time.perf_counter()
            with self._lock:
                tem_clientes = bool(self._assinantes)
                q = self.motora.avancar(dt)
            if tem_clientes:
                self._publicar({"tipo": "quadro", **q})
            espera = dt - (time.perf_counter() - t_ini)
            if espera > 0:
                self._parar.wait(espera)

    def _loop_sse(self) -> None:
        while not self._parar.is_set():
            try:
                req = urllib.request.Request(self.eventos_url, headers={"Accept": "text/event-stream"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    self._sse_conectado = True
                    for raw in resp:
                        if self._parar.is_set():
                            break
                        linha = raw.decode("utf-8", errors="ignore").strip()
                        if linha.startswith("data: "):
                            try:
                                ev = json.loads(linha[6:])
                                self.processar_evento(ev)
                            except json.JSONDecodeError:
                                pass
            except Exception:
                self._sse_conectado = False
                self._parar.wait(1.5)

    def status(self) -> dict:
        with self._lock:
            return {
                "conectado_sse": self._sse_conectado,
                "eventos_url": self.eventos_url or None,
                "mente_url": self.mente_url or None,
                "versao_padrao": self.versao_padrao,
                "fase": self.motora.fase,
                "turno": self.motora.turno_atual,
                "eventos_recebidos": self.eventos_recebidos,
            }


def encaminhar_conversa(ponte: PonteCerebro, corpo: dict) -> dict:
    """Encaminha uma mensagem da página do rosto para POST <mente_url>/conversar."""
    if not ponte.mente_url:
        raise fl.SemVoz("API da mente não configurada (inicie servidor.py com --mente-url).")
    msg = str(corpo.get("mensagem", "")).strip()
    if not msg:
        raise ValueError("mensagem vazia")
    payload = {
        "versao": corpo.get("versao") or ponte.versao_padrao,
        "mensagem": msg,
        "conversa_id": corpo.get("conversa_id") or "rosto-ao-vivo",
        "backend": corpo.get("backend") or os.environ.get("MENTE_BACKEND_PADRAO", "gateway"),
        "teto_usd": float(corpo.get("teto_usd") or 0.03),
    }
    if corpo.get("cliente_id"):
        payload["cliente_id"] = corpo["cliente_id"]
    if corpo.get("memoria_episodica"):
        payload["memoria_episodica"] = True
    req = urllib.request.Request(
        ponte.mente_url + "/conversar",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read().decode("utf-8"))


class Pedido(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(AQUI / "pagina"), **k)

    def log_message(self, *a):
        pass

    def _json(self, obj, status=200):
        corpo = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _servir_fluxo(self, ponte: PonteCerebro):
        q = ponte.assinar()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            self.wfile.write(b": conectado\n\n")
            self.wfile.flush()
            while True:
                try:
                    linha = q.get(timeout=15.0)
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    continue
                if linha is None:
                    break
                self.wfile.write(f"data: {linha}\n\n".encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            ponte.cancelar(q)

    def do_GET(self):
        u = urlparse(self.path)
        ponte: PonteCerebro | None = getattr(self.server, "ponte", None)
        if u.path == "/api/estados":
            return self._json([{"estado": k, "rotulo": v[0]} for k, v in ESTADOS.items()])
        if u.path == "/api/turno":
            chave = parse_qs(u.query).get("estado", [""])[0]
            return self._json(turno(chave)) if chave in ESTADOS else self._json({"erro": "estado desconhecido"}, 404)
        if u.path == "/api/cena":
            nome = Path(parse_qs(u.query).get("nome", [""])[0]).name
            arq = CENAS / f"{nome}.json"
            return self._json(json.loads(arq.read_text(encoding="utf-8"))) if (nome and arq.exists()) else self._json({"erro": "cena inexistente"}, 404)
        if u.path == "/api/saldo":
            return self._json(fl.saldo(AO_VIVO))
        if u.path == "/api/status":
            return self._json(ponte.status() if ponte else {"conectado_sse": False, "eventos_url": None, "mente_url": None})
        if u.path == "/api/fluxo":
            if ponte is None:
                return self._json({"erro": "ponte motora indisponível"}, 503)
            return self._servir_fluxo(ponte)
        if u.path.startswith("/audio/"):
            arq = (AO_VIVO if u.path.startswith("/audio/ao-vivo/") else AUDIOS) / Path(u.path).name
            if arq.suffix != ".wav" or not arq.exists():
                return self.send_error(404)
            dados = arq.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            return self.wfile.write(dados)
        return super().do_GET()

    def do_POST(self):
        ponte: PonteCerebro | None = getattr(self.server, "ponte", None)
        try:
            corpo = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 40000)) or b"{}")
            if self.path == "/api/previa":
                return self._json(previa(corpo))
            if self.path == "/api/falar":
                return self._json(ao_vivo(corpo))
            if self.path == "/api/evento":
                if ponte is None:
                    return self._json({"erro": "ponte motora indisponível"}, 503)
                return self._json(ponte.processar_evento(corpo))
            if self.path == "/api/conversar":
                if ponte is None:
                    return self._json({"erro": "ponte motora indisponível"}, 503)
                return self._json(encaminhar_conversa(ponte, corpo))
            return self._json({"erro": "rota desconhecida"}, 404)
        except fl.SemVoz as e:
            return self._json({"erro": str(e)}, 409)
        except (ValueError, TypeError):
            return self._json({"erro": "Pedido inválido."}, 400)


def criar_servidor(porta: int = 8791, eventos_url: str = "", mente_url: str = "",
                   versao_padrao: str = "v32-dalva-manaus", usar_voz: bool = True) -> ThreadingHTTPServer:
    ponte = PonteCerebro(eventos_url=eventos_url, mente_url=mente_url, versao_padrao=versao_padrao, usar_voz=usar_voz).iniciar()
    srv = ThreadingHTTPServer(("127.0.0.1", porta), Pedido)
    srv.ponte = ponte  # type: ignore[attr-defined]
    return srv


def main(argv=None) -> int:
    args_in = list(sys.argv[1:] if argv is None else argv)
    # Retrocompatível com `python servidor.py 8791`
    if len(args_in) == 1 and args_in[0].isdigit():
        args_in = ["--porta", args_in[0]]
    p = argparse.ArgumentParser(prog="servidor.py", description="Servidor local do rosto 3D (127.0.0.1).")
    p.add_argument("--porta", type=int, default=8791)
    p.add_argument("--eventos-url", default=os.environ.get("MENTE_EVENTOS_URL", ""))
    p.add_argument("--mente-url", default=os.environ.get("MENTE_API_URL", ""))
    p.add_argument("--versao", default=os.environ.get("MENTE_VERSAO_PADRAO", "v32-dalva-manaus"))
    a = p.parse_args(args_in)
    srv = criar_servidor(a.porta, a.eventos_url, a.mente_url, a.versao)
    extra = f" | eventos={a.eventos_url}" if a.eventos_url else ""
    extra += f" | mente={a.mente_url}" if a.mente_url else ""
    print(f"rosto em http://127.0.0.1:{srv.server_address[1]}{extra}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.ponte.parar()  # type: ignore[attr-defined]
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
