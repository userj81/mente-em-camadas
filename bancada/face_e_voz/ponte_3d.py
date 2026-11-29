"""Ponte entre o modelo de expressão e um rosto 3D: unidades de ação (FACS) -> blendshapes no padrão ARKit.

Os rostos 3D prontos não simulam músculo por músculo: trazem "blendshapes" (deformações prontas), e o conjunto mais
comum tem 52, com os nomes do ARKit. Cada um corresponde de perto a uma unidade de ação, então a saída de
``expressao.py`` vira comando de rosto com uma tabela. Qualquer modelo com esses nomes serve, sem mudar o cálculo.

``quadros`` gera a linha do tempo de um turno, quadro a quadro: o instinto chega, a face sentida aparece, o racional
chega e a máscara assenta. É o que a página do rosto vai receber em tempo real.
"""

from __future__ import annotations

from typing import Iterator

import expressao as ex

# AU -> {blendshape ARKit: ganho}. AU23 e AU25 não têm equivalente exato no ARKit: aproximações declaradas.
AU_PARA_ARKIT: dict[str, dict[str, float]] = {
    "AU1": {"browInnerUp": 1.0},
    "AU2": {"browOuterUpLeft": 1.0, "browOuterUpRight": 1.0},
    "AU4": {"browDownLeft": 1.0, "browDownRight": 1.0},
    "AU5": {"eyeWideLeft": 1.0, "eyeWideRight": 1.0},
    "AU6": {"cheekSquintLeft": 1.0, "cheekSquintRight": 1.0},
    "AU7": {"eyeSquintLeft": 1.0, "eyeSquintRight": 1.0},
    "AU9": {"noseSneerLeft": 1.0, "noseSneerRight": 1.0},
    "AU12": {"mouthSmileLeft": 1.0, "mouthSmileRight": 1.0},
    "AU14": {"mouthDimpleLeft": 1.0, "mouthDimpleRight": 1.0},
    "AU15": {"mouthFrownLeft": 1.0, "mouthFrownRight": 1.0},
    "AU17": {"mouthShrugLower": 1.0},
    "AU20": {"mouthStretchLeft": 1.0, "mouthStretchRight": 1.0},
    "AU23": {"mouthRollUpper": 0.5, "mouthRollLower": 0.5},  # aproximação
    "AU24": {"mouthPressLeft": 1.0, "mouthPressRight": 1.0},
    "AU25": {"mouthLowerDownLeft": 0.3, "mouthLowerDownRight": 0.3, "jawOpen": 0.1},  # aproximação
    "AU26": {"jawOpen": 0.6},
    "AU64": {"eyeLookDownLeft": 1.0, "eyeLookDownRight": 1.0},
}
CABECA_GRAUS_AU54 = 15.0  # a cabeça é osso, não blendshape: AU54 vira inclinação para baixo, em graus


def para_arkit(face: dict[str, float]) -> dict:
    """Devolve {"blendshapes": {nome: 0 a 1}, "cabeca": {"baixo_graus": x}} a partir das AUs."""
    saida: dict[str, float] = {}
    for au, valor in face.items():
        for nome, ganho in AU_PARA_ARKIT.get(au, {}).items():
            saida[nome] = min(1.0, saida.get(nome, 0.0) + ganho * valor)
    return {
        "blendshapes": {k: round(v, 4) for k, v in saida.items() if v > 0},
        "cabeca": {"baixo_graus": round(CABECA_GRAUS_AU54 * face.get("AU54", 0.0), 2)},
    }


def quadros(painel, exibicao: dict[str, float], controle: float, t_instinto: float = 0.35, t_racional: float = 1.5,
            duracao: float = 4.0, fps: int = 30) -> Iterator[dict]:
    """Linha do tempo de um turno. Tempos em segundos, contados da chegada da mensagem."""
    sentida = ex.face_sentida(painel)
    atual = {au: 0.0 for au in ex.AUS}
    dt = 1.0 / fps
    for i in range(int(duracao * fps) + 1):
        t = i * dt
        if t < t_instinto:
            alvo = {au: 0.0 for au in ex.AUS}
        else:
            alvo = ex.face_mostrada(sentida, exibicao, ex.mascara(controle, t, t_racional))
        atual = ex.passo(atual, alvo, dt)
        yield {"t": round(t, 4), **para_arkit(atual)}
