"""Testes da camada motora contínua (motora.py — Hipóteses F13–F15)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import motora as mo


def _ev_raiva_contida(turno: int = 1) -> list[dict]:
    return [
        {"v": 0, "tipo": "mensagem", "turno": turno, "t": 0.0, "texto": "Vocês erraram de novo!"},
        {"v": 0, "tipo": "instinto", "turno": turno, "t": 0.35, "painel": {
            "ameaca": 0.2, "raiva": 0.85, "afeto": 0.0, "curiosidade": 0.1, "vergonha": 0.0,
            "provocar": 0.0, "responder_ja": 0.9, "valencia": 1.4, "excitacao": 4.5,
        }, "reflexo": "bufa"},
        {"v": 0, "tipo": "racional", "turno": turno, "t": 1.2, "controle": 0.9, "conflito": 0.6},
        {"v": 0, "tipo": "fala", "turno": turno, "t": 1.6, "texto": "Entendo, vou verificar agora.", "rompante": False},
        {"v": 0, "tipo": "fim", "turno": turno, "t": 3.4, "humor": {"valencia": 2.3, "excitacao": 3.4}},
    ]


def test_microexpressao_antes_do_racional_e_mascara_depois():
    quadros = mo.simular_eventos(_ev_raiva_contida(), fps=30, extra_pos_fim=0.5)
    assert len(quadros) > 90
    # Durante a escuta (0.2s): fase ouvindo, sem máscara
    q_ouv = next(q for q in quadros if q["t"] >= 0.20)
    assert q_ouv["fase"] == "ouvindo"
    assert q_ouv["mascara"] == 0.0
    # Microexpressão (0.9s, entre instinto 0.35 e racional 1.2): corrugador forte, máscara zero
    q_micro = next(q for q in quadros if q["t"] >= 0.90)
    assert q_micro["fase"] == "instinto"
    assert q_micro["mascara"] == 0.0
    assert q_micro["musculos"].get("corrugador", 0.0) > 0.5
    assert q_micro["musculos"].get("zigomatico_maior", 0.0) < 0.05
    # Após racional (1.55s): máscara subiu, sorriso educado apareceu, mas corrugador ainda vaza
    q_masc = next(q for q in quadros if q["t"] >= 1.55)
    assert q_masc["mascara"] > 0.5
    assert q_masc["musculos"].get("zigomatico_maior", 0.0) > 0.15
    assert q_masc["musculos"].get("corrugador", 0.0) > 0.30
    # Durante a fala (2.0s): boca articulando
    q_fala = [q for q in quadros if 1.65 <= q["t"] <= 3.0]
    assert any(q["blendshapes"].get("jawOpen", 0.0) > 0.05 for q in q_fala)


def test_continuidade_entre_turnos_e_piscar_em_repouso_f13_f15():
    mot = mo.CamadaMotora(fps=30, semente=11)
    # 4 segundos em repouso: a face permanece viva (pisca e tem micro-movimento)
    rep = [mot.avancar() for _ in range(120)]
    assert any(q["blendshapes"].get("eyeBlinkLeft", 0.0) > 0.4 for q in rep)
    assert len({q["cabeca"]["lado_graus"] for q in rep}) > 20

    # Recebe turno 1 com raiva e termina com humor residual negativo
    mot.receber({"v": 0, "tipo": "instinto", "turno": 1, "t": 0.3, "painel": {
        "ameaca": 0.0, "raiva": 0.9, "afeto": 0.0, "curiosidade": 0.0, "vergonha": 0.0,
        "provocar": 0.0, "responder_ja": 0.8, "valencia": 1.3, "excitacao": 4.4,
    }, "reflexo": None})
    for _ in range(25):
        q_pico = mot.avancar()
    assert q_pico["musculos"]["corrugador"] > 0.5

    # Ao receber fim, não zera de salto (inércia suave!)
    mot.receber({"v": 0, "tipo": "fim", "turno": 1, "t": 1.5, "humor": {"valencia": 2.0, "excitacao": 3.5}})
    q_logo = mot.avancar()
    assert abs(q_logo["musculos"]["corrugador"] - q_pico["musculos"]["corrugador"]) < 0.15


def test_rompante_derruba_mascara():
    evs = _ev_raiva_contida()
    evs[3]["rompante"] = True
    quadros = mo.simular_eventos(evs, fps=30, extra_pos_fim=0.2)
    q_r = next(q for q in quadros if q["t"] >= 2.2)
    assert q_r["mascara"] < 0.35


def test_fim_logo_apos_fala_nao_corta_articulacao_da_boca():
    evs = _ev_raiva_contida()
    # Simula exatamente o pipeline.py emitindo fim 1 ms após fala
    evs[4]["t"] = evs[3]["t"] + 0.001
    quadros = mo.simular_eventos(evs, fps=30, duracao_audio=2.0, extra_pos_fim=0.4)
    durante_fala = [q for q in quadros if 1.7 <= q["t"] <= 3.4]
    assert any(q["fase"] == "falando" and q["blendshapes"].get("jawOpen", 0.0) > 0.05 for q in durante_fala)
    assert quadros[-1]["fase"] == "repouso"
