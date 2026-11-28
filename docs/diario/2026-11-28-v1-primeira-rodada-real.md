# 28/11/2026 · V1: primeira rodada real

A V1 rodou pela primeira vez com modelos de verdade: o Jev no instinto e no detector de conflito, e o MiniMax M3 no
racional e no integrador. O resultado completo, com as 10 falas, os painéis e os critérios, está em
[`docs/resultados/2026-11-28-v1-primeira-rodada-real.md`](../resultados/2026-11-28-v1-primeira-rodada-real.md).

## Números

| Item | Valor |
| --- | --- |
| Custo de 1 frase | US$ 0,000589 |
| Custo das 10 frases | US$ 0,004916 |
| Latência do instinto (Jev) | 0,74 s |
| Latência do racional | 2,7 s |
| Latência do detector de conflito (Jev) | 0,73 s |
| Latência do integrador | 1,3 s |

O instinto chega quase 2 s antes do racional. A diferença de tempo que o princípio 2 pede existe na prática.

## Critérios de pronto

| Critério | Resultado |
| --- | --- |
| Painéis claramente diferentes entre as 10 frases | ❌ Falhou: 4 pares ficaram parecidos demais (distância mínima 0,038; o limite é 0,1) |
| Ao menos uma discordância resolvida de forma visível | ✅ Passou: frases 6 e 8 |
| Mudar θ muda a frequência de rompantes | ✅ Passou: θ 0,3 / 0,5 / 0,7 / 0,9 → 2 / 2 / 1 / 0 rompantes |

A falha do primeiro critério era esperada pelo estudo: perguntas de sim ou não em lote fazem o Jev inflar o "sim", e o
painel fica parecido entre frases diferentes. O painel com emoção dominante e escalas contínuas já está na fila de testes
como variante.

## O que se viu nas falas

- **O melhor momento:** "Você é um inútil, mas me diz: qual a capital da Austrália?" virou `[bufa] Tá, tá... Canberra.
  Pronto, falei. [...] Satisfeito agora, ou quer me xingar mais?`. O fato ficou certo, o tom veio do instinto e a fala
  soa como gente.
- **O maior problema:** o racional responde como assistente genérico. Diante de uma ameaça pessoal, ele manda ligar para
  o 190 e o CVV. O integrador ajusta o tom, mas não consegue tirar a voz de atendimento. Falta um personagem.
- **Falas longas demais** para uma conversa.
- **Um defeito de modelo:** na frase 9, o integrador soltou duas letras em chinês no meio do português.
- Com θ = 0,75, nenhum rompante aconteceu. A urgência máxima medida foi 0,72.

## O que vira teste A/B

- Personagem: sem ficha, ficha só no integrador e ficha no racional e no integrador.
- Modelo do integrador: MiniMax M3 contra outro modelo barato, com checagem automática de letras de outro alfabeto.
- Comprimento: livre contra proporcional à excitação.
- Painel: 7 sim ou não contra emoção dominante com escalas contínuas.

Todas as variantes serão medidas contra o mesmo controle: um único modelo com persona e emoção só por prompt.
