"""Gera a fala na hora pelo motor de voz, com teto de caracteres e reaproveitamento do que já foi gerado.

Usa o mesmo proxy do backend ``gateway`` do projeto (variáveis MENTE_GATEWAY_URL, MENTE_GATEWAY_TOKEN_FILE e
MENTE_GATEWAY_TOKEN_VAR). Só gera se MENTE_VOZ_ID (a voz) e MENTE_VOZ_TETO_CARACTERES (o teto) estiverem definidos:
sem teto declarado, nada é cobrado. O contador fica num arquivo ao lado dos áudios e sobrevive a reinícios.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import urllib.request
from pathlib import Path

USD_POR_MIL = 0.08  # preço de tabela do modelo usado, conferido em 29/11/2026
MAX_POR_FALA = 300


class SemVoz(Exception):
    """Voz desligada, teto atingido ou falha do motor. A mensagem é para mostrar a quem usa."""


def _token() -> tuple[str, str]:
    url, arq = os.environ.get("MENTE_GATEWAY_URL", "").rstrip("/"), os.environ.get("MENTE_GATEWAY_TOKEN_FILE", "")
    if not url or not arq:
        raise SemVoz("Voz ao vivo desligada: o acesso ao motor de voz não está configurado.")
    nome = os.environ.get("MENTE_GATEWAY_TOKEN_VAR", "MENTE_GATEWAY_TOKEN")
    for linha in Path(arq).expanduser().read_text().splitlines():
        if linha.startswith(nome + "="):
            return url, linha.split("=", 1)[1].strip()
    raise SemVoz("Voz ao vivo desligada: chave de acesso não encontrada.")


def saldo(pasta: Path) -> dict:
    teto = int(os.environ.get("MENTE_VOZ_TETO_CARACTERES", "0") or 0)
    arq = pasta / "gasto.json"
    usados = json.loads(arq.read_text())["caracteres"] if arq.exists() else 0
    return {"ligada": bool(teto and os.environ.get("MENTE_VOZ_ID")), "teto": teto, "usados": usados,
            "restam": max(0, teto - usados), "usd_gasto": round(usados * USD_POR_MIL / 1000, 4)}


def falar(pedido: dict, pasta: Path, enviar=None) -> dict:
    """Devolve {"arquivo": nome.wav, "alinhamento": {...}, "novo": bool}. ``enviar`` existe para os testes."""
    pasta.mkdir(parents=True, exist_ok=True)
    texto = pedido["text"]
    if len(texto) > MAX_POR_FALA:
        raise SemVoz(f"Fala longa demais: o limite é de {MAX_POR_FALA} caracteres.")
    chave = hashlib.sha256(json.dumps(pedido, sort_keys=True).encode()).hexdigest()[:16]
    wav, alin = pasta / f"{chave}.wav", pasta / f"{chave}.json"
    if wav.exists() and alin.exists():
        return {"arquivo": wav.name, "alinhamento": json.loads(alin.read_text()), "novo": False}
    s = saldo(pasta)
    if not s["ligada"]:
        raise SemVoz("Voz ao vivo desligada: falta definir a voz e o teto de caracteres.")
    if len(texto) > s["restam"]:
        raise SemVoz(f"Teto de voz atingido: restam {s['restam']} caracteres e esta fala tem {len(texto)}.")
    dados = (enviar or _enviar)(pedido)
    if "audio_base64" not in dados:
        raise SemVoz("O motor de voz não devolveu áudio.")
    wav.write_bytes(base64.b64decode(dados["audio_base64"]))
    alin.write_text(json.dumps(dados.get("alignment") or {"characters": [], "character_start_times_seconds": [],
                                                             "character_end_times_seconds": []}))
    (pasta / "gasto.json").write_text(json.dumps({"caracteres": s["usados"] + len(texto)}))
    return {"arquivo": wav.name, "alinhamento": json.loads(alin.read_text()), "novo": True}


def _enviar(pedido: dict) -> dict:
    url, token = _token()
    envelope = {"service": "elevenlabs", "method": "POST", "body": pedido,
                "endpoint": f"/v1/text-to-speech/{os.environ['MENTE_VOZ_ID']}/with-timestamps?output_format=wav_22050"}
    req = urllib.request.Request(url + "/proxy", data=json.dumps(envelope).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Proxy-Auth": token})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            resp = json.load(r)
    except Exception as e:  # rede, proxy fora do ar
        raise SemVoz("Não consegui falar com o motor de voz.") from e
    dados = resp.get("data", resp)
    if resp.get("success") is False or not isinstance(dados, dict):
        raise SemVoz(f"O motor de voz recusou o pedido (status {resp.get('status')}).")
    return dados
