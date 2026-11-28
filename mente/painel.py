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


def perguntas_do_painel(alvo: str = "mensagem") -> dict:
    """Corpo ``questions`` do Jev (7 sim/não, 1 escolha de reflexo, 2 escalas).

    ``alvo="mensagem"``: o estado emocional de quem RECEBE a mensagem (instinto).
    ``alvo="rascunho"``: as mesmas perguntas sobre quem ESCREVEU o rascunho (detector de conflito, cego ao painel).
    """
    q: dict = {n: {"type": "noul", "instructions": t} for n, t in PERGUNTAS_SIM_NAO.items()}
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
    if alvo == "rascunho":
        for item in q.values():
            item["instructions"] = PREFIXO_RASCUNHO + item["instructions"]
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
        return "\n".join(linhas)

    def para_dict(self) -> dict:
        d = {n: round(getattr(self, n), 3) for n in PERGUNTAS_SIM_NAO}
        d.update(
            reflexo=self.reflexo,
            reflexo_prob=round(self.reflexo_prob, 3),
            valencia=round(self.valencia, 3),
            excitacao=round(self.excitacao, 3),
            urgencia=round(self.urgencia(), 3),
        )
        return d


def _noul(r: dict | None) -> float:
    if not r or r.get("type") != "noul":
        raise ValueError("resposta noul ausente")
    return min(1.0, max(0.0, float(r["noul"])))


def painel_de_respostas(respostas: dict) -> Painel:
    """Converte o ``answers`` do Jev (ou do fallback) em Painel. Falha clara se faltar algo."""
    try:
        sn = {n: _noul(respostas.get(n)) for n in PERGUNTAS_SIM_NAO}
        r = respostas["reflexo"]
        probs = {k: float(v) for k, v in (r.get("probabilities") or {}).items()}
        escolha = r["choice"]
        pr = probs.get(escolha, float(r.get("confidence", 0.0)))
        val = float(respostas["valencia"]["score"]) + 1  # Jev: 0 a 4 -> 1 a 5
        exc = float(respostas["excitacao"]["score"]) + 1
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"painel incompleto na resposta do instinto: {e}") from e
    if escolha not in REFLEXOS:
        raise ValueError(f"reflexo fora da lista: {escolha}")
    return Painel(reflexo=escolha, reflexo_prob=pr, reflexo_probs=probs, valencia=val, excitacao=exc, cru=respostas, **sn)
