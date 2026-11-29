# Face e voz: como o corpo responde à emoção e a razão matemática que sai daí

29/11/2026 · bancada face e voz · estudo 1

**Aviso sobre as fontes.** As referências abaixo foram citadas de memória e ainda não foram reconferidas na fonte. As
direções (sobe, desce, mais, menos) são as que a literatura relata. Os números do modelo (pesos, ganhos, constantes de
tempo) são propostas desta bancada e valem como hipótese até serem medidos.

## 1. A conclusão primeiro

1. **A face tem dois caminhos nervosos para o mesmo músculo, um voluntário e um emocional.** É a mesma estrutura do
   projeto: o instinto e o racional disputam a mesma saída. O "vazamento" do projeto é o termo que Ekman e Friesen usaram
   em 1969 (*nonverbal leakage*).
2. **A razão matemática cabe em três contas:**
   - o que o instinto sente vira intensidade de músculo por uma soma com pesos;
   - o que aparece é uma mistura entre a face sentida e a face que a pessoa quer mostrar, músculo a músculo, e cada
     músculo tem um grau próprio de obediência;
   - a voz usa a mesma mistura, em escala de razão (semitom, decibel, fator de ritmo).
3. **Face e voz carregam coisas diferentes.** A voz entrega bem a excitação e mal a valência; a face entrega bem a
   valência. O modelo usa cada canal para o que ele carrega.
4. O modelo de referência está em [`expressao.py`](expressao.py), com 15 testes, e lê o painel do instinto do projeto sem
   alterar nada dele.

## 2. Como os músculos da face funcionam

- Os músculos da mímica se prendem na **pele**, não em articulação. Contrair um deles desloca a pele: é isso que se vê.
- Todos são comandados pelo **nervo facial** (VII par).
- **Dois caminhos chegam ao núcleo desse nervo** (Rinn, 1984; Morecraft et al., 2001):
  - o **voluntário**, que sai do córtex motor: é o sorriso para a foto;
  - o **emocional**, que sai de áreas mediais (cíngulo) e de estruturas profundas: é o sorriso de quem achou graça.
- A prova clínica é uma dissociação dupla. Há pacientes que não conseguem sorrir quando se pede, mas sorriem de uma
  piada (paresia facial voluntária), e pacientes que sorriem quando se pede, mas ficam com a face parada diante da
  emoção (paresia facial emocional; a face parada do Parkinson é da mesma família).
- **A parte de cima da face recebe comando dos dois lados do cérebro e obedece menos à vontade; a parte de baixo obedece
  mais.** Por isso a boca mente melhor que a testa.

## 3. O alfabeto: unidades de ação (FACS)

O FACS (Ekman e Friesen, 1978; revisão de 2002) descreve qualquer face como soma de **unidades de ação** (AU), cada uma
ligada a um músculo, com intensidade em cinco graus (A a E). As que o modelo usa:

| AU | O que se vê | Músculo |
| --- | --- | --- |
| 1 | sobe a parte interna da sobrancelha | frontal, parte medial |
| 2 | sobe a parte externa da sobrancelha | frontal, parte lateral |
| 4 | baixa e junta as sobrancelhas | corrugador do supercílio, prócero |
| 5 | sobe a pálpebra superior | levantador da pálpebra superior |
| 6 | sobe a bochecha, enruga o canto do olho | orbicular do olho, parte orbital |
| 7 | aperta as pálpebras | orbicular do olho, parte palpebral |
| 9 | franze o nariz | levantador do lábio superior e da asa do nariz |
| 12 | puxa o canto da boca para cima | zigomático maior |
| 14 | covinha | bucinador |
| 15 | baixa o canto da boca | depressor do ângulo da boca |
| 17 | sobe o queixo | mentual |
| 20 | estica os lábios para os lados | risório |
| 23 / 24 | afina / pressiona os lábios | orbicular da boca |
| 25 / 26 | separa os lábios / solta o queixo | relaxamento do fechamento da boca |

Combinações típicas (EMFACS):

| Emoção | AUs | Dimensão do painel |
| --- | --- | --- |
| Alegria | 6 + 12 | afeto |
| Medo | 1 + 2 + 4 + 5 + 7 + 20 + 26 | ameaça |
| Raiva | 4 + 5 + 7 + 23 (24) | raiva |
| Tristeza | 1 + 4 + 15 (17) | não existe no painel: derivada (F5) |
| Surpresa | 1 + 2 + 5 + 26 | parte em curiosidade (hipótese) |
| Nojo | 9 + 15 (10) | não existe no painel |
| Desprezo | 12 + 14 de um lado só | provocar (hipótese) |
| Vergonha | olhar e cabeça para baixo, lábios pressionados, sorriso contido (Keltner, 1995) | vergonha |

**O outro lado.** Barrett et al. (2019) revisaram a área e concluíram que essas combinações não são um código universal:
em situação real, as pessoas mostram o protótipo completo em poucos casos, e a mesma face aparece em emoções diferentes.
Para este projeto a crítica pesa menos, porque aqui a face é **gerada**, não lida, e quem olha reconhece os protótipos
acima do acaso. Ela vale como aviso: protótipo cheio em toda fala fica caricato. O normal é intensidade baixa e parcial.

## 4. O que é medido em número

- **O corrugador acompanha a valência em linha reta:** quanto mais desagradável o estímulo, mais ele contrai. O zigomático
  só responde do lado agradável, em curva (Lang et al., 1993; Larsen, Norris e Cacioppo, 2003). É a lei quantitativa mais
  firme da área e entra direto no modelo.
- **A face reage em 300 a 400 ms** a uma face emocional, antes de a pessoa decidir qualquer coisa, e reage mesmo a face
  que ela não chegou a ver de forma consciente (Dimberg e Thunberg, 1998; Dimberg, Thunberg e Elmehed, 2000).
- **Microexpressão:** emoção que escapa e é recolhida em menos de meio segundo (Ekman e Friesen, 1969; Yan et al., 2013).
- **Tempo do músculo:** toda expressão tem subida, pico e descida. O sorriso espontâneo sobe de forma mais lenta e mais
  suave que o posado (Cohn e Schmidt, 2004).
- **Sorriso de Duchenne:** o sorriso sentido junta o olho (AU6) à boca (AU12); o social usa só a boca (Ekman, Davidson e
  Friesen, 1990). **O outro lado:** parte das pessoas produz o AU6 de propósito, e ele cresce com a intensidade do
  sorriso (Krumhuber e Manstead, 2009). É marca provável, não prova.
- **Músculos "confiáveis":** poucas pessoas conseguem fazer de propósito o AU1, o AU1 + 4, o AU15 e o afinar dos lábios
  (Ekman, 2003). São os que mais entregam o que se sente.

## 5. Como a voz responde

- **Três andares** (modelo fonte-filtro, Fant, 1960): a respiração dá a pressão (volume); a laringe dá o tom (o músculo
  cricotireóideo estica as pregas vocais e a frequência sobe); a boca e a língua dão o timbre.
- **A emoção entra pelo corpo:** excitação alta aumenta a tensão muscular e acelera a respiração. Daí sobem o tom, o
  volume, o ritmo e a energia nos agudos (Scherer, 1986).
- **Padrões por emoção** (Juslin e Laukka, 2003, revisão de 104 estudos; Banse e Scherer, 1996):

| Emoção | Tom médio | Variação do tom | Volume | Ritmo | Final da frase |
| --- | --- | --- | --- | --- | --- |
| Raiva | alto | grande | alto | rápido | sobe |
| Medo | alto | pequena | baixo (alto no pânico) | rápido | sobe |
| Alegria | alto | grande | médio a alto | rápido | sobe |
| Tristeza | baixo | pequena | baixo | lento | cai |
| Ternura | baixo | pequena | baixo | lento | cai |

- **A voz entrega a excitação com segurança e a valência com dificuldade** (Bachorowski, 1999). Raiva e alegria soam
  parecidas em tom e ritmo; quem separa as duas é a face e a palavra.
- **Face e voz são o mesmo corpo:** sorrir encurta o tubo da boca e sobe as ressonâncias, e o sorriso se ouve sem se ver
  (Tartter, 1980).
- **A escala certa é de razão, não de soma.** O ouvido percebe o tom em semitons (12 semitons dobram a frequência) e o
  volume em decibéis. Por isso cada pessoa tem a sua voz de base e a emoção entra como **multiplicador** sobre ela.

## 6. A razão matemática

Entradas, todas já existentes no projeto: as dimensões do painel (`ameaca`, `raiva`, `afeto`, `curiosidade`, `vergonha`,
`provocar`, `responder_ja`, de 0 a 1), a valência e a excitação (1 a 5) e o **controle** disponível (0 a 1, já calculado
em `mente/estado.py`).

**Conta 1, face sentida.** Para cada unidade de ação *k*:

```
F_k = min(1, g · Σ_j W_kj · s_j)        g = 0,5 + 0,5 · excitação
```

`s_j` são os sinais do painel e `W` é a tabela de pesos, montada com os protótipos da seção 3 e a lei do corrugador da
seção 4.

**Conta 2, face mostrada.** A persona tem uma regra de exibição `D` (para uma atendente: sorriso educado, AU12 sem AU6).
Cada músculo tem uma obediência `κ_k` (boca perto de 1, parte interna da sobrancelha perto de 0,3). No instante *t*:

```
m(t) = 0                                     antes de o racional chegar (t < t_r)
m(t) = controle · (1 − e^(−(t − t_r)/τ))     depois

mostrada_k(t) = F_k · (1 − m·κ_k) + D_k · m·κ_k
```

Disso saem três comportamentos sem regra adicional:

- **Microexpressão:** entre o instinto e o racional, `m = 0` e a face sentida sai inteira. A duração é a diferença de
  tempo entre as duas camadas, que o projeto já mede.
- **Vazamento residual:** mesmo com controle total, sobra `F_k · (1 − κ_k)`. A testa entrega o que a boca esconde.
- **Rompante:** controle baixo leva `m` a zero e a face sentida fica.

Razão de vazamento, um número só por turno:

```
vazamento = Σ_k F_k · (1 − controle · κ_k) / Σ_k F_k
```

**Conta 3, tempo do músculo.** Cada AU persegue o alvo com atraso, rápido para subir e lento para soltar:

```
x(t + dt) = x(t) + (alvo − x(t)) · (1 − e^(−dt/τ))      τ_sobe = 0,25 s · τ_desce = 0,60 s
```

**Conta 4, voz.** Com `e = 2 · excitação − 1`:

```
tom (semitons)        = 3,0·e + 1,5·ameaça + 0,5·afeto − 1,5·tristeza
variação do tom (×)   = 2^(0,8·e) · (1 − 0,5·ameaça) · (1 − 0,4·tristeza) · (1 + 0,3·raiva)
volume (dB)           = 5,0·e + 3,0·raiva − 2,0·ameaça − 3,0·tristeza − 2,0·vergonha
ritmo (×)             = 2^(0,35·e) · (1 − 0,2·tristeza) · (1 + 0,15·responder_ja)
final da frase (−1 a 1) = curiosidade + 0,5·afeto + 0,3·raiva − tristeza − 0,5·vergonha

frequência (Hz) = base da persona · 2^(tom / 12)
```

A voz mostrada usa a mesma mistura da conta 2, com uma obediência única `κ_voz = 0,6`.

**Exemplo calculado** (voz de base de 200 Hz, controle 0,8):

| Estado | Face sentida (AU ≥ 0,3) | Tom | Volume | Ritmo | Vazamento |
| --- | --- | --- | --- | --- | --- |
| Raiva alta | 4, 7, 23, 5, 24 | +2,7 st (234 Hz) | +6,3 dB | × 1,38 | 56% |
| Medo | 5, 4, 1, 20, 2, 26 | +3,6 st (246 Hz) | +1,9 dB | × 1,20 | 59% |
| Afeto | 12, 6 | +1,4 st (216 Hz) | +1,5 dB | × 1,08 | 39% |
| Tristeza | 4, 15 | −3,6 st (162 Hz) | −6,4 dB | × 0,69 | 68% |

O afeto é o que menos vaza porque mora na boca, que obedece; a tristeza e o medo moram na testa e no canto da boca, que
não obedecem.

## 7. Hipóteses da bancada

Numeradas com F, para não colidir com as H do quadro principal.

| F | Hipótese | Como medir |
| --- | --- | --- |
| F1 | A soma com pesos reproduz as combinações do FACS a partir do painel | Painéis das rodadas já gravadas: conferir quais AUs acendem em cada situação. Sem custo |
| F2 | Obediência por músculo (κ) gera vazamento que quem olha percebe como emoção contida | Face renderizada com e sem κ; detector de AU aberto (OpenFace, py-feat) confere se o alvo saiu |
| F3 | A microexpressão deve durar a diferença de tempo entre instinto e racional, em escala (liga com a H4) | Variar a escala de tempo e medir a duração na face renderizada |
| F4 | A voz obedece menos que a boca e mais que a testa (κ_voz perto de 0,6) | Áudio gerado medido com Praat ou openSMILE contra o alvo |
| F5 | Tristeza derivada de valência baixa, excitação baixa e ausência de raiva e ameaça basta; não precisa de pergunta nova ao Jev | Comparar com uma pergunta direta de tristeza no painel |
| F6 | Os pesos da voz, ajustados por medida, fazem um sintetizador reproduzir o padrão da seção 5 | Gerar, medir tom, volume e ritmo, ajustar. Tem custo de voz |

Régua sem voto humano: **o alvo é um número e a medida é um número.** Um detector de AU mede a face renderizada, um
analisador de voz mede o áudio, e o erro entre alvo e medido decide.

## 8. Limites

- Os pesos e as constantes são propostas; nenhuma foi calibrada.
- A assimetria da face (o meio sorriso de um lado só) e o piscar ainda não entram.
- A prosódia do português do Brasil tem desenho próprio de pergunta e de ênfase, que este estudo não cobre.
- Fazer um motor de voz obedecer a tom, volume e ritmo pedidos ainda não foi testado.

## Referências

Bachorowski (1999), *Current Directions in Psychological Science* · Banse e Scherer (1996), *Journal of Personality and
Social Psychology* · Barrett, Adolphs, Marsella, Martinez e Pollak (2019), *Psychological Science in the Public Interest*
· Cohn e Schmidt (2004), *International Journal of Wavelets, Multiresolution and Information Processing* · Dimberg e
Thunberg (1998), *Scandinavian Journal of Psychology* · Dimberg, Thunberg e Elmehed (2000), *Psychological Science* ·
Ekman (2003), *Annals of the New York Academy of Sciences* · Ekman, Davidson e Friesen (1990), *Journal of Personality and
Social Psychology* · Ekman e Friesen (1969), *Psychiatry* · Ekman e Friesen (1978), *Facial Action Coding System* · Fant
(1960), *Acoustic Theory of Speech Production* · Juslin e Laukka (2003), *Psychological Bulletin* · Keltner (1995),
*Journal of Personality and Social Psychology* · Krumhuber e Manstead (2009), *Emotion* · Lang, Greenwald, Bradley e Hamm
(1993), *Psychophysiology* · Larsen, Norris e Cacioppo (2003), *Psychophysiology* · Morecraft, Louie, Herrick e
Stilwell-Morecraft (2001), *Brain* · Rinn (1984), *Psychological Bulletin* · Scherer (1986), *Psychological Bulletin* ·
Tartter (1980), *Perception & Psychophysics* · Yan, Wu, Liang, Chen e Fu (2013), *Journal of Nonverbal Behavior*.
