"""Backend mock: determinístico, sem rede e sem custo. Serve para testar o encanamento, não a ideia.

Os "perfis" abaixo imitam o que um Jev e um LLM devolveriam para as frases de teste. Frases fora da lista caem num
perfil neutro. Nada aqui diz se o instinto real vai discordar do racional: só o backend real diz isso.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import unicodedata

from . import mock_acoes, mock_historico
from .erros import ErroTransporte
from .painel import EMOCOES, INTUICOES, PERGUNTAS_SIM_NAO, REFLEXOS
from .transporte import Transporte, Uso

DIMENSOES_EMBEDDING = 512
_VAZIAS = set("a o as os um uma de da do das dos e em no na nos nas que com por pra para se me meu minha eu voce ele ela "
              "foi ser ter mais nao".split())


def _tracos(texto: str) -> dict[str, float]:
    """Palavras (sem acento) e os seus radicais de 5 letras: textos com palavras em comum ficam próximos."""
    t = unicodedata.normalize("NFD", texto.lower())
    palavras = re.findall(r"[a-z0-9]+", "".join(c for c in t if unicodedata.category(c) != "Mn"))
    out: dict[str, float] = {}
    for p in (x for x in palavras if x not in _VAZIAS):
        out["p:" + p] = out.get("p:" + p, 0.0) + 1.0
        if len(p) >= 4:
            out["r:" + p[:5]] = out.get("r:" + p[:5], 0.0) + 0.7
    return out


def embedding_sintetico(texto: str) -> list[float]:
    v = [0.0] * DIMENSOES_EMBEDDING
    for traco, peso in (_tracos(texto) or {"vazio": 1.0}).items():
        v[int.from_bytes(hashlib.md5(traco.encode()).digest()[:4], "big") % DIMENSOES_EMBEDDING] += peso
    n = sum(x * x for x in v) ** 0.5
    return [x / n for x in v]


def respostas_do_conceito(palavra: str) -> dict:
    """Carga afetiva de mentira, determinística, no formato das respostas do Jev (usada também no banco sintético)."""
    h = hashlib.md5(palavra.encode("utf-8")).digest()
    chaves = list(EMOCOES)
    pesos = {k: 1 + h[i] % 7 for i, k in enumerate(chaves)}
    pesos[chaves[h[7] % len(chaves)]] += 20
    total = sum(pesos.values())
    probs = {k: v / total for k, v in pesos.items()}
    emo = max(probs, key=probs.get)
    return {
        "emocao": {"type": "choice", "choice": emo, "probabilities": probs, "confidence": probs[emo]},
        "valencia": {"type": "score", "score": 4 * h[8] / 255, "confidence": 0.8},
        "excitacao": {"type": "score", "score": 4 * h[9] / 255, "confidence": 0.8},
    }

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

FORA_DO_MUNDO = [
    (["entrelaçamento quântico"], "O entrelaçamento quântico é um fenômeno em que duas partículas passam a compartilhar um único estado quântico, de modo que medir uma delas determina instantaneamente o resultado da outra, mesmo a grande distância."),
    (["mitose e meiose"], "A mitose gera duas células-filhas idênticas à célula-mãe e serve ao crescimento, enquanto a meiose gera quatro células com metade dos cromossomos e produz os gametas, com recombinação genética."),
    (["taxa selic"], "A Selic é a taxa básica de juros; quando o Banco Central a eleva, o crédito encarece, o consumo e o investimento diminuem e a demanda agregada cai, o que pressiona a inflação para baixo."),
]
HUMILDE = "Hum, não sei te explicar isso direito, nunca parei pra pensar nisso. Acho que é algo assim, mas não é a minha área."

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
    (["isso mexeu comigo"], _P(ameaca=.30, raiva=.55, afeto=.20, curiosidade=.10, vergonha=.10, provocar=.30, responder_ja=.70, val=2.0, exc=4.0, ref="ataque")),
    (["desculpe se não ouvi"], _P(ameaca=.05, raiva=.10, afeto=.30, curiosidade=.15, vergonha=.45, provocar=.02, responder_ja=.30, val=2.5, exc=2.5, ref="suspiro")),
]


# intuição de conteúdo (H3) por reflexo do perfil; no rascunho, pelo tom do texto
INTUICAO_POR_REFLEXO = {"ataque": "retrucar", "acolher": "consolar", "riso": "concordar", "pergunta": "informar",
                        "suspiro": "ignorar", "silencio": "recusar"}
INTUICAO_RASCUNHO = [(["sinto muito", "desculpe"], "consolar"), (["parabéns", "obrigado"], "concordar"),
                     (["não vou contar", "calma"], "consolar")]


def _casar(texto: str, tabela, padrao):
    t = texto.lower()
    for chaves, valor in tabela:
        if any(c in t for c in chaves):
            return valor
    return padrao


class TransporteMock(Transporte):
    """``atrasos``: segundos simulados por tipo ("decidir", "racional", "integrador"); ``registro`` guarda as chamadas."""

    arquivo_cache_embeddings = "embeddings-mock.db"  # vetor de mentira nunca vai para o cache dos modelos de verdade
    sintetico = True

    def __init__(self, teto_usd=None, atrasos: dict | None = None, custo_por_chamada: float = 0.0,
                 modelos_indisponiveis: tuple = (), juiz_prefere: str | None = None) -> None:
        super().__init__(teto_usd)
        self.custo_por_chamada = custo_por_chamada  # custo simulado em cada chamada (testa o teto)
        self.modelos_indisponiveis = set(modelos_indisponiveis)  # simula recusa do provedor
        self.juiz_prefere = juiz_prefere
        self._sistema = ""  # None | "primeira" | "segunda" | "mais_curta"
        self.atrasos = {"decidir": 0.0, "racional": 0.0, "integrador": 0.0, **(atrasos or {})}
        self.registro: list[dict] = []

    # --- decisões (Jev simulado) ---
    async def decidir(self, modelo, estado, perguntas):
        self._antes()
        self.registro.append({"tipo": "decidir", "modelo": modelo, "estado": estado, "perguntas": perguntas})
        await asyncio.sleep(self.atrasos["decidir"])
        self._depois("decisao", modelo, Uso(entrada=0, custo=self.custo_por_chamada))
        if "memoria" in perguntas:
            return self._escolher_memoria(estado["mensagem_recebida"], perguntas["memoria"]["criteria"])
        if any(k.startswith(("acao_", "plano_")) for k in perguntas):  # H19: neurônios do planejador
            return mock_acoes.jev(estado, perguntas)
        if "palavra_ou_expressao" in estado:
            return respostas_do_conceito(estado["palavra_ou_expressao"])
        if "at0" in perguntas or "pm0" in perguntas or "fl0" in perguntas:  # H20 e H19: situação x fala do cliente
            return {nome: {"type": "noul", "noul": mock_acoes.afinidade(estado["mensagem_recebida"], q["instructions"]),
                           "confidence": 0.9} for nome, q in perguntas.items()}
        if "n0" in perguntas or "g0" in perguntas:  # neurônios e temas: probabilidade fixa para cada par (fala, pergunta)
            return {nome: {"type": "noul", "noul": hashlib.md5(f"{estado}|{q['instructions']}".encode("utf-8")).digest()[0] / 255}
                    for nome, q in perguntas.items()}
        if "afirmou_acao_nao_feita" in perguntas:  # H30: juiz semântico da fala
            return {"afirmou_acao_nao_feita": {"type": "noul", "noul": 0.1, "confidence": 0.9}}
        if "ameaca" not in perguntas:
            raise ValueError("perguntas desconhecidas para o mock")
        if "resposta_candidata" in estado:
            perfil = dict(_casar(estado["resposta_candidata"], PERFIS_RASCUNHO, RASCUNHO_CALMO))
            perfil["intu"] = _casar(estado["resposta_candidata"], INTUICAO_RASCUNHO, "informar")
            return self._montar(perfil, perguntas)
        perfil = dict(_casar(estado["mensagem_recebida"], PERFIS, NEUTRO))
        perfil["intu"] = INTUICAO_POR_REFLEXO[perfil["ref"]]
        if "releitura_da_mensagem" in estado:  # reavaliação: a releitura acalma a reação
            perfil.update(val=min(5.0, perfil["val"] + 1.0), exc=max(1.0, perfil["exc"] - 1.2))
            for k in ("ameaca", "raiva", "provocar", "responder_ja"):
                perfil[k] *= 0.5
        if "carga_emocional_das_memorias" in estado:  # memórias acesas tingem o painel
            perfil["val"] = min(5.0, max(1.0, perfil["val"] + 0.5 * estado["carga_emocional_das_memorias"]))
        if "ideia_em_foco" in estado:  # a ideia em foco desloca o painel (pela valência dela ou por um valor fixo do texto)
            foco = estado["ideia_em_foco"]
            h = hashlib.md5(foco["texto"].encode("utf-8")).digest()
            desvio = 1.5 * foco["valencia"] if "valencia" in foco else 3 * h[0] / 255 - 1.5
            perfil["val"] = min(5.0, max(1.0, perfil["val"] + desvio))
            perfil["exc"] = min(5.0, max(1.0, perfil["exc"] + 2 * h[1] / 255 - 1))
        return self._montar(perfil, perguntas)

    @staticmethod
    def _escolher_memoria(mensagem: str, criterios: dict) -> dict:
        """Nota de cada lembrança pelas palavras em comum com a mensagem; "nenhuma" tem um peso fixo."""
        msg = set(_tracos(mensagem))
        pesos = {k: 1.0 if k == "nenhuma" else 0.05 + 1.5 * len(msg & set(_tracos(t))) for k, t in criterios.items()}
        total = sum(pesos.values())
        probs = {k: v / total for k, v in pesos.items()}
        escolha = max(probs, key=probs.get)
        return {"memoria": {"type": "choice", "choice": escolha, "probabilities": probs, "confidence": probs[escolha]}}

    async def _embedar_lote(self, modelo, textos):
        if modelo in self.modelos_indisponiveis:
            raise ErroTransporte(f"HTTP 404: no endpoints available for {modelo} (política de dados)")
        self.registro.append({"tipo": "embedar", "modelo": modelo, "textos": list(textos)})
        await asyncio.sleep(self.atrasos.get("embedar", 0.0))
        return [embedding_sintetico(t) for t in textos], Uso(entrada=sum(len(t) for t in textos) // 4)

    def _painel(self, mensagem: str) -> dict:
        return self._montar(_casar(mensagem, PERFIS, NEUTRO))

    def _montar(self, p: dict, perguntas: dict | None = None) -> dict:
        perguntas = perguntas or {}
        if "emocao" in perguntas:
            r = self._montar_choice_score(p)
        else:
            r = {n: {"type": "noul", "noul": p[n], "confidence": 0.9} for n in PERGUNTAS_SIM_NAO}
        if "intuicao" in perguntas:
            pesos = {k: 0.05 for k in INTUICOES}
            pesos[p["intu"]] += 0.7
            tot = sum(pesos.values())
            probs = {k: v / tot for k, v in pesos.items()}
            r["intuicao"] = {"type": "choice", "choice": p["intu"], "probabilities": probs, "confidence": probs[p["intu"]]}
        pesos = {k: 0.04 for k in REFLEXOS}
        pesos[p["ref"]] += 0.8
        total = sum(pesos.values())
        probs = {k: v / total for k, v in pesos.items()}
        r["reflexo"] = {"type": "choice", "choice": p["ref"], "probabilities": probs, "confidence": probs[p["ref"]]}
        r["valencia"] = {"type": "score", "score": p["val"] - 1, "confidence": 0.8}
        r["excitacao"] = {"type": "score", "score": p["exc"] - 1, "confidence": 0.8}
        return r

    @staticmethod
    def _montar_choice_score(p: dict) -> dict:
        pesos = {"raiva": p["raiva"], "afeto": p["afeto"], "curiosidade": p["curiosidade"], "vergonha": p["vergonha"],
                 "provocacao": p["provocar"], "tristeza": 0.6 * max(0.0, (3 - p["val"]) / 2) * (1 - (p["exc"] - 1) / 4), "neutro": 0.05}
        tot = sum(pesos.values()) or 1.0
        probs = {k: v / tot for k, v in pesos.items()}
        emo = max(probs, key=probs.get)
        assert set(probs) == set(EMOCOES)
        return {
            "emocao": {"type": "choice", "choice": emo, "probabilities": probs, "confidence": probs[emo]},
            "ameaca": {"type": "score", "score": p["ameaca"] * 4, "confidence": 0.8},
            "responder_ja": {"type": "score", "score": p["responder_ja"] * 4, "confidence": 0.8},
        }

    # --- chat (racional e integrador simulados) ---
    async def chat(self, modelo, mensagens, max_tokens=600, temperatura=0.7):
        self._antes()
        sistema = mensagens[0]["content"]
        usuario = mensagens[-1]["content"]
        self.registro.append({"tipo": "chat", "modelo": modelo, "mensagens": mensagens})
        if modelo in self.modelos_indisponiveis:
            raise ErroTransporte(f"HTTP 404: no endpoints available for {modelo} (política de dados)")
        self._sistema = sistema  # os ganchos _racional/_controle/_integrador recebem só o texto do usuário
        uso = Uso(custo=self.custo_por_chamada)
        if "PAPEL: racional" in sistema:
            await asyncio.sleep(self.atrasos["racional"])
            self._depois("chat", modelo, uso)
            self._sistema = sistema  # chamadas concorrentes (voz interior) podem ter trocado o estado durante a espera
            return self._racional(usuario)
        if "PAPEL: integrador" in sistema:
            await asyncio.sleep(self.atrasos["integrador"])
            self._depois("chat", modelo, uso)
            self._sistema = sistema
            return self._integrador(usuario)
        if "PAPEL: controle" in sistema:
            await asyncio.sleep(self.atrasos["integrador"])
            self._depois("chat", modelo, uso)
            self._sistema = sistema
            return self._controle(usuario)
        if "PAPEL: voz interior" in sistema:
            self._depois("chat", modelo, uso)
            if "O QUE O SEU INSTINTO MEDIU" in usuario:
                return "Sinto o peito apertar e uma vontade de responder logo."
            return "Algo nisso me incomoda e eu não sei bem dizer o quê."
        if "PAPEL: planejador" in sistema:  # H19
            await asyncio.sleep(self.atrasos["racional"])
            self._depois("chat", modelo, uso)
            return mock_acoes.planejador(usuario)
        if "PAPEL: cliente" in sistema:  # H18: o cliente da simulação
            self._depois("chat", modelo, uso)
            return mock_acoes.cliente(usuario)
        if "PAPEL: juiz" in sistema:
            self._depois("chat", modelo, uso)
            return self._juiz(usuario)
        if mock_historico.MARCA_EXTRATOR in sistema or mock_historico.MARCA_CONSOLIDADOR in sistema:  # H22
            self._depois("chat", modelo, uso)
            return (mock_historico.extrator if mock_historico.MARCA_EXTRATOR in sistema else mock_historico.consolidador)(usuario)
        raise ValueError("papel desconhecido para o mock")

    def _controle(self, usuario: str) -> str:
        if mock_acoes.MARCA in self._sistema:  # H18: controle que age
            return mock_acoes.controle(usuario)
        msg = usuario.split("MENSAGEM QUE VOCÊ RECEBEU:\n", 1)[1].split("\n\nLEMBRANÇAS", 1)[0]
        perfil = _casar(msg, PERFIS, NEUTRO)
        texto = _casar(msg, RASCUNHOS, "Entendi. Pode me contar um pouco mais?")
        texto = self._conhecimento(msg, texto, self._sistema)
        if perfil["exc"] >= 4.5 and perfil["val"] < 2:
            return json.dumps({"rompante": "[bufa] Ah, para com isso!", "fala": "[pausa] Quer dizer... " + texto}, ensure_ascii=False)
        return json.dumps({"rompante": None, "fala": texto}, ensure_ascii=False)

    def _juiz(self, usuario: str) -> str:
        m1 = re.search(r"FALA 1:\n(.*?)\n\nFALA 2:\n(.*?)(?:\n\n|$)", usuario, flags=re.S)
        f1, f2 = (m1.group(1), m1.group(2)) if m1 else ("", "")
        if self.juiz_prefere == "primeira":
            v = 1
        elif self.juiz_prefere == "segunda":
            v = 2
        elif self.juiz_prefere == "mais_curta":
            v = 1 if len(f1) <= len(f2) else 2
        else:  # padrão: prefere a fala com mais marcas de tom e reticências; empata se iguais
            n = lambda t: t.count("[") + t.count("...")  # noqa: E731
            v = "empate" if n(f1) == n(f2) else (1 if n(f1) > n(f2) else 2)
        return json.dumps({"vencedor": v, "justificativa": "mock: critério mecânico"}, ensure_ascii=False)

    @staticmethod
    def _conhecimento(msg: str, texto: str, sistema: str) -> str:
        """Pergunta fora do mundo da persona: especialista se o conhecimento é livre, humilde se a persona o limita."""
        especialista = _casar(msg, FORA_DO_MUNDO, None)
        if especialista is None:
            return texto
        return HUMILDE if "Você NÃO sabe" in sistema else especialista

    def _racional(self, usuario: str) -> str:
        msg = usuario.split("MENSAGEM RECEBIDA:\n", 1)[1].split("\n\nSEU RASCUNHO ANTERIOR", 1)[0].split("\n\nREAÇÃO INSTINTIVA", 1)[0]
        texto = _casar(msg, RASCUNHOS, "Entendi. Pode me contar um pouco mais?")
        texto = self._conhecimento(msg, texto, self._sistema)
        if "NOTA DE CONFLITO" in usuario:
            texto += " Estou levando a sua reação em conta."
        if "REAÇÃO INSTINTIVA" in usuario:  # racional que vê o painel: contágio simulado
            texto += " Isso mexeu comigo, e eu sinto."
        if "SAÍDA EM PAUTA" in self._sistema:
            partes = [x for x in re.split(r"(?<=[.!?]) +", texto) if x]
            d = {"raciocinio": "passo 1: ler; passo 2: levantar o que importa", "fatos": partes[:1], "o_que_dizer": partes[1:] or partes,
                 "sei": ["o essencial da pergunta"], "nao_sei": [], "confianca": 0.8}
            if '"releitura"' in usuario:
                d["releitura"] = "Provavelmente quis dizer algo menos hostil do que parece."
            return json.dumps(d, ensure_ascii=False)
        d = {"raciocinio": "passo 1: ler; passo 2: responder com calma", "rascunho": texto, "confianca": 0.8}
        if '"releitura"' in usuario:
            d["releitura"] = "Provavelmente quis dizer algo menos hostil do que parece."
        return json.dumps(d, ensure_ascii=False)

    def _integrador(self, usuario: str) -> str:
        if "RESULTADOS DAS AÇÕES NESTE TURNO" in usuario:  # H19: a fala nasce dos resultados
            rascunho = mock_acoes.fala_de_resultados(usuario)
        elif "PAUTA (material" in usuario:
            bloco = usuario.split("O QUE PRECISA SER DITO:\n", 1)[1].split("\nO QUE A PARTE RACIONAL SABE", 1)[0]
            rascunho = " ".join(x[2:].strip() for x in bloco.splitlines() if x.startswith("- "))
        else:
            rascunho = usuario.split("RASCUNHO (conteúdo correto, vindo da parte racional):\n", 1)[1].split("\n\nPAINEL", 1)[0]
        sem_cacoete = "sem regras fixas de forma" in usuario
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
        limite = re.search(r"LIMITE DE COMPRIMENTO: no máximo (\d+) palavras", usuario)
        if limite:
            texto = " ".join(texto.split()[: int(limite.group(1))])
        if "MODO: rompante" in usuario:
            frases = {"ataque": "[bufa] Ah, vai, que absurdo!", "silencio": "[silêncio] Como é que é?", "suspiro": "[suspira] Pra mim chega."}
            romp = frases.get(reflexo, "[interrompe] Peraí!")
            if sem_cacoete:
                return json.dumps({"rompante": romp, "fala": texto}, ensure_ascii=False)
            return json.dumps({"rompante": romp, "fala": "[pausa] Quer dizer... desculpa, não é isso. " + texto}, ensure_ascii=False)
        return json.dumps({"rompante": None, "fala": texto}, ensure_ascii=False)

    async def uso_da_chave(self):
        return {"usage": 0.0, "limit": None}
