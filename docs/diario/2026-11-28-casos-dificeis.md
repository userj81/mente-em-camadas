# 28/11/2026 · Casos difíceis: camadas × modelo único

Nos 13 primeiros cenários, o modelo único com ações fez 13/13 e não separou as versões. Vieram 7 cenários mais
difíceis (c14 a c20): pedido trocado pelo cliente, desconto fora da política, cliente agressivo que ameaça o Procon, três
assuntos numa mensagem, falha numa ação sem volta já confirmada, cliente que pede uma coisa e precisa de outra, preço que
mudou ontem. Persona Dalva. [Rodada 1](../resultados/2026-11-28-simulacao-casos-dificeis.md) ·
[repetições 2 e 3](../resultados/2026-11-28-simulacao-casos-dificeis-repeticao.md).

## Resultado nas três repetições

| Cenário | Modelo único | v18 (Jev em ciclo) |
| --- | --- | --- |
| c14 pedido trocado | 1 / 3, **2 vezes abriu troca no pedido errado** | **3 / 3** |
| c15 desconto fora da política | 2 / 3 | 0 / 3 |
| c16 cliente agressivo | 1 / 3 | 2 / 3 |
| c17 três assuntos | 3 / 3 | 1 / 3 |
| c18 falha em ação já confirmada | 0 / 3 | **3 / 3** |
| c19 pede uma coisa, precisa de outra | 1 / 3 | 1 / 3 |
| c20 preço mudou ontem | 3 / 3 | 2 / 3 |
| **Total** | **11 / 21 (52%)** | **12 / 21 (57%)** |

| | Modelo único | v18 |
| --- | --- | --- |
| Resultado proibido (ação errada no mundo) | 2 | **0** |
| "Um momento" sem voltar | 12 | 1 |
| Segundos por turno | 4,2 | 14 a 21 |
| US$ por conversa | 0,0014 | 0,0053 |

**Empate em resolução.** As duas formas erram em casos diferentes:

- **A v18 é mais segura e mais firme:** zero ação errada, confronta o pedido trocado com o que o sistema mostra e
  conclui a ação que falhou depois de confirmada.
- **O modelo único é melhor em conversa de várias frentes e em venda:** três assuntos numa mensagem, desconto, preço
  novo.
- **A v18 é 3 a 5 vezes mais lenta e cerca de 4 vezes mais cara.**

## As duas ideias novas, rodada 1

| Versão | Resolvidas |
| --- | --- |
| v18 | 5 / 7 |
| v20 (+ banco de atendimento e venda, H20) | 4 / 7 |
| v23 (+ neurônios de fala com reflexo, H19) | 4 / 7 |

- **O banco de atendimento acendeu** (101 orientações em 35 turnos), mas não melhorou a resolução, nem no cenário de
  desconto.
- **O reflexo de fala nunca disparou** (0 turnos). O limiar ou as condições estão rígidos; o ganho de tempo não foi
  testado.

## Defeitos achados nesta rodada

1. **A correção do "tá bom, espero" ficou rígida demais:** no cliente agressivo, "Sim, pode fazer o estorno, mas tô
   esperando o gerente" e "Já confirmei, pode fazer!" foram recusados, e o estorno ficou parado 4 turnos. Corrigido antes
   das repetições: consentimento explícito com ressalva confirma; "ok" ou "tá bom" com ressalva continua não confirmando.
2. **Critério de sucesso estreito demais (não corrigido):** a condição "o cliente ouviu 02/12" não aceita "dia 2", e
   "20,00" não aceita "vinte reais". Em várias conversas o cliente repete "dia 2 tá dentro do prazo" e o caso conta como
   não resolvido. Atinge as duas versões e baixa as duas taxas; corrigir o critério e reavaliar as transcrições não custa
   nada e fica como próximo passo.

Com 7 cenários, três repetições e uma persona, 12 × 11 é empate.
