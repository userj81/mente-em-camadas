# 28/11/2026 · Bateria das sinapses: memória por sentido e neurônios

Catálogo de situações, três personas, uma repetição, sem juiz de máquina: 414 turnos, nenhum erro nas versões finais,
US$ 0,46. [Caderno](../resultados/2026-11-28-bateria-sinapses-caderno.md).

| Versão | O que tem | Memória certa acesa¹ | Algum turno com memória | Palavras por fala | Tempo por turno² |
| --- | --- | --- | --- | --- | --- |
| v5 | memória por palavra | **35%** | 31% | 25 | 4,1 s |
| v6m | memória por sentido, o Jev escolhe | **81%** | 70% | 25 | 4,8 s |
| v8 | v6m + 500 neurônios do Jev | **82%** | 72% | 24 | 7,6 s |

¹ Em 68 turnos anotados com a memória que deveria acender (anotação feita junto com a bateria, sem segunda pessoa).
² Soma das medianas de racional (que inclui a espera pelo instinto), conflito e integrador, com 8 conversas em paralelo.

Na v8 acendem em média 24 neurônios por turno e quase 4 abas ficam em foco.

- **A memória por sentido mais que dobra o acerto** de memória.
- Os neurônios não mudam o acerto de memória e custam quase o dobro do tempo. Se valem a pena, é pela fala: **lote 5**
  (10 pares v8 × v5, sorteados entre os de falas diferentes).

## Observação sobre a ordem

Uma primeira tentativa parou nas versões que usavam o modelo de embeddings gratuito, recusado pela política de dados da
conta. A rodada foi retomada com outro modelo e com a v8 no lugar da v6 por vetor
([comparação](2026-11-28-neuronio-jev-contra-vetor.md)).
