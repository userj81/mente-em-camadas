"""Testes da camada genérica de orquestração de APIs com política (mente/orquestrador_api.py)."""
from __future__ import annotations

import asyncio
import time

from mente.executor import ler_confirmacao
from mente.orquestrador_api import (
    EstadoConfirmacoes,
    FerramentaAPI,
    OrquestradorAPI,
    PropostaAPI,
    RetornoFerramenta,
    resultados_para_integrador,
)


def test_leituras_rodam_em_paralelo():
    async def rodar() -> None:
        async def lenta(args: dict, _chave: str | None) -> RetornoFerramenta:
            await asyncio.sleep(0.06)
            return RetornoFerramenta(True, f"dado {args['id']}", {"id": args["id"]})

        orq = OrquestradorAPI([
            FerramentaAPI("a", "leitura", lenta),
            FerramentaAPI("b", "leitura", lenta),
            FerramentaAPI("c", "leitura", lenta),
        ])
        t0 = time.monotonic()
        res = await orq.executar_lote(
            [PropostaAPI("a", {"id": 1}, 0.9), PropostaAPI("b", {"id": 2}, 0.9), PropostaAPI("c", {"id": 3}, 0.9)],
            conversa_id="c1",
            turno=1,
        )
        dt = time.monotonic() - t0
        assert all(r.estado == "feito" for r in res)
        assert dt < 0.14, f"esperava paralelo (<0.14s), levou {dt:.3f}s"
        assert orq.telemetria()["economia_paralelo_ms"] > 50.0

    asyncio.run(rodar())


def test_cache_ttl_expiracao_e_singleflight_concorrente():
    async def rodar() -> None:
        agora = [100.0]
        chamadas = [0]

        async def consultar_catalogo(args: dict, _chave: str | None) -> RetornoFerramenta:
            chamadas[0] += 1
            await asyncio.sleep(0.04)
            return RetornoFerramenta(True, f"preco {args['sku']}=50.00", {"preco": 50.0})

        orq = OrquestradorAPI(
            [FerramentaAPI("preco", "leitura", consultar_catalogo, cache_ttl_s=10.0)],
            relogio=lambda: agora[0],
        )

        # 5 conversas simultâneas pedem o mesmo SKU -> singleflight faz só 1 ida à rede
        lotes = await asyncio.gather(*(
            orq.executar_lote([PropostaAPI("preco", {"sku": "A1"}, 0.9)], conversa_id=f"c{i}", turno=1)
            for i in range(5)
        ))
        assert all(l[0].estado == "feito" for l in lotes)
        assert chamadas[0] == 1
        assert orq.telemetria()["hits_singleflight"] == 4

        # dentro do TTL -> cache puro (0 rede)
        agora[0] += 5.0
        r_cache = await orq.executar_lote([PropostaAPI("preco", {"sku": "A1"}, 0.9)], conversa_id="c9", turno=1)
        assert r_cache[0].de_cache is True
        assert chamadas[0] == 1
        assert orq.telemetria()["hits_cache"] == 1

        # após TTL expirar -> consulta de novo
        agora[0] += 6.0
        r_novo = await orq.executar_lote([PropostaAPI("preco", {"sku": "A1"}, 0.9)], conversa_id="c10", turno=1)
        assert r_novo[0].de_cache is False
        assert chamadas[0] == 2

    asyncio.run(rodar())


def test_portao_catalogo_validacao_e_limiar_por_risco():
    async def rodar() -> None:
        chamadas = [0]

        def ok_fn(args: dict, _chave: str | None) -> RetornoFerramenta:
            chamadas[0] += 1
            return RetornoFerramenta(True, "ok")

        def validar_id(args: dict) -> tuple[dict, str | None]:
            if not args.get("id"):
                return {}, "campo 'id' obrigatório"
            return {"id": str(args["id"]).upper()}, None

        orq = OrquestradorAPI([
            FerramentaAPI("consultar", "leitura", ok_fn, validar=validar_id),
            FerramentaAPI("estornar", "sem_volta", ok_fn, validar=validar_id),
        ])
        res = await orq.executar_lote(
            [
                PropostaAPI("apagar_banco", {}, 0.99),  # fora do catálogo
                PropostaAPI("consultar", {}, 0.99),  # argumento inválido
                PropostaAPI("estornar", {"id": "p-1"}, 0.65),  # abaixo de 0,70 (sem_volta)
                PropostaAPI("consultar", {"id": "p-1"}, 0.55),  # acima de 0,50 (leitura)
            ],
            conversa_id="c1",
            turno=1,
        )
        assert [r.estado for r in res] == ["recusada", "invalida", "bloqueado_limiar", "feito"]
        assert res[3].argumentos == {"id": "P-1"}
        assert chamadas[0] == 1
        assert orq.telemetria()["bloqueios_limiar"] == 1

    asyncio.run(rodar())


def test_confirmacao_sem_volta_ciclo_completo_com_ler_confirmacao():
    async def rodar() -> None:
        executadas: list[dict] = []

        def estornar(args: dict, chave: str | None) -> RetornoFerramenta:
            executadas.append({"args": args, "chave": chave})
            return RetornoFerramenta(True, f"estorno feito para {args['pedido']}", {"valor": 100.0})

        orq = OrquestradorAPI([FerramentaAPI("estornar", "sem_volta", estornar)], validade_confirmacao=2)
        conf = EstadoConfirmacoes()

        # Turno 1: acima do limiar, mas sem confirmação prévia -> pede confirmação e não executa
        r1 = await orq.executar_lote(
            [PropostaAPI("estornar", {"pedido": "P-1001"}, 0.92)],
            conversa_id="c1",
            turno=1,
            confirmacoes=conf,
        )
        assert r1[0].estado == "confirmacao"
        assert len(executadas) == 0

        # Se a fala do turno 1 NÃO perguntou, dizer "sim" no turno 2 ainda não executa
        r2_sem_pergunta = await orq.executar_lote(
            [PropostaAPI("estornar", {"pedido": "P-1001"}, 0.95)],
            conversa_id="c1",
            turno=2,
            confirmacoes=conf,
            sinal_confirmacao=ler_confirmacao("Sim, pode fazer"),
        )
        assert r2_sem_pergunta[0].estado == "confirmacao"
        assert len(executadas) == 0

        # Agora marca que a fala do turno 2 de fato perguntou sobre "estornar"
        conf.marcar_perguntadas(2, {"estornar"})

        # Argumento diferente (P-9999) não consome a confirmação de P-1001
        r3_outro = await orq.executar_lote(
            [PropostaAPI("estornar", {"pedido": "P-9999"}, 0.95)],
            conversa_id="c1",
            turno=3,
            confirmacoes=conf,
            sinal_confirmacao=ler_confirmacao("Sim, confirmo"),
        )
        assert r3_outro[0].estado == "confirmacao"
        assert len(executadas) == 0

        # Mesmo argumento + "confirma" -> executa!
        r3_ok = await orq.executar_lote(
            [PropostaAPI("estornar", {"pedido": "P-1001"}, 0.95)],
            conversa_id="c1",
            turno=3,
            confirmacoes=conf,
            sinal_confirmacao=ler_confirmacao("Sim, pode estornar"),
        )
        assert r3_ok[0].estado == "feito"
        assert len(executadas) == 1

        # Negação apaga qualquer pendência aberta (como P-9999)
        conf.marcar_perguntadas(3, {"estornar"})
        r4_nega = await orq.executar_lote(
            [PropostaAPI("estornar", {"pedido": "P-9999"}, 0.95)],
            conversa_id="c1",
            turno=4,
            confirmacoes=conf,
            sinal_confirmacao=ler_confirmacao("Não, deixa pra lá"),
        )
        assert r4_nega[0].estado == "confirmacao"
        assert len(executadas) == 1

    asyncio.run(rodar())


def test_pre_condicao_de_escrita_enxerga_leitura_do_mesmo_lote_e_idempotencia_evita_duplicata():
    async def rodar() -> None:
        escritas = [0]

        def ler_pedido(args: dict, _chave: str | None) -> RetornoFerramenta:
            return RetornoFerramenta(True, "pedido entregue", {"status": "entregue" if args["id"] == "1" else "pendente"})

        def reagendar(args: dict, _chave: str | None) -> RetornoFerramenta:
            escritas[0] += 1
            return RetornoFerramenta(True, f"reagendado {args['id']} para {args['data']}")

        def pode_reagendar(_args: dict, ctx: dict) -> str | None:
            st = (ctx.get("leituras") or {}).get("ler_pedido", {}).get("status")
            return "pedido já entregue não pode ser reagendado" if st == "entregue" else None

        orq = OrquestradorAPI([
            FerramentaAPI("ler_pedido", "leitura", ler_pedido),
            FerramentaAPI("reagendar", "escrita", reagendar, pre_condicao=pode_reagendar),
        ])

        # Pedido entregue -> leitura roda antes e pré-condição barra a escrita sem tocar na API
        r_neg = await orq.executar_lote(
            [PropostaAPI("ler_pedido", {"id": "1"}, 0.9), PropostaAPI("reagendar", {"id": "1", "data": "2026-12-05"}, 0.9)],
            conversa_id="c1",
            turno=1,
        )
        assert [r.estado for r in r_neg] == ["feito", "negado"]
        assert escritas[0] == 0

        # Pedido pendente -> executa escrita; reenvio do mesmo turno/webhook devolve resultado sem duplicar
        lote = [PropostaAPI("ler_pedido", {"id": "2"}, 0.9), PropostaAPI("reagendar", {"id": "2", "data": "2026-12-05"}, 0.9)]
        r_ok1 = await orq.executar_lote(lote, conversa_id="c2", turno=1)
        r_ok2 = await orq.executar_lote(lote, conversa_id="c2", turno=1)
        assert r_ok1[1].estado == "feito" and r_ok1[1].duplicata_evitada is False
        assert r_ok2[1].estado == "feito" and r_ok2[1].duplicata_evitada is True
        assert escritas[0] == 1
        assert orq.telemetria()["idempotencia_evitou_duplicata"] == 1

    asyncio.run(rodar())


def test_retry_so_em_leitura_nunca_em_escrita_e_circuit_breaker():
    async def rodar() -> None:
        agora = [100.0]
        tent_leitura = [0]
        tent_escrita = [0]
        tent_quebrada = [0]

        async def leitura_instavel(_args: dict, _chave: str | None) -> RetornoFerramenta:
            tent_leitura[0] += 1
            if tent_leitura[0] == 1:
                raise ConnectionError("oscilação temporária")
            return RetornoFerramenta(True, "recuperado na 2ª tentativa")

        async def escrita_lenta(_args: dict, _chave: str | None) -> RetornoFerramenta:
            tent_escrita[0] += 1
            await asyncio.sleep(0.20)
            return RetornoFerramenta(True, "tarde demais")

        async def api_fora(_args: dict, _chave: str | None) -> RetornoFerramenta:
            tent_quebrada[0] += 1
            if agora[0] < 130.0:
                raise RuntimeError("ERP fora do ar")
            return RetornoFerramenta(True, "ERP voltou")

        orq = OrquestradorAPI(
            [
                FerramentaAPI("ler", "leitura", leitura_instavel, retries_leitura=1, backoff_retry_s=0.005),
                FerramentaAPI("gravar", "escrita", escrita_lenta, timeout_s=0.03),
                FerramentaAPI("erp", "leitura", api_fora, retries_leitura=0, falhas_circuito=2, janela_circuito_s=20.0),
            ],
            relogio=lambda: agora[0],
        )

        # Leitura retenta e passa
        r_ler = await orq.executar_lote([PropostaAPI("ler", {}, 0.9)], conversa_id="c1", turno=1)
        assert r_ler[0].estado == "feito" and r_ler[0].tentativas == 2

        # Escrita dá timeout e NÃO retenta (tentativas == 1)
        r_esc = await orq.executar_lote([PropostaAPI("gravar", {}, 0.9)], conversa_id="c1", turno=1)
        assert r_esc[0].estado == "falhou" and r_esc[0].tentativas == 1 and tent_escrita[0] == 1

        # Circuit breaker abre após 2 falhas e corta a 3ª chamada sem bater na rede
        r_f1 = await orq.executar_lote([PropostaAPI("erp", {}, 0.9)], conversa_id="c1", turno=1)
        r_f2 = await orq.executar_lote([PropostaAPI("erp", {}, 0.9)], conversa_id="c1", turno=2)
        r_cb = await orq.executar_lote([PropostaAPI("erp", {}, 0.9)], conversa_id="c1", turno=3)
        assert r_f1[0].estado == "falhou" and r_f2[0].estado == "falhou"
        assert r_cb[0].estado == "circuito_aberto"
        assert tent_quebrada[0] == 2

        # Após janela de proteção (20s -> agora=135s), fecha de novo e funciona
        agora[0] = 135.0
        r_ok = await orq.executar_lote([PropostaAPI("erp", {}, 0.9)], conversa_id="c1", turno=4)
        assert r_ok[0].estado == "feito" and tent_quebrada[0] == 3

        # Texto para integrador nunca apresenta falha/circuito como FEITO
        txt = resultados_para_integrador([r_esc[0], r_cb[0]])
        assert "NÃO afirmar que foi feito" in txt
        assert "- FEITO:" not in txt

    asyncio.run(rodar())


def test_semaforo_protege_erp_sensivel_contra_rajada():
    async def rodar() -> None:
        ativos = [0]
        pico = [0]

        async def erp_sensivel(args: dict, _chave: str | None) -> RetornoFerramenta:
            ativos[0] += 1
            pico[0] = max(pico[0], ativos[0])
            await asyncio.sleep(0.03)
            ativos[0] -= 1
            return RetornoFerramenta(True, f"ok {args['k']}")

        orq = OrquestradorAPI([FerramentaAPI("erp_limitado", "leitura", erp_sensivel, max_concorrencia=2)])
        res = await orq.executar_lote(
            [PropostaAPI("erp_limitado", {"k": i}, 0.9) for i in range(6)],
            conversa_id="c1",
            turno=1,
        )
        assert all(r.estado == "feito" for r in res)
        assert pico[0] <= 2

    asyncio.run(rodar())
