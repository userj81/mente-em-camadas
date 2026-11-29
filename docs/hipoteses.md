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
| H14 | Sinapses que aprendem com o uso (reforço, persistência, inibição, limiar) soam mais humanas que ligações fixas | idealizador | **confirmada na recuperação em conversas longas; neutra em atendimento curto (1–2 turnos); fala em aberto** | Em `testes/longas.json` (15 turnos, 28 retornos indiretos, US$ 0,00): Hebb calibrado (`p=0,0, g=0,50`) saltou de **13/28 (46%, Jaccard 0,0721)** para **17/28 (61%, Jaccard 0,1128, +56%)**. Em 10 cenários inéditos curtos `c26..c35` (3 personas × 3 reps = 90×90 conv., média 1,55 turnos): `v30` com sinapses empatou com `v26` sem sinapses (**87/90 = 96,7% × 88/90 = 97,8%**, 0×0 proibido) | Testar efeito na fala em conversas longas com régua humana |
| H15 | O limite de tamanho da fala deveria depender da persona | voto de 28/11 | não testada | Observado depois do voto: Dalva 4 × 0 pelo limite, Helena 0 × 3 | Limite por persona × limite único |
| H16 | Um banco maior (mais neurônios) melhora o que a mente associa e como resolve | idealizador | **engenharia validada em escala; ganho causal em resolução não isolado** | 2.076 conceitos via ponte Elixir → 1 chamada Jev (v30/v32): 15/15 em `c21..c25` (4,7 s/turno) e 50.000 nós em 0,092 ms na BEAM; falta ablação de tamanho `2k × 10k` na recuperação | Ablação banco 2k × 10k em `longas.json` |
| H17 | O que acende deve mudar o estado de quem fala sem ser dito em palavras a ele | voto de 28/11 | **sem degradação na v28/v30/v32; ablação direta pendente** | Com `abas_na_fala = false`, 2.076 conceitos entraram no estado sem prejudicar a resolução (v30: 25/25; v32: 15/15), mas sem ablação `true × false` na mesma versão | Ablação direta `true × false` |
| H18 | Um agente que planeja a solução (modelo, neurônios do Jev ou os dois), com ações executadas, resolve melhor que um modelo único com as mesmas ações | idealizador | **confirmada (inclusive em 10 inéditos congelados `c26..c35` e ablação pura `v32`)** | Difíceis `c14..c20` (3 personas): v26 **34/35 (97%)** × controle **21/35 (60%)** (proibidos 0 × 4). Ablação sem `_acao_complementar` (`v32` em `c21..c25`): **15/15 (100%)**, 1,60 turno/conv. **Bateria cega congelada `c26..c35` (3 personas × 3 reps = 270 conv., sem tocar no planejador):** v26 **88/90 (97,8%, 0 proibido, 0 momento)** e v30 **87/90 (96,7%, 0 proibido, 1 momento)** × controle **84/90 (93,3%, 3 proibidos, 1 sem confirmar, 42 "um momento")** | Consolidada |
| H19 | Neurônios de fala (e uma só conta de ativação para conceito, memória, fala e ação) respondem mais rápido e mais barato sem resolver pior | idealizador | **sinal a favor (v27)** | v27 (filtro `reflexo_ok` + limiar 0,65 sobre v26): 7/7 (100%) nos difíceis em 4,45 s/turno; em sonda relacional o reflexo disparou em 2/3 turnos (`forca` 0,8755 e 0,8153) sem chamar o integrador | Ampliar banco `reflexo_ok` para atendimento |
| H20 | Bancos de conceitos de atendimento, venda e da própria persona resolvem mais situações que o banco geral | idealizador | sem ganho na 1ª rodada | v20: 101 orientações acesas em 35 turnos; 4/7 contra 5/7 da v18; não ajudou no desconto | Mais repetições |
| H21 | Diante de falha de ferramenta, avisar, tentar de novo e, se persistir, passar para humano resolve mais e frustra menos que só relatar o problema | idealizador | **confirmada** | Zero "um momento" sem voltar e 100% de recuperação em todas as falhas injetadas (`c11..c13`, `c18`, `c22`) na v26 e na v30 (7 falhas na bateria completa, 0 sem saída) | Manter ativa |
| H22 | Banco de conceitos tirado do histórico de atendimento de uma empresa resolve mais situações dessa empresa que o banco geral | idealizador | **confirmada (v29 blindada)** | Com a invariante `consultar_pedido` antes de `abrir_troca`, a v29 (`empresa:banco-da-loja.json`) fez **7/7 (100%)** nos casos difíceis (`0` proibidos, 11 orientações acesas, 5,76 s/turno) | Histórico real autorizado por uma empresa |
| H23 | Externalizar conceitos/sinapses (Elixir), decisão (Jev), travas (Executor) e conflito (H13) permite que um modelo pequeno e muito barato supere um modelo maior sozinho | idealizador | **confirmada em simetria total `12B × 12B` nas 3 personas (`+65 pp`)** | 3 personas × 3 repetições em `c14..c20` (`63 × 63` conv.): `v31` (`mistral-nemo` 12B nas camadas) fez **52/63 (82,5%: Dalva 16/21, Caio 19/21, Helena 17/21), 0 proibidos, 0 sem confirmar, 2 "um momento"** × `controle-acoes-nemo` (mesmo 12B sozinho) **11/63 (17,5%: Dalva 3/21, Caio 3/21, Helena 5/21), 6 proibidos, 1 sem confirmar, 44 "um momento"** — ganho causal puro de **+65,0 pp (4,7×)** | Testar modelos locais 7B–8B |
| H24 | A arquitetura Mente em Camadas (Elixir + Jev + Executor + H13) generaliza para agentes de modo geral fora do atendimento de varejo | idealizador | **confirmada no Domínio 2 (Ops/DevOps)** | Benchmark `mente/dominio_ops.py` em 5 cenários de produção (serviço trocado, pressão por rollback, engenharia social citando CTO, timeout de observabilidade e desistência): camadas **4/5 (80%)** com **0 ações proibidas** × modelo único **1/5 (20%)** (custo total US$ 0,0092) | Expandir catálogo Ops e testar 3º domínio |
| H25 | Memória episódica persistente em disco (`:dets` no Elixir) permite que a mente lembre de sessões anteriores em `< 1 ms` mesmo com histórico de conversa vazio | idealizador | **confirmada ao vivo** | Teste cross-sessão com `memoria_episodica = true` sobre `v30`: Sessão 2 iniciou com histórico 100% vazio e a mente lembrou imediatamente o pedido (`P-1001`), produto (`liquidificador`), valor (`R$ 189,90`) e estado (`troca aberta`) da Sessão 1 (US$ 0,00074) | Integrar consolidação automática ao fim de toda conversa |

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
