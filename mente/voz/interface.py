"""Interface do sintetizador de voz. Nenhuma implementação aqui chama a API do ElevenLabs."""

from __future__ import annotations

from abc import ABC, abstractmethod

from .tags import converter_marcas


class Sintetizador(ABC):
    @abstractmethod
    def preparar(self, texto_com_marcas: str) -> str:
        """Devolve o texto pronto para enviar ao motor de voz (marcas convertidas)."""

    @abstractmethod
    def falar(self, texto_com_marcas: str) -> bytes:
        """Gera o áudio. Só existe de verdade na fase 2."""


class SintetizadorStub(Sintetizador):
    """Não chama API: converte as marcas e recusa gerar áudio."""

    def preparar(self, texto_com_marcas: str) -> str:
        return converter_marcas(texto_com_marcas)[0]

    def falar(self, texto_com_marcas: str) -> bytes:
        raise NotImplementedError("síntese de voz é a fase 2; este stub só converte marcas")
