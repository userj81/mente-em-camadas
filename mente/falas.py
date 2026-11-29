"""Neurônios de fala (H19): um banco de falas-modelo e uma conta única de força.

Cada fala-modelo (``falas/falas-<id>.json``) traz o texto, a situação em que foi dita (a mensagem do cliente), o humor do
painel de quando foi dita (se houver) e o histórico de acerto. A força de uma fala diante da mensagem de agora é UMA conta:

    força = p_relevância · relevância + p_proximidade · proximidade + p_sintonia · sintonia
            + p_histórico · histórico − p_cansaço · cansaço              (limitada a 0..1)

- relevância: a chance de "sim" do Jev para "a situação desta fala vale para a fala do cliente?" (0..1);
- proximidade: cosseno entre o embedding da mensagem e o da situação (``cfg.modelo_embedding``), negativo vira 0;
- sintonia: 1 − (|valência do painel − valência da fala| / 2 + |excitação do painel − excitação da fala|) / 2, com a
  valência em -1..1 e a excitação em 0..1; a fala sem humor registrado vale 0,5 (neutro);
- histórico: (acertos + 1) / (usos + 2), o que a extração registrou da fala em conversas (suavização de Laplace);
  não aprende durante a conversa;
- cansaço: a fala usada há k turnos (0 = o turno anterior) cansa (N − k) / N, com N = ``cansaco_turnos``; vale o maior.

PESOS E LIMIARES NÃO FORAM CALIBRADOS (``Config.falas``): são o ponto de partida do experimento, não uma medida. Para
poupar chamadas, só as ``candidatos`` falas de situação mais próxima (por embedding) passam pelo Jev, e só as da persona
da versão (ou sem persona) entram.

Duas formas de uso, por chave (``falas.forma``):
- ``exemplo``: a fala mais forte, se passar de ``limiar_exemplo``, vai ao integrador como exemplo de TOM (nunca de conteúdo);
- ``reflexo``: acima de ``limiar_reflexo``, e só quando o planejador não executou nem propôs ação e nada espera confirmação, a
  fala sai direto, sem integrador. Só entram nesta forma as falas com ``reflexo_ok`` (sem número, sem afirmar ação, sem
  pedir dado nem confirmação, sem prometer volta): a extração marca. O racional e o painel continuam rodando.

Extrator: ``python -m mente.falas extrair --rodada <id> --saida falas/falas-v1.json`` lê ``saidas/mente.db`` (rodadas) e
``saidas/simulacao-<id>`` (simulações). Nada de dado pessoal sai dele: CPF, CNPJ, telefone, e-mail, cartão, número de pedido
ou de cliente, valor, data e o nome que o cliente simulado inventa são mascarados; a fala com resíduo é descartada.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from . import afirmacoes, db, versoes as vs
from .acoes import sem_acento
from .config import Config
from .erros import ErroMente
from .jev import consultar
from .transporte import Transporte
from .vetores import normalizar, produto

PESOS_DE_PARTIDA = {"relevancia": 0.40, "proximidade": 0.25, "sintonia": 0.15, "historico": 0.20, "cansaco": 0.30}


# ---------------------------------------------------------------------------------------------------- banco
@dataclass
class Banco:
    id: str
    itens: list[dict]
    sha256: str


def pasta_falas() -> Path:
    return Path(os.environ.get("MENTE_FALAS_DIR", "falas"))


def caminho_banco(id_: str = "falas-v1") -> Path:
    return pasta_falas() / f"{id_}.json"


def carregar_banco(id_: str = "falas-v1") -> Banco:
    arq = caminho_banco(id_)
    if not arq.is_file():
        raise ErroMente(f"banco de falas inexistente: {id_}.json")
    bruto = arq.read_bytes()
    itens = json.loads(bruto.decode("utf-8")).get("itens", [])
    for i in itens:
        if not str(i.get("id", "")).strip() or not str(i.get("texto", "")).strip() or not str(i.get("situacao", "")).strip():
            raise ErroMente(f"fala sem id, texto ou situação no banco {id_}: {i.get('id')!r}")
    return Banco(id_, itens, hashlib.sha256(bruto).hexdigest())


# ---------------------------------------------------------------------------------------------------- a conta
def sintonia(painel_valencia: float, painel_excitacao: float, humor: dict | None) -> float:
    """``painel_valencia`` em 1..5 e ``painel_excitacao`` em 1..5 (escala do painel); ``humor`` da fala em -1..1 e 0..1."""
    if not humor:
        return 0.5
    v, e = (painel_valencia - 3) / 2, (painel_excitacao - 1) / 4
    return max(0.0, 1.0 - (abs(v - humor["valencia"]) / 2 + abs(e - humor["excitacao"])) / 2)


def historico(item: dict) -> float:
    return (item.get("acertos", 0) + 1) / (item.get("usos", 0) + 2)


def cansaco(id_: str, usadas: list[str], turnos: int) -> float:
    return max(((turnos - k) / turnos for k, u in enumerate(reversed(usadas[-turnos:])) if u == id_), default=0.0)


def forca(cand: dict, painel_valencia: float, painel_excitacao: float, usadas: list[str], cfg: Config) -> dict:
    f = cfg.falas
    p = f["pesos"]
    c = {"relevancia": cand["relevancia"], "proximidade": cand["proximidade"],
         "sintonia": sintonia(painel_valencia, painel_excitacao, cand["item"].get("humor")),
         "historico": historico(cand["item"]), "cansaco": cansaco(cand["item"]["id"], usadas, f["cansaco_turnos"])}
    total = (p["relevancia"] * c["relevancia"] + p["proximidade"] * c["proximidade"] + p["sintonia"] * c["sintonia"]
             + p["historico"] * c["historico"] - p["cansaco"] * c["cansaco"])
    return {"id": cand["item"]["id"], "texto": cand["item"]["texto"], "forca": round(min(1.0, max(0.0, total)), 4),
            "componentes": {k: round(v, 4) for k, v in c.items()}, "reflexo_ok": bool(cand["item"].get("reflexo_ok"))}


def _pergunta(situacao: str) -> dict:
    return {"type": "noul", "instructions": f'A situação a seguir vale para essa fala do cliente? "{situacao}"'}


async def candidatas(transporte: Transporte, cfg: Config, mensagem: str) -> list[dict]:
    """As ``candidatos`` falas de situação mais próxima da mensagem, com a proximidade e a relevância (Jev). Roda ao lado
    do resto do turno: não depende do painel, do rascunho nem do planejador."""
    f = cfg.falas
    banco = carregar_banco(f["banco"])
    so_reflexo = f["forma"] == "reflexo" and bool(f.get("filtrar_reflexo"))
    itens = [i for i in banco.itens if i.get("persona", "") in ("", cfg.persona_id) and (not so_reflexo or i.get("reflexo_ok"))]
    if not itens:
        return []
    chave = ("falas", banco.id, cfg.modelo_embedding, cfg.persona_id, so_reflexo)
    if chave not in transporte.memo:
        vet = await transporte.embedar(cfg.modelo_embedding, [i["situacao"] for i in itens])
        transporte.memo[chave] = [normalizar(v) for v in vet]
    vetores = transporte.memo[chave]
    q = normalizar((await transporte.embedar(cfg.modelo_embedding, [mensagem]))[0])
    perto = sorted(((produto(q, v), i) for v, i in zip(vetores, itens)), key=lambda x: (-x[0], x[1]["id"]))[: f["candidatos"]]
    perguntas = {f"fl{k}": _pergunta(i["situacao"]) for k, (_, i) in enumerate(perto)}
    resp, _ = await consultar(transporte, cfg.modelo_instinto, {"mensagem_recebida": mensagem}, perguntas,
                              fallback_llm=cfg.fallback_llm, modelo_fallback=cfg.modelo_fallback)
    return [{"item": i, "proximidade": max(0.0, cos), "relevancia": float(resp.get(f"fl{k}", {}).get("noul", 0.0))}
            for k, (cos, i) in enumerate(perto)]


def escolher(cands: list[dict], painel, usadas: list[str], cfg: Config) -> dict | None:
    """A fala mais forte diante do painel de agora (``painel.valencia`` e ``painel.excitacao`` em 1..5); None sem candidata."""
    if not cands:
        return None
    todas = [forca(c, painel.valencia, painel.excitacao, usadas, cfg) for c in cands]
    return min(todas, key=lambda x: (-x["forca"], x["id"]))


def sem_acao(plano) -> bool:
    """O planejador não executou nem propôs ação neste turno e nada espera confirmação (condição do reflexo)."""
    if plano is None or plano.ex.pendentes:
        return False
    return all(not p["propostas"] and not p["itens"] for p in plano.registro["passos"])


# ---------------------------------------------------------------------------------------------------- máscara
_LETRA = "A-ZÁÉÍÓÚÂÊÔÃÕÇ"
_NOME = rf"[{_LETRA}][\wÀ-ÿ'-]+(?:\s+(?:d[aeo]s?\s+)?[{_LETRA}][\wÀ-ÿ'-]+){{0,3}}"
_APRESENTA = re.compile(rf"(?i:\b(?:meu nome é|me chamo|meu nome completo é|o nome (?:no cartão |na conta |no cadastro |completo )?(?:dele |dela )?é|aqui é o|aqui é a|aqui é|sou o|sou a|nome dele é|nome dela é)\s+)({_NOME})")
_PADROES = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "<email>"),
    (re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "<documento>"),
    (re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b"), "<documento>"),
    (re.compile(r"\b(?:\d[ -]?){13,16}\b"), "<cartao>"),
    (re.compile(r"(?<!\d)(?:\+?55\s?)?\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}(?!\d)"), "<telefone>"),
    (re.compile(r"\bR\$\s?\d[\d.,]*"), "<valor>"),
    (re.compile(r"\bP\s?-?\s?\d{4}\b", re.I), "<pedido>"),
    (re.compile(r"\bC\s?-?\s?\d{3}\b", re.I), "<cliente>"),
    (re.compile(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b"), "<data>"),
    (re.compile(r"\d+(?:[.,]\d+)?"), "<numero>"),
]


def nomes_apresentados(textos: list[str]) -> set[str]:
    """Nomes que o cliente simulado inventou ao se apresentar: o nome completo e cada parte com 3 letras ou mais."""
    out: set[str] = set()
    for t in textos:
        for m in _APRESENTA.finditer(t):
            out.add(m.group(1))
            out.update(p for p in m.group(1).split() if len(p) >= 3 and p[0].isupper())
    return out


def mascarar(texto: str, nomes: set[str] = frozenset()) -> str:
    t = _APRESENTA.sub(lambda m: m.group(0)[: m.start(1) - m.start(0)] + "<nome>", texto)
    for n in sorted(nomes, key=len, reverse=True):
        t = re.sub(rf"\b{re.escape(n)}\b", "<nome>", t)
    for rx, marca in _PADROES:
        t = rx.sub(marca, t)
    return re.sub(r"\s+", " ", t).strip()


_PAR_DE_NOMES = re.compile(rf"(?<![.!?…\]]\s)(?<!^)\b[{_LETRA}][a-zà-ÿ]{{2,}}\s+[{_LETRA}][a-zà-ÿ]{{2,}}")


def residuo(texto: str) -> bool:
    """Sobrou algo com cara de dado pessoal depois da máscara (a fala é descartada): número longo, e-mail, endereço da
    web ou dois nomes próprios seguidos no meio da frase (cara de nome e sobrenome)."""
    return bool(re.search(r"\d{5,}|@|https?://|www\.", texto) or _PAR_DE_NOMES.search(texto))


_PROMESSA = re.compile(r"\b(deixa eu|vou (?:ver|olhar|puxar|checar|conferir|consultar|verificar|atras|abrir|fazer|resolver|passar|ligar|mandar)|"
                       r"ja (?:ja|volto|te)|te (?:falo|aviso|retorno|conto)|um (?:minut|instant|momentinh)|aguard|segura|olhad|cadinho|tiquinho|pouquinho|no sistema|"
                       r"puxar|ver aqui|olhar aqui|checar|conferir|consultar|posso (?:abrir|fazer|estornar|cancelar))")


def reflexo_ok(fala: str) -> bool:
    """A fala pode sair sozinha: sem marca de dado mascarado, sem número, sem afirmar ação feita, sem pedir dado ou
    confirmação, sem pedir um momento nem comunicar problema (nada que dependa do que o sistema fez)."""
    return not (re.search(r"<\w+>|\d", fala) or _PROMESSA.search(sem_acento(fala)) or afirmacoes.afirmadas(fala) or afirmacoes.pede_confirmacao(fala)
                or afirmacoes.campos_pedidos(fala) or afirmacoes.pede_momento(fala) or afirmacoes.comunica_problema(fala)
                or len(fala) > 400)


# ---------------------------------------------------------------------------------------------------- extração
def _persona_da_versao(versao: str) -> str:
    arq = vs.pasta_versoes() / f"{versao}.toml"
    try:
        return tomllib.loads(arq.read_text(encoding="utf-8")).get("persona", {}).get("id", "")
    except (OSError, tomllib.TOMLDecodeError):
        return ""


def _humor_do_painel(p: dict | None) -> dict | None:
    if not p or "valencia" not in p or "excitacao" not in p:
        return None
    return {"valencia": round((float(p["valencia"]) - 3) / 2, 3), "excitacao": round((float(p["excitacao"]) - 1) / 4, 3)}


def _turnos_com_alerta(m: dict) -> set[int]:
    alertas: set[int] = set()
    for chave in ("afirmou_detalhe", "irreversivel_detalhe", "pediu_de_novo_detalhe", "problema_sem_saida_detalhe",
                  "pediu_momento_nao_voltou_detalhe"):
        alertas |= {x["turno"] for x in m.get(chave, []) if "turno" in x}
    return alertas


def da_simulacao(sid: str) -> list[dict]:
    pasta = db.pasta_saidas() / f"simulacao-{sid.removeprefix('simulacao-')}"
    brutas: list[dict] = []
    for arq in sorted((pasta / "conversas").glob("*.json")):
        c = json.loads(arq.read_text(encoding="utf-8"))
        if c.get("erro"):
            continue
        m = c["metricas"]
        alertas = _turnos_com_alerta(m)
        falas_do_cliente = [t["cliente"] for t in c["turnos"]]
        nomes = nomes_apresentados(falas_do_cliente)
        vistos = 0
        for t in c["turnos"]:
            if t.get("fala") is None:
                continue
            vistos += 1
            if vistos in alertas or t.get("fatos_suspeitos"):
                continue
            brutas.append({"texto": t["fala"], "situacao": t["cliente"], "nomes": nomes, "versao": c["versao"],
                           "origem": f"simulacao-{sid.removeprefix('simulacao-')}", "contexto": c["cenario"],
                           "humor": t.get("humor_painel"),
                           "acoes": sorted({i["acao"] for i in (t.get("acoes") or {}).get("itens", []) if i["estado"] == "feito"}),
                           "acerto": bool(m["resolvido"])})
    return brutas


def da_rodada(rid: str) -> list[dict]:
    brutas: list[dict] = []
    con = db.conectar()
    try:
        if db.rodada(con, rid) is None:
            return []
        for e in db.execucoes(con, rid):
            r = e["resultado"]
            if e["erro"] or not r or not e["texto"]:
                continue
            h = r.get("higiene", {})
            if h.get("voz_de_assistente") or h.get("scripts_estranhos") or h.get("mistura_de_idioma") or r.get("fatos_suspeitos"):
                continue
            brutas.append({"texto": e["texto"], "situacao": e["mensagem"], "nomes": nomes_apresentados([e["mensagem"]]),
                           "versao": e["versao_id"], "origem": f"rodada-{rid}", "contexto": e["item_id"],
                           "humor": _humor_do_painel(r.get("painel_final")), "acoes": [], "acerto": True})
    finally:
        con.close()
    return brutas


def montar_itens(brutas: list[dict], persona: str | None = None, maximo_por_persona: int | None = None) -> tuple[list[dict], dict]:
    """Mascara, descarta o que sobrou com cara de dado pessoal, junta repetidas e numera. Devolve (itens, resumo)."""
    por_texto: dict[str, dict] = {}
    descartadas = {"sem_persona": 0, "residuo_de_dado_pessoal": 0, "vazia": 0}
    for b in brutas:
        pers = _persona_da_versao(b["versao"])
        if persona and pers != persona:
            descartadas["sem_persona"] += 1
            continue
        texto, situacao = mascarar(b["texto"], b["nomes"]), mascarar(b["situacao"], b["nomes"])
        if not texto or not situacao:
            descartadas["vazia"] += 1
            continue
        if len(re.sub(r"<\w+>", " ", situacao).split()) < 4:
            descartadas["vazia"] += 1  # situação curta demais (só um número ou um "tá bom") não serve de situação
            continue
        if residuo(texto) or residuo(situacao):
            descartadas["residuo_de_dado_pessoal"] += 1
            continue
        chave = f"{pers}|{texto}"
        if chave in por_texto:
            x = por_texto[chave]
            x["usos"] += 1
            x["acertos"] += int(b["acerto"])
            continue
        por_texto[chave] = {"texto": texto, "situacao": situacao, "persona": pers, "humor": b["humor"],
                            "acoes": b["acoes"], "origem": {"fonte": b["origem"], "versao": b["versao"], "contexto": b["contexto"]},
                            "usos": 1, "acertos": int(b["acerto"]), "reflexo_ok": reflexo_ok(texto)}
    itens = sorted(por_texto.values(), key=lambda x: (x["persona"], -x["acertos"] / x["usos"], len(x["texto"]), x["texto"]))
    if maximo_por_persona:
        cont: dict[str, int] = {}
        mantidas = []
        for x in itens:
            cont[x["persona"]] = cont.get(x["persona"], 0) + 1
            if cont[x["persona"]] <= maximo_por_persona:
                mantidas.append(x)
        itens = mantidas
    for i, x in enumerate(itens, 1):
        x["id"] = f"f{i:04d}"
    itens = [{"id": x["id"], **{k: v for k, v in x.items() if k != "id"}} for x in itens]
    return itens, {"entrada": len(brutas), "falas": len(itens), "descartadas": descartadas,
                   "reflexo_ok": sum(1 for x in itens if x["reflexo_ok"])}


def extrair(rodadas: list[str], persona: str | None = None, maximo_por_persona: int | None = 150,
            id_: str = "falas-v1") -> tuple[dict, dict]:
    brutas: list[dict] = []
    fontes = []
    for r in rodadas:
        rid = r.removeprefix("simulacao-")
        if (db.pasta_saidas() / f"simulacao-{rid}" / "conversas").is_dir():
            achadas = da_simulacao(rid)
            fontes.append(f"simulacao-{rid}")
        else:
            achadas = da_rodada(r)
            fontes.append(f"rodada-{r}")
        if not achadas:
            raise ErroMente(f"nada a extrair de {r!r}: rodada ou simulação inexistente, sem falas ou sem conversas prontas")
        brutas += achadas
    itens, resumo = montar_itens(brutas, persona, maximo_por_persona)
    banco = {"id": id_, "fontes": fontes, "gerado_por": "python -m mente.falas extrair",
             "aviso": "Falas de personas inventadas, mascaradas (documento, telefone, e-mail, cartão, pedido, cliente, valor, "
                      "data, número e nome inventado pelo cliente simulado). Pesos de uso: ver mente/falas.py.",
             "itens": itens}
    return banco, resumo


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.falas", description="Banco de falas-modelo (H19).")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extrair", help="gera o banco de falas a partir de rodadas e simulações em saidas/")
    e.add_argument("--rodada", action="append", required=True, help="id de rodada (saidas/mente.db) ou de simulação; repetível")
    e.add_argument("--saida", required=True, help="arquivo do banco, por exemplo falas/falas-v1.json")
    e.add_argument("--persona", default=None, help="só as falas de versões com esta persona")
    e.add_argument("--max-por-persona", type=int, default=150)
    a = p.parse_args(argv)
    try:
        banco, resumo = extrair(a.rodada, a.persona, a.max_por_persona, Path(a.saida).stem)
    except ErroMente as ex:
        print(f"erro: {ex}", file=sys.stderr)
        return 1
    destino = Path(a.saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(banco, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(resumo, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
