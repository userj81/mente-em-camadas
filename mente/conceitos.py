"""Banco de conceitos: a lista, o rótulo afetivo pelo Jev (feito uma vez) e a leitura do banco para as rodadas.

A lista (``conceitos/lista-<id>.txt``) é de autoria do projeto. O rótulo usa um subconjunto declarado das perguntas do
painel no formato ``choice_score``: a emoção dominante (escolha; as probabilidades viram a intensidade por emoção), a
valência e a excitação (escalas). Uma palavra por chamada: perguntas em lote inflam o "sim" e o estado fica curto, que
é o que o Jev lê melhor. Sem fallback por LLM: o banco registra o modelo que rotulou cada palavra.

A intensidade afetiva usada na competição das abas é ``(|valência| + excitação) / 2``, com a valência em -1..1 e a
excitação em 0..1: palavra neutra e calma vale perto de 0.

Uso:
  python -m mente.conceitos estimar
  python -m mente.conceitos rotular --backend gateway --teto 0.05      # retoma de onde parou
  python -m mente.conceitos rotular --id v2 --reaproveitar v1 --backend gateway --teto 0.05   # não paga a v1 de novo
  python -m mente.conceitos rotular --mock                             # grava em saidas/, nunca no banco do projeto
  python -m mente.conceitos sondar --backend gateway --persona dalva-manaus "frase"   # o que a frase acende
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import datetime as dt
import hashlib
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from . import db
from .erros import ErroMente, TetoExcedido
from .jev import consultar
from .painel import EMOCOES, NIVEIS_EXCITACAO, NIVEIS_VALENCIA
from .transporte import Transporte, criar_transporte

MODELO_SINTETICO = "mock"
GRAVAR_A_CADA = 25
FALHAS_SEGUIDAS_PARA_PARAR = 10


class BancoAlterado(ErroMente):
    """O arquivo do banco já usado numa rodada mudou: banco novo tem outro id."""


def perguntas() -> dict:
    alvo = "a palavra ou expressão do campo 'palavra_ou_expressao'"
    return {
        "emocao": {
            "type": "choice",
            "instructions": f"Qual é a emoção dominante que {alvo} desperta em quem a ouve numa conversa?",
            "criteria": dict(EMOCOES),
        },
        "valencia": {
            "type": "score",
            "instructions": f"Qual é a valência emocional que {alvo} tem para quem a ouve?",
            "criteria": list(NIVEIS_VALENCIA),
        },
        "excitacao": {
            "type": "score",
            "instructions": f"Qual é o nível de excitação (agitação) que {alvo} provoca em quem a ouve?",
            "criteria": list(NIVEIS_EXCITACAO),
        },
    }


def estado_da_palavra(palavra: str) -> dict:
    return {"palavra_ou_expressao": palavra}


def intensidade(valencia: float, excitacao: float) -> float:
    """Intensidade afetiva de 0 a 1, com valência em -1..1 e excitação em 0..1."""
    return (abs(valencia) + excitacao) / 2


def carga_de_respostas(respostas: dict) -> dict:
    try:
        escolha = respostas["emocao"]["choice"]
        probs = respostas["emocao"].get("probabilities") or {escolha: respostas["emocao"].get("confidence", 1.0)}
        emocoes = {k: round(min(1.0, max(0.0, float(probs.get(k, 0.0)))), 4) for k in EMOCOES}
        if escolha not in EMOCOES:
            raise ValueError(f"emoção fora da lista: {escolha}")
        val = min(1.0, max(-1.0, (float(respostas["valencia"]["score"]) - 2) / 2))  # score 0..4 -> -1..1
        exc = min(1.0, max(0.0, float(respostas["excitacao"]["score"]) / 4))
    except (KeyError, TypeError, ValueError) as e:
        raise ErroMente(f"carga incompleta na resposta do Jev: {e}") from e
    return {"valencia": round(val, 4), "excitacao": round(exc, 4), "intensidade": round(intensidade(val, exc), 4),
            "emocao": escolha, "emocoes": emocoes}


# ---------------- arquivos ----------------
def pasta_conceitos() -> Path:
    return Path(os.environ.get("MENTE_CONCEITOS_DIR", "conceitos"))


def caminho_lista(id_: str = "v1") -> Path:
    return pasta_conceitos() / f"lista-{id_}.txt"


def caminho_banco(id_: str = "v1") -> Path:
    return pasta_conceitos() / f"conceitos-{id_}.json"


def ler_lista(id_: str = "v1") -> list[str]:
    arq = caminho_lista(id_)
    if not arq.is_file():
        raise ErroMente(f"lista de conceitos inexistente: lista-{id_}.txt")
    linhas = (l.strip() for l in arq.read_text(encoding="utf-8").splitlines())
    return list(dict.fromkeys(l for l in linhas if l and not l.startswith("#")))


def ler_grupos(id_: str = "v1") -> list[tuple[str, list[str]]]:
    """``(grupo, palavras)`` na ordem da lista, com as mesmas palavras de ``ler_lista``. Nome de grupo = comentário
    seguido de palavra, sem linha em branco entre os dois (o cabeçalho do arquivo fica separado por uma linha em branco).
    Palavra repetida fica no primeiro grupo."""
    ler_lista(id_)  # mesma mensagem de erro para lista inexistente
    grupos: dict[str, list[str]] = {}
    vistas: set[str] = set()
    atual, comentario = "sem grupo", None
    for linha in (l.strip() for l in caminho_lista(id_).read_text(encoding="utf-8").splitlines()):
        if not linha:
            comentario = None
        elif linha.startswith("#"):
            comentario = linha.lstrip("#").strip()
        else:
            if comentario:
                atual, comentario = comentario, None
            if linha not in vistas:
                vistas.add(linha)
                grupos.setdefault(atual, []).append(linha)
    return list(grupos.items())


def _ler_itens(arq: Path) -> list[dict]:
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
        itens = d["conceitos"]
        for i in itens:
            i["palavra"], i["modelo"], i["carga"]["intensidade"], i["carga"]["valencia"], i["carga"]["emocao"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ErroMente(f"banco de conceitos ilegível ({arq.name}): {e}") from e
    return itens


def _gravar_banco(arq: Path, id_: str, palavras: list[str], itens: dict) -> None:
    arq.parent.mkdir(parents=True, exist_ok=True)
    corpo = {"id": f"conceitos-{id_}", "lista": f"lista-{id_}.txt", "perguntas": list(perguntas()),
             "conceitos": [itens[p] for p in palavras if p in itens]}
    tmp = arq.with_name(arq.name + ".parcial")
    tmp.write_text(json.dumps(corpo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(arq)


@dataclass
class Banco:
    id: str
    itens: list[dict]  # {"palavra", "carga", "modelo", "data"}
    sha256: str
    sintetico: bool  # cargas de mentira (backend mock sem arquivo rotulado)


def carregar_banco(id_: str = "v1", sintetico_permitido: bool = False) -> Banco:
    """Com modelo de verdade exige o arquivo rotulado, completo e sem rótulo de mock, e registra o seu hash
    (``conceitos/REGISTRO.json``): mudar um banco já usado é erro. O backend mock usa o arquivo se existir e, sem ele,
    cargas sintéticas determinísticas."""
    palavras = ler_lista(id_)
    arq = caminho_banco(id_)
    if not arq.is_file():
        if not sintetico_permitido:
            raise ErroMente(f"banco de conceitos não rotulado: rode `python -m mente.conceitos rotular --id {id_} "
                            f"--backend gateway --teto 0.05` (falta {arq.name})")
        from .mock import respostas_do_conceito

        itens = [{"palavra": p, "carga": carga_de_respostas(respostas_do_conceito(p)), "modelo": MODELO_SINTETICO, "data": ""}
                 for p in palavras]
        sha = hashlib.sha256(caminho_lista(id_).read_bytes()).hexdigest()
        return Banco(id_, itens, "sintetico-" + sha, True)
    itens = _ler_itens(arq)
    sha = hashlib.sha256(arq.read_bytes()).hexdigest()
    sintetico = any(i["modelo"] == MODELO_SINTETICO for i in itens)
    if not sintetico_permitido:
        if sintetico:
            raise ErroMente(f"{arq.name} tem rótulos de mock: não serve para um modelo de verdade")
        faltam = set(palavras) - {i["palavra"] for i in itens}
        if faltam:
            raise ErroMente(f"banco de conceitos incompleto: faltam {len(faltam)} palavras; rode a rotulagem de novo (retoma)")
        reg_p = pasta_conceitos() / "REGISTRO.json"
        reg = json.loads(reg_p.read_text(encoding="utf-8")) if reg_p.is_file() else {}
        if id_ in reg and reg[id_] != sha:
            raise BancoAlterado(f"o banco de conceitos {id_} já foi usado e o arquivo mudou; crie um banco novo com outro id")
        if id_ not in reg:
            reg[id_] = sha
            reg_p.write_text(json.dumps(reg, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return Banco(id_, itens, sha, sintetico)


# ---------------- rotulagem ----------------
def itens_reaproveitaveis(origem: str, modelo: str) -> dict[str, dict]:
    """Rótulos que o banco ``origem`` já pagou e que valem para outro banco. A carga depende só da palavra, do modelo e
    das perguntas (o estado enviado ao Jev é só a palavra); por isso só passam os itens do MESMO modelo, de um arquivo
    feito com as mesmas perguntas e, se o hash dele está registrado, inalterado. Cada item sai marcado com ``origem``."""
    arq = caminho_banco(origem)
    if not arq.is_file():
        raise ErroMente(f"não há o que reaproveitar: falta {arq.name}")
    itens = _ler_itens(arq)
    if json.loads(arq.read_text(encoding="utf-8")).get("perguntas") != list(perguntas()):
        raise ErroMente(f"{arq.name} foi rotulado com outras perguntas: não dá para reaproveitar")
    reg_p = pasta_conceitos() / "REGISTRO.json"
    reg = json.loads(reg_p.read_text(encoding="utf-8")) if reg_p.is_file() else {}
    if origem in reg and reg[origem] != hashlib.sha256(arq.read_bytes()).hexdigest():
        raise BancoAlterado(f"o banco de conceitos {origem} já foi usado e o arquivo mudou; nada é reaproveitado dele")
    return {i["palavra"]: {**i, "origem": i.get("origem", f"conceitos-{origem}")} for i in itens if i["modelo"] == modelo}


async def rotular(transporte: Transporte, modelo: str, id_: str = "v1", saida: Path | None = None, concorrencia: int = 6,
                  data: str | None = None, reaproveitar: str | None = None) -> dict:
    """Pede ao Jev a carga de cada palavra da lista que ainda não está em ``saida``. Grava a cada
    ``GRAVAR_A_CADA`` palavras e no fim, mesmo quando o teto ou uma sequência de falhas interrompe.

    ``reaproveitar`` (id de outro banco): as palavras que ele já rotulou com o mesmo modelo são copiadas, sem chamada
    (``itens_reaproveitaveis``)."""
    palavras = ler_lista(id_)
    saida = saida or caminho_banco(id_)
    nome_modelo = MODELO_SINTETICO if transporte.sintetico else modelo
    itens = {i["palavra"]: i for i in _ler_itens(saida)} if saida.is_file() else {}
    outros = sorted({i["modelo"] for i in itens.values()} - {nome_modelo})
    if outros:
        raise ErroMente(f"{saida.name} já tem rótulos de outro modelo ({', '.join(outros)}); use outra --saida ou outro --id")
    ja = sum(1 for p in palavras if p in itens)
    copiadas = 0
    if reaproveitar:
        antigos = itens_reaproveitaveis(reaproveitar, nome_modelo)
        for p in palavras:
            if p not in itens and p in antigos:
                itens[p] = antigos[p]
                copiadas += 1
    pendentes = [p for p in palavras if p not in itens]
    data = data or dt.date.today().isoformat()
    custo0 = transporte.custo_total
    trava = asyncio.Semaphore(max(1, concorrencia))
    estado = {"parar": None, "falhas": 0, "seguidas": 0, "novos": 0, "ultimo_erro": None}

    async def uma(palavra: str) -> None:
        async with trava:
            if estado["parar"]:
                return
            try:
                resp, _ = await consultar(transporte, modelo, estado_da_palavra(palavra), perguntas(), fallback_llm=False)
                itens[palavra] = {"palavra": palavra, "carga": carga_de_respostas(resp), "modelo": nome_modelo, "data": data}
            except TetoExcedido as e:
                estado["parar"] = str(e)
                return
            except ErroMente as e:
                estado["falhas"] += 1
                estado["seguidas"] += 1
                estado["ultimo_erro"] = f"{type(e).__name__}: {str(e)[:200]}"
                if estado["seguidas"] >= FALHAS_SEGUIDAS_PARA_PARAR:
                    estado["parar"] = f"{FALHAS_SEGUIDAS_PARA_PARAR} falhas seguidas ({estado['ultimo_erro']})"
                return
            estado["seguidas"] = 0
            estado["novos"] += 1
            if estado["novos"] % GRAVAR_A_CADA == 0:
                _gravar_banco(saida, id_, palavras, itens)

    try:
        await asyncio.gather(*(uma(p) for p in pendentes))
    finally:
        if itens:
            _gravar_banco(saida, id_, palavras, itens)
    faltam = sum(1 for p in palavras if p not in itens)
    copia = {"reaproveitadas": copiadas, "reaproveitadas_de": f"conceitos-{reaproveitar}"} if reaproveitar else {}
    return {"arquivo": str(saida), "modelo": nome_modelo, "total": len(palavras), "ja_rotuladas": ja, **copia,
            "novas": estado["novos"], "falhas": estado["falhas"], "pendentes": faltam, "custo_usd": round(transporte.custo_total - custo0, 6),
            "estado": "completo" if not faltam else f"incompleto: {estado['parar'] or estado['ultimo_erro']}"}


# ---------------- CLI ----------------
async def _sondar(a) -> dict:
    from . import ativacao, versoes as vs

    cfg = copy.deepcopy(vs.carregar(f"v6-{a.persona}").config)
    transporte = criar_transporte(a.backend, a.teto)
    consultas = await ativacao.consultas(transporte, cfg, a.frase)
    cands = await ativacao.candidatas(transporte, cfg, consultas)
    return {"consultas": [r for r, _ in consultas], "acesos": len(cands),
            "abas": [{k: c[k] for k in ("tipo", "texto", "sentimento", "ativacao", "intensidade", "pontuacao", "via")}
                     for c in ativacao.competir(cands, cfg.abas_n)],
            "custo_usd": round(transporte.custo_total, 6)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.conceitos", description="Banco de conceitos afetivos.")
    sub = p.add_subparsers(dest="comando", required=True)
    r = sub.add_parser("rotular", help="pede ao Jev a carga afetiva de cada palavra (retoma de onde parou)")
    r.add_argument("--backend", choices=["mock", "openrouter", "gateway"], default="mock")
    r.add_argument("--mock", action="store_true", help="atalho para --backend mock")
    r.add_argument("--teto", type=float, default=None, help="teto de custo em US$ (obrigatório fora do mock)")
    r.add_argument("--concorrencia", type=int, default=6)
    r.add_argument("--id", default="v1")
    r.add_argument("--reaproveitar", default=None, metavar="ID",
                   help="copia, sem chamada, os rótulos do mesmo modelo que o banco ID já tem (ex.: --id v2 --reaproveitar v1)")
    r.add_argument("--modelo", default=None)
    r.add_argument("--saida", default=None, help="arquivo de saída (padrão: o banco do projeto; no mock, em saidas/)")
    e = sub.add_parser("estimar", help="custo estimado da rotulagem, sem rede")
    e.add_argument("--id", default="v1")
    e.add_argument("--reaproveitar", default=None, metavar="ID", help="desconta o que o banco ID já tem rotulado")
    s = sub.add_parser("sondar", help="mostra o que uma frase acende (só embeddings; nenhuma chamada ao Jev)")
    s.add_argument("frase")
    s.add_argument("--persona", default="dalva-manaus")
    s.add_argument("--backend", choices=["mock", "openrouter", "gateway"], default="mock")
    s.add_argument("--teto", type=float, default=0.01)
    a = p.parse_args(argv)
    try:
        if a.comando == "estimar":
            from . import estimativa

            res = estimativa.estimar_rotulagem(a.id, reaproveitar=a.reaproveitar)
            print(json.dumps(res, ensure_ascii=False, indent=1))
            return 0
        if a.comando == "sondar":
            print(json.dumps(asyncio.run(_sondar(a)), ensure_ascii=False, indent=1))
            return 0
        backend = "mock" if a.mock else a.backend
        if backend != "mock" and not a.teto:
            print("erro: backend pago exige --teto", file=sys.stderr)
            return 2
        saida = Path(a.saida) if a.saida else (db.pasta_saidas() / f"conceitos-{a.id}-mock.json" if backend == "mock" else None)
        if backend == "mock" and saida.resolve() == caminho_banco(a.id).resolve():
            print("erro: o mock não grava no banco do projeto", file=sys.stderr)
            return 2
        from .config import Config

        res = asyncio.run(rotular(criar_transporte(backend, a.teto), a.modelo or Config().modelo_instinto, a.id, saida,
                                  a.concorrencia, reaproveitar=a.reaproveitar))
    except ErroMente as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return 1
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["estado"] == "completo" else 1


if __name__ == "__main__":
    raise SystemExit(main())
