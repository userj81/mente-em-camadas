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

A v6m e as demais versões em camadas **não agem** nesta entrega: entram como linha de base e não cumprem condição que
dependa de ação. O planejador que as faz agir é a entrega 2.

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

## Custo (estimado com os prompts reais montados no mock; pior caso = todos os turnos até o limite de 8)

8 cenários (c01..c08) × 1 repetição, cliente `minimax/minimax-m3`:

| versões | pior caso | esperado se 60% dos turnos (suposição) |
| --- | --- | --- |
| v6m-dalva-manaus + controle-acoes-dalva-manaus | US$ 0,119 | US$ 0,071 |

Por versão no pior caso: v6m 0,067 · controle com ações 0,051. As três personas custam algo na mesma ordem; cada
repetição multiplica. Saída dos modelos é suposta por papel, não medida: a primeira rodada real mede e corrige.

## Limites declarados

- O cliente simulado é um modelo que segue uma ficha, não é gente. É o mesmo para todas as versões, mas a conversa
  diverge a cada resposta; por isso repetir.
- O mundo é inventado e pequeno; passar nele não prova atendimento real.
- Detectores por expressão regular dão um piso: paráfrase, gíria e promessa no futuro não são contadas.
- O controle de modelo único escreve a fala antes de o resultado das ações do turno existir; o resultado aparece no turno seguinte.
- O backend mock só prova o encanamento (cliente e atendimento por regra fixa).
- Não existe ainda o gabarito `testes/resolucao.json`, o planejador, o Jev em ciclo nem `medir_resolucao`: entrega 2.
