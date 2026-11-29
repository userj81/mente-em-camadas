"""Memória viva (``memorias_busca = "vetorial"``): a busca é por sentido, e o Jev escolhe o que importa agora.

1. As memórias da persona (texto e gatilhos) e a mensagem viram vetores; as ``memorias_candidatos`` (6) mais próximas
   por cosseno são os candidatos.
2. O Jev recebe a mensagem e os candidatos numa pergunta de ESCOLHA, com a opção "nenhuma". As notas formam um simplex.
3. Passam no máximo ``memorias_max`` (2) candidatos com nota >= ``memorias_limiar``.

Por que escolha, e não um sim/não por candidato em paralelo: o estudo do projeto mostra que o sim/não do Jev infla o
"sim" porque cada pergunta é respondida isolada (média de P(sim) de 0,209 contra taxa real de 0,041), e separar em
chamadas mantém esse isolamento, a seis vezes o número de chamadas. A escolha põe os candidatos em competição e foi o
tipo de pergunta mais bem calibrado na avaliação independente (erro de calibração de 0,028).

O Jev não vê rascunho nem painel: só a mensagem, o resumo do histórico e os candidatos.
"""

from __future__ import annotations

from .config import Config
from .erros import ErroMente
from .instinto import resumir_historico
from .jev import consultar
from .transporte import Transporte
from .vetores import cosseno

NENHUMA = "nenhuma"
INSTRUCAO = (
    "Qual destas lembranças da pessoa que recebe a mensagem importa agora, a ponto de mudar como ela reage? "
    "Se nenhuma tiver a ver com a mensagem, escolha 'nenhuma'."
)


def texto_para_embedar(m: dict) -> str:
    gatilhos = ", ".join(m.get("gatilhos", []))
    return m["texto"] + (f" Assuntos: {gatilhos}." if gatilhos else "")


async def candidatas(transporte: Transporte, cfg: Config, mensagem: str) -> list[dict]:
    """As ``memorias_candidatos`` memórias mais próximas da mensagem, com o campo ``cosseno``."""
    banco = cfg.memorias_banco
    if not banco:
        return []
    vet = await transporte.embedar(cfg.modelo_embedding, [mensagem] + [texto_para_embedar(m) for m in banco])
    perto = [{**m, "cosseno": round(cosseno(vet[0], v), 4)} for m, v in zip(banco, vet[1:])]
    perto.sort(key=lambda m: (-m["cosseno"], m["id"]))
    return perto[: cfg.memorias_candidatos]


def pergunta(cands: list[dict]) -> dict:
    criterios = {m["id"]: f"({m['quando']}) {m['texto']}" for m in cands}
    criterios[NENHUMA] = "Nenhuma dessas lembranças tem a ver com o que a mensagem traz agora."
    return {"memoria": {"type": "choice", "instructions": INSTRUCAO, "criteria": criterios}}


async def escolher(transporte: Transporte, cfg: Config, mensagem: str, historico=()) -> tuple[list[dict], dict]:
    """Devolve (memórias escolhidas, rastro). Cada escolhida traz ``relevancia`` (cosseno) e ``pontuacao`` (nota do Jev)."""
    cands = await candidatas(transporte, cfg, mensagem)
    rastro = {"modo": "vetorial", "candidatas": [], "nenhuma": None, "limiar": cfg.memorias_limiar, "escolhidas": [], "origem": None}
    if not cands:
        return [], rastro
    estado = {"mensagem_recebida": mensagem, **resumir_historico(historico)}
    respostas, origem = await consultar(
        transporte, cfg.modelo_instinto, estado, pergunta(cands),
        fallback_llm=cfg.fallback_llm, modelo_fallback=cfg.modelo_fallback,
    )
    r = respostas.get("memoria") or {}
    probs = r.get("probabilities") or ({r["choice"]: r.get("confidence", 1.0)} if r.get("choice") else None)
    if not probs:
        raise ErroMente("o Jev não respondeu à escolha de memória")
    notas = {m["id"]: float(probs.get(m["id"], 0.0)) for m in cands}
    passam = sorted((m for m in cands if notas[m["id"]] >= cfg.memorias_limiar),
                    key=lambda m: (-notas[m["id"]], -m["cosseno"], m["id"]))[: cfg.memorias_max]
    escolhidas = [{**m, "relevancia": m["cosseno"], "pontuacao": round(notas[m["id"]], 4)} for m in passam]
    rastro.update(
        candidatas=[{"id": m["id"], "texto": m["texto"], "cosseno": m["cosseno"], "nota": round(notas[m["id"]], 4)} for m in cands],
        nenhuma=round(float(probs.get(NENHUMA, 0.0)), 4), escolhidas=[m["id"] for m in escolhidas], origem=origem,
    )
    return escolhidas, rastro
