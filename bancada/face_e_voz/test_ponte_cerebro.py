"""Teste ponta a ponta da ligação Mente (SSE v0) <-> Rosto (servidor.py + PonteCerebro + CamadaMotora)."""

from __future__ import annotations

import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).parent.parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).parent))

import servidor as srv_rosto
from mente import api as api_mente, eventos as ev_mod
from mente.mock import TransporteMock


def test_ponte_cerebro_consome_sse_da_mente_e_emite_quadros_vivos():
    pub = ev_mod.PublicadorEventos()
    s_mente = api_mente.criar_servidor(0, fabrica_transporte=lambda b, t: TransporteMock(), publicador=pub)
    p_mente = s_mente.server_address[1]
    th_m = threading.Thread(target=s_mente.serve_forever, daemon=True)
    th_m.start()

    s_rosto = srv_rosto.criar_servidor(
        0,
        eventos_url=f"http://127.0.0.1:{p_mente}/eventos",
        mente_url=f"http://127.0.0.1:{p_mente}",
        versao_padrao="v32-dalva-manaus",
        usar_voz=False,
    )
    p_rosto = s_rosto.server_address[1]
    th_r = threading.Thread(target=s_rosto.serve_forever, daemon=True)
    th_r.start()

    try:
        # Aguarda o consumidor SSE conectar
        for _ in range(30):
            with urllib.request.urlopen(f"http://127.0.0.1:{p_rosto}/api/status", timeout=5) as r:
                st = json.loads(r.read().decode("utf-8"))
            if st["conectado_sse"]:
                break
            time.sleep(0.05)
        assert st["conectado_sse"] is True

        # Envia uma conversa pela rota da página do rosto -> mente -> SSE -> CamadaMotora
        req = urllib.request.Request(
            f"http://127.0.0.1:{p_rosto}/api/conversar",
            data=json.dumps({"mensagem": "Meu pedido P-1003 atrasou demais!", "backend": "mock"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            resp = json.loads(r.read().decode("utf-8"))
        assert resp["fala"]

        # Aguarda os 5 eventos chegarem à PonteCerebro
        for _ in range(40):
            with urllib.request.urlopen(f"http://127.0.0.1:{p_rosto}/api/status", timeout=5) as r:
                st2 = json.loads(r.read().decode("utf-8"))
            if st2["eventos_recebidos"] >= 5:
                break
            time.sleep(0.05)
        assert st2["eventos_recebidos"] >= 5

        # Confere que o stream /api/fluxo entrega meta e quadros vivos
        tipos_vistos = []
        with urllib.request.urlopen(f"http://127.0.0.1:{p_rosto}/api/fluxo", timeout=5) as resp_sse:
            for raw in resp_sse:
                linha = raw.decode("utf-8").strip()
                if linha.startswith("data: "):
                    d = json.loads(linha[6:])
                    tipos_vistos.append(d["tipo"])
                    if "quadro" in tipos_vistos and "meta" in tipos_vistos:
                        break
        assert "meta" in tipos_vistos
        assert "quadro" in tipos_vistos
    finally:
        s_rosto.ponte.parar()  # type: ignore[attr-defined]
        s_rosto.shutdown()
        s_rosto.server_close()
        pub.fechar()
        s_mente.shutdown()
        s_mente.server_close()
