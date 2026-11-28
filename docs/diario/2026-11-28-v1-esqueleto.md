# 28/11/2026 · O esqueleto da V1

Hoje o repositório ganhou código. A V1 roda de ponta a ponta, mas só contra um backend de mentira. **Nada aqui foi
testado com os modelos reais ainda**, e por isso não dá para dizer se a tese se sustenta.

## O que foi montado

- Um módulo por papel (instinto, racional, reflexo, detector de conflito, integrador), o portão e a verbalização por
  regras fixas, como na tabela do design.
- Instinto e racional rodam em paralelo (`asyncio`) e os tempos são medidos. O reflexo sai assim que o instinto termina,
  antes do racional.
- Transporte plugável: `mock` (determinístico, sem rede), `openrouter` (direto, com `OPENROUTER_API_KEY`) e `gateway`
  (um proxy compatível). Todo o formato da API do Jev está em um módulo só (`mente/jev.py`), porque o caminho é "alpha".
- CLI (`python -m mente "frase" --debug --theta 0.6 --backend mock`) e um script de avaliação das dez frases de teste.
- 40 testes com o mock, incluindo os que provam os princípios: o prompt do racional não contém o painel, o do
  integrador não contém a cadeia de pensamento, e o detector de conflito não vê o painel.
- Uma camada de voz que só converte as marcas de tom para as tags de áudio do ElevenLabs v3. Não chama a API.

## Duas decisões que mudaram o desenho

O documento de design dizia que o detector de conflito era "o Jev de novo, vendo rascunho e painel". Mudei, a partir de
achados de pesquisa sobre o Jev:

1. **O detector é cego ao painel.** Se o Jev visse o painel, tenderia a segui-lo e o erro dele ficaria correlacionado
   com o do instinto. Agora o Jev avalia o rascunho com as mesmas perguntas do painel e o conflito é a distância entre
   os dois vetores, calculada em código. O corte é configurável.
2. **Sem corte fixo de 0,5 nos sim/não.** Perguntas de sim ou não em lote tendem a inflar o "sim". Os cortes das regras de
   forma são configuráveis por dimensão e as probabilidades cruas do Jev ficam guardadas no rastro, para calibrar depois.

Também passei o histórico ao Jev como campos resumidos (número de turnos e a última fala de cada lado), não como a
conversa inteira, porque ele usa mal o histórico bruto. O racional recebe o histórico completo.

## O que o mock não prova

O mock diz que o encanamento funciona: ordem de saída, paralelismo, portão, θ mudando a frequência de rompantes. Ele
não diz nada sobre o que o Jev e os modelos de verdade vão devolver. Em particular, falta ver:

- se o Jev responde no formato documentado (o caminho `api/v1/systemone` e o `api/alpha/decisions` aceitam o mesmo corpo,
  segundo a documentação; não confirmei na prática);
- se os painéis de dez frases ficam claramente diferentes ou colapsam no meio;
- se rascunho e instinto discordam de verdade, e se o integrador resolve de modo visível;
- onde fica um θ razoável e um corte de conflito razoável (os valores atuais, 0,75 e 0,30, são palpites);
- se o integrador respeita "o vazamento muda tom e forma, nunca fatos": existe só uma checagem heurística de números.

Um limite conhecido: o rompante da V1 sai junto com a fala final, depois de racional e detector terminarem, porque o
conflito só existe depois do rascunho. Um rompante que de fato antecipe o racional fica para quando houver outra forma de
medir o conflito.

## Próximo passo

A primeira rodada real, com teto de gasto, e a leitura das dez falas.
