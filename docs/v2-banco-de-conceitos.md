# V2 · Banco de conceitos: dar corpo ao pensamento

28/11/2026 · especificação proposta, a validar por teste

## A ideia

Toda palavra tem significado, e todo significado mexe com algum sentimento. Uma lembrança vivida também puxa sentimento,
e o sentimento puxa outras lembranças. A gente não pensa uma coisa de cada vez: muita coisa acende ao mesmo tempo, é
sentida, filtrada e vira fala em milissegundos. É desse excesso, e do que sobra dele, que nascem a percepção, a
autenticidade e às vezes a ideia original.

A V2 tenta dar esse corpo ao pensamento com dois bancos:

- **Banco de conceitos:** cada conceito tem um vetor de significado e uma carga afetiva (valência, excitação e intensidade
  por emoção, de 0 a 1). Exemplo: palavra X → sentimento Y com probabilidade p.
- **Banco de memórias do personagem:** lembranças com etiqueta emocional, que também acendem quando um conceito vizinho
  aparece.

## Como funciona

1. **Antes da conversa (feito uma vez):** os conceitos são rotulados com carga afetiva e gravados no banco vetorial. O
   rótulo é pago uma vez só e fica.
2. **Durante a conversa (milissegundos, sem custo):** cada palavra que chega busca seus vizinhos no banco vetorial. A
   ativação se espalha pelos vizinhos, decai a cada tique, e o que passa do limiar abre uma "aba". As abas carregam a
   carga afetiva do conceito e das memórias que acenderam.
3. **Competição:** só cerca de 4 abas ficam em foco. Elas alimentam o painel do instinto e o integrador. O racional segue
   como na V1.
4. **Chamadas ao Jev em paralelo** só para o que o banco não cobre: combinação nova, contexto que muda o sentido da
   palavra, memória do personagem.

## Referências de partida

| Peça | Referência |
| --- | --- |
| Palavra acende vizinhos | Ativação por propagação (Collins e Loftus, 1975) |
| Palavra carrega sentimento | Normas afetivas de palavras medidas com pessoas (ANEW, Bradley e Lang, 1999; Warriner et al., 2013; adaptação brasileira, Kristensen et al., 2011) |
| Memória puxa sentimento e vice-versa | Memória congruente com o humor (Bower, 1981) |
| Muitas cadeias ao mesmo tempo, poucas chegam à fala | Múltiplos rascunhos (Dennett, 1991); espaço de trabalho global; memória de trabalho limitada (Cowan, 2001) |
| Originalidade como associação distante | Teoria associativa da criatividade (Mednick, 1962) |

As referências acima ainda não foram conferidas na fonte primária neste projeto (o estudo de 28/11 deixou o campo
associativo como lacuna). São ponto de partida, não regra.

## O que se testa (A contra B, a melhor vence)

| Hipótese | A | B | Métrica |
| --- | --- | --- | --- |
| O Jev sente as palavras como as pessoas | Carga afetiva rotulada pelo Jev | Normas humanas | Correlação com as normas humanas brasileiras em ~500 palavras |
| Vínculos entre conceitos | Mapa feito com perguntas ao Jev | Embeddings | Vizinhança coerente em frases de tema vizinho; custo; latência |
| O banco muda a fala (H6) | V1 sem banco | V2 com banco | Juiz cego contra o controle por persona; painel muda para a mesma frase |
| Contexto corrige a carga fixa | Carga fixa por palavra | Carga modulada pela frase ("morri de rir") | Erros de sentido em frases ambíguas |
| Ousadia associativa | Propagação curta | Propagação longa | Desvios de assunto que se explicam por uma aba; juiz cego |
| Limite de foco | 3 abas | 5 abas | Coerência da fala; desvios por turno |

## O Jev como seletor do conceito certo (H9)

O banco vetorial traz os candidatos parecidos com a pergunta, mas parecido não é o mesmo que certo. A ideia é dar ao Jev
a pergunta, o contexto da conversa e os candidatos, e pedir que ele **escolha** qual conceito ou qual resposta anterior se
encaixa (uma pergunta do tipo escolha, em que ele devolve a probabilidade de cada opção).

No atendimento, isso vira: o cliente fala do produto X → o banco traz as respostas já dadas sobre X, a ficha do produto e
a tabela de preços → o Jev escolhe o que serve para aquela pergunta → o integrador fala com isso em mãos.

Regras do conhecimento de trabalho:

- **O mais recente vence.** Se o preço mudou, a atualização substitui o que estava nas respostas antigas. Cada item do
  banco tem data, e o preço sempre vem da tabela vigente, nunca de uma resposta antiga.
- **Escolher não é inventar.** O Jev só escolhe entre o que está no banco; se nada serve, a mente diz que não sabe ou vai
  verificar.

**H9:** a escolha feita pelo Jev entre os candidatos acerta mais o conceito certo do que a busca vetorial sozinha.

| Item | A | B |
| --- | --- | --- |
| Escolha do conceito | O mais parecido no banco vetorial | O banco traz os 5 a 10 mais parecidos e o Jev escolhe |

**Métrica:** acerto contra um gabarito de perguntas de atendimento (qual resposta ou conceito era o certo), preço
correto e vigente, latência e custo. Base de apoio: na avaliação independente do Jev, as perguntas de escolha foram as
mais bem calibradas (erro de calibração de 0,028).

## Os três cuidados

1. **Sentimento fixo por palavra ignora o contexto.** O banco dá o ponto de partida; a frase e a memória modulam.
2. **Muitas cadeias viram ruído.** Sem a competição, tudo chega ao integrador e a fala perde foco.
3. **Instinto de enfeite.** Cada camada nova precisa provar que muda o que é dito, medindo com e sem ela.

## Pronto quando

- Duas frases com palavras diferentes e tema vizinho abrem abas parecidas.
- Uma aba com carga emocional muda o painel do instinto em relação à V1, para a mesma frase.
- Ao menos um desvio de assunto se explica por uma aba.
- A V2 vence a V1 no juiz cego, ou o resultado contrário fica registrado no diário.

Antes de usar qualquer léxico afetivo publicado, confere-se a licença: alguns são liberados só para pesquisa.
