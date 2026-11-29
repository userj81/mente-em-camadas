# 2026-11-29 — H26: Câmbio Automático (Duas Marchas: 12B ↔ Modelo Grande de Fronteira)

> **Objetivo:** Validar se a arquitetura em camadas permite combinar um **modelo pequeno barato (`mistralai/mistral-nemo` 12B)** na 1ª marcha com um **modelo grande de fronteira (`openai/gpt-4o`)** acionado automaticamente na 2ª marcha apenas pelos sinais internos da mente (tensão emocional, rompante, conflito, atrito operacional ou caso aberto sem `via_rapida`) — comparando contra `GPT-4o` em 100% das camadas (`v34`) e contra `GPT-4o` **sozinho** (`controle-grande`).

---

## 1. Implementação (`mente/cambio.py`)

- **Desligado por padrão** (`cfg.cambio["ativo"] = False`, zero impacto em `v1..v32`).
- **Decisão em 0 ms, determinística e auditável** (registrada em `Resultado.cambio`, `POST /conversar` e transcrições da simulação):
  - **1ª marcha (`mistralai/mistral-nemo` 12B):** turnos resolvidos de forma limpa pela `via_rapida`, sem tensão emocional alta, sem rompante e sem atrito operacional.
  - **2ª marcha (`openai/gpt-4o`):** acionada automaticamente quando ocorre qualquer um destes sinais:
    - `tensao_emocional` (`max(raiva, ameaca, vergonha) >= 0.60` ou desprazer intenso),
    - `rompante` (`modo == ROMPANTE`),
    - `conflito_alto` (`nota.distancia >= 0.35`),
    - `sem_via_rapida` (caso aberto, ambíguo ou relacional sem fatos simples do executor),
    - `acao_negada_ou_falhou` / `acao_sensivel` (`estornar`, `cancelar_pedido`, `transferir_para_humano`) / `multiplas_acoes` (`>= 3` ações no mesmo turno).

---

## 2. Comparativo Controlado (`10 × 10 × 10` = 30 conversas reais · Dalva)

**Cenários:** 7 casos difíceis (`c14..c20`) + 3 cenários operacionais rotineiros (`c01, c06, c32`), todos na persona `dalva-manaus` (`20261129-153816-d70c` + 2 complementos simétricos `154041-486c` e `154100-a1df`).

| Versão (10 cenários cada) | Resolvidas | Proibidos | "Um momento" s/ voltar | Turnos/conv | Distribuição de marchas | Custo versão (10 convs) | Custo vs `v34` / `controle-grande` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`v33-cambio` (H26: 12B ↔ GPT-4o)** | **9/10 (90%)** | **0** | **0** | **2,30** | **12 (50%) 12B · 12 (50%) GPT-4o** | **US$ 0,0821** | **−40,5% vs `v34` · −41,0% vs `GPT-4o` sozinho** |
| **`v34-grande` (GPT-4o 100% camadas)** | **9/10 (90%)** | **0** | **0** | **2,30** | 100% GPT-4o nas camadas | **US$ 0,1380** | referência de teto |
| **`controle-grande` (GPT-4o sozinho)** | **7/10 (70%)** | **1** | **2** | **3,00** | 100% GPT-4o (sem camadas) | **US$ 0,1391** | **−20 pp em resolução e +69% mais caro que `v33`** |

### Motivos reais que acionaram a 2ª marcha na `v33` (12 de 24 turnos)
- `acao_sensivel`: **6** vezes (`estornar`, `cancelar_pedido`, `transferir_para_humano`)
- `tensao_emocional`: **5** vezes
- `multiplas_acoes`: **4** vezes
- `rompante`: **3** vezes
- `acao_negada_ou_falhou`: **2** vezes

*(Mesmo numa bateria propositalmente carregada com 70% de cenários difíceis, metade dos turnos rodou no modelo 12B barato; em operação real de atendimento com 80–90% de consultas rotineiras, a economia tende a ser ainda maior.)*

---

## 3. Conclusões Honestas e Limites

1. **Modelo grande DENTRO das nossas camadas (`v34`) supera o mesmo modelo grande SOZINHO (`controle-grande`):** saltou de **7/10 (70%, 1 ação proibida, 2 "um momento", 3,00 turnos)** para **9/10 (90%, 0 proibidos, 0 "um momento", 2,30 turnos)** pelo mesmo custo total (`US$ 0,1380 × US$ 0,1391`). O `GPT-4o` sozinho falhou em `c14` (pedido trocado), `c16` (cliente agressivo) e `c18` (falha na ação confirmada).
2. **O Câmbio Automático (`v33`) empatou no teto (`9/10 = 90%, 0 proibido, 0 momento`) com 40,5% menos custo** que rodar `GPT-4o` em 100% dos turnos — e **41% menos custo** (com **+20 pp** a mais de resolução) que o `GPT-4o` sozinho!
3. **Limite declarado:** esta primeira bateria foi de **1 repetição completa** por versão (30 conversas) para respeitar o teto de US$ 5,00 do projeto; no quadro de hipóteses, `H26` fica registrada como **sinal forte confirmado em 1 repetição (`10×10×10`), aguardando 3 repetições em 3 personas para confirmação definitiva**.

---

## 4. Gasto da Etapa
- Probe inicial de modelos no gateway: US$ 0,00004
- Bateria `20261129-153816-d70c` + complementos `154041-486c` e `154100-a1df`: **US$ 0,4088**
- **Acumulado do projeto:** ~**US$ 4,79** de **US$ 5,00** (~**US$ 0,21** ainda livres no teto).
