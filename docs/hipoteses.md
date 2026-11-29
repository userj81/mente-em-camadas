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
| H13 | Conflito de intenção (disposições opostas, ações incompatíveis, integração obrigatória) gera fala melhor que distância numérica | leitura externa | **confirmada na simulação** | v24 (sem H13) 6/10 × v25 (com H13) 10/10; v25 fez 19/21 (90%) na Dalva e 31/35 (89%) nas 3 personas (0 proibido) contra 21/35 (60%, 4 proibidos) do modelo único | Manter ativa como padrão da mente (v25+) |
| H14 | Sinapses que aprendem com o uso (reforço, persistência, inibição, limiar) soam mais humanas que ligações fixas | idealizador | **sinal a favor (v28 + Elixir)** | v28 (2.076 conceitos em camadas + H14 + H17 + v26): 6/7 (86%) em 2,0 turnos/conv., 0 proibido; motor OTP `elixir_mente/` executa pulso H14 em 50.000 conceitos em 0,092 ms (11,9 MB RAM) | Ligar motor Elixir em ponte online com o Jev |
| H15 | O limite de tamanho da fala deveria depender da persona | voto de 28/11 | não testada | Observado depois do voto: Dalva 4 × 0 pelo limite, Helena 0 × 3 | Limite por persona × limite único |
| H16 | Um banco maior (mais neurônios) melhora o que a mente associa e como resolve | idealizador | **sinal a favor com camadas** | 2.076 conceitos em 2 camadas + H14 + H17 (v28): 6/7 em 2,0 turnos/conv.; escalado até 50.000 nós em 0,092 ms no motor Elixir | Integrar pré-filtro sináptico Elixir antes do Jev |
| H17 | O que acende deve mudar o estado de quem fala sem ser dito em palavras a ele | voto de 28/11 | **sinal a favor (v28)** | Na v28 (`abas_na_fala = false`), 2.076 conceitos modularam o estado sem degradar resolução (6/7, 0 proibido, 2,0 turnos/conv.) | Ablação v28 com e sem `abas_na_fala` |
| H18 | Um agente que planeja a solução (modelo, neurônios do Jev ou os dois), com ações executadas, resolve melhor que um modelo único com as mesmas ações | idealizador | **confirmada (v25 e v26)** | Casos difíceis nas 3 personas (35 conversas): v26 (via rápida + fatos + H13) fez **34/35 (97%)** (21/21 Dalva, 7/7 Caio, 6/7 Helena) × modelo único **21/35 (60%)**; ações proibidas **0 × 4**; "um momento" **0 × 19**; latência 4,3–6,8 s/turno; mesmo custo (~US$ 0,0016/conv.) | Consolidar com mais cenários reais |
| H19 | Neurônios de fala (e uma só conta de ativação para conceito, memória, fala e ação) respondem mais rápido e mais barato sem resolver pior | idealizador | **sinal a favor (v27)** | v27 (filtro `reflexo_ok` + limiar 0,65 sobre v26): 7/7 (100%) nos difíceis em 4,45 s/turno; em sonda relacional o reflexo disparou em 2/3 turnos (`forca` 0,8755 e 0,8153) sem chamar o integrador | Ampliar banco `reflexo_ok` para atendimento |
| H20 | Bancos de conceitos de atendimento, venda e da própria persona resolvem mais situações que o banco geral | idealizador | sem ganho na 1ª rodada | v20: 101 orientações acesas em 35 turnos; 4/7 contra 5/7 da v18; não ajudou no desconto | Mais repetições |
| H21 | Diante de falha de ferramenta, avisar, tentar de novo e, se persistir, passar para humano resolve mais e frustra menos que só relatar o problema | idealizador | **confirmada** | Zero "um momento" sem voltar e 100% de recuperação em c18 nas versões v18, v25, v26, v27, v28 e v29; modelo único falhou 5/5 em c18 | Manter ativa |
| H22 | Banco de conceitos tirado do histórico de atendimento de uma empresa resolve mais situações dessa empresa que o banco geral | idealizador | **validada ponta a ponta (v29)** | Ferramenta mascara e extrai; v29 com `empresa:banco-da-loja.json` acendeu 11 orientações em 10 turnos e resolveu 6/7 (86%) nos casos difíceis (`US$ 0,0018/conv.`) | Histórico real autorizado por uma empresa |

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
