"""Conversa interativa ao vivo com painel cognitivo (Elixir/OTP + Jev + Executor + H13 + Memória Episódica DETS).

Uso:
    ./rodar-gateway.sh -m mente.chat_vivo --versao v30-dalva-manaus --backend gateway --cliente C-101
    python -m mente.chat_vivo --versao v30-dalva-manaus --backend mock --cliente C-101
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from . import eventos as ev_mod, executor, pipeline, ponte_elixir, versoes as vs
from .estado import EstadoConversa
from .transporte import criar_transporte


def _mostrar_painel(res: pipeline.Resultado, cliente_id: str) -> None:
    a = res.analise
    print("\n--- [PAINEL COGNITIVO AO VIVO] ---")
    if a is not None:
        p = res.painel_final or a.painel
        print(f"  Instinto : emoção={p.emocao or '-'} | valência={p.valencia:.2f} | excitação={p.excitacao:.2f} | modo={res.modo}")
        if a.abas_resumo and a.abas_resumo.get("elixir"):
            el = a.abas_resumo["elixir"]
            abas_txt = ", ".join(x.get("texto", "") for x in (a.abas or [])) or "(nenhuma)"
            print(
                f"  Elixir   : {el.get('motor')} | nós={el.get('total_nos', '-')} | pulso={el.get('tempo_ms', '-')} ms "
                f"| hebb={el.get('sinapses_hebb', '-')} | abas=[{abas_txt}]"
            )
    if res.acoes and res.acoes.get("itens"):
        itens = ", ".join(f"{i['acao']}({i['estado']})" for i in res.acoes["itens"])
        print(f"  Executor : {itens}")
    print(f"  Métricas : tempo={sum(res.tempos.values()):.2f}s | custo=US$ {res.custo:.6f} | cliente={cliente_id}")
    print("----------------------------------\n")


async def rodar(versao_id: str, backend: str, cliente_id: str, teto: float,
                eventos_porta: int = 0, eventos_arquivo: str = "") -> None:
    v = vs.carregar(versao_id)
    tr = criar_transporte(backend, teto_usd=teto)
    est = EstadoConversa(acoes=executor.estado_inicial(), cliente_id=cliente_id)
    hist: list[tuple[str, str]] = []
    ponte = ponte_elixir.instancia()
    pub = ev_mod.PublicadorEventos(eventos_arquivo or None) if (eventos_porta or eventos_arquivo) else None
    srv_sse = ev_mod.ServidorEventosSSE(pub, porta=eventos_porta).iniciar() if (pub and eventos_porta) else None

    print(f"\n=== Mente em Camadas · Chat Ao Vivo ({versao_id} · backend={backend}) ===")
    if srv_sse is not None:
        print(f"[Eventos v0 SSE]: http://127.0.0.1:{srv_sse.porta}/eventos")
    if eventos_arquivo:
        print(f"[Eventos v0 JSONL]: {eventos_arquivo}")
    if ponte.disponivel():
        eps = ponte.lembrar(cliente_id, limite=3)
        if eps:
            print(f"[Memória Episódica DETS de {cliente_id}]: {len(eps)} episódio(s) lembrado(s):")
            for e in eps:
                print(f"  - {e}")
    print("Digite sua mensagem (ou 'sair' para encerrar e salvar o episódio na memória DETS).\n")

    try:
        while True:
            try:
                msg = input("Você: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not msg or msg.lower() in ("sair", "exit", "quit"):
                break
            res = await pipeline.executar(tr, v.config, msg, hist, estado=est, publicador=pub)
            _mostrar_painel(res, cliente_id)
            if res.reflexo:
                print(f"({res.reflexo})")
            print(f"{v.persona_id or 'Mente'}: {res.texto_final}\n")
            hist.extend([("outro", msg), ("eu", res.texto_final)])
    finally:
        if srv_sse is not None:
            srv_sse.parar()

    if hist and ponte.disponivel():
        acoes_feitas = [f["acao"] for f in (est.acoes or {}).get("feitas", []) if f.get("estado") == "feito"]
        n = ponte.registrar_episodio(cliente_id, {
            "versao": versao_id,
            "turnos": len(hist) // 2,
            "abertura": hist[0][1][:100],
            "acoes": acoes_feitas[-5:],
        })
        print(f"\n[Memória Episódica DETS] Conversa salva para {cliente_id} (total: {n} episódios). Custo total: US$ {tr.custo_total:.6f}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m mente.chat_vivo", description="Chat interativo com painel cognitivo ao vivo.")
    p.add_argument("--versao", default="v32-dalva-manaus")
    p.add_argument("--backend", default="mock", choices=("mock", "gateway", "openrouter"))
    p.add_argument("--cliente", default="C-101")
    p.add_argument("--teto", type=float, default=0.05)
    p.add_argument("--eventos-porta", type=int, default=0, help="Porta local 127.0.0.1 para SSE (ex.: 8792); 0 desliga.")
    p.add_argument("--eventos-arquivo", default="", help="Arquivo .jsonl para gravar os eventos do contrato v0.")
    a = p.parse_args(argv)
    asyncio.run(rodar(a.versao, a.backend, a.cliente, a.teto, a.eventos_porta, a.eventos_arquivo))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
