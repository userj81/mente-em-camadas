"""Erro transitório de rede é tentado de novo; erro definitivo sai na hora."""
import io
import urllib.error

import pytest

from mente import transporte
from mente.erros import ErroTransporte


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _erro(codigo):
    return urllib.error.HTTPError("u", codigo, "x", {}, io.BytesIO(b'{"detail":"x"}'))


@pytest.fixture(autouse=True)
def _sem_espera(monkeypatch):
    monkeypatch.setattr(transporte.time, "sleep", lambda s: None)


def test_queda_de_rede_passageira_e_tentada_de_novo(monkeypatch):
    falhas = [_erro(502), urllib.error.URLError("sem rede")]

    def falso(req, timeout):
        if falhas:
            raise falhas.pop(0)
        return _Resp(b'{"ok": true}')

    monkeypatch.setattr(transporte.urllib.request, "urlopen", falso)
    assert transporte._http("http://x", "GET", None, {}) == {"ok": True}


def test_erro_definitivo_nao_e_tentado_de_novo(monkeypatch):
    chamadas = []

    def falso(req, timeout):
        chamadas.append(1)
        raise _erro(401)

    monkeypatch.setattr(transporte.urllib.request, "urlopen", falso)
    with pytest.raises(ErroTransporte, match="401"):
        transporte._http("http://x", "GET", None, {})
    assert len(chamadas) == 1


def test_queda_longa_desiste_depois_das_tentativas(monkeypatch):
    chamadas = []

    def falso(req, timeout):
        chamadas.append(1)
        raise _erro(502)

    monkeypatch.setattr(transporte.urllib.request, "urlopen", falso)
    with pytest.raises(ErroTransporte, match="502"):
        transporte._http("http://x", "GET", None, {})
    assert len(chamadas) == transporte.TENTATIVAS_REDE
