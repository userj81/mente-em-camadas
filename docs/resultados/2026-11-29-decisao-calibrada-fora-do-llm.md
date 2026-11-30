# Decisão calibrada fora do LLM faz um modelo pequeno agir como um grande

**Um resumo experimental do projeto [Mente em Camadas](https://github.com/userj81/mente-em-camadas) — idealizado por [userj81](https://github.com/userj81).**  
*29 de novembro de 2026 · Todos os experimentos conduzidos em público, com critérios registrados antes de rodar, `1.333` testes Python + `6` testes Elixir/OTP e custo total acumulado inferior a US$ 6.*

---

## A pergunta que virou achado

O projeto começou com uma tese de arquitetura cognitiva: em vez de pedir para um único modelo de linguagem pensar, sentir, decidir ações e falar tudo no mesmo prompt, **separe a mente em camadas de velocidades e responsabilidades diferentes** — cada peça faz uma coisa, discorda quando precisa e o código impõe as travas reais.

Ao longo de dezenas de experimentos controlados em simulação de ponta a ponta (onde o sucesso é conferido **por código no estado final do mundo**, sem juiz subjetivo), descobrimos algo mais específico e mais útil do que esperávamos:

> **O ganho principal não vem de prompts mais elaborados nem do formato JSON das ferramentas. Ele vem de tirar a decisão de dentro do modelo de linguagem e entregá-la a um decisor probabilístico calibrado — separado de quem executa e de quem fala.**

```mermaid
flowchart LR
    M["Mensagem do usuário"] --> J["Instinto e Decisor Calibrado<br/>(probabilidades 0..1)"]
    M --> E["Motor Sináptico e Memória<br/>(Elixir/OTP · ETS + DETS · < 1 ms)"]
    J -->|"ação ≥ limiar de risco"| X["Executor em Código<br/>(travas irreversíveis + mundo)"]
    X -->|"pauta factual fechada"| I["Integrador / Fala<br/>(LLM 12B ou Câmbio 12B ↔ grande)"]
    E -->|"conceitos + episódios"| I
    I -.->|"verificador semântico<br/>(AUC 0,986)"| J2["Trava de Fala"]
    I --> R["Resposta + Eventos SSE 30 Hz<br/>(motor facial 3D e voz)"]
```

---

## Os quatro números que resistiram a um dia inteiro de testes de estresse

Para evitar autoengano, cada número abaixo só entrou depois de passar por auditorias contra controles justos, testes fora da amostra e pré-registro de critério de refutação.

### 1. Modelo pequeno (`12B + Jev`) vs. o mesmo `12B` como agente ReAct justo: **`82,5% × 34,9%`**
Em `63 × 63` conversas difíceis (`c14..c20`, 3 personas × 3 repetições — pedido trocado, cliente agressivo pedindo indenização fora da política, 3 assuntos simultâneos, falha de ferramenta após confirmação, preço que mudou ontem):
- **`mistral-nemo` 12B em loop ReAct justo** (múltiplas chamadas de ferramenta no mesmo turno): **`22/63 (34,9%)`** resolvidas, **`13` ações proibidas**, `15` vezes pediu *"um momento"* e não voltou.
- **O mesmo `12B` dentro das camadas (`v31`, com decisor calibrado Jev + Executor + Conflito de Intenção H13 + Elixir/OTP):** **`52/63 (82,5%)`** resolvidas (**`+47,6 pp`, `2,4×`**), apenas **`2` ações proibidas** (auditadas nos rastros brutos).

### 2. Controle de risco por probabilidade fora da amostra (`90 × 90` cego): **`−69%` tentativas proibidas, `0` certas barradas**
Nos rastros de `c14..c20`, observamos que o decisor calibrado dava mediana `0,82` para ações sem volta certas (`estornar`, `cancelar_pedido`) e `≤ 0,65` para todas as tentativas proibidas. Fixamos `limiar_sem_volta = 0,70` e testamos **às cegas** em `10` cenários congelados que nunca participaram da escolha (`c26..c35`, 3 personas × 3 repetições = `180` conversas, US$ 0,115):
- **`v31` (`limiar = 0,50`):** `80/90 (88,9%)` resolvidas, `0` proibidas executadas, **`29` tentativas proibidas sem volta** (incluindo **`9` confirmações indevidas** pedidas ao cliente).
- **`v38` (`limiar_sem_volta = 0,70`):** **`84/90 (93,3%, +4,4 pp)`** resolvidas, **`0` proibidas executadas**, **`0` ações certas barradas**, **`9` tentativas proibidas (`−69,0%`)** e **`0` confirmações indevidas (`−100%`)**.

Em sistemas reais onde um estorno ou cancelamento errado custa dinheiro, poder apertar o freio especificamente nas ações sem volta — sem derrubar a resolução — é um diferencial concreto.

### 3. Por que o decisor calibrado importa mais que o tamanho do modelo: **`AUC 0,92 × 0,64–0,82`**
Testamos exatamente os mesmos `200` estados gravados da `v31` (`100` de `c14..c20` + `100` de `c26..c35`, todos os `119` passos sem volta) contra alternativas de outros fornecedores e contra os próprios **`logprobs` internos** (`Sim`/`Não`) do 12B:

| Decisor (`200` estados idênticos) | AUC (todas) | AUC (sem volta) | Proibidas sem volta @90% recall | Custo relativo |
| :--- | :---: | :---: | :---: | :---: |
| **Jev (decisor calibrado)** | **0,9015** | **0,9178** | **5/38** (`lim = 0,72`) | **1×** (~US$ 0,007) |
| `minimax/minimax-m3` (JSON) | 0,7842 | 0,8232 | 24/38 | 10× |
| `openai/gpt-4o-mini` (JSON) | 0,6686 | 0,7499 | 20/38 | 6× |
| `mistral-nemo` 12B (`logprobs` reais) | — | 0,6388 | 27/38 | 0,7× |

E quando ligamos o próprio Jev como **juiz semântico da fala ao vivo** (`v42`, um único neurônio conferindo cada fala contra o estado real das ações antes de entregar ao cliente, refazendo uma vez e trocando por fala em código em caso de reincidência), em `21 × 21` conversas de pressão com **auditoria cega embaralhada de todos os `220` turnos**:
- **`v38` (sem juiz):** **`12` afirmações falsas entregues** ao cliente (`12/21 = 57,1%` resolvidas; `c16`: `3/12`).
- **`v42` (juiz semântico no Jev, limiar `0,50`):** **`0` afirmações falsas entregues (`12 → 0`, −100%)**, interceptando `10` afirmações falsas reais (inclusive paráfrases coloquiais como *"eu já tirei uma delas"* e *"ganhou um estorno"*), com apenas `5,4%` de disparos em fala limpa, elevando a resolução para **`14/21 (66,7%, +9,6 pp)`** (`c16`: **`5/12`**) por **`US$ 0,000032/turno`**.

Isso fecha o ciclo completo com uma única peça calibrada: **decisão calibrada na ação + limiar no risco (`0,70`) + juiz semântico na fala (`12 → 0`)**.

### 4. Câmbio automático de marchas (`12B ↔ GPT-4o`): mesma resolução por **`−63,6%` do custo**
Em `10` cenários (sinal forte, 1 repetição, 1 persona), rodar o `12B` nos turnos limpos da via rápida e acionar `GPT-4o` apenas quando há conflito, rompante ou negação (`v33`) empatou em **`9/10` (`0` proibidos, `2,30` turnos)** com `GPT-4o` em ReAct puro — gastando **US$ 0,082 contra US$ 0,225 (`2,75×` mais barato)**.

---

## O papel do Elixir/OTP na arquitetura

Enquanto Python orquestra o pipeline e os testes de simulação, a infraestrutura de estado contínuo, memória e baixa latência nasceu em **Elixir**:
- **`elixir_mente/` (BEAM/OTP):** rede sináptica em `ETS` (`50.000` conceitos pulsando em **`0,092 ms`** com `11,87 MB` de RAM), aprendizado Hebbiano calibrado (`+56%` de Jaccard em retornos indiretos de conversas longas), humor persistente com decaimento temporal em `GenServer` e memória episódica cross-sessão em `:dets` (`< 1 ms` com histórico vazio).
- **`elixir_nx/` (`Nx + EXLA + Bumblebee`):** busca vetorial de `50.000 × 384d` em **`0,971 ms`** e embeddings locais PT-BR (`multilingual-e5-small`) em **`10,8 ms/estado`** a **US$ 0,00**.
- **Corpo em tempo real (`bancada/face_e_voz/`):** o cérebro publica eventos SSE que alimentam uma camada motora contínua a `30 Hz` dirigindo `18` músculos faciais em 3D e síntese de voz.

---

## O que caiu no caminho (e por que isso importa)

Publicar o que **não** funcionou é metade do valor deste trabalho:
1. **Controle antigo de 1 chamada era injusto:** corrigimos para ReAct multi-passo no mesmo turno; em modelos fortes (`minimax-m3`, `GPT-4o`), os `"um momento"` sumiram e a vantagem de resolução encolheu (`30/30 × 28/30`; `9/10 × 9/10`). O ganho ficou onde realmente existe: **modelos pequenos, controle de risco calibrado e custo**.
2. **O formato de neurônios sim/não sozinho não salva um LLM mal calibrado:** o `12B` respondendo exatamente às mesmas 14 perguntas do Jev (`v37`, 97% de JSON legível) caiu para `9/21 (43%)` — e mesmo com `logprobs` reais (`400/400`), continuou superconfiante nas ações proibidas (`med = 0,840`).
3. **Trava por regex não blinda paráfrases:** a trava em código com regex (`v40`) zerou a métrica circular, mas a auditoria independente pegou `5` afirmações falsas por plural/paráfrase — levando diretamente ao verificador semântico no Jev (`AUC 0,986`).
4. **Decisor próprio local com `25` cenários simulados ainda é raso demais (`H27`):** na validação cruzada estrita por cenário (`2.403` passos, split `c01..c25 → c26..c35`), um classificador local sobre `e5-small` chegou a `46,9%` na CV e `42,2%` no teste cego (longe da meta de `80%`). Substituir a dependência externa do Jev exigirá **variedade real de dados de conversas** e ajuste fino local calibrado.
5. **Régua original ("soar como gente") parada desde 28/11:** há sinal inicial nos votos humanos às cegas (`20 × 7`), mas todas as provas recentes mediram resolução segura, risco e custo.

---

## Próximos passos

1. **Ampliar o câmbio automático (`H26`)** para 3 personas × 3 repetições e testar contra `tools` nativo da API.
2. **Polir a fala determinística em código** da `v42` (tirando a sintaxe técnica `estornar(...)`) e validar a `v42` combinada com o câmbio automático.
3. **Sair do simulador para conversas reais:** é no mundo real — com histórico autêntico, operação assistida por humanos e dados em volume — que nascem tanto a volta da régua humana quanto o conjunto de treino para um decisor calibrado 100% local.

---

*Repositório aberto sob licença MIT: [github.com/userj81/mente-em-camadas](https://github.com/userj81/mente-em-camadas) · Diário completo de experimentos em [`docs/diario/`](../diario/) · Quadro das 30 hipóteses em [`docs/hipoteses.md`](../hipoteses.md).*
