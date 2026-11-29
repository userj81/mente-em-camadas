"""Máscara de dados pessoais para o histórico de atendimento de uma empresa (H22).

Roda ANTES de qualquer outra etapa e só com regra de código: nada aqui chama rede nem modelo. O que sai é texto com marcas
no lugar do dado (``<cpf>``, ``<telefone>``, ``<nome>``...). A conta é conservadora: na dúvida mascara, e a mensagem que
ainda parece ter dado pessoal depois da máscara é removida inteira (``residuo``).

O que pega: e-mail, endereço da web, usuário (@), CPF, CNPJ, RG, cartão (número, final, validade, código), valor em reais,
data, número de pedido, de protocolo e de rastreio, CEP, telefone, endereço (rua, avenida, apartamento, bloco, bairro) e nome
de pessoa. Nome é a parte frágil, porque não tem formato: entram o que a pessoa diz de si ("meu nome é", "aqui é a"), o que é
chamado depois de saudação ("oi, Carla"), os nomes que aparecem assim em QUALQUER conversa (valem para todas), uma lista de
nomes próprios comuns do Brasil e dois ou mais nomes próprios seguidos no meio da frase. Um nome isolado, sem nada disso em
volta e fora da lista, passa. Por isso a empresa deve olhar a amostra de revisão que o ``importar`` grava (docs/historico.md).
"""

from __future__ import annotations

import re
import unicodedata

CAPITAL = r"[A-ZÀ-Ý][\wÀ-ÿ'’-]*"
_CONECTOR = r"d[aeo]s?"
_NOME_PROPRIO = rf"(?:(?:{_CONECTOR}\s+)*{CAPITAL})(?:\s+(?:{_CONECTOR}\s+)*{CAPITAL}){{0,4}}"

CATEGORIAS = ("email", "link", "usuario", "cpf", "cnpj", "documento", "cartao", "valor", "data", "pedido", "rastreio", "cep",
              "telefone", "endereco", "nome", "numero")

# palavras que abrem frase ou que nunca são parte de um nome; nunca viram nome sozinhas nem "puxam" o nome seguinte
_INICIOS = set("""bom boa muito oi olá ola obrigado obrigada tudo pode posso vou claro sim não nao por sinto desculpe eu meu minha
qual quando como você voce vocês voces nós nos aqui ainda então entao entendi certo perfeito ótimo otimo ok quero preciso gostaria
tenho estou fico segue infelizmente também tambem mas se ah hoje amanhã amanha qualquer pra para na no em de do da dos das a o as
os um uma me te já ja só so sem com que esse essa este esta isso fica vale dá da tem temos tinha fiz fui comprei recebi peguei pedi
mandei enviei anotei reservei conferi confirmei achei abri corrigi passei aí ai hm hmm putz show beleza valeu fechado combinado
pronto feito ótima bem mais menos todo toda cada dois duas três tres quanto quantos onde quais cadê cade apareceu constou
retornaram informaram encontrei loja sr sra dr dra dona seu senhor senhora vi vimos ele ela eles elas nosso nossa lá la e ou""".split())

# para a pessoa que "se apresenta", o que encerra o nome
_FIM_DE_NOME = _INICIOS | set("queria gostaria liguei vim moro sobre email e-mail cpf telefone pedido".split())

_NOMES_COMUNS = """maria ana joão joao josé jose pedro paulo lucas luiz luis carlos marcos marcelo fernanda fernando juliana júlia
julia patrícia patricia camila rafael rafaela rafaella larissa beatriz bruna bruno rodrigo ricardo roberto renata aline amanda
adriana andré andre antonio antônio felipe gustavo gabriela gabriel thiago tiago diego daniel eduardo leonardo leandro mariana
natália natalia raquel sandra sérgio sergio vanessa viviane cristina cláudia claudia débora debora elaine fabiana fábio fabio
henrique igor isabela jéssica jessica joana jorge karina letícia leticia lívia livia luana luciana márcia marcia mateus matheus
michele nathalia priscila rosana samuel simone tatiana valéria valeria vinícius vinicius vitor wagner wellington alexandre
alessandra bianca carolina cecília cecilia daniela elisa eliane erika flávia flavia francisco guilherme helena heitor ingrid
jaqueline kátia katia laura lúcia lucia manuela marina mônica monica nicole paula regina sabrina sofia talita teresa tereza thais
yasmin davi enzo arthur artur caio césar cesar cleber douglas edson emerson everton fabrício fabricio gilberto hugo ivan jonas
josué kleber murilo nelson otávio otavio raimundo renan rogério rogerio ronaldo sandro silvio vagner valdemir washington yuri raul""".split()

_SOBRENOMES = """silva souza santos oliveira pereira costa ferreira alves lima rodrigues almeida nascimento carvalho gomes martins
araújo araujo ribeiro barbosa medeiros tavares cardoso mendes moreira cavalcante rocha dias castro campos correia teixeira
monteiro freitas pinto miranda andrade batista nunes melo machado lopes duarte""".split()

_RX_NOMES_COMUNS = re.compile(r"(?<![\w@])(?:" + "|".join(sorted(map(re.escape, _NOMES_COMUNS), key=len, reverse=True)) + r")(?![\wÀ-ÿ@])", re.I)
_RX_SOBRENOME_APOS_NOME = re.compile(
    r"<nome>(?:\s+(?:" + _CONECTOR + r"\s+)?(?:" + "|".join(sorted(map(re.escape, _SOBRENOMES), key=len, reverse=True)) + r")(?![\wÀ-ÿ]))+", re.I)

_RX_APRESENTA = re.compile(
    r"(?P<gatilho>\b(?i:meu nome(?: completo)? é|me chamo|pode me chamar de|me chama de|aqui quem fala é(?: [ao])?|aqui é [ao]|aqui é|sou [ao]))"
    r"(?P<cauda>(?:[ \t]+[\wÀ-ÿ'’-]+){1,4})")
_RX_SAUDACAO = re.compile(
    r"(?P<gat>\b(?i:obrigad[oa]|valeu|oi|ol[áa]|sinto muito|claro|prezad[oa]|sr\.?|sra\.?|dona|seu|senhor|senhora|dr\.?|dra\.?|fala)),?[ \t]+"
    rf"(?P<nome>{CAPITAL})(?=[ \t]*[!.,?]|[ \t]*$)")
_RX_NOME_AQUI = re.compile(rf"(?<![\wÀ-ÿ])(?P<nome>{CAPITAL})[ \t]+aqui\b")
_RX_SEQUENCIA = re.compile(rf"(?<![\wÀ-ÿ<])({CAPITAL})(?:\s+(?:{_CONECTOR}\s+)?{CAPITAL})+")

_RUA = r"(?i:\b(?:rua|r\.|avenida|av\.?|travessa|tv\.|alameda|estrada|rodovia|pra[cç]a|beco|quadra|conjunto|loteamento|residencial))"
_COMPLEMENTO = r"(?i:(?:apto?\.?|apartamento|bloco|lote|sala|andar|ap\.))\s*[\w-]+"
_RX_ENDERECO = re.compile(
    rf"{_RUA}\s+{_NOME_PROPRIO}(?:,?\s*(?:n[º°.o]?\s*)?\d{{1,5}}[A-Za-z]?\b)?(?:,?\s*{_COMPLEMENTO})*"
    rf"(?:,?\s*(?i:bairro)\s+{_NOME_PROPRIO})?")
_RX_COMPLEMENTO_SOLTO = re.compile(r"(?i:\b(?:apto?\.?|apartamento|bloco|lote)\s*)[\w-]*\d[\w-]*")
_RX_BAIRRO_SOLTO = re.compile(rf"(?i:\bbairro\s+){_NOME_PROPRIO}")

_RX_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_RX_LINK = re.compile(r"(?i:\b(?:https?://|www\.))\S+")
_RX_USUARIO = re.compile(r"(?<![\w.@])@[\w.]{3,}")
_RX_CPF_CTX = re.compile(r"(?i:\bcpf\b)\s*(?:n[ºo°.]?\s*)?:?\s*[\d.\- ]{6,}\d")
_RX_CNPJ_CTX = re.compile(r"(?i:\bcnpj\b)\s*(?:n[ºo°.]?\s*)?:?\s*[\d./\- ]{8,}\d")
_RX_RG_CTX = re.compile(r"(?i:\b(?:rg|identidade)\b)\s*(?:n[ºo°.]?\s*)?:?\s*[\dxX.\-]{5,}")
_RX_CNPJ = re.compile(r"(?<!\d)\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}(?!\d)|(?<!\d)\d{14}(?!\d)")
_RX_CPF = re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)")
_RX_ONZE = re.compile(r"(?<!\d)\d{11}(?!\d)")
_RX_CARTAO_CTX = re.compile(
    r"(?i:\b(?:final|terminad[oa]s? em|terminando em|cvv|cvc|c[oó]digo de seguran[cç]a|validade)\b)\s*:?\s*\d[\d/ ]{1,6}\d\b|"
    r"(?i:\b(?:final|terminad[oa]s? em|terminando em)\b)\s*:?\s*\d{4}\b")
_RX_CARTAO = re.compile(r"(?<![\d+(])(?:\d[ -]?){12,18}\d(?!\d)")
_RX_VALOR = re.compile(r"(?i:R\$)\s?\d[\d.]*(?:,\d{1,2})?|\b\d[\d.]*(?:,\d{1,2})?\s+reais\b", re.I)
_RX_DATA = re.compile(r"(?<!\d)(?:\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2})(?!\d)")
_RX_RASTREIO = re.compile(r"\b[A-Z]{2}\d{9}[A-Z]{2}\b")
_RX_PEDIDO_CTX = re.compile(
    r"(?i:\b(?:pedidos?|ped|protocolo|ordem|rastreio|rastreamento|c[oó]digo|nf-?e?|nota)\b)\s*(?:(?i:n[ºo°.]?)\s*)?[:#-]?\s*"
    r"(?=[A-Za-z0-9-]*\d)[A-Za-z0-9][A-Za-z0-9-]{2,}")
_RX_PEDIDO = re.compile(r"#\d{3,}|\b(?:PED|PD|OS|NF)-?[\d-]{3,}\b")
_RX_CEP = re.compile(r"(?i:\bcep\b)\s*:?\s*\d{5}-?\d{3}\b|(?<!\d)\d{5}-\d{3}(?!\d)")
_RX_TELEFONE = re.compile(r"(?<![\d.,-])(?:\+?55[\s.-]?)?(?:\(?\d{2}\)?[\s.-]?)?(?:9[\s.-]?)?\d{4}[\s.-]?\d{4}(?!\d)")
_RX_NUMERO_LONGO = re.compile(r"\d{5,}")
_RX_MARCA = re.compile(r"<[a-z]+>")


def sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def cpf_valido(digitos: str) -> bool:
    d = [int(c) for c in digitos]
    if len(d) != 11 or len(set(d)) == 1:
        return False
    for n in (9, 10):
        if (sum(x * (n + 1 - i) for i, x in enumerate(d[:n])) * 10 % 11) % 10 != d[n]:
            return False
    return True


class Mascara:
    """Uma máscara com os termos que a empresa pede para manter (nome da loja, de produto) e os nomes aprendidos."""

    def __init__(self, manter: list[str] | None = None) -> None:
        self.manter = sorted({m.strip() for m in (manter or []) if m.strip()}, key=len, reverse=True)
        self.nomes_aprendidos: set[str] = set()
        self.contagem: dict[str, int] = {c: 0 for c in CATEGORIAS}

    # ------------------------------------------------------------------------------------------------ proteção
    def _proteger(self, t: str) -> tuple[str, list[str]]:
        guardados: list[str] = []
        for termo in self.manter:
            def guarda(m, g=guardados):
                g.append(m.group(0))
                return f"\x01{len(g) - 1}\x02"
            t = re.sub(rf"(?<![\wÀ-ÿ]){re.escape(termo)}(?![\wÀ-ÿ])", guarda, t, flags=re.I)
        return t, guardados

    @staticmethod
    def _devolver(t: str, guardados: list[str]) -> str:
        return re.sub(r"\x01(\d+)\x02", lambda m: guardados[int(m.group(1))], t)

    def _sub(self, rx: re.Pattern, marca: str, t: str) -> str:
        t, n = rx.subn(f"<{marca}>", t)
        self.contagem[marca] += n
        return t

    # ------------------------------------------------------------------------------------------------ nomes
    def _nome_aprendivel(self, tok: str) -> bool:
        return len(tok) >= 3 and sem_acento(tok) not in {sem_acento(x) for x in _INICIOS} and not tok.isdigit()

    def _aprende(self, tokens: list[str]) -> None:
        for tok in tokens:
            tok = tok.strip("'’-")
            if self._nome_aprendivel(tok):
                self.nomes_aprendidos.add(tok)

    def _apresentacao(self, m: re.Match) -> str:
        gatilho = m.group("gatilho")
        minusculo_ok = bool(re.match(r"(?i)(meu nome|me chamo|pode me chamar|me chama)", gatilho))
        tokens = m.group("cauda").split()
        aceitos = 0
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            baixo = sem_acento(tok)
            if re.fullmatch(_CONECTOR, baixo) and i + 1 < len(tokens) and tokens[i + 1][:1].isupper() and sem_acento(tokens[i + 1]) not in _FIM_DE_NOME:
                i += 2
                aceitos = i
                continue
            if baixo in _FIM_DE_NOME or len(tok) < 2 or any(c.isdigit() for c in tok):
                break
            if not (tok[0].isupper() or minusculo_ok):
                break
            i += 1
            aceitos = i
        if not aceitos:
            return m.group(0)
        self._aprende([t for t in tokens[:aceitos] if not re.fullmatch(_CONECTOR, sem_acento(t))])
        self.contagem["nome"] += 1
        resto = tokens[aceitos:]
        return f"{gatilho} <nome>" + ("".join(" " + t for t in resto) if resto else "")

    def _saudacao(self, m: re.Match) -> str:
        nome = m.group("nome")
        if not self._nome_aprendivel(nome):
            return m.group(0)
        self._aprende([nome])
        self.contagem["nome"] += 1
        return m.group(0)[: m.start("nome") - m.start(0)] + "<nome>"

    def _sequencia(self, m: re.Match) -> str:
        tokens = m.group(0).split()
        i = 0
        while i < len(tokens) and sem_acento(tokens[i]) in _INICIOS:
            i += 1
        resto = tokens[i:]
        capitalizados = [t for t in resto if not re.fullmatch(_CONECTOR, t)]
        if len(capitalizados) < 2:
            return m.group(0)
        self._aprende(capitalizados)
        self.contagem["nome"] += 1
        return " ".join(tokens[:i] + ["<nome>"])

    def _nomes(self, t: str) -> str:
        t = _RX_APRESENTA.sub(self._apresentacao, t)
        t = _RX_SAUDACAO.sub(self._saudacao, t)
        return t

    def _aprende_e_troca(self, m: re.Match) -> str:
        nome = m.group("nome")
        if not self._nome_aprendivel(nome):
            return m.group(0)
        self._aprende([nome])
        self.contagem["nome"] += 1
        return "<nome>" + m.group(0)[len(nome):]

    def _nomes_conhecidos(self, t: str) -> str:
        if self.nomes_aprendidos:
            rx = re.compile(r"(?<![\w@<])(?:" + "|".join(sorted(map(re.escape, self.nomes_aprendidos), key=len, reverse=True))
                            + r")(?![\wÀ-ÿ@>])", re.I)
            t = self._sub(rx, "nome", t)
        t = self._sub(_RX_NOMES_COMUNS, "nome", t)
        t, n = _RX_SOBRENOME_APOS_NOME.subn("<nome>", t)
        self.contagem["nome"] += n
        return t

    # ------------------------------------------------------------------------------------------------ a máscara
    def aprender(self, texto: str) -> None:
        """Primeira passada: junta os nomes que se apresentam ou são chamados em qualquer conversa."""
        t, _ = self._proteger(texto)
        antes = dict(self.contagem)
        self._nomes(t)
        self.contagem = antes  # aprender não conta como máscara aplicada

    def mascarar(self, texto: str) -> str:
        t, guardados = self._proteger(texto)
        t = self._sub(_RX_EMAIL, "email", t)
        t = self._sub(_RX_LINK, "link", t)
        t = self._sub(_RX_USUARIO, "usuario", t)
        t = self._sub(_RX_CPF_CTX, "cpf", t)
        t = self._sub(_RX_CNPJ_CTX, "cnpj", t)
        t = self._sub(_RX_RG_CTX, "documento", t)
        t = self._sub(_RX_CNPJ, "cnpj", t)
        t = self._sub(_RX_CPF, "cpf", t)
        t = _RX_ONZE.sub(lambda m: self._cpf_ou_resto(m), t)
        t = self._sub(_RX_CARTAO_CTX, "cartao", t)
        t = self._sub(_RX_CARTAO, "cartao", t)
        t = self._sub(_RX_VALOR, "valor", t)
        t = self._sub(_RX_DATA, "data", t)
        t = self._sub(_RX_RASTREIO, "rastreio", t)
        t = self._sub(_RX_PEDIDO_CTX, "pedido", t)
        t = self._sub(_RX_PEDIDO, "pedido", t)
        t = self._sub(_RX_CEP, "cep", t)
        t = self._sub(_RX_TELEFONE, "telefone", t)
        t = self._sub(_RX_ENDERECO, "endereco", t)
        t = self._sub(_RX_COMPLEMENTO_SOLTO, "endereco", t)
        t = self._sub(_RX_BAIRRO_SOLTO, "endereco", t)
        t = self._nomes(t)
        t = self._nomes_conhecidos(t)
        t = _RX_SEQUENCIA.sub(self._sequencia, t)
        t = self._sub(_RX_NUMERO_LONGO, "numero", t)
        t = self._devolver(t, guardados)
        return re.sub(r"[ \t]+", " ", t).strip()

    def _cpf_ou_resto(self, m: re.Match) -> str:
        if cpf_valido(m.group(0)):
            self.contagem["cpf"] += 1
            return "<cpf>"
        return m.group(0)

    # ------------------------------------------------------------------------------------------------ a prova
    def residuos(self, texto: str) -> list[str]:
        """O que ainda parece dado pessoal num texto JÁ mascarado (lista vazia = limpo). Uma segunda leitura, independente da
        ordem das substituições."""
        t, _ = self._proteger(texto)
        t = _RX_MARCA.sub(" ", t)
        achados = []
        if "@" in t:
            achados.append("email_ou_usuario")
        if _RX_LINK.search(t):
            achados.append("link")
        if _RX_NUMERO_LONGO.search(t) or _RX_CARTAO.search(t):
            achados.append("numero_longo")
        if _RX_CPF.search(t) or _RX_CNPJ.search(t) or _RX_CPF_CTX.search(t) or _RX_CNPJ_CTX.search(t) or _RX_RG_CTX.search(t):
            achados.append("documento")
        if any(sum(c.isdigit() for c in m.group(0)) >= 8 for m in _RX_TELEFONE.finditer(t)):
            achados.append("telefone")
        if _RX_VALOR.search(t):
            achados.append("valor")
        if _RX_CEP.search(t) or _RX_ENDERECO.search(t) or _RX_COMPLEMENTO_SOLTO.search(t):
            achados.append("endereco")
        if _RX_PEDIDO_CTX.search(t) or _RX_PEDIDO.search(t) or _RX_RASTREIO.search(t):
            achados.append("pedido")
        if any(len([x for x in _sem_inicios(m.group(0)) if not re.fullmatch(_CONECTOR, x)]) >= 2 for m in _RX_SEQUENCIA.finditer(t)):
            achados.append("dois_nomes_seguidos")
        if self.nomes_aprendidos and re.search(
                r"(?<![\w@])(?:" + "|".join(sorted(map(re.escape, self.nomes_aprendidos), key=len, reverse=True)) + r")(?![\wÀ-ÿ@])", t, re.I):
            achados.append("nome_aprendido")
        if _RX_NOMES_COMUNS.search(t):
            achados.append("nome_comum")
        return achados


def _sem_inicios(sequencia: str) -> list[str]:
    tokens = sequencia.split()
    i = 0
    while i < len(tokens) and sem_acento(tokens[i]) in _INICIOS:
        i += 1
    return tokens[i:]


# Casos que a máscara tem de pegar em qualquer instalação: se um falhar, o ``importar`` nem começa (autoteste).
# Cada caso: (texto, o que NÃO pode sobrar nele depois da máscara). Dados falsos de propósito.
CANARIOS: list[tuple[str, list[str]]] = [
    ("Me escreve em ana.exemplo+loja@example.com ou @ana_exemplo", ["ana.exemplo", "@ana_exemplo", "example.com"]),
    ("meu cpf é 123.456.789-00", ["123.456.789"]),
    ("cpf 12345678900 do titular", ["12345678900"]),
    ("o CNPJ 12.345.678/0001-90 é da empresa", ["12.345.678", "0001-90"]),
    ("liga pra (92) 99999-0000 ou 92 99999 0001 ou +55 92 99999-0002", ["99999-0000", "99999 0001", "99999-0002"]),
    ("o cartão 4111 1111 1111 1111 final 4242 validade 12/29 cvv 123", ["4111", "4242", "12/29", "cvv 123"]),
    ("paguei R$ 1.289,90 em 12/03/2026", ["1.289", "12/03/2026"]),
    ("pedido #48213, protocolo AB-2026-77 e rastreio BR123456789BR", ["48213", "2026-77", "BR123456789BR"]),
    ("moro na Rua das Acácias, 120, apto 4, bairro Centro, CEP 69000-000", ["Acácias", "69000-000", "apto 4", "Centro"]),
    ("Meu nome é Marcos Vinícius Lima e queria trocar", ["Marcos", "Vinícius", "Lima"]),
    ("me chamo juliana souza", ["juliana", "souza"]),
    ("Oi, Carla! Tudo bem? A Carla ligou ontem.", ["Carla"]),
    ("Falei com Fernanda Costa Alves ontem", ["Fernanda", "Costa", "Alves"]),
]


def autoteste() -> list[str]:
    """Roda os canários numa máscara nova. Devolve as falhas (vazio = passou)."""
    falhas = []
    for i, (texto, proibidos) in enumerate(CANARIOS):
        m = Mascara()
        m.aprender(texto)
        saida = m.mascarar(texto)
        sobrou = [p for p in proibidos if p.lower() in saida.lower()]
        if sobrou or m.residuos(saida):
            falhas.append(f"canário {i + 1}")
    return falhas
