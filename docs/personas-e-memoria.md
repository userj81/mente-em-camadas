# Personas e memória: a personalidade nasce do que foi vivido

28/11/2026 · especificação proposta, a validar por teste

## A ideia

Cada ser humano responde do seu jeito porque viveu coisas diferentes. A personalidade não é uma lista de adjetivos:
é o resultado das memórias, boas e ruins, que acendem quando algo da conversa toca nelas.

Por isso, no Mente em Camadas, uma persona é **uma ficha curta mais um banco de memórias**. A ficha diz quem ela é;
as memórias dizem por que ela reage como reage. Não existe personalidade ruim: a impaciente, a desconfiada e a
calorosa são todas válidas, e cada uma é um caso de teste.

Isso se encaixa no conceito de "várias coisas ao mesmo tempo": cada mensagem acende palavras, as palavras acendem
conceitos e os conceitos acendem memórias. As memórias que vencem a competição pelo foco mudam o que o instinto sente
e o jeito como o integrador fala.

## O que é uma persona

| Parte | Conteúdo |
| --- | --- |
| Ficha | Nome, idade, jeito de falar, valores, temperamento |
| Memórias | Lembranças com época, texto curto, valência (−1 a +1), intensidade (0 a 1), emoções (0 a 1 por categoria) e gatilhos (palavras e temas que a acendem) |
| Humor de base | O estado para onde o humor volta quando nada acontece |

## Como a memória entra na conversa

1. A mensagem chega e acende memórias pelos gatilhos e, na V2, pela vizinhança no banco vetorial.
2. As memórias mais fortes e mais relevantes entram em foco (cerca de 4, como as abas).
3. Elas entram no **instinto**, que sente diferente por causa delas, e no **integrador**, que pode soltar um "isso me
   lembra..." ou mudar o tom sem explicar o motivo.
4. O racional segue a regra de cegueira da versão testada.

## O que se testa (A contra B)

| Hipótese | A | B | Métrica |
| --- | --- | --- | --- |
| Memória dá personalidade | Persona só com ficha | Ficha + memórias | Juiz cego: qual parece alguém com história própria |
| Personas diferentes reagem diferente | Mesma frase, persona 1 | Mesma frase, persona 2 | Distância entre painéis e entre falas |
| Memória ruim muda a reação | Frase neutra | A mesma frase com gatilho de uma memória dolorosa | Mudança no painel e na fala |
| Camadas valem mais que prompt | Controle: um modelo com a mesma ficha e as mesmas memórias no prompt | Mente em Camadas com a mesma persona | Juiz cego |

## Fases

1. **Agora:** personas fictícias com memórias escritas à mão, recuperação simples por gatilho.
2. **V2:** recuperação pelo banco vetorial, junto com o banco de conceitos ([v2-banco-de-conceitos.md](v2-banco-de-conceitos.md)).
3. **Depois, com o projeto estável:** **memória autobiográfica do trabalho.** O agente grava memórias do que viveu
   trabalhando: os atendimentos que fez, as situações difíceis, o que deu certo. Com o tempo, a personalidade de trabalho
   dele nasce da própria experiência. O primeiro trabalho previsto é o de **atendente**.

## Cuidados

- As personas são fictícias. Nenhuma memória vem de pessoa real.
- Memórias de trabalho, na fase 3, não guardam dado pessoal de quem foi atendido: guardam a situação e o que o agente
  sentiu e aprendeu, não quem era a pessoa.
