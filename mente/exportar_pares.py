"""Exporta pares de falas para juízes humanos votarem às cegas.

Uso: ``python -m mente.exportar_pares --rodada ID --pares a,b --saida pares.json [--semente 0] [--so-retornos]``.

Gera DOIS arquivos:

- ``<saida>``: só o que a pessoa que vota pode ver: um id opaco, a situação e as duas falas (ordem embaralhada por
  semente). Nenhum nome de versão, modelo, custo, painel ou modo;
- ``<saida>.gabarito.json``: liga cada id às versões (e ao tamanho de cada fala). **Nunca vai junto com os pares.**

Os votos voltam em JSON e ``python -m mente.importar_votos`` calcula o placar humano.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import secrets
import sys
from pathlib import Path

from . import bateria as bat, db, higiene
from .erros import ErroMente


def _id_opaco(sal: str, rodada: str, chave: tuple) -> str:
    """Id sem relação reconstruível com as versões: o sal é aleatório por exportação e fica só no gabarito."""
    return "p" + hashlib.sha256(f"{sal}|{rodada}|{chave}".encode()).hexdigest()[:10]


def exportar(rodada: str, pares: list[tuple[str, str]], semente: int = 0, con=None,
             so_retornos: bool = False) -> tuple[dict, dict]:
    """Devolve (pares_cegos, gabarito). Só entram turnos que as duas versões geraram sem erro. ``so_retornos``: só os
    turnos que a bateria marca como retorno a um assunto anterior."""
    fechar = con is None
    con = con or db.conectar()
    try:
        r = db.rodada(con, rodada)
        if r is None:
            raise ErroMente(f"rodada inexistente: {rodada}")
        itens = {i.id: i for i in bat.carregar(r["bateria"])}
        visiveis, gabarito = [], {}
        sal = secrets.token_hex(8)
        for a, b in pares:
            for v in (a, b):
                if v not in r["versoes"]:
                    raise ErroMente(f"a versão {v} não está na rodada {rodada}")
            ex = {}
            for e in db.execucoes(con, rodada):
                if not e["erro"] and e["texto"] and e["versao_id"] in (a, b):
                    ex[(e["versao_id"], e["item_id"], e["turno"], e["repeticao"])] = e
            for (v, item, t, rep), ea in sorted(ex.items(), key=lambda kv: kv[1]["id"]):
                if v != a or (b, item, t, rep) not in ex:
                    continue
                if so_retornos and (item not in itens or itens[item].retorno(t) is None):
                    continue
                eb = ex[(b, item, t, rep)]
                pid = _id_opaco(sal, rodada, (a, b, item, t, rep))
                primeira_a = random.Random(f"{semente}:{rodada}:{a}:{b}:{item}:{t}:{rep}").random() < 0.5
                f1, f2 = (ea["texto"], eb["texto"]) if primeira_a else (eb["texto"], ea["texto"])
                v1, v2 = (a, b) if primeira_a else (b, a)
                anteriores = itens[item].turnos[:t][-3:] if item in itens and t else []
                visiveis.append({"id": pid, "mensagens_anteriores": anteriores, "situacao": ea["mensagem"], "fala_1": f1, "fala_2": f2})
                gabarito[pid] = {"versao_1": v1, "versao_2": v2, "palavras_1": len(higiene.palavras_da_fala(f1)),
                                 "palavras_2": len(higiene.palavras_da_fala(f2))}
        random.Random(f"{semente}:{rodada}:ordem").shuffle(visiveis)  # a ordem do arquivo também não denuncia o par
        return ({"instrucao": "Para cada par, diga qual fala soa mais como uma pessoa de verdade falando (1, 2 ou empate).",
                 "pares": visiveis},
                {"rodada": rodada, "semente": semente, "sal": sal, "gabarito": gabarito})
    finally:
        if fechar:
            con.close()


def caminho_do_gabarito(saida: Path) -> Path:
    return saida.with_name(saida.name + ".gabarito.json")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.exportar_pares")
    p.add_argument("--rodada", required=True)
    p.add_argument("--pares", required=True, help="a,b (vários pares separados por ponto e vírgula: a,b;c,d)")
    p.add_argument("--saida", required=True, help="arquivo dos pares cegos; o gabarito vai em <saida>.gabarito.json")
    p.add_argument("--semente", type=int, default=0)
    p.add_argument("--so-retornos", action="store_true", help="só os turnos que retomam um assunto (bateria longas)")
    a = p.parse_args(argv)
    try:
        pares = [tuple(x.strip() for x in par.split(",")) for par in a.pares.split(";") if par.strip()]
        if not pares or any(len(x) != 2 or x[0] == x[1] for x in pares):
            raise ErroMente("--pares: use a,b com duas versões diferentes")
        cegos, gab = exportar(a.rodada, pares, a.semente, so_retornos=a.so_retornos)
    except ErroMente as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    saida = Path(a.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(cegos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    gabarito = caminho_do_gabarito(saida)
    gabarito.write_text(json.dumps(gab, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(cegos['pares'])} pares em {saida}; gabarito em {gabarito} (não envie o gabarito a quem vota)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
