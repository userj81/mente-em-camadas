from pathlib import Path

from conftest import rodar
from mente import avaliacao
from mente.config import Config

FRASES = Path(__file__).with_name("frases.txt")


def test_dez_frases_de_teste():
    assert len(avaliacao.ler_frases(FRASES)) == 10


def test_criterios_de_pronto_com_o_mock():
    cfg = Config(backend="mock")
    rel = rodar(avaliacao.avaliar(cfg, avaliacao.ler_frases(FRASES), [0.3, 0.5, 0.7, 0.9]))
    c = rel["criterios"]
    assert c["1_paineis_diferentes"]["passou"], c["1_paineis_diferentes"]
    assert c["2_discordancia_resolvida"]["passou"]
    r = c["3_theta_muda_rompantes"]
    assert r["passou"] and r["rompantes_por_theta"]["0.3"] > r["rompantes_por_theta"]["0.9"]


def test_main_grava_em_saidas(tmp_path):
    assert avaliacao.main(["--backend", "mock", "--frases", str(FRASES), "--saida", str(tmp_path)]) == 0
    assert list(tmp_path.glob("avaliacao-mock-*.json")) and list(tmp_path.glob("avaliacao-mock-*.md"))
