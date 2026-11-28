# 28/11/2026 · Calibrando os juízes de máquina contra o voto humano

Depois do [primeiro juiz humano](2026-11-28-primeiro-juiz-humano.md), cada juiz de máquina julgou de novo os 23 pares
que o idealizador votou, agora **nas duas ordens** (a fala 1 vira fala 2 e vice-versa). Se o veredito muda com a ordem,
conta como empate do juiz. Ferramenta: `python -m mente.calibrar`. Custo das três medições: cerca de US$ 0,04.

| Juiz | Modelo | Concorda com o humano | Veredito muda com a ordem |
| --- | --- | --- | --- |
| juiz-v1 | DeepSeek V4 Pro | 39% (9 de 23) | 6 pares |
| juiz-v2 | Llama 4 Maverick | 35% (8 de 23) | 5 pares |
| **juiz-v3** | DeepSeek V4 Pro, critério do idealizador | **65% (15 de 23)** | **0 pares** |
| juiz-v3-leve | Mistral Nemo, critério do idealizador | 61% (14 de 23) | 3 pares |

Os dois juízes originais ficaram abaixo de cara ou coroa, e em cerca de um quarto dos pares mudavam de ideia só porque
a ordem trocou.

O juiz-v3 usa o mesmo modelo do v1 e muda só o critério. O critério saiu dos votos: a pessoa preferiu, quase sempre, a fala
com vida (reação que se entrega, humor, atitude, lembrança pessoal, admitir que não sabe em vez de chutar) à fala
contida e arrumada. O prompt diz isso e diz para não premiar fala curta nem bem escrita.

## Cuidado: medido dentro da amostra

O critério do juiz-v3 foi escrito olhando para estes mesmos 23 votos. Os 65% dizem que o critério descreve bem esses
votos, não que o juiz acerta votos novos. A prova de verdade fica para os próximos votos (o lote 2 da página, com 10
pares da bateria 3). Se o juiz-v3 mantiver pelo menos 65% neles, vira o juiz principal; abaixo de 55%, volta para a
bancada. Até lá, as baterias rodam com os juízes v1 e v2 e o v3 junto, e o placar do v3 é lido à parte.
