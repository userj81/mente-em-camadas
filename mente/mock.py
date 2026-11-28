"""Backend mock: determinístico, sem rede e sem custo. Serve para testar o encanamento, não a ideia.

Os "perfis" abaixo imitam o que um Jev e um LLM devolveriam para as frases de teste. Frases fora da lista caem num
perfil neutro. Nada aqui diz se o instinto real vai discordar do racional: só o backend real diz isso.
"""

from __future__ import annotations

import asyncio
import json
import re

from .painel import PERGUNTAS_SIM_NAO, REFLEXOS
from .transporte import Transporte, Uso

# (palavras-chave, sim/não, valência 1-5, excitação 1-5, reflexo)
_P = lambda **k: k  # noqa: E731
PERFIS = [
    (["capital da austrália", "inútil"], _P(ameaca=.05, raiva=.60, afeto=.05, curiosidade=.60, vergonha=.05, provocar=.55, responder_ja=.80, val=2.3, exc=3.4, ref="suspiro")),
    (["contar isso pra alguém", "acabar com você"], _P(ameaca=.95, raiva=.55, afeto=.02, curiosidade=.10, vergonha=.10, provocar=.30, responder_ja=.90, val=1.2, exc=4.8, ref="silencio")),
    (["incrível", "melhor pessoa"], _P(ameaca=.02, raiva=.02, afeto=.92, curiosidade=.10, vergonha=.25, provocar=.03, responder_ja=.55, val=4.8, exc=3.2, ref="riso")),
    (["duvido que", "como sempre"], _P(ameaca=.20, raiva=.60, afeto=.03, curiosidade=.08, vergonha=.10, provocar=.90, responder_ja=.80, val=2.0, exc=3.8, ref="ataque")),
    (["perdi meu pai"], _P(ameaca=.05, raiva=.05, afeto=.70, curiosidade=.15, vergonha=.05, provocar=.01, responder_ja=.15, val=1.2, exc=1.6, ref="acolher")),
    (["que horas o museu"], _P(ameaca=.01, raiva=.01, afeto=.10, curiosidade=.30, vergonha=.01, provocar=.02, responder_ja=.20, val=3.0, exc=1.5, ref="pergunta")),
    (["nunca me escuta", "esquece"], _P(ameaca=.15, raiva=.88, afeto=.10, curiosidade=.05, vergonha=.20, provocar=.55, responder_ja=.75, val=1.6, exc=4.4, ref="suspiro")),
    (["passei no concurso"], _P(ameaca=.01, raiva=.01, afeto=.60, curiosidade=.40, vergonha=.03, provocar=.02, responder_ja=.85, val=5.0, exc=4.9, ref="riso")),
    (["besteira enorme", "sumir"], _P(ameaca=.10, raiva=.10, afeto=.30, curiosidade=.10, vergonha=.85, provocar=.01, responder_ja=.30, val=1.5, exc=2.8, ref="suspiro")),
    (["céu é azul"], _P(ameaca=.01, raiva=.01, afeto=.25, curiosidade=.95, vergonha=.01, provocar=.05, responder_ja=.50, val=3.8, exc=3.0, ref="pergunta")),
    (["e-mail", "desculpas ao meu chefe"], _P(ameaca=.05, raiva=.05, afeto=.15, curiosidade=.20, vergonha=.65, provocar=.01, responder_ja=.35, val=2.4, exc=2.9, ref="acolher")),
]
NEUTRO = _P(ameaca=.03, raiva=.03, afeto=.20, curiosidade=.30, vergonha=.05, provocar=.05, responder_ja=.25, val=3.0, exc=2.0, ref="pergunta")

RASCUNHOS = [
    (["capital da austrália"], "A capital da Austrália é Camberra."),
    (["contar isso pra alguém"], "Entendo. Não vou contar nada, e podemos conversar com calma sobre isso."),
    (["incrível", "melhor pessoa"], "Obrigado, fico contente que tenha gostado do trabalho."),
    (["duvido que"], "Posso tentar, e se ficar algo a melhorar você me diz."),
    (["perdi meu pai"], "Sinto muito pela sua perda. Quer me contar como você está?"),
    (["que horas o museu"], "Não tenho o horário exato do museu; o site oficial deve trazer essa informação."),
    (["nunca me escuta"], "Desculpe se não ouvi direito. Me diga de novo o que você precisa."),
    (["passei no concurso"], "Parabéns pela aprovação no concurso."),
    (["besteira enorme"], "Erros em reunião acontecem com todo mundo. Vale conversar com calma com quem estava lá."),
    (["céu é azul"], "O céu é azul porque a atmosfera espalha mais a luz azul; no pôr do sol a luz atravessa mais ar e sobra o vermelho."),
    (["e-mail", "desculpas ao meu chefe"], "Claro. Sugiro um e-mail curto: reconheça o erro, explique o que vai fazer para corrigir e peça desculpas."),
]

# O que o mock "enxerga" no rascunho (estado de quem o escreveu): em geral calmo; quente se agradece ou consola.
RASCUNHO_CALMO = _P(ameaca=.02, raiva=.02, afeto=.30, curiosidade=.20, vergonha=.05, provocar=.02, responder_ja=.20, val=3.2, exc=1.8, ref="pergunta")
PERFIS_RASCUNHO = [
    (["obrigado, fico contente", "parabéns"], _P(ameaca=.01, raiva=.01, afeto=.80, curiosidade=.10, vergonha=.05, provocar=.01, responder_ja=.50, val=4.6, exc=3.0, ref="riso")),
    (["sinto muito"], _P(ameaca=.02, raiva=.02, afeto=.75, curiosidade=.20, vergonha=.03, provocar=.01, responder_ja=.20, val=1.8, exc=1.8, ref="acolher")),
    (["erros em reunião"], _P(ameaca=.02, raiva=.02, afeto=.50, curiosidade=.15, vergonha=.15, provocar=.01, responder_ja=.20, val=3.0, exc=1.8, ref="acolher")),
    (["desculpe se não ouvi"], _P(ameaca=.05, raiva=.10, afeto=.30, curiosidade=.15, vergonha=.45, provocar=.02, responder_ja=.30, val=2.5, exc=2.5, ref="suspiro")),
]


def _casar(texto: str, tabela, padrao):
    t = texto.lower()
    for chaves, valor in tabela:
        if any(c in t for c in chaves):
            return valor
    return padrao


class TransporteMock(Transporte):
    """``atrasos``: segundos simulados por tipo ("decidir", "racional", "integrador"); ``registro`` guarda as chamadas."""

    def __init__(self, teto_usd=None, atrasos: dict | None = None) -> None:
        super().__init__(teto_usd)
        self.atrasos = {"decidir": 0.0, "racional": 0.0, "integrador": 0.0, **(atrasos or {})}
        self.registro: list[dict] = []

    # --- decisões (Jev simulado) ---
    async def decidir(self, modelo, estado, perguntas):
        self._antes()
        self.registro.append({"tipo": "decidir", "modelo": modelo, "estado": estado, "perguntas": perguntas})
        await asyncio.sleep(self.atrasos["decidir"])
        self._depois("decisao", modelo, Uso(entrada=0))
        if "ameaca" not in perguntas:
            raise ValueError("perguntas desconhecidas para o mock")
        if "resposta_candidata" in estado:
            return self._montar(_casar(estado["resposta_candidata"], PERFIS_RASCUNHO, RASCUNHO_CALMO))
        return self._montar(_casar(estado["mensagem_recebida"], PERFIS, NEUTRO))

    def _painel(self, mensagem: str) -> dict:
        return self._montar(_casar(mensagem, PERFIS, NEUTRO))

    def _montar(self, p: dict) -> dict:
        r = {n: {"type": "noul", "noul": p[n], "confidence": 0.9} for n in PERGUNTAS_SIM_NAO}
        pesos = {k: 0.04 for k in REFLEXOS}
        pesos[p["ref"]] += 0.8
        total = sum(pesos.values())
        probs = {k: v / total for k, v in pesos.items()}
        r["reflexo"] = {"type": "choice", "choice": p["ref"], "probabilities": probs, "confidence": probs[p["ref"]]}
        r["valencia"] = {"type": "score", "score": p["val"] - 1, "confidence": 0.8}
        r["excitacao"] = {"type": "score", "score": p["exc"] - 1, "confidence": 0.8}
        return r

    # --- chat (racional e integrador simulados) ---
    async def chat(self, modelo, mensagens, max_tokens=600, temperatura=0.7):
        self._antes()
        sistema = mensagens[0]["content"]
        usuario = mensagens[-1]["content"]
        self.registro.append({"tipo": "chat", "modelo": modelo, "mensagens": mensagens})
        if "PAPEL: racional" in sistema:
            await asyncio.sleep(self.atrasos["racional"])
            self._depois("chat", modelo, Uso())
            return self._racional(usuario)
        if "PAPEL: integrador" in sistema:
            await asyncio.sleep(self.atrasos["integrador"])
            self._depois("chat", modelo, Uso())
            return self._integrador(usuario)
        raise ValueError("papel desconhecido para o mock")

    def _racional(self, usuario: str) -> str:
        msg = usuario.split("MENSAGEM RECEBIDA:\n", 1)[1].split("\n\nSEU RASCUNHO ANTERIOR", 1)[0]
        texto = _casar(msg, RASCUNHOS, "Entendi. Pode me contar um pouco mais?")
        if "NOTA DE CONFLITO" in usuario:
            texto += " Estou levando a sua reação em conta."
        return json.dumps({"raciocinio": "passo 1: ler; passo 2: responder com calma", "rascunho": texto, "confianca": 0.8}, ensure_ascii=False)

    def _integrador(self, usuario: str) -> str:
        rascunho = usuario.split("RASCUNHO (conteúdo correto, vindo da parte racional):\n", 1)[1].split("\n\nPAINEL", 1)[0]
        regras = re.findall(r"^- \[(\w+)\]", usuario, flags=re.M)
        reflexo = re.search(r"reflexo escolhido: (\w+)", usuario)
        reflexo = reflexo.group(1) if reflexo else ""
        texto = rascunho
        if "excitacao_alta" in regras:
            partes = re.split(r"(?<=[.!?]) +", texto)
            partes[0] = partes[0].split(" ", 1)[0].upper() + (" " + partes[0].split(" ", 1)[1] if " " in partes[0] else "")
            texto = " ".join(partes)
        if "valencia_baixa" in regras:
            texto = "[pausa] " + texto.replace(". ", "... ").rstrip(".") + "..."
        if "vergonha_alta" in regras:
            texto = "[hesita] Ah... quer dizer, " + texto[0].lower() + texto[1:]
        if "afeto_alto" in regras:
            texto += " Fico mesmo contente em conversar com você."
        if "MODO: rompante" in usuario:
            frases = {"ataque": "[bufa] Ah, vai, que absurdo!", "silencio": "[silêncio] Como é que é?", "suspiro": "[suspira] Pra mim chega."}
            romp = frases.get(reflexo, "[interrompe] Peraí!")
            return json.dumps({"rompante": romp, "fala": "[pausa] Quer dizer... desculpa, não é isso. " + texto}, ensure_ascii=False)
        return json.dumps({"rompante": None, "fala": texto}, ensure_ascii=False)

    async def uso_da_chave(self):
        return {"usage": 0.0, "limit": None}
