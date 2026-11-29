import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))

import voz_eleven as ve  # noqa: E402


def painel(**k):
    base = dict(ameaca=0.0, raiva=0.0, afeto=0.0, curiosidade=0.0, vergonha=0.0, provocar=0.0, responder_ja=0.0,
                valencia=3.0, excitacao=3.0)
    base.update(k)
    return SimpleNamespace(**base)


def test_neutro_nao_leva_etiqueta():
    assert ve.pedido("Tudo certo.", painel()) == {"text": "Tudo certo.", "model_id": "eleven_v4",
                                                  "voice_settings": {"stability": 0.5}}


def test_raiva_sobe_de_degrau_com_a_intensidade():
    degraus = [ve.etiqueta(painel(raiva=r)) for r in (0.1, 0.2, 0.5, 0.7, 0.9)]
    assert degraus == ["", "[slightly annoyed]", "[annoyed]", "[angry]", "[furious, shouting]"]


def test_mascara_baixa_o_degrau_e_raiva_forte_segurada_vira_contida():
    assert ve.etiqueta(painel(raiva=0.5), m=1.0) == "[slightly annoyed]"  # 0,5 × (1 − 0,6) = 0,2
    assert ve.etiqueta(painel(raiva=0.9), m=1.0) == "[angry but holding it back, polite]"
    assert ve.etiqueta(painel(raiva=0.9), m=0.0) == "[furious, shouting]"


def test_tristeza_afeto_e_medo_tem_etiqueta_propria():
    assert ve.etiqueta(painel(valencia=1.0, excitacao=1.0)) == "[sad, speaking slowly]"
    assert ve.etiqueta(painel(valencia=1.6, excitacao=2.2)) == "[sad]"
    assert ve.etiqueta(painel(afeto=0.5, valencia=4.0)) == "[warm, affectionate]"
    assert ve.etiqueta(painel(afeto=0.9, valencia=5.0)) == "[happy]"
    assert [ve.etiqueta(painel(ameaca=a, valencia=1.5, excitacao=4.5)) for a in (0.3, 0.5, 0.7, 0.9)] == [
        "[nervous, voice trembling]", "[anxious]", "[terrified]", "[panicked, speaking fast]"]
    assert ve.etiqueta(painel(curiosidade=0.7)) == "[curious]"
    assert ve.etiqueta(painel(provocar=0.6)) == "[mischievously]"


def test_etiqueta_vai_na_frente_do_texto():
    assert ve.pedido("Não foi isso.", painel(raiva=0.7))["text"] == "[angry] Não foi isso."
