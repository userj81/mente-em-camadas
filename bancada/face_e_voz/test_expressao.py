import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))

import expressao as ex  # noqa: E402


def painel(**k):
    base = dict(ameaca=0.0, raiva=0.0, afeto=0.0, curiosidade=0.0, vergonha=0.0, provocar=0.0, responder_ja=0.0,
                valencia=3.0, excitacao=3.0)
    base.update(k)
    return SimpleNamespace(**base)


def ativas(face, limiar=0.4):
    return {au for au, x in face.items() if x >= limiar}


def test_painel_neutro_da_face_parada():
    assert max(ex.face_sentida(painel()).values()) == 0.0


def test_medo_acende_o_prototipo_do_facs():
    f = ex.face_sentida(painel(ameaca=1.0, valencia=1.5, excitacao=5.0))
    assert {"AU1", "AU2", "AU5", "AU20"} <= ativas(f)
    assert f["AU12"] == 0.0


def test_raiva_acende_o_prototipo_do_facs():
    f = ex.face_sentida(painel(raiva=1.0, valencia=1.5, excitacao=5.0))
    assert {"AU4", "AU7", "AU23"} <= ativas(f)


def test_afeto_da_sorriso_de_duchenne():
    f = ex.face_sentida(painel(afeto=1.0, valencia=5.0, excitacao=4.0))
    assert {"AU6", "AU12"} <= ativas(f)
    assert f["AU4"] == 0.0


def test_tristeza_derivada_so_com_valencia_baixa_e_pouca_excitacao():
    assert ex.sinais(painel(valencia=1.0, excitacao=1.0))["tristeza"] == 1.0
    assert ex.sinais(painel(valencia=1.0, excitacao=5.0))["tristeza"] == 0.0
    assert ex.sinais(painel(valencia=1.0, excitacao=1.0, raiva=1.0))["tristeza"] == 0.0


def test_antes_do_racional_a_face_sentida_sai_inteira():
    f = ex.face_sentida(painel(raiva=1.0, excitacao=5.0))
    m = ex.mascara(controle=1.0, t=0.2, t_racional=0.5)
    assert m == 0.0
    assert ex.face_mostrada(f, {"AU12": 0.6}, m) == f


def test_com_a_mascara_a_testa_vaza_mais_que_a_boca():
    f = ex.face_sentida(painel(ameaca=1.0, excitacao=5.0))
    m = ex.mascara(controle=1.0, t=10.0, t_racional=0.5)
    mostrada = ex.face_mostrada(f, {"AU12": 0.6}, m)
    assert mostrada["AU1"] / f["AU1"] > mostrada["AU26"] / f["AU26"]  # AU1 é difícil de segurar; o queixo, fácil
    assert 0.5 < mostrada["AU12"] < 0.6  # o sorriso educado entra quase inteiro
    assert mostrada["AU6"] == 0.0  # e entra sem o olho: sorriso social, não de Duchenne


def test_vazamento_cai_com_o_controle():
    f = ex.face_sentida(painel(raiva=1.0, excitacao=5.0))
    assert ex.vazamento(f, 0.0) == 1.0
    assert ex.vazamento(f, 1.0) < ex.vazamento(f, 0.5) < 1.0


def test_musculo_sobe_mais_rapido_do_que_solta():
    sobe = ex.passo({"AU4": 0.0}, {"AU4": 1.0}, dt=0.25)["AU4"]
    desce = 1 - ex.passo({"AU4": 1.0}, {"AU4": 0.0}, dt=0.25)["AU4"]
    assert sobe > desce
    x = {"AU4": 0.0}
    for _ in range(200):
        x = ex.passo(x, {"AU4": 0.7}, dt=0.05)
    assert abs(x["AU4"] - 0.7) < 1e-6


def test_excitacao_sobe_tom_volume_e_ritmo():
    alto = ex.prosodia_sentida(painel(excitacao=5.0))
    baixo = ex.prosodia_sentida(painel(excitacao=1.0))
    for k in ("f0_st", "amplitude_f0", "intensidade_db", "ritmo"):
        assert alto[k] > baixo[k]


def test_medo_estreita_a_melodia_e_raiva_alarga():
    medo = ex.prosodia_sentida(painel(ameaca=1.0, excitacao=5.0))
    raiva = ex.prosodia_sentida(painel(raiva=1.0, excitacao=5.0))
    assert medo["amplitude_f0"] < raiva["amplitude_f0"]
    assert medo["intensidade_db"] < raiva["intensidade_db"]
    assert medo["f0_st"] > raiva["f0_st"]


def test_tristeza_baixa_e_cai_curiosidade_sobe_no_final():
    triste = ex.prosodia_sentida(painel(valencia=1.0, excitacao=1.0))
    assert triste["f0_st"] < 0 and triste["ritmo"] < 1 and triste["contorno"] < 0
    assert ex.prosodia_sentida(painel(curiosidade=1.0))["contorno"] > 0


def test_voz_de_atendimento_segura_parte_da_raiva():
    sentida = ex.prosodia_sentida(painel(raiva=1.0, excitacao=5.0))
    mostrada = ex.prosodia_mostrada(sentida, ex.PROSODIA_NEUTRA, m=1.0)
    for k in ("f0_st", "intensidade_db"):
        assert 0 < mostrada[k] < sentida[k]
    assert 1 < mostrada["ritmo"] < sentida["ritmo"]


def test_doze_semitons_dobram_a_frequencia():
    assert ex.em_hertz({"f0_st": 12.0}, 200.0) == 400.0
    assert ex.em_hertz({"f0_st": 0.0}, 200.0) == 200.0


def test_aceita_o_painel_real_do_projeto():
    from mente.painel import Painel

    p = Painel(ameaca=0.1, raiva=0.8, afeto=0.0, curiosidade=0.2, vergonha=0.0, provocar=0.1, responder_ja=0.9,
               reflexo="hm", reflexo_prob=0.5, valencia=1.5, excitacao=4.5)
    assert "AU4" in ativas(ex.face_sentida(p))
    assert ex.prosodia_sentida(p)["intensidade_db"] > 0
