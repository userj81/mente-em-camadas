"""Mock do extrator e do consolidador do histórico (H22): determinístico, sem rede e sem custo.

Casa palavras-chave de uma loja de artigos esportivos inventada (o histórico de ``exemplos/historico-ficticio``). Serve para
provar o encanamento (prompt, leitura do JSON, verificação dos trechos, contagem, formato do banco). NÃO mede nada sobre o que
um modelo extrairia de um histórico real: com dado de outra empresa, as palavras-chave não valem e só o backend real responde.
"""

from __future__ import annotations

import json
import re

from .mascara import sem_acento

MARCA_EXTRATOR = "PAPEL: extrator de histórico"
MARCA_CONSOLIDADOR = "PAPEL: consolidador de histórico"

PRODUTOS = [("tênis de corrida", r"\btenis\b"), ("mochila de trilha", r"\bmochilas?\b"), ("garrafa térmica", r"\bgarrafas?\b"),
            ("camiseta dry-fit", r"\bdry"), ("meia de compressão", r"\bmeias?\b")]
PROBLEMAS = [
    ("atraso na entrega", r"atras|nao chegou|cade meu pedido|passou do prazo"),
    ("rastreio parado", r"rastreio.*(parad|parou|sem atualiza)|(parad|sem atualiza).*rastreio"),
    ("produto errado", r"\berrad[oa]s?\b.*\b(veio|chegou)\b|\b(veio|chegou)\b.*\berrad[oa]|mandaram outro|nao e o modelo"),
    ("defeito no produto", r"defeito|descosturou|quebrou|tampa vaza"),
    ("troca de tamanho", r"\btroc(ar|a)\b.*(tamanho|numero|ficou|serviu|pelo|por um|maior)|(ficou|serviu).*\btrocar\b"),
    ("cobrança em duplicidade", r"cobrad[oa] duas vezes|em dobro|duplicad|duas cobrancas"),
    ("cupom que não aplica", r"cupom.*(nao|invalido|erro)|(nao|invalido|erro).*cupom"),
    ("nota fiscal", r"nota fiscal"),
]
OBJECOES = [
    ("frete caro", r"frete.*(caro|compensa)|(caro|compensa).*frete"),
    ("preço alto", r"\bcar[oa]\b|salgad|preco alto"),
    ("vou pensar", r"vou pensar|vou olhar e decido|decido depois"),
    ("achou mais barato em outro site", r"mais barato"),
    ("receio de errar o tamanho", r"receio|nao sei qual tamanho|errar o tamanho"),
    ("desconfiança de comprar online", r"nao confio|golpe"),
]
ESTILOS = [
    ("abre se apresentando pelo nome e pela loja", r"^(oi|bom dia|boa tarde|boa noite)!?\s.*(aqui e a|\w+ aqui)"),
    ("fecha deixando a porta aberta", r"qualquer coisa e so chamar"),
    ("fecha perguntando se ajudou", r"ajudou\?"),
    ("tranquiliza antes de explicar", r"sem problema|fica tranquil"),
    ("pede desculpas e assume o erro", r"sinto muito"),
]

# o que a casa respondeu (a "resolução") e como a conversa mostra que ela apareceu
RESOLUCAO = {
    "tênis de corrida": (r"tabela de medidas|pisada", "Perguntar sobre pisada e uso, pedir o comprimento do pé em centímetros e orientar a escolha do número pela tabela de medidas, não só pelo número do outro tênis."),
    "mochila de trilha": (r"litros|impermeavel|divisoria", "Perguntar o uso (dias de trilha, notebook) e indicar a capacidade adequada, dizendo com franqueza o que o tecido aguenta."),
    "garrafa térmica": (r"gelado|vedacao|lavar|tampa", "Responder com o que o produto faz de fato (conservação, vedação, limpeza) e orientar o cuidado correto."),
    "camiseta dry-fit": (r"tecido|seca rapido|tabela de medidas|cinza", "Explicar a diferença do tecido para o uso e orientar o tamanho pela tabela de medidas."),
    "meia de compressão": (r"compressao|tamanho", "Explicar a diferença entre meia de compressão e meia comum e indicar o tamanho pelo calçado."),
    "atraso na entrega": (r"transportadora", "Pedir desculpas, consultar a transportadora na hora, contar à pessoa o que foi encontrado e oferecer reenvio ou reembolso conforme a política da loja se a entrega não se resolver."),
    "rastreio parado": (r"rastreio|transportadora", "Acionar a transportadora sobre o rastreio parado, informar o que ela respondeu e reenviar com prioridade quando a encomenda foi extraviada."),
    "produto errado": (r"foto|reenvi|coleta|etiqueta", "Assumir o erro, pedir foto da etiqueta ou do produto, reenviar o item certo e coletar o errado sem custo para a pessoa."),
    "defeito no produto": (r"garantia|coleta|foto|video", "Pedir foto ou vídeo do defeito e o número do pedido, confirmar a garantia e trocar por um novo com coleta do defeituoso sem custo."),
    "troca de tamanho": (r"troca|etiqueta|coleta", "Abrir a troca de tamanho pelo número do pedido, avisar que a primeira troca não tem custo de frete e mandar a etiqueta de coleta por e-mail."),
    "cobrança em duplicidade": (r"estorn|duplicidade", "Pedir o número do pedido, confirmar a duplicidade no sistema, pedir o estorno e avisar que o banco leva alguns dias para mostrar na fatura, sem pedir o número do cartão."),
    "cupom que não aplica": (r"cupom|regra|valid", "Conferir a regra e a validade do cupom, explicar com clareza por que não aplicou e oferecer a alternativa que existir, sem prometer desconto que a regra não permite."),
    "nota fiscal": (r"nota fiscal", "Reenviar a nota fiscal para o e-mail do cadastro e pedir para conferir a caixa de spam."),
    "frete caro": (r"agrupad|frete gratis|cupom de frete|junt", "Explicar de onde vem o valor do frete, sugerir juntar itens no mesmo pedido para agrupar o frete e lembrar do cupom de frete quando houver."),
    "preço alto": (r"parcel|garantia|dura|custo por uso|cupom", "Reconhecer a preocupação, mostrar o que justifica o preço (durabilidade, garantia), oferecer parcelamento e o cupom de primeira compra quando valer."),
    "vou pensar": (r"sem pressa|fica a vontade|reserv|guardo", "Não pressionar: dizer que não há pressa e oferecer reservar ou guardar o item no carrinho."),
    "achou mais barato em outro site": (r"nota fiscal|garantia|troca", "Não cobrir preço de outro site; mostrar o que a compra inclui (nota fiscal, garantia, troca) e convidar a comparar o custo total."),
    "receio de errar o tamanho": (r"primeira troca|tabela", "Tranquilizar explicando que a primeira troca de tamanho não tem custo de frete e ajudar a acertar o número pelo comprimento do pé."),
    "desconfiança de comprar online": (r"cnpj|nota fiscal|garantia", "Mostrar sinais verificáveis de que a loja é real: CNPJ, nota fiscal em toda compra, pagamento no cartão e garantia por escrito."),
    "abre se apresentando pelo nome e pela loja": ("", "Abrir se apresentando pelo primeiro nome e pelo nome da loja, em tom leve e direto."),
    "fecha deixando a porta aberta": ("", "Fechar deixando a porta aberta com uma frase curta e simpática, sem repetir o que já foi dito."),
    "fecha perguntando se ajudou": ("", "Fechar perguntando se a resposta ajudou."),
    "tranquiliza antes de explicar": ("", "Tranquilizar logo no começo, dizendo que tem solução, antes de explicar o procedimento."),
    "pede desculpas e assume o erro": ("", "Pedir desculpas de forma breve e assumir a falha quando ela foi da loja, antes de pedir qualquer dado."),
}
FECHOU = r"\b(quero|pode ser|pode guardar|levo|vou levar|fechado|beleza|me manda|pode sim|entao vou|levar mais|vou de|aplica)"


def _frases(msg: str) -> list[str]:
    return [f for f in re.split(r"(?<=[.!?])\s+", msg) if f]


def _conversas(usuario: str) -> list[dict]:
    convs: list[dict] = []
    for linha in usuario.splitlines():
        if linha.startswith("### "):
            convs.append({"id": linha[4:].strip(), "msgs": []})
        else:
            m = re.match(r"^\[(\d+)\] (cliente|atendente): (.*)$", linha)
            if m and convs:
                convs[-1]["msgs"].append((m.group(2), m.group(3)))
    return convs


def _achar(msgs, autor: str, rx: str, depois: int = -1):
    for i, (a, t) in enumerate(msgs):
        if a == autor and i > depois and re.search(rx, sem_acento(t)):
            return i
    return None


def _item(tipo: str, rotulo: str, msgs, i: int, trecho: str) -> dict:
    rx, texto = RESOLUCAO[rotulo]
    item = {"tipo": tipo, "rotulo": rotulo, "trecho": trecho, "resolveu": False, "resolucao": texto, "trecho_resolucao": ""}
    if rx:
        j = _achar(msgs, "atendente", rx, i)
        if j is not None:
            item["trecho_resolucao"] = _frases(msgs[j][1])[0] if tipo != "estilo" else ""
            item["resolveu"] = tipo in ("problema", "objecao") and (
                tipo == "problema" or _achar(msgs, "cliente", FECHOU, i) is not None)
    return item


def extrator(usuario: str) -> str:
    saida = []
    for conv in _conversas(usuario):
        msgs = conv["msgs"]
        itens = []
        tem_problema = False
        for tipo, tabela in (("problema", PROBLEMAS), ("objecao", OBJECOES)):
            for rotulo, rx in tabela:
                i = _achar(msgs, "cliente", rx)
                if i is not None:
                    itens.append(_item(tipo, rotulo, msgs, i, msgs[i][1]))
                    tem_problema = tem_problema or tipo == "problema"
        if not tem_problema:
            for rotulo, rx in PRODUTOS:
                i = _achar(msgs, "cliente", rx)
                if i is not None:
                    itens.append(_item("produto", rotulo, msgs, i, msgs[i][1]))
        for rotulo, rx in ESTILOS:
            i = _achar(msgs, "atendente", rx)
            if i is not None:
                n = sem_acento(msgs[i][1])
                if rotulo.startswith("abre"):
                    trecho = " ".join(_frases(msgs[i][1])[:2])
                else:
                    trecho = next((f for f in _frases(msgs[i][1]) if re.search(rx.lstrip("^"), sem_acento(f))), _frases(msgs[i][1])[0])
                itens.append(_item("estilo", rotulo, msgs, i, trecho))
        saida.append({"conversa": conv["id"], "itens": itens})
    return json.dumps({"conversas": saida}, ensure_ascii=False)


def consolidador(usuario: str) -> str:
    try:
        entrada = json.loads(usuario.split("RÓTULOS (JSON):\n", 1)[1])
    except (IndexError, ValueError):
        return json.dumps({"grupos": []})
    tipo = entrada["tipo"]
    quando = {"produto": "o cliente pergunta ou fala sobre {r}", "problema": "o cliente relata ou pergunta sobre {r}",
              "objecao": "o cliente levanta a objeção: {r}", "estilo": "a fala do atendente pede o jeito da casa: {r}"}[tipo]
    grupos = []
    for r in entrada["rotulos"]:
        amostra = RESOLUCAO[r["rotulo"]][1] if r["rotulo"] in RESOLUCAO else (r["amostras"][0] if r["amostras"] else "")
        grupos.append({"rotulo": r["rotulo"], "membros": [r["rotulo"]], "quando_se_aplica": quando.format(r=r["rotulo"]),
                       "orientacao": amostra})
    return json.dumps({"grupos": grupos}, ensure_ascii=False)
