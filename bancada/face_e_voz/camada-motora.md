# Camada motora da face: a área do cérebro que só cuida da expressão

Proposta do idealizador (29/11/2026): assim como o cérebro tem áreas que operam cada função, a mente em camadas deve
ter uma parte dedicada a transformar o que se sente e o que se fala em movimento dos músculos da face. Não é um segundo
cérebro; é uma área especializada, que recebe dos outros módulos e comanda os músculos.

## Por que isso bate com a anatomia

Citado de memória, sem conferência de fonte.

- Os músculos da face recebem ordem de um só ponto de saída, o núcleo do nervo facial, no tronco cerebral.
- Esse ponto recebe **duas vias independentes**: a voluntária, do córtex motor ("faça um sorriso"), e a emocional, de
  estruturas mais antigas ligadas à emoção (o sorriso que escapa). Lesões diferentes derrubam uma e poupam a outra:
  há quem não consiga sorrir a pedido mas sorria de uma piada, e o contrário.
- A fala usa os mesmos músculos da boca por uma terceira entrada, a da articulação.
- Ou seja: três fontes disputam os mesmos músculos, e a face que se vê é o resultado dessa disputa.

É a mesma estrutura do projeto: instinto rápido, racional lento, e um ponto onde os dois se encontram.

## O desenho proposto

```
instinto  ── via emocional (rápida, involuntária) ──┐
racional  ── via voluntária (lenta, mascara) ───────┼──► camada motora ──► músculos (AUs) ──► face e voz
fala      ── via da articulação (boca e ênfase) ────┘        │
                                                             └─ estado próprio: tensão de cada músculo,
                                                                para onde o olho está, quando piscou
```

A camada motora tem três propriedades que a separam de uma simples tabela de conversão:

1. **Estado próprio.** O músculo tem inércia: não salta, sobe e desce no seu tempo. O olhar e a piscada têm memória.
2. **Arbitragem.** Quando duas vias pedem coisas opostas no mesmo músculo, ela resolve. A via voluntária vence nos
   músculos que se controlam bem (boca) e perde nos que não se controlam (testa, pálpebra): é daí que sai o vazamento.
3. **Não pensa.** Não conhece o assunto da conversa. Só recebe sinais e devolve movimento. Por isso pode ser rápida e
   rodar a cada quadro, sem modelo de linguagem.

## O que já existe e o que falta

| Peça | Onde | Estado |
| --- | --- | --- |
| Via emocional (painel → músculos) | `expressao.face_sentida` | feito |
| Via voluntária (máscara pelo controle) | `expressao.mascara`, `face_mostrada` | feito |
| Inércia do músculo | `expressao.passo` | feito |
| Via da articulação (boca, ênfase) | `boca.py`, `vida.py` | feito, boca ainda pela letra |
| Olhar, piscar, micro-movimento | `vida.py` | feito, por turno inteiro |
| **Um módulo só, com estado, que roda quadro a quadro recebendo eventos** | — | falta |
| **Via voluntária com intenção própria** (o racional pede uma face, não só segura a sentida) | — | falta |

Hoje a face de um turno é calculada inteira de uma vez, depois que a fala existe. A camada motora de verdade recebe os
eventos enquanto eles acontecem (contrato em [`contrato-de-eventos.md`](contrato-de-eventos.md)) e mantém a face viva
entre um turno e outro, inclusive enquanto ouve.

## Hipóteses

- **F13.** Uma camada motora com estado contínuo produz face julgada mais natural do que a calculada por turno, com o
  mesmo painel e o mesmo áudio. Teste A e B cego.
- **F14.** Com duas vias separadas, quem assiste distingue sorriso sentido de sorriso educado acima do acaso, sem som.
- **F15.** A face enquanto ouve (reagindo ao instinto antes de haver fala) aumenta a impressão de presença. Teste:
  mesma conversa com e sem reação na escuta.
