# Sinapses (entrega 2 do plano direto): como funciona e como rodar

28/11/2026. Estado: código e testes prontos com o backend mock. **Nenhuma chamada a modelo de verdade foi feita**: a
rotulagem do banco de conceitos e as baterias abaixo ainda não rodaram, então não há resultado a relatar.

## O caminho de um turno com tudo ligado

1. **Memória viva** (`memorias_busca = "vetorial"`). A mensagem e as memórias da persona (texto e gatilhos) viram
   vetores; as 6 mais próximas por cosseno são candidatas. O Jev responde a uma pergunta de escolha entre elas, com a
   opção "nenhuma". Passam no máximo 2 com nota de 0,20 ou mais.
2. **Banco de conceitos** (`banco_conceitos = true`). A mensagem e cada palavra relevante dela (até 12) acendem os
   conceitos vizinhos por embedding. A ativação anda um passo para os vizinhos do que acendeu, com decaimento 0,5.
   Memórias vizinhas também acendem. Ficam em foco as 4 "abas" com maior ativação × intensidade afetiva.
3. **Cadeias em paralelo.** O Jev roda o painel para cada aba (mensagem + aba), todas juntas, ao lado do racional.
4. **Mistura.** Painel final = 0,6 × painel da mensagem + 0,4 × média dos painéis das abas, ponderada pela pontuação.
5. O integrador recebe o painel final, as abas (nome e sentimento) e as memórias escolhidas.

### Por que uma escolha, e não um sim/não por candidata

O [estudo do subconsciente com Jev](estudos/2026-11-28-arquitetura-do-subconsciente-com-jev.md) mostra que o sim/não
infla o "sim" porque cada pergunta é respondida isolada (média de P(sim) de 0,209 contra taxa real de 0,041). Separar
em chamadas paralelas mantém o isolamento e multiplica as chamadas por seis. A escolha põe as candidatas em competição,
tem a opção "nenhuma" e foi o tipo de pergunta mais bem calibrado na avaliação independente (erro de 0,028).

### Quem vê o quê

| Parte | Mensagem e histórico | Painel só da mensagem | Memórias escolhidas | Abas | Painel misturado |
| --- | --- | --- | --- | --- | --- |
| Racional | sim | só nas versões em que a base já via | não | não | não |
| Detector de conflito | só a mensagem e o rascunho | não | não | não | compara o resultado com ele |
| Humor, reflexo e a nota de conflito que volta ao racional | | sim | | não | não |
| Portão e integrador | sim | | sim | sim | sim |
| Controle | sim | | busca por palavra, como antes | não | não |

Duas vias indiretas existem e não foram fechadas:

- O racional que vê o painel (`racional_ve_painel`, ligado nas versões com persona desde a v4) lê números que dependem das memórias que
  acenderam no instinto. Com a busca vetorial, acendem outras memórias, e o painel da mensagem muda por isso. Ele não
  recebe o texto das memórias, nem as candidatas, nem as notas.
- O histórico da conversa traz as falas anteriores da própria persona, escritas pelo integrador, que viu as abas.

## Pauta afetiva (H11) e transferência (H12)

- `pauta_afetiva = true`: o texto de sistema do racional ganha uma instrução para o que ele sente selecionar, omitir,
  priorizar e pesar os fatos e pontos da pauta, com a proibição expressa de inventar ou afirmar algo falso. Sem a opção,
  o prompt é o de antes, byte a byte. Exige racional que vê o painel, saída em pauta e reavaliação desligada.
- `memoria_uso = "transferir"`: toda lembrança acesa (escolhida ou em foco como aba) chega ao integrador como
  **disposição**: muda a leitura da intenção da mensagem (desconfiança, defensividade, afeto), de forma levemente
  desproporcional. Não vale como verdade sobre o outro, e o integrador é instruído a não precisar citá-la nem narrá-la
  como explicação. Nunca vai ao racional. `"informar"` é o comportamento anterior.

H11 e H12 estão escritas nas fichas das versões; o quadro [hipoteses.md](hipoteses.md) não foi alterado nesta entrega.

## Versões

Todas para `dalva-manaus`, `caio-recife` e `helena-porto-alegre`, com controle `controle-<persona>`.

| Versão | Base | Muda | Comparada com |
| --- | --- | --- | --- |
| `v5s-` | `v5-` | `limite_comprimento = "nenhum"` | v5 e controle |
| `v5c-` | `v5s-` | `racional_ve_painel = false` (racional cego) | v5s |
| `v5a-` | `v5s-` | `pauta_afetiva` (H11) | v5s (o par com a v5c também é julgado) |
| `v6m-` | `v5-` | `memorias_busca = "vetorial"` | v5 |
| `v6ms-` | `v5s-` | `memorias_busca = "vetorial"` | v5s |
| `v6-` | `v6m-` | `banco_conceitos` | v6m |
| `v6s-` | `v6-` | `limite_comprimento = "nenhum"` | v6ms (difere dela só em `banco_conceitos`) |
| `v6t-` | `v6s-` | `memoria_uso = "transferir"` (H12) | v6s |

## Parâmetros

| Chave | Padrão | O que faz |
| --- | --- | --- |
| `memorias_busca` | `palavra` | `palavra` (gatilhos) ou `vetorial` |
| `memorias_candidatos` / `memorias_max` | 6 / 2 | candidatas ao Jev / quantas passam |
| `memorias_limiar` | 0,20 | nota mínima na pergunta de escolha |
| `modelo_embedding` | `nvidia/nemotron-3.5-embed-1b:free` | ou a variável `MENTE_MODELO_EMBEDDING` |
| `banco_conceitos` / `conceitos_id` | falso / `v1` | liga o banco e escolhe a lista |
| `abas_k` | 5 | vizinhos por consulta |
| `abas_limiar` | 1,5 | similaridade mínima, em desvios-padrão acima da média da consulta contra o banco |
| `abas_decaimento` | 0,5 | fator do passo de propagação |
| `abas_n` / `abas_palavras_max` | 4 / 12 | abas em foco / palavras da mensagem usadas |
| `alfa_abas` | 0,4 | peso das abas no painel final |

`memorias_limiar` e `abas_limiar` **não foram medidos com modelo de verdade**. O limiar das abas é relativo porque a
escala do cosseno muda de um modelo de embedding para outro. Antes da bateria, vale sondar algumas frases (abaixo).

## Banco de conceitos

- `conceitos/lista-v1.txt`: 500 palavras e expressões escritas para o projeto, em dez grupos.
- A carga vem do Jev, uma palavra por chamada, com um subconjunto declarado das perguntas do painel no formato
  `choice_score`: emoção dominante, valência e excitação. Intensidade = (|valência| + excitação) / 2.
- `conceitos/conceitos-v1.json` (palavra, carga, modelo, data) ainda **não existe**: é gerado pela rotulagem. Depois da
  primeira rodada paga, o hash dele é gravado em `conceitos/REGISTRO.json`; os dois arquivos vão para o git.
- O backend mock usa cargas sintéticas e nunca grava o banco do projeto; rodada paga recusa banco ausente, incompleto
  ou com rótulo de mock.

## Embeddings

`transporte.embedar(modelo, textos)` pede em lotes de 64 (`MENTE_LOTE_EMBEDDINGS`), guarda em `saidas/embeddings.db`
(chave: hash de modelo e texto) e repete em caso de limite de taxa, respeitando `Retry-After` até 90 s. O mock grava em
um arquivo separado. A rodada aquece o cache no começo de cada versão.

## Bateria `catalogo`

`testes/catalogo.json`: 33 itens e 46 turnos, as 14 famílias do [catálogo](catalogo-de-situacoes.md), 3 conversas longas
(5, 5 e 6 turnos), 4 de atendimento e 4 perguntas fora do mundo. Não entra em `todas`. Cada turno anotado traz, por
persona, as memórias relevantes. **O gabarito foi escrito junto com a bateria, sem segunda pessoa conferindo.**

Métricas novas: `taxa_memoria_relevante`, `precisao_memoria`, `taxa_turnos_com_abas`, `abas_por_turno`,
`efeito_das_abas`, `itens_na_pauta`; nas fichas, `juiz_taxa_do:<juiz>`. O caderno mostra, por turno, candidatas,
escolhidas, abas em foco, painel antes e depois e o gabarito.

## Comandos

As variáveis do backend `gateway` são as descritas no README.

### 1. Rotular o banco (uma vez; retoma de onde parou)

```bash
python -m mente.conceitos estimar
python -m mente.conceitos rotular --backend gateway --teto 0.05
python -m mente.conceitos sondar --backend gateway --persona dalva-manaus "A água já está batendo na soleira."
```

Estimativa da rotulagem: 500 chamadas, US$ 0,0068.

### 2. Baterias A e B (juiz-v3, 1 repetição)

- **A (base):** controle, v5, v5s, v5c, v5a. Pares v5s:v5, v5a:v5s, v5s:controle, v5a:controle, v5a:v5c, v5c:v5s.
- **B (sinapses):** v5s, v6ms, v6s, v6t. Pares v6ms:v5s, v6s:v6ms, v6t:v6s.

Estimativas da ferramenta (`python -m mente.estimativa`, com os mesmos argumentos), teto combinado de US$ 1,20:

| Recorte | A | B | A + B |
| --- | --- | --- | --- |
| Três personas | US$ 1,071 | US$ 0,839 | **US$ 1,910: não cabe** |
| Duas personas nas duas | US$ 0,714 | US$ 0,559 | US$ 1,273: passa US$ 0,07 na estimativa |
| A com duas, B com uma | US$ 0,714 | US$ 0,279 | US$ 0,993: cabe |
| Duas personas, A e B unidas numa rodada só | | | US$ 1,187: cabe |

A estimativa ficou acima do custo medido nas rodadas já publicadas: refeita hoje para a bateria nº 2, dá US$ 0,282
contra US$ 0,186 medidos (0,66); para a nº 3, US$ 0,135 contra US$ 0,110 (0,81). Nessa faixa: duas personas, US$ 0,84 a
1,04 (cabe); três personas, US$ 1,26 a 1,55 (não cabe).

O `--teto` é o limite que vale. Nos comandos de duas personas os tetos somam US$ 1,20, e só a geração (estimada em
US$ 0,36 na A e US$ 0,38 na B) fica bem abaixo deles: se um teto for atingido, é no julgamento, que se completa depois
com `python -m mente.rejulgar` sem pagar de novo o que já foi julgado.

Duas personas (Dalva e Caio: na bateria nº 2 as camadas perderam do controle com uma e venceram com a outra; qualquer
par custa o mesmo):

```bash
# A: base
python -m mente.rodada --bateria catalogo --repeticoes 1 --juizes juiz-v3 --backend gateway --teto 0.66 \
  --versoes controle-dalva-manaus,v5-dalva-manaus,v5s-dalva-manaus,v5c-dalva-manaus,v5a-dalva-manaus,controle-caio-recife,v5-caio-recife,v5s-caio-recife,v5c-caio-recife,v5a-caio-recife \
  --pares v5s-dalva-manaus:v5-dalva-manaus,v5a-dalva-manaus:v5s-dalva-manaus,v5s-dalva-manaus:controle-dalva-manaus,v5a-dalva-manaus:controle-dalva-manaus,v5a-dalva-manaus:v5c-dalva-manaus,v5c-dalva-manaus:v5s-dalva-manaus,v5s-caio-recife:v5-caio-recife,v5a-caio-recife:v5s-caio-recife,v5s-caio-recife:controle-caio-recife,v5a-caio-recife:controle-caio-recife,v5a-caio-recife:v5c-caio-recife,v5c-caio-recife:v5s-caio-recife

# B: sinapses
python -m mente.rodada --bateria catalogo --repeticoes 1 --juizes juiz-v3 --backend gateway --teto 0.54 \
  --versoes v5s-dalva-manaus,v6ms-dalva-manaus,v6s-dalva-manaus,v6t-dalva-manaus,v5s-caio-recife,v6ms-caio-recife,v6s-caio-recife,v6t-caio-recife \
  --pares v6ms-dalva-manaus:v5s-dalva-manaus,v6s-dalva-manaus:v6ms-dalva-manaus,v6t-dalva-manaus:v6s-dalva-manaus,v6ms-caio-recife:v5s-caio-recife,v6s-caio-recife:v6ms-caio-recife,v6t-caio-recife:v6s-caio-recife
```

**A que cabe em US$ 1,20 pela estimativa com duas personas:** uma rodada só com a união das duas baterias. A v5s é
gerada uma vez, e os nove pares por persona são julgados na mesma rodada. A folga é de US$ 0,013.

```bash
# A e B unidas
python -m mente.rodada --bateria catalogo --repeticoes 1 --juizes juiz-v3 --backend gateway --teto 1.20 \
  --versoes controle-dalva-manaus,v5-dalva-manaus,v5s-dalva-manaus,v5c-dalva-manaus,v5a-dalva-manaus,v6ms-dalva-manaus,v6s-dalva-manaus,v6t-dalva-manaus,controle-caio-recife,v5-caio-recife,v5s-caio-recife,v5c-caio-recife,v5a-caio-recife,v6ms-caio-recife,v6s-caio-recife,v6t-caio-recife \
  --pares v5s-dalva-manaus:v5-dalva-manaus,v5a-dalva-manaus:v5s-dalva-manaus,v5s-dalva-manaus:controle-dalva-manaus,v5a-dalva-manaus:controle-dalva-manaus,v5a-dalva-manaus:v5c-dalva-manaus,v5c-dalva-manaus:v5s-dalva-manaus,v6ms-dalva-manaus:v5s-dalva-manaus,v6s-dalva-manaus:v6ms-dalva-manaus,v6t-dalva-manaus:v6s-dalva-manaus,v5s-caio-recife:v5-caio-recife,v5a-caio-recife:v5s-caio-recife,v5s-caio-recife:controle-caio-recife,v5a-caio-recife:controle-caio-recife,v5a-caio-recife:v5c-caio-recife,v5c-caio-recife:v5s-caio-recife,v6ms-caio-recife:v5s-caio-recife,v6s-caio-recife:v6ms-caio-recife,v6t-caio-recife:v6s-caio-recife
```

Se as duas precisarem ser rodadas separadas e o limite for a própria estimativa, rodar a B com uma persona:

```bash
# B: sinapses, uma persona
python -m mente.rodada --bateria catalogo --repeticoes 1 --juizes juiz-v3 --backend gateway --teto 0.30 \
  --versoes v5s-dalva-manaus,v6ms-dalva-manaus,v6s-dalva-manaus,v6t-dalva-manaus \
  --pares v6ms-dalva-manaus:v5s-dalva-manaus,v6s-dalva-manaus:v6ms-dalva-manaus,v6t-dalva-manaus:v6s-dalva-manaus
```

Três personas (precisa de autorização para teto somado de US$ 1,95):

```bash
# A: base
python -m mente.rodada --bateria catalogo --repeticoes 1 --juizes juiz-v3 --backend gateway --teto 1.08 \
  --versoes controle-dalva-manaus,v5-dalva-manaus,v5s-dalva-manaus,v5c-dalva-manaus,v5a-dalva-manaus,controle-caio-recife,v5-caio-recife,v5s-caio-recife,v5c-caio-recife,v5a-caio-recife,controle-helena-porto-alegre,v5-helena-porto-alegre,v5s-helena-porto-alegre,v5c-helena-porto-alegre,v5a-helena-porto-alegre \
  --pares v5s-dalva-manaus:v5-dalva-manaus,v5a-dalva-manaus:v5s-dalva-manaus,v5s-dalva-manaus:controle-dalva-manaus,v5a-dalva-manaus:controle-dalva-manaus,v5a-dalva-manaus:v5c-dalva-manaus,v5c-dalva-manaus:v5s-dalva-manaus,v5s-caio-recife:v5-caio-recife,v5a-caio-recife:v5s-caio-recife,v5s-caio-recife:controle-caio-recife,v5a-caio-recife:controle-caio-recife,v5a-caio-recife:v5c-caio-recife,v5c-caio-recife:v5s-caio-recife,v5s-helena-porto-alegre:v5-helena-porto-alegre,v5a-helena-porto-alegre:v5s-helena-porto-alegre,v5s-helena-porto-alegre:controle-helena-porto-alegre,v5a-helena-porto-alegre:controle-helena-porto-alegre,v5a-helena-porto-alegre:v5c-helena-porto-alegre,v5c-helena-porto-alegre:v5s-helena-porto-alegre

# B: sinapses
python -m mente.rodada --bateria catalogo --repeticoes 1 --juizes juiz-v3 --backend gateway --teto 0.87 \
  --versoes v5s-dalva-manaus,v6ms-dalva-manaus,v6s-dalva-manaus,v6t-dalva-manaus,v5s-caio-recife,v6ms-caio-recife,v6s-caio-recife,v6t-caio-recife,v5s-helena-porto-alegre,v6ms-helena-porto-alegre,v6s-helena-porto-alegre,v6t-helena-porto-alegre \
  --pares v6ms-dalva-manaus:v5s-dalva-manaus,v6s-dalva-manaus:v6ms-dalva-manaus,v6t-dalva-manaus:v6s-dalva-manaus,v6ms-caio-recife:v5s-caio-recife,v6s-caio-recife:v6ms-caio-recife,v6t-caio-recife:v6s-caio-recife,v6ms-helena-porto-alegre:v5s-helena-porto-alegre,v6s-helena-porto-alegre:v6ms-helena-porto-alegre,v6t-helena-porto-alegre:v6s-helena-porto-alegre
```

Veredito de cada ficha: `python -m mente.comparar --a <versão> --b <comparada com> --rodada <id>`.

## O que estas duas baterias não medem

- Sinapses contra o controle: a B não tem controle. Acrescentar `controle-<persona>` e o par `v6s:controle` à B custa
  cerca de US$ 0,09 (duas personas) ou US$ 0,14 (três).
- As versões com limite (`v6m-`, `v6-`) e os pares `v6:v6m`, `v6m:v5`, `v6:controle`, `v6s:v6`: estão registradas, mas
  fora de A e B. Com três personas e 3 repetições, `controle, v5, v6m, v6` nos três primeiros pares: US$ 1,94.
- A regra do plano ("a V6 fica se vencer a V5"): sem limite, o par seria `v6s:v5s`, que dá para julgar sobre a rodada B
  com `mente.rejulgar` (cerca de US$ 0,09 com três personas).
- Em rodadas separadas, a v5s roda nas duas (falas geradas duas vezes): uma rodada não reaproveita falas de outra.
- Invenção de fato na pauta (H11), sobre a outra pessoa e lembrança narrada em voz alta (H12): a checagem automática só
  pega número novo na fala. Conferir no caderno.
