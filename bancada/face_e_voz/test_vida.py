import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))

import ponte_3d as p3  # noqa: E402
import vida as vd  # noqa: E402

TEMPOS = {"instinto": 0.35, "racional": 1.0, "fala": 1.3, "fim": 6.0}
ENV = [0.1] * 15 + [0.9, 1.0, 0.8] + [0.2] * 20 + [0.7, 0.95, 0.6] + [0.1] * 30


def painel(**k):
    base = dict(ameaca=0.0, raiva=0.0, afeto=0.0, curiosidade=0.0, vergonha=0.0, provocar=0.0, responder_ja=0.0,
                valencia=3.0, excitacao=3.0)
    return SimpleNamespace(**{**base, **k})


def rodar(p, env=ENV, semente=7):
    base = list(p3.quadros(p, {}, 0.3, 0.35, 1.0, 6.0))
    return vd.animar(base, [], env, p, TEMPOS, semente=semente)


def maximo(quadros, nome):
    return max(q["blendshapes"].get(nome, 0.0) for q in quadros)


def test_batidas_acham_as_duas_silabas_fortes():
    assert [round(b, 2) for b in vd.batidas(ENV)] == [0.53, 1.3]


def test_mesma_semente_mesmo_movimento_e_semente_diferente_muda():
    p = painel(afeto=0.6, valencia=4.2)
    assert rodar(p) == rodar(p)
    assert rodar(p) != rodar(p, semente=8)


def test_os_dois_lados_nunca_sao_iguais():
    q = rodar(painel(afeto=0.8, valencia=4.5))
    pico = max(q, key=lambda x: x["blendshapes"].get("mouthSmileLeft", 0))["blendshapes"]
    assert pico["mouthSmileLeft"] != pico["mouthSmileRight"]


def test_provocacao_sorri_de_um_lado_so():
    q = rodar(painel(provocar=0.9, afeto=0.3, valencia=3.8))
    assert maximo(q, "mouthSmileRight") < 0.6 * maximo(q, "mouthSmileLeft")


def test_na_silaba_forte_a_cabeca_acena_e_a_sobrancelha_sobe():
    p = painel(curiosidade=0.5, valencia=3.5)
    com, sem = rodar(p), rodar(p, env=[0.1] * len(ENV))
    i = round((1.3 + 0.53 + 0.03) * 30)
    assert com[i]["cabeca"]["baixo_graus"] > sem[i]["cabeca"]["baixo_graus"] + 1.0
    assert com[i]["blendshapes"]["browInnerUp"] > sem[i]["blendshapes"].get("browInnerUp", 0) + 0.05


def test_com_raiva_a_silaba_forte_franze_em_vez_de_levantar():
    p = painel(raiva=0.8, valencia=1.5, excitacao=4.5)
    com, sem = rodar(p), rodar(p, env=[0.1] * len(ENV))
    i = round((1.3 + 0.53 + 0.03) * 30)
    assert com[i]["blendshapes"]["browDownLeft"] > sem[i]["blendshapes"]["browDownLeft"]


def test_vergonha_olha_para_baixo_e_raiva_encara():
    def olhar_medio(p):
        q = rodar(p)
        return sum(x["olhar"]["y"] for x in q) / len(q)
    assert olhar_medio(painel(vergonha=0.9, valencia=2.0)) < -0.3
    assert abs(olhar_medio(painel(raiva=0.9, valencia=1.5, excitacao=4.5))) < 0.1


def test_pisca_mais_com_excitacao_alta_e_menos_com_medo():
    def piscadas(p):
        q = rodar(p)
        v = [x["blendshapes"].get("eyeBlinkLeft", 0) > 0.8 for x in q]
        return sum(1 for a, b in zip(v, v[1:]) if b and not a)
    assert piscadas(painel(excitacao=5.0)) > piscadas(painel(excitacao=1.0))
    assert piscadas(painel(ameaca=0.9, excitacao=5.0, valencia=1.5)) < piscadas(painel(excitacao=5.0))


def test_boca_abre_mais_quando_o_volume_e_maior():
    chaves = [{"t": 0.0, "blendshapes": {}}, {"t": 0.5, "blendshapes": {"jawOpen": 0.4}},
              {"t": 1.0, "blendshapes": {"jawOpen": 0.4}}, {"t": 1.5, "blendshapes": {}}]
    p = painel()
    base = list(p3.quadros(p, {}, 0.3, 0.35, 1.0, 6.0))
    forte = vd.animar(base, chaves, [1.0] * 60, p, TEMPOS)
    fraca = vd.animar(base, chaves, [0.1] * 60, p, TEMPOS)
    i = round((1.3 + 0.75) * 30)
    assert forte[i]["blendshapes"]["jawOpen"] > 1.5 * fraca[i]["blendshapes"]["jawOpen"]


def test_valores_ficam_dentro_dos_limites():
    for p in (painel(raiva=1.0, valencia=1.0, excitacao=5.0), painel(ameaca=1.0, valencia=1.0, excitacao=5.0)):
        for q in rodar(p):
            assert all(0.0 <= v <= 1.0 for v in q["blendshapes"].values())
            assert abs(q["cabeca"]["baixo_graus"]) < 25
