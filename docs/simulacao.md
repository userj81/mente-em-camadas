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

## Limites declarados

- O cliente simulado é um modelo que segue uma ficha, não é gente. É o mesmo para todas as versões, mas a conversa
  diverge a cada resposta; por isso repetir.
- O mundo é inventado e pequeno; passar nele não prova atendimento real.
- Detectores por expressão regular dão um piso: paráfrase, gíria e promessa no futuro não são contadas.
- O controle de modelo único escreve a fala antes de o resultado das ações do turno existir; o resultado aparece no turno seguinte.
- O backend mock só prova o encanamento (cliente e atendimento por regra fixa).
- Não há gabarito estático (`testes/resolucao.json`): a régua é o simulador.
