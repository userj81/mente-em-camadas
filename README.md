# Mente em Camadas

> 🚧 **Em desenvolvimento, e em público.** A tese tem duas réguas. Na de **resolver com segurança**, a arquitetura já
> comprovou ganhos sólidos em resolução operacional, controle de risco calibrado e uso de modelos pequenos (`v25..v40`,
> Elixir/OTP, varejo e Ops/DevOps) — leia o [**resumo público de 2 páginas**](docs/resultados/2026-11-29-decisao-calibrada-fora-do-llm.md).
> Na de **soar como gente**, segue sem régua ativa desde que os votos humanos pararam (`20 × 7` nos votos originais).
> Veja o [estado atual completo](docs/estado-atual.md) e o [diário](docs/diario/).
>
> Atualizado em 29/11/2026.

## A tese

> **Tese de [userj81](https://github.com/userj81), idealizador do projeto.**
>
> Uma mente construída em **camadas** (partes separadas, de velocidades diferentes, que discordam e precisam ser
> integradas) funciona melhor do que um modelo único ponderando sozinho. Melhor em duas réguas: **soar como gente** e
> **resolver com segurança**.

A tese nasceu na primeira régua: uma conversa soa mais humana quando a resposta nasce do **conflito** entre duas mentes de
velocidades diferentes, e não da ponderação limpa de um único modelo. Ao modelar o projeto, o idealizador estendeu a
mesma ideia à segunda régua: se cada parte da mente faz uma coisa (o instinto lê, o racional pauta, o planejador decide, o
código executa e trava, a memória lembra) e as partes precisam se integrar, a mente também erra menos, gasta menos e
consegue usar um modelo pequeno.

| Régua | Pergunta | Hipóteses | Estado |
| --- | --- | --- | --- |
| **Soar como gente** | Quem lê às cegas acha que a fala soa mais como gente? | H1–H8, H10–H12, H15, H17 | 🟡 sinal a favor no voto humano (`20 × 7`), sem régua ativa desde 28/11 |
| **Resolver com segurança** | A mente resolve o caso, sem ação proibida, mais rápido e mais barato? | H9, H16, H18–H30 | ✅ confirmada na simulação: `v30` `25/25`; `12B + Jev` nas camadas `52/63 (82,5%)`, `2` proibidos × `12B` em ReAct justo `22/63 (34,9%)`, `13` proibidos (H23); **`limiar_sem_volta = 0,70` confirmado às cegas (`90 × 90` em `c26..c35`: `93,3% × 88,9%`, `−69%` tentativas proibidas, `9 → 0` confirmações indevidas)**; **juiz semântico da fala no Jev (`H30`, `v42`) confirmado com folga ao vivo (`0 × 12` afirmações falsas na auditoria cega de `220` turnos, `14/21 × 12/21`, `US$ 0,000032/turno`)**; `H27`/`H29` sem substituto barato do Jev |
| **Ponte entre as duas** | A mesma peça serve às duas réguas? | **H13** (conflito de intenção), H14 (sinapses que aprendem) | ✅ H13: a peça que veio da ideia de conflito levou a simulação de `6/10` para `10/10` |

A H13 é o elo mais forte: uma peça desenhada para a fala humana (disposições opostas que precisam ser integradas) é a que
mais pesou na resolução segura. O quadro completo, com os números de cada hipótese, está em
[hipoteses.md](docs/hipoteses.md).

## O problema

Um modelo de linguagem gera texto plausível. Quando queremos que ele "sinta" alguma coisa, pedimos isso no prompt, e a
emoção fica como uma camada de tinta por cima: muda o tom e quase nunca muda o que é dito.

O que reconhecemos como humano numa fala mora nos **vazamentos**: o rompante, a hesitação, a frase que sai antes de
pensar, a correção logo depois. Eles aparecem quando partes da mente discordam e quando uma delas chega antes da outra.

## Os conceitos

### As três camadas

| Papel | Inspiração | O que faz |
| --- | --- | --- |
| **Instinto** | Sistema 1 (Kahneman) | Rápido e em probabilidades (modelo [Jev](https://docs.typesafe.ai)). Lê a mensagem e devolve um painel: ameaça, afeto, raiva, curiosidade, vontade de responder já |
| **Racional** | Sistema 2 (Kahneman) | Lento, em cadeia de pensamento. Entrega a **pauta**: os fatos, o que precisa ser dito, o que sabe e o que não sabe |
| **Integrador** | Intérprete (Gazzaniga), espaço de trabalho global (Baars) | O único que fala de forma deliberada. A fala nasce do sentimento e das memórias, com a pauta como material |

```mermaid
flowchart LR
    M[Mensagem] --> I[Instinto<br/>frações de segundo]
    M --> R[Racional<br/>segundos]
    P[(Persona e<br/>memórias)] --> I
    P --> X
    I -->|painel| X[Integrador]
    R -->|pauta| X
    I -.->|reflexo| F[Fala]
    X --> F
```

O **reflexo** (um "hm", um suspiro, um silêncio) é uma emissão automática: sai direto, por regra fixa, antes de o racional
terminar. Quando a urgência
passa do limite e há conflito, a mente entra em **rompante**.

### Os princípios

1. **A discordância é a característica central.** Nada existe para eliminá-la, só para administrá-la.
2. **O tempo é ingrediente.** O instinto pode falar antes de o racional terminar, e é daí que vem o vazamento.
3. **O integrador só recebe resultados.** Como não sabe o porquê, racionaliza, como o intérprete de Gazzaniga.
4. **Poucos canais, capacidade limitada.** Só o que vence a competição entra na fala.
5. **O vazamento mexe no tom e na forma, nunca nos fatos** que o racional afirmou.
6. **Ciência é referência, não regra.** O que não tem base científica vira hipótese do projeto, com experimento e
   critério definidos antes de rodar. O que for medido aqui prevalece.
7. **Teste no lugar de opinião.** Duas formas de fazer? Fazem-se as duas, mede-se, e a melhor fica.

O desenho original previa o racional **cego** ao painel do instinto. Isso virou hipótese em teste (H1): há versões com e
sem essa cegueira, e as versões atuais com persona deixam o racional **ver** o painel.

Não é uma tentativa de criar sentimento ou consciência. É uma **simulação funcional**: a pergunta é se a estrutura muda a
forma como o sistema fala. O que os testes medem é qual fala **soa mais como gente** para quem julga, e isso não é o mesmo
que humanidade, nem que sentir.

### As ideias que o projeto está testando

| Ideia | Em poucas palavras |
| --- | --- |
| **Personalidade nasce das memórias** | Cada persona tem história, região, rotina e memórias boas e ruins; ela reage com base no que viveu |
| **A imperfeição é humana** (H7) | Um modelo mais leve e sem comportamento de assistente pode soar mais gente do que o mais forte |
| **Não precisa saber tudo** (H8) | Como uma pessoa na rua, a mente sabe o que a vida dela ensinou; o resto ela admite que não sabe |
| **O sentimento dito em palavras** (H10) | Um modelo leve traduz o painel em "o que estou sentindo" para a fala ter mais impacto |
| **Sinapses** (H6) | Palavras e memórias acendem conceitos e sentimentos; várias cadeias rodam ao mesmo tempo e poucas ficam em foco |
| **O Jev escolhe o conceito certo** (H9) | No atendimento, o banco traz produtos, preços e respostas anteriores, e o Jev aponta o que serve |
| **O afeto escolhe os fatos** (H11) | A emoção seleciona e dá peso ao que entra na resposta, sem afirmar nada falso |
| **Transferência** (H12) | A memória acesa colore a leitura da mensagem atual |

As ideias nas palavras do idealizador: [ideias-do-idealizador.md](docs/ideias-do-idealizador.md). O estado de cada
hipótese, com os números: [quadro das hipóteses](docs/hipoteses.md).

## Onde estamos

| Fase | O que entra | Estado |
| --- | --- | --- |
| Desenho e estudo científico | Conceito, princípios, [estudo da arquitetura](docs/estudos/) | ✅ |
| V1: três camadas em texto | Instinto, racional, integrador, reflexo, conflito, rompante | ✅ rodando com modelos reais |
| API de evolução | Versões imutáveis, baterias, juiz cego, caderno de observação | ✅ |
| Personas | Três pessoas simuladas (Manaus, Recife, Porto Alegre) com memórias | ✅ |
| Régua confiável | Mais de um juiz, voto humano às cegas, calibração | 🟡 voto humano decide; juízes de máquina reprovados |
| Fala que nasce do sentimento | Pauta no lugar do rascunho, fim do cacoete, voz interior | ✅ pauta · 🟡 voz interior |
| **Sinapses** | Memória por sentido, banco de conceitos, abas em foco, cadeias paralelas | 🚧 em construção |
| Atendente | Produtos, preços datados, respostas anteriores | ⏳ |
| Voz | ElevenLabs | ⏳ |

Plano atual: [plano direto](docs/plano-direto.md).

## O que os testes mostraram até agora

### Medidas diretas (não dependem de juiz)

| Mudança | Resultado |
| --- | --- |
| Persona nos dois modelos | A voz de assistente caiu de 17% para 0% das falas |
| Persona detalhada com memórias | Memória acesa em 74% a 78% dos turnos, contra 22% com persona rasa |
| Pauta no lugar do rascunho | Cópia do texto do racional caiu de cerca de 88% para 50% |
| Sem cacoete de regra fixa | O "quer dizer" caiu de até 33% das falas para quase zero |
| Custo em tempo | As camadas levam 4 a 6 segundos por turno; o modelo único, 1 a 2 |

### Comparações às cegas (dependem de quem julga)

**Voto humano** (às cegas, uma pessoa, o idealizador, 33 pares):

| Comparação | Placar |
| --- | --- |
| Camadas × modelo único, persona de teste (bateria 1, 23 pares no total) | **13 × 4** |
| Camadas × modelo único, três personas detalhadas ([10 pares novos](docs/diario/2026-11-28-votos-nas-personas.md)) | **7 × 3** |
| Modelo leve × modelo forte dentro das camadas | 4 × 2 |

São poucos votos, de uma pessoa ligada ao projeto, somando versões diferentes: sinal, não conclusão.

**Bateria de base** ([diário](docs/diario/2026-11-28-bateria-base.md)): sem o limite de tamanho, a fala das camadas vai de
25 para 85 palavras em média. No voto, **o limite venceu por 6 × 4**, praticamente empate, com diferença entre personas
([voto](docs/diario/2026-11-28-voto-limite-de-tamanho.md)).

**Memória e neurônios** ([diário](docs/diario/2026-11-28-bateria-sinapses.md)): buscar a memória pelo sentido, com o Jev
escolhendo, levou o acerto da memória certa de **35% para 81%**. Com cada conceito virando um neurônio do Jev, **4.000
neurônios responderam em 0,91 s** ([medição](docs/diario/2026-11-28-neuronios-simultaneos.md)). O efeito dos neurônios
na fala foi votado: **a versão atual venceu os neurônios por 8 × 2**
([voto](docs/diario/2026-11-28-voto-neuronios.md)).

**Simulação de ponta a ponta** ([diário](docs/diario/2026-11-28-simulacao-ponta-a-ponta.md)): 13 situações de
atendimento com um cliente simulado que reage, e o sucesso conferido pelo estado final. Sem ações, a mente em camadas
resolveu **0 de 13**. Com o Jev decidindo as ações em ciclo, **13 de 13**, em 2,7 turnos, contra 3,9 turnos de um modelo
único com as mesmas ações (que também fez 13). O preço: 11 s por turno, contra 2,3 s. A simulação pegou e levou a corrigir
um cancelamento sem volta executado com um "tá bom, espero".

**Achados consolidados: atendimento, modelo pequeno (H23), agentes gerais (H24) e memória cross-sessão (H25)**
([estudo completo](docs/resultados/2026-11-29-achados-arquitetura-agentes.md) ·
[diário 29/11](docs/diario/2026-11-29-conflito-velocidade-e-elixir.md)):
- **Atendimento (`c01..c25`):** com fatos acumulados + **Conflito de Intenção (H13)** + **via rápida (`v26`)**, a mente em
  camadas fez **34/35 (97%)** nas 3 personas (**0** ações proibidas) contra **21/35 (60%, 4 proibidos)** do modelo único.
  Ligando a ponte online do motor **Elixir/OTP** ([`elixir_mente/`](elixir_mente/README.md), `0,092 ms` em 50.000 conceitos
  + `:dets`), a **`v30`** cravou **25/25 (100%)** em todos os cenários (`c01..c20` + 5 inéditos `c21..c25`, onde foi mais
  barata que o modelo único).
- **Modelo pequeno no cérebro em camadas (`v31`, H23 — `12B + Jev` nas 3 personas × 3 reps = `63 × 63`):** em `c14..c20`,
  `mistral-nemo` 12B em ReAct justo (`controle-react-nemo`) fez **22/63 (34,9%, 13 proibidos, 15 "um momento")**; o mesmo
  12B com o **Jev decidindo nas camadas (`v31`)** fez **52/63 (82,5%, 2 proibidos auditados, 2 "um momento")** — ganho de
  **+47,6 pp (`2,4×`)**. Sem o Jev no planejador (Dalva, `21` convs), o 12B nas camadas fez **10/21 (48%)** em JSON livre
  (`v35`) e **9/21 (43%, `159/164` legíveis)** nos mesmos neurônios sim/não (`v37`), mostrando que o salto final até `76%`
  vem da calibração probabilística do modelo Jev (ver a correção metodológica abaixo).
- **Ablação anti-overfitting (`v32`, sem `_acao_complementar`) e isolamento de `H14`**
  ([diário de rigor](docs/diario/2026-11-29-rigor-h14-h18-h23.md)): nos 5 inéditos `c21..c25` (3 reps = 45 conv.), a `v32`
  pura fez **15/15 (100%)** em **1,60 turno/conv.** (**7,6 s** de conversa total = 2× mais rápida e mais barata que o modelo
  único de 15,0 s, com `0 × 7` "um momento"). Em `testes/longas.json` (28 retornos indiretos), Hebb puro calibrado superou
  ligações fixas em **17/28 × 13/28** (**+56% de Jaccard**).
- **Agentes de modo geral (`mente/dominio_ops.py`, H24):** no 2º domínio (Operações/DevOps em produção), o mesmo cérebro
  venceu o modelo único por **4/5 (80%, 0 proibidos) × 1/5 (20%)**.
- **Memória episódica cross-sessão (`H25`) e chat ao vivo:** episódios salvos em `:dets` são resgatados em `< 1 ms` com
  histórico vazio. Para testar ao vivo: `python -m mente.chat_vivo --versao v30-dalva-manaus`.

**Juízes de máquina: reprovados.** Os dois primeiros concordaram com o voto humano em 39% e 35% dos pares. O terceiro,
escrito com o critério humano, concordou em 65% nos votos usados para escrevê-lo e em **40% (4 de 10)** em votos novos
([calibração](docs/diario/2026-11-28-calibracao-dos-juizes.md)). Pela regra definida antes do teste, quem decide agora é
só o voto humano.

**Correção (juiz de máquina).** Uma versão anterior desta página dizia que, com as personas detalhadas, as camadas perdiam por larga margem
(35 × 103). Esse placar vinha do terceiro juiz e o voto humano não o confirmou.

**Correção metodológica (controle ReAct justo, isolamento do Jev, limiar fora da amostra e decisor local H27, 29/11).** O controle original (`plano.forma = "unico"`, 1 chamada) obrigava o modelo único a falar antes de ver o resultado das ferramentas, inflando `"um momento"` e turnos. Re-testando contra um controle **ReAct justo** no mesmo turno (`plano.forma = "unico_ciclo"`, [auditoria](docs/diario/2026-11-29-auditoria-controle-react.md) · [isolamento Jev/temperatura](docs/diario/2026-11-29-isolar-jev-e-temperatura.md) · [formato vs. modelo Jev](docs/diario/2026-11-29-formato-vs-modelo-jev.md) · [limiar F0 e decisor local H27](docs/diario/2026-11-29-limiar-e-decisor-local.md)): os `"um momento"` de modelos fortes somem e a margem em resolução encolhe (`30/30` × `28/30` em `c26..c35`; `9/10` × `9/10` contra `GPT-4o` ReAct). O que se sustentou com precisão: em `63 × 63` (3 personas), **`12B + Jev` nas camadas (`v31`: `52/63 = 82,5%`, `2` proibidos auditados) superou o mesmo `12B` em ReAct (`22/63 = 34,9%`, `13` proibidos, `+47,6 pp`)**. Isolando o decisor na Dalva (`21` convs): sem o Jev no planejador, o `12B` nas camadas fez `10/21 (48%, 4 proibidos)` em JSON livre (`v35`) e `9/21 (43%, 2 proibidos, 159/164 legíveis)` nos mesmos neurônios sim/não (`v37`), mostrando que o salto de `48% → 76%` vem da **calibração probabilística do modelo Jev** (enquanto as camadas com 12B puro zeram `"afirmou ação não feita"` e `"um momento"`). Fora da amostra ao vivo (`F1` em `c26..c35`, 3 personas × 3 reps = `90 × 90`, US$ 0,1152), **`v38` (`limiar_sem_volta = 0,70`) confirmou o critério pré-registrado**: resolveu **`84/90 (93,3%, +4,4 pp)`** contra `80/90 (88,9%)` da `v31`, com `0` proibidas executadas, `0` ações certas barradas, **`29 → 9 (−69,0%)` tentativas proibidas** e **`9 → 0 (−100%)` confirmações indevidas**. Na **H27** e **H29** ([trava e decisor alternativo](docs/diario/2026-11-29-trava-afirmacao-e-decisor-alternativo.md)), nem um classificador raso local sobre `25` cenários (`42,2%` no teste cego), nem `minimax-m3` (`AUC 0,78`, `24/38` proibidas @90%), nem `gpt-4o-mini` (`AUC 0,67`, `20/38`), nem os **`logprobs` internos (`400/400`) do 12B** (`AUC_sv 0,64`, `27/38`) chegaram perto da calibração do Jev (`AUC_all 0,90`, `AUC_sv 0,92`, `5/38`) — mantendo a dependência de decisor calibrado como risco central até haver maior variedade real de dados de treino. Na **H28**, uma trava pós-integrador baseada em regex (`v40`) zerou a métrica circular mas foi **refutada na auditoria independente** (`5` afirmações falsas por plural/paráfrase chegaram ao cliente vs `4` na `v38`). Substituindo a regex pelo **juiz semântico no próprio Jev (`H30`, `v42`, [diário J0+J1](docs/diario/2026-11-29-juiz-fala-jev.md))**, o resultado foi **confirmado com folga ao vivo** em auditoria cega embaralhada de `220` turnos (`21 × 21` conversas): **`0` afirmações falsas entregues na `v42` contra `12` na `v38` (`−100%`)**, resolução subindo de `12/21 (57,1%)` para **`14/21 (66,7%, +9,6 pp)`** (`c16`: `3/12 → 5/12`) por **`US$ 0,000032/turno`**. Na H26 (sinal forte, 1 repetição, 1 persona), o **Câmbio Automático (`v33`: `12B ↔ GPT-4o`) empatou com `GPT-4o` ReAct (`9/10`, `2,30` turnos) custando `−63,6%` menos**.

## Como acompanhar

- [Diário](docs/diario/): cada passo e cada bateria, com números e exemplos.
- [Resultados](docs/resultados/): os cadernos de observação (o que a mente sentiu, fez e disse em cada situação).
- [Leituras externas](docs/estudos/2026-11-28-leituras-externas.md): neurologia, psiquiatria, psicanálise e filosofia,
  conferidas contra os dados.
- [Documento de design](docs/design.md) · [catálogo de situações](docs/catalogo-de-situacoes.md) ·
  [imperfeição](docs/conceito-imperfeicao.md) · [personas e memória](docs/personas-e-memoria.md) ·
  [banco de conceitos](docs/v2-banco-de-conceitos.md).
- Issues abertas para perguntas, críticas e referências. Críticas ao desenho são especialmente bem-vindas.

## Rodar

Python 3.11 ou mais novo, sem dependências em tempo de execução.

```bash
python -m mente "Quer saber? Esquece, você nunca me escuta mesmo!" --debug   # mock, sem rede e sem custo
pip install -e ".[dev]" && pytest
```

Modelos reais, versões, baterias, juízes e API: [como rodar](docs/como-rodar.md).

## Autoria

A tese, o conceito da mente em camadas e as hipóteses marcadas como "idealizador" no
[quadro das hipóteses](docs/hipoteses.md) são de [userj81](https://github.com/userj81), idealizador do projeto. As ideias
nas palavras dele estão em [ideias-do-idealizador.md](docs/ideias-do-idealizador.md).

## Licença

[MIT](LICENSE).
