import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import fala as fa  # noqa: E402


def sons(palavra):
    return [s for s, _ in fa.sons_da_palavra(palavra)]


def alinhar(texto, passo=0.08):
    return {"characters": list(texto), "character_start_times_seconds": [i * passo for i in range(len(texto))],
            "character_end_times_seconds": [(i + 1) * passo for i in range(len(texto))]}


def test_a_boca_le_o_som_e_nao_a_letra():
    assert sons("que") == ["k", "i"]
    assert sons("casa") == ["k", "a", "z", "a"]
    assert sons("chuva") == ["S", "u", "v", "a"]
    assert sons("não") == ["n", "A~", "w"]
    assert sons("gente") == ["Z", "E~", "tS", "i"]
    assert sons("hoje") == ["o", "Z", "i"]
    assert sons("também") == ["t", "A~", "b", "E~"]
    assert sons("carro") == ["k", "a", "R", "u"]
    assert sons("filho") == ["f", "i", "L", "u"]
    assert sons("guerra") == ["g", "e", "R", "a"]
    assert sons("mal") == ["m", "a", "w"]
    assert sons("dia") == ["dZ", "i", "a"]


def test_etiqueta_entre_colchetes_nao_vira_som():
    f = fa.fonemas(alinhar("[angry] oi"))
    assert [x["som"] for x in f] == ["o", "i"]
    assert f[0]["ini"] > 0.6


def test_labios_se_tocam_em_p_b_m_mesmo_entre_vogais_abertas():
    f = fa.fonemas(alinhar("papai mamãe"))
    q = fa.trilha(f, 1.2)
    for som in f:
        if som["som"] in "pbm":
            meio = q[round((som["ini"] + som["fim"]) / 2 * 30)]
            assert meio["_fecha"] > 0.95
    aberto = max(x.get("jawOpen", 0) for x in q)
    assert aberto > 0.3  # e nas vogais a boca abre


def test_o_bico_se_antecipa_na_consoante_antes_de_vogal_arredondada():
    f_tu, f_ti = fa.fonemas(alinhar("tu")), fa.fonemas(alinhar("ta"))
    no_t = round(0.04 * 30)
    assert fa.trilha(f_tu, 0.5)[no_t].get("mouthFunnel", 0) > 0.25
    assert fa.trilha(f_ti, 0.5)[no_t].get("mouthFunnel", 0) < 0.05


def test_f_e_v_poem_o_labio_de_baixo_nos_dentes():
    f = fa.fonemas(alinhar("uva"))
    q = fa.trilha(f, 0.5)
    assert q[round(0.12 * 30)]["mouthRollLower"] > 0.6


def test_boca_volta_ao_repouso_na_pausa_e_no_fim():
    f = fa.fonemas(alinhar("pá"))
    q = fa.trilha(f, 1.0)
    assert q[-1].get("jawOpen", 0) < 0.02
