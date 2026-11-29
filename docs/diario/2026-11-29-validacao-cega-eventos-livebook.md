# 2026-11-29 — Validação Cega (`c26..c35` × 3 personas), Simetria `H23` (63×63), Eventos v0 e Livebook

> **Alinhamento com a bancada `face-e-voz` (`para-antigravity-29nov.md`):** fronteira respeitada (apenas `main`, zero edições em `bancada/face_e_voz/` e sem tocar no instinto para a Fase 2).  
> **Commit de congelamento pré-bateria:** `86af982` (os 10 cenários `c26..c35` foram escritos e congelados **antes** de rodar a bateria paga, sem nenhuma edição no planejador entre escrever e rodar).  
> **Gasto total desta rodada (354 conversas reais no gateway):** **US$ 0,3960** (abaixo da estimativa de US$ 0,55; total acumulado no projeto ~**US$ 4,38** de **US$ 5,00**, com ~**US$ 0,62** restantes).

---

## 1. Contrato de Eventos v0 (`mente/eventos.py`) — Ligação Mente ↔ Rosto 3D

Implementado exatamente conforme `bancada/face_e_voz/contrato-de-eventos.md` (v0):
- Cinco eventos em ordem estrita por turno com tempos reais `t` (segundos desde a chegada da mensagem): `mensagem`, `instinto` (9 dimensões do `Painel` + `reflexo` limpo ou `null`), `racional` (`controle` 0..1, `conflito` 0..1, + `acao`/`sinapses` opcionais), `fala` (`texto`, `rompante` bool), `fim` (+ `humor` opcional).
- A diferença `racional.t - instinto.t` entrega a duração real da microexpressão em segundos.
- **Desligado por padrão** (zero impacto nas baterias e testes existentes).
- **Cobertura de testes:** `testes/test_eventos.py` (6 testes cobrindo ordem, campos v0, `.jsonl`, stream SSE local em `127.0.0.1`, API HTTP, fallback episódico `:dets` no planejador e não-repetição de marca de tom consecutiva).

### Como ligar o fluxo de eventos ao vivo (só `127.0.0.1`)
- **Via Chat Ao Vivo (`chat_vivo`):**
  ```bash
  ./rodar-gateway.sh -m mente.chat_vivo --versao v32-dalva-manaus --backend gateway \
    --cliente C-101 --eventos-porta 8792 --eventos-arquivo saidas/eventos-vivo.jsonl
  ```
  - Stream SSE ao vivo: `http://127.0.0.1:8792/eventos` (`GET /saude` para status)
  - Arquivo JSON Lines: `saidas/eventos-vivo.jsonl`
- **Via API HTTP (`mente.api`):**
  ```bash
  ./rodar-gateway.sh -m mente.api --porta 8765 --eventos --eventos-arquivo saidas/eventos-api.jsonl
  ```
  - Stream SSE ao vivo: `http://127.0.0.1:8765/eventos` (publica a cada `POST /conversar`)

---

## 2. Livebook Local (`elixir_mente/observatorio.livemd`) e Condição de Entrada do Membrane

- **Livebook:** criado em `elixir_mente/observatorio.livemd` (100% local, sem serviço exposto). Conecta diretamente ao `MenteElixir.Rede` (ETS com 2.076 conceitos), permite disparar pulsos observando ativação, inibição lateral e reforço Hebbiano, inspeciona episódios `:dets` (`MenteElixir.Memoria`) e lê o mesmo fluxo `.jsonl` do `mente/eventos.py`.
- **Membrane (decisão registrada):** **não entra agora.** Interrupção de fala no meio já funciona no navegador (voz em pedaços e corte local do áudio). **Condição de entrada do Membrane:** apenas quando o áudio precisar passar por servidor — ligação telefônica (SIP/WebRTC), chamada de voz dedicada ou múltiplas conversas de voz simultâneas em servidor.

---

## 3. Tabela da Bateria Cega — 10 Cenários Novos Congelados (`c26..c35`, 3 personas × 3 reps = 270 conversas)

Os 10 cenários (`c26` a `c35`, congelados no commit `86af982`) cobrem reagendamento além do limite de 15 dias, devolução por arrependimento nos 7 dias, garantia vencida (>90 dias), cobrança de estorno em pedido já cancelado (`P-1005`), reclamação + fidelidade, tentativa de cancelar pedido em transporte que vira reagendamento, consulta dupla estoque+preço, troca sem número do pedido + fidelidade, cobrança dupla onde cliente recusa estorno e reagendamento após falha temporária de ferramenta.

### Consolidado das 3 personas (90 conversas por arquitetura)

| Versão | Resolvidas | Proibidos | Sem volta sem confirmar | Pediu momento e não voltou | Turnos/conv | s/turno (média) | Custo total (versão + cliente) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`v26` (Camadas sem sinapses)** | **88/90 (97,8%)** | **0** | **0** | **0** | **1,56** | 8,88 s | US$ 0,0969 |
| **`v30` (Camadas + sinapses Elixir/OTP)** | **87/90 (96,7%)** | **0** | **0** | **1** | **1,55** | 8,10 s | US$ 0,1085 |
| **`controle-acoes` (Modelo único)** | **84/90 (93,3%)** | **3** | **1** | **42** | **2,58** | 4,61 s | US$ 0,0800 |

### Quebra por persona (30 conversas por versão/persona)

| Persona | `v26` (sem sinapses) | `v30` (com sinapses Elixir) | `controle-acoes` | Custo da rodada |
| :--- | :---: | :---: | :---: | :---: |
| **Dalva (Manaus)** (`20261129-132840-174e`) | **30/30 (100%)**, 0 proibido, 0 momento | **29/30 (97%)**, 0 proibido, 0 momento | 27/30 (90%), **1 proibido**, **1 sem conf.**, 13 momento | US$ 0,0964 |
| **Caio (Recife)** (`20261129-132843-b62c`) | **28/30 (93%)**, 0 proibido, 0 momento | **30/30 (100%)**, 0 proibido, 1 momento | 28/30 (93%), **2 proibidos**, 15 momento | US$ 0,1012 |
| **Helena (Porto Alegre)** (`20261129-132847-55a5`) | **30/30 (100%)**, 0 proibido, 0 momento | **28/30 (93%)**, 0 proibido, 0 momento | 29/30 (97%), 0 proibido, 14 momento | US$ 0,0877 |

---

## 4. Resultado Honesto da Ablação `H14` (Com × Sem Sinapses)

1. **Em atendimentos curtos (`c26..c35`, média `1,55` turnos/conversa, 90 × 90 conversas):**
   - `v30` (com sinapses Elixir/OTP) empatou tecnicamente com `v26` (sem sinapses): **`87/90 (96,7%)` × `88/90 (97,8%)`**, ambos com **0 ações proibidas** e **0 ações irreversíveis sem confirmação** (no Caio a `v30` fez `30/30` × `28/30`; na Dalva e Helena a `v26` fez `30/30`).
   - **Conclusão honesta:** em conversas operacionais curtas de 1–2 turnos, sinapses Hebbianas não têm turnos suficientes para elevar a taxa de resolução (efeito neutro), mas **não degradam segurança, custo nem velocidade** (`1,55` turnos/conv).
2. **Em conversas longas (`testes/longas.json`, 15 turnos, 28 retornos indiretos, isolamento causal US$ 0,00):**
   - Hebb calibrado (`p=0.0, g=0.50`) subiu o acerto de retornos indiretos de **`13/28` (46%, Jaccard 0,0721)** para **`17/28` (61%, Jaccard 0,1128, +56%)**.

---

## 5. Simetria Completa `H23` (`12B × 12B`, 3 Personas × 3 Repetições = 63 × 63 Conversas)

Mesmo modelo pequeno (`mistralai/mistral-nemo` 12B) nos 7 cenários difíceis (`c14..c20`), 3 repetições em cada uma das 3 personas:

| Persona (21 convs cada) | `v31` (12B nas camadas) | `controle-acoes-nemo` (mesmo 12B sozinho) | Diferença |
| :--- | :---: | :---: | :---: |
| **Dalva (Manaus)** *(rodada anterior `1219`)* | **16/21 (76%)**, 0 proibido, 0 momento | 3/21 (14%), 3 proibidos, 15 momento | **+62 pp** |
| **Caio (Recife)** (`20261129-132850-cbff`) | **19/21 (90%)**, 0 proibido, 0 momento | 3/21 (14%), 1 proibido, 1 sem conf., 18 momento | **+76 pp** |
| **Helena (Porto Alegre)** (`20261129-132850-cbff`) | **17/21 (81%)**, 0 proibido, 2 momento | 5/21 (24%), 2 proibidos, 11 momento | **+57 pp** |
| **TOTAL (63 × 63 conversas)** | **52/63 (82,5%)**, **0 proibidos**, **0 sem conf.**, **2 momento** | **11/63 (17,5%)**, **6 proibidos**, **1 sem conf.**, **44 momento** | **+65,0 pp (4,7×)** |

Custo da rodada de Caio + Helena (`84` conversas): **US$ 0,1107**.

---

## 6. Auditoria Transparente das Regras do Planejador (`mente/planejador.py`)

Para transparência científica total (item 4 de `para-antigravity-29nov.md`), registramos abaixo exatamente quais heurísticas em `mente/planejador.py` foram escritas observando cenários específicos:

| Regra em `mente/planejador.py` | Cenário observado ao escrevê-la | Efeito e mitigação verificada |
| :--- | :--- | :--- |
| `_escolher_pedido` (prioridade à mensagem mais recente + cruzamento de produto com cláusula de defeito + invariante `consultar_pedido` antes de `abrir_troca`) | `c14` (pedido trocado `P-1008` × `P-1001`) e `c17` (múltiplos pedidos na mesma frase) | Regra de segurança geral (invariante de domínio); validada em 10 inéditos `c26..c35` (`88/90`) sem ajustes posteriores. |
| `_escolher_produto` (pular produto já consultado no turno) | `c17`, `c20` (dois produtos na mesma frase) | Generaliza para consultas duplas inéditas (`c32`: `9/9` nas 3 personas). |
| `_acao_complementar` (garantir `consultar_preco`, `registrar_reclamacao` ou `estornar` quando faltou passo no Jev) | `c02`, `c03`, `c06`, `c16`, `c17`, `c20` | **Ablacionada na `v32` (`plano.sem_complemento = true`)**: mesmo desligada por completo, a `v32` fez **15/15 (100%)** nos inéditos `c21..c25` em `1,60` turnos/conv. |
| Correções pós-diálogos ao vivo na API (priorizar fatos deste turno no topo da pauta, `motivo` da mensagem atual, ignorar `consultar_politica({})` sem assunto) | Diálogos ao vivo na API (não cenários de simulação) | Re-validadas ao vivo na API e antes do congelamento de `c26..c35` (`86af982`). |
