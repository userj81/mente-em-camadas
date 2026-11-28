# Mente em Camadas

> 🚧 **Em desenvolvimento, e em público.** A V1 está **em construção**: o esqueleto roda de ponta a ponta com um backend
> de mentira (mock) e tem testes, mas **ainda não foi testada com os modelos reais**. Erros e mudanças de rumo ficam
> registrados no [diário](docs/diario/).

## A ideia em uma frase

Uma conversa soa mais humana quando a resposta nasce do **conflito** entre duas mentes de velocidades diferentes, e não
da ponderação limpa de um único modelo.

## O problema

Um modelo de linguagem gera texto plausível. Quando queremos que ele "sinta" alguma coisa, pedimos isso no prompt, e a
emoção fica como uma camada de tinta por cima: muda o tom e quase nunca muda o que é dito.

Não é assim que a gente funciona. O que reconhecemos como humano numa fala mora nos **vazamentos**: o rompante, a
hesitação, a frase que sai antes de pensar, a correção logo depois. Eles só aparecem quando partes da mente discordam e
quando uma delas chega antes da outra.

## A proposta

Três papéis, inspirados em ideias conhecidas da psicologia e da neurociência:

| Papel | Inspiração | O que faz |
| --- | --- | --- |
| **Instinto** | Sistema 1 (Kahneman) | Rápido, em probabilidades. Lê a mensagem e devolve um painel: ameaça, afeto, raiva, curiosidade, vontade de responder já |
| **Racional** | Sistema 2 (Kahneman) | Lento, em cadeia de pensamento. Escreve um rascunho de resposta **sem ver** o painel do instinto |
| **Integrador** | Intérprete (Gazzaniga), espaço de trabalho global (Baars) | O único que fala. Vê o rascunho e o painel, nunca o porquê de cada um, e junta os dois numa fala só |

```mermaid
flowchart LR
    M[Mensagem] --> I[Instinto<br/>frações de segundo]
    M --> R[Racional<br/>segundos]
    I -->|painel| X[Integrador]
    R -->|rascunho| X
    I -.->|reflexo| F[Fala]
    X --> F
```

A linha tracejada é o **reflexo** (um "hm", um suspiro, um silêncio), que sai direto para a fala antes de o racional
terminar.

As regras que seguram o desenho:

1. **A discordância é a característica central.** Nada no sistema existe para eliminá-la, só para administrá-la.
2. **O tempo é ingrediente.** O instinto pode falar antes de o racional terminar, e é daí que vem o vazamento.
3. **O racional é cego ao instinto.** Se visse o painel, os dois concordariam por contágio.
4. **O integrador só recebe resultados.** Como não sabe o porquê, racionaliza, como o intérprete de Gazzaniga.
5. **Poucos canais, capacidade limitada.** Só o que vence a competição entra na fala.
6. **O vazamento mexe no tom e na forma, nunca nos fatos.** O sistema pode soar imperfeito, mas não pode afirmar o que
   o racional sabe ser falso.

Não é uma tentativa de criar sentimento ou consciência. É uma **simulação funcional**: a pergunta é se a estrutura, sozinha,
muda a forma como o sistema fala.

## O plano

| Fase | O que entra | Estado |
| --- | --- | --- |
| **Desenho** | Conceito, fundamentos, princípios, critérios de pronto | ✅ [documento de design](docs/design.md) |
| **V1: instinto, razão e integrador** | Os três papéis em texto, reflexo, detector de conflito, modos regulado e rompante | 🚧 em construção (esqueleto + testes com mock; falta rodar com modelos reais) |
| **V2: campo associativo** | Cada palavra acende conceitos e abre "abas" na mente (ativação por propagação, memória de trabalho limitada) | ⏳ depois da V1 |
| **Voz e rosto** | Marcas de tom viram voz; o painel vira expressão facial (FACS) | ⏳ depois da V2 |

**A V1 fica pronta quando:** dez frases de teste produzirem painéis claramente diferentes, ao menos uma mostrar rascunho e
instinto discordando com o integrador resolvendo isso de forma visível, e mexer no limite de rompante mudar de fato a
frequência dos rompantes.

## Como rodar a V1

Python 3.11 ou mais novo, sem dependências em tempo de execução (só `pytest` para os testes).

```bash
# 1. sem rede e sem custo: backend mock (determinístico, só testa o encanamento)
python -m mente "Se você contar isso pra alguém, eu vou acabar com você." --debug
python -m mente "Quer saber? Esquece, você nunca me escuta mesmo!" --theta 0.5 --backend mock

# 2. com modelos reais: OpenRouter direto (gasta créditos)
export OPENROUTER_API_KEY=...        # a chave nunca vai para a linha de comando
python -m mente --backend openrouter --teto 0.50 --debug "Que horas o museu abre amanhã?"

# 3. avaliação das 10 frases de teste e dos 3 critérios de "Pronto quando" (grava em saidas/, fora do git)
python -m mente.avaliacao --backend mock
python -m mente.avaliacao --backend openrouter --teto 0.50

# 4. testes
pip install -e ".[dev]" && pytest
```

Flags da CLI: `--debug` (painel, rascunho, nota de conflito, modo e latências), `--theta` (limite de urgência para o
rompante, 0 a 1), `--backend mock|openrouter|gateway`, `--reavaliar` (devolve o conflito ao racional), `--teto` (para de
chamar ao atingir o gasto acumulado, em US$), `--saldo` (mostra o uso da chave). O backend `gateway` fala com um proxy
compatível configurado por variáveis de ambiente (`MENTE_GATEWAY_URL`, `MENTE_GATEWAY_TOKEN_FILE`).

Os modelos são configuráveis por variável: `MENTE_MODELO_RACIONAL`, `MENTE_MODELO_INTEGRADOR` (padrão
`minimax/minimax-m3`), `MENTE_MODELO_INSTINTO` e `MENTE_MODELO_CONFLITO` (padrão `typesafe/jev-1.14`).

**Estimativa de custo de uma rodada das 10 frases (a confirmar):** cerca de US$ 0,01 (até ~US$ 0,02 se o Jev cair no
fallback por LLM). É conta de tokens estimados, não medida: por frase, ~1.450 tokens de entrada no Jev (painel e
rascunho), ~330 de entrada e ~250 de saída no racional, ~700 de entrada e ~200 de saída no integrador. Preços por
milhão de tokens na listagem `GET /api/v1/models` do OpenRouter em 28/11/2026: Jev US$ 0,042 de entrada (saída
grátis) e MiniMax M3 US$ 0,23 de entrada e US$ 0,96 de saída.

### Como o código segue o desenho

| Papel | Módulo | Observação |
| --- | --- | --- |
| Instinto | `mente/instinto.py`, `mente/jev.py` | Jev devolve o painel; todo o formato da API do Jev mora em `jev.py` |
| Racional | `mente/racional.py` | Nenhuma função aceita o painel: ele não tem como entrar no prompt |
| Reflexo | `mente/reflexo.py` | Regras fixas, sai logo depois do instinto, antes do racional terminar |
| Detector de conflito | `mente/conflito.py` | O Jev avalia o **rascunho** com as perguntas do painel, sem ver o painel; o conflito é a distância entre os dois vetores, calculada em código |
| Portão | `mente/portao.py` | Rompante se urgência ≥ θ **e** há conflito; senão, regulado |
| Integrador | `mente/integrador.py`, `mente/verbalizacao.py` | Vê rascunho, painel, nota e modo; nunca a cadeia de pensamento |
| Voz | `mente/voz/` | Só interface e conversão de marcas para tags do ElevenLabs v3; não chama a API |

## Evoluindo a mente: versões, rodadas e comparação

O projeto não decide por opinião: cada escolha de desenho vira **versão A e versão B**, roda a **mesma bateria**, mede, e a
melhor vence ([regra do projeto](CLAUDE.md)). A API e a CLI abaixo são essa máquina. Tudo roda local, só com a biblioteca
padrão do Python (3.11 ou mais novo, por causa do `tomllib`), e testado com o backend mock, sem custo.

### Versões como configuração

Uma versão é um arquivo em [`versoes/<id>.toml`](versoes/), versionado no git. Ela fecha modelos, θ, cortes, formato do
painel, fórmula de urgência, reavaliação, humor, cegueira do racional, persona, conhecimento, limite de comprimento e traz a
**ficha de hipótese** (hipótese, fonte, métrica, critério de confirmação e de refutação, escritos **antes** de rodar; os
critérios numéricos em `[[hipotese.confirma_se]]` e `[[hipotese.refuta_se]]` viram o veredito do `comparar`).

- **Versão existente nunca é sobrescrita.** O hash de cada arquivo (mais o da persona que ele usa) fica em
  `versoes/REGISTRO.json`; editar uma versão registrada dá erro (`VersaoAlterada`). Mudança = versão nova, com outro id.
- Cada variante muda **só** o que declara em `muda` em relação à sua `base` (um teste confere a diferença exata).
- `v1-base` reproduz exatamente a V1. A API só roda versões que existem; criar versão é escrever o arquivo.

| Versão | Muda (em relação à base) | Hipótese |
| --- | --- | --- |
| `v1-base` | (linha de base) | A V1 cumpre os três critérios de "pronto quando" com modelos reais |
| `controle-sem-ficha` | um único LLM, emoção só por prompt | As camadas, sem persona, acrescentam humanidade ao prompt único |
| `controle-persona` | um único LLM com a **mesma ficha e as mesmas memórias** no prompt | Controle obrigatório: se ele empata com as camadas, a tese cai |
| `controle-persona-sem-memorias`, `controle-persona-limitado` | idem, só com a ficha / com a ficha e a fronteira de conhecimento | Pares justos das versões sem memórias e de conhecimento limitado |
| `v2-painel-choice-score` | uma emoção dominante (Choice) + escalas (Score) no lugar de 7 sim/não | O lote de sim/não infla o "sim" e colapsa os painéis |
| `v2-urgencia-relativa` | rompante quando `urgência − controle ≥ θ` (controle cai com carga, excitação e rompantes recentes) | Rompantes raros e proporcionais |
| `v2-conflito-dois-tempos` | sinal precoce pela dispersão do painel (código) além do tardio | O painel antecipa o conflito que o rascunho confirma |
| `v2-reavalia-racional` | reavaliação devolvida só ao racional | A nota de conflito melhora a fala sem o racional ver o painel |
| `v2-reavalia-instinto` | racional faz releitura curta; o instinto lê de novo (painel novo) | Reavaliação fiel muda a emoção, não só o rascunho |
| `v2-humor-persistente` | `estado = base + inércia·(anterior − base) + impacto` | Estado em código faz a frase neutra soar diferente depois de provocações |
| `v2-racional-ve-painel` | o racional recebe o painel | H1 (cego soa mais humano) e H2 (contágio) |
| `v2-instinto-conteudo` | o instinto devolve também uma intuição de conteúdo | H3: instinto = emoção basta |
| `v2-comprimento-proporcional` | limite de palavras menor quanto maior a excitação | Fala curta quando a reação é forte soa mais humana |
| `v2-persona-integrador`, `v2-persona-ambos` | ficha da persona no integrador / nos dois | A persona tira o tom de assistente |
| `v2-persona-memorias` | memórias acesas por gatilho entram no instinto e no integrador | Memórias dão causa às reações |
| `v2-racional-dolphin/cydonia/nemo/euryale/hermes`, `v2-racional-integrador-cydonia`, `v2-integrador-nemo` | só o modelo do racional (e/ou do integrador) | Modelo sem comportamento de assistente soa mais humano |
| `v2-h7-racional-forte` × `v2-h7-racional-leve` | racional forte × leve sem travas, mesma persona | H7: o forte racionaliza o sentimento |
| `v2-conhecimento-limitado` | a persona limita o que sabe (fronteira no racional e no integrador) | H8: não saber tudo soa mais humano |

### Personas, memórias e conhecimento

`personas/<id>.json` = ficha (nome, idade, jeito de falar, valores, temperamento), `conhecimento` (o que sabe e o que não
sabe) e lista de memórias (`id`, `quando`, `texto`, `valencia` −1..1, `intensidade` 0..1, `emocoes`, `gatilhos`). A
recuperação é simples: casamento de gatilhos com a mensagem (sem acento), top-k por intensidade × relevância; a busca vetorial é
da V2. As memórias acesas entram no **instinto** (campos resumidos no state do Jev) e no **integrador**; o racional segue a
regra de cegueira da versão e o detector de conflito nunca as vê. Só há uma persona de exemplo mínima, para os testes.

### Bateria, rodadas e métricas

Bateria: [`testes/frases.txt`](testes/frases.txt) (10 frases soltas), [`testes/conversas.json`](testes/conversas.json) (4 conversas
curtas, com uma "sonda": a frase final também é lida isolada, para medir o efeito do histórico) e
[`testes/fora-do-mundo.txt`](testes/fora-do-mundo.txt) (perguntas fora do mundo de uma persona comum, para a onisciência).
Uma rodada roda a bateria contra uma ou mais versões, com N repetições, e grava tudo em SQLite (`saidas/`, fora do git) e um
**caderno de observação** legível (`saidas/caderno-<rodada>.md`: situação → o que sentiu → o que fez → o que disse → por quê →
custo e latência), que é o que vai para `docs/resultados/`.

Métricas por versão: as 3 de "pronto quando"; distância entre painéis e entropia; taxa de discordância; curva rompantes × θ;
latência por camada; custo real (`usage.cost`); comprimento; **higiene da fala** (escrita não latina, voz de assistente, mistura
de idioma); efeito do histórico (humor); **sensibilidade ao instinto** (H7: a mesma frase e o mesmo rascunho com o painel real e
com um painel neutro; mede quanto a fala muda; ligável por rodada, dobra as chamadas do integrador nas versões em que for ligada);
**onisciência** (H8: respostas de especialista a perguntas fora do mundo da persona; heurística: sem marca de humildade e com 25
palavras ou mais); e o **juiz cego**.

- **Juiz cego:** recebe a situação e duas falas (rompante + fala, sem reflexo), **sem rótulo de origem e em ordem embaralhada**
  (semente da rodada), e escolhe a que soa mais humana, com uma justificativa curta. O juiz e o prompt dele ficam em
  [`juizes/juiz-v1.toml`](juizes/) (modelo, temperatura, prompt), registrados como as versões: mudar o prompt = juiz novo.
  Por padrão cada versão é julgada contra o controle dela e contra a sua `base`.
- **Erro de fato não é veto.** É medido e mostrado no `comparar` e no caderno, mas não reprova versão nem bloqueia vencedor.
  O que continua proibido é o integrador inventar ou alterar fato que o racional afirmou: números na fala que o rascunho e
  a mensagem não têm aparecem como `taxa_contradicao_com_o_racional`.
- **Erro de provedor** (modelo indisponível, recusa por política de dados) é registrado na situação e no caderno; a versão é
  pulada depois de dois erros seguidos e a rodada continua.
- **Teto de custo:** a rodada para ao atingir o teto (`interrompida_teto`) e guarda o que já fez. Backend pago exige teto.

### CLI

```bash
python -m mente.rodada --versoes v1-base,controle-sem-ficha,v2-humor-persistente --bateria todas --repeticoes 2   # mock, sem custo
python -m mente.comparar --a v2-humor-persistente --b v1-base            # métricas lado a lado, placar do juiz, custo, veredito da ficha
python -m mente.estimativa --versoes v1-base,controle-sem-ficha --bateria todas --teto 0.50   # custo estimado antes de gastar
```

### API local

`python -m mente.api [--porta 8765]` escuta **só em 127.0.0.1**. Corpo e resposta em JSON.

| Rota | O que faz |
| --- | --- |
| `POST /conversar` | `{versao, mensagem, historico?, conversa_id?, backend?, teto_usd?}` → `reflexo`, `rompante`, `fala`, `modo`, `execucao_id` (com `conversa_id` o humor e os rompantes recentes seguem entre as chamadas) |
| `GET /rastro/{id}` | rastro completo de uma execução: painéis crus do Jev, nota, prompt do integrador, tempos, custo |
| `GET /versoes`, `GET /versoes/{id}` | as versões e uma versão (configuração resolvida e ficha) |
| `POST /rodadas` | `{versoes, bateria?, repeticoes?, teto_usd?, backend?, juiz?, pares?, sensibilidade?}` → 202 e o id; roda em segundo plano |
| `GET /rodadas/{id}` | estado, progresso e custo |
| `GET /comparar?a=&b=&rodada=` | métricas lado a lado, deltas, placar do juiz, custo e veredito da ficha |

```bash
curl -s -X POST 127.0.0.1:8765/conversar -H 'Content-Type: application/json' \
  -d '{"versao":"v2-humor-persistente","mensagem":"Duvido que você consiga, como sempre."}'
```

### A primeira bateria real

Custos estimados por `mente.estimativa` (tokens × preço; entradas = prompts reais montados com o mock, ÷ 3,5 caracteres por
token; saídas supostas: racional 250, integrador 200, juiz 80; preços em [`precos.toml`](precos.toml) com a fonte de cada um).
Calibração: a primeira rodada real da V1 custou US$ 0,000589 por frase em média; a estimativa para a `v1-base` dá cerca de US$ 0,00064
por turno (8% acima, a favor da segurança). O saldo da chave é de cerca de US$ 0,94 até 01/12; a bateria foi dimensionada para US$ 0,50 no total.

```bash
# variáveis do backend gateway já definidas no ambiente (MENTE_GATEWAY_URL, MENTE_GATEWAY_TOKEN_FILE); nenhuma chave na linha de comando
A=v1-base,controle-sem-ficha,v2-painel-choice-score,v2-urgencia-relativa,v2-conflito-dois-tempos,v2-reavalia-racional,v2-reavalia-instinto,v2-humor-persistente,v2-racional-ve-painel,v2-instinto-conteudo,v2-comprimento-proporcional
B=v2-persona-ambos,v2-persona-memorias,controle-persona,controle-persona-sem-memorias,v2-h7-racional-forte,v2-h7-racional-leve,v2-racional-nemo,v2-racional-cydonia,v2-integrador-nemo

# rodada 1 (estimativa US$ 0,456; teto US$ 0,47): 20 versões, 10 frases + 4 conversas (23 turnos), juiz cego, sensibilidade no par H7
python -m mente.rodada --backend gateway --teto 0.47 --versoes $A,$B --bateria frases,conversas --repeticoes 1 \
  --sensibilidade v2-h7-racional-forte,v2-h7-racional-leve

# rodada 2 (estimativa US$ 0,024; teto US$ 0,03): H8, perguntas fora do mundo da persona, 3 repetições
python -m mente.rodada --backend gateway --teto 0.03 --bateria fora-do-mundo --repeticoes 3 \
  --versoes v2-persona-ambos,v2-conhecimento-limitado,controle-persona-limitado,controle-persona-sem-memorias
```

Ficam fora desta bateria, por orçamento, `v2-racional-dolphin` (mesmo modelo do lado leve de H7), `v2-racional-euryale`,
`v2-racional-hermes` (US$ 0,03 por 23 turnos, só com saldo) e `v2-racional-integrador-cydonia`. Os preços dos modelos de personagem vêm da
listagem do OpenRouter de 28/11/2026; **o preço do modelo do juiz (`deepseek/deepseek-v4-pro`) é suposição** (`precos.toml`) e o id
deve ser conferido antes de rodar. O custo real que vale é o `usage.cost` de cada chamada.

### V2, Etapas 0 e 1: régua confiável e fala que nasce do sentimento

Código e versões prontos; **ainda sem bateria real** (só testes com mock). Plano em [`docs/plano-v2.md`](docs/plano-v2.md).

- **Dois juízes:** `--juizes juiz-v1,juiz-v2` (o v2 é de outra família e pergunta "qual soa como uma PESSOA falando, não qual
  está mais bem escrita ou mais curta"). Cada juiz tem a sua semente de ordem. O `comparar` e o caderno mostram o placar por
  juiz, a **concordância entre juízes**, o placar de **consenso** (só pares em que os juízes concordam), o **viés de
  comprimento** (fração de pares em que o vencedor é a fala mais curta) e o placar **equilibrado por tamanho** (razão de
  palavras entre 0,67 e 1,5). Critérios de ficha: `juiz_taxa_consenso`, `juiz_taxa_equilibrado`, `juiz_concordancia`,
  `juiz_vies_de_comprimento`; um critério pode declarar `contra = "base" | "controle"`.
- **Juiz humano:** `python -m mente.exportar_pares --rodada ID --pares a,b --saida pares.json` gera os pares cegos (id opaco,
  ordem embaralhada) e, à parte, `pares.json.gabarito.json`, que nunca vai a quem vota; `python -m mente.importar_votos --votos
  votos.json --gabarito pares.json.gabarito.json` calcula o placar humano.
- **Pauta:** `saida_racional = "pauta"` faz o racional devolver fatos, pontos, o que sabe e o que não sabe (sem frases prontas); o
  integrador escreve a fala a partir do painel, do humor, das memórias e da persona, sem transcrever a pauta.
- **Sem cacoete:** `cacoetes = "nenhum"` tira as marcas fixas e o "quer dizer" por regra; o integrador decide a forma.
- **Voz interior (H10):** `voz_interior = "do_painel" | "da_mensagem"`: um modelo leve escreve o sentimento em palavras (do painel
  do Jev, ou só da mensagem), em paralelo com o racional; o integrador a recebe junto com o painel; aparece no rastro e no caderno.
- **Métricas novas:** `copia_do_racional`, `taxa_cacoete` (e `taxa_quer_dizer`).
- **Versões:** `v5-pauta`, `v5-sem-cacoete`, `v5-pauta-sem-cacoete`, `v5-dalva-manaus`, `v5-caio-recife`, `v5-helena-porto-alegre`,
  `v5-voz-do-painel`, `v5-voz-da-mensagem`, cada uma com a ficha de hipótese escrita antes de rodar.

```bash
# rodada A (estimativa US$ 0,213; teto US$ 0,23): persona de teste, 23 turnos, dois juízes, sensibilidade nas três versões da H10
python -m mente.rodada --backend gateway --teto 0.23 --bateria frases,conversas --repeticoes 1 --juizes juiz-v1,juiz-v2 \
  --versoes controle-persona,v5-pauta,v5-sem-cacoete,v5-pauta-sem-cacoete,v5-voz-do-painel,v5-voz-da-mensagem \
  --pares v5-pauta:controle-persona,v5-sem-cacoete:controle-persona,v5-pauta-sem-cacoete:controle-persona,v5-voz-do-painel:controle-persona,v5-voz-da-mensagem:controle-persona,v5-voz-do-painel:v5-pauta-sem-cacoete,v5-voz-da-mensagem:v5-pauta-sem-cacoete \
  --sensibilidade v5-pauta-sem-cacoete,v5-voz-do-painel,v5-voz-da-mensagem

# rodada B (estimativa US$ 0,131; teto US$ 0,14): as três personas simuladas, cada uma contra o próprio controle
python -m mente.rodada --backend gateway --teto 0.14 --bateria frases,conversas --repeticoes 1 --juizes juiz-v1,juiz-v2 --pares controle \
  --versoes controle-dalva-manaus,v5-dalva-manaus,controle-caio-recife,v5-caio-recife,controle-helena-porto-alegre,v5-helena-porto-alegre
```

As duas rodadas somam US$ 0,344 estimados (tetos US$ 0,37). Os preços do `juiz-v2` (`meta-llama/llama-4-maverick`) e do modelo da voz
interior (`mistralai/mistral-nemo`) vêm da listagem do OpenRouter de 28/11/2026; confira antes de rodar. O custo real que vale é o
`usage.cost` de cada chamada.

## Como acompanhar

- [`docs/design.md`](docs/design.md): o documento de design completo, com fundamentos, papéis, modos de saída e pontos
  em aberto.
- [`docs/diario/`](docs/diario/): o diário de desenvolvimento. Cada passo vira uma entrada datada.
- Issues estão abertas para perguntas, críticas e referências. Críticas ao desenho são especialmente bem-vindas.

## Licença

[MIT](LICENSE).
