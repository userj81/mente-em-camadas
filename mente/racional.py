"""Racional: LLM com cadeia de pensamento. Escreve um rascunho SEM ver o painel do instinto (princípio 3).

Por construção, nenhuma função deste módulo aceita um Painel: o painel não tem como entrar no prompt.
A única via de volta do instinto é a reavaliação opcional, que recebe a nota de conflito (direção e
intensidade), nunca o painel nem o porquê.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import Config
from .jev import extrair_json
from .transporte import Transporte

PAPEL = "PAPEL: racional"

SISTEMA = (
    PAPEL
    + "\nVocê é a parte lenta e analítica de uma pessoa conversando. Pense passo a passo sobre o que foi dito e "
    "escreva um rascunho de resposta claro e correto, em português do Brasil. Não invente fatos: se não sabe, "
    "diga que não sabe. Responda SOMENTE com JSON: "
    '{"raciocinio": "seus passos, curtos", "rascunho": "a resposta", "confianca": 0.0 a 1.0}.'
)


SISTEMA_PAUTA = (
    PAPEL
    + "\nSAÍDA EM PAUTA. Você é a parte lenta e analítica de uma pessoa conversando. Pense passo a passo sobre o que "
    "foi dito, mas NÃO escreva a resposta: entregue uma pauta para quem vai falar. Nada de frases prontas de resposta; "
    "só material. Não invente fatos: o que não sabe vai em \"nao_sei\". Responda SOMENTE com JSON: "
    '{"raciocinio": "seus passos, curtos", "fatos": ["fatos objetivos que importam, curtos"], '
    '"o_que_dizer": ["pontos de conteúdo que a resposta precisa cobrir, em tópicos curtos, sem redigir a fala"], '
    '"sei": ["o que você sabe sobre o assunto"], "nao_sei": ["o que você não sabe"], "confianca": 0.0 a 1.0}.'
)


@dataclass
class Rascunho:
    texto: str  # na pauta, é o texto montado dos fatos e dos pontos (é ele que o detector de conflito avalia)
    confianca: float
    raciocinio: str  # fica só para depuração; o integrador nunca o recebe
    releitura: str = ""  # só na reavaliação que volta ao instinto: leitura curta da mensagem
    pauta: dict | None = None  # {"fatos", "o_que_dizer", "sei", "nao_sei"} quando a saída do racional é pauta

    def texto_completo(self) -> str:
        """Tudo o que o racional afirmou (inclui o que diz saber e não saber), para conferir fatos e medir cópia."""
        if not self.pauta:
            return self.texto
        return " ".join([self.texto, *self.pauta["sei"], *self.pauta["nao_sei"]])


def _lista(x) -> list[str]:
    if isinstance(x, str):
        x = [x]
    return [str(i).strip() for i in (x or []) if str(i).strip()]


def montar_pauta(d: dict) -> dict:
    return {k: _lista(d.get(k)) for k in ("fatos", "o_que_dizer", "sei", "nao_sei")}


def texto_da_pauta(pauta: dict) -> str:
    """Texto que o detector de conflito lê: os fatos e os pontos, sem o resto."""
    return " ".join(x if x[-1] in ".!?" else x + "." for x in pauta["fatos"] + pauta["o_que_dizer"])


def sistema_do_racional(cfg: Config) -> str:
    return SISTEMA_PAUTA if cfg.saida_racional == "pauta" else SISTEMA


def _historico_texto(historico) -> str:
    return "\n".join(f"{q}: {t}" for q, t in historico)


def sistema_com_personagem(sistema: str, personagem: str | None) -> str:
    if not personagem:
        return sistema
    if sistema == SISTEMA_PAUTA:
        return sistema + "\nPERSONAGEM: a pauta é para esta pessoa, não para um assistente; pense com o que ela sabe. " + personagem
    return sistema + "\nPERSONAGEM: você responde como esta pessoa, não como um assistente. " + personagem


def montar_mensagens(mensagem: str, historico=(), personagem: str | None = None, sistema: str = SISTEMA) -> list[dict]:
    usuario = ""
    if historico:
        usuario += "CONVERSA ATÉ AGORA:\n" + _historico_texto(historico) + "\n\n"
    usuario += "MENSAGEM RECEBIDA:\n" + mensagem
    return [{"role": "system", "content": sistema_com_personagem(sistema, personagem)}, {"role": "user", "content": usuario}]


def _interpretar(texto: str, saida: str = "rascunho") -> Rascunho:
    if saida == "pauta":
        try:
            d = extrair_json(texto)
            pauta = montar_pauta(d)
            if not pauta["fatos"] and not pauta["o_que_dizer"]:
                raise ValueError("pauta vazia")
            return Rascunho(texto_da_pauta(pauta), float(d.get("confianca", 0.5)), str(d.get("raciocinio", "")),
                            str(d.get("releitura", "") or ""), pauta)
        except Exception:
            cru = texto.strip()  # modelo não devolveu a pauta: o texto cru vira um único ponto
            return Rascunho(cru, 0.4, "", "", {"fatos": [], "o_que_dizer": [cru], "sei": [], "nao_sei": []})
    try:
        d = extrair_json(texto)
        return Rascunho(str(d["rascunho"]).strip(), float(d.get("confianca", 0.5)), str(d.get("raciocinio", "")),
                        str(d.get("releitura", "") or ""))
    except Exception:
        return Rascunho(texto.strip(), 0.4, "")  # modelo não devolveu JSON: usa o texto cru


def _personagem(cfg: Config) -> str | None:
    from .personagem import prompt_da_persona

    return prompt_da_persona(cfg, "racional")


async def pensar(transporte: Transporte, cfg: Config, mensagem: str, historico=(),
                 fatos_sistema: str | None = None) -> Rascunho:
    msgs = montar_mensagens(mensagem, historico, _personagem(cfg), sistema_do_racional(cfg))
    if fatos_sistema:
        msgs[1]["content"] += "\n\n" + fatos_sistema
    texto = await transporte.chat(
        cfg.modelo_racional, msgs,
        max_tokens=cfg.max_tokens_racional, temperatura=0.4
    )
    return _interpretar(texto, cfg.saida_racional)


def montar_mensagens_reavaliacao(mensagem: str, rascunho: str, nota_texto: str, historico=(), personagem: str | None = None,
                                 com_releitura: bool = False, sistema: str = SISTEMA) -> list[dict]:
    base = montar_mensagens(mensagem, historico, personagem, sistema)
    alvo = "a pauta" if sistema == SISTEMA_PAUTA else "o rascunho"
    base[1]["content"] += (
        "\n\nSEU RASCUNHO ANTERIOR:\n" + rascunho + "\n\nNOTA DE CONFLITO (recebida de fora):\n" + nota_texto +
        f"\n\nRevise {alvo} levando a nota em conta, mantendo os fatos corretos. Mesmo formato JSON."
    )
    if com_releitura:
        base[1]["content"] += (
            ' Acrescente ao JSON o campo "releitura": uma releitura curta da mensagem recebida, em uma frase '
            '("ele provavelmente quis dizer..."), que será usada para reavaliar a reação.'
        )
    return base


async def reavaliar(transporte: Transporte, cfg: Config, mensagem: str, rascunho: Rascunho, nota_texto: str, historico=(),
                    com_releitura: bool = False) -> Rascunho:
    texto = await transporte.chat(
        cfg.modelo_racional,
        montar_mensagens_reavaliacao(mensagem, rascunho.texto, nota_texto, historico, _personagem(cfg), com_releitura,
                                     sistema_do_racional(cfg)),
        max_tokens=cfg.max_tokens_racional,
        temperatura=0.4,
    )
    return _interpretar(texto, cfg.saida_racional)
