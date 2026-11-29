import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import boca as bc  # noqa: E402
import test_ponte_3d as tp  # noqa: E402


def alinhar(texto, passo=0.1, pausas=None):
    ini, t = [], 0.0
    for i, _ in enumerate(texto):
        t += (pausas or {}).get(i, 0.0)
        ini.append(round(t, 3))
        t += passo
    return {"characters": list(texto), "character_start_times_seconds": ini,
            "character_end_times_seconds": [round(x + passo, 3) for x in ini]}


def test_formas_usam_so_nomes_do_arkit():
    usados = {n for f in list(bc.FORMAS.values()) + [bc.CONSOANTE] for n in f}
    assert usados <= tp.ARKIT_52


def test_etiqueta_entre_colchetes_nao_mexe_a_boca():
    com = bc.boca(alinhar("[angry] oi"))
    assert len(com) == 2 + 2  # início, o, i, fim
    assert com[1]["t"] > 0.8  # a primeira forma vem depois da etiqueta


def test_vogal_abre_e_bilabial_fecha():
    ch = bc.boca(alinhar("ama"))
    assert ch[1]["blendshapes"]["jawOpen"] > 0.3
    assert "jawOpen" not in ch[2]["blendshapes"] and ch[2]["blendshapes"]["mouthPressLeft"] > 0
    assert ch[0]["blendshapes"] == {} and ch[-1]["blendshapes"] == {}


def test_acento_usa_a_forma_da_vogal():
    assert bc.boca(alinhar("é"))[1]["blendshapes"] == bc.FORMAS["e"]
    assert bc.boca(alinhar("ç"))[1]["blendshapes"] == bc.CONSOANTE


def test_pausa_longa_fecha_a_boca_no_meio():
    ch = bc.boca(alinhar("a a", pausas={2: 0.5}))
    vazios = [c for c in ch[1:-1] if c["blendshapes"] == {}]
    assert len(vazios) == 2
    assert [c["t"] for c in ch] == sorted(c["t"] for c in ch)
