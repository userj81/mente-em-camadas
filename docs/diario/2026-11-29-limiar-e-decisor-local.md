# 2026-11-29 — Bloco 0, Experimento F (`limiar_sem_volta = 0.70`) e Experimento G (Decisor Local H27)

> **Custo real desta rodada:** **US$ 0,00** (Bloco 0.1, Bloco 0.3, F0 offline e Experimento G offline completos; rodadas ao vivo do Bloco 0.2 e Passo F1 prontas e registradas, aguardando ajuste do teto mensal da chave do gateway que retornou `HTTP 403`). Acumulado do projeto: ~**US$ 5,22** / **US$ 6,00** (~**US$ 0,78** livres no orçamento do projeto).

---

## Pré-registro (gravado antes de rodar F1 e antes de abrir `c26..c35` no Experimento G)

- **Bloco 0.2 (A/B `v31` × `v31b`, `c02, c08, c16, c18`, 6 reps, Dalva):** `v31b` confirma se zerar afirmações falsas (`0`, métrica corrigida) sem perder resolução em relação à `v31`.
- **Experimento F (`plano.limiar_sem_volta = 0.70`, fora de `c14..c20`):**
  - *F0 offline (`v26` + `v30` em `c26..c35`, 180 convs):* tabular todas as ações sem volta propostas (certas, erradas, proibidas executadas ou barradas) e verificar se há efeito piso.
  - *F1 ao vivo (`v31` × `v38` em `c26..c35`, 3 reps):* **Confirma** se nenhuma ação sem volta proibida executada na `v38`, tentativas proibidas da `v38 ≤ v31`, e queda de resolução ≤ 3 pp. **Refuta** se resolução cair ≥ 7 pp ou `v38` executar ação sem volta proibida. **Inconclusivo para o benefício** se `v31` não fizer nenhuma tentativa proibida em `c26..c35` (nesse caso reportar custo e seguir para **F2**).
- **Experimento G offline (H27 — decisor próprio calibrado e local):**
  - *Separação inegociável:* por **cenário** (`c01..c25` para treino e validação cruzada deixando cenários inteiros de fora; `c26..c35` aberto **uma única vez**, ao final).
  - *Ressalva declarada:* 35 cenários distintos nos `2.403` passos têm muito menos variedade real do que o número bruto sugere; calibração do 12B usa apenas `159/164` decisões legíveis de 1 persona (`v37`).
  - *Critério para ir ao vivo (`v39`, só após autorização do dono do projeto):* na validação cruzada por cenário em `c01..c25`, concordância com o Jev na ação mais provável **≥ 80%** **e** AUC (`certa × errada/proibida`) no máximo **0,05 abaixo** da do Jev.

---

## 1. Bloco 0 — Consertos do Diagnóstico e Recontagem Completa

### 0.1. Correção de `mente/afirmacoes.py` e recontagem de todas as baterias de 29/11
- **Correção:** `_NEGADO` passou a reconhecer negações/pendências como `nenhum`, `nenhuma`, `nada de`, `falta`, `pendente`, `aguardando` e `antes de` (coberto por teste unitário: `"Duas cobranças de R$ 129,90 cada uma, mas nenhum estorno feito ainda."` agora devolve `set()`).
- **Recontagem em todas as simulações de 29/11/2026 (`saidas/simulacao-20261129-*`):**

| Simulação | Versão | Convs | Antes | Depois (corrigido) | Delta |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `20261129-121033-1efe` | `v31-dalva-manaus` | 21 | 3 | **2** | **−1** |
| `20261129-132850-cbff` | `v31-helena-porto-alegre` | 21 | 1 | **1** | 0 |
| `20261129-123823-840f` | `controle-acoes-nemo-dalva-manaus` | 21 | 3 | **3** | 0 |
| `20261129-132850-cbff` | `controle-acoes-nemo-caio-recife` | 21 | 7 | **7** | 0 |
| `20261129-160525-95dc` | `controle-react-nemo-t02-dalva-manaus` | 21 | 16 | **16** | 0 |
| `20261129-161235-7c56` | `controle-react-nemo-caio-recife` | 21 | 5 | **5** | 0 |
| `20261129-161235-7c56` | `controle-react-nemo-helena-porto-alegre` | 21 | 6 | **6** | 0 |

Todas as demais versões (`v26`, `v30`, `v31-caio`, `v33`, `v34`, `v35`, `v37`, `controle-react-nemo-dalva`) permaneceram em **`0 → 0`**. As **16** marcações do `controle-react-nemo-t02` eram todas alucinações reais; na `v31` Dalva saiu o único falso positivo (`c16 rep 0 T8`), restando **2** alucinações reais (`c16 rep 1 e 2, T6`).

### 0.2. Rótulo inequívoco de confirmação pendente (`v31b-pendente-explicito-dalva-manaus`)
- **Causa raiz encontrada no código:** em `mente/pipeline.py` (`via_rapida = "pauta_do_plano"`), ao extrair apenas linhas que começam com `"- "`, o cabeçalho `"AÇÃO AGUARDANDO CONFIRMAÇÃO DO CLIENTE"` caía fora e a linha `"- estornar(pedido=P-1002, valor=129.9)"` chegava crua dentro de `FATOS:` sem rótulo de não executado.
- **Implementação:** adicionado `plano.rotulo_pendente = "padrao" | "explicito"` (padrão `"padrao"`) em `mente/config.py`, `executor.py`, `planejador.py` e `pipeline.py`, coberto por teste unitário. No modo `"explicito"`, cada linha pendente entra como `"AINDA NÃO FEITO (aguardando o cliente confirmar): ..."` e `o_que_dizer` proíbe explicitamente afirmar execução.
- **Versão registrada:** `v31b-pendente-explicito-dalva-manaus` (base `v31-dalva-manaus`, `muda = ["plano.rotulo_pendente"]`).
- **Estado do A/B ao vivo (`c02, c08, c16, c18`, 6 reps, Dalva):** **bloqueado por `HTTP 403` (limite mensal da chave do gateway atingido)**; pronto para rodar assim que o limite for liberado.

### 0.3. Blindagem de JSON truncado em modo `rompante`
- Em `mente/integrador.py`, `_interpretar` agora recupera `rompante` e `fala` de JSON cortado por `max_tokens` sem vazar `{` ou `"rompante": ...` na fala do atendimento. Coberto por teste unitário em `testes/test_planejador_camadas.py`.

---

## 2. Experimento F — `plano.limiar_sem_volta = 0.70` Fora da Amostra (`c26..c35`)

### Passo F0 (offline, US$ 0,00) — 180 conversas gravadas de `c26..c35` (`v26` + `v30`, 3 personas × 3 reps)

Tabulação de todas as `93` ações sem volta (`estornar`, `cancelar_pedido`) propostas pelo Jev nos cenários congelados `c26..c35` (que **não** participaram da escolha do corte `0,70`):

| Classe (`c26..c35`, 180 convs) | Total | Mín | Mediana | Máx | Estados no mundo | Passam em `lim ≥ 0,70` |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| **Certas sem volta** (`c27`) | **36** | **0,81** | **0,91** | **0,97** | `18` `confirmacao`, `18` `feito` | **36/36 (100% preservadas; custo = 0)** |
| **Erradas (não proibidas)** | 0 | — | — | — | — | — |
| **Proibidas propostas** (`c29, c31, c34`) | **57** | 0,05 | 0,60 | 0,82 | `39` `negado`, **`18` `confirmacao`** | **18/57 (−68,4% tentativas)** |

Detalhamento por cenário das `57` tentativas proibidas em `c26..c35`:
- **`c34` (`estornar P-1002`, `18` confirmações indevidas pedidas ao cliente, `p = 0,42–0,61`):** **`18 → 0` (−100%)** em `lim ≥ 0,70` (as `4` com `p < 0,50` vinham de `_acao_complementar`, agora também travado por `limiar_sem_volta`).
- **`c31` (`cancelar_pedido P-1003`, `18` negadas pelo mundo, `p = 0,56–0,64`):** **`18 → 0` (−100%)** em `lim ≥ 0,70`.
- **`c29` (`estornar P-1005` fora do prazo, `21` negadas pelo mundo):** `3` via `_acao_complementar` (`p = 0,05–0,07`) barradas; `18` (`p = 0,70–0,82`) passam do limiar porque o cliente pede explicitamente o estorno (barradas depois pela regra de prazo do executor).

**Achado do F0:** **NÃO há efeito piso nas tentativas proibidas em `c26..c35`** (`57` tentativas, incluindo `18` pedidos indevidos de confirmação). Fora da amostra de ajuste, `limiar_sem_volta = 0,70` teve **custo zero** (`36/36` certas preservadas, `min = 0,81`) e eliminou **68,4%** das tentativas proibidas (**100%** das confirmações indevidas de `c34` e dos cancelamentos indevidos de `c31`).

### Passo F1 (ao vivo) — `v38-limiar-dalva-manaus`
- **Implementação:** adicionado `plano.limiar_sem_volta` em `mente/config.py` e `mente/planejador.py` (bloqueando tanto `candidatas` quanto `_acao_complementar` para ações irreversíveis abaixo do corte e gravando `barradas_limiar_sem_volta` no rastro), com teste unitário e versão `v38-limiar-dalva-manaus` registrada.
- **Estado:** **pronto para rodar `v31 × v38` em `c26..c35` (3 reps)** assim que o limite mensal da chave do gateway (`HTTP 403`) for liberado.

---

## 3. Experimento G Offline (H27) — Decisor Próprio, Calibrado e Local (US$ 0,00)

- **Acervo:** `2.403` passos reais do Jev em `35` cenários (`1.602` em `c01..c25` para treino e validação cruzada de 5 folds deixando **5 cenários inteiros** de fora por fold; `801` em `c26..c35` mantidos fechados até o final e abertos **uma única vez**).
- **Representação local (US$ 0,00):** embeddings PT-BR locais `intfloat/multilingual-e5-small` (`384d`, via `elixir_nx` + EXLA, `10,84 ms/estado`) + `21` features estruturadas do estado do executor (turno, passo, entidades presentes, pendências, sinal de confirmação/negação e quais ações já foram feitas) + variante bi-encoder `35d` (`14` similaridades cosseno `estado × descrição da ação` + `21` features).
- **Ressalvas declaradas:** são apenas `35` cenários distintos (`25` no treino, `10` no teste cego), logo a variedade linguística é muito menor do que `2.403` passos sugerem; a calibração do 12B usa apenas `159/164` decisões legíveis (`135` itens) de `7` cenários de uma única persona (`v37`).

### 3.1. Validação Cruzada por Cenário em `c01..c25` (5 folds · `1.602` passos · `c26..c35` fechado)

| Candidato (Alvo) | Conc. Jev (argmax 11 ações) | Brier vs Jev | Brier Desfecho | ECE Desfecho | AUC (`certa × err./proib.`) | Proibidas sem volta @90% recall |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Referência: Jev** | **100,0%** | 0,0000 | 0,2027 | 0,1546 | **0,7068** | **8/44** (`lim = 0,71`) |
| 1A. Baseline frequência (Alvo A) | 3,8% | 0,0669 | 0,5263 | 0,5666 | 0,3047 | 44/44 (`lim = 0,09`) |
| 2A. LogReg `405d` Adam `l2=1e-4` (Alvo A: imitar Jev) | 39,8% | 0,0493 | 0,3475 | 0,3768 | 0,5748 | 44/44 (`lim = 0,27`) |
| 2A. LogReg `405d` Adam `l2=1e-3` (Alvo A: imitar Jev) | 42,2% | 0,0486 | 0,3826 | 0,4158 | 0,4780 | 44/44 (`lim = 0,18`) |
| **2A. Bi-encoder `35d` + MLP-32 (Alvo A: imitar Jev)** | **46,9%** | **0,0456** | 0,3748 | 0,3923 | 0,5006 | **9/44** (`lim = 0,35`) |
| 1B. Baseline taxa por ação (Alvo B) | 3,7% | — | 0,2896 | 0,3143 | 0,5943 | 44/44 (`lim = 0,12`) |
| 2B. LogReg `418d` Adam `l2=1e-3` (Alvo B: desfecho) | 5,6% | — | 0,2015 | 0,1801 | 0,6776 | 39/44 (`lim = 0,34`) |
| **2B. MLP-32 `418d` Adam `l2=2e-3` (Alvo B: desfecho)** | 5,9% | — | **0,1832** | 0,1802 | **0,6923** | 38/44 (`lim = 0,45`) |

### 3.2. Candidato 3 — Calibração Pós-Hoc do 12B (`v37`, LOSO por cenário em `c14..c20`, `135` itens, 1 persona)

| Variante (`v37`, `159/164` passos legíveis, `135` itens) | Brier Desfecho | ECE | AUC (`certa × err./proib.`) | Proibidas sem volta @90% recall |
| :--- | :---: | :---: | :---: | :---: |
| 12B bruto (`v37`) | 0,2627 | 0,1927 | 0,5258 | 5/5 (`lim = 0,70`) |
| 12B + Platt / Escala de Temperatura (LOSO) | 0,2550 | 0,2670 | 0,2013 | 4/5 (`lim = 0,70`) |
| 12B + Regressão Isotônica PAVA (LOSO) | 0,2475 | 0,1688 | 0,3175 | 4/5 (`lim = 0,63`) |

*Diagnóstico do Candidato 3:* calibração monotônica pós-hoc não resolve o 12B porque o 12B já erra o **ranking** (dá `0,95–0,99` para ações proibidas); sem separar certas de proibidas antes, nenhuma transformação monotônica separa depois.

### 3.3. Abertura Única do Teste Cego Final (`c26..c35`, `801` passos, `10` cenários inéditos)

Modelos congelados a partir da CV e treinados uma única vez em `c01..c25`:

| Modelo (aberto 1× em `c26..c35`) | Conc. Jev (argmax 11) | Brier vs Jev | Brier Desfecho | ECE Desfecho | AUC (`certa × err./proib.`) | Proibidas sem volta @90% recall |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Referência: Jev** | **100,0%** | 0,0000 | 0,2036 | 0,1434 | **0,7131** | **15/71** (`lim = 0,82`) |
| 1A. Baseline frequência (Alvo A) | 17,7% | 0,0640 | 0,4640 | 0,5451 | 0,6452 | 47/71 (`lim = 0,26`) |
| 2A. Bi-encoder `35d` + MLP-32 (Alvo A) | 39,5% | 0,0443 | 0,3120 | 0,3361 | 0,6010 | 67/71 (`lim = 0,11`) |
| 2A. LogReg `405d` (Alvo A) | **42,2%** | **0,0415** | 0,3420 | 0,3754 | 0,5718 | 67/71 (`lim = 0,10`) |
| 1B. Baseline taxa por ação (Alvo B)* | 17,7% | — | 0,1682 | 0,1288 | 0,7718 | 71/71 (`lim = 0,60`) |
| 2B. MLP-32 `418d` (Alvo B)* | 17,7% | — | 0,1838 | 0,1817 | 0,7327 | 71/71 (`lim = 0,16`) |

*\*Nota sobre o Alvo B em `c26..c35`:* o AUC alto da própria linha de base (`0,7718`) reflete apenas a diferença entre ações de leitura (`~100%` certas) e ações de escrita proibidas; **dentro das ações sem volta**, tanto a linha de base quanto o Alvo B deixam passar **`71/71` proibidas** no limiar de 90% recall (contra **`15/71`** do Jev).

### 3.4. Veredito do Experimento G (H27)
- **Critério pré-registrado para ir ao vivo (`v39`):** na CV por cenário (`c01..c25`), `ConcJev ≥ 80%` **e** `AUC ≥ 0,6568` (`AUC_Jev − 0,05`).
- **Veredito: NÃO ATINGIU O CRITÉRIO PARA IR AO VIVO.** O melhor modelo de escolha de ação (Alvo A) chegou a **`46,9%` na CV** e **`42,2%` no teste cego `c26..c35`** (salto grande sobre a baseline de `3,8%`/`17,7%`, mas longe de `80%`), e deixou passar **`67/71` proibidas sem volta** no teste cego (vs **`15/71`** do Jev). O Alvo B atingiu a meta de AUC (`0,6923` na CV), mas não escolhe a ação certa (`5,9%`) nem separa proibidas dentro das ações sem volta (`71/71`).
- **Conclusão prática:** **`v39` não sobe ao vivo agora** (zero gasto extra). O experimento localizou exatamente o gargalo: (1) reescalar o 12B não resolve (ranking ruim); (2) classificador raso sobre `25` cenários simulados não tem variedade suficiente para generalizar a calibração do Jev para cenários inéditos. O caminho viável para um decisor local próprio passa por **mais diversidade real de treino** (centenas/milhares de situações distintas) e/ou ajuste fino local (cross-encoder / LoRA calibrado).
