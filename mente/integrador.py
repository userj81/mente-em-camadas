"""Integrador: o único que fala. Vê rascunho, painel, nota de conflito e modo.

Nunca recebe a cadeia de pensamento do racional (princípio 4) nem o porquê do instinto (o Jev não o devolve,
e nada além dos números do painel entra aqui). Também recebe a mensagem original, só como contexto da fala.
O vazamento muda tom e forma, nunca fatos (princípio 6): o prompt proíbe e ``checar_fatos`` confere.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .conflito import Nota
from .config import Config
from .jev import extrair_json
from .painel import Painel
from .portao import ROMPANTE
from .racional import Rascunho
from .personagem import prompt_da_persona, texto_das_memorias
from .transporte import Transporte
from .verbalizacao import regras_em_texto

PAPEL = "PAPEL: integrador"

# Marcas de tom permitidas em texto (a camada de voz traduz para tags de áudio).
MARCAS_TOM = ["suspira", "sussurra", "pausa", "ri", "hesita", "firme", "baixo", "interrompe", "bufa", "hm", "silêncio"]

SISTEMA = (
    PAPEL
    + "\nVocê é a voz de uma pessoa: o único que fala. Recebe um rascunho de resposta (feito pela parte racional) "
    "e um painel de reações instintivas (números). Junte os dois numa fala só, natural, em português do Brasil. "
    "Você não sabe por que o rascunho diz o que diz nem por que o instinto sentiu o que sentiu: interprete como "
    "uma pessoa que age e depois se explica.\n"
    "REGRA DE OURO: o tom e a forma podem vazar; os FATOS não. Não afirme nada que o rascunho não afirme e não "
    "acrescente números, datas ou nomes novos.\n"
    "Marcas de tom entre colchetes, só estas: " + ", ".join(f"[{m}]" for m in MARCAS_TOM) + ". Use com moderação.\n"
    'Responda SOMENTE com JSON: {"rompante": "texto ou null", "fala": "texto"}.'
)


SISTEMA_PAUTA = (
    PAPEL
    + "\nVocê é a voz de uma pessoa: o único que fala. Recebe uma PAUTA (fatos e pontos levantados pela parte "
    "racional, sem frases prontas) e um painel de reações instintivas (números). Escreva a fala a partir do que a "
    "pessoa sente: o painel, o humor, as memórias que acenderam e a persona decidem o tom, o tamanho e o que vem "
    "primeiro. A pauta é só material: NÃO a transcreva, não percorra os pontos em ordem e não cubra todos se a pessoa, "
    "sentindo o que sente, não o faria. Você não sabe por que a pauta diz o que diz nem por que o instinto sentiu o que "
    "sentiu: aja como uma pessoa que reage e depois se explica, em português do Brasil.\n"
    "REGRA DE OURO: o tom e a forma vêm do sentimento; os FATOS vêm só da pauta. Não afirme o que a pauta não afirma e "
    "não acrescente números, datas ou nomes novos. O que a pauta diz não saber, você também não sabe.\n"
    "Marcas de tom entre colchetes, só estas: " + ", ".join(f"[{m}]" for m in MARCAS_TOM) + ". Use só se a pessoa de "
    "fato faria.\n"
    'Responda SOMENTE com JSON: {"rompante": "texto ou null", "fala": "texto"}.'
)


def texto_da_pauta_para_o_integrador(r: Rascunho) -> str:
    """A pauta como o integrador a recebe: o resultado do racional, nunca a cadeia de pensamento."""
    p = r.pauta or {"fatos": [], "o_que_dizer": [r.texto], "sei": [], "nao_sei": []}
    def bloco(titulo: str, itens: list[str]) -> str:
        return titulo + ":\n" + ("\n".join(f"- {i}" for i in itens) if itens else "- (nada)")
    return "\n".join([bloco("FATOS", p["fatos"]), bloco("O QUE PRECISA SER DITO", p["o_que_dizer"]),
                       bloco("O QUE A PARTE RACIONAL SABE", p["sei"]), bloco("O QUE A PARTE RACIONAL NÃO SABE", p["nao_sei"]),
                       f"CONFIANÇA: {r.confianca:.2f}"])


REGRA_DOS_RESULTADOS = (
    "REGRA DOS RESULTADOS: afirme como feito SÓ o que está FEITO. AGUARDANDO CONFIRMAÇÃO não foi feito: em palavras suas, "
    "diga o que vai fazer e pergunte se pode. PRECISA DO CLIENTE: peça esse dado. NEGADO: diga o motivo com naturalidade. "
    "FALHOU: diga que o sistema não respondeu e o que acontece agora (conferir ou uma pessoa assumir); nunca invente o "
    "resultado e nunca peça um momento sem dizer o que vem depois. Números, datas e valores só dos resultados."
)


REGRA_DAS_ORIENTACOES = (
    "REGRA DAS ORIENTAÇÕES: são condutas de atendimento, não fatos. Use o que servir ao que o cliente disse, com as suas "
    "palavras. Não prometa nada que não esteja nos resultados das ações nem na política consultada, e não invente desconto, "
    "prazo, valor ou regra. Se a orientação pedir um dado do sistema que você não tem, diga o que vai conferir ou peça ao cliente."
)

REGRA_DO_EXEMPLO = (
    "EXEMPLO DE TOM (uma fala que esta pessoa já disse numa situação parecida): copie no máximo o jeito, o ritmo e o vocabulário. "
    "NUNCA o conteúdo: os fatos desta fala vêm só do que foi dito acima, e nada do exemplo é fato sobre esta conversa."
)


@dataclass
class Fala:
    rompante: str | None
    fala: str
    prompt: list[dict]


def limite_de_palavras(painel: Painel, comprimento: dict) -> int:
    """Quanto mais excitada ou urgente a reação, mais curta a fala (de ``palavras_max`` a ``palavras_min``)."""
    intensidade = max(painel.urgencia(), (painel.excitacao - 1) / 4)
    lo, hi = comprimento["palavras_min"], comprimento["palavras_max"]
    return round(hi - (hi - lo) * min(1.0, max(0.0, intensidade)))


NOME_DA_LEMBRANCA = 60  # caracteres do texto de uma lembrança em foco que chegam ao integrador


def transferencia_em_texto(memorias: list[dict]) -> str:
    """H12: a lembrança acesa como disposição que muda a leitura da intenção; não é verdade sobre o outro nem assunto."""
    linhas = "\n".join(f"- Isso te lembra ({m['quando']}): {m['texto']}" for m in memorias)
    return ("TRANSFERÊNCIA (a mensagem acendeu em você o que está abaixo. Isso é uma DISPOSIÇÃO: muda como você lê a "
            "intenção desta mensagem, com desconfiança, defensividade ou afeto, de forma levemente desproporcional, como "
            "quem reage um pouco ao que já viveu. NÃO é uma verdade sobre a outra pessoa: não invente fatos sobre ela nem "
            "lhe atribua ato, fala ou intenção como se fosse certo. A fala NÃO precisa citar a lembrança: não a narre como "
            "explicação da sua reação; deixe aparecer no tom e no jeito de entender o que foi dito):\n" + linhas)


def abas_em_texto(abas: list[dict]) -> str:
    """Nome e sentimento de cada aba, curto: sem notas, sem números e sem o porquê."""
    linhas = []
    for a in abas:
        nome = a["texto"]
        if a["tipo"] == "memoria":
            if len(nome) > NOME_DA_LEMBRANCA:
                nome = nome[:NOME_DA_LEMBRANCA].rsplit(" ", 1)[0] + "…"
            nome = "lembrança: " + nome
        linhas.append(f"- {nome} ({a['sentimento']})")
    return "\n".join(linhas)


def montar_mensagens(mensagem: str, rascunho: Rascunho, painel: Painel, nota: Nota, modo: str, cortes: dict | None = None,
                     personagem: str | None = None, memorias: list[dict] | None = None, limite_palavras: int | None = None,
                     voz_interior: str | None = None, saida: str = "rascunho", cacoetes: str = "regras",
                     abas: list[dict] | None = None, memoria_uso: str = "informar", resultados: str | None = None,
                     orientacoes: list[dict] | None = None, exemplo_de_tom: str | None = None,
                     conflito_intencao: str | None = None, ultima_marca: str = "") -> list[dict]:
    """Só entra aqui o que o princípio 4 permite: texto do rascunho (sem raciocínio), painel, nota e modo.

    Opcionais (por versão): ficha da persona, memórias acesas, abas em foco e limite de comprimento."""
    pauta = saida == "pauta"
    if modo == ROMPANTE and cacoetes == "nenhum":
        instrucao_modo = (
            "MODO: rompante. O instinto passou do limite. Escreva em 'rompante' uma frase curta que nasce do instinto "
            "(reação crua ao que foi dito, pode ser atravessada). Depois, em 'fala', siga como essa pessoa seguiria, "
            "corrigindo-se só se fizer sentido e com as próprias palavras, sem fórmula fixa. Os fatos vêm só d"
            + ("a pauta." if pauta else "o rascunho.")
        )
    elif modo == ROMPANTE:
        instrucao_modo = (
            "MODO: rompante. O instinto passou do limite. Escreva em 'rompante' uma frase curta que nasce do instinto "
            "(reação crua ao que foi dito, pode ser atravessada). Depois, em 'fala', corrija-se com uma autocorreção "
            "('quer dizer...', 'desculpa, não é isso') e entregue o conteúdo do rascunho. Os fatos vêm só do rascunho."
        )
    elif pauta:
        instrucao_modo = (
            "MODO: regulado. 'rompante' deve ser null. Escreva a fala a partir do painel, do humor e das memórias, "
            "usando a pauta como material, sem transcrevê-la."
        )
    else:
        instrucao_modo = (
            "MODO: regulado. 'rompante' deve ser null. Reescreva o rascunho ajustando só o tom e a forma "
            "conforme o painel e as regras de forma, sem mudar o que ele afirma."
        )
    if pauta:
        material = (f"PAUTA (material da parte racional; NÃO a transcreva, escreva a fala a partir do que você sente):\n"
                    f"{texto_da_pauta_para_o_integrador(rascunho)}\n\n")
    else:
        material = f"RASCUNHO (conteúdo correto, vindo da parte racional):\n{rascunho.texto}\n\n"
    voz = (f"VOZ INTERIOR (o que você sente, em palavras; deixe tingir a fala, sem recitar):\n{voz_interior}\n\n"
           if voz_interior else "")
    regras_txt = regras_em_texto(painel, cortes, cacoetes)
    if ultima_marca:
        regras_txt += f"\n- No turno anterior você já usou {ultima_marca}; NÃO repita essa mesma marca de tom agora."
    usuario = (
        f"MENSAGEM QUE VOCÊ RECEBEU:\n{mensagem}\n\n"
        f"{material}"
        f"PAINEL DO INSTINTO:\n{painel.para_texto()}\n\n"
        f"{voz}"
        f"NOTA DE CONFLITO:\n{nota.para_texto()}\n\n"
        f"REGRAS DE FORMA ATIVAS:\n{regras_txt}\n\n"
        f"{instrucao_modo}"
    )
    episodios = [m for m in (memorias or []) if m.get("via") == "elixir_dets"]
    memorias_bio = [m for m in (memorias or []) if m.get("via") != "elixir_dets"]
    if memoria_uso == "transferir":  # toda lembrança acesa, escolhida ou em foco como aba, entra só como disposição
        ids = {m["id"] for m in memorias_bio}
        em_foco = [a for a in abas or [] if a["tipo"] == "memoria" and a["id"] not in ids]
        abas = [a for a in abas or [] if a["tipo"] != "memoria"]
        if memorias_bio or em_foco:
            usuario += "\n\n" + transferencia_em_texto([*memorias_bio, *em_foco])
    elif memorias_bio:
        usuario += "\n\nMEMÓRIAS QUE ACENDERAM (lembranças da pessoa que esta mensagem despertou; podem tingir o tom, nunca os fatos):\n" + texto_das_memorias(memorias_bio)
    if episodios:
        linhas_ep = "\n".join(f"- {e['texto']}" for e in episodios)
        usuario += ("\n\nHISTÓRICO DE ATENDIMENTOS ANTERIORES DESTE CLIENTE (memória persistente verificada — você pode lembrar "
                    "e citar naturalmente o pedido e o que foi combinado, sem fingir que está consultando o sistema agora):\n"
                    + linhas_ep)
    if abas:
        usuario += ("\n\nABAS EM FOCO (o que está aceso na cabeça da pessoa agora; podem tingir o tom ou puxar um desvio, "
                    "nunca os fatos; não recite a lista):\n" + abas_em_texto(abas))
    if resultados:  # H19: o que o sistema fez ANTES de você falar; os únicos fatos sobre ações
        usuario += ("\n\nRESULTADOS DAS AÇÕES NESTE TURNO (o sistema já agiu antes de você falar; estes são os únicos fatos sobre o "
                    "que foi feito):\n" + resultados + "\n\n" + REGRA_DOS_RESULTADOS)
    if orientacoes:  # H20: o banco de atendimento e venda acendeu estas condutas para a fala do cliente
        from .atendimento import orientacoes_em_texto

        usuario += ("\n\nORIENTAÇÕES DE ATENDIMENTO (acenderam com a fala do cliente):\n" + orientacoes_em_texto(orientacoes)
                    + "\n\n" + REGRA_DAS_ORIENTACOES)
    if exemplo_de_tom:  # H19 (forma exemplo): a fala-modelo mais forte
        usuario += f"\n\n{REGRA_DO_EXEMPLO}\n\"{exemplo_de_tom}\""
    if conflito_intencao:  # H13: conflito entre vontade do instinto e dever da razão/sistema
        usuario += f"\n\n{conflito_intencao}"
    if limite_palavras:
        usuario += f"\n\nLIMITE DE COMPRIMENTO: no máximo {limite_palavras} palavras no total (rompante e fala somados). Conversa é curta."
    sistema = (SISTEMA_PAUTA if pauta else SISTEMA) + ("\nPERSONAGEM: " + personagem if personagem else "")
    return [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]


def _extrair_campo_json_truncado(texto: str, chave: str) -> str | None:
    """Recupera string JSON mesmo quando a resposta foi cortada por max_tokens antes de fechar as aspas/chaves."""
    m = re.search(rf'"{re.escape(chave)}"\s*:\s*', texto)
    if not m:
        return None
    resto = texto[m.end():].lstrip()
    if resto.startswith("null"):
        return None
    if not resto.startswith('"'):
        return None
    out: list[str] = []
    esc = False
    for ch in resto[1:]:
        if esc:
            out.append({'"': '"', "\\": "\\", "n": "\n", "t": "\t", "r": ""}.get(ch, ch))
            esc = False
        elif ch == "\\":
            esc = True
        elif ch == '"':
            break
        else:
            out.append(ch)
    s = "".join(out).strip()
    return s or None


def _interpretar(texto: str, modo: str) -> tuple[str | None, str]:
    try:
        d = extrair_json(texto)
        romp = d.get("rompante")
        romp = None if romp in (None, "", "null") else str(romp).strip()
        fala = str(d["fala"]).strip()
        return (romp if modo == ROMPANTE else None), fala
    except Exception:
        limpo = re.sub(r"^```(?:json)?|```$", "", texto.strip(), flags=re.M).strip()
        if limpo.startswith("{") and ('"fala"' in limpo or '"rompante"' in limpo):
            romp = _extrair_campo_json_truncado(limpo, "rompante")
            fala = _extrair_campo_json_truncado(limpo, "fala")
            if fala:
                return (romp if modo == ROMPANTE else None), fala
            if romp:
                return None, romp
        return None, texto.strip()


async def falar(transporte: Transporte, cfg: Config, mensagem: str, rascunho: Rascunho, painel: Painel, nota: Nota, modo: str,
                memorias: list[dict] | None = None, voz_interior: str | None = None, abas: list[dict] | None = None,
                resultados: str | None = None, orientacoes: list[dict] | None = None, exemplo_de_tom: str | None = None,
                conflito_intencao: str | None = None, ultima_marca: str = "") -> Fala:
    pers = prompt_da_persona(cfg, "integrador")
    lim = limite_de_palavras(painel, cfg.comprimento) if cfg.limite_comprimento == "proporcional" else None
    em_palavras = abas if cfg.abas_na_fala else None  # H17: sem elas, as abas só chegam pelo painel já misturado
    msgs = montar_mensagens(mensagem, rascunho, painel, nota, modo, cfg.cortes, pers, memorias, lim, voz_interior,
                            cfg.saida_racional, cfg.cacoetes, em_palavras, cfg.memoria_uso, resultados, orientacoes,
                            exemplo_de_tom, conflito_intencao, ultima_marca)
    maxtok = cfg.max_tokens_integrador if lim is None else min(cfg.max_tokens_integrador, max(80, int(lim * 3.5)))
    texto = await transporte.chat(cfg.modelo_integrador, msgs, max_tokens=maxtok, temperatura=0.8)
    romp, fala = _interpretar(texto, modo)
    return Fala(romp, fala, msgs)


_NUM = re.compile(r"\d+(?:[.,]\d+)?")


def checar_fatos(fala: str, rascunho: str, mensagem: str) -> list[str]:
    """Heurística do princípio 6: números na fala que não existem no rascunho nem na mensagem (devolve os suspeitos)."""
    permitidos = set(_NUM.findall(rascunho)) | set(_NUM.findall(mensagem))
    return sorted(n for n in set(_NUM.findall(fala)) if n not in permitidos)
