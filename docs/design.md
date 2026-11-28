# Mente Artificial em Camadas: Documento de Design

28/11/2026 · versão 0.1 · escrito em conversa com o Claude

## Intenção e por quê

O projeto quer provar que uma conversa soa mais humana quando a resposta nasce do **conflito** entre duas mentes de velocidades diferentes, e não da ponderação limpa de um único modelo.

Hoje, um modelo de linguagem gera texto plausível e a emoção é pedida por prompt, como uma camada de tinta por cima. Aqui, um sistema **instintivo** (rápido, em probabilidades) e um **racional** (lento, em cadeia de pensamento) trabalham ao mesmo tempo, sem se ver, e um terceiro agente, o **integrador**, é o único que fala.

O que reconhecemos como humano mora nos vazamentos: o rompante, a hesitação, a expressão que escapa antes do controle. Eles só existem se as partes discordam e se uma chega antes da outra, por isso a discordância é o centro do projeto e não um defeito a corrigir.

O foco é a **estrutura** que afeta o raciocínio e, por consequência, a fala. Rosto e voz ficam para depois, mas o desenho já deixa o lugar deles.

## Fundamentos científicos

Cada decisão do desenho se apoia em um conceito conhecido da psicologia ou da neurociência; a tabela diz qual e onde ele entra no projeto.

| Conceito | Quem | A ideia | Onde entra |
| --- | --- | --- | --- |
| Mente modular e sociedade da mente | Fodor; Minsky | A mente é feita de módulos ou agentes especializados e semi-autônomos | Separar instinto, razão e integrador |
| Dois sistemas de pensamento | Kahneman | Um sistema rápido e intuitivo e outro lento e analítico, que podem divergir | Instinto = Sistema 1; racional = Sistema 2 |
| Espaço de trabalho global | Baars; Dehaene | Processos inconscientes competem e o vencedor é transmitido ao resto do cérebro | O integrador transmite o que sai; na V2, as abas competem |
| Intérprete | Gazzaniga | Em pacientes de cérebro dividido, o lado da fala inventa explicações para ações que não originou | O integrador só vê resultados, nunca o porquê, e racionaliza |
| Marcador somático | Damasio | A emoção participa da decisão; sem ela, decide-se pior | O instinto afeta o raciocínio e a fala |
| Vazamento emocional | Ekman; Freud (ato falho) | A emoção escapa antes do controle: microexpressão, lapso | Camada de reflexo e modo rompante |
| Reavaliação emocional | Gross | Reinterpretar a situação muda a emoção sentida | Passo que devolve o conflito ao racional |
| Ativação por propagação | Collins e Loftus (1975) | Cada conceito ativado espalha ativação aos vizinhos e ela decai com o tempo | V2: campo associativo |
| Memória de trabalho limitada | Cowan | Cerca de quatro itens ficam em foco ao mesmo tempo | V2: limite de abas em foco |
| FACS | Ekman e Friesen | O rosto descrito em unidades de ação (sobrancelha, boca, nariz) | Rosto, depois da V2 |

Os resumos acima foram escritos de memória e ainda não têm as fontes primárias citadas; confira antes de usar em trabalho formal. Referências completas vão entrar aqui ao longo do projeto. A TypeSafe descreve o Jev como um modelo "System One", o que casa com o Sistema 1 de Kahneman ([guia do Jev no OpenRouter](https://openrouter.ai/docs/guides/community/jev)).

## Objetivos, não-objetivos e anti-objetivos

O sucesso é uma fala cujo conteúdo e tom mudam de verdade por causa do estado do instinto, com discordância observável entre as duas mentes.

**Objetivos**

- A fala muda de tom e de conteúdo conforme o painel do instinto.
- A discordância entre instinto e razão acontece de verdade, porque o racional não vê o painel.
- Os vazamentos (rompante, hesitação, autocorreção) são controlados por um limite ajustável.
- A estrutura cresce para a V2, o rosto e a voz sem ser refeita.

**Não-objetivos**

- Reproduzir o cérebro região por região. As regiões inspiram os papéis, não são copiadas.
- Sentimento ou consciência reais. É uma simulação funcional.
- Rosto, voz e corpo físico nas duas primeiras versões.
- Otimizar custo e latência finais, que ficam para a análise técnica.

**Anti-objetivos** (o que seria fracasso mesmo que tudo funcionasse)

- O instinto virar enfeite: um tom aplicado por cima sem mudar o que é dito.
- Rompantes em excesso, que tornam a conversa cansativa.
- Emoção sem causa: a reação não ter ligação clara com a frase recebida.
- Usar a emoção como desculpa para errar fatos ou esconder erro do racional.

## Princípios de design

Seis regras derivadas da ciência guiam todas as escolhas; quando duas opções técnicas empatam, vale a que respeita mais princípios.

1. **A discordância é a característica central.** Nenhum passo existe para eliminá-la, apenas para administrá-la (Kahneman, Ekman).
2. **O tempo é ingrediente.** O instinto responde em frações de segundo e pode emitir algo antes de o racional terminar; é essa diferença que cria o vazamento.
3. **O racional é cego ao painel do instinto.** Se ele o visse, os dois concordariam por contágio. O instinto chega a ele só pelo integrador e, depois, por reavaliação (Gross).
4. **O integrador só recebe resultados.** Vê o rascunho e o painel, nunca a cadeia de pensamento nem o porquê do instinto, e por isso racionaliza (Gazzaniga).
5. **Poucos canais, com capacidade limitada.** Só o que vence a competição entra na fala (espaço de trabalho global, Cowan).
6. **O vazamento afeta o tom e a forma, nunca os fatos.** O sistema pode soar humano e imperfeito sem afirmar o que o racional sabe ser falso.

## Versão 1: instinto, razão e integrador

A V1 prova a tese em texto, com três papéis: o instinto e o racional correm em paralelo, sem se ver, e o integrador é o único que fala.

```mermaid
flowchart LR
    M[Mensagem + histórico] --> I[Instinto · Jev<br/>painel de probabilidades]
    M --> R[Racional · LLM<br/>rascunho + confiança]
    I --> RF[Reflexo<br/>regras fixas]
    RF -.->|antes de tudo| F[Fala]
    I -->|painel| C[Detector de conflito · Jev]
    R -->|rascunho| C
    I -->|painel| X[Integrador · LLM]
    R -->|rascunho| X
    C -->|nota de conflito| X
    X -->|portão: regulado / rompante / reavaliação| F
```

A linha tracejada é o reflexo, que vai direto à fala antes de o racional terminar. O integrador só vê o resultado dos outros, nunca o raciocínio.

### Os papéis

| Papel | O que é | O que vê | O que produz | Velocidade |
| --- | --- | --- | --- | --- |
| Instinto | Jev, modelo de decisão que devolve probabilidades | Mensagem e histórico | Painel de probabilidades | Frações de segundo |
| Racional | LLM forte e rápido, com cadeia de pensamento | Mensagem e histórico, não o painel | Rascunho de resposta e confiança | Segundos |
| Reflexo | Regras fixas, sem modelo | Painel | Marca curta imediata: suspiro, "hm", silêncio | Imediato |
| Detector de conflito | Jev de novo | Rascunho e painel | Nota de conflito | Frações de segundo |
| Integrador | LLM | Rascunho, painel, nota de conflito e modo | Fala final com marcas de tom | Segundos |

### Painel do instinto (proposta, a calibrar)

- **Sim ou não:** ameaça, raiva, afeto, curiosidade, vergonha, vontade de provocar, vontade de responder já.
- **Escolha de reflexo:** silêncio, riso, suspiro, pergunta, ataque, acolher.
- **Escalas de 1 a 5:** valência (negativo a positivo) e excitação (calmo a agitado).

### Portão e modos de saída

- **Regulado (padrão):** o integrador reescreve o rascunho e só ajusta o tom conforme o painel.
- **Rompante:** se a urgência do instinto passa do limite θ e há conflito, a frase nasce do instinto e o racional só consegue corrigir depois, com uma autocorreção.
- **Reavaliação (opcional):** o conflito volta ao racional para uma revisão curta, como a regulação emocional humana.

### Como a fala é verbalizada

O painel vira forma por regras fixas, e o integrador as aplica ao texto do rascunho.

| Sinal do painel | Efeito na fala |
| --- | --- |
| Excitação alta | Frases curtas e ênfase em maiúsculas |
| Valência baixa | Pausas, reticências, frases que ficam no meio |
| Vergonha alta | Hesitação e autocorreção |
| Afeto alto | Frases mais longas e calorosas |
| Reflexo escolhido | Sai antes de tudo, como reação não verbal |

Os vazamentos permitidos são o rompante, a hesitação, a autocorreção, a frase interrompida, o silêncio e a reação não verbal. Em texto, as marcas de tom aparecem como indicações entre colchetes. Na voz, futura, viram as tags de áudio do ElevenLabs, como `[sighs]` e `[whispers]` ([documentação](https://elevenlabs.io/blog/v3-audiotags)).

### Pronto quando

- Dez frases de teste produzem painéis claramente diferentes entre si.
- Em ao menos uma, rascunho e instinto discordam e o integrador resolve de modo visível.
- Mudar o limite θ muda a frequência dos rompantes.

## Versão 2: campo associativo (as abas na mente)

A V2 acrescenta, antes das duas mentes, um campo associativo em que cada palavra acende conceitos e abre "abas" que alimentam o instinto e o integrador.

```mermaid
flowchart LR
    M[Mensagem] --> L[Leitura palavra por palavra]
    L --> P[Propagação de ativação<br/>mapa de associações]
    MEM[(Memória do personagem)] --> P
    P --> D[Decaimento e limiar]
    D --> A[Abas abertas]
    A --> Q[Competição<br/>~4 abas em foco]
    Q -->|abas em foco| I[Instinto]
    Q -->|abas em foco| X[Integrador]
    M --> R[Racional · igual à V1]
    I --> X
    R --> X
    X --> F[Fala]
```

O destaque é a parte nova: cada palavra espalha ativação, abre abas e só as mais fortes seguem para o instinto e o integrador. O racional continua como na V1.

### Como funciona

- **Leitura palavra por palavra.** Mesmo que o texto chegue inteiro, o sistema o lê em sequência, simulando a escuta.
- **Propagação.** Cada palavra injeta ativação no seu conceito, que se espalha aos vizinhos conforme a força da associação.
- **Decaimento e limiar.** A cada tique tudo perde força; o que passa do limiar abre uma aba.
- **Competição.** Cerca de quatro abas ficam em foco; as outras continuam acesas ao fundo, sem foco.

### Peças novas

| Peça | O que é | Observação |
| --- | --- | --- |
| Mapa de associações | Rede de conceitos e força de cada ligação | Pode vir de embeddings ou de perguntas ao Jev; a escolha fica para a análise técnica |
| Memória do personagem | Lembranças com etiqueta emocional | Sem ela, as abas ficam genéricas e impessoais |
| Relógio de leitura | Tiques entre palavras e taxa de decaimento | Define o ritmo da "escuta" |

### Como se acopla à V1

- As abas em foco entram no painel do instinto: uma lembrança dispara um sentimento.
- Elas entram também no integrador, que é a origem dos desvios, como o "falando nisso...".
- O racional continua cego ao painel; se ele vê as abas é uma decisão em aberto.
- A V1 não muda: a V2 é uma fase nova antes das duas mentes.

### Pronto quando

- Duas frases com palavras diferentes e tema vizinho abrem abas parecidas.
- Uma aba com carga emocional muda o painel do instinto em relação à V1 para a mesma frase.
- O sistema produz ao menos um desvio de assunto que se explica por uma aba.

## Decisões provisórias

Sete escolhas deste documento foram tomadas para fechar o desenho e ainda não foram testadas; qualquer uma pode mudar quando a V1 rodar.

| Decisão | Escolha | Motivo |
| --- | --- | --- |
| O racional vê o painel? | Não, é cego a ele | Sem isso os dois concordariam por contágio e a discordância não seria real |
| Quando o instinto vence | Modo regulado por padrão e rompante acima de um limite θ alto | Simula o impulso de verdade sem tornar a conversa cansativa |
| Quem detecta o conflito | O próprio Jev, em uma segunda chamada | É rápido e barato, e já devolve probabilidades |
| Camada de reflexo | Regras fixas, sem modelo | Precisa sair na hora, antes do racional |
| Perguntas do painel | As sete de sim ou não, a escolha de reflexo e as duas escalas | Cobre impulso, medo, afeto e tom; será calibrada com frases de teste |
| Reavaliação | Opcional, fora do caminho principal | Imita a regulação emocional, mas custa tempo extra |
| Voz e rosto | Depois da V2 | O foco desta etapa é a estrutura |

## Pontos abertos e análise técnica

O que falta decidir é pouco e quase todo ajustável por teste; a execução técnica é a próxima etapa.

**Pontos abertos de design**

- **Urgência e limite θ:** qual pergunta ou combinação do painel mede a urgência, e qual valor de θ dá a frequência certa de rompantes.
- **Abas e racional:** na V2, o racional vê as abas abertas ou continua cego a tudo que é afetivo?
- **Humor persistente:** um estado interno que sobrevive entre mensagens e decai com o tempo não está na V1 nem na V2; precisa de uma versão própria ou de entrar na V2.
- **Calibração do painel:** risco de o painel ficar sempre no meio; exige frases de teste variadas.
- **Personagem:** quem é o sistema (idade, história, voz de escrita) e quais memórias ele tem na V2.

**Itens a verificar na execução**

- O formato exato das chamadas do Jev: o caminho da API de decisões traz "alpha", então pode mudar.
- Se o Jev aguenta muitas perguntas por chamada (usado na V2 para associações), ponto ainda não testado.
- Se as tags de áudio do ElevenLabs funcionam bem em português e com a voz escolhida.

**Fica para a análise técnica de execução**

Chamadas paralelas e latência, escolha dos modelos, custo por conversa, armazenamento das memórias e do estado, e a forma como o texto é enviado à voz.
