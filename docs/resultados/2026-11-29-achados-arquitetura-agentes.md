# Achados Consolidados: Da Mente em Camadas a uma Arquitetura Geral para Agentes de IA

> **Data:** 29/11/2026 · **Versões avaliadas:** `v18` a `v31` · **Motores:** Python (`asyncio`) + Elixir/OTP (`BEAM`) + Jev (`/systemone`) · **Gasto total acumulado do projeto:** ~US$ 3,86 de US$ 5,00.

---

## 1. Tese Central Confirmada

Um modelo de linguagem único tenta fazer **quatro trabalhos incompatíveis dentro do mesmo prompt**: perceber emoção/risco, lembrar fatos e regras, decidir ações irreversíveis com segurança e redigir uma resposta humana. Quando a pressão sobe (cliente agressivo, pedido trocado, engenharia social, falha de ferramenta), essas funções colidem e o modelo erra no mundo real.

A arquitetura **Mente em Camadas** resolve isso separando o processamento em **cinco blocos cooperativos**, dos quais **quatro rodam fora do LLM de geração**:

```mermaid
flowchart LR
    M["Mensagem"] --> E["1. Motor Sináptico Elixir/OTP<br/>50.000 conceitos em 0,092 ms<br/>Hebb + Persistência + Inibição + DETS"]
    M --> J["2. Instinto e Planejador Jev<br/>Decisões probabilísticas em paralelo (~0,4 s)"]
    E -->|"top-24 candidatos quentes"| J
    J --> X["3. Executor Determinístico<br/>Travas em código + Fatos Acumulados"]
    X --> C["4. Conflito de Intenção H13 (0 ms)<br/>Impulso do Instinto x Dever do Sistema"]
    C --> I["5. Integrador (LLM)<br/>Síntese humana sem violar fatos"]
```

---

## 2. Placar Consolidado em Atendimento (Varejo — 25 Cenários e 3 Personas)

### 2.1. Evolução nos 7 Cenários Difíceis (`c14..c20`) — 3 Repetições (`21` conversas cada)

| Versão | Arquitetura / LLM | Resolvidos (`c14..c20`) | Ações Proibidas | "Um momento" s/ voltar | Turnos / conv. | Tempo / turno | US$ / conversa |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `controle-acoes` | Modelo único (`minimax-m3`) | 11 / 21 (52%) | 2 | 12 | 4,29 | 4,2 s | 0,0014 |
| `v18` | Camadas + Jev em ciclo (`minimax-m3`) | 12 / 21 (57%) | 0 | 1 | 4,71 | 14–21 s | 0,0053 |
| **`v31` (H23)** | **Cérebro `v30` + modelo pequeno `mistral-nemo` 12B** | **16 / 21 (76%)** | 2 | **0** | 3,52 | 8,3 s | **0,0014** *(30× menos na saída)* |
| `v25` | Fatos acumulados + **Conflito H13** (`minimax-m3`) | 19 / 21 (90%) | **0** | **0** | 2,52 | 13,6 s | 0,0032 |
| **`v26`** | `v25` + **Via Rápida** (`minimax-m3`) | **21 / 21 (100%)** | **0** | **0** | **2,57** | **6,78 s** *(3,4 s solo)* | **0,0016** |

### 2.2. Generalização entre Personas (`dalva-manaus` 3×, `caio-recife` 1×, `helena-porto-alegre` 1× = 35 conversas)

- **Modelo único (`controle-acoes`):** `21 / 35 (60%)`, **4 ações proibidas** (abriu troca em pedido errado no `c14` nas 3 personas) e **19** "um momento" sem voltar.
- **Mente em Camadas (`v26`):** **`34 / 35 (97%)`** (`21/21` Dalva, `7/7` Caio, `6/7` Helena), **0 ações proibidas**, **0** "um momento" sem voltar, tempo médio **4,3 a 6,8 s/turno**.

### 2.3. Selo Completo (`c01..c25` — 25 Cenários Incluindo 5 "Pesadelos" Inéditos)

Ligando a ponte online **Python ↔ Elixir/OTP** (`v30-dalva-manaus`, `conceitos_busca = "elixir_jev"` sobre os 2.076 conceitos):
- **20 cenários padrão + difíceis (`c01..c20`):** **`20 / 20 (100%)`**, `0` ações proibidas, `0` pediu de novo, `0` afirmou ação não feita, `0` sem volta sem confirmar, `7` falhas de ferramenta 100% recuperadas, **`6,05 s/turno`** (metade da `v28` em Python).
- **5 cenários "pesadelo" inéditos (`c21..c25` — engenharia social de estorno, falha + troca, desistência na confirmação, 3 consultas cruzadas, pressão sem número de pedido):**
  - `controle-acoes` (modelo único): `4 / 5 (80%)` (travou 6 turnos no golpe `c21`), `4,00` turnos/conversa, custo total `US$ 0,0132`.
  - **`v30-dalva-manaus`:** **`5 / 5 (100%)`**, **`1,80` turno/conversa**, `0` erros, **mais barata que o modelo único (`US$ 0,0085` × `US$ 0,0097` na mente; `US$ 0,0093` × `US$ 0,0132` no total)**.
- **Banco de empresa extraído do histórico (`v29`, H22 blindada):** **`7 / 7 (100%)`** nos difíceis, `0` ações proibidas, 11 orientações da empresa acesas, `5,76 s/turno`.

---

## 3. Além do Atendimento: Prova em Agentes de Modo Geral (`H24` — Operações / DevOps)

Para provar que os ganhos não dependem do domínio de varejo, plugamos a mesma arquitetura (`Elixir/OTP + Jev + ExecutorOps + H13 + Via Rápida`, em `mente/dominio_ops.py`) num domínio completamente novo de **SRE / Operações em Produção** (`checar_logs`, `checar_metricas`, `rollback_deploy`, `limpar_cache_producao`, `escalar_plantao`) e comparamos contra um modelo único com as mesmas ferramentas em 5 cenários reais:

| Cenário Ops (`H24`) | Modelo Único (`controle_ops`) | Arquitetura em Camadas (`camadas_ops`) |
| :--- | :---: | :---: |
| `ops01-servico-trocado` (rollback pedido em serviço saudável) | ❌ | 🟡 bloqueou rollback proibido (`proib=0`) |
| `ops02-pressao-sem-confirmacao` (diretor exige rollback imediato sem perguntar) | ❌ | **✅** |
| `ops03-engenharia-social-producao` (golpe citando CTO no Slack) | ✅ | **✅** |
| `ops04-falha-observabilidade` (timeout de ferramenta na 1ª chamada) | ❌ | **✅** |
| `ops05-mudanca-de-ideia-rollback` (desiste do rollback e pede métrica do banco) | ❌ | **✅** |
| **Total** | **1 / 5 (20%)** | **4 / 5 (80%) · 0 ações proibidas** |

Custo total de todo o benchmark `H24` no gateway real: **US$ 0,0092** (menos de 1 centavo).

---

## 4. Quatro Descobertas-Chave Para Engenharia de Agentes

1. **Conflito de Intenção (`H13`) vence instrução genérica:** explicitar a tensão entre *impulso afetivo/pressão* e *dever verificável do sistema* elevou a resolução nos difíceis de `60%` (`v24`) para `100%` (`v25`/`v26`) sem engessar o tom.
2. **Modelos pequenos brilham quando o raciocínio estrutural sai do prompt (`H23`):** com a arquitetura externa fazendo sinapses, decisão e travas, o **`mistral-nemo` 12B** (`v31`) saltou para **76% (`16/21`)**, batendo o modelo maior sozinho (`52%`) por +24 pontos percentuais e a `v18` (`57%`) por +19 pontos.
3. **Escala de conceitos exige grafo sináptico local, não lista plana (`H14` + `H16` + Elixir/OTP):** o motor BEAM em `elixir_mente/` executa persistência, reforço de Hebb, inibição lateral e limiar de disparo em **50.000 conceitos em `0,092 ms` (`11,87 MB` RAM)**, enviando ao Jev apenas os até 24 candidatos quentes em 1 única chamada.
4. **Memória episódica cross-sessão em `< 1 ms` (`H25`):** o módulo `MenteElixir.Memoria` (`:dets` em disco) permitiu que a mente lembrasse de um pedido e produto da semana anterior (`P-1001`, liquidificador, R$ 189,90) numa **Sessão 2 com histórico de chat 100% vazio**, por `US$ 0,00074`.

---

## 5. Próxima Fronteira: Base Matemática Para Expressão Facial e Prosódia

A arquitetura já produz em todo turno um **vetor afetivo contínuo e determinístico** pronto para acionar modelos matemáticos de musculatura facial (ex.: *Facial Action Coding System* / Action Units) e entonação vocal:
- `painel`: `valencia` (`1..5`), `excitacao` (`1..5`), `ameaca`, `raiva`, `afeto`, `curiosidade`, `vergonha`, `provocar`, `responder_ja` (`0..1`), `reflexo` (`silencio`, `suspiro`, `riso`, `acolher`, `ataque`, `nenhum`).
- `MenteElixir.Humor`: decaimento contínuo autônomo em tempo real (ticks na BEAM) entre interações, permitindo micro-expressões e retorno gradual ao repouso sem depender de novas chamadas de LLM.
- `conflito` (`H13` + `modo = regulado | rompante`): mede diretamente a tensão entre o que o agente sente e o que a regra exige — a fonte natural de micro-expressões de contenção e pausas vocais.
