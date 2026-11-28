# Mente em Camadas

> 🚧 **Em desenvolvimento, e em público.** Este repositório ainda não tem código: por enquanto ele guarda o conceito e o
> desenho. Todo o resto vai ser construído aqui, à vista, passo a passo, com erros e mudanças de rumo registrados no
> [diário](docs/diario/).

## A ideia em uma frase

Uma conversa soa mais humana quando a resposta nasce do **conflito** entre duas mentes de velocidades diferentes, e não
da ponderação limpa de um único modelo.

## O problema

Um modelo de linguagem gera texto plausível. Quando queremos que ele "sinta" alguma coisa, pedimos isso no prompt, e a
emoção fica como uma camada de tinta por cima: muda o tom e quase nunca muda o que é dito.

Não é assim que a gente funciona. O que reconhecemos como humano numa fala mora nos **vazamentos**: o rompante, a
hesitação, a frase que sai antes de pensar, a correção logo depois. Eles só aparecem quando partes da mente discordam e
quando uma delas chega antes da outra.

## A proposta

Três papéis, inspirados em ideias conhecidas da psicologia e da neurociência:

| Papel | Inspiração | O que faz |
| --- | --- | --- |
| **Instinto** | Sistema 1 (Kahneman) | Rápido, em probabilidades. Lê a mensagem e devolve um painel: ameaça, afeto, raiva, curiosidade, vontade de responder já |
| **Racional** | Sistema 2 (Kahneman) | Lento, em cadeia de pensamento. Escreve um rascunho de resposta **sem ver** o painel do instinto |
| **Integrador** | Intérprete (Gazzaniga), espaço de trabalho global (Baars) | O único que fala. Vê o rascunho e o painel, nunca o porquê de cada um, e junta os dois numa fala só |

```mermaid
flowchart LR
    M[Mensagem] --> I[Instinto<br/>frações de segundo]
    M --> R[Racional<br/>segundos]
    I -->|painel| X[Integrador]
    R -->|rascunho| X
    I -.->|reflexo| F[Fala]
    X --> F
```

A linha tracejada é o **reflexo** (um "hm", um suspiro, um silêncio), que sai direto para a fala antes de o racional
terminar.

As regras que seguram o desenho:

1. **A discordância é a característica central.** Nada no sistema existe para eliminá-la, só para administrá-la.
2. **O tempo é ingrediente.** O instinto pode falar antes de o racional terminar, e é daí que vem o vazamento.
3. **O racional é cego ao instinto.** Se visse o painel, os dois concordariam por contágio.
4. **O integrador só recebe resultados.** Como não sabe o porquê, racionaliza, como o intérprete de Gazzaniga.
5. **Poucos canais, capacidade limitada.** Só o que vence a competição entra na fala.
6. **O vazamento mexe no tom e na forma, nunca nos fatos.** O sistema pode soar imperfeito, mas não pode afirmar o que
   o racional sabe ser falso.

Não é uma tentativa de criar sentimento ou consciência. É uma **simulação funcional**: a pergunta é se a estrutura, sozinha,
muda a forma como o sistema fala.

## O plano

| Fase | O que entra | Estado |
| --- | --- | --- |
| **Desenho** | Conceito, fundamentos, princípios, critérios de pronto | ✅ [documento de design](docs/design.md) |
| **V1: instinto, razão e integrador** | Os três papéis em texto, reflexo, detector de conflito, modos regulado e rompante | 🔜 próxima |
| **V2: campo associativo** | Cada palavra acende conceitos e abre "abas" na mente (ativação por propagação, memória de trabalho limitada) | ⏳ depois da V1 |
| **Voz e rosto** | Marcas de tom viram voz; o painel vira expressão facial (FACS) | ⏳ depois da V2 |

**A V1 fica pronta quando:** dez frases de teste produzirem painéis claramente diferentes, ao menos uma mostrar rascunho e
instinto discordando com o integrador resolvendo isso de forma visível, e mexer no limite de rompante mudar de fato a
frequência dos rompantes.

## Como acompanhar

- [`docs/design.md`](docs/design.md): o documento de design completo, com fundamentos, papéis, modos de saída e pontos
  em aberto.
- [`docs/diario/`](docs/diario/): o diário de desenvolvimento. Cada passo vira uma entrada datada.
- Issues estão abertas para perguntas, críticas e referências. Críticas ao desenho são especialmente bem-vindas.

## Licença

[MIT](LICENSE).
