# Vida: da pose ao comportamento

Retorno do idealizador sobre a primeira página do rosto (29/11/2026): a voz ficou boa, a face ficou robotizada. Duas
causas: a cabeça de exemplo (sem pele, cabelo e rugas) e a animação, que subia uma expressão e a segurava parada,
igual dos dois lados, sem olhar e sem ligação com a fala. Este documento trata da segunda; o código é
[`vida.py`](vida.py).

## As sete camadas

Todas saem do mesmo painel do instinto e do áudio da fala. Nada é sorteado solto: a semente fixa repete o movimento.

| Camada | Regra | De onde vem a direção |
| --- | --- | --- |
| Assimetria | um lado 5% a 13% mais forte; na provocação o sorriso fica quase só de um lado | expressão espontânea é levemente assimétrica; sorriso torto como marca de ironia |
| Respiração | a emoção cai a 74% ao longo da fala e reacende com o volume | expressão sustentada no pico por segundos é o que mais denuncia face sintética |
| Batidas | em cada sílaba forte a cabeça acena (2,6°) e a sobrancelha sobe; com raiva ou desprazer ela franze | movimento de cabeça e sobrancelha acompanha a ênfase prosódica |
| Boca com força | abertura = forma do som × (0,5 + 0,75 × volume) | fala alta abre mais a mandíbula |
| Olhar | desvia para pensar e volta para falar; raiva encara; vergonha e tristeza olham para baixo; susto dispara para o lado | aversão do olhar ao planejar a fala; olhar baixo em vergonha e tristeza |
| Piscar | 14 a 28 por minuto conforme a excitação, metade disso com medo, puxado para pausas e trocas de olhar | piscadas se agrupam em pausas da fala e em mudanças de olhar |
| Micro-movimento | três senos lentos em sobrancelha e cabeça, amplitude maior com excitação | cabeça humana nunca fica parada |

As direções são conhecidas da literatura de comunicação não verbal, citadas aqui de memória e sem conferência de
fonte. **As magnitudes são propostas da bancada**, não medidas.

## Hipóteses

- **F10.** Com as sete camadas, quem assiste julga a face mais natural do que sem elas, com o mesmo áudio. Teste A e B
  cego com as mesmas frases; confirma com preferência de 70% ou mais.
- **F11.** A camada que mais pesa é a ligação com a fala (batidas e boca com força). Teste: desligar uma camada por vez
  e medir a queda de preferência.
- **F12.** O olhar calculado pelo painel permite adivinhar vergonha e raiva sem som acima do acaso.

## O que falta

- Feito em 29/11/2026: a boca passou a seguir o som do português, em [`fala.py`](fala.py). Falta calibrar as posições contra vídeo de fala real.
- Tom da voz ao longo da frase (hoje só o volume guia as batidas).
- A cabeça de exemplo continua sendo um boneco; a troca por uma com pele e olhos é o passo seguinte.
