# Orquestrador de APIs com política (`mente/orquestrador_api.py`)

Camada motora assíncrona genérica para conectar a decisão calibrada (Jev ou classificador local) a APIs externas sem delegar o controle de risco, latência ou resiliência ao LLM.

## Princípios implementados em código

| Mecanismo | Regra | O que evita |
|---|---|---|
| **Catálogo fechado + validação** | Só executa `FerramentaAPI` registrada e com argumentos válidos (`recusada` / `invalida`). | Alucinação de ferramenta ou parâmetro malformado. |
| **Limiar calibrado por risco** | Padrão `0,50` (`leitura`), `0,60` (`escrita`), `0,70` (`sem_volta`), alinhado ao Experimento F1. | Ação irreversível disparada em palpite fraco (`bloqueado_limiar`). |
| **Confirmação explícita (`sem_volta`)** | Exige pendência registrada em turno anterior, pergunta feita na fala (`marcar_perguntadas`) e sinal `"confirma"` (ex.: `ler_confirmacao`), com validade em turnos e correspondência exata de argumentos. | Execução irreversível sem consentimento real do cliente. |
| **Pré-condição após leituras** | Leituras rodam antes; `pre_condicao(args, contexto)` enxerga `contexto["leituras"]` antes de autorizar escrita. | Escrita contra estado inválido (ex.: reagendar pedido já entregue). |
| **Leituras paralelas + cache TTL + singleflight** | `asyncio.gather` para leituras do turno; cache TTL configurável; chamadas simultâneas para a mesma chave compartilham 1 única ida à rede. | Latência acumulada em série e rajadas em endpoints quase estáticos. |
| **Idempotência nas escritas** | Chave determinística `(conversa, turno, ação, argumentos)` (ou fornecida pelo webhook); replay devolve o resultado gravado com `duplicata_evitada=True`. | Cobrança, cancelamento ou agendamento duplicado por reenvio de mensagem. |
| **Retry seletivo + circuit breaker + semáforo** | Retry curto **só** em leitura (nunca retry cego em escrita); timeout rígido; `max_concorrencia` por ferramenta; circuit breaker abre após `N` falhas seguidas. | Fila travada em cascata ou sobrecarga de ERP/serviço externo. |
| **Contrato explícito com o integrador** | `resultados_para_integrador()` rotula cada estado (`FEITO`, `NEGADO`, `AINDA NÃO FEITO`, `FALHOU — NÃO afirmar que foi feito`). | O redator afirmar que uma operação falhada ou pendente foi concluída. |

## Validação

- **Testes unitários e de concorrência:** `testes/test_orquestrador_api.py` (7 testes cobrindo paralelismo, cache TTL, singleflight, limiar por risco, ciclo completo de confirmação com `ler_confirmacao`, pré-condição pós-leitura, idempotência, retry seletivo, circuit breaker e semáforo).
- **Benchmark comparativo reprodutível (`bancada/benchmark_orquestrador_api.py`):** 100 turnos simulados (200 propostas: 50 multi-leitura, 15 `sem_volta` indevidas, 15 escritas + 10 duplicatas de webhook, 10 turnos durante queda de serviço com timeout de 120 ms):

| Métrica | Loop sequencial ingênuo | `OrquestradorAPI` | Diferença |
|---|---:|---:|---:|
| Tempo total (100 turnos) | `5.965,7 ms` | **`819,7 ms`** | **−86,3%** |
| Latência p50 / p95 | `78,0 ms` / `121,1 ms` | **`0,1 ms` / `26,4 ms`** | cache + paralelo |
| Chamadas reais à rede | `200` | **`31`** | **−84,5%** |
| Ações `sem_volta` indevidas executadas | `15` | **`0`** | **−100%** |
| Escritas duplicadas executadas | `10` | **`0`** | **−100%** |
| Tempo gasto na queda (10 turnos) | `1.210,3 ms` | **`365,4 ms`** | **−69,8%** |
