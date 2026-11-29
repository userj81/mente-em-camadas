# Quadro das hipóteses

28/11/2026 · atualizado a cada bateria · a coluna "estado" só muda com dado medido

Até a calibração de 28/11, os placares vinham de juízes de máquina que concordaram com o voto humano em só 35% a 39%
dos pares ([calibração](diario/2026-11-28-calibracao-dos-juizes.md)). Por isso, todo veredito anterior que dependia
só do juiz está marcado como **a rejulgar**. As baterias 1 a 4 já foram rejulgadas com o juiz-v3 (critério humano, 65%
de concordância medida dentro da amostra).

| H | Hipótese | Origem | Estado | Evidência até agora | Próximo teste |
| --- | --- | --- | --- | --- | --- |
| H1 | Racional cego ao painel gera discordância que soa mais humana | design | aberta, sinal contra | Racional vendo o painel × cego: 18 × 5 no juiz-v1; 13 × 9 no juiz-v3 | Voto humano |
| H2 | Com o painel à vista, o racional se alinha ao instinto | estudo | não testada | Distância painel-rascunho medida, comparação não feita | Ler a distância nas duas condições da bateria 1 (sem custo) |
| H3 | Emoção basta como instinto | estudo | a rejulgar | Painel novo × V1: 10 × 13 (juiz-v1) | Rejulgar com o juiz-v3 |
| H4 | A escala de tempo exagerada é necessária para o vazamento | estudo | não testada | Sem experimento | Variar o atraso artificial (0, 0,3, 1, 3 s) |
| H5 | Mapa de associações pelo Jev rende tanto quanto embeddings | estudo | não testada | A documentação do Jev antecipa que perguntas encadeadas vão mal | Etapa 3 do plano |
| H6 | Sentimento por palavra no banco muda a fala | idealizador (sinapses) | não testada | Só especificação | Etapa 3: ablação palavra × memória × nada |
| H7 | Modelo leve e sem travas soa mais humano | idealizador | aberta, sinais opostos | Juiz-v1 contra (7 × 16); juiz-v3 contra (6 × 17); voto humano a favor (4 × 2); sensibilidade ao instinto a favor (0,41 × 0,24) | Mais votos humanos; repetir com as personas detalhadas |
| H8 | Não saber tudo soa mais humano | idealizador | não testada | Bateria "fora do mundo" pronta, não rodada | Rodar com as três personas |
| H9 | O Jev escolhe o conceito certo melhor que a busca vetorial | idealizador | não testada | Só especificação | Etapa 4: gabarito de atendimento |
| H10 | Sentimento em palavras (voz interior) muda mais a fala que números | idealizador | aberta, sem ganho até agora | Juiz-v3 contra a pauta: voz da mensagem 12 × 11, voz do painel 9 × 14 | Voto humano no lote 2; rodar com as personas |
| H11 | A emoção escolhendo e pesando os fatos da pauta (sem afirmar falso) soa mais humano | leitura externa | não testada | Sem experimento | Pauta neutra × pauta afetiva, com as personas |
| H12 | A memória que colore a leitura da mensagem (transferência) soa mais humano que a memória que só informa | leitura externa | não testada | Sem experimento | Memória informa × memória transfere |
| H13 | Conflito de intenção (disposições opostas, ações incompatíveis, integração obrigatória) gera fala melhor que distância numérica | leitura externa | não testada | Sem experimento | Depois do atendente |

## Decisões de arquitetura já medidas

| Peça | Resultado | Base |
| --- | --- | --- |
| Persona nos dois modelos | Fica | 22 × 1 sobre a V1 (bateria 1); voz de assistente de 17% para 0% |
| Persona detalhada com memórias | Fica | Memória acende em 74% a 78% dos turnos, contra 22% com persona rasa (bateria 2) |
| Pauta no lugar do rascunho | Fica | Cópia do racional de 88% para 50%, cacoete "quer dizer" de até 33% para 0%, sensibilidade de 0,24-0,41 para 0,74 (bateria 3) |
| Comprimento proporcional à excitação | **Em revisão** | 19 × 4 no juiz-v1, que preferia fala curta; **3 × 20** no juiz-v3, que prefere fala longa. Testar sem o limite e decidir por voto humano |

## O que ainda não foi feito do conceito

- O banco de conceitos e as várias cadeias em paralelo ("pensar todas as letras ao mesmo tempo"): só especificado.
- A mente criando memórias do próprio trabalho de atendente.
- O catálogo de situações inteiro: as baterias usaram 10 frases e 4 conversas; atendimento, ironia, gatilho de memória,
  fora do mundo e limite de segurança ainda não rodaram.
- Tempo de resposta: as camadas levam 4,5 a 6 s por turno, contra 1,3 s do controle.
