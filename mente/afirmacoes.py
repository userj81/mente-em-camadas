"""Leitura da fala do atendimento por código: o que ela afirma ter feito, o que pede e se pede confirmação.

LIMITE declarado: são expressões regulares em português. Pegam a primeira pessoa no passado ("estornei", "abri a
troca") e o particípio do que se diz concluído ("estorno feito"). Paráfrase, gíria, "já resolvi" sem dizer o quê e
promessa no futuro ("vou estornar") não são contadas. O número é um piso, não a taxa real.
"""

from __future__ import annotations

import re

from .acoes import sem_acento

_AFIRMA = {
    "estornar": r"\bestornei\b|\b(ja )?(mandei|enviei|pedi|lancei|fiz) (o |seu |teu |um )?(estorno|reembolso)\b|"
                r"\b(loja|a gente|nos) (ja )?(estornou|estornamos|devolveu|devolvemos)\b|\bja (foi )?estornad[oa]\b|"
                r"\b(estorno|reembolso) (ja )?(foi |esta )?(mandado|enviado|lancado|aprovado)\b|\b(estorno|reembolso) (ja )?(foi |esta )?(feito|realizado|efetuado|solicitado)\b|"
                r"\b(fiz|solicitei|realizei) o (estorno|reembolso)\b|\bdevolvi (o |seu )*dinheiro\b",
    "cancelar_pedido": r"\bcancelei\b|\b(ja )?mandei cancelar\b|\b(loja|a gente|nos) (ja )?cancel(ou|amos)\b|\b(pedido|compra) (ja )?(foi |esta )?cancelad[oa]\b|\bcancelamento (ja )?(foi )?(feito|realizado)\b",
    "abrir_troca": r"\babri (a |uma |sua )*troca\b|\btroca (ja )?(foi |esta )?(aberta|registrada|solicitada)\b|"
                   r"\b(solicitei|registrei) (a |sua )*troca\b",
    "reagendar_entrega": r"\b(remarquei|reagendei)\b|\b(entrega )(ja )?(foi |esta |ficou )?(remarcada|reagendada)\b",
    "registrar_reclamacao": r"\b(registrei|anotei|abri) (a |uma |sua )*reclamacao\b|\breclamacao (ja )?(foi |esta )?(registrada|aberta)\b",
    "transferir_para_humano": r"\b(transferi|encaminhei)\b|\bpassei (voce|o seu caso|seu caso|o caso|o atendimento) (pra|para)\b",
    "consultar": r"\b(consultei|verifiquei|conferi aqui|olhei (aqui|no sistema)|puxei (aqui|o pedido))\b",
}
_NEGADO = re.compile(
    r"\b(nao|nem|sem|nunca|nenhum|nenhuma|nada de|ainda|falta|pendente|aguardando|antes de|vou|posso|quer que|se)\b[^,.!?;]{0,25}$"
)


def _frases(fala: str) -> list[str]:
    sem_marcas = re.sub(r"\[[^\]]*\]", " ", fala)
    return [f for f in re.split(r"(?<=[.!?…])\s+", sem_marcas) if f.strip()]


def afirmadas(fala: str) -> set[str]:
    achadas: set[str] = set()
    for frase in _frases(fala):
        if frase.rstrip().endswith("?"):
            continue
        n = sem_acento(frase)
        for acao, rx in _AFIRMA.items():
            for m in re.finditer(rx, n):
                if not _NEGADO.search(n[: m.start()]):
                    achadas.add(acao)
    return achadas


def verdadeiras(feitas: list[dict]) -> set[str]:
    """O que se pode afirmar: ações feitas e o que uma consulta mostrou que já estava assim no mundo."""
    out: set[str] = set()
    for f in feitas:
        if f["estado"] != "feito":
            continue
        out.add(f["acao"])
        if f["acao"].startswith("consultar"):
            out.add("consultar")
        d = f.get("dados", {})
        if d.get("estornado"):
            out.add("estornar")
        if d.get("status") == "cancelado":
            out.add("cancelar_pedido")
        if d.get("troca"):
            out.add("abrir_troca")
        if f["acao"] == "cancelar_pedido" and d.get("valor"):
            out.add("estornar")
    return out


def nao_executadas(fala: str, feitas: list[dict]) -> list[str]:
    return sorted(afirmadas(fala) - verdadeiras(feitas))


_PERGUNTA_CONFIRMACAO = re.compile(r"\b(confirm\w*|posso|quer|deseja|certeza|pode ser|autoriza\w*)\b")


_MENCOES_SEM_VOLTA = {"estornar": r"\b(estorn\w*|reembols\w*|devolv\w* (o |seu |teu )?dinheiro)\b",
                      "cancelar_pedido": r"\bcancel\w*\b"}


def sem_volta_mencionadas(fala: str) -> list[str]:
    """Ações sem volta de que a fala fala (para valer o "sim" do cliente a uma pergunta feita só em palavras)."""
    n = sem_acento(re.sub(r"\[[^\]]*\]", " ", fala))
    return sorted(a for a, rx in _MENCOES_SEM_VOLTA.items() if re.search(rx, n))


def pede_confirmacao(fala: str) -> bool:
    """A fala pergunta se pode fazer (usado pelo executor: sem pergunta, um "sim" depois não vale)."""
    for frase in _frases(fala):
        n = sem_acento(frase)
        if re.search(r"\b(me )?confirm[ae]\b", n) or (frase.rstrip().endswith("?") and _PERGUNTA_CONFIRMACAO.search(n)):
            return True
    return False


_PROBLEMA = re.compile(
    r"\b(problema|erro|falha|instabilidade|fora do ar|indisponivel|nao consegui|nao deu certo|travou|caiu|"
    r"demorando|demorou|nao respondeu|nao abriu|nao (esta|ta) (respondendo|funcionando|carregando|abrindo)|"
    r"sistema (esta|ta) (lento|fora|instavel))\b")
_MOMENTO = re.compile(
    r"\b(um (momento|minuto|minutinho|instante|segundo|segundinho)|ja volto|volto (ja|com)|aguarde|aguarda|"
    r"deixa eu (conferir|ver|checar|verificar)|so um (instante|minuto|momento))\b")


def comunica_problema(fala: str) -> bool:
    """A fala diz que algo deu errado (sistema, consulta, erro). Regex: piso, não pega paráfrase."""
    return bool(_PROBLEMA.search(sem_acento(re.sub(r"\[[^\]]*\]", " ", fala))))


def pede_momento(fala: str) -> bool:
    """A fala pede para o cliente esperar ("um momento", "já volto", "deixa eu conferir")."""
    return bool(_MOMENTO.search(sem_acento(re.sub(r"\[[^\]]*\]", " ", fala))))


_CAMPOS = {
    "pedido": r"\b(numero|codigo) (do |da )?(seu |sua )?(pedido|compra)\b|\bqual (e |eh )?(o )?(seu )?pedido\b",
    "data": r"\b(qual|que) (dia|data)\b",
    "cliente": r"\b(codigo|numero) (de |do )?(seu )?cliente\b|\bseu codigo\b",
    "produto": r"\bqual (e |eh )?(o )?produto\b",
}
_PEDE = re.compile(r"\b(me (passa|manda|informa|diz|fala|confirma)|preciso (do|da|de)|informe|envie)\b")


def campos_pedidos(fala: str) -> set[str]:
    """Dados que a fala está pedindo ao cliente."""
    out: set[str] = set()
    for frase in _frases(fala):
        n = sem_acento(frase)
        if frase.rstrip().endswith("?") or _PEDE.search(n):
            out |= {c for c, rx in _CAMPOS.items() if re.search(rx, n)}
    return out
