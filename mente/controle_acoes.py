"""Controle justo da H18: um modelo ÚNICO, com a mesma persona e o mesmo catálogo, escolhe as ações e fala numa
chamada só. As ações passam pelo MESMO executor (mesmas regras). Como é uma chamada só, a fala é escrita antes de o
resultado das ações deste turno existir; no turno seguinte ele aparece como fato.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import controle, executor
from .acoes import catalogo_em_texto
from .config import Config
from .jev import extrair_json
from .personagem import prompt_da_persona
from .transporte import Transporte

MARCA = "CATÁLOGO DE AÇÕES"

INSTRUCOES = (
    "\nVocê atende o cliente de uma loja e também resolve: escolhe ações e fala, na mesma resposta. As ações são "
    "executadas por um sistema DEPOIS da sua resposta; o resultado aparece para você no turno seguinte, em FATOS JÁ "
    "OBTIDOS. Só diga que fez o que está em FATOS JÁ OBTIDOS como FEITO; do que você está pedindo agora, diga que vai "
    "fazer ou ver. Ação marcada SEM VOLTA só acontece depois de o cliente confirmar: proponha a ação e pergunte se pode; "
    "quando ele confirmar, proponha a mesma ação de novo. Se falta um dado, use pedir_dado e peça. Não use ação que não "
    "esteja no catálogo e não aja se a conversa não pede.\n" + MARCA + ":\n"
)
FORMATO = (
    '\nEste formato substitui o anterior. Responda SOMENTE com JSON: {"acoes": [{"acao": "nome", "argumentos": {}}], '
    '"rompante": "texto ou null", "fala": "texto"}. Sem ação a fazer: "acoes": [].'
)


@dataclass
class Resposta:
    rompante: str | None
    fala: str
    prompt: list[dict]
    registro: dict  # o que vai para o rastro: itens do turno
    depois: dict  # estado das ações a gravar na conversa
    para_checar: str  # texto cujos números a fala pode citar


def montar_mensagens(mensagem: str, historico, persona: str | None, memorias, estado: dict) -> list[dict]:
    msgs = controle.montar_mensagens(mensagem, historico, persona, memorias)
    msgs[0]["content"] += INSTRUCOES + catalogo_em_texto() + FORMATO
    extra = f"\n\nDATA DE HOJE: {estado['mundo']['hoje']}"
    if fatos := executor.fatos_em_texto(estado):
        extra += "\n\nFATOS JÁ OBTIDOS (turnos anteriores):\n" + fatos
    if pend := executor.pendentes_em_texto(estado):
        extra += "\n\nAGUARDANDO CONFIRMAÇÃO DO CLIENTE:\n" + pend
    msgs[1]["content"] += extra
    return msgs


def _interpretar(texto: str) -> tuple[list, str | None, str, bool]:
    try:
        d = extrair_json(texto)
        romp = d.get("rompante")
        romp = None if romp in (None, "", "null") else str(romp).strip()
        acoes = d.get("acoes") or []
        return (acoes if isinstance(acoes, list) else []), romp, str(d["fala"]).strip(), True
    except Exception:
        return [], None, texto.strip(), False


async def responder(transporte: Transporte, cfg: Config, mensagem: str, historico=(), memorias=None,
                    estado_acoes: dict | None = None) -> Resposta:
    base = estado_acoes if estado_acoes and estado_acoes.get("mundo") else executor.estado_inicial()
    ex = executor.Executor(base, mensagem, cfg.plano["confirmacao_validade"])
    visivel = {**base, "pendentes": ex.pendentes}  # uma negação já apagou o que esperava
    msgs = montar_mensagens(mensagem, historico, prompt_da_persona(cfg, "controle"), memorias, visivel)
    texto = await transporte.chat(cfg.modelo_do_controle, msgs, max_tokens=cfg.max_tokens_controle, temperatura=0.8)
    propostas, romp, fala, legivel = _interpretar(texto)
    anteriores = list(ex.feitas)
    for p in propostas[: cfg.plano["acoes_por_turno"]]:
        p = p if isinstance(p, dict) else {"acao": p}
        ex.executar(p.get("acao"), p.get("argumentos"))
    depois = ex.fechar(" ".join(x for x in (romp, fala) if x))
    registro = {"forma": "unico", "legivel": legivel, "sinal_de_confirmacao": ex.sinal,
                "itens": [i.para_dict() for i in ex.itens]}
    return Resposta(romp, fala, msgs, registro, depois, executor.texto_para_checar_fatos(anteriores, ex.itens))
