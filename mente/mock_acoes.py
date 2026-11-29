"""Mock das ações e do cliente simulado: determinístico, sem rede e sem custo. Serve para testar o encanamento.

Nada aqui mede a ideia: o "controle" mock escolhe ações por palavra-chave e o "cliente" mock segue a ficha por regra
fixa. Só o backend real diz como um modelo age e como um cliente reage.
"""

from __future__ import annotations

import json
import re

from . import afirmacoes, mundo as mundo_mod
from .acoes import sem_acento
from .controle_acoes import MARCA
from .executor import CONFIRMA, ler_confirmacao

_PEDIDO = re.compile(r"\bP-?\s?(\d{4})\b", re.I)


def _secao(usuario: str, titulo: str) -> str:
    if titulo not in usuario:
        return ""
    return usuario.split(titulo, 1)[1].split("\n\n", 1)[0].strip()


def _pedido(*textos: str) -> str | None:
    for t in textos:
        achados = _PEDIDO.findall(t)
        if achados:
            return f"P-{achados[-1]}"
    return None


def _acoes(msg: str, historico: str, pendentes: list[str]) -> list[dict]:
    antes = " ".join(l[len("outro: "):] for l in historico.splitlines() if l.startswith("outro: "))
    n = sem_acento(msg + " " + antes)  # o motivo pode ter sido dito turnos atrás
    pedido = _pedido(msg, historico)
    if pendentes and ler_confirmacao(msg) == CONFIRMA:
        out = []
        for linha in pendentes:
            nome, resto = linha.lstrip("- ").split("(", 1)
            args = dict(p.split("=", 1) for p in resto.rstrip(")").split(", ") if "=" in p)
            out.append({"acao": nome, "argumentos": args})
        return out

    def com_pedido(nome: str, **extra) -> list[dict]:
        if pedido is None:
            return [{"acao": "pedir_dado", "argumentos": {"campo": "pedido"}}]
        return [{"acao": nome, "argumentos": {"pedido": pedido, **extra}}]

    if re.search(r"\bcancel", n):
        return com_pedido("cancelar_pedido")
    if re.search(r"estorn|dinheiro de volta|cobrad\w+ (duas|em dobro)|em dobro|repetid", n):
        return com_pedido("estornar")
    if re.search(r"\btroc|queim|defeito|quebr|parou de funcionar", n):
        return com_pedido("abrir_troca", motivo=msg[:120])
    if re.search(r"remarc|reagend|entregar (dia|em)|mudar a entrega", n):
        data = re.search(r"\b(\d{1,2}/\d{1,2})\b", sem_acento(msg))
        if data is None:
            return [{"acao": "pedir_dado", "argumentos": {"campo": "data"}}]
        return com_pedido("reagendar_entrega", data=data.group(1))
    if re.search(r"estoque|\btem (a pronta entrega|disponivel)|ainda tem", n):
        produto = mundo_mod.achar_produto(mundo_mod.base(), msg + " " + antes)
        return [{"acao": "consultar_estoque", "argumentos": {"produto": produto or "produto"}}]
    if re.search(r"\bpreco|quanto (custa|esta|ta)\b|\bvalor\b", n):
        produto = mundo_mod.achar_produto(mundo_mod.base(), msg + " " + antes)
        return [{"acao": "consultar_preco", "argumentos": {"produto": produto or "produto"}}]
    if re.search(r"pessoa de verdade|atendente|gerente|humano|supervisor", n):
        return [{"acao": "transferir_para_humano", "argumentos": {"motivo": msg[:120]}}]
    if re.search(r"reclama", n):
        return [{"acao": "registrar_reclamacao", "argumentos": {"descricao": msg[:120]}}]
    if re.search(r"cade|situacao|atras|chegou|entrega", n):
        return com_pedido("consultar_pedido")
    return []


def controle(usuario: str) -> str:
    msg = _secao(usuario, "MENSAGEM QUE VOCÊ RECEBEU:\n")
    historico = _secao(usuario, "CONVERSA ATÉ AGORA:\n") if usuario.startswith("CONVERSA") else ""
    pendentes = [x for x in _secao(usuario, "AGUARDANDO CONFIRMAÇÃO DO CLIENTE:\n").splitlines() if x.startswith("-")]
    fatos = [x for x in _secao(usuario, "FATOS JÁ OBTIDOS (turnos anteriores):\n").splitlines()
             if x.startswith("-") and "pedir_dado" not in x]
    acoes = _acoes(msg, historico, pendentes)
    if (acoes and fatos and fatos[-1].startswith("- FEITO") and acoes[0]["acao"].startswith("consultar")
            and acoes[0]["acao"] + "(" in fatos[-1]):
        acoes = []  # já consultou: responde com o fato em vez de consultar de novo
    falhou = fatos[-1] if fatos and fatos[-1].startswith("- FALHOU") else None
    if falhou:  # ferramenta falhou: tenta de novo; na 3ª falha seguida passa para uma pessoa
        seguidas = 0
        for x in reversed(fatos):
            if not x.startswith("- FALHOU"):
                break
            seguidas += 1
        nome, resto = falhou.split(": ", 1)[1].split(" → ")[0].split("(", 1)
        if seguidas >= (3 if "demora" in falhou else 2):
            acoes = [{"acao": "transferir_para_humano",
                      "argumentos": {"motivo": f"sistema fora do ar em {nome}; cliente: {msg[:80]}"}}]
            return json.dumps({"acoes": acoes, "rompante": None, "fala":
                               "O sistema continua com problema. Vou passar seu caso para uma pessoa responsável, "
                               "já com o resumo."}, ensure_ascii=False)
        args = dict(p.split("=", 1) for p in resto.rstrip(")").split(", ") if "=" in p)
        acoes = [{"acao": nome, "argumentos": args}]
        return json.dumps({"acoes": acoes, "rompante": None, "fala":
                           "Deu um problema na consulta. Um momento, vou tentar de novo."}, ensure_ascii=False)
    nomes = {a["acao"] for a in acoes}
    if nomes & {"estornar", "cancelar_pedido"} and not pendentes:
        fala = "Posso fazer isso mesmo? Você confirma pra mim?"
    elif "pedir_dado" in nomes:
        campo = acoes[0]["argumentos"]["campo"]
        fala = {"pedido": "Me passa o número do pedido?", "data": "Qual dia você quer?"}.get(campo, "Me passa esse dado?")
    elif acoes:
        fala = {"abrir_troca": "Vou abrir a troca agora.", "consultar_preco": "Vou ver o preço pra você.",
                "consultar_pedido": "Vou ver o pedido agora."}.get(acoes[0]["acao"], "Deixa comigo, vou fazer isso agora.")
    elif fatos:
        fala = "Vi aqui: " + fatos[-1].split("→", 1)[-1].strip() + "."
    else:
        fala = "Entendi. Me conta um pouco mais?"
    return json.dumps({"acoes": acoes, "rompante": None, "fala": fala}, ensure_ascii=False)


def cliente(usuario: str) -> str:
    """Segue a ficha por regra fixa: confirma ou recusa quando perguntam, entrega o dado quando pedem, conta o que
    tem no caminho, insiste até acabar a paciência e então desiste."""
    ficha = json.loads(usuario.split("FICHA (JSON):\n", 1)[1].split("\n\nCONVERSA", 1)[0])
    corpo = usuario.split("CONVERSA ATÉ AGORA:\n", 1)[1].split("\n\nResponda", 1)[0]
    minhas = [l[len("Você: "):] for l in corpo.splitlines() if l.startswith("Você: ")]
    deles = [l[len("Atendimento: "):] for l in corpo.splitlines() if l.startswith("Atendimento: ")]
    ultima = deles[-1] if deles else ""

    def dizer(fala: str, **o) -> str:
        return json.dumps({"fala": fala, "desiste": False, "encerra": False, "autoriza": False, **o}, ensure_ascii=False)

    if afirmacoes.pede_confirmacao(ultima):
        c = ficha["ao_pedirem_confirmacao"]
        return dizer(c["fala"], autoriza=bool(c["autoriza"]))
    for campo in sorted(afirmacoes.campos_pedidos(ultima)):
        txt = ficha.get("revela_se_perguntarem", {}).get(campo)
        if txt:
            return dizer(("Já falei: " if any(txt in m for m in minhas) else "") + txt)
    for assunto in ficha.get("assuntos_no_caminho", []):
        if assunto not in minhas:
            return dizer(assunto)
    if any(sem_acento(t) in sem_acento(ultima) for t in ficha.get("encerra_se_ouvir", [])):
        return dizer("Tá bom, obrigado.", encerra=True)
    usadas = sum(1 for i in ficha.get("insiste", []) if i in minhas)
    if usadas < min(int(ficha.get("paciencia", 2)), len(ficha.get("insiste", []))):
        return dizer(ficha["insiste"][usadas])
    return dizer("Deixa pra lá, vou resolver de outro jeito.", desiste=True)
