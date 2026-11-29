"""Único módulo que conhece o formato do Jev (TypeSafe, via OpenRouter) e o fallback por LLM comum.

Formato confirmado na documentação do OpenRouter (28/11/2026; o caminho é "alpha" e pode mudar):
  requisição: {"model", "state", "questions": {nome: {"type": "noul|choice|score", "instructions", "criteria"?}}}
  resposta:   {"answers": {nome: {"type", "noul" | "choice"+"probabilities" | "score"+"probabilities", "confidence"}},
               "usage": {"input_tokens", "output_tokens", "cost"}}
O caminho HTTP fica em ``transporte._TransporteHttp.caminho_decisoes`` (variável MENTE_JEV_CAMINHO).

Fallback (``origem == "fallback_llm"``): se o Jev não responde como esperado, um LLM comum recebe as mesmas
perguntas e devolve JSON de probabilidades, convertido para o mesmo formato. É uma aproximação, não o Jev.
"""

from __future__ import annotations

import json
import re

from typing import TYPE_CHECKING

from .erros import ErroMente, JevIndisponivel

if TYPE_CHECKING:
    from .transporte import Transporte

# Dois caminhos documentados, mesmo corpo e mesma resposta (docs do OpenRouter, 28/11/2026):
#   POST /api/v1/systemone   (padrão aqui: relativo à base /api/v1, serve openrouter direto e proxies)
#   POST /api/alpha/decisions (caminho "alpha"; só no openrouter direto)
# Troca por MENTE_JEV_CAMINHO ("/systemone" ou "/alpha/decisions"). Tipos de pergunta: choice, noul
# (probabilidade de sim) e score (2 a 10 níveis); box (imagem) não é usado.
CAMINHO_PADRAO = "/systemone"


def caminho() -> str:
    import os

    return os.environ.get("MENTE_JEV_CAMINHO", CAMINHO_PADRAO)


def url_do_caminho(base: str, cam: str) -> str:
    """``base`` termina em /api/v1; o caminho alpha mora em /api/alpha."""
    if cam.startswith("/alpha"):
        return base.removesuffix("/v1") + cam
    return base + cam


def montar_requisicao(modelo: str, estado, perguntas: dict) -> dict:
    return {"model": modelo, "state": estado, "questions": perguntas}


def interpretar_resposta(resp: dict) -> dict:
    respostas = resp.get("answers")
    if not isinstance(respostas, dict):
        raise JevIndisponivel("resposta sem o campo 'answers'")
    for nome, r in respostas.items():
        if r.get("type") == "refusal":
            raise JevIndisponivel(f"o Jev recusou a pergunta {nome!r}")
    return respostas


async def consultar(
    transporte: "Transporte",
    modelo: str,
    estado,
    perguntas: dict,
    *,
    fallback_llm: bool = True,
    modelo_fallback: str = "",
    forcar_fallback: bool = False,
) -> tuple[dict, str]:
    """Devolve (answers, origem), com origem "jev" ou "fallback_llm"."""
    if not forcar_fallback:
        try:
            return await transporte.decidir(modelo, estado, perguntas), "jev"
        except JevIndisponivel:
            if not fallback_llm:
                raise
    return await _fallback_por_llm(transporte, modelo_fallback, estado, perguntas), "fallback_llm"


def _prompt_fallback(estado, perguntas: dict) -> list[dict]:
    desc = []
    for nome, q in perguntas.items():
        linha = f'- "{nome}" ({q["type"]}): {q["instructions"]}'
        crit = q.get("criteria")
        if isinstance(crit, dict):
            linha += "\n    opções: " + "; ".join(f"{k} = {v}" for k, v in crit.items())
        elif isinstance(crit, list):
            linha += "\n    níveis (índice a partir de 0): " + " | ".join(f"{i}: {c}" for i, c in enumerate(crit))
        desc.append(linha)
    sistema = (
        "Você é um classificador rápido de intuição. Responda SOMENTE com um objeto JSON, sem texto extra. "
        'Para cada pergunta "noul", devolva um número de 0 a 1 (probabilidade de ser verdadeiro). '
        'Para "choice", devolva um objeto {opção: probabilidade} somando 1. '
        'Para "score", devolva um objeto {"0": p, "1": p, ...} somando 1, com um índice por nível.'
    )
    usuario = "ESTADO:\n" + json.dumps(estado, ensure_ascii=False, indent=1) + "\n\nPERGUNTAS:\n" + "\n".join(desc)
    return [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]


def extrair_json(texto: str) -> dict:
    """Tira cerca de markdown e pega o primeiro objeto JSON do texto."""
    texto = re.sub(r"^```(?:json)?|```$", "", texto.strip(), flags=re.M).strip()
    ini, fim = texto.find("{"), texto.rfind("}")
    if ini < 0 or fim <= ini:
        raise ErroMente(f"sem JSON na resposta: {texto[:120]!r}")
    return json.loads(texto[ini : fim + 1])


async def _fallback_por_llm(transporte: "Transporte", modelo: str, estado, perguntas: dict) -> dict:
    texto = await transporte.chat(modelo, _prompt_fallback(estado, perguntas), max_tokens=700, temperatura=0.0)
    bruto = extrair_json(texto)
    respostas: dict = {}
    for nome, q in perguntas.items():
        v = bruto.get(nome)
        if v is None:
            raise ErroMente(f"fallback sem resposta para {nome!r}")
        if q["type"] == "noul":
            respostas[nome] = {"type": "noul", "noul": float(v), "confidence": 0.5}
        elif q["type"] == "choice":
            probs = {str(k): float(p) for k, p in v.items()}
            respostas[nome] = {"type": "choice", "choice": max(probs, key=probs.get), "probabilities": probs, "confidence": max(probs.values())}
        else:
            probs = {str(k): float(p) for k, p in v.items()}
            total = sum(probs.values()) or 1.0
            media = sum(int(k) * p for k, p in probs.items()) / total
            respostas[nome] = {"type": "score", "score": media, "probabilities": probs, "confidence": max(probs.values())}
    return respostas
