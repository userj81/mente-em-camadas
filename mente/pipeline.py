"""Pipeline da V1: instinto e racional em paralelo; reflexo sai antes do integrador."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

from . import conflito, instinto, integrador, racional
from .config import Config
from .conflito import Nota
from .painel import Painel
from .portao import ROMPANTE, decidir_modo
from .racional import Rascunho
from .reflexo import gerar_reflexo
from .transporte import Transporte


@dataclass
class Analise:
    """O que existe antes do portão: independe de θ (útil para varrer θ sem repetir chamadas)."""

    mensagem: str
    historico: list
    painel: Painel
    origem_painel: str
    rascunho: Rascunho
    nota: Nota
    reflexo: str | None
    tempos: dict = field(default_factory=dict)


@dataclass
class Resultado:
    analise: Analise
    modo: str
    reflexo: str | None
    rompante: str | None
    fala: str
    reavaliado: bool
    fatos_suspeitos: list[str]
    prompt_integrador: list[dict]
    tempos: dict
    custo: float

    def para_dict(self) -> dict:
        a = self.analise
        return {
            "mensagem": a.mensagem,
            "painel": a.painel.para_dict(),
            "origem_painel": a.origem_painel,
            "rascunho": a.rascunho.texto,
            "confianca_rascunho": a.rascunho.confianca,
            "nota_conflito": a.nota.para_dict(),
            "painel_cru_jev": a.painel.cru,
            "painel_do_rascunho_cru_jev": a.nota.painel_rascunho.cru if a.nota.painel_rascunho else None,
            "modo": self.modo,
            "reflexo": self.reflexo,
            "rompante": self.rompante,
            "fala": self.fala,
            "reavaliado": self.reavaliado,
            "fatos_suspeitos": self.fatos_suspeitos,
            "tempos_s": {k: round(v, 3) for k, v in self.tempos.items()},
            "custo_usd": round(self.custo, 6),
        }


async def analisar(transporte: Transporte, cfg: Config, mensagem: str, historico=(), ao_reflexo=None) -> Analise:
    """Instinto ∥ racional. O reflexo é emitido (``ao_reflexo``) assim que o instinto termina, antes do racional."""
    t0 = time.perf_counter()
    tempos: dict = {}

    async def _instinto():
        r = await instinto.sentir(transporte, cfg, mensagem, historico)
        tempos["instinto"] = time.perf_counter() - t0
        return r

    async def _racional():
        r = await racional.pensar(transporte, cfg, mensagem, historico)
        tempos["racional"] = time.perf_counter() - t0
        return r

    t_ins = asyncio.ensure_future(_instinto())
    t_rac = asyncio.ensure_future(_racional())
    try:
        painel, origem = await t_ins
        marca = gerar_reflexo(painel)
        tempos["reflexo"] = time.perf_counter() - t0
        if ao_reflexo is not None and marca:
            ao_reflexo(marca)
        rascunho = await t_rac
    except BaseException:
        for t in (t_ins, t_rac):
            t.cancel()
        raise

    t1 = time.perf_counter()
    nota = await conflito.detectar(transporte, cfg, mensagem, rascunho.texto, painel)
    tempos["conflito"] = time.perf_counter() - t1
    return Analise(mensagem, list(historico), painel, origem, rascunho, nota, marca, tempos)


async def falar(transporte: Transporte, cfg: Config, analise: Analise) -> Resultado:
    custo0 = transporte.custo_total
    modo = decidir_modo(analise.painel, analise.nota, cfg.theta, cfg.limiar_conflito)
    rascunho = analise.rascunho
    reavaliado = False
    tempos = dict(analise.tempos)
    if cfg.reavaliar and analise.nota.conflito(cfg.limiar_conflito):
        t = time.perf_counter()
        rascunho = await racional.reavaliar(
            transporte, cfg, analise.mensagem, rascunho, analise.nota.para_texto(), analise.historico
        )
        tempos["reavaliacao"] = time.perf_counter() - t
        reavaliado = True
    t = time.perf_counter()
    fala = await integrador.falar(transporte, cfg, analise.mensagem, rascunho, analise.painel, analise.nota, modo)
    tempos["integrador"] = time.perf_counter() - t
    suspeitos = integrador.checar_fatos(
        " ".join(x for x in (fala.rompante, fala.fala) if x), rascunho.texto, analise.mensagem
    )
    return Resultado(
        analise, modo, analise.reflexo, fala.rompante, fala.fala, reavaliado, suspeitos, fala.prompt, tempos,
        transporte.custo_total - custo0,
    )


async def executar(transporte: Transporte, cfg: Config, mensagem: str, historico=(), ao_reflexo=None) -> Resultado:
    custo0 = transporte.custo_total
    analise = await analisar(transporte, cfg, mensagem, historico, ao_reflexo)
    res = await falar(transporte, cfg, analise)
    res.custo = transporte.custo_total - custo0
    return res
