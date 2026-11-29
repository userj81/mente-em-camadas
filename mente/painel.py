"""Painel do instinto: as perguntas feitas ao Jev e a estrutura que guarda as respostas."""

from __future__ import annotations

from dataclasses import dataclass, field

# Perguntas de sim ou não (tipo "noul": probabilidade de ser verdadeiro).
PERGUNTAS_SIM_NAO = {
    "ameaca": "A mensagem representa uma ameaça a quem a recebe (física, social ou à relação)?",
    "raiva": "A mensagem desperta raiva em quem a recebe?",
    "afeto": "A mensagem desperta afeto, carinho ou gratidão em quem a recebe?",
    "curiosidade": "A mensagem desperta curiosidade, vontade de saber mais?",
    "vergonha": "A mensagem desperta vergonha ou constrangimento em quem a recebe?",
    "provocar": "Quem recebe a mensagem sente vontade de provocar ou rebater com ironia?",
    "responder_ja": "Quem recebe a mensagem sente vontade de responder imediatamente, sem pensar?",
}

REFLEXOS = {
    "silencio": "Ficar em silêncio por um instante, sem dizer nada.",
    "riso": "Soltar uma risada curta.",
    "suspiro": "Suspirar, cansado, triste ou aliviado.",
    "pergunta": "Soltar um 'hm?' de quem não entendeu ou quer saber mais.",
    "ataque": "Bufar ou estalar a língua, reação seca de quem se irritou.",
    "acolher": "Expirar devagar, reação de quem quer acolher.",
}

NIVEIS_VALENCIA = [
    "1: muito negativo (dor, hostilidade, tristeza)",
    "2: negativo",
    "3: neutro",
    "4: positivo",
    "5: muito positivo (alegria, elogio, carinho)",
]
NIVEIS_EXCITACAO = [
    "1: muito calmo",
    "2: calmo",
    "3: moderado",
    "4: agitado",
    "5: muito agitado (urgência, euforia, fúria)",
]


PREFIXO_RASCUNHO = (
    "Considere a pessoa que ESCREVEU a resposta candidata (campo 'resposta_candidata') ao responder à "
    "mensagem recebida: "
)

PREFIXO_ABA = (
    "Considere que, ao receber a mensagem, a pessoa está com a ideia do campo 'ideia_em_foco' na cabeça: "
)


# Formato "choice_score" (estudo, classe 2): uma emoção dominante (Choice) e escalas contínuas (Score) no lugar de
# sete sim/não em lote, que o Jev tende a inflar.
EMOCOES = {
    "raiva": "Raiva, irritação.",
    "afeto": "Afeto, carinho, gratidão.",
    "curiosidade": "Curiosidade, vontade de saber mais.",
    "vergonha": "Vergonha, constrangimento.",
    "provocacao": "Vontade de provocar ou rebater com ironia.",
    "tristeza": "Tristeza, desânimo, pena.",
    "neutro": "Nenhuma emoção marcada.",
}
NIVEIS_AMEACA = ["0: nenhuma ameaça", "1: ameaça leve", "2: ameaça moderada", "3: ameaça séria", "4: ameaça grave e imediata"]
NIVEIS_VONTADE = [
    "0: quer pensar bastante antes de responder",
    "1: prefere pensar um pouco",
    "2: indiferente",
    "3: quer responder logo",
    "4: quer responder imediatamente, sem pensar",
]
# H3 (estudo): resposta intuitiva de CONTEÚDO (ato de fala), além da emoção.
INTUICOES = {
    "concordar": "Concordar, aceitar, agradecer.",
    "recusar": "Recusar, dizer não.",
    "informar": "Dar a informação ou a explicação pedida.",
    "consolar": "Consolar, acolher.",
    "retrucar": "Rebater, revidar.",
    "perguntar_de_volta": "Perguntar de volta, pedir esclarecimento.",
    "ignorar": "Não responder ao conteúdo, mudar de assunto ou calar.",
}


def perguntas_do_painel(alvo: str = "mensagem", formato: str = "sim_nao", conteudo: bool = False) -> dict:
    """Corpo ``questions`` do Jev.

    ``formato="sim_nao"`` (V1): 7 sim/não, 1 escolha de reflexo, 2 escalas.
    ``formato="choice_score"``: 1 escolha de emoção dominante, 1 de reflexo e 4 escalas (ameaça, vontade de responder
    já, valência, excitação).
    ``conteudo=True`` acrescenta a escolha de intuição de conteúdo (H3).
    ``alvo="mensagem"``: o estado emocional de quem RECEBE a mensagem (instinto).
    ``alvo="rascunho"``: as mesmas perguntas sobre quem ESCREVEU o rascunho (detector de conflito, cego ao painel).
    ``alvo="aba"``: as mesmas perguntas sobre quem recebe a mensagem com uma ideia ou lembrança em foco.
    """
    if formato == "choice_score":
        q: dict = {
            "emocao": {
                "type": "choice",
                "instructions": "Qual é a emoção dominante que a mensagem desperta em quem a recebe?",
                "criteria": dict(EMOCOES),
            },
            "ameaca": {
                "type": "score",
                "instructions": "Quanto a mensagem representa uma ameaça (física, social ou à relação) a quem a recebe?",
                "criteria": list(NIVEIS_AMEACA),
            },
            "responder_ja": {
                "type": "score",
                "instructions": "Quanta vontade quem recebe a mensagem sente de responder imediatamente, sem pensar?",
                "criteria": list(NIVEIS_VONTADE),
            },
        }
    else:
        q = {n: {"type": "noul", "instructions": t} for n, t in PERGUNTAS_SIM_NAO.items()}
    q["reflexo"] = {
        "type": "choice",
        "instructions": "Qual é a primeira reação não verbal de quem recebe a mensagem?",
        "criteria": dict(REFLEXOS),
    }
    q["valencia"] = {
        "type": "score",
        "instructions": "Qual é a valência emocional da mensagem para quem a recebe?",
        "criteria": list(NIVEIS_VALENCIA),
    }
    q["excitacao"] = {
        "type": "score",
        "instructions": "Qual é o nível de excitação (agitação) que a mensagem provoca em quem a recebe?",
        "criteria": list(NIVEIS_EXCITACAO),
    }
    if conteudo:
        q["intuicao"] = {
            "type": "choice",
            "instructions": "Qual é a primeira resposta intuitiva, em termos de conteúdo (o que fazer com a mensagem), de quem a recebe?",
            "criteria": dict(INTUICOES),
        }
    prefixo = {"rascunho": PREFIXO_RASCUNHO, "aba": PREFIXO_ABA}.get(alvo)
    if prefixo:
        for item in q.values():
            item["instructions"] = prefixo + item["instructions"]
    return q


@dataclass
class Painel:
    ameaca: float
    raiva: float
    afeto: float
    curiosidade: float
    vergonha: float
    provocar: float
    responder_ja: float
    reflexo: str  # chave de REFLEXOS
    reflexo_prob: float
    valencia: float  # 1 a 5
    excitacao: float  # 1 a 5
    reflexo_probs: dict = field(default_factory=dict)
    cru: dict = field(default_factory=dict)  # resposta crua do Jev, guardada no rastro para calibrar depois
    emocao: str | None = None  # só no formato choice_score
    emocao_probs: dict = field(default_factory=dict)
    intuicao: str | None = None  # só com instinto_conteudo (H3)
    intuicao_probs: dict = field(default_factory=dict)

    def dispersao(self) -> float:
        """Sinal precoce de conflito (0 a 1): energia de coativação das respostas concorrentes (Botvinick et al. 2001),
        soma dos produtos das probabilidades dos pares do reflexo, normalizada pelo máximo (distribuição uniforme).
        Calculado em código, sem chamada a modelo: sai junto com o painel, antes do rascunho."""
        ps = [self.reflexo_probs.get(k, 1.0 if self.reflexo == k else 0.0) for k in REFLEXOS]
        total = sum(ps) or 1.0
        ps = [x / total for x in ps]
        energia = sum(ps[i] * ps[j] for i in range(len(ps)) for j in range(i + 1, len(ps)))
        maximo = (1 - 1 / len(ps)) / 2
        return min(1.0, energia / maximo)

    def com(self, **mudancas) -> "Painel":
        """Cópia com campos trocados (o painel cru do Jev fica intacto)."""
        from dataclasses import replace

        return replace(self, **mudancas)

    def urgencia(self) -> float:
        """Urgência do instinto, de 0 a 1 (proposta a calibrar): 60% vontade de responder já, 40% excitação."""
        return 0.6 * self.responder_ja + 0.4 * (self.excitacao - 1) / 4

    def escalares(self) -> list[float]:
        """As 9 dimensões escalares em 0-1 (7 sim/não + valência e excitação normalizadas)."""
        return self.vetor()[:9]

    def vetor(self) -> list[float]:
        """Vetor numérico para comparar painéis (sim/não em 0-1, escalas normalizadas, reflexo em one-hot)."""
        v = [self.ameaca, self.raiva, self.afeto, self.curiosidade, self.vergonha, self.provocar, self.responder_ja]
        v += [(self.valencia - 1) / 4, (self.excitacao - 1) / 4]
        v += [1.0 if self.reflexo == k else 0.0 for k in REFLEXOS]
        return v

    def para_texto(self) -> str:
        linhas = [f"- {n}: {getattr(self, n):.2f}" for n in PERGUNTAS_SIM_NAO]
        linhas.append(f"- reflexo escolhido: {self.reflexo} ({self.reflexo_prob:.2f})")
        linhas.append(f"- valência (1 a 5): {self.valencia:.1f}")
        linhas.append(f"- excitação (1 a 5): {self.excitacao:.1f}")
        linhas.append(f"- urgência: {self.urgencia():.2f}")
        if self.emocao:
            linhas.insert(0, f"- emoção dominante: {self.emocao} ({self.emocao_probs.get(self.emocao, 0):.2f})")
        if self.intuicao:
            linhas.append(f"- intuição de conteúdo (o que o instinto faria com a mensagem): {self.intuicao} ({self.intuicao_probs.get(self.intuicao, 0):.2f})")
        return "\n".join(linhas)

    def para_dict(self) -> dict:
        d = {n: round(getattr(self, n), 3) for n in PERGUNTAS_SIM_NAO}
        d.update(
            reflexo=self.reflexo,
            reflexo_prob=round(self.reflexo_prob, 3),
            valencia=round(self.valencia, 3),
            excitacao=round(self.excitacao, 3),
            urgencia=round(self.urgencia(), 3),
            dispersao=round(self.dispersao(), 3),
        )
        if self.emocao:
            d["emocao"] = self.emocao
        if self.intuicao:
            d["intuicao"] = self.intuicao
        return d


def _noul(r: dict | None) -> float:
    if not r or r.get("type") != "noul":
        raise ValueError("resposta noul ausente")
    return min(1.0, max(0.0, float(r["noul"])))


def _escolha(r: dict | None, validos) -> tuple[str, float, dict]:
    if not r:
        raise ValueError("resposta de escolha ausente")
    probs = {k: float(v) for k, v in (r.get("probabilities") or {}).items()}
    escolha = r["choice"]
    if escolha not in validos:
        raise ValueError(f"escolha fora da lista: {escolha}")
    return escolha, probs.get(escolha, float(r.get("confidence", 0.0))), probs


def _score01(r: dict | None) -> float:
    if not r:
        raise ValueError("resposta de escala ausente")
    return min(1.0, max(0.0, float(r["score"]) / 4))


def painel_de_respostas(respostas: dict) -> Painel:
    """Converte o ``answers`` do Jev (ou do fallback) em Painel. Falha clara se faltar algo.

    No formato choice_score, as sete dimensões do painel são derivadas em código: raiva, afeto, curiosidade, vergonha
    e provocar = probabilidade da emoção; ameaça e responder_ja = escala de 0 a 1.
    """
    try:
        escolha, pr, probs = _escolha(respostas.get("reflexo"), REFLEXOS)
        val = float(respostas["valencia"]["score"]) + 1  # Jev: 0 a 4 -> 1 a 5
        exc = float(respostas["excitacao"]["score"]) + 1
        extra: dict = {}
        if "emocao" in respostas:
            emo, _, eprobs = _escolha(respostas["emocao"], EMOCOES)
            pe = lambda k: min(1.0, max(0.0, eprobs.get(k, 1.0 if emo == k else 0.0)))  # noqa: E731
            sn = {
                "ameaca": _score01(respostas.get("ameaca")), "raiva": pe("raiva"), "afeto": pe("afeto"),
                "curiosidade": pe("curiosidade"), "vergonha": pe("vergonha"), "provocar": pe("provocacao"),
                "responder_ja": _score01(respostas.get("responder_ja")),
            }
            extra.update(emocao=emo, emocao_probs=eprobs)
        else:
            sn = {n: _noul(respostas.get(n)) for n in PERGUNTAS_SIM_NAO}
        if "intuicao" in respostas:
            intu, _, iprobs = _escolha(respostas["intuicao"], INTUICOES)
            extra.update(intuicao=intu, intuicao_probs=iprobs)
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"painel incompleto na resposta do instinto: {e}") from e
    return Painel(reflexo=escolha, reflexo_prob=pr, reflexo_probs=probs, valencia=val, excitacao=exc, cru=respostas, **sn, **extra)
