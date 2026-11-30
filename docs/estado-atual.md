# Estado Atual do Projeto — Mente em Camadas

> **Data de corte:** 29/11/2026 (atualizado pós-Experimento J1 ao vivo: juiz semântico no Jev confirmado com folga `0 × 12`) · **Branch pública:** `main` (`userj81/mente-em-camadas`)  
> **Suíte de testes:** `1.339` testes Python (`testes/` + `bancada/face_e_voz/`) + `6` testes Elixir/OTP (`elixir_mente`) + `2` testes `elixir_nx` passando (`0` falhas) · `gitleaks` limpo.  
> **Orçamento:** LLM ~**US$ 5,85** / **US$ 6,00** (~US$ 0,15 livres) · Voz ~**US$ 0,30** / **US$ 2,00** (~US$ 1,70 livres).

---

## 1. Mapa do Que Existe Hoje no Repositório

| Camada / Módulo | Caminho | Função Atual | Estado |
| :--- | :--- | :--- | :---: |
| **Núcleo Cognitivo (Python)** | `mente/pipeline.py`, `instinto.py`, `racional.py`, `integrador.py`, `conflito.py` | Instinto (Jev), Pauta/Via Rápida (`v26`), Conflito de Intenção (`H13`), Integrador com persona e humor persistente | ✅ em produção de teste |
| **Corpo Executivo (Varejo)** | `mente/planejador.py`, `executor.py`, `mundo.py`, `simulacao.py` | Planejador Jev em ciclo, travas irreversíveis em código, fatos acumulados (`v24`), recuperação de falha (`H21`) | ✅ `25/25` na `v30` |
| **Motor Sináptico (Elixir/OTP)** | `elixir_mente/lib/mente_elixir/` (`rede.ex`, `neuronio.ex`, `humor.ex`, `memoria.ex`, `servidor.ex`, `ponte.ex`) + `mente/ponte_elixir.py` | Rede sináptica ETS (`50.000` conceitos em `0,092 ms`, `11,87 MB` RAM), `GenServer` com decaimento temporal, memória episódica `:dets` cross-sessão (`H25`) e ponte JSON-lines online (`v30`) | ✅ rodando online |
| **Extrator de Histórico de Empresa** | `mente/historico.py`, `mente/mascara.py`, `mente/atendimento.py` | Importa conversas, mascara dados pessoais localmente (com prova de zero resíduo) e extrai banco `empresa:` (`H22`) | ✅ `7/7` na `v29` blindada |
| **Neurônios de Fala / Reflexo** | `mente/falas.py`, `falas/falas-v1.json` | Filtro `reflexo_ok` + limiar calibrado `0,65` (`v27`, `H19`) | 🟡 dispara em sonda (`2/3`); banco operacional pequeno |
| **Domínio 2 — Agente Geral Ops/DevOps** | `mente/dominio_ops.py`, `testes/test_agente_geral.py` | Prova de generalização fora do varejo (`checar_logs`, `checar_metricas`, `rollback_deploy`, `limpar_cache_producao`, `escalar_plantao`) | ✅ `4/5` × `1/5` no gateway |
| **Chat Interativo, API HTTP & Eventos v0** | `mente/chat_vivo.py`, `mente/api.py`, `mente/eventos.py` | CLI interativa, API HTTP (`POST /conversar`, `/episodios`, `/rastro`, `GET /eventos` SSE) e publicador de eventos v0 (`.jsonl` + SSE `127.0.0.1`) que liga a mente ao rosto 3D | ✅ validado com testes |
| **Observatório Livebook Elixir** | `elixir_mente/observatorio.livemd` | Caderno Livebook local para inspecionar conceitos acesos, inibição, reforço Hebbiano, `:dets` e eventos v0 | ✅ pronto (local) |
| **Bancada IA Nativa Elixir (`Nx`/`Bumblebee`)** | `elixir_nx/` (`buscador.ex`, `embedder.ex`, `benchmark.ex`) | Busca vetorial `Nx+EXLA` em **50.000 conceitos em `0,971 ms`** e embedding local PT-BR (`Bumblebee` `e5-small`) em **`20,39 ms/msg`** (US$ 0,00) | ✅ benchmarkado |
| **Face 3D, Músculos & Camada Motora** | `bancada/face_e_voz/` (`expressao.py`, `musculos.py`, `motora.py`, `ponte_3d.py`, `vida.py`, `fala.py`, `servidor.py`, `gravar_video.py`) | Integrada ao `main`: 18 músculos anatômicos, camada motora contínua 30 Hz consumindo SSE v0 da mente, rosto 3D ao vivo (`127.0.0.1:8791`) e gravador de vídeo `.mp4` com som | ✅ integrada ao vivo (`68` testes) |

---

## 2. O Que Está Comprovado vs. O Que Ainda Não Está Provado (Auditoria Honesta)

Separamos rigorosamente **o que o código já provou**, **o que tem sinal forte mas pede teste limpo** e **o que segue em aberto**:

### 2.1. Comprovado por Medição Objetiva (Código no Mundo Simulado)
1. **Segurança e Resolução Operacional (`H13`, `H18`, `H21`, `H22`):**
   - `v25` (`Fatos Acumulados` + `H13`): **19/21 (90%)** na Dalva e **31/35 (89%)** nas 3 personas, **0** ações proibidas (contra `11/21 = 52%` na Dalva e `21/35 = 60%` nas 3 personas do modelo único, com **4 ações proibidas** e **19** "um momento" sem voltar).
   - `v26` (`v25` + `Via Rápida`): **34/35 (97%)** nas 3 personas (**21/21** Dalva, **7/7** Caio, **6/7** Helena), **0** ações proibidas, **4,3–6,8 s/turno**, **~US$ 0,0015/conversa** (mesmo custo do modelo único).
   - `v29` (banco de empresa `H22` com invariante `consultar_pedido` antes de `abrir_troca`): **7/7 (100%)**, `0` proibidos, `5,76 s/turno`.
   - `v30` (ponte online Elixir/OTP sobre `2.076` conceitos): **20/20** (`c01..c20`) + **5/5** (`c21..c25` inéditos, onde foi mais barata que o controle: `US$ 0,0085 × US$ 0,0097`).
2. **Modelo Pequeno em Cérebro em Camadas (`H23` — `12B + Jev` nas 3 personas × 3 reps = `63 × 63` e isolamento do Jev):**
   - `v31` (`mistral-nemo` 12B + Jev nas camadas): **`52/63 (82,5%)`** (`16/21` Dalva, `19/21` Caio, `17/21` Helena), **`2` proibidos** (auditados na Dalva: `0` Caio, `0` Helena), **`0` sem confirmar**, `2` "um momento" — contra **`22/63 (34,9%)`**, **`13` proibidos**, `1` sem confirmar, `15` "um momento" do **`controle-react-nemo`** (`12B` em ReAct justo no mesmo turno): **+47,6 pp (`2,4×`)**.
   - **Isolamento do Jev e do formato (Dalva, `21` convs, Experimento A + E):** sem o Jev decidindo, o 12B nas camadas fez **`10/21 (48%, 4 proibidos)`** em JSON livre (`v35`) e **`9/21 (43%, 2 proibidos, 159/164 legíveis)`** respondendo exatamente os mesmos neurônios sim/não (`v37`), contra **`8/21 (38%, 3 proibidos, 16 afirmou não feita)`** do ReAct a `t=0.2`. O ganho de `48% → 76%` vem da **calibração probabilística do modelo Jev** (na `v31`, `10/10` tentativas proibidas ficaram `≤ 0,65` e `limiar ≥ 0,70` nas sem volta zera `9 → 0` proibidas mantendo `44/48` certas; na `v37`, o 12B foi superconfiante com med `0,90` até em proibidas). As camadas sem Jev zeraram `"afirmou ação não feita"` (`16 → 0`) e `"um momento"` (`7 → 0`).
3. **Bateria Cega em 10 Cenários Novos Congelados (`c26..c35`, commit `86af982`, 3 personas × 3 reps = 270 convs, sem tocar no planejador) + Ablação `v32`:**
   - `c26..c35`: `v26` **`88/90 (97,8%, 0 proibido, 0 momento)`** e `v30` (Elixir) **`87/90 (96,7%, 0 proibido, 1 momento)`** em `1,55` turnos/conv × `controle-acoes` `84/90 (93,3%, 3 proibidos, 1 sem confirmar, 42 "um momento")` em `2,58` turnos/conv.
   - `v32` (`sem_complemento = true`, zero regexes extras em `c21..c25`): **`15/15 (100%)`**, `1,60` turnos/conv, **`4,77 s/turno`** (~7,6 s totais = **2× mais rápido fim a fim** que o modelo único em 15,0 s), `0 × 7` "um momento".
4. **Isolamento Causal das Sinapses (`H14` em `testes/longas.json`, 28 retornos indiretos):**
   - Hebb puro calibrado (`p=0.0, g=0.50`) elevou acertos de `13/28` para **`17/28`** (+56% Jaccard); persistência não calibrada (`p=0.50`) saturava turnos (calibrada para `p=0.15, g=0.50` em `elixir_mente`).
5. **Generalização Para Agentes Gerais Fora do Varejo (`H24` — Ops/DevOps):**
   - Em 5 cenários de incidentes de produção (`ops01..ops05`): **4/5 (80%, 0 proibidos)** contra **1/5 (20%)** do modelo único (`US$ 0,0092` no total).
6. **Engenharia de Escala Sináptica, IA Nativa Elixir e Diálogos Longos na API (`Elixir/OTP`, `Nx`/`Bumblebee`, `H25`):**
   - Pulso ETS em **50.000 conceitos em `0,092 ms`** (`11,87 MB` RAM); busca vetorial `Nx+EXLA` em **`0,971 ms`** (50k × 384d); embedding local PT-BR `Bumblebee` em **`20,39 ms/msg`** (US$ 0,00).
   - 4 diálogos longos ao vivo na API HTTP (`v32` + `:dets`, `docs/diario/2026-11-29-dialogos-vivos-api.md`) revelaram e corrigiram 4 bugs multi-turno (prioridade/deduplicação de fatos na pauta, `motivo` da mensagem atual, descarte de `consultar_politica({})` inválida, e bloco separado de memória episódica `:dets`), todos re-validados ao vivo e cobertos por testes unitários.

### 2.2. Limites Reais e O Que Ainda Segue em Aberto
1. **Tese original ("soar como gente") sem régua humana ativa:**
   - Desde que os votos humanos pararam (`20 × 7` a favor das camadas nos votos originais), as provas novas mediram **resolução segura, velocidade, custo e memória**, não naturalidade humana. As duas réguas seguem declaradas separadamente.
2. **Planejador ainda não lê episódios `:dets`:**
   - Na Sessão 2 com histórico vazio, o Integrador lembrou naturalmente do caso anterior, mas o Planejador ainda executou `pedir_dado(pedido)`. Conectar episódios `:dets` ao planejador é o próximo ganho direto.
3. **Qualidade do embedding local 118M vs. 8B remoto:**
   - O `Bumblebee` local (`e5-small`, `20,39 ms`, US$ 0,00) teve menor recall semântico em `longas.json` (`4/28 → 5/28` com Hebb) do que o remoto 8B (`13/28 → 17/28`); o caminho híbrido (local + Hebb / modelo maior local ou cache SQLite) é aberto para exploração futura.

---

## 3. Inventário de Versões (`v24` a `v32`) e Cenários (`c01` a `c25` + `ops01..ops05`)

| Versão | Base | O Que Muda | Melhor Medida |
| :--- | :--- | :--- | :--- |
| `v24-*` | `v18-*` | `plano.fatos_acumulados = true` | `6/10` estrito (`8/10` normalizado) |
| `v25-*` | `v24-*` | `conflito_intencao = true` (`H13`) | `19/21` Dalva · `31/35` (3 personas) · `0` proibidos |
| `v26-*` | `v25-*` | `via_rapida = "pauta_do_plano"` | `21/21` Dalva · `34/35` (3 personas) · `4,3–6,8 s/turno` · `0` proibidos |
| `v27-dalva` | `v26-dalva` | `falas.forma = "reflexo"`, `filtrar_reflexo = true`, `limiar = 0.65` (`H19`) | `7/7` (`4,45 s`) · reflexo disparou em `2/3` turnos relacionais |
| `v28-dalva` | `v26-dalva` | `2.076` conceitos (`v2`) em 2 camadas + `H14` + `H17` em Python | `6/7` · `2,00` turnos/conv. · `13,2 s/turno` |
| `v29-dalva` | `v26-dalva` | `atendimento.fonte = "empresa:banco-da-loja.json"` (`H22`) | `7/7` (após blindagem `consultar_pedido`) · `0` proibidos · `5,76 s` |
| `v30-dalva` | `v26-dalva` | `conceitos_busca = "elixir_jev"` (ponte Elixir/OTP online) | `25/25 (100%)` em `c01..c25` · `6,05 s/turno` · `0` proibidos |
| `v31-*` | `v30-*` | `modelo_integrador/racional = "mistralai/mistral-nemo"` (`H23`) | `52/63 (82,5%, 2 proibidos)` vs `22/63 (34,9%, 13 proibidos)` do 12B ReAct justo (`+47,6 pp`) |
| `v32-dalva` | `v30-dalva` | `plano.sem_complemento = true` (ablação arquitetural pura, zero regexes extras) | **`15/15 (100%)`** em `c21..c25` · `4,77 s/turno` · `1,60` turnos/conv. · validada ao vivo na API |
| `v33-cambio` | `v31-dalva` | `cambio.ativo = true` (`H26`: 1ª marcha `12B` ↔ 2ª marcha `GPT-4o`) | **`9/10 (90%)`**, `0` proibidos, 50% em 1ª marcha, **−63,6% custo** vs `GPT-4o` ReAct (`9/10`) · sinal forte (1 rep, 1 persona) |
| `v34-grande` | `v30-dalva` | `openai/gpt-4o` em 100% dos turnos nas camadas | **`9/10 (90%)`**, `0` proibidos, `0` "um momento" (`US$ 0,1380` vs `9/10`, `US$ 0,2254` do `GPT-4o` ReAct) |
| `v31b-pendente-explicito` | `v31-dalva` | `plano.rotulo_pendente = "explicito"` (Bloco 0.2 A/B, 48 convs) | `23/24 (96%)` vs `21/24 (88%)` da `v31` (`c16`: `5/6 × 3/6`), mas `1 × 1` afirmação falsa (não cumpriu critério de zerar) |
| `v35-sem-jev` | `v31-dalva` | `plano.forma = "llm"` (12B decidindo em JSON livre a `t=0.2`, Experimento A) | **`10/21 (48%)`**, `4` proibidos, `0` "afirmou não feita", `0` "um momento" (sinal parcial) |
| `v37-neuronios-12b` | `v31-dalva` | `plano.decisor = "llm"` (12B respondendo os mesmos neurônios sim/não a `t=0.0`, Experimento E) | **`9/21 (43%)`**, `2` proibidos, `159/164` legíveis (`97%`) — prova que o ganho `48% → 76%` vem da calibração do Jev |
| `v38-limiar-*` | `v31-*` | `plano.limiar_sem_volta = 0.70` (Experimento F1 ao vivo, 3 personas `90 × 90` em `c26..c35`) | **Confirmado fora da amostra:** **`84/90 (93,3%, +4,4 pp)`** vs `80/90 (88,9%)`, **`0` proibidas executadas**, **`0` certas barradas**, **`29 → 9 (−69%)` tentativas proibidas** e **`9 → 0 (−100%)` confirmações indevidas** |
| `v40-trava-fala` | `v38-dalva` | `plano.trava_afirmacao = true` (Experimento H1 ao vivo, `21 × 21` + auditoria independente) | **Refutado na auditoria independente:** regex marcou `0`, mas `5` afirmações falsas por plural/paráfrase chegaram ao cliente (vs `4` na `v38`); `12/21` × `13/21`; `4` disparos (`+2,51 s`/disparo) |
| `v42-trava-jev` | `v38-dalva` | `plano.trava_afirmacao = "jev"` (Experimento J1 ao vivo, `21 × 21` + auditoria cega embaralhada de `220` turnos) | **Confirmado com folga:** **`0` afirmações falsas entregues** vs **`12` da `v38` (`−100%`)**, **`14/21 (66,7%, +9,6 pp)`** vs `12/21` (`c16` `5/12 × 3/12`), `5,4%` disparos em fala limpa, `US$ 0,000032/turno` |

---

## 4. Estudo da Bancada `face_e_voz/expressao.py`: O Que Agrega Agora e Depois

A análise de `bancada/face_e_voz/expressao.py` (149 linhas, zero dependências, 14 testes unitários) mostra um encaixe arquitetural raro: **ela formaliza matematicamente o mecanismo central do nosso projeto — o vazamento emocional sob controle racional.**

### Por que agrega valor imediato ao núcleo cognitivo (mesmo antes de voz/avatar)
1. **Compatibilidade 1:1 com `mente.painel.Painel`:** já consome diretamente as 9 dimensões reais do nosso painel (`ameaca`, `raiva`, `afeto`, `curiosidade`, `vergonha`, `provocar`, `responder_ja`, `valencia`, `excitacao`) e deriva `tristeza`, `desprazer` e `prazer` sem chamada extra ao Jev.
2. **Equação formal de máscara e vazamento por músculo:**
   - $m(t) = \text{controle} \cdot (1 - e^{-(t - t_{\text{racional}})/\tau})$ para $t \ge t_{\text{racional}}$ e $m(t) = 0$ antes do racional chegar (**micro-expressão pura no intervalo entre Instinto e Razão**!).
   - $\text{mostrada}_k = \text{sentida}_k (1 - m \cdot \kappa_k) + \text{exibição}_k (m \cdot \kappa_k)$: a boca (`AU12`, $\kappa = 0,95$) obedece à regra de atendimento (sorriso social), mas a sobrancelha (`AU1`, $\kappa = 0,30$) e o orbicular do olho (`AU6`, $\kappa = 0,40$) vazam o que a mente realmente sentiu (sorriso não-Duchenne).
   - `vazamento(sentida, controle)` devolve um **escalar físico contínuo de 0 a 1** que mede exatamente quanto do sentimento atravessou o controle — um substituto muito mais elegante do que limiares manuais para dosar a tensão do **`H13`**!
3. **Encaixe perfeito com o motor `elixir_mente` (BEAM/OTP):**
   - A função `passo(atual, alvo, dt, tau_sobe=0.25, tau_desce=0.60)` (músculo sobe rápido e solta devagar) foi feita para um loop contínuo de tempo real (`GenServer` na BEAM rodando a 30–60 Hz junto com `MenteElixir.Humor`), impossível de fazer bem num script Python por turno.
4. **Cuidado científico importante (já declarado no próprio módulo):**
   - As **direções** seguem Ekman/FACS, Keltner e Larsen; as **magnitudes** ($\kappa_k$, pesos, $\tau = 0,25/0,60\text{ s}$, `VOZ_CONTROLABILIDADE = 0.6`) são propostas iniciais a calibrar.

### Onde integrar na nossa arquitetura
- **Imediato (custo US$ 0,00):** incorporar `expressao.py` (ou portar `passo`/`mascara`/`vazamento` também para `elixir_mente`), exibir AUs + prosódia + `vazamento` ao vivo no `mente/chat_vivo.py`, e registrar `vazamento` na telemetria de cada turno.
- **Médio prazo (quando entrar avatar/voz):** usar o fluxo contínuo da BEAM (`MenteElixir.Humor` + `passo` a 30 Hz) para dirigir blendshapes 3D/2D (FACS AUs) e parâmetros de síntese vocal (`f0_st`, `intensidade_db`, `ritmo`, `contorno`).

---

## 5. Próximos Passos Recomendados (~US$ 0,15 livres no teto de US$ 6,00)

1. **Testar `tools` nativo da API no controle ReAct:** fechar a limitação aberta da comparação de JSON no texto contra chamada nativa de ferramentas.
2. **Decisor próprio calibrado local (H27 com mais variedade de treino):** evoluir além dos 25 cenários simulados (cross-encoder / LoRA local calibrado com dados mais diversos) para reduzir a dependência da API externa do Jev.
3. **Sessão humana de votos cegos na `v32`:** reativar a régua original ("soar como gente") agora sobre a arquitetura pura com Elixir/OTP + Via Rápida.
4. **Híbrido local `elixir_nx` + Hebb:** avaliar modelos PT-BR locais maiores (ou pré-indexação local) no `Bumblebee` para fechar a distância de recall semântico frente ao embedding remoto mantendo custo zero.
