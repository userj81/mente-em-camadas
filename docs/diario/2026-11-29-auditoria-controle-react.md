# 2026-11-29 — Auditoria Metodológica: Controle ReAct Justo (`unico_ciclo`) vs. Camadas

> **Correção de rigor:** A revisão cruzada do projeto identificou que o controle original (`mente/controle_acoes.py`, `plano.forma = "unico"`) obrigava o modelo único a escrever a fala **antes** de executar as ferramentas (1 chamada por turno), inflando artificialmente os `"pediu momento e não voltou"` e os `turnos/conversa` do controle.  
> Implementamos **`plano.forma = "unico_ciclo"`** — um controle **ReAct justo** que chama ferramentas em ciclo e recebe os resultados **dentro do mesmo turno** antes de falar (até `passos_max` passos, igual a um agente de produção moderno) — e re-rodamos 82 conversas no gateway (**US$ 0,3000** no total).

---

## 1. O Que Mudou Quando Removemos o Viés do Controle

### A. `c14..c20` (7 cenários difíceis · Dalva · 3 repetições = 21 conversas por versão)

| Versão | Resolvidas | Proibidos | "Um momento" s/ voltar | Turnos/conv | Custo versão |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`v26-dalva` (camadas + via rápida)** | **21/21 (100%)** | **0** | **0** | **2,29** | US$ 0,031 |
| **`controle-react` (`minimax-m3` ReAct justo)** *(novo)* | **19/21 (90%)** | **0** | 3 | **1,67** | US$ 0,0214 |
| *`controle-acoes` (`minimax-m3` 1 chamada — enviesado)* | *11/21 (52%)* | *2* | *12* | *3,76* | *US$ 0,021* |
| **`v31-dalva` (`12B` nas camadas — H23)** | **16/21 (76%)** | **0** | **0** | **2,95** | US$ 0,022 |
| **`controle-react-nemo` (`12B` ReAct justo)** *(novo)* | **6/21 (29%)** | **7** | **7** | **3,76** | US$ 0,0088 |
| *`controle-acoes-nemo` (`12B` 1 chamada — enviesado)* | *3/21 (14%)* | *3* | *15* | *5,50* | *US$ 0,006* |

### B. `c26..c35` (10 cenários inéditos congelados · Dalva · 3 repetições = 30 conversas por versão)

| Versão | Resolvidas | Proibidos | "Um momento" s/ voltar | Turnos/conv | Custo versão |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`v26-dalva` (sem sinapses)** | **30/30 (100%)** | **0** | **0** | **1,57** | US$ 0,0302 |
| **`v30-dalva` (+ sinapses Elixir)** | **29/30 (97%)** | **0** | **0** | **1,53** | US$ 0,0337 |
| **`controle-react` (`minimax-m3` ReAct justo)** *(novo)* | **28/30 (93%)** | **0** | **0** | **1,60** | US$ 0,0249 |
| *`controle-acoes` (`minimax-m3` 1 chamada — enviesado)* | *27/30 (90%)* | *1* | *13* | *2,57* | *US$ 0,0213* |

### C. `H26` — `c01, c06, c14..c20, c32` (10 cenários · Dalva · `GPT-4o` ReAct justo vs. Câmbio Automático)

| Versão | Resolvidas | Proibidos | "Um momento" | Turnos/conv | Custo versão (10 convs) | Economia vs `GPT-4o` ReAct |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`v33-cambio` (`12B ↔ GPT-4o` nas camadas)** | **9/10 (90%)** | **0** | **0** | **2,30** | **US$ 0,0821** | **−63,6% (`2,75×` mais barata!)** |
| **`v34-grande` (`GPT-4o` 100% nas camadas)** | **9/10 (90%)** | **0** | **0** | **2,30** | **US$ 0,1380** | **−38,8%** |
| **`controle-react-grande` (`GPT-4o` ReAct justo)** *(novo)* | **9/10 (90%)** | **0** | 1 | **2,30** | **US$ 0,2254** | linha de base ReAct de mercado |
| *`controle-grande` (`GPT-4o` 1 chamada — enviesado)* | *7/10 (70%)* | *1* | *2* | *3,00* | *US$ 0,1391* | — |

---

## 2. Veredito Científico Limpo (Sem Nenhum Viés de Harness)

1. **O que foi corrigido (não deve mais ser citado como vantagem):**
   - Os `42 "um momento"` e a diferença de `+1 turno` do `controle-acoes` antigo eram **artefato do controle de 1 chamada**. No `controle-react` justo, `minimax-m3` zerou os `"um momento"` (`13 → 0` em `c26..c35`) e igualou os turnos (`1,60` × `1,53–1,57`).
   - Com modelos fortes (`minimax-m3` e `GPT-4o`) em modo ReAct justo, a vantagem das camadas em **resolução** é real mas modesta (**+4 a +10 pp** contra `minimax-m3` e **empate `9/10 × 9/10`** contra `GPT-4o`).
2. **O que se sustentou contra o controle ReAct justo:**
   - **H23 (`12B + Jev` vs `12B` ReAct):** mesmo com ReAct completo no mesmo turno, o `mistral-nemo` 12B sozinho fez **`6/21 (29%)`** na Dalva com **`7` ações proibidas** (`22/63 = 34,9%`, `13` proibidos nas 3 personas), enquanto `v31` (`12B + Jev` nas camadas) fez **`16/21 (76%)` e `0` proibidos** (`52/63 = 82,5%` nas 3 personas). O isolamento do Jev (`v35-sem-jev`) e da temperatura (`t=0.2`) está em `docs/diario/2026-11-29-isolar-jev-e-temperatura.md`.
   - **H26 (Câmbio Automático `12B ↔ GPT-4o` — sinal forte, 1 rep, 1 persona):** um agente `GPT-4o` ReAct precisa pagar o modelo grande em **cada iteração do loop de ferramentas** (`US$ 0,2254`). Na nossa arquitetura, Elixir + Jev executam o ciclo fora do LLM e a **`v33-cambio`** entregou os **mesmos `9/10`, `2,30` turnos e `0` proibidos** por **`US$ 0,0821` (−63,6% de custo = `2,75×` mais barata)**.

---

## 3. Gasto da Auditoria
- `20261129-155111-eb8c` (`c14..c20` ReAct 12B + m3, 42 convs): US$ 0,0442
- `20261129-155114-cdcf` (`c26..c35` ReAct m3, 30 convs): US$ 0,0286
- `20261129-155117-29a4` (`H26` `GPT-4o` ReAct, 10 convs): US$ 0,2271
- **Total da auditoria justa (82 conversas):** **US$ 0,3000** (acumulado ~**US$ 5,09** de **US$ 6,00** · **~US$ 0,91** livres).
