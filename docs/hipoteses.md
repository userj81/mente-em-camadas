# Quadro das hipóteses

28/11/2026 · atualizado a cada bateria · a coluna "estado" só muda com dado medido

**Desde 28/11 à noite não há mais votos** ([nova régua](diario/2026-11-28-nova-regua.md)): decide o que o código confere na
simulação de ponta a ponta. Os três juízes de máquina seguem reprovados; placar de juiz na coluna de evidência fica como
registro e não conta como prova. Hipóteses sobre soar como gente ficam sem teste.

| H | Hipótese | Origem | Estado | Evidência até agora | Próximo teste |
| --- | --- | --- | --- | --- | --- |
| H1 | Racional cego ao painel gera discordância que soa mais humana | design | aberta, sinal contra | Racional vendo o painel × cego: 18 × 5 no juiz-v1; 13 × 9 no juiz-v3 | Voto humano |
| H2 | Com o painel à vista, o racional se alinha ao instinto | estudo | não testada | Distância painel-rascunho medida, comparação não feita | Ler a distância nas duas condições da bateria 1 (sem custo) |
| H3 | Emoção basta como instinto | estudo | sem prova | Painel novo × V1: 10 × 13 (juiz-v1, reprovado) | Voto humano |
| H4 | A escala de tempo exagerada é necessária para o vazamento | estudo | não testada | Sem experimento | Variar o atraso artificial (0, 0,3, 1, 3 s) |
| H5 | Mapa de associações pelo Jev rende tanto quanto embeddings | estudo | **sinal a favor** | Neurônios do Jev acendem conceitos pertinentes; por vetor saiu ruído (leitura, sem voto). 0,67 s e US$ 0,00054 por mensagem com 500 neurônios | Gabarito de associações ou voto; efeito na fala (v8) |
| H6 | Sentimento por palavra no banco muda a fala | idealizador (sinapses) | **sem ganho desta forma** | Voto: neurônios (v8) 2 × 8 versão atual. Memória por sentido: acerto de 35% para 81%, fala ainda sem voto | Voto do lote 6 (só memória); H17 |
| H7 | Modelo leve e sem travas soa mais humano | idealizador | aberta, sinais opostos | Juiz-v1 contra (7 × 16); juiz-v3 contra (6 × 17); voto humano a favor (4 × 2); sensibilidade ao instinto a favor (0,41 × 0,24) | Mais votos humanos; repetir com as personas detalhadas |
| H8 | Não saber tudo soa mais humano | idealizador | não testada | Bateria "fora do mundo" pronta, não rodada | Rodar com as três personas |
| H9 | O Jev escolhe o conceito certo melhor que a busca vetorial | idealizador | não testada | Só especificação | Etapa 4: gabarito de atendimento |
| H10 | Sentimento em palavras (voz interior) muda mais a fala que números | idealizador | aberta, sem ganho até agora | Juiz-v3 contra a pauta: voz da mensagem 12 × 11, voz do painel 9 × 14 | Voto humano no lote 2; rodar com as personas |
| H11 | A emoção escolhendo e pesando os fatos da pauta (sem afirmar falso) soa mais humano | leitura externa | não testada | Sem experimento | Pauta neutra × pauta afetiva, com as personas |
| H12 | A memória que colore a leitura da mensagem (transferência) soa mais humano que a memória que só informa | leitura externa | não testada | Sem experimento | Memória informa × memória transfere |
| H13 | Conflito de intenção (disposições opostas, ações incompatíveis, integração obrigatória) gera fala melhor que distância numérica | leitura externa | não testada | Sem experimento | Depois do atendente |
| H14 | Sinapses que aprendem com o uso (reforço, persistência, inibição, limiar) soam mais humanas que ligações fixas | idealizador | em construção | Sem experimento | Conversas longas: ligações fixas × que aprendem |
| H15 | O limite de tamanho da fala deveria depender da persona | voto de 28/11 | não testada | Observado depois do voto: Dalva 4 × 0 pelo limite, Helena 0 × 3 | Limite por persona × limite único |
| H16 | Um banco maior (mais neurônios) melhora o que a mente associa e como resolve | idealizador | sinal a favor na ativação | 2.076 conceitos acendem conceitos mais específicos; com camadas, ao custo de 500 (US$ 0,00059 por mensagem) | Simulação com as camadas |
| H17 | O que acende deve mudar o estado de quem fala sem ser dito em palavras a ele | voto de 28/11 | em construção | Observado depois do voto do lote 5 | Abas só no painel × abas também na fala |
| H18 | Um agente que planeja a solução (modelo, neurônios do Jev ou os dois), com ações executadas, resolve melhor que um modelo único com as mesmas ações | idealizador | **empate em resolução** | Simulação, 13 cenários: Jev em ciclo 13/13, planejador 12/13, modelo único 13/13; camadas resolvem em 2,7 turnos contra 3,9, com 11 s por turno contra 2,3 s. Sem ações: 0/13 | Cenários mais difíceis; mais repetições |
| H19 | Neurônios de fala (e uma só conta de ativação para conceito, memória, fala e ação) respondem mais rápido e mais barato sem resolver pior | idealizador | não testada | Sem experimento | Na simulação: turnos respondidos por fala acesa, resolução, repetição, tempo e custo |
| H20 | Bancos de conceitos de atendimento, venda e da própria persona resolvem mais situações que o banco geral | idealizador | não testada | Banco geral v2 rotulado (2.076 conceitos, US$ 0,046) | Simulação: resolvido, objeção contornada sem mentir, ações indevidas |
| H21 | Diante de falha de ferramenta, avisar, tentar de novo e, se persistir, passar para humano resolve mais e frustra menos que só relatar o problema | idealizador | sinal a favor | Com a regra, zero "um momento" sem voltar e os 3 cenários de falha resolvidos; o modelo único deixou 6 "um momento" sem voltar | Mais repetições |
| H22 | Banco de conceitos tirado do histórico de atendimento de uma empresa resolve mais situações dessa empresa que o banco geral | idealizador | não testada | Sem experimento | Ferramenta provada com histórico inventado; dado real só fora do repositório |

## Decisões de arquitetura já medidas

| Peça | Resultado | Base |
| --- | --- | --- |
| Persona nos dois modelos | Fica | 22 × 1 sobre a V1 (bateria 1); voz de assistente de 17% para 0% |
| Persona detalhada com memórias | Fica | Memória acende em 74% a 78% dos turnos, contra 22% com persona rasa (bateria 2) |
| Pauta no lugar do rascunho | Fica | Cópia do racional de 88% para 50%, cacoete "quer dizer" de até 33% para 0%, sensibilidade de 0,24-0,41 para 0,74 (bateria 3) |
| Comprimento proporcional à excitação | **Fica** | Voto humano: com limite 6 × 4 sem limite (praticamente empate; difere por persona) |

## O que ainda não foi feito do conceito

- O banco de conceitos e as várias cadeias em paralelo ("pensar todas as letras ao mesmo tempo"): só especificado.
- A mente criando memórias do próprio trabalho de atendente.
- O catálogo de situações inteiro: as baterias usaram 10 frases e 4 conversas; atendimento, ironia, gatilho de memória,
  fora do mundo e limite de segurança ainda não rodaram.
- Tempo de resposta: as camadas levam 4,5 a 6 s por turno, contra 1,3 s do controle.
