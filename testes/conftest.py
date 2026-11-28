import asyncio

import pytest

from mente.config import Config
from mente.mock import TransporteMock


@pytest.fixture
def cfg():
    return Config(backend="mock")


@pytest.fixture
def mock():
    return TransporteMock()


def rodar(coro):
    return asyncio.run(coro)
