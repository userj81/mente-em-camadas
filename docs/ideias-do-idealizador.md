# Ideias do idealizador

Este arquivo reúne, em primeira pessoa, as ideias e percepções do idealizador do projeto, tiradas das conversas de
desenvolvimento e reescritas só para ficar mais claras. São perspectivas pessoais, não conclusões: algumas vêm de
outras ideias que ainda não têm tanto fundamento. O projeto segue essa linha de raciocínio e testa cada uma delas.

---

## 28/11/2026

### Uma conversa, não um tratado

Eu posso estar completamente errado. Isto é uma conversa, e o conceito vem de outras ideias que eu ainda não estudei a
fundo. Mas é essa a linha de raciocínio que eu estou seguindo, e por isso as minhas ideias entram aqui junto com o
resto: elas mostram de onde o projeto vem.

### A ciência é referência, não regra

A gente busca racionalidade, mas precisa provar os nossos conceitos, mesmo os que ainda não têm base científica.
O projeto é baseado na estrutura de uma IA, e a validação acontece em tempo real. Usamos como referência conceitos que
já foram estudados, mas tudo aqui é pesquisa. Se descobrirmos uma forma nova de fazer e provarmos que ela é melhor, é
ela que entra.

### Teste, não achismo

Não vou mais decidir com base em achismo. Eu já passei o conceito, o que eu acho e o que eu penso. O resto é teste. Não
é escolher entre A e B: faz-se A, faz-se B, valida-se, e se A for melhor, fica A.

### Sinapses: palavras e memórias causam sentimentos

Todas as palavras têm significados, e os significados causam sentimentos. As memórias também: lembrar de algo que a
gente viveu traz de volta o que a gente sentiu. Como o Jev é muito barato, dá para rodar várias cadeias de pensamento ao
mesmo tempo.

A ideia é ter um banco de conceitos e um banco vetorial. O banco de conceitos deixa a mente entender os problemas e as
questões, e também "sentir", já que estamos simulando. O Jev puxa do banco vetorial, por exemplo por porcentagem:
palavra X, sentimento Y. Isso dá corpo ao pensamento e mais corpo aos sentimentos.

A loucura do pensamento humano é que a gente não pensa só X e Y: pensa todas as letras do alfabeto ao mesmo tempo,
processa, sente, racionaliza e fala em questão de milissegundos. É daí que muitas vezes nasce a genialidade, a
autenticidade, os sentimentos, a percepção e o senso.

→ Virou a especificação da V2: [v2-banco-de-conceitos.md](v2-banco-de-conceitos.md).

### Testar em muitas situações e anotar tudo

Temos que testar a mente em situações diversas e anotar tudo, para entender como ela reage, o que faz e o que sente.
Isso tem que ficar documentado, em rodadas de teste que servem para aperfeiçoar.

→ Virou o [catálogo de situações](catalogo-de-situacoes.md) e o caderno de observação de cada rodada.

### A personalidade nasce das memórias

Não existe personalidade ruim. Podemos criar personas com histórias de vida, memórias, momentos ruins e momentos bons,
e tudo isso entra na conversa, dentro do conceito de várias coisas acontecendo ao mesmo tempo. O banco de memórias é o
que dá personalidade ao agente: ele responde com base no que viveu, assim como cada ser humano. É por isso que cada
pessoa tem a sua particularidade.

Mais para a frente, com o projeto rodando bem, a mente passa a criar e salvar memórias dela mesma: do trabalho que faz,
do trabalho que já fez, das situações por que passou. No caso, o trabalho dela vai ser o de atendente.

→ Virou [personas-e-memoria.md](personas-e-memoria.md).

### O racional sem regras de assistente

Para funcionar, o modelo racional precisa ser um modelo sem tantas regras e restrições. Senão, ele responde como
assistente, e não como gente.

### A imperfeição é humana

Chegamos a uma era de modelos de IA treinados para serem perfeitos: saber tudo, saber agir, saber falar. Mas o ser
humano não é feito para ser perfeito, e o próprio conceito de perfeição numa pessoa é estranho.

Na minha visão, que vamos testar, um modelo mais leve e sem restrições age melhor. Imagine estar o tempo todo com regras
e mais regras na cabeça: você age de um jeito diferente diante das situações. Os modelos muito fortes e muito
inteligentes racionalizam demais o sentimento e perdem a sensibilidade, que é uma característica humana.

O bom aqui não é o modelo ideal, que fala perfeito. É o que se parece mais com gente: mais humanizado, mais sensível,
mais submetido aos próprios sentimentos.

→ Virou a hipótese H7: [conceito-imperfeicao.md](conceito-imperfeicao.md).

### Não precisa saber tudo

Assim como um ser humano, a mente não precisa saber tudo. Se eu paro uma pessoa qualquer na rua e pergunto sobre um
conceito de física, ela não vai responder na hora, porque não estudou isso, e nem por isso é menos humana.

Se a mente tem esse corpo e esse raciocínio, depois eu passo para ela os conceitos de que precisa, pelo banco vetorial,
e ela trabalha com o que recebeu. Se vai ser uma IA de atendimento ao público ou de qualquer outra coisa, ela recebe o
conceito para aquele trabalho. Por isso, errar ou não errar não pesa 100% aqui: o objetivo é a humanização de fato.

→ Virou a hipótese H8, na mesma página.

### O Jev escolhe o conceito certo para a pergunta

Do mesmo jeito que o banco de conceitos vai ter as indicações feitas pelo próprio Jev, dá para usar o Jev, com o
contexto adequado, para apontar qual conceito se encaixa melhor em cada pergunta.

Pense numa pessoa no atendimento: produto X, forma de atendimento Y. No banco estão todas as respostas que eu já dei
algum dia, todos os produtos com que já trabalhei e as atualizações de preço. No meio da conversa, a mente pega todo
esse contexto e processa uma resposta muito eficiente, porque foi enriquecida com as respostas e com os conceitos que
aparecem na linha de raciocínio dela.

Por enquanto, as personas podem ser simuladas, mas com detalhe total: histórias, memórias e a região de cada uma.

→ Virou a hipótese H9 em [v2-banco-de-conceitos.md](v2-banco-de-conceitos.md) e as três personas simuladas em
`personas/`.

### O sentimento dito em palavras

Em vez de usar só o Jev, dá para pôr um outro modelo leve, só para sentimento. Ele processa o que o Jev devolveu e, em
vez de passar adiante só os números, passa o sentimento em palavras. E vale fazer dois testes juntos: um em que esse
modelo parte dos dados do Jev, e outro em que ele lê a conversa direto. Palavra deve ter mais impacto na hora de falar
do que número.

→ Virou a hipótese H10 ("voz interior"), testada na etapa 1 do [plano da V2](plano-v2.md).

### A base tem personalidade

Votei às cegas em mais de 20 pares. De forma geral, gostei: a escrita está com uma personalidade melhor. Não é aquela
fala de assistente, com as regras chatas da comunicação perfeita. Dá para manter essa base e trabalhar em cima dela.

→ Os votos estão em [o primeiro juiz humano](diario/2026-11-28-primeiro-juiz-humano.md).

## Neurônios e sinapses com o Jev (28/11/2026)

> Se a gente conseguir simular sinapses cerebrais usando o Jev, dá para fazer, por exemplo, chamadas simultâneas para
> ativar, digamos, neurônios. Eu vi um código no GitHub que mostra que dá até para construir neurônios.

Situação: o banco de conceitos, a ativação que se espalha e as cadeias em paralelo são um primeiro passo, ainda sem
bateria real. Falta o que faz uma rede mudar com o uso: ligações com peso que se reforçam, ativação que persiste e decai,
inibição entre concorrentes e limiar de disparo.

## Elixir para a arquitetura (28/11/2026)

> Tenho a impressão de que Elixir faz muito sentido para isso, por conta da arquitetura.

Situação: faz sentido para uma mente que fica ligada, com muitos nós independentes que guardam estado, trocam mensagens,
têm tempo próprio e podem se interromper (reflexo, rompante, voz). Hoje o laboratório está em Python e a demora vem das
chamadas aos modelos, não da linguagem. Caminho: provar que as sinapses valem em Python e, antes da fase de voz e de
conversa contínua, construir a rede em Elixir como segundo protótipo e medir os dois.

## Mais conceitos, mais neurônios (28/11/2026)

> Se a gente aumentar o banco de conceitos e a quantidade de neurônios, vai ter um raciocínio cada vez melhor.

→ Virou a hipótese H16. Teste: o mesmo conjunto de mensagens com bancos de tamanhos diferentes, medindo se o que acende
fica mais pertinente e menos repetido, quanto custa e quanto demora; depois, se a fala melhora no voto. Ponto de partida
observado: com 500 conceitos, sinônimos (luto, morte, perda, falecimento) já ocupam as quatro abas.

## Um agente que pensa em resolver (28/11/2026)

> Posso colocar outros agentes racionais. Assim como há um que pensa para falar, pode haver um que já pensa em resolver o
> problema: para resolver, é preciso executar as ações A, B e C, de tal forma. Esse dado se junta à resposta final, que
> ganha muita qualidade, e o agente final pode executar os comandos adequados para a situação. Assim se cria uma cadeia
> de pensamento resolutiva e afinada.

→ Virou a hipótese H18. Forma de partida: catálogo fechado de ações num mundo simulado; planejador em paralelo ao
racional; o integrador só afirma o que foi de fato executado; ação sem volta exige confirmação. Medida: ações certas num
gabarito, contra um modelo único com o mesmo catálogo.

> Não esquecer de evoluir também a quantidade de conceitos.

→ H16: banco de cerca de 2.000 conceitos em construção; é rotulado e medido assim que ficar pronto.

## Situações inteiras e o Jev resolvendo (28/11/2026)

> Esses testes são muito simples. Eles não fazem uma simulação completa, de ponta a ponta, de alguma situação. Isso a
> gente não mediu.

→ Procede: nas baterias, as falas do interlocutor são escritas antes e não reagem ao que a mente responde. Em
construção: um simulador em que o outro lado reage, com sucesso conferido pelo estado final do mundo simulado.

> Dá para usar o próprio Jev para pensar também nas questões resolutivas.

→ Entra na H18: a cada passo, neurônios do Jev decidem que ação disparar, que dado falta e se o problema foi resolvido.

## Chega de votar; testar problemas reais de ponta a ponta (28/11/2026)

> Não vou votar mais nada. As mensagens estão todas legais. Agora é preciso simular problemas reais de ponta a ponta,
> para entender, e ir evoluindo o projeto.

→ Muda a régua (ver o diário). A base passa a ser a memória por sentido (v6m).

## Neurônios também para frases e falas (28/11/2026)

> Se há neurônios ativados para sentimentos e para ações, por que não ter neurônios ativados também para frases, falas e
> conceitos? Dá para fazer isso matematicamente.

→ Virou a hipótese H19. Proposta de partida: um só tipo de unidade para conceito, memória, fala e ação, cada uma com uma
força calculada por relevância (Jev), proximidade (vetor), sintonia de humor, cansaço (usada há pouco) e histórico de
acerto nas situações resolvidas. Fala que passa de um limiar alto pode sair direto, sem o modelo que pensa.

## Conceitos de atendimento, venda e da própria persona (28/11/2026)

> Personalizamos e criamos memórias, e isso ajudou o projeto. No banco de conceitos, podemos fazer versões com memórias
> da persona e com técnicas de venda e atendimento, perspectivas para resolver problemas e respostas a objeções de venda.
> Assim vamos treinando um modelo de atendimento muito bom. O conceito está levando para esse lado.

→ Virou a hipótese H20. Bancos por camada: o geral (v2), um de atendimento (técnicas, caminhos de resolução, objeções e
como responder, cada item com quando se aplica) e um da persona (o que ela viveu e sabe). Medida na simulação de ponta a
ponta, contra o banco geral: problema resolvido, objeção contornada sem mentir, ações indevidas.

## Quando a ferramenta falha, não parar no problema (28/11/2026)

> Quando a IA vai buscar um produto no estoque e dá problema, ela diz "deu um problema aqui" e não fala mais nada. Se tem
> uma coisa que chateia um cliente é apresentar só o problema e parar. O certo é: "Opa, vou puxar aqui certinho para você,
> me dá um momentinho", tentar de novo e, se não der, chamar um humano. Essa destreza de pensamento enriquece muito o
> atendimento.

→ Virou a hipótese H21. O mundo simulado injeta falhas (falha uma vez, falha sempre, demora) e o código conta "problema
apresentado sem saída": avisou do problema sem tentar de novo, sem alternativa, sem voltar depois do "um momentinho" e
sem passar para humano.

## Conceitos tirados do histórico de atendimento de uma empresa (28/11/2026)

> Uma ideia de conceitos treinados no histórico de atendimentos de determinada empresa, para a mente ter o contexto da
> empresa.

→ Virou a hipótese H22. O que se extrai do histórico: produtos e problemas frequentes, objeções e o que as resolveu,
jeito de falar da casa. Os dados de uma empresa nunca entram neste repositório público: aqui fica só a ferramenta,
provada com um histórico inventado.
