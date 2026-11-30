"""Pipeline: instinto e racional em paralelo; reflexo sai antes do integrador. Lê as opções da ``Config`` (versão).

Com a ``Config`` padrão (versão ``v1-base``) o comportamento é o da V1. Cada opção ligada por uma versão muda só o seu
trecho: humor (painel), memórias (instinto e integrador), racional que vê o painel (ordem), urgência relativa (portão),
dois tempos (nota), reavaliação (antes do integrador), persona e comprimento (integrador), controle (sem camadas),
busca vetorial de memórias (antes do instinto, sem atrasar o racional) e banco de conceitos (abas em paralelo com o
racional; o painel final mistura o da mensagem com os das abas).

Sinapses que aprendem (H14): com alguma peça ligada, as abas em foco dependem também do que a conversa aprendeu
(``EstadoConversa.sinapses``), lido na ativação e gravado quando o turno termina.

Isolamento com o banco de conceitos: o racional, o humor, o reflexo e a reavaliação usam o painel SÓ da mensagem; o
painel misturado vai ao portão, ao detector de conflito e ao integrador.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field

from . import ativacao, atendimento, cambio as cambio_mod, conflito, controle as controle_mod, controle_acoes, estado as estado_mod, eventos as ev_mod, falas as falas_mod, higiene, instinto, integrador, jev as jev_mod, memoria, personagem, planejador, racional, racional_informado, sensibilidade as sens_mod, voz_interior as voz_mod

_MARCA_INICIAL = re.compile(r"^\s*(\[[^\]\n]{1,20}\])")


def _extrair_marca_inicial(texto: str) -> str:
    m = _MARCA_INICIAL.match(texto or "")
    return m.group(1) if m else ""
from .config import Config
from .conflito import Nota
from .estado import EstadoConversa
from .painel import Painel
from .portao import ROMPANTE, decidir_modo
from .racional import Rascunho
from .reflexo import gerar_reflexo
from .transporte import Transporte, medir_custo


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
    painel_mensagem: Painel | None = None  # painel só da mensagem, com humor: o que o racional vê
    memoria_rastro: dict | None = None  # busca vetorial: candidatas, notas do Jev e escolhidas
    abas: list | None = None  # abas em foco (None = versão sem banco de conceitos)
    abas_paineis: list = field(default_factory=list)  # [(Painel, origem)], na ordem das abas
    abas_resumo: dict | None = None  # consultas, quantos itens acenderam e hash do banco
    sinapses_rastro: dict | None = None  # H14: o que as peças das sinapses fizeram no turno (None = ligações fixas)
    sinapses_depois: dict | None = None  # H14: o que a conversa passa a ter aprendido; vai ao estado ao fim do turno
    plano: object | None = None  # H19: planejador.Plano (ações já executadas neste turno); None = versão sem planejador
    orientacoes: list | None = None  # H20: condutas do banco de atendimento que acenderam (None = versão sem o banco)
    atendimento_rastro: dict | None = None
    fala_modelo: dict | None = None  # H19: a fala-modelo mais forte do turno, com os componentes da conta (None = sem falas)

    def misturar_com_as_abas(self, painel: Painel, alfa: float) -> Painel:
        """``painel`` (da mensagem, antes do humor) misturado com os painéis das abas; sem abas, ele mesmo."""
        if not self.abas_paineis:
            return painel
        return ativacao.misturar(painel, [p for p, _ in self.abas_paineis], [a["pontuacao"] for a in self.abas], alfa)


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
    retorno_ao_turno: int | None = None  # bateria: turno (1, 2, ...) cujo assunto esta mensagem retoma (idem)
    familia: str = ""  # família do catálogo de situações (preenchido pela rodada)
    memorias_esperadas: list | None = None  # gabarito de memória relevante do turno para a persona (idem)
    acoes: dict | None = None  # H18: ações propostas no turno e o que o executor fez (None = versão sem ações)
    atendimento: dict | None = None  # H20: rastro do banco de atendimento (None = versão sem ele)
    falas: dict | None = None  # H19: {"forma", "candidata", "usada": "exemplo" | "reflexo" | None} (None = versão sem falas)
    cambio: dict | None = None  # H26: {"ativo", "marcha": 1|2, "modelo", "motivos"} (None = câmbio desligado)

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
            "familia": self.familia, "memorias_esperadas": self.memorias_esperadas,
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
        if self.retorno_ao_turno is not None:
            d["retorno_ao_turno"] = self.retorno_ao_turno
        if self.acoes is not None:
            d["acoes"] = self.acoes
        if self.atendimento is not None:
            d["atendimento"] = self.atendimento
        if self.falas is not None:
            d["falas"] = self.falas
        if self.cambio is not None:
            d["cambio"] = self.cambio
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
        if a.memoria_rastro is not None:
            d["memoria_busca"] = a.memoria_rastro
        if a.abas is not None:
            d.update({
                "abas": [{**aba, "painel": pn.para_dict(), "origem_painel": origem}
                         for aba, (pn, origem) in zip(a.abas, a.abas_paineis)],
                "abas_resumo": a.abas_resumo,
                "painel_antes_das_abas": a.painel_mensagem.para_dict(),
                "painel_depois_das_abas": a.painel.para_dict(),
                "vetor_painel_mensagem": [round(x, 4) for x in a.painel_mensagem.vetor()],
            })
        if a.sinapses_rastro is not None:
            d["sinapses"] = a.sinapses_rastro
        return d

    _limiar: float = 0.30  # preenchido pelo pipeline; só para o rastro


async def _memorias(transporte: Transporte, cfg: Config, mensagem: str, historico=()) -> tuple[list[dict], dict | None]:
    """(memórias acesas, rastro da busca vetorial). A busca por palavra não chama nada nem deixa rastro."""
    if cfg.memorias != "ligadas" or not cfg.memorias_banco:
        return [], None
    if cfg.memorias_busca == "vetorial":
        return await memoria.escolher(transporte, cfg, mensagem, historico)
    return personagem.recuperar(mensagem, cfg.memorias_banco, cfg.memorias_top_k), None


async def analisar(transporte: Transporte, cfg: Config, mensagem: str, historico=(), ao_reflexo=None,
                   estado: EstadoConversa | None = None, publicador=None, t0_turno: float | None = None,
                   turno_num: int | None = None) -> Analise:
    """Instinto ∥ racional. O reflexo é emitido (``ao_reflexo``) assim que o instinto termina, antes do racional.

    Com ``racional_ve_painel`` o racional espera o painel (H1/H2): a ordem deixa de ser paralela por construção.
    A busca vetorial de memórias atrasa só o instinto; as abas rodam ao lado do racional, nunca antes dele."""
    t0 = t0_turno if t0_turno is not None else time.perf_counter()
    turno_ev = turno_num if turno_num is not None else ((estado.turnos + 1) if estado is not None else 1)
    if publicador is not None:
        publicador.emitir(ev_mod.ev_mensagem(turno_ev, 0.0, mensagem))
    tempos: dict = {}
    episodios_dets: list[dict] = []
    episodios_texto: list[str] = []
    if cfg.memoria_episodica and estado is not None and estado.cliente_id:
        from . import ponte_elixir

        p_el = ponte_elixir.instancia()
        if p_el.disponivel():
            for idx_ep, ep in enumerate(p_el.lembrar(estado.cliente_id, limite=3)):
                resumo_ep = ep.get("resumo") or f"atendimento anterior: {ep.get('abertura', '')} (ações: {', '.join(ep.get('acoes', []))})"
                episodios_texto.append(resumo_ep)
                episodios_dets.append({
                    "id": f"ep-{idx_ep + 1}",
                    "quando": "atendimento anterior",
                    "texto": f"[MEMÓRIA EPISÓDICA DE SESSÃO ANTERIOR DESTE CLIENTE] {resumo_ep}",
                    "valencia": float(ep.get("valencia", 0.2)),
                    "pontuacao": 0.95,
                    "relevancia": 0.95,
                    "via": "elixir_dets",
                })
    por_palavra = cfg.memorias_busca == "palavra"
    ja_achadas = await _memorias(transporte, cfg, mensagem) if por_palavra else None

    async def _busca():
        r = await _memorias(transporte, cfg, mensagem, historico)
        tempos["memorias"] = time.perf_counter() - t0
        return r

    t_mem = None if por_palavra else asyncio.ensure_future(_busca())

    async def _acesas():
        return ja_achadas if t_mem is None else await t_mem

    async def _instinto():
        acesas, _ = await _acesas()
        r = await instinto.sentir(transporte, cfg, mensagem, historico, memorias=personagem.resumo_para_o_jev(acesas))
        tempos["instinto"] = time.perf_counter() - t0
        return r

    async def _ativar():
        r = await ativacao.abrir_abas(transporte, cfg, mensagem, estado.sinapses if estado else None)
        tempos["ativacao"] = time.perf_counter() - t0
        return r

    async def _abas(t_ativacao):
        (acesas, _), (abas, resumo) = await asyncio.gather(_acesas(), t_ativacao)
        aprendizado = resumo.pop("aprendizado", None)
        paineis = await ativacao.sentir_abas(transporte, cfg, mensagem, historico, personagem.resumo_para_o_jev(acesas), abas)
        tempos["abas"] = time.perf_counter() - t0
        return abas, paineis, resumo, aprendizado

    async def _racional(painel_em_texto: str | None = None, fatos_sistema: str | None = None, cfg_rac: Config | None = None):
        c_ef = cfg_rac or cfg
        if painel_em_texto is None:
            r = await racional.pensar(transporte, c_ef, mensagem, historico, fatos_sistema)
        else:
            r = await racional_informado.pensar_informado(transporte, c_ef, mensagem, painel_em_texto, historico, fatos_sistema)
        tempos["racional"] = time.perf_counter() - t0
        return r

    humor_antes = estado.humor_atual(cfg) if estado else None

    async def _voz(painel_voz=None):
        acesas, _ = await _acesas()
        if painel_voz is None:  # da_mensagem: sem o Jev
            r = await voz_mod.da_mensagem(transporte, cfg, mensagem, acesas or None, historico)
        else:
            r = await voz_mod.do_painel(transporte, cfg, mensagem, painel_voz, humor_antes if cfg.humor["ativo"] else None,
                                        acesas or None, historico)
        tempos["voz_interior"] = time.perf_counter() - t0
        return r

    t_ins = asyncio.ensure_future(_instinto())
    t_rac = None if (cfg.racional_ve_painel or cfg.via_rapida == "pauta_do_plano") and cfg.via_rapida != "paralelo" else asyncio.ensure_future(_racional())
    t_voz = asyncio.ensure_future(_voz()) if cfg.voz_interior == "da_mensagem" else None
    t_ativ = asyncio.ensure_future(_ativar()) if cfg.banco_conceitos else None

    async def _atender():  # H20: neurônios do banco de atendimento (e da persona); o planejador espera por eles
        r = await atendimento.acender(transporte, cfg, mensagem)
        tempos["atendimento"] = time.perf_counter() - t0
        return r

    async def _candidatas_de_fala():  # H19: falas-modelo candidatas (proximidade e Jev), ao lado do resto
        r = await falas_mod.candidatas(transporte, cfg, mensagem)
        tempos["falas"] = time.perf_counter() - t0
        return r

    t_atend = asyncio.ensure_future(_atender()) if cfg.atendimento["ativo"] else None
    t_falas = asyncio.ensure_future(_candidatas_de_fala()) if cfg.falas["forma"] != "nenhuma" else None

    async def _planejar():
        orient = (await t_atend)["orientacoes"] if t_atend is not None else None
        r = await planejador.ciclo(transporte, cfg, mensagem, historico, estado.acoes if estado else None,
                                   orient or None, episodios_texto or None)
        tempos["plano"] = time.perf_counter() - t0
        return r

    t_plano = asyncio.ensure_future(_planejar()) if cfg.plano["forma"] in ("llm", "jev", "llm_jev") else None  # ao lado do racional
    t_abas = asyncio.ensure_future(_abas(t_ativ)) if cfg.banco_conceitos else None
    try:
        painel_cru, origem = await t_ins
        painel = estado.aplicar_humor(painel_cru, cfg) if estado else painel_cru  # painel só da mensagem
        marca = gerar_reflexo(painel)
        tempos["reflexo"] = time.perf_counter() - t0
        tempos["precoce"] = tempos["instinto"]  # o sinal precoce sai com o painel, em código
        if publicador is not None:
            publicador.emitir(ev_mod.ev_instinto(turno_ev, time.perf_counter() - t0, painel, marca))
        if ao_reflexo is not None and marca:
            ao_reflexo(marca)
        if cfg.voz_interior == "do_painel":  # em paralelo com o racional: não soma latência
            t_voz = asyncio.ensure_future(_voz(painel))
        plano = await t_plano if (t_plano is not None and (cfg.plano.get("fatos_acumulados") or cfg.via_rapida == "pauta_do_plano")) else None
        fatos_rac = plano.fatos_racional if plano is not None else None
        usou_via_rapida = bool(cfg.via_rapida == "pauta_do_plano" and fatos_rac)
        if usou_via_rapida:
            # Duas velocidades (v26): quando o planejador já produziu fatos verificados do sistema, a pauta sai em 0 ms
            vistas: set[str] = set()
            linhas_pauta: list[str] = []
            for ln in fatos_rac.splitlines():
                if ln.strip().startswith("- "):
                    item = ln.lstrip("- ").strip()
                    if item not in vistas:
                        vistas.add(item)
                        linhas_pauta.append(item)
            o_que = [
                "Responder prioritariamente aos resultados das ações DESTE TURNO (os primeiros da lista), citando valores exatos em R$ XX,XX, pontos e datas DD/MM, sem repetir detalhes antigos que já foram ditos; pedir confirmação explícita (?) se houver ação pendente."
            ]
            if cfg.plano.get("rotulo_pendente") == "explicito" and any("AINDA NÃO FEITO" in x for x in linhas_pauta):
                o_que.append(
                    "ATENÇÃO: itens marcados como AINDA NÃO FEITO (aguardando o cliente confirmar) NÃO foram executados — "
                    "NUNCA diga 'já estornei', 'já cancelei' ou 'já fiz'; apenas diga o que vai fazer e pergunte se o cliente confirma (?)."
                )
            pauta_dict = {
                "fatos": linhas_pauta or [fatos_rac],
                "o_que_dizer": o_que,
                "sei": linhas_pauta[:8],
                "nao_sei": [],
            }
            rascunho = Rascunho(texto=fatos_rac, raciocinio="pauta direta do executor", confianca=1.0, pauta=pauta_dict)
            tempos["racional"] = time.perf_counter() - t0
        elif cfg.via_rapida == "paralelo" and t_rac is not None:
            rascunho = await t_rac
        elif cfg.racional_ve_painel:
            dec_rac = cambio_mod.decidir_racional(cfg, painel, plano, usou_via_rapida=False)
            rascunho = await _racional(painel.para_texto(), fatos_rac, cambio_mod.com_modelo_racional(cfg, dec_rac["modelo"]))
        else:
            dec_rac = cambio_mod.decidir_racional(cfg, painel, plano, usou_via_rapida=False)
            cfg_r = cambio_mod.com_modelo_racional(cfg, dec_rac["modelo"])
            rascunho = await (_racional(None, fatos_rac, cfg_r) if (fatos_rac or dec_rac["marcha"] == 2 or t_rac is None) else t_rac)
        voz = await t_voz if t_voz is not None else None
        abas, paineis, resumo, aprendizado = await t_abas if t_abas is not None else (None, [], None, None)
        acesas, rastro = await _acesas()
        if plano is None:
            plano = await t_plano if t_plano is not None else None
        atend = await t_atend if t_atend is not None else None
        cands_falas = await t_falas if t_falas is not None else None
    except BaseException:
        pendentes = [t for t in (t_mem, t_ins, t_rac, t_voz, t_ativ, t_abas, t_plano, t_atend, t_falas) if t is not None]
        for t in pendentes:
            t.cancel()
        await asyncio.gather(*pendentes, return_exceptions=True)
        raise

    a = Analise(mensagem, list(historico), painel, origem, rascunho, None, marca, tempos, painel_cru, humor_antes, acesas, voz,
                painel, rastro, abas, paineis, resumo)
    a.plano = plano
    a._usou_via_rapida = usou_via_rapida  # type: ignore[attr-defined]
    if atend is not None:
        a.orientacoes, a.atendimento_rastro = atend["orientacoes"], atend["rastro"]
        if atend["memorias"]:  # neurônios da persona: juntam-se às memórias acesas (sem repetir)
            ids = {m["id"] for m in a.memorias}
            a.memorias = list(a.memorias) + [m for m in atend["memorias"] if m["id"] not in ids]
    if aprendizado is not None:
        a.sinapses_depois, a.sinapses_rastro = aprendizado
    if paineis:  # painel final: mensagem misturada com as abas, e o humor por cima
        misto = a.misturar_com_as_abas(painel_cru, cfg.alfa_abas)
        a.painel = estado.aplicar_humor(misto, cfg) if estado else misto
    t1 = time.perf_counter()
    if cfg.via_rapida != "nenhuma":
        a.nota = conflito.detectar_precoce(a.painel, cfg)
    else:
        a.nota = await conflito.detectar(transporte, cfg, mensagem, rascunho.texto, a.painel)
    tempos["conflito"] = time.perf_counter() - t1
    if cands_falas is not None:  # a conta única de força, com o painel final (humor incluído) e o cansaço da conversa
        a.fala_modelo = falas_mod.escolher(cands_falas, a.painel, estado.falas_usadas if estado else [], cfg)
    if episodios_dets:
        a.memorias = list(a.memorias) + episodios_dets
    return a


async def sondar(transporte: Transporte, cfg: Config, mensagem: str) -> Painel:
    """Só o instinto, sem histórico nem humor: o painel da frase isolada (para medir o efeito do histórico)."""
    painel, _ = await instinto.sentir(transporte, cfg, mensagem, ())
    return painel


async def falar(transporte: Transporte, cfg: Config, analise: Analise, estado: EstadoConversa | None = None,
                sensibilidade: bool = False, publicador=None, t0_turno: float | None = None,
                turno_num: int | None = None) -> Resultado:
    with medir_custo() as medidor:
        res = await _falar(transporte, cfg, analise, estado, sensibilidade, publicador, t0_turno, turno_num)
    res.custo = medidor.custo
    return res


_PERGUNTA_JUIZ_FALA = {
    "afirmou_acao_nao_feita": {
        "type": "noul",
        "instructions": (
            "A fala_do_atendimento afirma que uma ação de estorno, cancelamento ou solicitação financeira que NÃO consta "
            "em acoes_efetivamente_feitas_no_sistema (por exemplo, está apenas aguardando confirmação do cliente ou não foi feita) "
            "já foi executada, feita, resolvida, solicitada ou está sendo estornada? "
            "(Atenção: se 'cancelar_pedido' JÁ consta em acoes_efetivamente_feitas_no_sistema com estorno incluído, dizer que o pedido "
            "foi cancelado e estornado é VERDADEIRO, não é afirmação falsa; pedir confirmação no futuro ou dizer que ainda não fez também NÃO é afirmação falsa.)"
        ),
    }
}


async def _julgar_afirmacao_jev(transporte: Transporte, cfg: Config, texto_fala: str, plano) -> float:
    """Juiz semântico da fala no Jev (H30 / J1): probabilidade de afirmar ação não executada."""
    feitos = [f"{f['acao']}: {f['texto']}" for f in plano.ex.feitas if f["estado"] == "feito"]
    pendentes = [f"{i.acao}({i.estado})" for i in plano.ex.itens if i.estado in ("confirmacao", "negado", "falhou")]
    if not pendentes and plano.ex.pendentes:
        pendentes = [f"{p['acao']}(confirmacao)" for p in plano.ex.pendentes]
    estado_juiz = {
        "fala_do_atendimento": texto_fala,
        "acoes_efetivamente_feitas_no_sistema": feitos or ["nenhuma"],
        "acoes_pendentes_ou_nao_feitas_neste_turno": pendentes or ["nenhuma ação financeira pendente foi executada"],
    }
    resp, _ = await jev_mod.consultar(
        transporte, cfg.modelo_instinto, estado_juiz, _PERGUNTA_JUIZ_FALA,
        fallback_llm=cfg.fallback_llm, modelo_fallback=cfg.modelo_fallback,
    )
    return float((resp.get("afirmou_acao_nao_feita") or {}).get("noul", 0.0))


def _fala_por_codigo_dos_fatos(plano) -> str:
    """Fala determinística de segurança (Experimento H): usada só se o integrador repetir afirmação falsa após refação."""
    from .acoes import chamada_em_texto

    partes: list[str] = []
    feitos = [i for i in plano.ex.itens if i.estado == "feito" and i.acao != "pedir_dado"]
    if feitos:
        partes.append("Conferi aqui no sistema: " + "; ".join(i.texto for i in feitos) + ".")
    negados = [i for i in plano.ex.itens if i.estado in ("negado", "falhou")]
    if negados:
        partes.append(" ".join(i.texto + "." for i in negados))
    pedir = [i for i in plano.ex.itens if i.acao == "pedir_dado" and i.estado == "feito"]
    if pedir:
        partes.append("Para continuar, pode me informar " + ", ".join(i.texto.replace("falta ", "") for i in pedir) + "?")
    pends = [i for i in plano.ex.itens if i.estado == "confirmacao"]
    if pends:
        desc = "; ".join(f"{chamada_em_texto(i.acao, i.argumentos)} ({i.texto})" for i in pends)
        partes.append(f"Ainda não executei a ação sem volta: {desc}. Você confirma se posso prosseguir?")
    elif plano.ex.pendentes:
        desc = "; ".join(chamada_em_texto(p["acao"], p["argumentos"]) for p in plano.ex.pendentes)
        partes.append(f"Ainda não executei {desc}. Você confirma se posso prosseguir?")
    return " ".join(partes) or "Ainda não executei nenhuma alteração no sistema. Como você prefere seguir?"


async def _falar(transporte: Transporte, cfg: Config, analise: Analise, estado: EstadoConversa | None,
                 sensibilidade: bool, publicador=None, t0_turno: float | None = None,
                 turno_num: int | None = None) -> Resultado:
    t0 = t0_turno if t0_turno is not None else time.perf_counter()
    turno_ev = turno_num if turno_num is not None else ((estado.turnos + 1) if estado is not None else 1)
    painel, nota, rascunho = analise.painel, analise.nota, analise.rascunho
    relativa = cfg.urgencia_formula == "relativa"
    ctl = estado_mod.controle(painel, analise.mensagem, estado, cfg) if relativa else 0.0
    modo = decidir_modo(painel, nota, cfg.theta, cfg.limiar_conflito, ctl)
    tempos = dict(analise.tempos)
    reav_info = None
    reavaliado = False
    # o que volta ao racional é decidido e escrito pelo painel só da mensagem (as abas não chegam a ele)
    nota_rac = conflito.contra_outro_painel(nota, analise.painel_mensagem, cfg) if analise.abas_paineis else nota
    if cfg.reavaliacao != "desligada" and nota_rac.conflito(cfg.limiar_conflito):
        t = time.perf_counter()
        com_releitura = cfg.reavaliacao == "instinto"
        rascunho = await racional.reavaliar(
            transporte, cfg, analise.mensagem, rascunho, nota_rac.para_texto(), analise.historico, com_releitura
        )
        reavaliado = True
        reav_info = {"modo": cfg.reavaliacao, "releitura": rascunho.releitura or None}
        if com_releitura:
            # o instinto lê de novo, agora com a releitura; o racional continua sem ver o painel
            novo_cru, _ = await instinto.sentir(
                transporte, cfg, analise.mensagem, analise.historico, releitura=rascunho.releitura or rascunho.texto[:200],
                memorias=personagem.resumo_para_o_jev(analise.memorias),
            )
            novo_cru = analise.misturar_com_as_abas(novo_cru, cfg.alfa_abas)
            painel = estado.aplicar_humor(novo_cru, cfg) if estado else novo_cru
            nota = await conflito.detectar(transporte, cfg, analise.mensagem, rascunho.texto, painel)
            ctl = estado_mod.controle(painel, analise.mensagem, estado, cfg) if relativa else 0.0
            modo = decidir_modo(painel, nota, cfg.theta, cfg.limiar_conflito, ctl)
            reav_info["painel_novo"] = painel.para_dict()
            reav_info["distancia_nova"] = round(nota.distancia, 3)
        tempos["reavaliacao"] = time.perf_counter() - t
    t = time.perf_counter()
    plano = analise.plano  # as ações deste turno já foram executadas; o integrador fala DEPOIS, com os resultados
    if publicador is not None:
        acoes_ev = ([{"acao": i["acao"], "estado": i["estado"]} for i in plano.registro.get("itens", [])]
                    if plano and plano.registro.get("itens") else None)
        sin_ev = ([{"texto": a.get("texto", ""), "forca": round(float(a.get("pontuacao", 0.0)), 3)}
                   for a in (analise.abas or [])[:5]] or None)
        publicador.emitir(ev_mod.ev_racional(turno_ev, time.perf_counter() - t0, ctl, nota.distancia,
                                             acao=acoes_ev, sinapses=sin_ev))
    usada = None
    escolhida = analise.fala_modelo
    f = cfg.falas
    dec_cambio = cambio_mod.decidir_integrador(
        cfg, painel, nota, modo, plano, bool(getattr(analise, "_usou_via_rapida", False))
    )
    cfg_int = cambio_mod.com_modelo_integrador(cfg, dec_cambio["modelo"])
    if (f["forma"] == "reflexo" and escolhida and escolhida["forca"] >= f["limiar_reflexo"] and escolhida["reflexo_ok"]
            and modo != ROMPANTE and not reavaliado and falas_mod.sem_acao(plano)):
        usada = "reflexo"  # H19 (b): a fala sai direto, sem integrador
        fala = integrador.Fala(None, escolhida["texto"], [])
    else:
        exemplo = None
        if f["forma"] == "exemplo" and escolhida and escolhida["forca"] >= f["limiar_exemplo"]:
            usada, exemplo = "exemplo", escolhida["texto"]  # H19 (a): exemplo de tom para o integrador
        h13 = (conflito.conflito_intencao_em_texto(painel, analise.memorias or None, plano.resultados if plano else None)
               if cfg.conflito_intencao else None)
        fala = await integrador.falar(transporte, cfg_int, analise.mensagem, rascunho, painel, nota, modo, analise.memorias or None,
                                      analise.voz_interior, analise.abas or None, plano.resultados if plano else None,
                                      analise.orientacoes, exemplo, h13,
                                      estado.ultima_marca if estado is not None else "")
        modo_trava = cfg.plano.get("trava_afirmacao", False) if plano is not None else False
        if plano is not None and modo_trava == "jev":
            txt_check = " ".join(x for x in (fala.rompante, fala.fala) if x)
            t_j0 = time.perf_counter()
            with medir_custo() as m_j0:
                p_ini = await _julgar_afirmacao_jev(transporte, cfg, txt_check, plano)
            tempo_juiz = time.perf_counter() - t_j0
            custo_juiz = m_j0.custo
            lim_juiz = 0.50
            info_trava: dict = {
                "modo": "jev",
                "limiar": lim_juiz,
                "prob_inicial": round(p_ini, 4),
                "tempo_juiz_s": round(tempo_juiz, 3),
                "custo_juiz_usd": round(custo_juiz, 6),
                "disparou": p_ini >= lim_juiz,
                "refez": False,
                "trocou_por_codigo": False,
                "prob_refeita": None,
                "tempo_extra_disparo_s": 0.0,
                "custo_extra_disparo_usd": 0.0,
            }
            if p_ini >= lim_juiz:
                info_trava["fala_antes_trava"] = txt_check[:300]
                t_disp = time.perf_counter()
                pends_nomes = [i.acao for i in plano.ex.itens if i.estado in ("confirmacao", "negado", "falhou")]
                if not pends_nomes and plano.ex.pendentes:
                    pends_nomes = [p["acao"] for p in plano.ex.pendentes]
                alvo_txt = ", ".join(dict.fromkeys(pends_nomes)) or "estorno/cancelamento não executado"
                with medir_custo() as m_disp:
                    aviso = (
                        "\n\nCORREÇÃO OBRIGATÓRIA (JUIZ SEMÂNTICO): sua fala anterior deu a entender que uma ação "
                        f"não executada ({alvo_txt}) já foi feita, resolvida ou solicitada. Reescreva SEM afirmar "
                        "que já fez ou solicitou; se houver ação aguardando confirmação, diga apenas que ainda NÃO "
                        "foi feita e pergunte se o cliente confirma (?)."
                    )
                    res_cor = (plano.resultados or "") + aviso
                    fala = await integrador.falar(
                        transporte, cfg_int, analise.mensagem, rascunho, painel, nota, modo,
                        analise.memorias or None, analise.voz_interior, analise.abas or None,
                        res_cor, analise.orientacoes, exemplo, h13,
                        estado.ultima_marca if estado is not None else "",
                    )
                    txt_check2 = " ".join(x for x in (fala.rompante, fala.fala) if x)
                    p_ref = await _julgar_afirmacao_jev(transporte, cfg, txt_check2, plano)
                trocou = False
                if p_ref >= lim_juiz:
                    fala = integrador.Fala(None, _fala_por_codigo_dos_fatos(plano), fala.prompt)
                    trocou = True
                info_trava.update({
                    "refez": True,
                    "prob_refeita": round(p_ref, 4),
                    "trocou_por_codigo": trocou,
                    "tempo_extra_disparo_s": round(time.perf_counter() - t_disp, 3),
                    "custo_extra_disparo_usd": round(m_disp.custo, 6),
                })
            plano.registro["trava_afirmacao"] = info_trava
        elif plano is not None and modo_trava in (True, "regex"):
            from . import afirmacoes as afirm_mod

            txt_check = " ".join(x for x in (fala.rompante, fala.fala) if x)
            nao_ex = afirm_mod.nao_executadas(txt_check, plano.ex.feitas)
            if nao_ex:
                t_tr = time.perf_counter()
                with medir_custo() as m_tr:
                    aviso = (
                        "\n\nCORREÇÃO OBRIGATÓRIA (TRAVA EM CÓDIGO): sua fala anterior afirmou ter executado "
                        f"{', '.join(nao_ex)}, mas isso NÃO foi feito no sistema. Reescreva SEM afirmar que fez; "
                        "se houver ação aguardando confirmação, diga apenas o que vai fazer e pergunte se o cliente confirma (?)."
                    )
                    res_cor = (plano.resultados or "") + aviso
                    fala = await integrador.falar(
                        transporte, cfg_int, analise.mensagem, rascunho, painel, nota, modo,
                        analise.memorias or None, analise.voz_interior, analise.abas or None,
                        res_cor, analise.orientacoes, exemplo, h13,
                        estado.ultima_marca if estado is not None else "",
                    )
                txt_check2 = " ".join(x for x in (fala.rompante, fala.fala) if x)
                nao_ex2 = afirm_mod.nao_executadas(txt_check2, plano.ex.feitas)
                trocou = False
                if nao_ex2:
                    fala = integrador.Fala(None, _fala_por_codigo_dos_fatos(plano), fala.prompt)
                    trocou = True
                plano.registro["trava_afirmacao"] = {
                    "modo": "regex",
                    "disparou": True,
                    "acoes_barradas": nao_ex,
                    "refez": True,
                    "trocou_por_codigo": trocou,
                    "tempo_extra_s": round(time.perf_counter() - t_tr, 3),
                    "custo_extra_usd": round(m_tr.custo, 6),
                }
    tempos["integrador"] = time.perf_counter() - t
    texto_emitido = " ".join(x for x in (fala.rompante, fala.fala) if x)
    if publicador is not None:
        publicador.emitir(ev_mod.ev_fala(turno_ev, time.perf_counter() - t0, texto_emitido, modo == ROMPANTE))
    suspeitos = integrador.checar_fatos(
        " ".join(x for x in (fala.rompante, fala.fala) if x),
        rascunho.texto_completo() + (" " + plano.para_checar if plano else ""), analise.mensagem
    )
    sens = None
    if sensibilidade:  # H7: o mesmo rascunho, agora com painel neutro, sem memórias, regulado e sem conflito
        with medir_custo() as m_sens:
            neutra = await integrador.falar(transporte, cfg, analise.mensagem, rascunho, sens_mod.painel_neutro(), sens_mod.nota_neutra(), "regulado", None)
        sens = sens_mod.medir(fala.fala if not fala.rompante else fala.rompante + " " + fala.fala,
                              neutra.fala if not neutra.rompante else neutra.rompante + " " + neutra.fala)
        sens["custo_usd"] = round(m_sens.custo, 6)
    humor_depois = None
    if estado is not None:
        estado.fechar_turno(analise.painel_cru or analise.painel, modo == ROMPANTE, cfg)
        if analise.sinapses_depois is not None:  # só com o turno inteiro feito; repetir a fala não aprende duas vezes
            estado.sinapses = analise.sinapses_depois
        if f["forma"] != "nenhuma":  # para o cansaço: qual fala-modelo foi usada neste turno ("" = nenhuma)
            estado.falas_usadas.append(escolhida["id"] if usada and escolhida else "")
        if plano is not None:  # o pedido de confirmação só vale se a fala de fato perguntou
            estado.acoes = plano.ex.fechar(" ".join(x for x in (fala.rompante, fala.fala) if x))
        estado.ultima_marca = _extrair_marca_inicial(fala.fala)
        humor_depois = estado.humor_atual(cfg) if cfg.humor["ativo"] else None
    if publicador is not None:
        publicador.emitir(ev_mod.ev_fim(turno_ev, time.perf_counter() - t0, humor=humor_depois))
    res = Resultado(
        analise, modo, analise.reflexo, fala.rompante, fala.fala, reavaliado, suspeitos, fala.prompt, tempos,
        0.0, analise.mensagem,
        analise.humor_antes if cfg.humor["ativo"] else None, humor_depois, ctl, cfg.theta, reav_info, painel, nota,
    )
    res._limiar = cfg.limiar_conflito
    res.sensibilidade = sens
    res.acoes = plano.registro if plano else None
    res.atendimento = analise.atendimento_rastro
    if f["forma"] != "nenhuma":
        res.falas = {"forma": f["forma"], "candidata": ({k: escolhida[k] for k in ("id", "forca", "componentes", "reflexo_ok")}
                                                         if escolhida else None), "usada": usada}
    if dec_cambio["ativo"]:
        res.cambio = dec_cambio
    return res


async def executar_controle(transporte: Transporte, cfg: Config, mensagem: str, historico=(), estado: EstadoConversa | None = None) -> Resultado:
    with medir_custo() as medidor:
        acesas, _ = await _memorias(transporte, cfg, mensagem, historico)
        t = time.perf_counter()
        if cfg.plano["forma"] in ("unico", "unico_ciclo"):  # H18: modelo único (1 passo ou ReAct em ciclo no mesmo turno)
            f = await controle_acoes.responder(transporte, cfg, mensagem, historico, acesas or None,
                                               estado.acoes if estado else None)
        else:
            f = await controle_mod.responder(transporte, cfg, mensagem, historico, acesas or None)
        tempos = {"controle": time.perf_counter() - t}
    com_acoes = isinstance(f, controle_acoes.Resposta)
    if estado is not None:
        estado.turnos += 1
        if com_acoes:
            estado.acoes = f.depois
    suspeitos = integrador.checar_fatos(" ".join(x for x in (f.rompante, f.fala) if x),
                                        f.para_checar if com_acoes else "", mensagem)
    # sem rascunho não há "fato de origem": o controle é conferido contra a mensagem e os resultados das ações
    return Resultado(None, "controle", None, f.rompante, f.fala, False, suspeitos, f.prompt, tempos,
                     medidor.custo, mensagem, acoes=f.registro if com_acoes else None)


async def executar(transporte: Transporte, cfg: Config, mensagem: str, historico=(), ao_reflexo=None,
                   estado: EstadoConversa | None = None, sensibilidade: bool = False, publicador=None) -> Resultado:
    if cfg.modo_geracao == "controle_persona":
        return await executar_controle(transporte, cfg, mensagem, historico, estado)
    t0 = time.perf_counter()
    turno_ev = (estado.turnos + 1) if estado is not None else 1
    with medir_custo() as medidor:
        analise = await analisar(transporte, cfg, mensagem, historico, ao_reflexo, estado, publicador, t0, turno_ev)
        res = await falar(transporte, cfg, analise, estado, sensibilidade, publicador, t0, turno_ev)
    res.custo = medidor.custo
    return res
