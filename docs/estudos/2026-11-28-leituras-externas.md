# 28/11/2026 · Duas leituras externas do projeto

O idealizador pediu duas análises independentes: uma pelas lentes da neurologia, da psiquiatria e da psicanálise, e outra
filosófica (esta última leu só o README). Aqui fica o que cada uma apontou, o que foi conferido contra o código e os
dados, e o que vira teste. As referências teóricas citadas nas análises não foram conferidas na fonte primária neste
projeto.

## Conferência contra o que foi rodado

| Afirmação | Conferência |
| --- | --- |
| As camadas perderam (35 × 103 e 31 × 107) porque o racional é cego ao instinto e a pauta nasce fria | **Não procede.** As versões que perderam têm `racional_ve_painel = true`: o racional via o painel |
| O limite de tamanho (20 a 25 palavras) trava a fala | **Suspeita aberta**, já registrada no README e em teste (versões sem o limite) |
| Blindar os fatos deixa a pauta fria | **Hipótese nova.** O racional recebe a instrução de listar "fatos objetivos que importam" e não inventar. Nunca testamos deixar a emoção escolher e pesar os fatos |
| Falta o freio de cima para baixo antes do rompante | A peça existe (urgência relativa ao controle) e foi testada uma vez, sem diferença (11 × 12) e com rompantes demais (30%). Não está na versão atual |

Um dado vai na direção contrária da síntese: pelo juiz-v3, as versões que **venceram** o modelo único (19 × 4 e 13 × 10)
tinham o racional **cego** e **sem** limite de tamanho. Elas usavam outra persona e outra bateria, então isso é indício,
não conclusão.

## Neurologia, psiquiatria e psicanálise

O que acrescenta:

- **O afeto escolhe os fatos** (memória congruente com o humor, viés sob emoção). Vira a **H11**: a emoção seleciona,
  omite e dá peso aos fatos da pauta, sem afirmar nada falso. No atendimento (preço, produto), os fatos continuam
  intactos.
- **Transferência:** a memória acesa não serve só para informar; ela colore a leitura da mensagem atual ("isso me lembra
  alguém"). Vira a **H12**.
- A analogia das duas vias (LeDoux) já está no [estudo](2026-11-28-arquitetura-do-subconsciente-com-jev.md) com a ressalva
  do próprio LeDoux: o circuito rápido não é o sentimento vivido.

Cuidado: as três lentes explicam o resultado **depois** de visto. Explicação não é medida; nenhuma delas considerou o viés
do juiz, que prefere fala longa. O que vale é o teste.

## Leitura filosófica

| Ponto | Resposta do projeto |
| --- | --- |
| "Conflito" precisa de definição: hoje é distância entre distribuições, não vontades incompatíveis | Procede. O detector mede a distância entre o painel e a avaliação da pauta. Vira a **H13** (conflito de intenção: o instinto quer uma coisa, a razão propõe outra), depois das sinapses |
| O integrador é "o único que fala", mas o reflexo sai direto | Procede. O README passa a distinguir emissão reflexa de fala deliberada |
| Preferir uma fala não é medir humanidade, e expressar emoção não é senti-la | Procede. O que se mede é **qual fala soa mais como gente para quem vota**. O projeto não afirma sentimento nem consciência |
| Memória e personalidade influenciam uma à outra | Fica para quando a mente criar as próprias memórias |
| A unidade da mente seria original, ou resultado da integração de processos que nunca foram unos? | É a pergunta que o projeto pode investigar: aqui a unidade da fala é **produzida** pelo integrador, sem uma instância anterior |

## O que vira teste, em ordem

1. Sem limite de tamanho (já em construção).
2. H11, a pauta afetiva.
3. H12, a transferência pela memória.
4. H13, conflito de intenção, e o freio de cima para baixo: depois do atendente.

## Segunda rodada, depois da correção

As duas análises concordaram com o plano e acrescentaram cuidados.

| Ponto | Resposta do projeto |
| --- | --- |
| Como os vencedores tinham o racional cego, ver o painel "pacificaria" a pauta | **O único teste direto aponta o contrário:** mudando só isso, o racional que vê o painel ganhou do cego (13 × 9 no juiz-v3; 18 × 5 no juiz-v1). Segue aberto |
| A pauta afetiva (H11) precisa ser comparada com o racional cego, para separar cegueira de viés | Aceito. A bateria de base ganha a variante **cego sem limite** |
| Na transferência (H12), a memória muda a leitura da intenção, sem virar explicação na fala e sem ser tomada como verdade | Aceito. A memória não vai para o racional; ela dispõe a leitura, e a fala não precisa citá-la |
| No atendimento, o afeto muda o que se faz com o dado, por exemplo omitindo uma condição melhor | Aceito em parte: o afeto muda tom e empenho. **Não omite preço nem condição** que o cliente precisa saber |
| Uma repetição por bateria é exploração, não validação | Aceito. Resultado de uma repetição indica direção; H11 e H12 não são descartadas por uma rodada só, e o que vencer é rodado de novo |
| Conflito (H13) pede três coisas: disposições em direções diferentes, ações incompatíveis e um mecanismo que integre | Fica como definição de partida da H13 |
| O integrador **produz** a unidade, ou é só onde uma unidade já produzida aparece? | Pergunta guardada. Um teste possível, mais adiante: integrador escritor × um seletor que só escolhe entre as falas das camadas |

## Terceira rodada

| Ponto | Resposta do projeto |
| --- | --- |
| Ver o painel "acomoda" o conflito cedo demais; observar a emoção não é o mesmo que operar sob o viés dela | A distinção é a que separa as variantes **cego sem limite**, **vê o painel** e **pauta afetiva**, já na bateria de base. A explicação da acomodação não tem medida a favor: no teste direto, ver o painel ganhou do cego |
| Rompante é fenômeno de alta variância; uma repetição pode ser sorte | Aceito: uma repetição é exploração |
| Conhecer a contribuição causal da cegueira | Ainda desconhecida. É o que a bateria de base mede |
| A memória ruim dispõe a leitura, sem determinar a interpretação | Aceito na definição da H12 |
| A unidade depende de um integrador central, ou ele é só onde ela aparece? | Guardada junto da pergunta anterior; teste possível: integrador escritor × seletor entre falas das camadas |
