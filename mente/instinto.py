"""Instinto: o Jev lê a mensagem e devolve o painel. Rápido, em probabilidades, sem explicar."""

from __future__ import annotations

from .config import Config
from .jev import consultar
from .painel import Painel, painel_de_respostas, perguntas_do_painel
from .transporte import Transporte


def resumir_historico(historico) -> dict:
    """O Jev usa mal o histórico bruto: ele recebe campos resumidos, montados aqui em código."""
    if not historico:
        return {}
    ultima_do_outro = next((t for q, t in reversed(historico) if q != "eu"), "")
    ultima_propria = next((t for q, t in reversed(historico) if q == "eu"), "")
    return {
        "turnos_anteriores": len(historico),
        "fala_anterior_do_interlocutor": ultima_do_outro[:300],
        "fala_anterior_propria": ultima_propria[:300],
    }


def estado_da_mensagem(mensagem: str, historico, releitura: str | None = None, memorias: dict | None = None) -> dict:
    est = {"mensagem_recebida": mensagem, **resumir_historico(historico)}
    if memorias:  # campos resumidos das memórias acesas (personagens.resumo_para_o_jev)
        est.update(memorias)
    if releitura:  # reavaliação que volta ao instinto: a releitura curta da mensagem (nunca o rascunho nem o painel)
        est["releitura_da_mensagem"] = releitura
    return est


async def sentir(transporte: Transporte, cfg: Config, mensagem: str, historico=(), releitura: str | None = None,
                 memorias: dict | None = None) -> tuple[Painel, str]:
    respostas, origem = await consultar(
        transporte,
        cfg.modelo_instinto,
        estado_da_mensagem(mensagem, historico, releitura, memorias),
        perguntas_do_painel("mensagem", cfg.painel_formato, cfg.instinto_conteudo),
        fallback_llm=cfg.fallback_llm,
        modelo_fallback=cfg.modelo_fallback,
    )
    return painel_de_respostas(respostas), origem
