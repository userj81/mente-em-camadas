"""Testes do contrato de eventos por turno (v0) e das melhorias multi-turno (DETS no planejador + ultima_marca)."""

from __future__ import annotations

import asyncio
import json
import threading
import time
import urllib.request

from mente import api, eventos, executor, integrador, pipeline, planejador, versoes as vs
from mente.estado import EstadoConversa
from mente.mock import TransporteMock


def test_contrato_eventos_ordem_campos_e_jsonl(tmp_path):
    arq = tmp_path / "turno.jsonl"
    pub = eventos.PublicadorEventos(arq)
    v = vs.carregar("v32-dalva-manaus")
    t = TransporteMock(atrasos={"decidir": 0.01, "integrador": 0.01})
    est = EstadoConversa(acoes=executor.estado_inicial())

    res = asyncio.run(pipeline.executar(t, v.config, "Cadê o meu pedido P-1003? Tá atrasado!", (), estado=est, publicador=pub))
    assert res.fala

    linhas = [json.loads(x) for x in arq.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert [e["tipo"] for e in linhas] == ["mensagem", "instinto", "racional", "fala", "fim"]
    assert all(e["v"] == 0 and e["turno"] == 1 for e in linhas)

    tempos = [e["t"] for e in linhas]
    assert tempos[0] == 0.0
    assert tempos == sorted(tempos)

    ev_msg, ev_ins, ev_rac, ev_fala, ev_fim = linhas
    assert ev_msg["texto"] == "Cadê o meu pedido P-1003? Tá atrasado!"
    assert set(ev_ins["painel"].keys()) == set(eventos.DIMS_PAINEL)
    assert ev_ins["reflexo"] is None or (isinstance(ev_ins["reflexo"], str) and not ev_ins["reflexo"].startswith("["))
    assert 0.0 <= ev_rac["controle"] <= 1.0
    assert 0.0 <= ev_rac["conflito"] <= 1.0
    assert isinstance(ev_fala["texto"], str) and len(ev_fala["texto"]) > 0
    assert isinstance(ev_fala["rompante"], bool)
    assert ev_fim["tipo"] == "fim"


def test_eventos_desligado_nao_altera_resultado():
    v = vs.carregar("v26-dalva-manaus")
    r_sem = asyncio.run(pipeline.executar(TransporteMock(), v.config, "Oi, tudo bem?", (), estado=EstadoConversa(acoes=executor.estado_inicial())))
    pub = eventos.PublicadorEventos()
    r_com = asyncio.run(pipeline.executar(TransporteMock(), v.config, "Oi, tudo bem?", (), estado=EstadoConversa(acoes=executor.estado_inicial()), publicador=pub))
    assert r_sem.modo == r_com.modo
    assert r_sem.fala == r_com.fala
    assert len(pub.historico) == 5


def test_servidor_sse_entrega_eventos_em_tempo_real_127():
    pub = eventos.PublicadorEventos()
    srv = eventos.ServidorEventosSSE(pub, porta=0).iniciar()
    recebidos: list[dict] = []

    def _ler():
        with urllib.request.urlopen(f"http://127.0.0.1:{srv.porta}/eventos", timeout=5) as resp:
            for raw in resp:
                linha = raw.decode("utf-8").strip()
                if linha.startswith("data: "):
                    recebidos.append(json.loads(linha[6:]))
                    if len(recebidos) == 2:
                        break

    th = threading.Thread(target=_ler, daemon=True)
    th.start()
    time.sleep(0.15)
    pub.emitir(eventos.ev_mensagem(1, 0.0, "olá"))
    pub.emitir(eventos.ev_fim(1, 0.25))
    th.join(timeout=3)
    srv.parar()

    assert [e["tipo"] for e in recebidos] == ["mensagem", "fim"]
    assert recebidos[0]["texto"] == "olá"


def test_api_sse_desligado_por_padrao_e_funciona_quando_ligado():
    pub = eventos.PublicadorEventos()
    srv = api.criar_servidor(0, fabrica_transporte=lambda b, t: TransporteMock(), publicador=pub)
    porta = srv.server_address[1]
    th_srv = threading.Thread(target=srv.serve_forever, daemon=True)
    th_srv.start()
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{porta}/conversar",
            data=json.dumps({"versao": "v26-dalva-manaus", "mensagem": "Oi, qual o preço do cimento?"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            body = json.loads(r.read().decode("utf-8"))
        assert body["fala"]
        assert [e["tipo"] for e in pub.historico] == ["mensagem", "instinto", "racional", "fala", "fim"]
    finally:
        pub.fechar()
        srv.shutdown()
        srv.server_close()


def test_planejador_usa_episodio_dets_como_fallback_de_pedido():
    mundo = executor.estado_inicial()["mundo"]
    ex = executor.Executor(executor.estado_inicial(), "Como ficou o meu liquidificador?", 2)
    args, falta = planejador.argumentos_do_contexto(
        "consultar_pedido",
        "Oi, lembra de mim? Como ficou aquele caso do meu liquidificador da semana passada?",
        (),
        mundo,
        ex=ex,
        fatos_acumulados=True,
        episodios_texto=["Cliente teve copo do liquidificador rachado no pedido P-1001; troca aberta."],
    )
    assert falta is None
    assert args["pedido"] == "P-1001"


def test_estado_persiste_ultima_marca_e_integrador_avisa_para_nao_repetir():
    est = EstadoConversa(ultima_marca="[suspira]")
    restaurado = EstadoConversa.de_dict(est.para_dict())
    assert restaurado.ultima_marca == "[suspira]"

    from mente.conflito import Nota
    from mente.painel import Painel
    from mente.racional import Rascunho

    msgs = integrador.montar_mensagens(
        "E agora?",
        Rascunho("Tudo certo.", "", 1.0),
        Painel(0.1, 0.1, 0.5, 0.5, 0.1, 0.1, 0.5, "acolher", 0.5, 3.0, 2.0),
        Nota(0.0, "sem_conflito"),
        "regulado",
        ultima_marca="[suspira]",
    )
    assert "NÃO repita essa mesma marca de tom agora" in msgs[-1]["content"]
    assert "[suspira]" in msgs[-1]["content"]
