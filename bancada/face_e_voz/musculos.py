"""Músculos da face como camada do meio (bancada face e voz).

Em vez de ir direto de unidades de ação (AU) para blendshapes de um rosto específico,
este módulo calcula a ativação por músculo anatômico (0 a 1), arbitra a disputa entre
via emocional e via voluntária pela controlabilidade de cada músculo (κ_m), aplica
inércia individual (τ_sobe, τ_desce) e só no final traduz para o rig alvo (ARKit 52,
AUs ou futuros rigs como MetaHuman).

As direções vêm de ``estudo.md``; as constantes de tempo e pesos são propostas da
bancada, a calibrar por medição. Sem dependências externas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import expressao as ex


@dataclass(frozen=True)
class Musculo:
    id: str
    au: str
    regiao: str       # superior | medio | inferior | pescoco | olho
    kappa: float      # controlabilidade voluntária (0 a 1)
    tau_sobe: float   # constante de tempo na contração (s)
    tau_desce: float  # constante de tempo no relaxamento (s)


# 18 músculos/grupos anatômicos correspondentes às 18 AUs de expressao.AUS.
# Testa/olho obedecem pouco à vontade (κ baixo) e soltam mais devagar; boca/mandíbula obedecem mais.
CATALOGO: tuple[Musculo, ...] = (
    Musculo("frontal_medial", "AU1", "superior", 0.30, 0.24, 0.68),
    Musculo("frontal_lateral", "AU2", "superior", 0.50, 0.22, 0.62),
    Musculo("corrugador", "AU4", "superior", 0.50, 0.24, 0.66),
    Musculo("levantador_palpebra", "AU5", "superior", 0.60, 0.16, 0.45),
    Musculo("orbicular_orbital", "AU6", "medio", 0.40, 0.28, 0.64),
    Musculo("orbicular_palpebral", "AU7", "medio", 0.60, 0.20, 0.52),
    Musculo("levantador_asa_nariz", "AU9", "medio", 0.60, 0.22, 0.55),
    Musculo("zigomatico_maior", "AU12", "inferior", 0.95, 0.26, 0.58),
    Musculo("bucinador", "AU14", "inferior", 0.80, 0.24, 0.56),
    Musculo("depressor_angulo", "AU15", "inferior", 0.30, 0.28, 0.70),
    Musculo("mentual", "AU17", "inferior", 0.60, 0.22, 0.54),
    Musculo("risorio", "AU20", "inferior", 0.40, 0.22, 0.55),
    Musculo("orbicular_boca_tenso", "AU23", "inferior", 0.40, 0.20, 0.55),
    Musculo("orbicular_boca_pressao", "AU24", "inferior", 0.80, 0.18, 0.48),
    Musculo("depressor_labio", "AU25", "inferior", 0.95, 0.16, 0.42),
    Musculo("masseter_relaxa", "AU26", "inferior", 0.95, 0.16, 0.42),
    Musculo("flexor_pescoco", "AU54", "pescoco", 0.90, 0.32, 0.72),
    Musculo("reto_inferior_olho", "AU64", "olho", 0.80, 0.12, 0.30),
)

POR_ID: dict[str, Musculo] = {m.id: m for m in CATALOGO}
AU_PARA_MUSCULO: dict[str, str] = {m.au: m.id for m in CATALOGO}

# Tradução músculo -> blendshapes ARKit (mesma base de ponte_3d, mas desacoplada da emoção)
MUSCULO_PARA_ARKIT: dict[str, dict[str, float]] = {
    "frontal_medial": {"browInnerUp": 1.0},
    "frontal_lateral": {"browOuterUpLeft": 1.0, "browOuterUpRight": 1.0},
    "corrugador": {"browDownLeft": 1.0, "browDownRight": 1.0},
    "levantador_palpebra": {"eyeWideLeft": 1.0, "eyeWideRight": 1.0},
    "orbicular_orbital": {"cheekSquintLeft": 1.0, "cheekSquintRight": 1.0},
    "orbicular_palpebral": {"eyeSquintLeft": 1.0, "eyeSquintRight": 1.0},
    "levantador_asa_nariz": {"noseSneerLeft": 1.0, "noseSneerRight": 1.0},
    "zigomatico_maior": {"mouthSmileLeft": 1.0, "mouthSmileRight": 1.0},
    "bucinador": {"mouthDimpleLeft": 1.0, "mouthDimpleRight": 1.0},
    "depressor_angulo": {"mouthFrownLeft": 1.0, "mouthFrownRight": 1.0},
    "mentual": {"mouthShrugLower": 1.0},
    "risorio": {"mouthStretchLeft": 1.0, "mouthStretchRight": 1.0},
    "orbicular_boca_tenso": {"mouthRollUpper": 0.5, "mouthRollLower": 0.5},
    "orbicular_boca_pressao": {"mouthPressLeft": 1.0, "mouthPressRight": 1.0},
    "depressor_labio": {"mouthLowerDownLeft": 0.3, "mouthLowerDownRight": 0.3, "jawOpen": 0.1},
    "masseter_relaxa": {"jawOpen": 0.6},
    "reto_inferior_olho": {"eyeLookDownLeft": 1.0, "eyeLookDownRight": 1.0},
}

CABECA_GRAUS_FLEXOR = 15.0


def repouso() -> dict[str, float]:
    return {m.id: 0.0 for m in CATALOGO}


def de_aus(aus: dict[str, float]) -> dict[str, float]:
    """Converte um dicionário de AUs (0..1) em ativações musculares (0..1)."""
    out = repouso()
    for au, val in aus.items():
        mid = AU_PARA_MUSCULO.get(au)
        if mid is not None:
            out[mid] = max(0.0, min(1.0, float(val)))
    return out


def para_aus(musc: dict[str, float]) -> dict[str, float]:
    """Converte ativações musculares de volta para o mapa de AUs (para inspeção e barras)."""
    return {m.au: round(max(0.0, min(1.0, musc.get(m.id, 0.0))), 4) for m in CATALOGO}


def de_painel(painel) -> dict[str, float]:
    """Via emocional direta: painel do instinto -> ativação muscular sentida."""
    return de_aus(ex.face_sentida(painel))


def arbitrar(emocional: dict[str, float], voluntario: dict[str, float], mascara_val: float) -> dict[str, float]:
    """Disputa entre via emocional e via voluntária no núcleo do nervo facial, músculo a músculo."""
    m = max(0.0, min(1.0, float(mascara_val)))
    saida: dict[str, float] = {}
    for mu in CATALOGO:
        peso = m * mu.kappa
        e = emocional.get(mu.id, 0.0)
        v = voluntario.get(mu.id, 0.0)
        saida[mu.id] = max(0.0, min(1.0, e * (1.0 - peso) + v * peso))
    return saida


def vazamento(emocional: dict[str, float], controle: float) -> float:
    """Fração da ativação emocional muscular que sobrevive ao controle voluntário (0 a 1)."""
    c = max(0.0, min(1.0, float(controle)))
    total = sum(emocional.get(m.id, 0.0) for m in CATALOGO)
    if total <= 1e-9:
        return 0.0
    sobra = sum(emocional.get(m.id, 0.0) * (1.0 - c * m.kappa) for m in CATALOGO)
    return max(0.0, min(1.0, sobra / total))


def passo(atual: dict[str, float], alvo: dict[str, float], dt: float) -> dict[str, float]:
    """Inércia individual de cada músculo: sobe rápido e solta devagar segundo (τ_sobe, τ_desce)."""
    if dt <= 0:
        return dict(atual)
    saida: dict[str, float] = {}
    for mu in CATALOGO:
        x = atual.get(mu.id, 0.0)
        y = alvo.get(mu.id, 0.0)
        tau = mu.tau_sobe if y > x else mu.tau_desce
        saida[mu.id] = x + (y - x) * (1.0 - math.exp(-dt / tau))
    return saida


def traduzir(musc: dict[str, float], rig: str = "arkit") -> dict:
    """Traduz ativações musculares para o rosto em uso (hoje: 'arkit' ou 'aus')."""
    if rig == "aus":
        return {"aus": para_aus(musc)}
    if rig != "arkit":
        raise ValueError(f"rig desconhecido: {rig}")
    bs: dict[str, float] = {}
    for mid, val in musc.items():
        if val <= 0.0:
            continue
        for nome, ganho in MUSCULO_PARA_ARKIT.get(mid, {}).items():
            bs[nome] = min(1.0, bs.get(nome, 0.0) + ganho * val)
    return {
        "blendshapes": {k: round(v, 4) for k, v in bs.items() if v > 0.001},
        "cabeca": {"baixo_graus": round(CABECA_GRAUS_FLEXOR * musc.get("flexor_pescoco", 0.0), 2)},
    }
