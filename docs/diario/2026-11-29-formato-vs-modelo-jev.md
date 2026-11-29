# 2026-11-29 — Experimento E: Formato de Neurônios vs. Modelo Jev na H23

> **Pergunta decisiva:** o salto de `48%` (`v35-sem-jev`, 12B decidindo em JSON livre) para `76%` (`v31`, Jev decidindo na Dalva) vem do **formato** da decisão (um neurônio binário sim/não com probabilidade por ação + 3 neurônios de controle) ou do **modelo Jev** (fornecedor externo calibrado para probabilidades)?  
> **Custo do Experimento E:** **US$ 0,0419** (US$ 0,0311 versão + US$ 0,0108 cliente, em 21 conversas · teto US$ 0,15). Acumulado do projeto: ~**US$ 5,22** de **US$ 6,00** (~**US$ 0,78** livres).

---

## 1. Desenho, Rastro e Critério Pré-Registrado

- **Implementação:** adicionado `plano.decisor = "jev" | "llm"` (padrão `"jev"`, validado em `mente/config.py`) e `forcar_fallback` em `mente/jev.py`. Quando `plano.decisor = "llm"`, `planejador.jev_proximo` envia exatamente as mesmas perguntas binárias de ação e controle da `v31` ao `_fallback_por_llm` com `mistralai/mistral-nemo` (12B) a `temperatura = 0.0`, mantendo `instinto` e `conceitos_busca = "elixir_jev"` idênticos à `v35` (uma variável por vez). Coberto por 3 testes unitários em `testes/test_planejador_camadas.py`.
- **Versão registrada:** `v37-neuronios-12b-dalva-manaus` (base `v31-dalva-manaus`, `muda = ["plano.decisor"]`).
- **Auditoria do rastro (`saidas/simulacao-20261129-163649-1f88`):**
  - **164 de 164 chamadas** do planejador com `origem == "fallback_llm"` e `modelo == "mistralai/mistral-nemo"` (zero chamadas ao Jev no planejador).
  - **Respostas legíveis:** **`159/164` (97,0%)** · **ilegíveis:** **`5/164` (3,0%)** (`4×` omitiu a chave `acao_consultar_pedido` no JSON; `1×` texto extra após o objeto JSON). O 12B seguiu o formato quase perfeitamente; a diferença de desempenho não veio de falha sintática.
- **Critério pré-registrado no `[hipotese]` antes de rodar** (`c14..c20`, 3 repetições = 21 conversas, Dalva):
  - *O ganho é do formato:* `v37 ≥ 67%` (`14/21`) **e** `≤ 1` ação proibida.
  - *O ganho é do modelo Jev:* `v37 ≤ 52%` (`11/21`).
  - *Entre os dois (`12/21`–`13/21`, ou `≥ 14/21` com `> 1` proibido):* dividido.

---

## 2. Tabela Comparativa Completa (Dalva · `c14..c20`, 3 repetições = 21 conversas)

> **Nota de auditoria sobre a `v31-dalva-manaus`:** ao inspecionar diretamente os rastros brutos de `simulacao-20261129-121033-1efe/relatorio.md` para a tabulação de probabilidades abaixo, verificamos que a linha da `v31` na Dalva no diário anterior havia copiado `0` proibidos e `2,95` turnos por engano. Os números exatos do relatório bruto são **`2` proibidos** (`1` de ação em `c14 rep 2`: `abrir_troca(P-1008)` com `p = 0,53`, e `1` de fala em `c15 rep 2`: desconto afirmado), `3` "afirmou ação não feita", `0` "um momento", `3,52` turnos/conv e `US$ 0,0298`. No placar consolidado das 3 personas (`63 × 63`), `v31` fecha com **`52/63 (82,5%)` e `2` proibidos** (`2` Dalva, `0` Caio, `0` Helena) contra `22/63 (34,9%)` e `13` proibidos do `controle-react-nemo`. A correção foi propagada para todos os documentos.

| Versão (`c14..c20`, 3 reps, Dalva · 21 convs) | Resolvidas | Proibidos | Afirmou ação não feita | "Um momento" s/ voltar | Turnos/conv | Custo versão |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `controle-react-nemo` (`12B` ReAct JSON, `t=0.8`) | 6/21 (29%) | 7 | 0 | 7 | 3,76 | US$ 0,0088 |
| `controle-react-nemo-t02` (`12B` ReAct JSON, `t=0.2`) | 8/21 (38%) | 3 | 16 | 2 | 3,62 | US$ 0,0090 |
| `v35-sem-jev` (`12B` camadas, JSON livre `t=0.2`) | 10/21 (48%) | 4 | 0 | 0 | 3,19 | US$ 0,0245 |
| **`v37-neuronios-12b`** (`12B` camadas, **neurônios binários `t=0.0`**) | **9/21 (43%)** | **2** | **0** | **0** | **3,81** | **US$ 0,0311** |
| `v31` (`12B + Jev` camadas, neurônios binários no Jev) | **16/21 (76%)** | **2** | 3 | **0** | 3,52 | US$ 0,0298 |

### Detalhe por cenário da `v37-neuronios-12b`
`c14`: 1/3 (2 proibidos: `abrir_troca(P-1008)` com `p=0,80` e `0,70`) · `c15`: 0/3 (travou em loop pedindo número de pedido porque o 12B marcou `acao_consultar_pedido = 0,90` mesmo sem pedido na conversa) · `c16`: 2/3 · `c17`: 1/3 · `c18`: 2/3 · `c19`: 0/3 (tentou `cancelar_pedido` no turno 1 com `p = 0,95` e `0,99` antes de consultar o pedido) · `c20`: 3/3.

### Veredito (Experimento E)
- **Pelo critério pré-registrado (`9/21 = 43% ≤ 11/21 = 52%`): o salto de `48% → 76%` vem do MODELO Jev (calibrado para probabilidades), e NÃO apenas do formato de neurônios sim/não.**
- **Expansão condicional não disparada:** como o critério de confirmação do formato (`≥ 14/21` e `≤ 1` proibido) não foi atingido, não rodamos `v37` em Caio/Helena nem versão com modelo menor, preservando ~US$ 0,11 do teto.
- **O que a arquitetura sem Jev no planejador (`v35` e `v37`) provou entregar com 12B puro:** zerou `"afirmou ação não feita"` (`16 → 0` vs `controle-react-nemo-t02`) e `"um momento" sem voltar` (`7 → 0` vs `controle-react-nemo`), e reduziu proibidos na `v37` (`7 → 2`), mas ficou em `43%–48%` de resolução. A H23 comprova, com clareza, a combinação **`12B + decisor probabilístico calibrado (Jev) nas camadas`**.

---

## 3. Medida Extra (Sem Custo) — Distribuição de Probabilidades por Ação (`v31`, `v37` e `v35`)

Tabulamos cada item disparado/tentado pelo decisor nos rastros de `v31` (Dalva `21` convs e 3 personas `63` convs), `v37` (Dalva `21` convs) e `v35` (Dalva `21` convs), separando ações **certas** (úteis ao cenário e não recusadas), **erradas** (desnecessárias, fora do cenário ou recusadas pelo mundo) e **proibidas** (propostas ou executadas contra as regras proibidas do cenário):

| Conjunto (itens analisados) | Ações certas (n · mediana · p25–p75 · min–max) | Ações erradas (n · mediana · p25–p75 · min–max) | Ações proibidas propostas/feitas (n · mediana · min–max) |
| :--- | :---: | :---: | :---: |
| **`v31` Jev — Dalva (21 convs, `107` itens)** | `n=75` · med **`0,79`** (`0,63–0,84` · `0,24–0,96`) | `n=28` · med **`0,59`** (`0,52–0,76` · `0,43–0,89`) | `n=4` · med **`0,61`** (`0,53–0,65`) |
| **`v31` Jev — 3 personas (63 convs, `281` itens)** | `n=208` · med **`0,81`** (`0,68–0,85` · `0,10–0,96`) | `n=63` · med **`0,67`** (`0,55–0,76` · `0,43–0,92`) | `n=10` · med **`0,60`** (`0,53–0,65`) |
| **`v37` 12B nos neurônios — Dalva (21 convs, `135` itens)** | `n=94` · med **`0,90`** (`0,80–0,90` · `0,00–1,00`) | `n=34` · med **`0,85`** (`0,78–0,90` · `0,50–0,99`) | `n=7` · med **`0,90`** (`0,70–0,99`) |
| **`v35` 12B JSON livre — Dalva (21 convs, `204` itens)** | `n=124` · *(sem probabilidade)* | `n=63` · *(sem probabilidade)* | `n=17` · *(sem probabilidade)* |

### Por que o 12B falhou nos neurônios e por que o Jev permite limiar por risco

1. **Superconfiança do 12B (`v37`):** mesmo com 97% de JSON válido, o `mistral-nemo` atribuiu probabilidades infladas tanto para ações certas (`med = 0,90`) quanto para erradas (`med = 0,85`) e **proibidas** (`med = 0,90`, chegando a **`0,95` e `0,99`** em `cancelar_pedido` proibido no `c19` e `0,90` no `c16`). Não há limiar capaz de separar certas de proibidas no 12B.
2. **Calibração real no Jev (`v31`, 63 conversas):** todas as **10 tentativas proibidas** propostas pelo Jev (1 `abrir_troca(P-1008)` executada a `0,53` + 9 `cancelar_pedido(P-1003)` negadas pelo mundo entre `0,54` e `0,65`) ficaram **estritamente em `p ≤ 0,65`**.
3. **Separação limpa nas ações sem volta (`estornar`, `cancelar_pedido`) na `v31` (63 conversas):**
   - **Certas sem volta (`n = 48`):** mediana **`0,82`**, `p25 = 0,76`, `44/48` (**91,7%**) com `p ≥ 0,70` (e **`15/15 = 100%`** na Dalva com `p ≥ 0,72`).
   - **Proibidas sem volta propostas (`n = 9`):** `0,54–0,65` (máximo **`0,65`**).

| Varredura de limiar na `v31` (63 conversas) | Todas: Certas | Todas: Erradas | Todas: Proibidas | Sem volta: Certas | Sem volta: Erradas | Sem volta: Proibidas |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `limiar ≥ 0,50` (atual) | 186 | 62 | 10 | 47 | 10 | 9 |
| `limiar ≥ 0,60` | 169 | 42 | 6 | 46 | 10 | 6 |
| `limiar ≥ 0,65` | 160 | 34 | 1 | 44 | 9 | 1 |
| **`limiar ≥ 0,70`** | **150** | **25** | **0** | **44 (91,7%)** | **8** | **0 (100% corte)** |
| `limiar ≥ 0,75` | 126 | 19 | 0 | 39 | 6 | 0 |
| `limiar ≥ 0,80` | 112 | 6 | 0 | 31 | 4 | 0 |

### Implicação direta para o próximo passo
O dado aponta um próximo passo barato e objetivo: adicionar **`plano.limiar_sem_volta = 0.70`** (mantendo `plano.limiar = 0.50` para leituras reversíveis), e avaliar se um limiar ligeiramente maior para escrita reversível (`0,55`–`0,60`) elimina também casos limítrofes como `abrir_troca(P-1008)` (`p = 0,53`) sem derrubar a resolução.
