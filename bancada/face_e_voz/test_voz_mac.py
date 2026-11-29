import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import expressao as ex  # noqa: E402
import voz_mac as vm  # noqa: E402

FRASE = "Olha, eu entendo o que você está dizendo, mas isso não foi o que a gente combinou ontem."


def pros(**k):
    return {**ex.PROSODIA_NEUTRA, **k}


def tons(cmd):
    """Tom acumulado, em unidades de pbas, no começo e no fim da frase."""
    passos = [int(x) for x in re.findall(r"\[\[pbas ([+-]\d+)\]\]", cmd)]
    return passos, sum(passos)


def test_neutro_nao_mexe_no_tom_e_usa_o_ritmo_de_base():
    cmd = vm.comandos(FRASE, pros())
    assert cmd.startswith("[[rate 175]]")
    assert "pbas" not in cmd
    assert re.sub(r"\[\[[^\]]+\]\] ?", "", cmd) == FRASE


def test_ritmo_segue_a_razao_e_respeita_os_limites_da_voz():
    assert vm.comandos(FRASE, pros(ritmo=1.4)).startswith("[[rate 245]]")
    assert vm.comandos(FRASE, pros(ritmo=0.5)).startswith("[[rate 150]]")
    assert vm.comandos(FRASE, pros(ritmo=3.0)).startswith("[[rate 320]]")


def test_tom_mais_alto_sobe_ja_na_primeira_palavra():
    cmd = vm.comandos(FRASE, pros(f0_st=2.8))
    assert cmd.startswith("[[rate 175]] [[pbas +4]] Olha,")  # 2,8 st / 0,7 st por unidade


def test_tom_mais_baixo_usa_a_escala_de_descida():
    assert vm.comandos(FRASE, pros(f0_st=-2.6)).startswith("[[rate 175]] [[pbas -2]] Olha,")


def test_final_sobe_com_contorno_positivo_e_cai_com_negativo():
    n = len(FRASE.split())
    assert vm.melodia(n, pros(contorno=1.0))[-1] == 3.0
    assert vm.melodia(n, pros(contorno=-1.0))[-1] == -3.0
    assert vm.melodia(n, pros(contorno=1.0))[0] == 0.0
    assert tons(vm.comandos(FRASE, pros(contorno=1.0)))[1] > 0


def test_variacao_maior_alarga_a_melodia_e_menor_nao_estreita():
    n = len(FRASE.split())
    larga = vm.melodia(n, pros(amplitude_f0=1.8))
    assert max(larga) - min(larga) > 2.5
    assert vm.melodia(n, pros(amplitude_f0=0.5)) == [0.0] * n


def test_ganho_muda_o_volume_do_arquivo(tmp_path):
    import array
    import wave

    arq = str(tmp_path / "t.wav")
    with wave.open(arq, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(array.array("h", [1000, -1000] * 100).tobytes())
    vm.aplicar_ganho(arq, 6.0)
    with wave.open(arq) as w:
        dados = array.array("h", w.readframes(w.getnframes()))
    assert 1990 <= max(dados) <= 2000  # +6 dB dobra a amplitude
