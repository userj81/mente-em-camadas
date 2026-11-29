"""Versões da mente como configuração declarativa: ``versoes/<id>.toml``, versionadas no git.

Uma versão fecha modelos, θ, cortes, formato do painel, fórmula de urgência, reavaliação, humor, cegueira do racional,
persona e o que mais houver em ``Config``, e traz a ficha de hipótese (escrita ANTES de rodar). Regras:

- versão existente nunca é sobrescrita: o hash de cada arquivo (mais o da persona que ele usa e, com banco de
  conceitos, o da lista de conceitos) fica em ``versoes/REGISTRO.json``; mudar um arquivo registrado dá
  ``VersaoAlterada``. Mudança = versão nova (outro id);
- a ficha de hipótese é obrigatória (hipótese, fonte, métrica, confirma, refuta, contra, muda);
- a API só roda versões que existem; criar versão é escrever o arquivo.
"""

from __future__ import annotations

import hashlib
import json
import os
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path

from .conceitos import caminho_lista
from .config import Config
from .erros import ErroMente
from .personagem import carregar_persona, pasta_personas

FICHA_OBRIGATORIA = ("hipotese", "fonte", "metrica", "confirma", "refuta")
SUBTABELAS = ("humor", "controle", "comprimento", "cortes", "plano", "atendimento", "falas", "cambio")
OPERADORES = (">=", "<=", ">", "<")


class VersaoInexistente(ErroMente):
    pass


class VersaoAlterada(ErroMente):
    """Arquivo de uma versão registrada foi mudado: crie uma versão nova em vez de editar a antiga."""


class VersaoInvalida(ErroMente):
    pass


def pasta_versoes() -> Path:
    return Path(os.environ.get("MENTE_VERSOES_DIR", "versoes"))


@dataclass
class Versao:
    id: str
    descricao: str
    base: str  # versão contra a qual ela é comparada (a que ela difere só no que está em ``muda``)
    muda: list[str]
    hipotese: dict
    dados: dict  # o TOML cru
    config: Config
    sha256: str
    persona_id: str = ""
    controle: str = "controle-persona"  # versão de controle contra a qual o juiz a compara

    def para_dict(self) -> dict:
        return {"id": self.id, "descricao": self.descricao, "base": self.base, "muda": self.muda, "controle": self.controle,
                "hipotese": self.hipotese, "config": self.config.para_dict(), "persona": self.persona_id or None,
                "sha256": self.sha256}


def _hash(id_: str, bruto: bytes, persona: str, conceitos: str = "", extras: tuple = ()) -> str:
    h = hashlib.sha256(bruto)
    arquivos = ([pasta_personas() / f"{persona}.json"] if persona else []) + ([caminho_lista(conceitos)] if conceitos else [])
    arquivos += list(extras)  # bancos de atendimento e de falas: só entram no hash das versões que os ligam
    for arq in arquivos:
        h.update(arq.read_bytes() if arq.is_file() else b"")
    return h.hexdigest()


def _registro_path() -> Path:
    return pasta_versoes() / "REGISTRO.json"


def _ler_registro() -> dict:
    p = _registro_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def _gravar_registro(reg: dict) -> None:
    _registro_path().write_text(json.dumps(reg, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def validar_ficha(id_: str, h: dict) -> None:
    faltam = [c for c in FICHA_OBRIGATORIA if not str(h.get(c, "")).strip()]
    if faltam:
        raise VersaoInvalida(f"versão {id_}: ficha de hipótese sem {faltam}")
    for chave in ("confirma_se", "refuta_se"):
        for crit in h.get(chave, []):
            if crit.get("op") not in OPERADORES or "metrica" not in crit or "valor" not in crit:
                raise VersaoInvalida(f"versão {id_}: critério {chave} inválido: {crit}")


def montar_config(dados: dict) -> Config:
    base = Config()
    bruto = dict(dados.get("config", {}))
    validos = {f.name for f in fields(Config)}
    for k in bruto:
        if k not in validos:
            raise VersaoInvalida(f"opção desconhecida em [config]: {k}")
    for sub in SUBTABELAS:
        if sub in bruto:
            bruto[sub] = {**getattr(base, sub), **bruto[sub]}
    pers = dados.get("persona", {})
    if pers.get("id"):
        d = carregar_persona(pers["id"])
        bruto["persona_id"] = pers["id"]
        bruto["personagem"] = d["ficha"]
        bruto["memorias_banco"] = d.get("memorias", [])
        bruto["persona_conhecimento"] = d.get("conhecimento", {})
    try:
        cfg = Config(**bruto)
    except ValueError as e:
        raise VersaoInvalida(str(e)) from e
    if cfg.conhecimento == "limitado" and (not cfg.persona_conhecimento or cfg.personagem_em != "ambos"):
        raise VersaoInvalida("conhecimento limitado exige persona com 'conhecimento' e personagem_em = \"ambos\"")
    return cfg


def _bancos_extras(cfg: Config) -> tuple:
    from . import atendimento, falas

    extras = []
    if cfg.atendimento["ativo"] and cfg.atendimento["fonte"] in ("atendimento", "ambos"):
        extras.append(atendimento.caminho_banco(cfg.atendimento["banco"]))
    if cfg.atendimento["ativo"] and cfg.atendimento["fonte"].startswith(atendimento.PREFIXO_EMPRESA):
        extras.append(atendimento.caminho_empresa(cfg.atendimento["fonte"]))
    if cfg.falas["forma"] != "nenhuma":
        extras.append(falas.caminho_banco(cfg.falas["banco"]))
    return tuple(extras)


def carregar(id_: str) -> Versao:
    if not id_ or "/" in id_ or id_.startswith("."):
        raise VersaoInexistente(f"id de versão inválido: {id_!r}")
    arq = pasta_versoes() / f"{id_}.toml"
    if not arq.is_file():
        raise VersaoInexistente(f"versão inexistente: {id_}")
    bruto = arq.read_bytes()
    dados = tomllib.loads(bruto.decode("utf-8"))
    if dados.get("id") != id_:
        raise VersaoInvalida(f"o id dentro do arquivo ({dados.get('id')!r}) difere do nome do arquivo ({id_!r})")
    hipotese = dados.get("hipotese", {})
    validar_ficha(id_, hipotese)
    persona = dados.get("persona", {}).get("id", "")
    cfg = montar_config(dados)
    sha = _hash(id_, bruto, persona, cfg.conceitos_id if cfg.banco_conceitos else "", _bancos_extras(cfg))
    reg = _ler_registro()
    if id_ in reg and reg[id_] != sha:
        raise VersaoAlterada(f"a versão {id_} já foi registrada e o arquivo mudou; crie uma versão nova com outro id")
    if id_ not in reg:
        reg[id_] = sha
        _gravar_registro(reg)
    return Versao(id_, dados.get("descricao", ""), dados.get("base", ""), list(dados.get("muda", [])), hipotese, dados, cfg, sha, persona,
                  dados.get("controle", "controle-persona"))


def listar() -> list[str]:
    return sorted(p.stem for p in pasta_versoes().glob("*.toml"))


def criar(id_: str, texto_toml: str) -> Path:
    """Escreve uma versão NOVA. Nunca sobrescreve: id existente é erro."""
    arq = pasta_versoes() / f"{id_}.toml"
    if arq.exists() or id_ in _ler_registro():
        raise VersaoAlterada(f"a versão {id_} já existe; mudança = versão nova, com outro id")
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(texto_toml, encoding="utf-8")
    try:
        carregar(id_)
    except Exception:
        arq.unlink()
        raise
    return arq


def diferencas(a: Config, b: Config) -> list[str]:
    """Chaves (com subchave para os dicionários) em que duas configurações diferem."""
    da, db = a.para_dict(), b.para_dict()
    out = []
    for k in sorted(set(da) | set(db)):
        va, vb = da.get(k), db.get(k)
        if isinstance(va, dict) and isinstance(vb, dict):
            out += [f"{k}.{s}" for s in sorted(set(va) | set(vb)) if va.get(s) != vb.get(s)]
        elif va != vb:
            out.append(k)
    return out
