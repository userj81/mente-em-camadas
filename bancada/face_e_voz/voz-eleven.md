# ElevenLabs: o que a voz obedece

29/11/2026 · bancada face e voz · medição 2 · teto dado pelo idealizador: US$ 2 · gasto: US$ 0,28 (3.472 caracteres)

Mesma régua da [voz do Mac](voz-do-mac.md): a mesma frase gerada em cada condição e o áudio medido (tom, variação da
melodia, duração da fala, volume). Uma voz brasileira feminina, uma amostra por condição, semente fixa.

## A conclusão primeiro

- **Não existe controle numérico de tom** na API (conferido na documentação oficial).
- **No modelo `eleven_v4`, a entonação obedece a etiquetas de emoção escritas no texto**, na direção que a literatura
  descreve, e **em degraus**: etiqueta mais forte, tom mais alto.
- **A etiqueta estreita a melodia na tristeza**, que era o que a voz do Mac não conseguia.
- **A etiqueta funciona no meio da frase.**
- **A velocidade numérica só obedece no modelo anterior** (`eleven_multilingual_v2`); o `eleven_v4` a ignorou.
- **Estabilidade e estilo quase não mudam o que se mede.**
- A razão matemática passa a escolher o **degrau da etiqueta**: sinal × (1 − máscara × obediência da voz)
  ([`voz_eleven.py`](voz_eleven.py)).

## Controles numéricos

| Modelo | Condição | Tom | Variação | Ritmo | Volume |
| --- | --- | --- | --- | --- | --- |
| multilingual v2 | velocidade 0,7 | +0,1 st | 7,1 st | × 0,70 | −1,0 dB |
| multilingual v2 | velocidade 1,2 | +1,9 st | 9,4 st | × 1,23 | −0,6 dB |
| multilingual v2 | estabilidade 0,1 | −0,2 st | 7,1 st | × 0,94 | −2,0 dB |
| multilingual v2 | estabilidade 0,95 | −0,7 st | 6,9 st | × 0,95 | −0,7 dB |
| multilingual v2 | estilo 0,8 | −0,2 st | 8,3 st | × 1,00 | −1,5 dB |
| v4 | velocidade 0,7 | −0,1 st | 7,4 st | × 1,01 | +0,1 dB |
| v4 | velocidade 1,2 | −0,4 st | 7,2 st | × 1,00 | −0,1 dB |
| v4 | `[angry]`, estabilidade 0,0 | +6,1 st | 12,8 st | × 1,18 | +4,6 dB |
| v4 | `[angry]`, estabilidade 1,0 | +5,2 st | 12,4 st | × 1,21 | +4,9 dB |

Neutro: multilingual v2 em 225 Hz, variação 6,3 st, 5,40 s; v4 em 209 Hz, variação 7,4 st, 6,13 s.

## Etiquetas no `eleven_v4`

| Etiqueta | Tom | Variação da melodia | Ritmo | Volume |
| --- | --- | --- | --- | --- |
| `[slightly annoyed]` | +3,9 st | × 1,51 | × 1,17 | +2,0 dB |
| `[annoyed]` | +4,6 st | × 1,62 | × 1,16 | +3,5 dB |
| `[angry]` | +5,5 st | × 1,68 | × 1,21 | +4,6 dB |
| `[furious, shouting]` | +6,9 st | × 1,69 | × 1,21 | +3,2 dB |
| `[angry but holding it back, polite]` | +3,8 st | × 1,47 | × 1,16 | +2,6 dB |
| `[angry]` só na segunda metade da frase | +3,3 st | × 1,70 | × 1,10 | +5,1 dB |
| `[a little sad]` | −0,1 st | × 0,92 | × 1,00 | −3,1 dB |
| `[sad]` | −1,7 st | × 0,65 | × 1,04 | −4,1 dB |
| `[very sad, about to cry]` | +1,5 st | × 0,86 | × 1,02 | −2,7 dB |
| `[happy]` | +1,1 st | × 1,42 | × 1,05 | +0,1 dB |
| `[warm, affectionate]` | +0,4 st | × 1,26 | × 1,07 | −1,1 dB |
| `[scared]` | +1,3 st | × 1,08 | × 1,02 | +0,3 dB |

`[scared]` e as etiquetas compostas não estão na lista da documentação, que se declara não exaustiva.

### Rodada 3: medo, tristeza e os outros sinais do painel

| Etiqueta | Tom | Variação da melodia | Ritmo | Volume |
| --- | --- | --- | --- | --- |
| `[nervous, voice trembling]` | +2,6 st | × 1,12 | × 1,06 | −1,1 dB |
| `[anxious]` | +2,8 st | × 1,23 | × 1,11 | +0,8 dB |
| `[terrified]` | +5,2 st | × 1,39 | × 1,10 | +4,3 dB |
| `[panicked, speaking fast]` | +6,4 st | × 1,26 | × 1,27 | +3,3 dB |
| `[sad, speaking slowly]` | −2,8 st | × 0,74 | × 0,94 | −3,1 dB |
| `[sad]` com reticências no texto | −2,4 st | × 0,68 | × 0,97 | −2,0 dB |
| `[sighs] [sad]` | −0,9 st | × 0,78 | × 0,87 | −3,4 dB |
| `[tired, defeated]` | −0,4 st | × 0,92 | × 1,02 | −0,2 dB |
| `[curious]` | +3,5 st | × 1,46 | × 1,05 | −1,5 dB |
| `[embarrassed]` | +0,6 st | × 0,96 | × 1,01 | −1,6 dB |
| `[mischievously]` | −1,3 st | × 1,38 | × 1,03 | −1,8 dB |

- **Medo ganhou degraus:** de ansiosa (+2,8 st) a em pânico (+6,4 st, ritmo × 1,27). O `[scared]` da rodada 2 era o
  ponto fraco e saiu da tabela de degraus.
- **Tristeza:** "falando devagar" baixa mais o tom (−2,8 st) e desacelera um pouco (× 0,94); o suspiro desacelera mais
  (× 0,87). Ainda longe do × 0,69 que o modelo pede.
- **Curiosidade** sobe o tom e alarga a melodia; **vergonha** quase não muda o que se mede.

## Modelo × motor

O que `expressao.py` pede para cada estado e o que a etiqueta mais próxima entregou:

| Estado | Pedido (tom · melodia · ritmo · volume) | ElevenLabs v4 | Voz do Mac |
| --- | --- | --- | --- |
| Raiva | +2,7 st · × 1,78 · × 1,38 · +6,3 dB | +5,5 · × 1,68 · × 1,21 · +4,6 | +3,0 · × 1,26 · × 1,29 · +4,6 |
| Medo | +3,6 st · × 0,83 · × 1,20 · +1,9 dB | +1,3 · × 1,08 · × 1,02 · +0,3 | +3,4 · × 0,97 · × 1,12 · +1,9 |
| Afeto | +1,4 st · × 1,18 · × 1,08 · +1,5 dB | +1,1 · × 1,42 · × 1,05 · +0,1 | +1,4 · × 1,06 · × 1,04 · +1,5 |
| Tristeza | −3,6 st · × 0,43 · × 0,69 · −6,4 dB | −1,7 · × 0,65 · × 1,04 · −4,1 | −4,0 · × 1,02 · × 0,91 · −6,5 |

- **Voz do Mac:** obedece ao número (tom e volume quase exatos), mas a melodia e a fala lenta ficam de fora, e o timbre é
  sintético.
- **ElevenLabs v4:** acerta a direção de tudo e a forma da melodia, com voz natural, mas em degraus e sem número: o medo
  saiu fraco e a fala triste não desacelerou.
- **Leitura para o modelo:** a raiva real do motor sobe mais o tom (+5,5 st) do que a proposta da bancada (+2,7 st). Os
  pesos de `expressao.py` são proposta; este é o primeiro dado para ajustá-los.

## Limites

- Uma voz, uma frase, uma amostra por condição: a ordem dos degraus pode mudar com outra voz ou outra semente.
- Ritmo lento continua sem controle bom: o melhor resultado foi × 0,87. Falta testar o modelo anterior, com velocidade
  numérica, para a fala triste.
- A resposta do motor traz o tempo de cada letra, que serve para mover a boca do rosto 3D. Ainda não usado.
