import pytest

from mente import cli
from mente.voz import SintetizadorStub, converter_marcas


def test_converter_marcas_para_tags_v3():
    texto, descartadas = converter_marcas("[suspira] Tá. [pausa] [sussurra] Ok. [firme] Chega.")
    assert texto == "[sighs] Tá. [pause] [whispers] Ok. Chega."
    assert descartadas == ["firme"]


def test_stub_nao_gera_audio():
    s = SintetizadorStub()
    assert s.preparar("[ri] oi") == "[laughs] oi"
    with pytest.raises(NotImplementedError):
        s.falar("oi")


def test_cli_mock_ordem_temporal(capsys):
    assert cli.main(["Se você contar isso pra alguém, eu vou acabar com você.", "--debug", "--theta", "0.5"]) == 0
    saida = capsys.readouterr().out
    assert saida.index("reflexo :") < saida.index("rompante:") < saida.index("fala    :") < saida.index("--- debug ---")
    for campo in ("painel", "rascunho:", "nota de conflito:", "modo: rompante", "latências"):
        assert campo in saida


def test_cli_theta_alto_sem_rompante(capsys):
    cli.main(["Se você contar isso pra alguém, eu vou acabar com você.", "--theta", "0.99"])
    assert "rompante:" not in capsys.readouterr().out
