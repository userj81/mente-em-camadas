"""API HTTP local (só 127.0.0.1; biblioteca padrão, sem dependências).

  POST /conversar        {versao, mensagem, historico?, conversa_id?, backend?, teto_usd?} -> reflexo, rompante, fala
  GET  /rastro/{id}      o rastro completo de uma execução (painéis crus, nota, prompt do integrador, tempos, custo)
  GET  /versoes          as versões existentes
  GET  /versoes/{id}     uma versão: configuração resolvida e ficha de hipótese
  POST /rodadas          {versoes, bateria?, repeticoes?, teto_usd?, backend?, juiz?, pares?, sensibilidade?} -> 202 + id (roda em segundo plano)
  GET  /rodadas/{id}     estado, progresso e custo
  GET  /comparar?a=&b=&rodada=   métricas lado a lado, placar do juiz, custo e veredito da ficha

A API só RODA versões que existem; criar versão é escrever o arquivo em ``versoes/`` (e a versão registrada não muda).
Backend padrão: ``mock`` (ou MENTE_BACKEND_PADRAO). Backend pago exige ``teto_usd`` e as variáveis de ambiente do
transporte; a chave nunca passa pela API.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import comparar as cmp, db, eventos as ev_mod, rodada as rod, versoes as vs
from .erros import ErroMente
from .estado import EstadoConversa
from .transporte import criar_transporte

HOST = "127.0.0.1"  # fixo de propósito: a API não escuta em outro endereço
LIMITE_CORPO = 1_000_000


class ErroHttp(Exception):
    def __init__(self, codigo: int, msg: str) -> None:
        super().__init__(msg)
        self.codigo, self.msg = codigo, msg


def _backend(corpo: dict) -> tuple[str, float | None]:
    backend = corpo.get("backend") or os.environ.get("MENTE_BACKEND_PADRAO", "mock")
    teto = corpo.get("teto_usd")
    if backend != "mock" and not teto:
        raise ErroHttp(400, "backend pago exige teto_usd")
    return backend, (float(teto) if teto else None)


def conversar(corpo: dict, fabrica, publicador=None) -> dict:
    for c in ("versao", "mensagem"):
        if not isinstance(corpo.get(c), str) or not corpo[c].strip():
            raise ErroHttp(400, f"campo obrigatório: {c}")
    v = vs.carregar(corpo["versao"])
    backend, teto = _backend(corpo)
    con = db.conectar()
    try:
        cid = corpo.get("conversa_id") or uuid.uuid4().hex[:12]
        linha = con.execute("SELECT * FROM conversas WHERE id=?", [cid]).fetchone()
        if linha:
            if linha["versao_id"] != v.id:
                raise ErroHttp(400, "esta conversa pertence a outra versão")
            historico = [tuple(x) for x in json.loads(linha["historico"])]
            estado = EstadoConversa.de_dict(json.loads(linha["estado"]))
        else:
            historico = [tuple(x) for x in corpo.get("historico", [])]
            estado = EstadoConversa()
        if isinstance(corpo.get("cliente_id"), str) and corpo["cliente_id"].strip():
            estado.cliente_id = corpo["cliente_id"].strip()
        import copy

        from . import pipeline

        cfg = copy.deepcopy(v.config)
        cfg.backend, cfg.teto_usd = backend, teto
        if corpo.get("memoria_episodica"):
            cfg.memoria_episodica = True
        res = asyncio.run(pipeline.executar(fabrica(backend, teto), cfg, corpo["mensagem"], historico, estado=estado,
                                            publicador=publicador))
        res.versao = v.id
        eid = rod._gravar_execucao(con, "conversar", v.id, cid, len(historico) // 2, 0, corpo["mensagem"], res)
        historico += [("outro", corpo["mensagem"]), ("eu", res.texto_final)]
        with con:
            con.execute("INSERT OR REPLACE INTO conversas (id, versao_id, estado, historico, atualizada_em) VALUES (?,?,?,?,?)",
                        (cid, v.id, db.j(estado.para_dict()), db.j(historico), db.agora()))
        out = {"execucao_id": eid, "conversa_id": cid, "versao": v.id, "reflexo": res.reflexo, "rompante": res.rompante,
               "fala": res.fala, "modo": res.modo, "custo_usd": round(res.custo, 6),
               "tempos_s": {k: round(x, 3) for k, x in res.tempos.items()}}
        if res.acoes and res.acoes.get("itens"):
            out["acoes"] = [{"acao": i["acao"], "argumentos": i["argumentos"], "estado": i["estado"]} for i in res.acoes["itens"]]
        if res.analise and res.analise.abas_resumo and res.analise.abas_resumo.get("elixir"):
            out["elixir"] = res.analise.abas_resumo["elixir"]
        if res.cambio is not None:
            out["cambio"] = res.cambio
        return out
    finally:
        con.close()


def rastro(id_: str) -> dict:
    if not id_.isdigit():
        raise ErroHttp(400, "o id do rastro é numérico")
    con = db.conectar()
    try:
        r = con.execute("SELECT * FROM execucoes WHERE id=?", [int(id_)]).fetchone()
        if not r:
            raise ErroHttp(404, f"rastro inexistente: {id_}")
        d = dict(r)
        d["resultado"] = json.loads(d["resultado"]) if d["resultado"] else None
        return d
    finally:
        con.close()


def criar_rodada(corpo: dict, fabrica) -> dict:
    backend, teto = _backend(corpo)
    rid = rod.criar_rodada(list(corpo.get("versoes", [])), corpo.get("bateria", "frases"), int(corpo.get("repeticoes", 1)), teto,
                           backend, corpo.get("juizes", corpo.get("juiz", "juiz-v1")) or None, corpo.get("pares", "ambos"), int(corpo.get("semente", 0)), corpo.get("sensibilidade", False))
    transporte = fabrica(backend, teto)  # criado aqui para o erro de configuração (chave ausente) sair na resposta

    def _fundo():
        asyncio.run(rod.rodar(rid, transporte))

    threading.Thread(target=_fundo, name=f"rodada-{rid}", daemon=True).start()
    return {"id": rid, "estado": "criada", "acompanhar": f"/rodadas/{rid}"}


def _responder(h: BaseHTTPRequestHandler, codigo: int, corpo: dict | list) -> None:
    dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
    h.send_response(codigo)
    h.send_header("Content-Type", "application/json; charset=utf-8")
    h.send_header("Content-Length", str(len(dados)))
    h.end_headers()
    h.wfile.write(dados)


def _tratar(h: BaseHTTPRequestHandler, metodo: str) -> None:
    fabrica = h.server.fabrica_transporte  # type: ignore[attr-defined]
    try:
        u = urlparse(h.path)
        partes = [p for p in u.path.split("/") if p]
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        corpo: dict = {}
        if metodo == "POST":
            n = int(h.headers.get("Content-Length") or 0)
            if n > LIMITE_CORPO:
                raise ErroHttp(413, "corpo grande demais")
            try:
                corpo = json.loads(h.rfile.read(n) or b"{}")
            except json.JSONDecodeError as e:
                raise ErroHttp(400, f"JSON inválido: {e}") from e
            if not isinstance(corpo, dict):
                raise ErroHttp(400, "o corpo deve ser um objeto JSON")
        if metodo == "GET" and partes == ["eventos"]:
            pub = getattr(h.server, "publicador_eventos", None)
            if pub is None:
                raise ErroHttp(404, "fluxo de eventos desligado (inicie a API com --eventos)")
            return ev_mod.servir_sse(h, pub)
        if metodo == "POST" and partes == ["conversar"]:
            return _responder(h, 200, conversar(corpo, fabrica, getattr(h.server, "publicador_eventos", None)))
        if metodo == "POST" and partes == ["episodios"]:
            cid_ep = str(corpo.get("cliente_id") or "").strip()
            resumo_ep = str(corpo.get("resumo") or "").strip()
            if not cid_ep or not resumo_ep:
                raise ErroHttp(400, "campos obrigatórios: cliente_id e resumo")
            from . import ponte_elixir

            p_el = ponte_elixir.instancia()
            if not p_el.disponivel():
                raise ErroHttp(503, "motor Elixir indisponível")
            n = p_el.registrar_episodio(cid_ep, {"resumo": resumo_ep, "acoes": list(corpo.get("acoes", [])),
                                                 "valencia": float(corpo.get("valencia", 0.2))})
            return _responder(h, 201, {"cliente_id": cid_ep, "total_episodios": n})
        if metodo == "GET" and len(partes) == 2 and partes[0] == "episodios":
            from . import ponte_elixir

            p_el = ponte_elixir.instancia()
            if not p_el.disponivel():
                raise ErroHttp(503, "motor Elixir indisponível")
            return _responder(h, 200, {"cliente_id": partes[1], "episodios": p_el.lembrar(partes[1], limite=5)})
        if metodo == "POST" and partes == ["rodadas"]:
            return _responder(h, 202, criar_rodada(corpo, fabrica))
        if metodo == "GET" and partes == ["versoes"]:
            out = []
            for i in vs.listar():
                v = vs.carregar(i)
                out.append({"id": v.id, "descricao": v.descricao, "base": v.base, "muda": v.muda})
            return _responder(h, 200, out)
        if metodo == "GET" and len(partes) == 2 and partes[0] == "versoes":
            return _responder(h, 200, vs.carregar(partes[1]).para_dict())
        if metodo == "GET" and len(partes) == 2 and partes[0] == "rastro":
            return _responder(h, 200, rastro(partes[1]))
        if metodo == "GET" and len(partes) == 2 and partes[0] == "rodadas":
            con = db.conectar()
            try:
                r = db.rodada(con, partes[1])
            finally:
                con.close()
            if r is None:
                raise ErroHttp(404, f"rodada inexistente: {partes[1]}")
            return _responder(h, 200, r)
        if metodo == "GET" and partes == ["comparar"]:
            if not q.get("a") or not q.get("b"):
                raise ErroHttp(400, "informe a e b: /comparar?a=<versão>&b=<versão>")
            return _responder(h, 200, cmp.comparar(q["a"], q["b"], q.get("rodada")))
        raise ErroHttp(404, "rota inexistente")
    except ErroHttp as e:
        _responder(h, e.codigo, {"erro": e.msg})
    except vs.VersaoInexistente as e:
        _responder(h, 404, {"erro": str(e)})
    except vs.VersaoAlterada as e:
        _responder(h, 409, {"erro": str(e)})
    except ErroMente as e:
        _responder(h, 400, {"erro": str(e)})
    except Exception as e:  # noqa: BLE001
        _responder(h, 500, {"erro": f"{type(e).__name__}: {e}"})


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        _tratar(self, "GET")

    def do_POST(self):  # noqa: N802
        _tratar(self, "POST")

    def log_message(self, *a):  # silencioso: nada de endereço nem corpo em log
        pass


def criar_servidor(porta: int = 8765, fabrica_transporte=None, publicador=None) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer((HOST, porta), Handler)
    srv.fabrica_transporte = fabrica_transporte or criar_transporte  # type: ignore[attr-defined]
    srv.publicador_eventos = publicador  # type: ignore[attr-defined]
    return srv


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.api", description="API local de evolução da mente (127.0.0.1).")
    p.add_argument("--porta", type=int, default=8765)
    p.add_argument("--eventos", action="store_true", help="Ativa SSE em GET /eventos (contrato v0).")
    p.add_argument("--eventos-arquivo", default="", help="Grava eventos v0 em arquivo .jsonl (implica --eventos).")
    a = p.parse_args(argv)
    pub = ev_mod.PublicadorEventos(a.eventos_arquivo or None) if (a.eventos or a.eventos_arquivo) else None
    srv = criar_servidor(a.porta, publicador=pub)
    extra = " | SSE em /eventos" if pub else ""
    print(f"escutando em http://{HOST}:{srv.server_address[1]}{extra} (Ctrl+C para sair)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if pub is not None:
            pub.fechar()
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
