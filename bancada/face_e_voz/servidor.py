"""Servidor local da página do rosto (só 127.0.0.1, biblioteca padrão). ``python servidor.py`` e abrir a porta 8791.

Para cada estado de teste devolve a linha do tempo da face (``ponte_3d``), a boca (``boca``) e o áudio já gerado, se
existir em ``saidas/voz-eleven/`` (pasta fora do repositório). Não chama rede nem motor de voz.
"""

from __future__ import annotations

import json
import sys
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
import ponte_3d as p3  # noqa: E402
import vida as vd  # noqa: E402
import voz_eleven as ve  # noqa: E402

AUDIOS = AQUI.parent.parent / "saidas" / "voz-eleven"
AO_VIVO = AUDIOS / "ao-vivo"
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


class Pedido(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(AQUI / "pagina"), **k)

    def log_message(self, *a):
        pass

    def _json(self, obj, status=200):
        corpo = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/estados":
            return self._json([{"estado": k, "rotulo": v[0]} for k, v in ESTADOS.items()])
        if u.path == "/api/turno":
            chave = parse_qs(u.query).get("estado", [""])[0]
            return self._json(turno(chave)) if chave in ESTADOS else self._json({"erro": "estado desconhecido"}, 404)
        if u.path == "/api/saldo":
            return self._json(fl.saldo(AO_VIVO))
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
        try:
            corpo = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 20000)) or b"{}")
            if self.path == "/api/previa":
                return self._json(previa(corpo))
            if self.path == "/api/falar":
                return self._json(ao_vivo(corpo))
            return self._json({"erro": "rota desconhecida"}, 404)
        except fl.SemVoz as e:
            return self._json({"erro": str(e)}, 409)
        except (ValueError, TypeError):
            return self._json({"erro": "Pedido inválido."}, 400)


if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8791
    print(f"rosto em http://127.0.0.1:{porta}")
    ThreadingHTTPServer(("127.0.0.1", porta), Pedido).serve_forever()
