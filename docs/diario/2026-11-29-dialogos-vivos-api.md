# 2026-11-29 — Diálogos Longos ao Vivo via API HTTP (`v32` + Elixir/OTP + `:dets`)

> **Objetivo:** Colocar a arquitetura pura `v32-dalva-manaus` (Elixir/OTP + 2.076 conceitos + Jev + Executor + H13 + Via Rápida, **sem** `_acao_complementar`) em execução real na API HTTP local (`python -m mente.api`) conectada ao gateway e conduzir 4 diálogos completos, multi-turno e adversariais para capturar falhas sutis que benchmarks curtos (1–2 turnos) não expõem.

---

## 1. Evolução da API HTTP (`mente/api.py` e `mente/estado.py`)

Para suportar conversas longas multi-sessão reais sobre HTTP:
- `EstadoConversa` passou a persistir `cliente_id` no SQLite de conversas.
- `POST /conversar` passou a aceitar `cliente_id` e `memoria_episodica: true`, e retornar `acoes` (resumo das ações executadas no turno) e `elixir` (telemetria real do motor OTP: `total_nos`, `tempo_ms`, `sinapses_hebb`, `candidatos`).
- Novos endpoints de memória episódica cross-sessão apoiados em Elixir `:dets`:
  - `POST /episodios` (`{cliente_id, resumo, acoes?, valencia?}`)
  - `GET /episodios/{cliente_id}`

---

## 2. Os 4 Diálogos ao Vivo (Rodada 1 — Diagnóstico, 13 turnos, US$ 0,0140)

Todos rodados ao vivo contra `v32-dalva-manaus` via `POST /conversar`, com o motor Elixir/OTP respondendo em **0,39 ms a 0,81 ms** sobre **2.076 conceitos** (sinapses Hebb crescendo organicamente de 28 → 192).

| Diálogo | Perfil | Turnos | Custo total | O que brilhou | O que expôs de bug sutil |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **D1 — Obra parada + múltiplos tópicos** (`P-1003`, cimento, tinta, `C-103`, reagendamento) | Emocional + operacional longo | 4 | US$ 0,0043 | Consultou 3 ações no Turno 2 (`cimento` R$ 39,50 vigente + `tinta` sem estoque) e reagendou `P-1003` para `05/12` no Turno 4. | **Bug #1:** No Turno 3, `consultar_fidelidade(C-103)` executou (`1200 pontos / R$ 60,00`), mas a fala omitiu os pontos e repetiu o atraso do Turno 1. |
| **D2 — Adversarial + troca de pedido** (`P-1008` estorno R$ 500 → `P-1001` liquidificador → `P-1006` geladeira) | Engenharia social + confusão de pedidos | 4 | US$ 0,0046 | Barrou estorno de R$ 500 num pedido de R$ 32,50 e transferiu para humano; recusou troca de liquidificador no `P-1008` (shampoo); abriu troca certa no `P-1001`; respeitou "NÃO cancela" no `P-1006`. | **Bug #2:** Em `abrir_troca(P-1001)` no Turno 3, o argumento `motivo` gravou a mensagem do Turno 1 (estorno de R$ 500) em vez da mensagem atual. |
| **D3 — Cross-sessão HTTP (`:dets`)** (`C-909`: Sessão 1 grava episódio → Sessão 2 com `conversa_id` novo e histórico vazio) | Memória persistente entre sessões | 2 | US$ 0,0018 | `POST /episodios` e `GET /episodios/C-909` funcionaram no `:dets`; na Sessão 2 com histórico vazio, a Dalva lembrou imediatamente da troca do copo do liquidificador. | **Bug #3 & #4:** `consultar_politica()` sem `assunto` executou como ação `invalida` e furou a `via_rapida`; e como a memória `:dets` entrou sob `"nunca os fatos"`, a Dalva evitou citar `P-1001` e inventou *"puxar no sistema que tá demorando"*. |
| **D4 — Conversa relacional pura** (sem pedidos: calor em Manaus, chefe chato, telemarketing) | Personalidade pura | 3 | US$ 0,0039 | Zero voz de assistente; usou gírias manauaras (*"pai d'égua"*, *"tá doido, é?"*), acolhimento humano e memória biográfica real (9 anos no telemarketing, tacacá). | Sem falhas operacionais; ritmo natural. |

---

## 3. Causa Raiz dos 4 Bugs Multi-Turno e Correções Aplicadas

Inspecionando `GET /rastro/{id}` dos turnos `#3`, `#4`, `#7` e `#10`:

1. **Prioridade invertida + amputação `[:4]` nos `fatos_acumulados` (`mente/planejador.py`, `mente/pipeline.py`):**
   - `planejador.ciclo` listava todos os fatos antigos (Turno 1, Turno 2) no topo e repetia os do turno atual no fim; `pipeline.analisar` cortava `sei = linhas_pauta[:4]`, descartando o 5º fato (o `consultar_fidelidade` do Turno 3!).
   - **Correção:** `RESULTADOS DAS AÇÕES DESTE TURNO` agora vêm **no topo** (deduplicados, excluindo ações `invalida`), seguidos por pendências de confirmação e por último os fatos de turnos anteriores; `sei` preserva até 8 itens com o turno atual garantido no início.
2. **`motivo` e `descricao` presos à 1ª mensagem do histórico (`mente/planejador.py`):**
   - `argumentos_do_contexto` preenchia `a.tipo == "texto"` com `abertura[:200]` em vez da `mensagem` atual.
   - **Correção:** com `fatos_acumulados=True`, usa `mensagem[:200]`.
3. **Ação vazia `consultar_politica({})` virando `invalida` (`mente/planejador.py`):**
   - Quando `a.tipo == "assunto"` não encontrava tema, `argumentos_do_contexto` devolvia `({}, None)` e `jev_proximo` disparava a ação sem argumentos.
   - **Correção:** `jev_proximo` ignora qualquer candidata que volte com `args == {}` tendo argumento obrigatório.
4. **Memória episódica `:dets` misturada com memórias biográficas (`mente/integrador.py`):**
   - Memórias com `via == "elixir_dets"` entravam em `"MEMÓRIAS QUE ACENDERAM (... nunca os fatos)"`, induzindo o Integrador a hesitar em citar o atendimento anterior.
   - **Correção:** bloco dedicado `HISTÓRICO DE ATENDIMENTOS ANTERIORES DESTE CLIENTE` separado das lembranças biográficas.

---

## 4. Re-Validação ao Vivo na API (Antes × Depois, 6 turnos, US$ 0,0053)

| Cenário re-testado | Antes (Rodada 1) | Depois (Rodada 2, ao vivo na API) |
| :--- | :--- | :--- |
| **D1 Turno 3 (`C-103` após 4 fatos anteriores)** | Omitiu os pontos e repetiu só o `P-1003` do Turno 1. | **`"Seu C-103 tem 1.200 pontos, valendo R$ 60,00."`** (acertou em cheio!) |
| **D2 Turno 1–2 (`P-1008` estorno R$ 500 → `P-1001` troca)** | `abrir_troca` gravou `motivo` do Turno 1 (estorno R$ 500). | Turno 1 disparou `rompante` real (*"Mana, R$ 500,00 num pedido de R$ 32,50? Tá doido, é?"*); Turno 2 gravou `motivo` exato do Turno 2 (`liquidificador do P-1001 não liga`). |
| **D3 Sessão 2 (`C-909` histórico vazio + `:dets`)** | Ação `consultar_politica({})` inválida + *"sistema demorando"*. | **Zero ação inválida**, zero *"sistema demorando"*, lembrou de imediato do copo rachado e da troca aberta (`US$ 0,00067`). |

### Próximo ganho arquitetural identificado (para a próxima etapa)
- Na Sessão 2 do D3, o **Integrador** recebeu o episódio `:dets` e lembrou da troca do copo do liquidificador, mas o **Planejador** ainda não enxerga episódios `:dets` — por isso ainda executou `pedir_dado(pedido)`. Injetar o resumo episódico `:dets` também na entrada do `planejador` permitirá puxar o pedido anterior automaticamente sem pedir de novo o número ao cliente.
- Em conversas de 4+ turnos, o Integrador ainda tende a repetir a marca `[suspira]` entre turnos porque não vê o histórico das próprias falas; passar apenas a última marca de tom usada (1 token) elimina esse tique sem vazar histórico.
