# Quadro das hipóteses

28/11/2026 · atualizado a cada bateria · a coluna "estado" só muda com dado medido

Até a calibração de 28/11, os placares vinham de juízes de máquina que concordaram com o voto humano em só 35% a 39%
dos pares ([calibração](diario/2026-11-28-calibracao-dos-juizes.md)). Por isso, todo veredito anterior que dependia
só do juiz está marcado como **a rejulgar**.

| H | Hipótese | Origem | Estado | Evidência até agora | Próximo teste |
| --- | --- | --- | --- | --- | --- |
| H1 | Racional cego ao painel gera discordância que soa mais humana | design | a rejulgar | Juiz de máquina: racional vendo o painel ganhou 18 × 5 (bateria 1) | Rejulgar a bateria 1 com o juiz-v3 e voto humano |
| H2 | Com o painel à vista, o racional se alinha ao instinto | estudo | não testada | Distância painel-rascunho medida, comparação não feita | Ler a distância nas duas condições da bateria 1 (sem custo) |
| H3 | Emoção basta como instinto | estudo | a rejulgar | Painel novo × V1: 10 × 13 (ruído) | Rejulgar |
| H4 | A escala de tempo exagerada é necessária para o vazamento | estudo | não testada | Sem experimento | Variar o atraso artificial (0, 0,3, 1, 3 s) |
| H5 | Mapa de associações pelo Jev rende tanto quanto embeddings | estudo | não testada | A documentação do Jev antecipa que perguntas encadeadas vão mal | Etapa 3 do plano |
| H6 | Sentimento por palavra no banco muda a fala | idealizador (sinapses) | não testada | Só especificação | Etapa 3: ablação palavra × memória × nada |
| H7 | Modelo leve e sem travas soa mais humano | idealizador | aberta, com sinal a favor | Juiz de máquina contra (7 × 16); sensibilidade ao instinto a favor (0,41 × 0,24); voto humano a favor (4 × 2) | Rejulgar com juiz-v3 e com as personas detalhadas |
| H8 | Não saber tudo soa mais humano | idealizador | não testada | Bateria "fora do mundo" pronta, não rodada | Rodar com as três personas |
| H9 | O Jev escolhe o conceito certo melhor que a busca vetorial | idealizador | não testada | Só especificação | Etapa 4: gabarito de atendimento |
| H10 | Sentimento em palavras (voz interior) muda mais a fala que números | idealizador | aberta | Voz do painel perdeu; voz da mensagem ganhou do controle e perdeu da pauta (bateria 3, juiz de máquina) | Voto humano no lote 2; rejulgar com juiz-v3; rodar com as personas |

## Decisões de arquitetura já medidas

| Peça | Resultado | Base |
| --- | --- | --- |
| Persona nos dois modelos | Fica | 22 × 1 sobre a V1 (bateria 1); voz de assistente de 17% para 0% |
| Persona detalhada com memórias | Fica | Memória acende em 74% a 78% dos turnos, contra 22% com persona rasa (bateria 2) |
| Pauta no lugar do rascunho | Fica | Cópia do racional de 88% para 50%, cacoete "quer dizer" de até 33% para 0%, sensibilidade de 0,24-0,41 para 0,74 (bateria 3) |
| Comprimento proporcional à excitação | A rejulgar | 19 × 4 com o juiz que preferia fala curta |

## O que ainda não foi feito do conceito

- O banco de conceitos e as várias cadeias em paralelo ("pensar todas as letras ao mesmo tempo"): só especificado.
- A mente criando memórias do próprio trabalho de atendente.
- O catálogo de situações inteiro: as baterias usaram 10 frases e 4 conversas; atendimento, ironia, gatilho de memória,
  fora do mundo e limite de segurança ainda não rodaram.
- Tempo de resposta: as camadas levam 4,5 a 6 s por turno, contra 1,3 s do controle.
