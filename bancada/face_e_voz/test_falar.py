import base64
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import falar as fl  # noqa: E402

PEDIDO = {"text": "[angry] Não foi isso.", "model_id": "eleven_v4", "voice_settings": {"stability": 0.5}}
RESPOSTA = {"audio_base64": base64.b64encode(b"RIFFfalso").decode(),
            "alignment": {"characters": ["o"], "character_start_times_seconds": [0.0],
                          "character_end_times_seconds": [0.1]}}


def ligar(monkeypatch, teto="100"):
    monkeypatch.setenv("MENTE_VOZ_ID", "voz-de-teste")
    monkeypatch.setenv("MENTE_VOZ_TETO_CARACTERES", teto)


def test_sem_teto_declarado_nada_e_gerado(tmp_path, monkeypatch):
    monkeypatch.delenv("MENTE_VOZ_TETO_CARACTERES", raising=False)
    chamadas = []
    with pytest.raises(fl.SemVoz):
        fl.falar(PEDIDO, tmp_path, enviar=lambda p: chamadas.append(p) or RESPOSTA)
    assert chamadas == []


def test_gera_grava_e_conta_os_caracteres(tmp_path, monkeypatch):
    ligar(monkeypatch)
    r = fl.falar(PEDIDO, tmp_path, enviar=lambda p: RESPOSTA)
    assert r["novo"] and (tmp_path / r["arquivo"]).read_bytes() == b"RIFFfalso"
    assert fl.saldo(tmp_path)["usados"] == len(PEDIDO["text"])


def test_fala_repetida_sai_do_que_ja_foi_gerado_sem_cobrar(tmp_path, monkeypatch):
    ligar(monkeypatch)
    chamadas = []
    envio = lambda p: chamadas.append(p) or RESPOSTA  # noqa: E731
    fl.falar(PEDIDO, tmp_path, enviar=envio)
    r = fl.falar(PEDIDO, tmp_path, enviar=envio)
    assert not r["novo"] and len(chamadas) == 1
    assert fl.saldo(tmp_path)["usados"] == len(PEDIDO["text"])


def test_teto_barra_antes_de_chamar(tmp_path, monkeypatch):
    ligar(monkeypatch, teto="10")
    chamadas = []
    with pytest.raises(fl.SemVoz, match="Teto de voz atingido"):
        fl.falar(PEDIDO, tmp_path, enviar=lambda p: chamadas.append(p) or RESPOSTA)
    assert chamadas == []


def test_fala_longa_demais_e_recusada(tmp_path, monkeypatch):
    ligar(monkeypatch, teto="100000")
    with pytest.raises(fl.SemVoz, match="longa demais"):
        fl.falar({**PEDIDO, "text": "a" * 301}, tmp_path, enviar=lambda p: RESPOSTA)
