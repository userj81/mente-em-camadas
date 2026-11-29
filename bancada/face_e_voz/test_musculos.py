"""Testes da camada de músculos anatômicos (musculos.py)."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))

import expressao as ex
import musculos as mu


def _painel(**kw):
    base = dict(ameaca=0.0, raiva=0.0, afeto=0.0, curiosidade=0.0, vergonha=0.0,
                provocar=0.0, responder_ja=0.0, valencia=3.0, excitacao=3.0)
    base.update(kw)
    return SimpleNamespace(**base)


def test_catalogo_cobre_todas_as_aus():
    assert {m.au for m in mu.CATALOGO} == set(ex.AUS.keys())
    assert len(mu.CATALOGO) == len(ex.AUS)


def test_arbitragem_boca_obedece_e_testa_vaza_f14():
    # Raiva alta (corrugador + orbicular) mascarada por sorriso educado (só zigomático_maior)
    raiva = mu.de_painel(_painel(raiva=0.9, valencia=1.4, excitacao=4.4))
    sorriso_social = mu.de_aus({"AU12": 0.5})
    mostrada = mu.arbitrar(raiva, sorriso_social, mascara_val=1.0)
    # Zigomático (boca, κ=0.95) obedece ao sorriso social
    assert mostrada["zigomatico_maior"] > 0.45
    # Corrugador (testa, κ=0.50) mantém metade da raiva vazando
    assert mostrada["corrugador"] >= raiva["corrugador"] * 0.45
    # Sorriso social não aciona orbicular_orbital (AU6) como o sorriso sentido (Duchenne)
    alegria = mu.de_painel(_painel(afeto=0.9, valencia=4.6, excitacao=3.6))
    assert alegria["orbicular_orbital"] > mostrada["orbicular_orbital"] + 0.3


def test_inercia_muscular_sobe_mais_rapido_que_solta():
    zero = mu.repouso()
    pico = {**zero, "corrugador": 1.0}
    subindo = mu.passo(zero, pico, dt=0.25)
    descendo = mu.passo(pico, zero, dt=0.25)
    delta_sobe = subindo["corrugador"] - 0.0
    delta_desce = 1.0 - descendo["corrugador"]
    assert delta_sobe > delta_desce


def test_traducao_arkit_e_aus_e_vazamento():
    alegria = mu.de_painel(_painel(afeto=0.9, valencia=4.6, excitacao=3.6))
    arkit = mu.traduzir(alegria, rig="arkit")
    assert arkit["blendshapes"]["mouthSmileLeft"] > 0.5
    assert arkit["blendshapes"]["cheekSquintLeft"] > 0.4
    aus = mu.traduzir(alegria, rig="aus")["aus"]
    assert aus["AU12"] > 0.5
    # Tristeza (testa/canto da boca) vaza mais sob controle do que afeto (boca)
    tristeza = mu.de_painel(_painel(valencia=1.2, excitacao=1.4))
    assert mu.vazamento(tristeza, 0.8) > mu.vazamento(alegria, 0.8)
