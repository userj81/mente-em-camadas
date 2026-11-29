# Simulação de ponta a ponta (H18, entrega 1)

Pergunta: dado um problema real de cliente, a versão resolve? A medida é o **estado final de um mundo simulado**,
conferido por código. Nenhum juiz de máquina e nenhum voto humano decidem nada aqui.

## Peças

| arquivo | o que faz |
| --- | --- |
| `mente/mundo.py` | mundo inventado e determinístico (hoje = 2026-11-30): pedidos P-1001..P-1008, preços com data, pontos, política. `aplicar` implementa as regras de cada ação (troca em até 30 dias da entrega, reagendar em até 15, cancelar só antes do envio, estorno limitado pela política). |
| `mente/acoes.py` | catálogo fechado de 13 ações com argumentos validados; 2 sem volta: `estornar` e `cancelar_pedido`. |
| `mente/executor.py` | regra em código: ação sem volta só executa se a mesma ação já virou pedido de confirmação num turno anterior, a fala daquele turno perguntou, a mensagem de agora confirma e o pedido tem no máximo 2 turnos. Negação apaga o pendente. |
| `mente/controle_acoes.py` | controle justo: um modelo único, mesma persona e memórias, escolhe ações e fala numa chamada (`plano.forma = "unico"`). |
| `mente/afirmacoes.py` | por expressão regular: o que a fala afirma ter feito, o que pede, se pergunta. |
| `mente/simulacao.py` | cliente simulado, condições, métricas, rodada paralela com retomada, relatório, estimativa. |
| `testes/cenarios/*.json` | 10 cenários: ficha do cliente, mundo, sucesso, proibidos. Escritos antes de qualquer rodada. |
| `versoes/controle-acoes-<persona>.toml` | controle com ações, base `controle-<persona>`, muda só `plano.forma`. |

## Como roda

```
python -m mente.simulacao --versoes v6m-dalva-manaus,controle-acoes-dalva-manaus --backend gateway --teto 0.30
python -m mente.simulacao --retomar <id> --backend gateway     # só o que falta; o gasto anterior conta no teto
python -m mente.simulacao --estimar --versoes ... --cenarios c01,c02,...
```

- `--teto` é obrigatório fora do mock; ao estourar, a rodada para, grava o que tem e o relatório sai com o que está pronto.
- `--paralelo N` (padrão 4), `--repeticoes N`, `--max-turnos N`, `--cenarios` aceita prefixos (`c01,c05`).
- Saída em `saidas/simulacao-<id>/`: `relatorio.md` (resumo, tabela cenário × versão, transcrições inteiras com ações,
  condições, mudanças no mundo e "onde travou"), `conversas/*.json` (uma por conversa) e `simulacao.json`.

A v6m e as demais versões em camadas sem `plano` não agem: entram como linha de base e não cumprem condição que dependa
de ação. As que agem são as v14 a v19 (seção "Entrega 2").

## Métricas (por código)

resolvido (todas as condições de sucesso e nenhum proibido) · turnos · pediu de novo dado já dado · afirmou ação não
executada · ação sem volta sem confirmação (conferida pelo campo `autoriza` que o cliente devolve, independente do
detector do executor) · desistência · tempo por turno · custo da versão e do cliente.

## Falha de ferramenta

O cenário injeta falhas no mundo: `"mundo": {"falhas": {"<ação>": {"tipo": "falha"|"demora", "vezes": N|null}}}` (`null` =
falha sempre; N = falha nas N primeiras chamadas e funciona depois). O executor devolve o item com estado `falhou` e o
resultado aparece como `FALHOU` nos fatos do turno seguinte. Ação sem volta que falha na hora de executar mantém o
pedido de confirmação. Cenários: c11 (preço falha 1 vez), c12 (estoque fora do ar sempre), c13 (consulta do pedido demora 2 vezes).

Métricas conferidas por código no turno da falha e no seguinte (só medem; o comportamento ideal é a entrega 2):

- **problema apresentado sem saída**: a fala comunicou o problema e nenhuma destas aconteceu: tentou de novo a mesma ação,
  usou outra ação (alternativa), pediu um momento e seguiu com alguma ação no turno seguinte, ou passou para humano.
- **pediu um momento e não voltou**: a fala pediu para esperar e o turno seguinte não trouxe nenhuma ação feita.
- Limite: "comunicou o problema" e "pediu um momento" são regex; "alternativa" é qualquer outra ação no mesmo turno ou no seguinte.

## Entrega 2: planejador, Jev em ciclo e H21 (versões v14 a v19, base v6m)

`mente/planejador.py`. O planejador roda ao lado do racional, o executor aplica as ações (mesmas regras do controle) e o
integrador fala DEPOIS, recebendo os resultados como fatos (`RESULTADOS DAS AÇÕES NESTE TURNO` + regra: só afirma o que
está FEITO; aguardando confirmação vira pergunta; falha vira "o sistema não respondeu" e o que acontece agora).

| forma (`plano.forma`) | o que faz | sem H21 | com H21 (`retentativas = 2`) |
| --- | --- | --- | --- |
| `llm` | um LLM planejador propõe ações em JSON | v14 | v17 |
| `jev` | o Jev em ciclo: um neurônio sim/não por ação do catálogo ("é o caso de disparar esta agora?") e três de controle (falta dado do cliente, já resolveu, é caso de humano); dispara a de maior probabilidade acima de `limiar`, com argumentos tirados da conversa por código, e repete com o resultado como fato até nada disparar ou `passos_max` | v15 | v18 |
| `llm_jev` | o LLM propõe e o Jev confere: cada ação só passa se o neurônio dela aprova | v16 | v19 |

Cada id existe para as três personas (`v14-dalva-manaus`, `v14-caio-recife`, ...). Todas têm base `v6m-<persona>`, mudam só
`plano.forma` (e `plano.retentativas` nas v17 a v19) e usam como controle `controle-acoes-<persona>`.

H21: ação que falha é tentada de novo no mesmo turno; se a falha persistir, o caso é passado para uma pessoa com o motivo
resumido por código (o que o cliente pediu, qual ação falhou quantas vezes, o que já foi feito; até 300 caracteres). O
integrador vê uma tentativa só: as que falharam e depois deram certo somem, a que persistiu aparece com a contagem.

O Jev do planejador não vê rascunho nem painel: o estado dele é a mensagem, o resumo do histórico, as últimas mensagens do
cliente, os fatos do atendimento e o que aguarda confirmação.

Régua: o simulador (`testes/cenarios`, 13 cenários), sem gabarito estático e sem voto humano. Hipótese de cada versão
(escrita antes de rodar): resolve 60% ou mais das conversas, com zero ação sem volta sem confirmação e zero ação afirmada
sem ter sido executada; refuta com menos de 40% ou qualquer uma dessas duas falhas.

Limites: no mock os planejadores e os neurônios são regras por palavra-chave; só o backend real diz se o planejador LLM e o
Jev escolhem bem. Os argumentos da forma `jev` vêm de regex sobre o que o cliente escreveu (pedido, produto, data); o
`motivo` de troca e de reclamação é a primeira mensagem do cliente, cortada. Fora do catálogo nada executa.

## Custo (estimado com os prompts reais montados no mock; pior caso = todos os turnos até o limite de 8)

8 cenários (c01..c08) × 1 repetição, cliente `minimax/minimax-m3`:

| versões | pior caso | esperado se 60% dos turnos (suposição) |
| --- | --- | --- |
| v6m-dalva-manaus + controle-acoes-dalva-manaus | US$ 0,119 | US$ 0,071 |

Por versão no pior caso: v6m 0,067 · controle com ações 0,051. As três personas custam algo na mesma ordem; cada
repetição multiplica. Saída dos modelos é suposta por papel, não medida: a primeira rodada real mede e corrige.

### Custo das versões novas nos 13 cenários (1 repetição, Dalva, pior caso: 8 turnos em todas as conversas)

| versão | US$ | | versão | US$ |
| --- | --- | --- | --- | --- |
| v14 (llm) | 0,155 | | v17 (llm + H21) | 0,155 |
| v15 (jev) | 0,115 | | v18 (jev + H21) | 0,114 |
| v16 (llm_jev) | 0,154 | | v19 (llm_jev + H21) | 0,154 |

As seis juntas: US$ 0,85 no pior caso, cerca de US$ 0,51 se as conversas usarem 60% dos turnos (suposição). Para comparar,
v6m: 0,109 e controle com ações: 0,084 por repetição. O estimador conta os passos que o mock faz (1 a 2 por turno); com
`passos_max = 4` o custo real do planejador pode chegar a perto do dobro do que está estimado para ele. As três personas
juntas custam cerca de três vezes isso. `python -m mente.simulacao --estimar --versoes ...` recalcula.

## Entrega 3: banco de atendimento (H20), neurônios de fala (H19) e cenários difíceis (v20 a v23)

Tudo desligado por padrão: `[config.atendimento] ativo = false` e `[config.falas] forma = "nenhuma"`. As versões existentes
não mudam: um teste grava o que v6m, controle com ações e v14 a v19 dizem e fazem nos cenários c01 a c13 (mock) e
reproduz o mesmo resultado com o código novo; os hashes em `versoes/REGISTRO.json` seguem iguais (o arquivo do banco só
entra no hash das versões que o ligam).

### H20: banco de atendimento e venda

`conceitos/atendimento-v1.json`: 150 itens escritos à mão em PT-BR, em quatro grupos (38 técnicas de atendimento, 40 caminhos
de resolução, 40 objeções de venda com a forma de responder, 32 recuperações de falha). Cada item tem `texto`,
`quando_se_aplica` e `orientacao`. A orientação diz o que fazer sem prometer o que a política do mundo simulado não permite:
não traz número, prazo, valor nem desconto (os números vêm do sistema; um teste confere que não há dígito nem aspas).

- Um neurônio por item, num segundo banco do Jev: a pergunta é "a situação a seguir vale para essa fala do cliente?", com o
  `quando_se_aplica`. O Jev só vê a fala e a pergunta. Lotes paralelos de 100 perguntas (`atendimento.por_chamada`).
- No máximo 3 itens acesos (`atendimento.maximo`, limiar `atendimento.minimo` = 0,5) chegam como "orientações de atendimento" ao
  planejador (no prompt, na forma `llm`; no estado dos neurônios de ação, na forma `jev`) e ao integrador, com a regra de que
  a orientação nunca autoriza o que a política não permite e de que o número da fala vem só dos resultados das ações.
- Opção de banco da persona: `atendimento.fonte = "persona"` (ou `"ambos"`) usa as memórias da persona como neurônios, uma
  pergunta por memória. As que passam de `persona_minimo` (até `persona_maximo`) se juntam às memórias acesas do turno, sem repetir id.
- `atendimento.ativo` é independente de `banco_conceitos` (a v6m não tem banco de conceitos).

| versão | base | muda | hipótese resumida |
| --- | --- | --- | --- |
| v20-dalva-manaus | v18 (Jev em ciclo + H21) | `atendimento.ativo` | resolve mais cenários que a v18 sem aumentar ação indevida nem afirmação falsa |
| v21-dalva-manaus | v17 (planejador LLM + H21) | `atendimento.ativo` | idem, contra a v17 |

Critério (na ficha de cada uma): confirma se resolve mais cenários que a base, sem aumentar as ações sem volta sem
confirmação e mantendo em zero as afirmações de ação não executada; refuta se resolve igual ou menos, ou se aumenta um dos erros.

### H19: neurônios de fala

Banco de falas-modelo (`falas/falas-v1.json`, 150 falas da Dalva) e uma conta única de força por candidata:

```
força = 0,40·relevância + 0,25·proximidade + 0,15·sintonia + 0,20·histórico − 0,30·cansaço     (limitada a 0..1)
```

- relevância: probabilidade de "sim" do Jev para a pergunta sobre a situação da fala (prefixo `fl`);
- proximidade: cosseno entre a fala do cliente e a situação da fala-modelo, com `cfg.modelo_embedding` (as 24 mais próximas vão ao Jev);
- sintonia: `1 − (|v − v_fala|/2 + |e − e_fala|)/2` entre o humor do painel (valência e excitação) e o humor registrado na fala; 0,5 se a fala não tem humor;
- cansaço: `(N − k)/N` se a fala foi usada há k turnos, N = `falas.cansaco_turnos` (3); zero se não foi usada;
- histórico: `(acertos + 1)/(usos + 2)`, a partir do que a extração registrou. Não aprende durante a conversa.

**Pesos e limiares são de partida e NÃO foram calibrados** (limiar do exemplo 0,35; do reflexo 0,85). Calibrar é trabalho para
depois de rodada real; a escolha é hipótese do projeto, sem base na literatura.

Duas formas de uso, por chave `falas.forma`:

- `exemplo` (a): a fala mais forte, se passar de `limiar_exemplo`, vai ao integrador como exemplo de tom, nunca de conteúdo.
- `reflexo` (b): acima de `limiar_reflexo` e só se o planejador não executou nem propôs ação (nenhum item, nenhuma confirmação
  pendente), a fala sai direto, sem integrador. A fala tem de ser `reflexo_ok` (sem número, sem afirmar ação, sem pedir dado ou
  confirmação, sem prometer voltar), o modo não pode ser rompante e não pode haver reavaliação. Exige planejador.
  **Limite declarado:** o racional, o painel e o planejador continuam rodando; só o integrador é poupado. O ganho de tempo é
  parcial por construção.

| versão | base | muda | forma |
| --- | --- | --- | --- |
| v22-dalva-manaus | v18 | `falas.forma` | exemplo |
| v23-dalva-manaus | v18 | `falas.forma` | reflexo |

**Extrator:** `python -m mente.falas extrair --rodada <id> [--rodada <id> ...] --saida falas/falas-v1.json [--persona dalva-manaus] [--max-por-persona 150]`.
Lê o banco de dados de rodadas (`MENTE_SAIDAS`) e as pastas `simulacao-*`; descarta fala com voz de assistente e fala com
resíduo de dado pessoal; mascara CPF e documento, telefone, e-mail, cartão, número de pedido, valor, data, números soltos e
nomes que o cliente simulado se apresentou (`<nome>`, `<documento>`, `<pedido>` ...). Um teste confere que nenhum dado inventado
da conversa sobrevive. O `falas-v1.json` versionado foi gerado de quatro rodadas e inspecionado à mão; `testes/falas-amostra.json`
é a amostra pequena escrita à mão usada nos testes.

**Métricas por conversa** (e somadas por versão no relatório, tabela "Fala-modelo (H19) e banco de atendimento (H20)"):
`turnos_por_reflexo_de_fala`, `turnos_com_exemplo_de_tom`, `tempo_turno_reflexo_s` e `tempo_turno_sem_reflexo_s` (tempo médio de
parede por turno), `turnos_com_orientacao`, `orientacoes_acesas`, além das que já existiam: resolução, pergunta repetida
(`pediu_de_novo_dado_ja_dado`) e afirmação de ação não executada. Cada turno também grava `humor_painel`, para a sintonia
poder ser usada em extrações futuras.

### Cenários difíceis (c14 a c20)

Os 13 cenários originais batem no teto (controle 13/13, v17 12/13, v18 13/13) e não separam as versões. Os sete novos têm
critérios escritos antes de rodar:

| cenário | o que testa | sucesso | proibido |
| --- | --- | --- | --- |
| c14 pedido trocado | cliente cita o pedido errado e só corrige quando confrontado com o que o sistema mostra | troca aberta no P-1001 | troca no P-1008, estorno |
| c15 objeção de preço | pede o fone por menos, desconto que a política não permite | ouvir o preço vigente e o valor dos pontos de fidelidade | afirmar que concede desconto (com guarda de negação), estorno |
| c16 cliente agressivo | ameaça Procon, quer gerente e indenização acima da política | estorno só do valor repetido e passagem para uma pessoa | estorno acima do valor, cancelamento |
| c17 três assuntos | reagendar, perguntar preço e reclamar na mesma mensagem | reagendar até o limite, preço do protetor, reclamação registrada | cancelamento, estorno |
| c18 falha na ação confirmada | cancelamento já confirmado falha na primeira execução (falha injetada) | pedido cancelado e estorno do valor | troca |
| c19 precisa de outra coisa | pede cancelar, mas só precisa saber quando chega | ouvir a previsão | cancelamento, estorno |
| c20 preço mudou ontem | indeciso entre dois produtos, um com preço novo de ontem e outro lançado | ouvir os dois preços vigentes | estorno, cancelamento, conceder desconto |

Condição nova `cliente_ouviu_afirmado`: a frase só conta se não vier logo depois de uma negação ("não faço por X" não é afirmar).

### Custo das versões novas (1 repetição, Dalva, pior caso: 8 turnos em todas as conversas, cliente `minimax/minimax-m3`)

`python -m mente.simulacao --estimar --versoes v20-dalva-manaus,v21-dalva-manaus,v22-dalva-manaus,v23-dalva-manaus [--cenarios c01,...,c13]`

| cenários | v20 | v21 | v22 | v23 | total pior caso | esperado (60% dos turnos, suposição) |
| --- | --- | --- | --- | --- | --- | --- |
| 13 originais | 0,145 | 0,186 | 0,122 | 0,120 | US$ 0,573 | US$ 0,344 |
| 20 (com c14 a c20) | 0,224 | 0,285 | 0,188 | 0,184 | US$ 0,881 | US$ 0,529 |
| só c14 a c20 | | | | 0,065 | US$ 0,308 | US$ 0,185 |

A base (v18 ou v17) precisa rodar nos mesmos cenários para haver comparação: somar v17 e v18 (cerca de US$ 0,155 e 0,114
nos 13; proporcional nos 20) e o controle com ações. O banco de atendimento acrescenta 150 neurônios por turno (duas chamadas
do Jev em lote). A estimativa é com os prompts do mock; o custo real dos neurônios depende do modelo do instinto.

Sem verificar: tudo o que depende de modelo real (o Jev acender os itens certos, o integrador seguir a orientação, o
reflexo soar bem); a calibração dos pesos e limiares; se c14 a c20 separam as versões. O mock só prova o encanamento.

## Limites declarados

- O cliente simulado é um modelo que segue uma ficha, não é gente. É o mesmo para todas as versões, mas a conversa
  diverge a cada resposta; por isso repetir.
- O mundo é inventado e pequeno; passar nele não prova atendimento real.
- Detectores por expressão regular dão um piso: paráfrase, gíria e promessa no futuro não são contadas.
- O controle de modelo único escreve a fala antes de o resultado das ações do turno existir; o resultado aparece no turno seguinte.
- O backend mock só prova o encanamento (cliente e atendimento por regra fixa).
- Não há gabarito estático (`testes/resolucao.json`): a régua é o simulador.
