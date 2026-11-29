import asyncio
import os
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
# Caminhos absolutos para os testes não dependerem do diretório de onde o pytest roda.
os.environ.setdefault("MENTE_VERSOES_DIR", str(RAIZ / "versoes"))
os.environ.setdefault("MENTE_PERSONAS_DIR", str(RAIZ / "personas"))
os.environ.setdefault("MENTE_JUIZES_DIR", str(RAIZ / "juizes"))
os.environ.setdefault("MENTE_TESTES_DIR", str(RAIZ / "testes"))
os.environ.setdefault("MENTE_CONCEITOS_DIR", str(RAIZ / "conceitos"))

from mente.config import Config  # noqa: E402
from mente.mock import TransporteMock  # noqa: E402


@pytest.fixture(autouse=True)
def saidas_isoladas(tmp_path, monkeypatch):
    """Nenhum teste grava no saidas/ do repositório."""
    monkeypatch.setenv("MENTE_SAIDAS", str(tmp_path / "saidas"))


@pytest.fixture
def cfg():
    return Config(backend="mock")


@pytest.fixture
def mock():
    return TransporteMock()


def rodar(coro):
    return asyncio.run(coro)
