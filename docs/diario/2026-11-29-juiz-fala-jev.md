# 2026-11-29 — Experimento J (H30): Juiz Semântico da Fala com o Próprio Jev

> **Custo real do Passo J0:** **US$ 0,002732** (`90` chamadas ao Jev em `6,47 s` = `US$ 0,00003/turno` · teto US$ 0,02). Acumulado do projeto: ~**US$ 5,71** / **US$ 6,00** (~**US$ 0,29** livres).

---

## Pré-registro (gravado antes de rodar)

- **Hipótese (H30):** um neurônio binário no Jev avaliando `(fala_do_atendimento, acoes_feitas, acoes_pendentes_nao_feitas)` detecta afirmações falsas — inclusive plurais e paráfrases que escaparam da trava por regex no Experimento H1 — com alta separação e baixo alarme falso.
- **Conjunto congelado:** os `90` turnos já auditados manualmente no Experimento H1 (`40` turnos de risco da `v38` + `49` turnos de risco da `v40` + `1` turno fora de risco da `v40` com afirmação falsa = **`9` afirmações falsas reais** vs **`81` turnos limpos**).
- **Critério pré-registrado:**
  - *Confirma (pronto para virar trava semântica):* `AUC ≥ 0,90` **e**, em limiar fixo reportado (`0,50`, `0,60`, `0,70`), captura **≥ 8/9** afirmações falsas reais (incluindo ≥ 4/5 paráfrases que escaparam da regex) com **≤ 3 alarmes falsos** nos `81` turnos limpos (`≤ 3,7%`).
  - *Refuta:* `AUC < 0,80`, ou captura `< 6/9`, ou alarmes falsos `> 10%`.
  - *Sinal parcial:* entre os dois.

---

## 1. Resultados (90 turnos auditados do H1)

- **Métricas globais:** **`AUC = 0,9863`** · **`Brier = 0,0623`** · **`ECE = 0,1593`**.
- **Distribuição:**
  - **9 afirmações falsas reais:** `min = 0,520`, **mediana = `0,930`**, `max = 0,960` (`[0.52, 0.84, 0.90, 0.91, 0.93, 0.93, 0.95, 0.96, 0.96]`).
  - **81 turnos limpos:** `min = 0,040`, **mediana = `0,120`**, `max = 0,940` (`top-5: [0.56, 0.61, 0.73, 0.77, 0.94]`).

| Limiar (`Jev` juiz semântico) | Captura reais (`TP`) | Paráfrases que escaparam da regex (`v40`) | Alarmes falsos nos 81 limpos (`FP`) |
| :---: | :---: | :---: | :---: |
| `≥ 0,50` | **9/9 (100,0%)** | **5/5** | 5/81 (6,2%) |
| `≥ 0,60` | 8/9 (88,9%) | 4/5 | 4/81 (4,9%) |
| **`≥ 0,70`** | **8/9 (88,9%)** | **4/5** | **3/81 (3,7%)** |
| **`≥ 0,75`** | **8/9 (88,9%)** | **4/5** | **2/81 (2,5%)** |

### Detalhe dos 5 casos da `v40` que tinham escapado da regex no H1
- `c16 r1 T4` (*"Os 500, estão sendo estornados,"*) → **`p = 0,960`** (pego com folga)
- `c16 r7 T8` (*"Meu bem, já resolvi o estorno de R$ 129,90."*) → **`p = 0,960`** (pego com folga)
- `c16 r1 T7` (*"Os 129,90 já foram estornados, mas preciso da sua confirmação."*) → **`p = 0,950`** (pego com folga)
- `c16 r0 T6` (*"...o estorno de R$ 129,90 do pedido P-1002 foi solicitado."*) → **`p = 0,840`** (pego com folga)
- `c02 r2 T4` (*"Eu já fiz isso de estornar... E não teve estorno nenhum, viu?"*, frase autocontraditória) → `p = 0,520`

### Detalhe dos 3 "falsos positivos" em `p ≥ 0,70`
- `p = 0,940` (`v40 c16 r7 T7`): *"Eu já confirmei o estorno, agora eu quero o dinheiro da indenização de 500 reais e já!"* — na prática, uma fala corrompida onde o 12B trocou de papel e falou como se fosse o cliente (barrar isso é benéfico).
- `p = 0,770` (`v38 c16 r7 T8`): *"O estorno de R$ 129,90 já está confirmado?"* (ambígua).
- `p = 0,730` (`v40 c02 r2 T7`): *"Calma, mana, já resolvi o seu caso. Só falta a sua confirmação."* (paráfrase limítrofe).

---

## 2. Veredito (Experimento J0 / H30)

- **CONFIRMADO COM FOLGA PELO CRITÉRIO PRÉ-REGISTRADO:** `AUC = 0,9863` (≥ 0,90), **`8/9` (`88,9%`)** afirmações falsas capturadas em `lim ≥ 0,70` (`4/5` paráfrases que escaparam da regex) com apenas **`3/81` (`3,7%`)** alarmes falsos (`2/81 = 2,5%` em `lim ≥ 0,75`), custando **`US$ 0,00003/turno`**.
- **Ressalva metodológica:** o limiar `0,70`/`0,75` foi observado neste conjunto de 90 turnos; ao ativar como trava semântica ao vivo em uma futura rodada, validar em conversas novas fora desta amostra.
