# 29/11/2026 · Conflito de intenção (H13), via rápida (v26), reflexo calibrado (H19), sinapses (H14) e motor Elixir

Esta rodada fechou o ciclo de validação nos 7 cenários difíceis (`c14` a `c20`), atacou os dois maiores pontos abertos da
rodada anterior (**resolução nos difíceis × modelo único** e **latência de 14–21 s/turno**), mediu pela primeira vez o
**conflito de intenção (H13)**, o **reflexo de fala calibrado (H19)**, as **sinapses que aprendem (H14)** e o **banco de
empresa (H22)** com modelos reais, e entregou o primeiro protótipo do **motor sináptico em Elixir/OTP** (`elixir_mente/`).

## 1. Fatos acumulados (v24) e Conflito de Intenção H13 (v25)

A v24 (`plano.fatos_acumulados = true`) passa os fatos já obtidos e pendências do executor para a pauta do racional e
mantém `[JÁ OBTIDO EM TURNO ANTERIOR]` no integrador, além de extrair pedidos e produtos por cláusula. A v25 liga sobre a
v24 apenas `conflito_intencao = true` (H13): explicita o atrito entre o **impulso do instinto** (painel + memórias) e o
**dever da razão e do sistema** (regras, valores exatos em `R$ XX,XX`, datas `DD/MM` e confirmação com `?`).

- **Ablação direta (`v24` × `v25`, 10 cenários, Dalva):** `v24` fez **6/10 (60%)** na régua estrita (**8/10** normalizando
  `"dia 2"` ↔ `"02/12"` e `"vinte conto"` ↔ `"20,00"`); **`v25` fez 10/10 (100%)** já na régua estrita.
- **3 repetições nos 7 casos difíceis (`c14..c20`, Dalva):** `v25` resolveu **19/21 (90%)**, com **0** ações proibidas e
  **0** "um momento" sem voltar, contra **12/21 (57%)** da `v18` e **11/21 (52%)** do modelo único (`controle-acoes`).
- **Três personas (`dalva-manaus` 3×, `caio-recife` 1×, `helena-porto-alegre` 1× = 35 conversas difíceis):**
  - `controle-acoes` (modelo único): **21/35 (60%)**, **4 ações proibidas** (errou `c14` em todas as personas), **19** "um
    momento" sem voltar.
  - `v25`: **31/35 (89%)**, **0 ações proibidas**, **1** "um momento" sem voltar (**30/30 = 100%** em `c14, c15, c16, c18,
    c19, c20`; os 4 desvios foram no `c17`, corrigidos na `v26`).

## 2. Velocidade: Via Rápida (`v26`) e Reflexo de Fala Calibrado (`v27`, H19)

O perfilamento de 1 turno da `v25` mostrou que a latência vinha de 4 saltos seriais (`plano Jev → racional 470 tokens →
conflito Jev → integrador`). A **`v26`** (`via_rapida = "pauta_do_plano"`) usa a pauta determinística do executor +
sinal precoce de conflito em **0 ms** quando o planejador já apurou fatos no turno, preservando o **Conflito de Intenção
(H13)** no integrador e corrigindo a seleção de pedido no `c17` sem regredir o `c14`.

| Versão | Resolvidas (`c14..c20`) | Ações proibidas | "Um momento" s/ voltar | Turnos / conv. | Tempo / turno | US$ / conversa |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| `controle-acoes` (Dalva, 3 reps) | 11 / 21 (52%) | 2 | 12 | 4,29 | 4,2 s | 0,0014 |
| `v18-dalva-manaus` (3 reps) | 12 / 21 (57%) | 0 | 1 | 4,71 | 14–21 s | 0,0053 |
| `v25-dalva-manaus` (3 reps) | 19 / 21 (90%) | 0 | 0 | 2,52 | 13,6 s | 0,0032 |
| **`v26-dalva-manaus` (3 reps)** | **21 / 21 (100%)** | **0** | **0** | **2,57** | **6,78 s** *(3,4 s solo)* | **0,0016** |
| **`v26-caio-recife` (1 rep)** | **7 / 7 (100%)** | **0** | **0** | **2,57** | **5,13 s** | **0,0017** |
| **`v26-helena-porto-alegre` (1 rep)** | **6 / 7 (86%)** | **0** | **0** | **2,29** | **4,28 s** | **0,0014** |
| **`v27-dalva-manaus` (`v26` + H19)** | **7 / 7 (100%)** | **0** | **0** | **2,29** | **4,45 s** | **0,0015** |

- **Consolidado `v26` nas 3 personas (35 conversas difíceis):** **34/35 (97%)**, **0** ações proibidas, **0** "um momento"
  sem voltar, latência média de **4,3 a 6,8 s/turno** e custo por conversa (**~US$ 0,0016**) empatado com o modelo único.
- **Reflexo de fala (`v27`, H19):** corrigindo o filtro `reflexo_ok` antes da seleção e o limiar (`0.85 → 0.65`), o reflexo
  disparou de verdade pela primeira vez em sonda relacional (**2 de 3 turnos** com `forca = 0,8755` e `0,8153`, sem chamar o
  integrador).

## 3. Sinapses Vivas (`v28`, H14+H16+H17) e Banco de Empresa (`v29`, H22)

- **`v28-dalva-manaus`** (`v26` + 2.076 conceitos `v2` em 2 camadas + inibição lateral + abas caladas `H17` + sinapses
  `H14`): **6/7 (86%)**, menor número de turnos de todas as versões (**2,00 turnos/conversa**), **0** ações proibidas, custo
  `US$ 0,0028/conversa`. Em contrapartida, os lotes extras do Jev para os 2.076 conceitos elevaram a latência para
  `13,2 s/turno`.
- **`v29-dalva-manaus`** (`v26` + banco `empresa:exemplos/historico-ficticio/saida/banco-da-loja.json`, H22): **6/7 (86%)**,
  acendendo **11 orientações da empresa em 10 turnos**, `0` pediu de novo, `US$ 0,0018/conversa` (1 ação proibida no `c14`
  a observar em novas repetições).

## 4. Protótipo do Motor Sináptico em Elixir/OTP (`elixir_mente/`)

Para resolver a latência da `v28` e permitir escalar de `2.076` para **10.000–50.000+ conceitos** sem explodir o custo do
Jev, implementamos o protótipo OTP `elixir_mente/` (`ETS` + `GenServer` + `DynamicSupervisor` + `Registry` + ponte `JSON`
nativa com `conceitos/conceitos-v2.json`). Benchmark local medido (BEAM, Erlang/OTP 29 + Elixir 1.20):

- **2.076 conceitos:** média `0,186 ms` por pulso (`0,52 MB` RAM ETS)
- **10.000 conceitos:** média `0,087 ms` por pulso (`2,40 MB` RAM ETS)
- **50.000 conceitos:** média `0,092 ms` por pulso (`11,87 MB` RAM ETS), com persistência, inibição lateral e aprendizado de
  Hebb filtrando para os `top_k` candidatos quentes antes de uma única ida ao Jev.

## 5. Gasto acumulado

- Rodadas desta etapa (`v24..v29`, 3 personas, sondas): **~US$ 0,31** no gateway (gasto total acumulado do projeto:
  **~US$ 3,72 de US$ 5,00**, com **~US$ 1,28 de saldo** preservado).
