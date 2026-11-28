"""Persona = ficha + banco de memórias (``personas/<id>.json``).

Ficha: nome, idade, jeito de falar, valores, temperamento. Memória: ``id``, ``quando`` (idade ou época), ``texto``
(curto), ``valencia`` (−1 a 1), ``intensidade`` (0 a 1), ``emocoes`` (0 a 1 por categoria) e ``gatilhos`` (palavras ou
temas). A mesma persona vale para o integrador, o racional (conforme a versão) e o controle de persona única.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path

CAMPOS_FICHA = ("nome", "idade", "jeito", "valores", "temperamento")
CAMPOS_MEMORIA = ("id", "quando", "texto", "valencia", "intensidade", "emocoes", "gatilhos")


def pasta_personas() -> Path:
    return Path(os.environ.get("MENTE_PERSONAS_DIR", "personas"))


def validar_persona(d: dict) -> None:
    faltam = [c for c in CAMPOS_FICHA if not str(d.get("ficha", {}).get(c, "")).strip()]
    if faltam:
        raise ValueError(f"persona sem campos da ficha: {faltam}")
    con = d.get("conhecimento")
    if con is not None and (not str(con.get("sabe", "")).strip() or not str(con.get("nao_sabe", "")).strip()):
        raise ValueError("persona: 'conhecimento' precisa de 'sabe' e 'nao_sabe'")
    ids = set()
    for m in d.get("memorias", []):
        f = [c for c in CAMPOS_MEMORIA if c not in m]
        if f:
            raise ValueError(f"memória {m.get('id', '?')} sem campos: {f}")
        if not -1 <= float(m["valencia"]) <= 1 or not 0 <= float(m["intensidade"]) <= 1:
            raise ValueError(f"memória {m['id']}: valência fora de -1..1 ou intensidade fora de 0..1")
        if m["id"] in ids:
            raise ValueError(f"memória duplicada: {m['id']}")
        ids.add(m["id"])


def carregar_persona(id_: str) -> dict:
    caminho = pasta_personas() / f"{id_}.json"
    if not caminho.is_file():
        raise ValueError(f"persona inexistente: {id_}")
    d = json.loads(caminho.read_text(encoding="utf-8"))
    validar_persona(d)
    return d


def texto_da_ficha(ficha: dict) -> str:
    if not ficha:
        return ""
    extras = "".join(
        f"{rotulo}: {ficha[campo]} "
        for campo, rotulo in (("regiao", "De onde é"), ("historia", "Sua história"), ("rotina", "Rotina"))
        if str(ficha.get(campo, "")).strip()
    )
    return (
        f"Você é {ficha['nome']}, {ficha['idade']} anos. Jeito de falar: {ficha['jeito']} "
        f"Temperamento: {ficha['temperamento']} Valores: {ficha['valores']} "
        f"{extras}"
        "Fale como pessoa de verdade: curto, direto, sem tom de atendimento."
    )


def texto_do_conhecimento(conhecimento: dict) -> str:
    """Fronteira do que a persona sabe (H8). Fora dela, a reação humana é válida."""
    return (
        f"CONHECIMENTO: você sabe {conhecimento['sabe']} Você NÃO sabe {conhecimento['nao_sabe']} "
        "Fora do que você sabe, reaja como gente: diga que não sabe, arrisque um palpite vago ('acho que é algo assim'), "
        "admita que nunca parou pra pensar nisso ou mostre curiosidade. Não responda como especialista."
    )


def prompt_da_persona(cfg, papel: str) -> str | None:
    """Texto de persona (ficha + fronteira de conhecimento, se a versão limita) para o ``papel``:
    "racional" (só com personagem_em="ambos"), "integrador" (integrador ou ambos) ou "controle" (qualquer persona)."""
    if not cfg.personagem:
        return None
    em = cfg.personagem_em
    ativo = {"racional": em == "ambos", "integrador": em in ("integrador", "ambos"), "controle": em != "nenhum"}[papel]
    if not ativo:
        return None
    texto = texto_da_ficha(cfg.personagem)
    if cfg.conhecimento == "limitado" and cfg.persona_conhecimento:
        texto += "\n" + texto_do_conhecimento(cfg.persona_conhecimento)
    return texto


def texto_das_memorias(memorias: list[dict]) -> str:
    return "\n".join(f"- ({m['quando']}) {m['texto']}" for m in memorias)


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9 ]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def recuperar(mensagem: str, memorias: list[dict], k: int = 3) -> list[dict]:
    """Recuperação simples da V1 de evolução: casamento de gatilhos com a mensagem; top-k por intensidade × relevância.

    Relevância = fração dos gatilhos da memória presentes na mensagem (sem acento, por substring). A busca vetorial é da V2.
    Devolve cópias com ``relevancia`` e ``pontuacao``.
    """
    texto = " " + _norm(mensagem) + " "
    achadas = []
    for m in memorias:
        gat = [_norm(g).strip() for g in m["gatilhos"] if _norm(g).strip()]
        acertos = [g for g in gat if g in texto]
        if not acertos:
            continue
        rel = len(acertos) / len(gat)
        achadas.append({**m, "relevancia": round(rel, 3), "pontuacao": round(float(m["intensidade"]) * rel, 3), "acertos": acertos})
    achadas.sort(key=lambda m: (-m["pontuacao"], m["id"]))
    return achadas[:k]


def resumo_para_o_jev(acesas: list[dict]) -> dict:
    """Campos resumidos para o state do Jev (ele usa mal texto longo): memórias curtas e a carga emocional média."""
    if not acesas:
        return {}
    peso = sum(m["intensidade"] for m in acesas) or 1.0
    return {
        "memorias_acesas": [{"texto": m["texto"], "valencia": m["valencia"], "intensidade": m["intensidade"]} for m in acesas],
        "carga_emocional_das_memorias": round(sum(m["valencia"] * m["intensidade"] for m in acesas) / peso, 3),
    }
