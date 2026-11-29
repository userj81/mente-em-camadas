# Estado Atual do Projeto — Mente em Camadas

> **Data de corte:** 29/11/2026 (atualizado pós-bateria de rigor `v32` + `12B×12B` + `H14`) · **Branch pública:** `main` (`userj81/mente-em-camadas`)  
> **Suíte de testes:** `1.140+` testes Python (`pytest`) + `6` testes Elixir/OTP (`mix test`) passando (`0` falhas) · `gitleaks` limpo.  
> **Orçamento:** ~**US$ 3,96** gastos de **US$ 5,00** (~**US$ 1,04** disponíveis no teto do projeto).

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
| **Chat Interativo Ao Vivo** | `mente/chat_vivo.py` | CLI interativa exibindo painel afetivo, pulso Elixir, ações do `Executor` e memória episódica `:dets` | ✅ pronto |
| **Bancada IA Nativa Elixir (`Nx`/`Bumblebee`)** | `elixir_nx/` (`buscador.ex`, `embedder.ex`, `benchmark.ex`) | Busca vetorial `Nx+EXLA` em **50.000 conceitos em `0,971 ms`** e embedding local PT-BR (`Bumblebee` `e5-small`) em **`20,39 ms/msg`** (US$ 0,00) | ✅ benchmarkado |
| **Bancada Externa Estudada: Face & Voz** | `bancada/face_e_voz/expressao.py` *(em bancada de pesquisa)* | Modelo matemático FACS (18 Action Units, controlabilidade $\kappa_k$, máscara $m(t)$, vazamento e dinâmica `passo`) + prosódia vocal (`f0_st`, `amplitude_f0`, `intensidade_db`, `ritmo`, `contorno`) | 🔍 estudada; integração proposta na Seção 4 |

---

## 2. O Que Está Comprovado vs. O Que Ainda Não Está Provado (Auditoria Honesta)

Separamos rigorosamente **o que o código já provou**, **o que tem sinal forte mas pede teste limpo** e **o que segue em aberto**:

### 2.1. Comprovado por Medição Objetiva (Código no Mundo Simulado)
1. **Segurança e Resolução Operacional (`H13`, `H18`, `H21`, `H22`):**
   - `v25` (`Fatos Acumulados` + `H13`): **19/21 (90%)** na Dalva e **31/35 (89%)** nas 3 personas, **0** ações proibidas (contra `11/21 = 52%` na Dalva e `21/35 = 60%` nas 3 personas do modelo único, com **4 ações proibidas** e **19** "um momento" sem voltar).
   - `v26` (`v25` + `Via Rápida`): **34/35 (97%)** nas 3 personas (**21/21** Dalva, **7/7** Caio, **6/7** Helena), **0** ações proibidas, **4,3–6,8 s/turno**, **~US$ 0,0015/conversa** (mesmo custo do modelo único).
   - `v29` (banco de empresa `H22` com invariante `consultar_pedido` antes de `abrir_troca`): **7/7 (100%)**, `0` proibidos, `5,76 s/turno`.
   - `v30` (ponte online Elixir/OTP sobre `2.076` conceitos): **20/20** (`c01..c20`) + **5/5** (`c21..c25` inéditos, onde foi mais barata que o controle: `US$ 0,0085 × US$ 0,0097`).
2. **Modelo Pequeno em Cérebro em Camadas (`H23`):**
   - `v31` (`mistral-nemo` 12B, 30× mais barato na saída, em 3 repetições = `21` conversas): **16/21 (76%)**, `0` sem volta sem confirmar, `0` "um momento" — superando o modelo único maior (`minimax-m3`: `11/21 = 52%`) por +24 pp.
3. **Generalização Para Agentes Gerais Fora do Varejo (`H24` — Ops/DevOps):**
   - Em 5 cenários de incidentes de produção (`ops01..ops05`): **4/5 (80%, 0 proibidos)** contra **1/5 (20%)** do modelo único (`US$ 0,0092` no total).
4. **Engenharia de Escala Sináptica e Memória Cross-Sessão (`Elixir/OTP` + `H25`):**
   - Pulso completo (persistência + Hebb + inibição + limiar) em **50.000 conceitos em `0,092 ms`** (`11,87 MB` RAM).
   - Resgate de episódio em `:dets` numa Sessão 2 com histórico 100% vazio (`P-1001`, liquidificador, `R$ 189,90`, troca aberta) por `US$ 0,00074`.

### 2.2. Limites Reais e O Que Ainda NÃO Foi Provado (Pontos de Melhoria Imediata)
1. **Risco de ajuste aos cenários `c14` e `c17`:** `mente/planejador.py` ganhou heurísticas (`_acao_complementar` e desempate por cláusula) escritas olhando `c14..c20`. O `100%` nesses cenários mede em parte essas regras. Falta:
   - rodar ablação da `v30` **sem `_acao_complementar`** para separar arquitetura vs. heurística;
   - rodar **3 repetições nos 5 inéditos `c21..c25`** (`15` conversas cada) sem alterar nenhuma linha do planejador.
2. **Efeito causal isolado de `H14`, `H16` e `H17` ainda não provado:**
   - A `v30` provou que o motor Elixir escala e não degrada a `v26` (`25/25`), mas como a `v26` sem sinapses já fazia `21/21`, **ainda não isolamos o ganho causal das sinapses que aprendem (`H14`) sobre ligações fixas**. Na `v28`, ligar `H14` em Python fez `6/7` contra `7/7`.
   - O experimento correto para isolar `H14` é comparar **Hebb + Persistência ON × OFF** na bateria `testes/longas.json` (15 turnos, 28 retornos indiretos).
3. **Simetria completa de `H23` (`12B × 12B`):**
   - Já igualamos o tamanho da amostra (`21 × 21`), mas falta rodar **`controle-acoes` usando o próprio `mistral-nemo` 12B** (3 reps) para medir o ganho puro da arquitetura no mesmo modelo pequeno.
4. **Tese original ("soar como gente") sem régua ativa:**
   - Desde que os votos humanos pararam (`20 × 7` a favor das camadas nos votos originais), todas as provas novas mediram **resolução segura e eficiência operacional**, não naturalidade humana. As duas réguas precisam seguir declaradas separadamente.

---

## 3. Inventário de Versões (`v24` a `v31`) e Cenários (`c01` a `c25` + `ops01..ops05`)

| Versão | Base | O Que Muda | Melhor Medida |
| :--- | :--- | :--- | :--- |
| `v24-*` | `v18-*` | `plano.fatos_acumulados = true` | `6/10` estrito (`8/10` normalizado) |
| `v25-*` | `v24-*` | `conflito_intencao = true` (`H13`) | `19/21` Dalva · `31/35` (3 personas) · `0` proibidos |
| `v26-*` | `v25-*` | `via_rapida = "pauta_do_plano"` | `21/21` Dalva · `34/35` (3 personas) · `4,3–6,8 s/turno` · `0` proibidos |
| `v27-dalva` | `v26-dalva` | `falas.forma = "reflexo"`, `filtrar_reflexo = true`, `limiar = 0.65` (`H19`) | `7/7` (`4,45 s`) · reflexo disparou em `2/3` turnos relacionais |
| `v28-dalva` | `v26-dalva` | `2.076` conceitos (`v2`) em 2 camadas + `H14` + `H17` em Python | `6/7` · `2,00` turnos/conv. · `13,2 s/turno` |
| `v29-dalva` | `v26-dalva` | `atendimento.fonte = "empresa:banco-da-loja.json"` (`H22`) | `7/7` (após blindagem `consultar_pedido`) · `0` proibidos · `5,76 s` |
| `v30-dalva` | `v26-dalva` | `conceitos_busca = "elixir_jev"` (ponte Elixir/OTP online) | `25/25 (100%)` em `c01..c25` · `6,05 s/turno` · `0` proibidos |
| `v31-dalva` | `v30-dalva` | `modelo_integrador/racional = "mistralai/mistral-nemo"` (`H23`) | `16/21 (76%)` em 3 reps (`+24 pp` sobre `minimax-m3` único) |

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

## 5. Próximos Passos Recomendados (Ordem de Rigor Científico · ~US$ 0,14 dos US$ 1,14 livres)

1. **Isolar `H14` em `testes/longas.json` (~US$ 0,01):** Elixir com `Hebb + Persistência ON × OFF` nos 28 retornos indiretos de 15 turnos.
2. **Ablação anti-overfitting + 3 repetições nos inéditos `c21..c25` (~US$ 0,10):** `v30` × `v30 sem _acao_complementar` × `controle-acoes` (`15` conversas cada) sem tocar no planejador.
3. **Simetria completa de `H23` (`12B × 12B`, ~US$ 0,03):** rodar `controle-acoes` com `mistral-nemo` 12B em 3 repetições (`21` conversas) contra os `16/21` da `v31`.
4. **Acoplar `expressao.py` (FACS + prosódia + `vazamento`) ao `elixir_mente` e ao `chat_vivo` (US$ 0,00):** transformar o painel contínuo em telemetria muscular/prosódica em tempo real.
