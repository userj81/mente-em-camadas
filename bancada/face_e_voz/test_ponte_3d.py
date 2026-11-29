import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))

import expressao as ex  # noqa: E402
import ponte_3d as p3  # noqa: E402

ARKIT_52 = set("""browDownLeft browDownRight browInnerUp browOuterUpLeft browOuterUpRight cheekPuff cheekSquintLeft
cheekSquintRight eyeBlinkLeft eyeBlinkRight eyeLookDownLeft eyeLookDownRight eyeLookInLeft eyeLookInRight eyeLookOutLeft
eyeLookOutRight eyeLookUpLeft eyeLookUpRight eyeSquintLeft eyeSquintRight eyeWideLeft eyeWideRight jawForward jawLeft
jawOpen jawRight mouthClose mouthDimpleLeft mouthDimpleRight mouthFrownLeft mouthFrownRight mouthFunnel mouthLeft
mouthLowerDownLeft mouthLowerDownRight mouthPressLeft mouthPressRight mouthPucker mouthRight mouthRollLower
mouthRollUpper mouthShrugLower mouthShrugUpper mouthSmileLeft mouthSmileRight mouthStretchLeft mouthStretchRight
mouthUpperUpLeft mouthUpperUpRight noseSneerLeft noseSneerRight tongueOut""".split())


def painel(**k):
    base = dict(ameaca=0.0, raiva=0.0, afeto=0.0, curiosidade=0.0, vergonha=0.0, provocar=0.0, responder_ja=0.0,
                valencia=3.0, excitacao=3.0)
    base.update(k)
    return SimpleNamespace(**base)


def test_a_lista_do_arkit_tem_52_nomes_e_a_tabela_so_usa_nomes_dela():
    assert len(ARKIT_52) == 52
    usados = {nome for mapa in p3.AU_PARA_ARKIT.values() for nome in mapa}
    assert usados <= ARKIT_52


def test_toda_au_do_modelo_tem_destino_no_rosto():
    assert set(ex.AUS) - set(p3.AU_PARA_ARKIT) == {"AU54"}  # a cabeça vai por osso


def test_sorriso_sentido_mexe_boca_e_olho_dos_dois_lados():
    b = p3.para_arkit(ex.face_sentida(painel(afeto=1.0, valencia=5.0, excitacao=4.0)))["blendshapes"]
    assert b["mouthSmileLeft"] == b["mouthSmileRight"] > 0.8
    assert b["cheekSquintLeft"] > 0.5
    assert "browDownLeft" not in b


def test_vergonha_baixa_a_cabeca_e_o_olhar():
    r = p3.para_arkit(ex.face_sentida(painel(vergonha=1.0, excitacao=4.0)))
    assert r["cabeca"]["baixo_graus"] > 5
    assert r["blendshapes"]["eyeLookDownLeft"] > 0.5


def test_linha_do_tempo_mostra_a_microexpressao_e_depois_a_mascara():
    raiva = painel(raiva=1.0, valencia=1.5, excitacao=5.0)
    qs = list(p3.quadros(raiva, exibicao={"AU12": 0.6}, controle=1.0, t_instinto=0.35, t_racional=1.5, duracao=6.0))
    testa = [q["blendshapes"].get("browDownLeft", 0.0) for q in qs]
    sorriso = [q["blendshapes"].get("mouthSmileLeft", 0.0) for q in qs]
    tempos = [q["t"] for q in qs]
    assert testa[tempos.index(0.3)] == 0.0  # antes do instinto, face parada
    pico = max(range(len(testa)), key=testa.__getitem__)
    assert 0.35 < tempos[pico] <= 1.6 and testa[pico] > 0.9  # a raiva sai inteira antes de o racional chegar
    assert sorriso[pico] < 0.05  # e ainda sem sorriso
    assert 0.3 < testa[-1] < 0.7  # a testa não obedece de todo: sobra vazamento
    assert sorriso[-1] > 0.5  # a boca obedece: o sorriso educado entra


def test_cada_quadro_e_json_valido_em_30_por_segundo():
    qs = list(p3.quadros(painel(afeto=0.8, valencia=4.5), {}, 0.5, duracao=1.0))
    assert len(qs) == 31
    json.dumps(qs)
