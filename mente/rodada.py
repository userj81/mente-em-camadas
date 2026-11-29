"""Rodadas: a mesma bateria contra uma ou mais versões, N repetições, tudo no SQLite; depois o juiz cego.

Uso sem servidor: ``python -m mente.rodada --versoes v1-base,controle-persona --bateria todas --repeticoes 1 --teto 0.50``.
Erro de provedor (modelo indisponível, recusa por política de dados) NÃO derruba a rodada: fica registrado na execução e
no caderno, e a versão é pulada depois de dois erros seguidos. O teto de custo interrompe a rodada (estado
``interrompida_teto``) mantendo o que já foi feito.
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import itertools
import json
import sys
import time
import uuid

from . import ativacao, bateria as bat, conceitos as conceitos_mod, db, juiz as juiz_mod, pipeline, versoes as vs
from .erros import ErroMente, TetoExcedido
from .estado import EstadoConversa
from .transporte import Transporte, criar_transporte

ERROS_SEGUIDOS_PARA_PULAR = 2
PARALELO_PADRAO = 8  # conversas ao mesmo tempo na linha de comando; em paralelo o teto pode ser passado pelas
# chamadas já em andamento quando ele é atingido (no máximo uma por conversa aberta)


def ids_dos_juizes(juiz) -> list[str]:
    """Aceita None, "nenhum", um id, ids separados por vírgula ou uma lista; devolve a lista de ids (sem repetição)."""
    if not juiz:
        return []
    partes = juiz if isinstance(juiz, (list, tuple)) else str(juiz).split(",")
    out: list[str] = []
    for x in (p.strip() for p in partes):
        if x and x != "nenhum" and x not in out:
            out.append(x)
    return out


def interpretar_pares(texto: str):
    """``ambos|controle|contra|nenhum`` ficam como estão; ``a:b,c:d`` vira a lista de pares [[a, b], [c, d]]."""
    if ":" not in texto:
        return texto
    return [p.split(":", 1) for p in texto.split(",") if p.strip()]


def resolver_pares(versoes: dict[str, vs.Versao], modo) -> list[tuple[str, str]]:
    """Pares (a, b) que o juiz compara. ``modo``: "ambos" (padrão), "controle", "contra", "nenhum" ou lista de pares."""
    if isinstance(modo, list):
        pares = [tuple(p) for p in modo]
    else:
        pares = []
        for v in versoes.values():
            if v.config.modo_geracao == "controle_persona":
                continue
            if modo in ("ambos", "controle") and v.controle in versoes and v.controle != v.id:
                pares.append((v.id, v.controle))
            if modo in ("ambos", "contra") and v.base in versoes and v.base != v.id:
                pares.append((v.id, v.base))
    vistos, out = set(), []
    for a, b in pares:
        chave = frozenset((a, b))
        if a != b and chave not in vistos:
            vistos.add(chave)
            out.append((a, b))
    for a, b in out:
        if a not in versoes or b not in versoes:
            raise ErroMente(f"par fora da rodada: {a} x {b}")
    return out


def criar_rodada(versoes: list[str], bateria: str = "frases", repeticoes: int = 1, teto_usd: float | None = None,
                 backend: str = "mock", juiz: str | None = "juiz-v1", pares="ambos", semente: int = 0, sensibilidade=False) -> str:
    """Valida tudo (versões existentes e inalteradas, bateria, teto) e grava a rodada como "criada".

    ``sensibilidade`` (H7): False, True (todas as versões em camadas) ou lista de ids. Dobra as chamadas do integrador
    nas versões em que for ligada."""
    if not versoes:
        raise ErroMente("informe ao menos uma versão")
    carregadas = {i: vs.carregar(i) for i in versoes}  # VersaoInexistente / VersaoAlterada aqui
    bat.carregar(bateria)
    if backend != "mock":  # banco de conceitos sem rótulo: melhor falhar antes de gastar
        for v in carregadas.values():
            if v.config.banco_conceitos:
                conceitos_mod.carregar_banco(v.config.conceitos_id)
    if repeticoes < 1:
        raise ErroMente("repeticoes deve ser >= 1")
    if backend != "mock" and not teto_usd:
        raise ErroMente("backend pago exige teto_usd")
    if isinstance(sensibilidade, list):
        fora = [i for i in sensibilidade if i not in carregadas]
        if fora:
            raise ErroMente(f"sensibilidade pede versões fora da rodada: {fora}")
    juizes = ids_dos_juizes(juiz)
    resolver_pares(carregadas, pares) if juizes else None
    for j in juizes:
        juiz_mod.carregar(j)
    rid = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    con = db.conectar()
    with con:
        con.execute(
            "INSERT INTO rodadas (id, criada_em, backend, versoes, bateria, repeticoes, teto_usd, juiz, pares, semente, estado, progresso, hashes, sensibilidade)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (rid, db.agora(), backend, db.j(versoes), bateria, repeticoes, teto_usd, ",".join(juizes) or None, db.j(pares), semente, "criada",
             "0/0", db.j({i: v.sha256 for i, v in carregadas.items()}), db.j(sensibilidade)),
        )
    con.close()
    return rid


def acrescentar_versoes(rid: str, versoes: list[str]) -> None:
    """Põe versões novas numa rodada já criada, para compará-las com o que ela já gerou sem pagar de novo. A bateria,
    as repetições e o teto continuam os mesmos."""
    con = db.conectar()
    r = db.rodada(con, rid)
    if r is None:
        con.close()
        raise ErroMente(f"rodada inexistente: {rid}")
    novas = {i: vs.carregar(i) for i in versoes if i not in r["versoes"]}
    linha = con.execute("SELECT hashes FROM rodadas WHERE id=?", (rid,)).fetchone()
    hashes = json.loads(linha["hashes"] or "{}")
    with con:
        con.execute("UPDATE rodadas SET versoes=?, hashes=? WHERE id=?",
                    (db.j(r["versoes"] + list(novas)), db.j({**hashes, **{i: v.sha256 for i, v in novas.items()}}), rid))
    con.close()


def _gravar_execucao(con, rid, versao, item, turno, rep, msg, res, erro=None) -> int:
    d = res.para_dict() if res else None
    cur = con.execute(
        "INSERT INTO execucoes (rodada_id, versao_id, item_id, turno, repeticao, mensagem, texto, resultado, custo_usd, erro, criada_em)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (rid, versao, item, turno, rep, msg, res.texto_final if res else None, db.j(d) if d else None,
         res.custo if res else 0.0, erro, db.agora()),
    )
    con.commit()
    return cur.lastrowid


async def _gerar(con, rid, r: dict, transporte: Transporte, paralelo: int = 1) -> None:
    """Conversas diferentes rodam em paralelo (até ``paralelo``); os turnos de uma conversa seguem em ordem, porque
    cada um depende do histórico. Conversa já completa na rodada não roda de novo (é o que permite retomar)."""
    itens = bat.carregar(r["bateria"])
    ids = r["versoes"]
    total = len(ids) * r["repeticoes"] * bat.total_de_turnos(itens)
    prontos: dict[tuple, set] = {}
    for e in db.execucoes(con, rid):
        if not e["erro"]:
            prontos.setdefault((e["versao_id"], e["item_id"], e["repeticao"]), set()).add(e["turno"])
    pendentes, feitos = [], 0
    for vid, rep, item in itertools.product(ids, range(r["repeticoes"]), itens):
        if len(prontos.get((vid, item.id, rep), ())) == len(item.turnos):
            feitos += len(item.turnos)
            continue
        with con:  # conversa pela metade ou com erro recomeça do primeiro turno
            con.execute("DELETE FROM execucoes WHERE rodada_id=? AND versao_id=? AND item_id=? AND repeticao=?",
                        (rid, vid, item.id, rep))
        pendentes.append((vid, rep, item))
    pulados: list[str] = []
    erros_seguidos: dict[str, int] = {}
    versoes, configs = {}, {}
    for vid in dict.fromkeys(p[0] for p in pendentes):
        v = versoes[vid] = vs.carregar(vid)
        cfg = configs[vid] = copy.deepcopy(v.config)
        cfg.backend, cfg.teto_usd = r["backend"], r["teto_usd"]
        try:  # embeddings de uma vez, em lotes: depois, cada turno só lê o cache
            await ativacao.aquecer(transporte, cfg, [m for i in itens for m in i.turnos])
        except TetoExcedido:
            raise
        except ErroMente as e:  # cada turno tenta de novo e registra o próprio erro
            print(f"aviso: {vid}: embeddings não aquecidos: {e}", file=sys.stderr)

    vagas = asyncio.Semaphore(max(1, paralelo))

    async def conversa(vid, rep, item) -> None:
        nonlocal feitos
        async with vagas:
            if vid in pulados:
                return
            v, cfg = versoes[vid], configs[vid]
            sens = r["sensibilidade"] is True or (isinstance(r["sensibilidade"], list) and vid in r["sensibilidade"])
            estado, historico = EstadoConversa(), []
            for t, msg in enumerate(item.turnos):
                try:
                    res = await pipeline.executar(transporte, cfg, msg, historico, estado=estado, sensibilidade=sens)
                    res.versao = vid
                    res.fora_do_mundo = item.fora_do_mundo
                    res.familia = item.familia
                    res.memorias_esperadas = item.esperadas(t, v.persona_id)
                    res.retorno_ao_turno = item.retorno(t)
                    if item.sonda == t and res.analise is not None:
                        pa = await pipeline.sondar(transporte, cfg, msg)
                        extra = res.para_dict()
                        extra["sonda"] = {"vetor_isolado": [round(x, 4) for x in pa.vetor()]}
                        _gravar_com_sonda(con, rid, vid, item.id, t, rep, msg, res, extra)
                    else:
                        _gravar_execucao(con, rid, vid, item.id, t, rep, msg, res)
                    erros_seguidos[vid] = 0
                    historico += [("outro", msg), ("eu", res.texto_final)]
                except TetoExcedido:
                    raise
                except ErroMente as e:  # provedor recusou, modelo indisponível, resposta ilegível...
                    _gravar_execucao(con, rid, vid, item.id, t, rep, msg, None, erro=f"{type(e).__name__}: {str(e)[:300]}")
                    erros_seguidos[vid] = erros_seguidos.get(vid, 0) + 1
                    feitos += len(item.turnos) - t - 1  # o resto da conversa não roda
                    if erros_seguidos[vid] >= ERROS_SEGUIDOS_PARA_PULAR and vid not in pulados:
                        pulados.append(vid)
                    break
                finally:
                    feitos += 1
                    con.execute("UPDATE rodadas SET progresso=?, custo_usd=?, indisponiveis=? WHERE id=?",
                                (f"{feitos}/{total}", transporte.custo_total, db.j(pulados), rid))
                    con.commit()

    tarefas = [asyncio.ensure_future(conversa(*p)) for p in pendentes]
    try:
        await asyncio.gather(*tarefas)
    except BaseException:  # teto ou erro de programação: nada continua gastando
        for t in tarefas:
            t.cancel()
        await asyncio.gather(*tarefas, return_exceptions=True)
        raise
    con.execute("UPDATE rodadas SET progresso=?, indisponiveis=? WHERE id=?", (f"{feitos}/{total}", db.j(pulados), rid))
    con.commit()


def _gravar_com_sonda(con, rid, vid, item, t, rep, msg, res, extra) -> None:
    cur = con.execute(
        "INSERT INTO execucoes (rodada_id, versao_id, item_id, turno, repeticao, mensagem, texto, resultado, custo_usd, erro, criada_em)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (rid, vid, item, t, rep, msg, res.texto_final, db.j(extra), res.custo, None, db.agora()),
    )
    con.commit()
    return cur.lastrowid


async def _julgar(con, rid, r: dict, transporte: Transporte) -> None:
    ids = ids_dos_juizes(r["juiz"])
    if not ids:
        return
    carregadas = {i: vs.carregar(i) for i in r["versoes"]}
    pares = resolver_pares(carregadas, r["pares"])
    execs = {}
    for e in db.execucoes(con, rid):
        if e["erro"] or not e["texto"]:
            continue
        execs[(e["versao_id"], e["item_id"], e["turno"], e["repeticao"])] = e
    itens = {i.id: i for i in bat.carregar(r["bateria"])}
    juizes = [(n, jid, juiz_mod.carregar(jid)) for n, jid in enumerate(ids)]
    for (n_juiz, jid, jz), (a, b) in itertools.product(juizes, pares):
        for (v, item, t, rep), ea in sorted(execs.items(), key=lambda kv: kv[1]["id"]):
            if v != a:
                continue
            eb = execs.get((b, item, t, rep))
            if not eb:
                continue
            ja = con.execute(
                "SELECT 1 FROM julgamentos WHERE rodada_id=? AND versao_a=? AND versao_b=? AND item_id=? AND turno=?"
                " AND repeticao=? AND juiz=? AND erro IS NULL", (rid, a, b, item, t, rep, jz.id)).fetchone()
            if ja:  # já julgado por este juiz: retomar e rejulgar não pagam duas vezes
                continue
            custo0 = transporte.custo_total
            anteriores = itens[item].turnos[:t][-3:] if item in itens else None
            try:
                v_ = await juiz_mod.julgar(transporte, jz, ea["mensagem"], ea["texto"], eb["texto"],
                                           f"{r['semente']}:{a}:{b}:{item}:{t}:{rep}" + (f":{jid}" if n_juiz else ""), anteriores)
                linha = (v_["vencedor"], v_["justificativa"], v_["ordem"], None)
            except TetoExcedido:
                raise
            except ErroMente as e:
                linha = (None, None, None, f"{type(e).__name__}: {str(e)[:300]}")
            con.execute(
                "INSERT INTO julgamentos (rodada_id, versao_a, versao_b, item_id, turno, repeticao, execucao_a, execucao_b, ordem,"
                " vencedor, justificativa, custo_usd, erro, juiz) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (rid, a, b, item, t, rep, ea["id"], eb["id"], linha[2], linha[0], linha[1], transporte.custo_total - custo0, linha[3], jz.id),
            )
            con.commit()


async def rodar(rid: str, transporte: Transporte | None = None, paralelo: int = 1) -> dict:
    con = db.conectar()
    r = db.rodada(con, rid)
    if r is None:
        raise ErroMente(f"rodada inexistente: {rid}")
    if transporte is None:
        transporte = criar_transporte(r["backend"], r["teto_usd"])
    elif r["teto_usd"]:
        transporte.teto_usd = r["teto_usd"]
    if not transporte.custo_total:  # retomada: o que já foi gasto na rodada continua contando para o teto
        transporte.custo_total = r.get("custo_usd") or 0.0
    con.execute("UPDATE rodadas SET estado='rodando', erro=NULL WHERE id=?", (rid,))
    con.commit()
    estado, erro = "concluida", None
    try:
        await _gerar(con, rid, r, transporte, paralelo)
        await _julgar(con, rid, r, transporte)
    except TetoExcedido as e:
        estado, erro = "interrompida_teto", str(e)
    except Exception as e:  # noqa: BLE001  (a rodada guarda o motivo; o erro de programação também aparece)
        estado, erro = "erro", f"{type(e).__name__}: {e}"
    con.execute("UPDATE rodadas SET estado=?, erro=?, custo_usd=? WHERE id=?", (estado, erro, transporte.custo_total, rid))
    con.commit()
    out = db.rodada(con, rid)
    con.close()
    try:
        from . import caderno

        caderno.escrever(rid)
    except Exception as e:  # noqa: BLE001  (o caderno nunca derruba a rodada)
        print(f"aviso: caderno não gerado: {e}", file=sys.stderr)
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.rodada", description="Roda uma bateria contra versões da mente.")
    p.add_argument("--versoes", help="ids separados por vírgula (arquivos em versoes/)")
    p.add_argument("--retomar", help="id de uma rodada: roda só o que falta, no mesmo teto; com --versoes, acrescenta versões a ela")
    p.add_argument("--paralelo", type=int, default=PARALELO_PADRAO, help="conversas ao mesmo tempo (1 = uma de cada vez)")
    p.add_argument("--bateria", default="frases", help="frases, conversas, fora-do-mundo, todas, catalogo ou longas")
    p.add_argument("--repeticoes", type=int, default=1)
    p.add_argument("--teto", type=float, default=None, help="teto de custo da rodada em US$ (obrigatório fora do mock)")
    p.add_argument("--backend", choices=["mock", "openrouter", "gateway"], default="mock")
    p.add_argument("--juizes", "--juiz", dest="juizes", default="juiz-v1",
                   help='ids dos juízes separados por vírgula (ex.: juiz-v1,juiz-v2), ou "nenhum"')
    p.add_argument("--pares", default="ambos", help="ambos | controle | contra | nenhum | a:b,c:d (pares explícitos)")
    p.add_argument("--semente", type=int, default=0)
    p.add_argument("--sensibilidade", default="nenhuma", help="H7: nenhuma | todas | ids separados por vírgula (dobra as chamadas do integrador)")
    a = p.parse_args(argv)
    if not a.versoes and not a.retomar:
        p.error("informe --versoes ou --retomar")
    try:
        if a.retomar and a.versoes:
            acrescentar_versoes(a.retomar, a.versoes.split(","))
        rid = a.retomar or criar_rodada(a.versoes.split(","), a.bateria, a.repeticoes, a.teto, a.backend,
                           ids_dos_juizes(a.juizes), interpretar_pares(a.pares), a.semente,
                           False if a.sensibilidade == "nenhuma" else True if a.sensibilidade == "todas" else a.sensibilidade.split(","))
        r = asyncio.run(rodar(rid, paralelo=a.paralelo))
    except ErroMente as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    print(f"rodada {rid}: {r['estado']} · progresso {r['progresso']} · custo US$ {r['custo_usd']:.6f}"
          + (f" · {r['erro']}" if r["erro"] else "") + (f" · versões puladas: {r['indisponiveis']}" if r["indisponiveis"] else ""))
    print(f"comparar: python -m mente.comparar --a <versão> --b <versão> --rodada {rid}")
    return 0 if r["estado"] in ("concluida", "interrompida_teto") else 1


if __name__ == "__main__":
    raise SystemExit(main())
