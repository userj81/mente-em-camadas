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
import ponte_3d as p3  # noqa: E402
import voz_eleven as ve  # noqa: E402

AUDIOS = AQUI.parent.parent / "saidas" / "voz-eleven"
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
    "medo": ("Medo", _p(ameaca=0.9, valencia=1.5, excitacao=4.5), 0.3, {}, "v4-scared"),
}


def turno(chave: str) -> dict:
    rotulo, painel_d, controle, exibicao, arquivo = ESTADOS[chave]
    painel = SimpleNamespace(**painel_d)
    wav, alin = AUDIOS / f"{arquivo}.wav", AUDIOS / f"{arquivo}.json"
    dur_audio, chaves_boca = 0.0, []
    if wav.exists() and alin.exists():
        with wave.open(str(wav)) as w:
            dur_audio = w.getnframes() / w.getframerate()
        chaves_boca = bc.boca(json.loads(alin.read_text()))
    duracao = T_FALA + (dur_audio or 3.0) + 0.8
    sentida = ex.face_sentida(painel)
    m_final = ex.mascara(controle, 10.0, T_RACIONAL)
    return {
        "estado": chave, "rotulo": rotulo, "texto": FRASE, "painel": painel_d, "controle": controle,
        "vazamento": round(ex.vazamento(sentida, controle), 3),
        "etiqueta": ve.etiqueta(painel, m_final),
        "prosodia": {k: round(v, 2) for k, v in ex.prosodia_sentida(painel).items()},
        "sentida": {au: round(v, 3) for au, v in sentida.items() if v > 0.01},
        "tempos": {"instinto": T_INSTINTO, "racional": T_RACIONAL, "fala": T_FALA, "fim": round(duracao, 2)},
        "audio": f"/audio/{arquivo}.wav" if dur_audio else None,
        "quadros": list(p3.quadros(painel, exibicao, controle, T_INSTINTO, T_RACIONAL, duracao)),
        "boca": chaves_boca,
    }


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
        if u.path.startswith("/audio/"):
            arq = AUDIOS / Path(u.path).name
            if arq.suffix != ".wav" or not arq.exists():
                return self.send_error(404)
            dados = arq.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            return self.wfile.write(dados)
        return super().do_GET()


if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8791
    print(f"rosto em http://127.0.0.1:{porta}")
    ThreadingHTTPServer(("127.0.0.1", porta), Pedido).serve_forever()
