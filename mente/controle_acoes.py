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


INSTRUCOES_CICLO = (
    "\nVocê atende o cliente de uma loja e resolve usando ferramentas DENTRO DO MESMO TURNO (ciclo ReAct): "
    "se precisar consultar ou agir agora, devolva as ações em \"acoes\" e deixe \"fala\": \"\". "
    "O sistema executará imediatamente e voltará para você no mesmo turno com os RESULTADOS DESTE TURNO. "
    "Quando já tiver todos os fatos e ações concluídas (ou precisar perguntar/pedir confirmação ao cliente), "
    "devolva \"acoes\": [] e escreva a resposta final ao cliente em \"fala\". "
    "Só diga que fez o que está como FEITO; nunca invente números, preços ou datas. "
    "Ação marcada SEM VOLTA só acontece depois de o cliente confirmar explicitamente: peça confirmação em \"fala\" "
    "(ou proponha para registrar a pendência) e só execute depois que ele confirmar. "
    "Se faltar um dado do cliente, peça em \"fala\" (ou use pedir_dado). Não invente ações fora do catálogo.\n" + MARCA + ":\n"
)
FORMATO_CICLO = (
    '\nEste formato substitui o anterior. Responda SOMENTE com JSON: '
    '{"acoes": [{"acao": "nome", "argumentos": {}}], "rompante": "texto ou null", "fala": "texto"}. '
    'Para chamar ferramentas agora e receber o resultado neste mesmo turno, preencha "acoes" e deixe "fala": "". '
    'Para responder ao cliente agora, envie "acoes": [] e preencha "fala".'
)


def montar_mensagens_ciclo(mensagem: str, historico, persona: str | None, memorias, estado: dict,
                           resultados_turno: str = "", forcar_fala: bool = False) -> list[dict]:
    msgs = controle.montar_mensagens(mensagem, historico, persona, memorias)
    msgs[0]["content"] += INSTRUCOES_CICLO + catalogo_em_texto() + FORMATO_CICLO
    extra = f"\n\nDATA DE HOJE: {estado['mundo']['hoje']}"
    if fatos := executor.fatos_em_texto(estado):
        extra += "\n\nFATOS JÁ OBTIDOS:\n" + fatos
    if pend := executor.pendentes_em_texto(estado):
        extra += "\n\nAGUARDANDO CONFIRMAÇÃO DO CLIENTE:\n" + pend
    if resultados_turno:
        extra += "\n\nRESULTADOS DAS AÇÕES DESTE TURNO ATÉ AQUI:\n" + resultados_turno
    if forcar_fala:
        extra += '\n\nAGORA RESPONDA AO CLIENTE: devolva "acoes": [] e escreva a "fala" final com base nos resultados acima.'
    msgs[1]["content"] += extra
    return msgs


async def responder_ciclo(transporte: Transporte, cfg: Config, mensagem: str, historico=(), memorias=None,
                          estado_acoes: dict | None = None) -> Resposta:
    """Controle ReAct justo: o modelo único pode agir em ciclo e ver resultados DENTRO do mesmo turno antes de falar."""
    base = estado_acoes if estado_acoes and estado_acoes.get("mundo") else executor.estado_inicial()
    ex = executor.Executor(base, mensagem, cfg.plano["confirmacao_validade"])
    anteriores = list(ex.feitas)
    persona = prompt_da_persona(cfg, "controle")
    passos_max = max(1, int(cfg.plano.get("passos_max", 4)))
    temp = float(cfg.plano.get("temperatura", 0.8))
    passos_log: list[dict] = []
    romp, fala, legivel = None, "", True
    msgs: list[dict] = []

    for passo in range(1, passos_max + 2):
        forcar = passo > passos_max
        visivel = {"mundo": ex.mundo, "turno": ex.turno, "pendentes": ex.pendentes, "feitas": ex.feitas}
        res_txt = executor.resultados_em_texto(ex.itens)
        msgs = montar_mensagens_ciclo(mensagem, historico, persona, memorias, visivel, res_txt, forcar_fala=forcar)
        texto = await transporte.chat(cfg.modelo_do_controle, msgs, max_tokens=cfg.max_tokens_controle, temperatura=temp)
        propostas, r_p, f_p, leg_p = _interpretar(texto)
        legivel = legivel and leg_p
        if forcar or not propostas:
            romp, fala = r_p, f_p
            passos_log.append({"passo": passo, "propostas": [], "final": True})
            break
        itens_passo = []
        for p in propostas[: cfg.plano["acoes_por_turno"]]:
            p = p if isinstance(p, dict) else {"acao": p}
            it = ex.executar(p.get("acao"), p.get("argumentos"))
            if it is not None:
                itens_passo.append(it)
        passos_log.append({
            "passo": passo,
            "propostas": [p.get("acao") if isinstance(p, dict) else str(p) for p in propostas],
            "itens": [i.para_dict() for i in itens_passo],
        })
        # Se alguma ação pediu dado ou bloqueou aguardando confirmação e o modelo já trouxe fala útil, ainda dá um passo
        # final com forcar_fala se fala veio vazia, ou segue o ciclo normal para ele formular a fala vendo os resultados!
        if f_p and all(i.acao == "pedir_dado" for i in itens_passo):
            romp, fala = r_p, f_p
            break
        if not itens_passo:
            romp, fala = r_p, f_p
            break

    depois = ex.fechar(" ".join(x for x in (romp, fala) if x))
    registro = {"forma": "unico_ciclo", "legivel": legivel, "sinal_de_confirmacao": ex.sinal,
                "passos": passos_log, "itens": [i.para_dict() for i in ex.itens]}
    return Resposta(romp, fala, msgs, registro, depois, executor.texto_para_checar_fatos(anteriores, ex.itens))


async def responder(transporte: Transporte, cfg: Config, mensagem: str, historico=(), memorias=None,
                    estado_acoes: dict | None = None) -> Resposta:
    if cfg.plano["forma"] == "unico_ciclo":
        return await responder_ciclo(transporte, cfg, mensagem, historico, memorias, estado_acoes)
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
