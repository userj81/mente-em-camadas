"""Estado que atravessa os turnos de uma conversa, mantido em código (o Jev usa mal o histórico).

Três usos, todos opcionais por versão:
- sinapses que aprendem (H14): pesos reforçados e ativação carregada, calculados em ``sinapses.py``;
- humor persistente: ``estado_t = base + inércia·(estado_{t−1} − base) + impacto`` (estudo, classe 2);
- controle disponível: cai com carga, excitação e rompantes recentes (fórmula relativa de urgência).
O humor entra no painel ANTES do reflexo e do portão, mas nunca no que o racional ou o detector veem.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

from .config import Config
from .painel import Painel


def _limitar(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


@dataclass
class EstadoConversa:
    turnos: int = 0
    humor_valencia: float | None = None  # None = ainda não inicializado (vale a base da versão)
    humor_excitacao: float | None = None
    rompantes: list[int] = field(default_factory=list)  # índices (1, 2, ...) dos turnos que tiveram rompante
    # H14: o que a conversa aprendeu, {"pesos": {"a|b": w}, "ativacao": {"a": resto}} (sinapses.py); vazio sem ela
    sinapses: dict = field(default_factory=dict)
    # H18: o mundo simulado, o que espera confirmação e o que já foi feito (executor.py); vazio sem ações
    acoes: dict = field(default_factory=dict)
    # H19: a fala-modelo usada em cada turno ("" = nenhuma), para o cansaço (falas.py); vazio sem neurônios de fala
    falas_usadas: list = field(default_factory=list)
    # H25: identificador opcional do cliente para memória episódica cross-sessão (Elixir :dets)
    cliente_id: str = ""
    # Última marca de tom usada no início da fala (ex.: "[suspira]"), para evitar repetição em turnos seguidos
    ultima_marca: str = ""

    def para_dict(self) -> dict:
        d = {"turnos": self.turnos, "humor_valencia": self.humor_valencia,
             "humor_excitacao": self.humor_excitacao, "rompantes": list(self.rompantes)}
        if self.sinapses:
            d["sinapses"] = copy.deepcopy(self.sinapses)
        if self.acoes:
            d["acoes"] = copy.deepcopy(self.acoes)
        if self.falas_usadas:
            d["falas_usadas"] = list(self.falas_usadas)
        if self.cliente_id:
            d["cliente_id"] = self.cliente_id
        if self.ultima_marca:
            d["ultima_marca"] = self.ultima_marca
        return d

    @classmethod
    def de_dict(cls, d: dict | None) -> "EstadoConversa":
        d = d or {}
        return cls(int(d.get("turnos", 0)), d.get("humor_valencia"), d.get("humor_excitacao"), list(d.get("rompantes", [])),
                   copy.deepcopy(d.get("sinapses", {})), copy.deepcopy(d.get("acoes", {})), list(d.get("falas_usadas", [])),
                   str(d.get("cliente_id", "")), str(d.get("ultima_marca", "")))

    # --- humor ---
    def humor_atual(self, cfg: Config) -> tuple[float, float]:
        h = cfg.humor
        return (
            h["base_valencia"] if self.humor_valencia is None else self.humor_valencia,
            h["base_excitacao"] if self.humor_excitacao is None else self.humor_excitacao,
        )

    def aplicar_humor(self, painel: Painel, cfg: Config) -> Painel:
        """Painel como o humor com que a pessoa chegou o tinge. Sem humor ativo, devolve o próprio painel."""
        h = cfg.humor
        if not h["ativo"]:
            return painel
        hv, he = self.humor_atual(cfg)
        dv, de = hv - h["base_valencia"], he - h["base_excitacao"]  # desvio do humor em relação ao repouso
        g = h["ganho"]
        neg = max(0.0, -dv) * g  # humor ruim: mais reativo a ameaça, raiva e provocação
        pos = max(0.0, dv) * g
        c = lambda x: min(1.0, max(0.0, x))  # noqa: E731
        return painel.com(
            valencia=min(5.0, max(1.0, painel.valencia + 2 * g * dv)),
            excitacao=min(5.0, max(1.0, painel.excitacao + 2 * g * de)),
            ameaca=c(painel.ameaca + 0.3 * neg),
            raiva=c(painel.raiva + 0.4 * neg),
            provocar=c(painel.provocar + 0.3 * neg),
            afeto=c(painel.afeto + 0.4 * pos - 0.2 * neg),
        )

    def fechar_turno(self, painel_cru: Painel, rompeu: bool, cfg: Config) -> None:
        """Atualiza o humor com o impacto da mensagem (painel antes do humor) e registra o rompante."""
        self.turnos += 1
        if rompeu:
            self.rompantes.append(self.turnos)
        h = cfg.humor
        if not h["ativo"]:
            return
        hv, he = self.humor_atual(cfg)
        impacto_v = h["escala_impacto"] * (painel_cru.valencia - 3) / 2
        impacto_e = h["escala_impacto"] * (painel_cru.excitacao - 3) / 2
        self.humor_valencia = _limitar(h["base_valencia"] + h["inercia"] * (hv - h["base_valencia"]) + impacto_v)
        self.humor_excitacao = _limitar(h["base_excitacao"] + h["inercia"] * (he - h["base_excitacao"]) + impacto_e)

    # --- controle ---
    def rompantes_recentes(self, cfg: Config) -> int:
        j = cfg.controle["janela_rompantes"]
        return sum(1 for t in self.rompantes if self.turnos - t < j)


def carga(mensagem: str, cfg: Config) -> float:
    """Proxy de carga cognitiva: tamanho da mensagem (0 a 1). Suposição declarada, calibrável por versão."""
    return min(1.0, len(mensagem.split()) / cfg.controle["palavras_carga_maxima"])


def controle(painel: Painel, mensagem: str, estado: EstadoConversa | None, cfg: Config) -> float:
    """Controle disponível (0 a 1): base − peso·excitação − peso·carga − peso·rompantes recentes."""
    c = cfg.controle
    recentes = estado.rompantes_recentes(cfg) if estado else 0
    exc = (painel.excitacao - 1) / 4
    return min(1.0, max(0.0, c["base"] - c["peso_excitacao"] * exc - c["peso_carga"] * carga(mensagem, cfg)
                        - c["peso_rompantes"] * recentes))
