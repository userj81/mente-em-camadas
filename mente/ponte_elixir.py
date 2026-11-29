"""Ponte online Python ↔ Elixir/OTP (motor sináptico + memória episódica DETS).

Mantém um único subprocesso BEAM quente (JSON-lines sobre stdin/stdout) para que cada pulso
sináptico em 2.076 a 50.000+ conceitos leve < 1 ms sem overhead de boot. Se o executável ``mix``
não estiver disponível no ambiente, degrada de forma segura sem quebrar a suíte.
"""

from __future__ import annotations

import atexit
import json
import shutil
import subprocess
import threading
from pathlib import Path

_RAIZ = Path(__file__).resolve().parent.parent
_PASTA_ELIXIR = _RAIZ / "elixir_mente"


class PonteElixir:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self._carregado: str | None = None

    def disponivel(self) -> bool:
        return _PASTA_ELIXIR.is_dir() and shutil.which("mix") is not None

    def _garantir_proc(self) -> subprocess.Popen[str]:
        if self._proc is not None and self._proc.poll() is None:
            return self._proc
        self._proc = subprocess.Popen(
            ["mix", "run", "--no-compile", "-e", "MenteElixir.Servidor.loop()"],
            cwd=str(_PASTA_ELIXIR),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self._carregado = None
        return self._proc

    def _pedir(self, payload: dict) -> dict:
        with self._lock:
            proc = self._garantir_proc()
            assert proc.stdin is not None and proc.stdout is not None
            proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            proc.stdin.flush()
            while True:
                linha = proc.stdout.readline()
                if not linha:
                    raise RuntimeError("worker Elixir encerrou inesperadamente")
                linha = linha.strip()
                if linha.startswith("{"):
                    return json.loads(linha)

    def carregar_conceitos(self, caminho_json: str | Path) -> int:
        cam = str(Path(caminho_json).resolve())
        if self._carregado == cam and self._proc is not None and self._proc.poll() is None:
            return 0
        resp = self._pedir({"cmd": "carregar", "caminho": cam})
        if not resp.get("ok"):
            raise RuntimeError(f"erro ao carregar conceitos no Elixir: {resp}")
        self._carregado = cam
        return int(resp["total"])

    def pulso(self, sementes: dict[str, float], top_k: int = 24, sinapses: bool = True) -> dict:
        resp = self._pedir({"cmd": "pulso", "sementes": sementes, "top_k": top_k, "sinapses": sinapses})
        if not resp.get("ok"):
            raise RuntimeError(f"erro no pulso Elixir: {resp}")
        return resp

    def registrar_episodio(self, cliente_id: str, episodio: dict) -> int:
        resp = self._pedir({"cmd": "registrar_episodio", "cliente": cliente_id, "episodio": episodio})
        if not resp.get("ok"):
            raise RuntimeError(f"erro ao gravar episódio no Elixir: {resp}")
        return int(resp["total_episodios"])

    def lembrar(self, cliente_id: str, limite: int = 5) -> list[dict]:
        resp = self._pedir({"cmd": "lembrar", "cliente": cliente_id, "limite": limite})
        if not resp.get("ok"):
            raise RuntimeError(f"erro ao ler memória episódica no Elixir: {resp}")
        return list(resp.get("episodios", []))

    def fechar(self) -> None:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                try:
                    if self._proc.stdin:
                        self._proc.stdin.close()
                    self._proc.wait(timeout=2)
                except Exception:
                    self._proc.kill()
            self._proc = None
            self._carregado = None


_INSTANCIA = PonteElixir()
atexit.register(_INSTANCIA.fechar)


def instancia() -> PonteElixir:
    return _INSTANCIA
