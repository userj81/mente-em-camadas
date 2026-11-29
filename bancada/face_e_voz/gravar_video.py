"""Grava vídeo .mp4 com som de uma cena do rosto 3D usando Chrome local (CDP) + ffmpeg.

Sem dependências externas (cliente WebSocket mínimo em biblioteca padrão).
Uso:
  python bancada/face_e_voz/gravar_video.py --cena conversa-real --saida saidas/videos/rosto-conversa-real.mp4
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))

import servidor as srv_rosto  # noqa: E402

CHROME_CANDIDATOS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome",
    "chromium",
)


def _achar_chrome() -> str:
    for c in CHROME_CANDIDATOS:
        if Path(c).exists() or shutil.which(c):
            return c
    raise RuntimeError("Chrome/Chromium não encontrado nesta máquina.")


class _CDP:
    """Cliente WebSocket RFC6455 mínimo para Chrome DevTools Protocol em 127.0.0.1."""

    def __init__(self, ws_url: str) -> None:
        sem_proto = ws_url.replace("ws://", "", 1)
        host_port, caminho = sem_proto.split("/", 1)
        host, porta_s = host_port.split(":")
        self.sock = socket.create_connection((host, int(porta_s)), timeout=30)
        chave = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET /{caminho} HTTP/1.1\r\n"
            f"Host: {host_port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {chave}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.sock.recv(4096)
        self._id = 0

    def _enviar_texto(self, txt: str) -> None:
        dados = txt.encode("utf-8")
        n = len(dados)
        cab = bytearray([0x81])
        if n < 126:
            cab.append(0x80 | n)
        elif n < 65536:
            cab.append(0x80 | 126)
            cab.extend(struct.pack("!H", n))
        else:
            cab.append(0x80 | 127)
            cab.extend(struct.pack("!Q", n))
        mask = os.urandom(4)
        cab.extend(mask)
        mascarado = bytes(b ^ mask[i & 3] for i, b in enumerate(dados))
        self.sock.sendall(bytes(cab) + mascarado)

    def _ler_exato(self, n: int) -> bytes:
        out = bytearray()
        while len(out) < n:
            parte = self.sock.recv(n - len(out))
            if not parte:
                raise EOFError("Conexão CDP encerrada.")
            out.extend(parte)
        return bytes(out)

    def _ler_mensagem(self) -> dict:
        while True:
            b1, b2 = self._ler_exato(2)
            opcode = b1 & 0x0F
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack("!H", self._ler_exato(2))[0]
            elif n == 127:
                n = struct.unpack("!Q", self._ler_exato(8))[0]
            if b2 & 0x80:
                mask = self._ler_exato(4)
                payload = bytes(b ^ mask[i & 3] for i, b in enumerate(self._ler_exato(n)))
            else:
                payload = self._ler_exato(n)
            if opcode == 0x01:
                return json.loads(payload.decode("utf-8"))
            if opcode == 0x08:
                raise EOFError("WebSocket fechado pelo Chrome.")

    def chamar(self, metodo: str, params: dict | None = None) -> dict:
        self._id += 1
        meu = self._id
        self._enviar_texto(json.dumps({"id": meu, "method": metodo, "params": params or {}}))
        while True:
            msg = self._ler_mensagem()
            if msg.get("id") == meu:
                if "error" in msg:
                    raise RuntimeError(f"Erro CDP {metodo}: {msg['error']}")
                return msg.get("result", {})

    def fechar(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


def gravar(nome_cena: str, saida_mp4: Path, fps: int = 24, largura: int = 1280, altura: int = 720,
           offset_inicio: float = 0.0) -> Path:
    cena_arq = srv_rosto.CENAS / f"{nome_cena}.json"
    if not cena_arq.exists():
        raise FileNotFoundError(f"Cena não encontrada: {cena_arq}")
    cena = json.loads(cena_arq.read_text(encoding="utf-8"))
    duracao = float(cena["tempos"]["fim"])
    t_fala = float(cena["tempos"]["fala"])
    wav_local = cena.get("wav_local")

    srv = srv_rosto.criar_servidor(0, usar_voz=False)
    porta = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()

    chrome_bin = _achar_chrome()
    tmp_dir = Path(tempfile.mkdtemp(prefix="gravar-rosto-"))
    perfil = tmp_dir / "perfil"
    quadros_dir = tmp_dir / "quadros"
    quadros_dir.mkdir()
    dbg_porta = 9235
    url = f"http://127.0.0.1:{porta}/?cena={nome_cena}&captura=1"

    proc = subprocess.Popen(
        [
            chrome_bin,
            "--headless=new",
            "--disable-gpu-sandbox",
            "--use-gl=angle",
            "--use-angle=metal",
            "--enable-webgl",
            "--ignore-gpu-blocklist",
            f"--window-size={largura},{altura}",
            f"--user-data-dir={perfil}",
            f"--remote-debugging-port={dbg_porta}",
            url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cdp = None
    try:
        ws_url = None
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{dbg_porta}/json", timeout=2) as r:
                    alvos = json.loads(r.read().decode())
                pag = next((a for a in alvos if a.get("type") == "page" and "webSocketDebuggerUrl" in a), None)
                if pag:
                    ws_url = pag["webSocketDebuggerUrl"]
                    break
            except Exception:
                time.sleep(0.15)
        if not ws_url:
            raise RuntimeError("Chrome CDP não subiu na porta de depuração.")

        cdp = _CDP(ws_url)
        cdp.chamar("Emulation.setDeviceMetricsOverride", {
            "width": largura, "height": altura, "deviceScaleFactor": 1, "mobile": False,
        })

        # Espera a página carregar cabeca.glb e marcar document.title = 'pronto'
        pronto = False
        for _ in range(120):
            r = cdp.chamar("Runtime.evaluate", {"expression": "document.title", "returnByValue": True})
            if r.get("result", {}).get("value") == "pronto":
                pronto = True
                break
            time.sleep(0.15)
        if not pronto:
            raise RuntimeError("Página do rosto não chegou ao estado 'pronto' a tempo.")

        total = int(round((duracao - offset_inicio) * fps))
        for i in range(total + 1):
            t_s = offset_inicio + i / fps
            cdp.chamar("Runtime.evaluate", {"expression": f"window.__irPara({t_s:.4f})", "returnByValue": True})
            shot = cdp.chamar("Page.captureScreenshot", {"format": "jpeg", "quality": 90})
            (quadros_dir / f"f_{i:05d}.jpg").write_bytes(base64.b64decode(shot["data"]))

        saida_mp4.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "ffmpeg", "-y", "-framerate", str(fps),
            "-i", str(quadros_dir / "f_%05d.jpg"),
        ]
        if wav_local and Path(wav_local).exists():
            atraso = max(0.0, t_fala - offset_inicio)
            cmd += ["-itsoffset", f"{atraso:.3f}", "-i", str(wav_local), "-c:a", "aac", "-b:a", "128k"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest", str(saida_mp4)]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return saida_mp4
    finally:
        if cdp is not None:
            cdp.fechar()
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        srv.ponte.parar()  # type: ignore[attr-defined]
        srv.shutdown()
        srv.server_close()
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Grava vídeo .mp4 com som de uma cena do rosto 3D.")
    p.add_argument("--cena", required=True)
    p.add_argument("--saida", required=True)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--largura", type=int, default=1280)
    p.add_argument("--altura", type=int, default=720)
    p.add_argument("--inicio", type=float, default=0.0, help="Recorte inicial em segundos.")
    a = p.parse_args(argv)
    out = gravar(a.cena, Path(a.saida), a.fps, a.largura, a.altura, a.inicio)
    print(f"vídeo gravado: {out} ({out.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
