# Voz do Mac: o que ela obedece

29/11/2026 · bancada face e voz · medição 1 · sem custo e sem rede

Pergunta: a voz do sistema (comando `say` do macOS) consegue entonar o que o modelo calcula? Medido gerando a mesma frase
com cada comando e analisando o áudio (tom pela autocorrelação, duração da fala, volume médio).

## A conclusão primeiro

- **Obedece:** tom, ritmo para acelerar, e troca de tom e de ritmo no meio da frase.
- **Não obedece:** o comando de variação da melodia (`pmod`) e o de volume (`volm`) não mudaram o arquivo em nenhuma voz.
- **Contorno:** como a troca no meio da frase funciona, a melodia é desenhada mudando o tom palavra por palavra, e o
  volume é aplicado depois como ganho no arquivo ([`voz_mac.py`](voz_mac.py)).
- **Voz escolhida: Luciana.** Foi a única das testadas em que a melodia por palavra não alterou a duração da fala.

## As 9 vozes em português instaladas

| Voz | Tom de base | Sobe com o comando | Desce com o comando | Variação natural |
| --- | --- | --- | --- | --- |
| Luciana | 187 Hz | sim | sim | 3,4 st |
| Shelley | 204 Hz | sim | sim | 5,2 st |
| Flo | 276 Hz | pouco | sim, de forma brusca | 6,6 st |
| Sandy | 324 Hz | quase nada | sim, de forma brusca | 6,0 st |
| Eddy | 135 Hz | sim | sim | 5,5 st |
| Grandma | 130 Hz | sim | sim | 4,9 st |
| Reed | 118 Hz | sim | sim | 4,8 st |
| Grandpa | 109 Hz | sim | sim | 6,1 st |
| Rocko | 96 Hz | sim | sim | 6,4 st |

Nas vozes agudas (Flo, Sandy) a medida da descida pode estar inflada por erro de oitava do medidor.

Detalhe em três vozes:

| Comando | Luciana | Eddy | Flo |
| --- | --- | --- | --- |
| Tom +2 / +4 / +8 | +1,4 / +2,7 / +5,6 st | +1,2 / +2,9 / +6,6 st | 0,0 / +0,7 / +2,8 st |
| Tom −2 / −4 / −8 | −2,6 / −5,3 / −10,6 st | −4,2 / −7,4 / −11,5 st | −8,7 / −15,1 / −23,2 st |
| Ritmo 110 / 150 / 200 / 260 / 320 | 6,5 / 6,5 / 5,3 / 4,4 / 3,5 s | 7,3 / 6,3 / 5,1 / 4,1 / 3,2 s | 7,4 / 6,3 / 5,1 / 4,1 / 3,2 s |
| Variação (`pmod` 1 a 127) | sem efeito | sem efeito | sem efeito |
| Volume (`volm` 0,2 a 1,0) | sem efeito | sem efeito | sem efeito |
| Melodia por palavra, ±4 | variação 3,4 → 7,6 st, mesma duração | 5,5 → 10,3 st, fala 2,2 s mais longa | não testada |

A Luciana responde ao tom de forma quase linear (0,7 st por unidade para cima, 1,3 para baixo), mas não desacelera abaixo
de 150 palavras por minuto.

## Laço fechado: pedido × medido

A prosódia sai do painel (`expressao.py`), vira comandos (`voz_mac.py`), o áudio é gerado e medido. Voz Luciana.

| Estado | Tom pedido | Tom medido | Variação pedida | Medida | Ritmo pedido | Medido | Volume pedido | Medido |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Raiva | +2,7 st | +3,0 | × 1,78 | × 1,26 | × 1,38 | × 1,29 | +6,3 dB | +4,6 |
| Medo | +3,6 st | +3,4 | × 0,83 | × 0,97 | × 1,20 | × 1,12 | +1,9 dB | +1,9 |
| Afeto | +1,4 st | +1,4 | × 1,18 | × 1,06 | × 1,08 | × 1,04 | +1,5 dB | +1,5 |
| Tristeza | −3,6 st | −4,0 | × 0,43 | × 1,02 | × 0,69 | × 0,91 | −6,4 dB | −6,5 |

- **Tom:** erro de até 0,4 semitom.
- **Ritmo:** acelera perto do pedido; para desacelerar, entrega × 0,91 no lugar de × 0,69.
- **Variação da melodia:** alarga menos que o pedido e não estreita. A fala triste e a fala com medo saem com a melodia
  normal da voz.
- **Volume:** certo, salvo quando o ganho bate no teto do arquivo (raiva).

## Limites

- A voz é sintética e soa como tal; o que se prova aqui é que a razão calculada chega ao som.
- Uma frase, uma medição por condição.
- Timbre (tensão, sopro, sorriso audível) não é controlável nesta voz.
- Fala lenta e melodia estreita, que são a marca da tristeza, ficam fora do alcance: é o principal motivo para testar
  outro motor de voz depois.
