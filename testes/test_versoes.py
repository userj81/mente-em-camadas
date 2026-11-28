"""Versões como configuração declarativa: fichas, imutabilidade e "muda só o que diz que muda"."""

import json
import shutil
from pathlib import Path

import pytest

from conftest import RAIZ
from mente import versoes as vs
from mente.config import Config

TODAS = vs.listar()


def test_existem_as_versoes_do_estudo():
    esperadas = {
        "v1-base", "controle-persona", "controle-persona-sem-memorias", "controle-sem-ficha", "v2-painel-choice-score",
        "v2-urgencia-relativa", "v2-conflito-dois-tempos", "v2-reavalia-racional", "v2-reavalia-instinto",
        "v2-humor-persistente", "v2-racional-ve-painel", "v2-instinto-conteudo", "v2-persona-integrador",
        "v2-persona-ambos", "v2-persona-memorias", "v2-comprimento-proporcional", "v2-integrador-nemo",
        "v2-racional-integrador-cydonia", "v2-h7-racional-forte", "v2-h7-racional-leve", "v2-conhecimento-limitado",
        "controle-persona-limitado",
    } | {f"v2-racional-{k}" for k in ("dolphin", "cydonia", "nemo", "euryale", "hermes")}
    assert esperadas <= set(TODAS)


def test_v1_base_reproduz_o_comportamento_da_v1():
    v = vs.carregar("v1-base")
    assert v.config.para_dict() == Config().para_dict()
    assert v.config.painel_formato == "sim_nao" and v.config.racional_ve_painel is False and v.config.reavaliacao == "desligada"
    assert v.config.theta == 0.75 and not v.config.humor["ativo"] and v.config.modo_geracao == "camadas"


@pytest.mark.parametrize("id_", TODAS)
def test_toda_versao_tem_ficha_de_hipotese_e_base_valida(id_):
    v = vs.carregar(id_)
    for campo in vs.FICHA_OBRIGATORIA:
        assert v.hipotese[campo].strip(), campo
    if id_ != "v1-base":
        assert v.base in TODAS, f"{id_}: base {v.base!r} inexistente"


@pytest.mark.parametrize("id_", [i for i in TODAS if i != "v1-base"])
def test_variante_muda_so_o_que_declara_em_relacao_a_sua_base(id_):
    v = vs.carregar(id_)
    base = vs.carregar(v.base)
    assert sorted(vs.diferencas(v.config, base.config)) == sorted(v.muda), f"{id_} difere de {v.base} além do declarado"


def test_registro_confere_com_os_arquivos():
    reg = json.loads((RAIZ / "versoes" / "REGISTRO.json").read_text(encoding="utf-8"))
    for i in TODAS:
        assert reg[i] == vs.carregar(i).sha256


def test_versao_existente_nao_e_sobrescrita(tmp_path, monkeypatch):
    pasta = tmp_path / "v"
    shutil.copytree(RAIZ / "versoes", pasta)
    monkeypatch.setenv("MENTE_VERSOES_DIR", str(pasta))
    # criar com id existente é recusado
    with pytest.raises(vs.VersaoAlterada):
        vs.criar("v1-base", (pasta / "v1-base.toml").read_text(encoding="utf-8"))
    # editar o arquivo de uma versão registrada é detectado
    arq = pasta / "v1-base.toml"
    arq.write_text(arq.read_text(encoding="utf-8").replace("[config]", "[config]") + "\n[config]\ntheta = 0.5\n", encoding="utf-8")
    with pytest.raises(vs.VersaoAlterada):
        vs.carregar("v1-base")


def test_criar_versao_nova_funciona_e_ficha_e_obrigatoria(tmp_path, monkeypatch):
    pasta = tmp_path / "v"
    shutil.copytree(RAIZ / "versoes", pasta)
    monkeypatch.setenv("MENTE_VERSOES_DIR", str(pasta))
    ok = 'id = "v9-nova"\nbase = "v1-base"\nmuda = ["theta"]\n[hipotese]\nhipotese="h"\nfonte="f"\nmetrica="m"\nconfirma="c"\nrefuta="r"\n[config]\ntheta = 0.6\n'
    vs.criar("v9-nova", ok)
    assert vs.carregar("v9-nova").config.theta == 0.6
    with pytest.raises(vs.VersaoInvalida):
        vs.criar("v9-sem-ficha", 'id = "v9-sem-ficha"\n[config]\ntheta = 0.6\n')
    assert not (pasta / "v9-sem-ficha.toml").exists()
    with pytest.raises(vs.VersaoInvalida):
        vs.criar("v9-opcao-errada", ok.replace("v9-nova", "v9-opcao-errada").replace("theta = 0.6", "painel_formato = 'xis'"))
    with pytest.raises(vs.VersaoInexistente):
        vs.carregar("nao-existe")


def test_persona_alterada_invalida_o_registro_da_versao(tmp_path, monkeypatch):
    pasta = tmp_path / "p"
    shutil.copytree(RAIZ / "personas", pasta)
    monkeypatch.setenv("MENTE_PERSONAS_DIR", str(pasta))
    vs.carregar("v2-persona-ambos")  # confere com o registro
    arq = pasta / "exemplo-teste.json"
    arq.write_text(arq.read_text(encoding="utf-8").replace("Teste", "Outro"), encoding="utf-8")
    with pytest.raises(vs.VersaoAlterada):
        vs.carregar("v2-persona-ambos")
