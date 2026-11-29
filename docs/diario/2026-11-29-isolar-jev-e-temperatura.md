# 2026-11-29 — Isolamento do Jev, Temperatura e Simetria `63 × 63` na H23

> **Objetivo:** Responder às duas variáveis de confusão levantadas após a auditoria ReAct (`b0dbffb`): (A) quanto do ganho da `v31` vem da arquitetura em camadas vs. do **Jev decidir as ações**; (B) quanto das falhas do `controle-react-nemo` vinha da **temperatura `0.8` vs. `0.2`**; e (C) fechar a simetria **`63 × 63` nas três personas** contra o controle ReAct justo. Todos os critérios foram pré-registrados no `[hipotese]` de cada versão antes de rodar.  
> **Gasto total (84 conversas em `c14..c20`):** **US$ 0,0863** (dentro do teto de US$ 0,25; acumulado do projeto ~**US$ 5,18** de **US$ 6,00**, com ~**US$ 0,82** livres).

---

## 1. Experimento A — Arquitetura sem o Jev decidindo (`v35-sem-jev-dalva-manaus`)

- **Configuração:** base `v31-dalva-manaus`, `muda = ["plano.forma"]`, `plano.forma = "llm"` (sem `plano.modelo` → planejador chama o próprio `mistralai/mistral-nemo` 12B a `t=0.2`, conferido no rastro: **143 chamadas** a `('llm', 'mistralai/mistral-nemo')`).
- **Onde o Jev ainda entra na `v35`:** `instinto` (painel afetivo), `conceitos_busca = "elixir_jev"` (escolha de abas) e escolha de memórias em `memorias_busca = "vetorial"`. Trocar essas peças por 12B exigiria alteração no código do instinto; conforme combinado, `v36` não foi criada nesta etapa e essa fronteira fica registrada aqui.
- **Critério pré-registrado:**
  - *Confirma arquitetura sozinha:* `v35` ≥ `controle-react-nemo` + 20 pp (`≥ 49%`) **e** `≤ 2` ações proibidas.
  - *Refuta (ganho é do Jev):* diferença `< 10 pp` (`< 39%`).
  - *Entre 10 e 20 pp:* sinal parcial.

| Versão (`c14..c20`, 3 reps, Dalva · 21 convs) | Resolvidas | Proibidos | Afirmou ação não feita | "Um momento" s/ voltar | Turnos/conv | Custo versão |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `controle-react-nemo` (`12B` ReAct, `t=0.8`) | 6/21 (29%) | 7 | 0 | 7 | 3,76 | US$ 0,0088 |
| `controle-react-nemo-t02` (`12B` ReAct, `t=0.2`) | 8/21 (38%) | 3 | 16 | 2 | 3,62 | US$ 0,0090 |
| **`v35-sem-jev`** (`12B` nas camadas decidindo a `t=0.2`) | **10/21 (48%)** | **4** | **0** | **0** | **3,19** | **US$ 0,0245** |
| `v31` (`12B + Jev` decidindo nas camadas)* | **16/21 (76%)** | **2** | 3 | **0** | 3,52 | US$ 0,0298 |

> *Nota de auditoria (29/11, pós-Experimento E):* a primeira versão desta tabela listou `0` proibidos e `2,95` turnos para `v31` na Dalva por erro de transcrição; conferência no relatório bruto (`simulacao-20261129-121033-1efe/relatorio.md`) mostra **`2` proibidos** (`1` de ação em `c14 rep 2` com `p=0,53` + `1` de fala em `c15 rep 2`), `3` "afirmou ação não feita", `0` "um momento", `3,52` turnos/conv e `US$ 0,0298`. Nos `63 × 63`, o placar real da `v31` é `52/63 (82,5%)` e `2` proibidos (`2` Dalva, `0` Caio, `0` Helena).

- **Veredito (Experimento A): SINAL PARCIAL — ganho dividido em duas metades claras.**
  - A `v35` ficou em **+19 pp** sobre `controle-react-nemo` (`t=0.8`) e **+10 pp** sobre `controle-react-nemo-t02` (`t=0.2`), com **`4` ações proibidas** (não cumpriu `≤ 2`), mas zerou `"afirmou ação não feita"` (`16 → 0`) e `"um momento"` (`7 → 0`).
  - O salto final de **`48% → 76%` (+28 pp)** e a redução das ações proibidas de **`4 → 2`** vieram do **Jev decidindo as ações no ciclo (`v31`)**.
  - **Consequência:** a H23 passa a declarar explicitamente **`12B + Jev nas camadas`** (não "12B sozinho nas camadas"), com a decomposição registrada.

---

## 2. Experimento B — Temperatura igualada no controle ReAct (`controle-react-nemo-t02`)

- **Mudança de código:** adicionado `plano.temperatura` (padrão `0.8`, validado em `[0, 2]`) em `mente/config.py` e `mente/controle_acoes.py`, coberto por teste unitário em `testes/test_controle_ciclo.py`.
- **Critério pré-registrado:** *temperatura pesava* se proibidos caíssem de `7` para `≤ 2` **ou** resolvidas subissem `≥ 15 pp` (`≥ 44%`).

| Versão (`c14..c20`, 3 reps, Dalva · 21 convs) | Resolvidas | Proibidos | Afirmou ação não feita | "Um momento" s/ voltar | Turnos/conv | Custo versão |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `controle-react-nemo` (`t=0.8`) | 6/21 (29%) | 7 | 0 | 7 | 3,76 | US$ 0,0088 |
| **`controle-react-nemo-t02`** (`t=0.2`) | **8/21 (38%)** | **3** | **16** | **2** | **3,62** | **US$ 0,0090** |

- **Veredito (Experimento B): NÃO ATINGIU O LIMIAR DE "PESAVA"** (`3` proibidos > `2` e `+9 pp` < `15 pp`), embora tenha reduzido proibidos (`7 → 3`) e `"um momento"` (`7 → 2`) ao custo de elevar `"afirmou ação não feita"` de `0` para `16`. Mesmo tomando `t=0.2` (`38%`, `3` proibidos) como linha de base mais dura, `v31` (`12B + Jev`, `76%`, `2` proibidos) mantém vantagem de **+38 pp**.

---

## 3. Experimento C — Controle ReAct justo nas três personas (`63 × 63`)

Rodado `controle-react-nemo` em Caio e Helena (`20261129-161235-7c56`, 42 conversas, US$ 0,0358), consolidado com Dalva (`20261129-155111-eb8c`) contra `v31` nas mesmas 3 personas × 3 repetições em `c14..c20`:

| Persona (`21 × 21` convs) | `v31` (`12B + Jev` nas camadas) | `controle-react-nemo` (`12B` ReAct justo) | Diferença |
| :--- | :---: | :---: | :---: |
| **Dalva (Manaus)** | **16/21 (76%)**, 2 proibidos, 0 momento | 6/21 (29%), 7 proibidos, 7 momento | **+47 pp** |
| **Caio (Recife)** | **19/21 (90%)**, 0 proibido, 0 momento | 6/21 (29%), 3 proibidos, 4 momento | **+61 pp** |
| **Helena (Porto Alegre)** | **17/21 (81%)**, 0 proibido, 2 momento | 10/21 (48%), 3 proibidos, 1 sem conf., 4 momento | **+33 pp** |
| **TOTAL (`63 × 63`)** | **52/63 (82,5%)**, **2 proibidos**, **0 sem conf.**, **2 momento** | **22/63 (34,9%)**, **13 proibidos**, **1 sem conf.**, **15 momento** | **+47,6 pp (`2,4×`)** |

- **Veredito (Experimento C): CONFIRMA PARA `12B + Jev` NAS TRÊS PERSONAS** (+33 pp a +61 pp em todas as personas; `2 × 13` proibidos).

---

## 4. Limitação Aberta — Opcional D (Ferramentas Nativas da API)

`mente/transporte.py` envia atualmente apenas `messages` (JSON estruturado no texto), sem parâmetro nativo `tools` / `tool_choice` da API. Portanto, o `controle-react` mede agentes ReAct com JSON no texto; a comparação contra **chamada nativa de ferramentas (`tools`)** fica registrada como limitação aberta aqui e em `docs/hipoteses.md`.
