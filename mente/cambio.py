"""Câmbio Automático (H26 — roteamento cognitivo em duas marchas).

Decide em código (0 ms, determinístico e auditável) se um turno fica na:
- **1ª marcha (modelo leve/barato):** turno operacional resolvido de forma limpa pela ``via_rapida``,
  sem tensão emocional alta, sem rompante e sem atrito operacional.
- **2ª marcha (modelo grande de fronteira):** turno que exige alta nuance emocional, raciocínio aberto
  fora da ``via_rapida``, resolução de conflito/rompante ou condução delicada de negação/falha/transferência.

Desligado por padrão (``cfg.cambio["ativo"] = False``): não altera nenhuma versão existente.
"""

from __future__ import annotations

from dataclasses import replace

from .config import Config
from .conflito import Nota
from .painel import Painel
from .portao import ROMPANTE

ESTADOS_ATRITO = ("negado", "falhou")
ACOES_DELICADAS = ("transferir_para_humano", "estornar", "cancelar_pedido")


def _motivos_tensao(painel: Painel, limiar_tensao: float) -> list[str]:
    motivos: list[str] = []
    if max(painel.raiva, painel.ameaca, painel.vergonha) >= limiar_tensao:
        motivos.append("tensao_emocional")
    elif painel.valencia <= 1.8 and painel.excitacao >= 4.0:
        motivos.append("desprazer_intenso")
    return motivos


def _motivos_plano(plano, subir_em_negacao: bool) -> list[str]:
    if not subir_em_negacao or plano is None:
        return []
    itens = (plano.registro or {}).get("itens") or []
    motivos: list[str] = []
    if any(i.get("estado") in ESTADOS_ATRITO for i in itens):
        motivos.append("acao_negada_ou_falhou")
    if any(i.get("acao") in ACOES_DELICADAS and i.get("estado") in ("feito", "confirmacao") for i in itens):
        motivos.append("acao_sensivel")
    if len([i for i in itens if i.get("estado") == "feito"]) >= 3:
        motivos.append("multiplas_acoes")
    return motivos


def decidir_racional(cfg: Config, painel: Painel, plano, usou_via_rapida: bool) -> dict:
    """Decide a marcha do Racional (só chamado quando a via_rapida não produziu pauta direta)."""
    c = cfg.cambio
    if not c.get("ativo") or not c.get("modelo_grande"):
        return {"ativo": False, "marcha": 1, "modelo": cfg.modelo_racional, "motivos": []}
    motivos: list[str] = []
    if c.get("subir_sem_via_rapida", True) and not usou_via_rapida:
        motivos.append("sem_via_rapida")
    motivos.extend(_motivos_tensao(painel, float(c.get("limiar_tensao", 0.60))))
    motivos.extend(_motivos_plano(plano, bool(c.get("subir_em_negacao", True))))
    if motivos:
        return {"ativo": True, "marcha": 2, "modelo": c["modelo_grande"], "motivos": motivos}
    return {"ativo": True, "marcha": 1, "modelo": cfg.modelo_racional, "motivos": []}


def decidir_integrador(cfg: Config, painel: Painel, nota: Nota, modo: str, plano, usou_via_rapida: bool) -> dict:
    """Decide a marcha do Integrador com todos os sinais do turno (instinto, conflito, modo e ações)."""
    c = cfg.cambio
    if not c.get("ativo") or not c.get("modelo_grande"):
        return {"ativo": False, "marcha": 1, "modelo": cfg.modelo_integrador, "motivos": []}
    motivos: list[str] = []
    if c.get("subir_em_rompante", True) and modo == ROMPANTE:
        motivos.append("rompante")
    if nota.distancia >= float(c.get("limiar_conflito", 0.35)):
        motivos.append("conflito_alto")
    motivos.extend(_motivos_tensao(painel, float(c.get("limiar_tensao", 0.60))))
    if c.get("subir_sem_via_rapida", True) and not usou_via_rapida:
        motivos.append("sem_via_rapida")
    motivos.extend(_motivos_plano(plano, bool(c.get("subir_em_negacao", True))))
    if motivos:
        return {"ativo": True, "marcha": 2, "modelo": c["modelo_grande"], "motivos": motivos}
    return {"ativo": True, "marcha": 1, "modelo": cfg.modelo_integrador, "motivos": []}


def com_modelo_racional(cfg: Config, modelo: str) -> Config:
    return cfg if modelo == cfg.modelo_racional else replace(cfg, modelo_racional=modelo)


def com_modelo_integrador(cfg: Config, modelo: str) -> Config:
    return cfg if modelo == cfg.modelo_integrador else replace(cfg, modelo_integrador=modelo)
