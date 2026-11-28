"""Pipeline: instinto e racional em paralelo; reflexo sai antes do integrador. Lê as opções da ``Config`` (versão).

Com a ``Config`` padrão (versão ``v1-base``) o comportamento é o da V1. Cada opção ligada por uma versão muda só o seu
trecho: humor (painel), memórias (instinto e integrador), racional que vê o painel (ordem), urgência relativa (portão),
dois tempos (nota), reavaliação (antes do integrador), persona e comprimento (integrador), controle (sem camadas).
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

from . import conflito, controle as controle_mod, estado as estado_mod, higiene, instinto, integrador, personagem, racional, racional_informado, sensibilidade as sens_mod, voz_interior as voz_mod
from .config import Config
from .conflito import Nota
from .estado import EstadoConversa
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
    painel: Painel  # já com o humor aplicado (igual ao cru quando o humor está desligado)
    origem_painel: str
    rascunho: Rascunho
    nota: Nota
    reflexo: str | None
    tempos: dict = field(default_factory=dict)
    painel_cru: Painel | None = None  # como o Jev leu a mensagem, antes do humor
    humor_antes: tuple | None = None
    memorias: list = field(default_factory=list)  # memórias acesas (com relevância e pontuação)
    voz_interior: str | None = None  # H10: o sentimento em palavras (só nas versões que ligam a voz interior)


@dataclass
class Resultado:
    analise: Analise | None  # None no controle de persona única (não há camadas)
    modo: str
    reflexo: str | None
    rompante: str | None
    fala: str
    reavaliado: bool
    fatos_suspeitos: list[str]
    prompt_integrador: list[dict]
    tempos: dict
    custo: float
    mensagem: str = ""
    humor_antes: tuple | None = None
    humor_depois: tuple | None = None
    controle: float = 0.0
    theta: float | None = None
    reavaliacao: dict | None = None  # {"modo", "releitura", "painel_novo", "nota_nova"}
    painel_final: Painel | None = None  # o painel que o integrador viu (o da releitura, se houve)
    nota_final: Nota | None = None
    versao: str = ""
    fora_do_mundo: bool = False  # a mensagem é uma pergunta fora do mundo da persona (preenchido pela rodada)
    sensibilidade: dict | None = None  # H7: ver sensibilidade.py (só quando ligada na rodada)

    @property
    def texto_final(self) -> str:
        """O que a pessoa lê: rompante e fala (sem o reflexo, que é marca de tom e só existe nas camadas)."""
        return " ".join(x for x in (self.rompante, self.fala) if x)

    def para_dict(self) -> dict:
        a = self.analise
        texto = self.texto_final
        d: dict = {
            "mensagem": a.mensagem if a else self.mensagem,
            "versao": self.versao, "fora_do_mundo": self.fora_do_mundo,
            "modo": self.modo, "reflexo": self.reflexo, "rompante": self.rompante, "fala": self.fala,
            "reavaliado": self.reavaliado, "fatos_suspeitos": self.fatos_suspeitos,
            "tempos_s": {k: round(v, 3) for k, v in self.tempos.items()},
            "custo_usd": round(self.custo, 6),
            "higiene": {
                "scripts_estranhos": higiene.scripts_estranhos(texto),
                "voz_de_assistente": higiene.voz_de_assistente(texto),
                "mistura_de_idioma": higiene.mistura_de_idioma(texto),
                **higiene.comprimento(texto),
            },
            "prompt_integrador": self.prompt_integrador,
        }
        if a is None:
            d["camadas"] = False
            return d
        p = self.painel_final or a.painel
        n = self.nota_final or a.nota
        d.update({
            "camadas": True,
            "painel": a.painel.para_dict(),
            "painel_antes_do_humor": a.painel_cru.para_dict() if a.painel_cru else None,
            "painel_final": p.para_dict(),
            "vetor_painel": [round(x, 4) for x in a.painel.vetor()],
            "origem_painel": a.origem_painel,
            "rascunho": a.rascunho.texto,
            "pauta": a.rascunho.pauta,
            "confianca_rascunho": a.rascunho.confianca,
            "nota_conflito": a.nota.para_dict(),
            "nota_final": n.para_dict(),
            "conflito": bool(n.conflito(self._limiar)),
            "limiar_conflito": self._limiar,
            "painel_cru_jev": a.painel.cru,
            "painel_do_rascunho_cru_jev": a.nota.painel_rascunho.cru if a.nota.painel_rascunho else None,
            "urgencia": round(p.urgencia(), 4),
            "controle": round(self.controle, 4),
            "theta": self.theta,
            "humor_antes": list(self.humor_antes) if self.humor_antes else None,
            "humor_depois": list(self.humor_depois) if self.humor_depois else None,
            "voz_interior": a.voz_interior,
            "memorias_acesas": [{"id": m["id"], "texto": m["texto"], "pontuacao": m["pontuacao"], "valencia": m["valencia"]}
                                for m in a.memorias],
            "reavaliacao": self.reavaliacao,
            "sensibilidade": self.sensibilidade,
        })
        return d

    _limiar: float = 0.30  # preenchido pelo pipeline; só para o rastro


async def _memorias(cfg: Config, mensagem: str) -> list[dict]:
    if cfg.memorias == "ligadas" and cfg.memorias_banco:
        return personagem.recuperar(mensagem, cfg.memorias_banco, cfg.memorias_top_k)
    return []


async def analisar(transporte: Transporte, cfg: Config, mensagem: str, historico=(), ao_reflexo=None,
                   estado: EstadoConversa | None = None) -> Analise:
    """Instinto ∥ racional. O reflexo é emitido (``ao_reflexo``) assim que o instinto termina, antes do racional.

    Com ``racional_ve_painel`` o racional espera o painel (H1/H2): a ordem deixa de ser paralela por construção."""
    t0 = time.perf_counter()
    tempos: dict = {}
    acesas = await _memorias(cfg, mensagem)
    resumo_jev = personagem.resumo_para_o_jev(acesas)

    async def _instinto():
        r = await instinto.sentir(transporte, cfg, mensagem, historico, memorias=resumo_jev)
        tempos["instinto"] = time.perf_counter() - t0
        return r

    async def _racional(painel_em_texto: str | None = None):
        if painel_em_texto is None:
            r = await racional.pensar(transporte, cfg, mensagem, historico)
        else:
            r = await racional_informado.pensar_informado(transporte, cfg, mensagem, painel_em_texto, historico)
        tempos["racional"] = time.perf_counter() - t0
        return r

    humor_antes = estado.humor_atual(cfg) if estado else None

    async def _voz(painel_voz=None):
        if painel_voz is None:  # da_mensagem: sem o Jev
            r = await voz_mod.da_mensagem(transporte, cfg, mensagem, acesas or None, historico)
        else:
            r = await voz_mod.do_painel(transporte, cfg, mensagem, painel_voz, humor_antes if cfg.humor["ativo"] else None,
                                        acesas or None, historico)
        tempos["voz_interior"] = time.perf_counter() - t0
        return r

    t_ins = asyncio.ensure_future(_instinto())
    t_rac = None if cfg.racional_ve_painel else asyncio.ensure_future(_racional())
    t_voz = asyncio.ensure_future(_voz()) if cfg.voz_interior == "da_mensagem" else None
    try:
        painel_cru, origem = await t_ins
        painel = estado.aplicar_humor(painel_cru, cfg) if estado else painel_cru
        marca = gerar_reflexo(painel)
        tempos["reflexo"] = time.perf_counter() - t0
        tempos["precoce"] = tempos["instinto"]  # o sinal precoce sai com o painel, em código
        if ao_reflexo is not None and marca:
            ao_reflexo(marca)
        if cfg.voz_interior == "do_painel":  # em paralelo com o racional: não soma latência
            t_voz = asyncio.ensure_future(_voz(painel))
        if cfg.racional_ve_painel:
            rascunho = await _racional(painel.para_texto())
        else:
            rascunho = await t_rac
        voz = await t_voz if t_voz is not None else None
    except BaseException:
        for t in (t_ins, t_rac, t_voz):
            if t is not None:
                t.cancel()
        raise

    t1 = time.perf_counter()
    nota = await conflito.detectar(transporte, cfg, mensagem, rascunho.texto, painel)
    tempos["conflito"] = time.perf_counter() - t1
    return Analise(mensagem, list(historico), painel, origem, rascunho, nota, marca, tempos, painel_cru, humor_antes, acesas, voz)


async def sondar(transporte: Transporte, cfg: Config, mensagem: str) -> Painel:
    """Só o instinto, sem histórico nem humor: o painel da frase isolada (para medir o efeito do histórico)."""
    painel, _ = await instinto.sentir(transporte, cfg, mensagem, ())
    return painel


async def falar(transporte: Transporte, cfg: Config, analise: Analise, estado: EstadoConversa | None = None,
                sensibilidade: bool = False) -> Resultado:
    custo0 = transporte.custo_total
    painel, nota, rascunho = analise.painel, analise.nota, analise.rascunho
    relativa = cfg.urgencia_formula == "relativa"
    ctl = estado_mod.controle(painel, analise.mensagem, estado, cfg) if relativa else 0.0
    modo = decidir_modo(painel, nota, cfg.theta, cfg.limiar_conflito, ctl)
    tempos = dict(analise.tempos)
    reav_info = None
    reavaliado = False
    if cfg.reavaliacao != "desligada" and nota.conflito(cfg.limiar_conflito):
        t = time.perf_counter()
        com_releitura = cfg.reavaliacao == "instinto"
        rascunho = await racional.reavaliar(
            transporte, cfg, analise.mensagem, rascunho, nota.para_texto(), analise.historico, com_releitura
        )
        reavaliado = True
        reav_info = {"modo": cfg.reavaliacao, "releitura": rascunho.releitura or None}
        if com_releitura:
            # o instinto lê de novo, agora com a releitura; o racional continua sem ver o painel
            novo_cru, _ = await instinto.sentir(
                transporte, cfg, analise.mensagem, analise.historico, releitura=rascunho.releitura or rascunho.texto[:200],
                memorias=personagem.resumo_para_o_jev(analise.memorias),
            )
            painel = estado.aplicar_humor(novo_cru, cfg) if estado else novo_cru
            nota = await conflito.detectar(transporte, cfg, analise.mensagem, rascunho.texto, painel)
            ctl = estado_mod.controle(painel, analise.mensagem, estado, cfg) if relativa else 0.0
            modo = decidir_modo(painel, nota, cfg.theta, cfg.limiar_conflito, ctl)
            reav_info["painel_novo"] = painel.para_dict()
            reav_info["distancia_nova"] = round(nota.distancia, 3)
        tempos["reavaliacao"] = time.perf_counter() - t
    t = time.perf_counter()
    fala = await integrador.falar(transporte, cfg, analise.mensagem, rascunho, painel, nota, modo, analise.memorias or None,
                                  analise.voz_interior)
    tempos["integrador"] = time.perf_counter() - t
    suspeitos = integrador.checar_fatos(
        " ".join(x for x in (fala.rompante, fala.fala) if x), rascunho.texto_completo(), analise.mensagem
    )
    sens = None
    if sensibilidade:  # H7: o mesmo rascunho, agora com painel neutro, sem memórias, regulado e sem conflito
        c1 = transporte.custo_total
        neutra = await integrador.falar(transporte, cfg, analise.mensagem, rascunho, sens_mod.painel_neutro(), sens_mod.nota_neutra(), "regulado", None)
        sens = sens_mod.medir(fala.fala if not fala.rompante else fala.rompante + " " + fala.fala,
                              neutra.fala if not neutra.rompante else neutra.rompante + " " + neutra.fala)
        sens["custo_usd"] = round(transporte.custo_total - c1, 6)
    humor_depois = None
    if estado is not None:
        estado.fechar_turno(analise.painel_cru or analise.painel, modo == ROMPANTE, cfg)
        humor_depois = estado.humor_atual(cfg) if cfg.humor["ativo"] else None
    res = Resultado(
        analise, modo, analise.reflexo, fala.rompante, fala.fala, reavaliado, suspeitos, fala.prompt, tempos,
        transporte.custo_total - custo0, analise.mensagem,
        analise.humor_antes if cfg.humor["ativo"] else None, humor_depois, ctl, cfg.theta, reav_info, painel, nota,
    )
    res._limiar = cfg.limiar_conflito
    res.sensibilidade = sens
    return res


async def executar_controle(transporte: Transporte, cfg: Config, mensagem: str, historico=(), estado: EstadoConversa | None = None) -> Resultado:
    custo0 = transporte.custo_total
    acesas = await _memorias(cfg, mensagem)
    t = time.perf_counter()
    f = await controle_mod.responder(transporte, cfg, mensagem, historico, acesas or None)
    tempos = {"controle": time.perf_counter() - t}
    if estado is not None:
        estado.turnos += 1
    suspeitos = integrador.checar_fatos(" ".join(x for x in (f.rompante, f.fala) if x), "", mensagem)
    # sem rascunho não há "fato de origem": o controle é conferido só contra a mensagem recebida
    return Resultado(None, "controle", None, f.rompante, f.fala, False, suspeitos, f.prompt, tempos,
                     transporte.custo_total - custo0, mensagem)


async def executar(transporte: Transporte, cfg: Config, mensagem: str, historico=(), ao_reflexo=None,
                   estado: EstadoConversa | None = None, sensibilidade: bool = False) -> Resultado:
    if cfg.modo_geracao == "controle_persona":
        return await executar_controle(transporte, cfg, mensagem, historico, estado)
    custo0 = transporte.custo_total
    analise = await analisar(transporte, cfg, mensagem, historico, ao_reflexo, estado)
    res = await falar(transporte, cfg, analise, estado, sensibilidade)
    res.custo = transporte.custo_total - custo0
    return res
