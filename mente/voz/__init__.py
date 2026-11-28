"""Saída de voz: só interface e conversão de marcas. A integração real com o ElevenLabs é a fase 2."""

from .tags import converter_marcas
from .interface import Sintetizador, SintetizadorStub

__all__ = ["converter_marcas", "Sintetizador", "SintetizadorStub"]
