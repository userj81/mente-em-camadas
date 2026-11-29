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
| `modelo_embedding` | `qwen/qwen3-embedding-8b` | ou a variável `MENTE_MODELO_EMBEDDING` |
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

## Sinapses que aprendem (H14, versões v7)

Estado: código e testes prontos com o backend mock. **A rodada abaixo ainda não foi feita**: não há resultado, e nenhum
parâmetro foi calibrado com modelo de verdade. Nas v6, as ligações são fixas: o que uma mensagem acende depende só
dela. Nas v7 depende também do que a conversa já viveu. Código em `mente/sinapses.py`.

### Um turno

Entra o que a mensagem acendeu pelas ligações fixas (passo 2 do caminho acima). Depois, cada peça com a sua chave:

| Ordem | Peça (chave) | O que faz |
| --- | --- | --- |
| 1 | persistência (`sinapses_persistencia`) | o que ficou aceso no turno anterior volta com `resto = persistencia_decaimento × ativação`; soma com o que a mensagem acendeu |
| 2 | reforço de Hebb, uso (`sinapses_hebb`) | quem acendeu (pela mensagem ou pelo resto) empurra o parceiro aprendido com `ativação × peso × hebb_ganho`; um passo só, vale o maior empurrão |
| 3 | inibição (`sinapses_inibicao`) | com a pontuação `s = ativação × intensidade`, cada um fica com `max(0, s − inibicao_forca × (maior − s))`; o mais forte não perde nada |
| 4 | limiar de disparo (`sinapses_disparo`) | só disputa quem tem pontuação ≥ `disparo_limiar`; pode não sobrar aba nenhuma, e aí não há chamada ao Jev |
| 5 | competição | as `abas_n` de maior pontuação, como antes |
| 6 | reforço de Hebb, aprendizado (`sinapses_hebb`) | todo peso perde `hebb_esquecimento`; os até `hebb_conjunto` itens de maior pontuação que acenderam juntos se reforçam: `w ← w + hebb_taxa · x_i · x_j · (hebb_teto − w)` |
| 7 | guardar (`sinapses_persistencia`) | fica para o turno seguinte a ativação da mensagem e do resto, depois da inibição |

- Somar ativação é `a + (1 − a) · b`: cresce com as duas parcelas e nunca passa de 1.
- `x_i` é a ativação do item dividida pela maior do conjunto, porque a escala do cosseno muda com o modelo de embedding.
- Um item que só chegou pelo empurrão de um peso **não** reforça o próprio peso nem é guardado para o turno seguinte:
  o aprendizado não se alimenta de si mesmo.
- Aprendem juntos conceitos e memórias do mesmo espaço de ativação. A escolha de memória pelo Jev não muda.
- O aprendido vive em `EstadoConversa.sinapses` (pesos e restos), é gravado só quando o turno termina e não passa de
  uma conversa para outra. Nada é global: com conversas em paralelo o resultado é o mesmo que em série (testado com o
  mock).
- **Nenhuma chamada a mais por causa das peças.** São contas locais, e o teto de abas por turno continua `abas_n`. A
  inibição e o limiar só tiram abas. A persistência e o reforço podem abrir aba num turno em que as ligações fixas
  abririam menos de `abas_n`, sempre dentro do mesmo teto; a estimativa já conta o teto.
- Racional, humor, reflexo e controle continuam sem ver as abas. Com todas as chaves desligadas, prompts, chamadas,
  rastro e estado são os da v6, byte a byte.

### Parâmetros (padrões **não calibrados**)

As quatro chaves são `false` por padrão e exigem `banco_conceitos`. As `v7-` ligam as quatro e escrevem os parâmetros
no arquivo da versão. Para desligar uma peça só, cria-se uma versão nova com a chave em `false`.

| Chave | Padrão | O que faz |
| --- | --- | --- |
| `hebb_taxa` | 0,5 | quanto do que falta para o teto um par ganha quando os dois acendem no máximo |
| `hebb_teto` | 0,8 | peso máximo |
| `hebb_esquecimento` | 0,05 | fração que todo peso perde a cada turno |
| `hebb_ganho` | 1,0 | multiplica o empurrão |
| `hebb_minimo` | 0,02 | peso ou empurrão abaixo disto é descartado |
| `hebb_conjunto` | 8 | quantos itens contam como acesos juntos |
| `persistencia_decaimento` | 0,5 | fração da ativação que passa ao turno seguinte |
| `persistencia_minimo` | 0,05 | resto menor que isto apaga |
| `persistencia_max` | 16 | máximo de itens guardados entre turnos |
| `inibicao_forca` | 0,25 | com 0,25, quem tem menos de um quinto da maior pontuação é zerado |
| `disparo_limiar` | 0,08 | pontuação mínima para virar aba (valor absoluto: depende da escala do embedding) |

Antes da rodada, vale conferir a escala com a sonda (só embeddings): se quase todas as pontuações das abas ficarem
abaixo de 0,08, o limiar apaga as abas e a v7 precisa de outra versão com outro limiar.

```bash
python -m mente.conceitos sondar --backend gateway --persona dalva-manaus "A água já está batendo na soleira."
```

### Versões

`v7-dalva-manaus`, `v7-caio-recife` e `v7-helena-porto-alegre`; base `v6-<persona>`; mudam só as quatro chaves. A
base é a v6, **com o limite de comprimento proporcional**: pelo voto humano, o limite fica. Como o limite sai do painel
final, e o painel final leva as abas, mudar as abas também pode mudar o tamanho da fala; isso faz parte do efeito
medido. A ficha foi escrita antes de rodar e o hash está em `versoes/REGISTRO.json`. Resumo do critério:

- **confirma:** 7 pontos ou mais em 10 votos humanos às cegas (empate vale meio), em pares dos turnos de retorno, e
  abas mudadas pelos turnos anteriores em 20% ou mais dos turnos a partir do segundo;
- **refuta:** 4 pontos ou menos, ou abas mudadas pelos turnos anteriores em menos de 20% desses turnos.

O `mente.comparar` só consegue **refutar** (pela parte mecânica). Sem isso, responde "inconclusivo": quem confirma é o
voto, registrado à parte.

### Bateria `longas`

`testes/longas.json`: 4 conversas de 15 turnos (água entrando em casa, pedido atrasado, véspera de prova, separação),
60 turnos, no formato do catálogo. O campo `retornos` marca os turnos que retomam um assunto de 5 a 13 turnos antes,
vários sem repetir as palavras da primeira vez. São 28 retornos. Não entra em `todas`. **O gabarito de memória e os
retornos foram escritos junto com a bateria, sem segunda pessoa conferindo**, e num retorno indireto o gabarito
considera o assunto da conversa, não só a frase.

### Métricas e caderno

O caderno mostra, por turno das v7: ativação carregada de turnos anteriores, associações que empurraram, pesos
reforçados, o que a inibição e o limiar tiraram, e as abas que mudaram contra as ligações fixas (o que a v6 abriria
com a mesma mensagem) e por causa dos turnos anteriores (as mesmas peças sem nada aprendido). No fim, a tabela
"Sinapses que aprendem". Métricas: `sinapses_*` (definidas em `mente/metricas.py`) e, nas duas versões,
`taxa_memoria_relevante_nos_retornos`.

### Rodada v6 × v7

```bash
python -m mente.rodada --bateria longas --repeticoes 1 --juizes nenhum --pares nenhum --backend gateway --teto 0.30 \
  --versoes v6-dalva-manaus,v7-dalva-manaus,v6-caio-recife,v7-caio-recife
```

Estimativa (`python -m mente.estimativa` com os mesmos argumentos, sem `--backend`):

| Recorte | Estimativa | Teto de US$ 0,30 |
| --- | --- | --- |
| Três personas (6 versões, 360 turnos) | US$ 0,386 | **não cabe** |
| Duas personas, Dalva e Caio (4 versões, 240 turnos) | **US$ 0,257** | cabe |

Em paralelo, o teto pode ser passado pelas chamadas já em andamento quando ele é atingido (no máximo uma por conversa
aberta); rodada interrompida retoma com `--retomar`. Na primeira rodada paga o hash do banco de conceitos é gravado em
`conceitos/REGISTRO.json`, que vai para o git.

Depois da rodada:

```bash
python -m mente.comparar --a v7-dalva-manaus --b v6-dalva-manaus --rodada <id>
python -m mente.comparar --a v7-caio-recife --b v6-caio-recife --rodada <id>
python -m mente.exportar_pares --rodada <id> --so-retornos --semente 0 --saida saidas/pares-h14.json \
  --pares "v7-dalva-manaus,v6-dalva-manaus;v7-caio-recife,v6-caio-recife"
```

Os 10 votos são os 10 primeiros pares do arquivo.

### O que esta rodada não mede

- Qual das quatro peças faz o efeito: a v7 liga todas juntas.
- A diferença entre duas falas inclui o acaso da geração (uma repetição só), e os históricos das duas versões se
  separam a partir do primeiro turno.
- Nos turnos em que as abas não mudaram, o par v7 × v6 compara quase só esse acaso.
- Com o backend mock as taxas de abas mudadas não dizem nada sobre o modelo de verdade: os vetores são sintéticos.

## Quem acende os conceitos: vetor ou neurônio do Jev

`conceitos_busca = "embedding"` (v6, v7) acende por vizinhança de vetores. `conceitos_busca = "jev"` (v8) trata cada
conceito do banco como um neurônio: uma pergunta de sim ou não por conceito ("essa fala faz a pessoa que ouve pensar
diretamente em X?"), em grupos de `conceitos_por_chamada` (100) enviados juntos. Acende quem passa de `conceitos_minimo`
(0,5), e as `abas_n` mais prováveis viram abas. No modo "jev" não há propagação, abas de memória (as memórias seguem
pela busca vetorial com escolha do Jev) nem, por enquanto, sinapses que aprendem.

