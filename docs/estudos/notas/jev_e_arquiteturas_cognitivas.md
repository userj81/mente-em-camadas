# Jev como "subconsciente" e o que as arquiteturas cognitivas ensinam

Convenção: **[DOC]** = o que a TypeSafe/OpenRouter afirmam sobre o próprio produto; **[IND]** = avaliação independente (paper acadêmico); **[INF]** = inferência minha a partir das fontes.

## 1. O que o Jev é de fato: saídas, API, latência, preço, limites e histórico

### Takeaway
O Jev é um modelo de decisão que não gera texto. Ele responde perguntas tipadas (Choice, Noul, Score, Box) sobre um "state" e devolve probabilidades. Uma avaliação independente com 346 mil requisições confirma que as probabilidades de Choice são bem calibradas, que a latência média é de 0,36 s e que o custo é muito baixo. A mesma avaliação mostra três fraquezas que pesam neste projeto: emoção com rótulo ruidoso, perguntas de sim ou não em lote que superestimam o "sim", e uso fraco do histórico.

### Cited Findings
**Interface e saídas [DOC]**
- O Jev é "a structured decision model from TypeSafe, and the first of its System One models". Ele "does not produce reasoning traces, explanations, or free-form text" e "not a drop-in replacement for a chat model". — [Guia do Jev no OpenRouter](https://openrouter.ai/docs/guides/community/jev)
- Primitivas [DOC]:
  - Choice devolve a opção escolhida, uma probabilidade por opção e uma confiança.
  - Noul devolve P(sim).
  - Score devolve a posição ponderada por probabilidade, a probabilidade de cada nível e uma confiança.
  - Box devolve as bordas de uma região da imagem e uma confiança. Exige a 1.14; a 1.13 responde 400.

  — [Guia OpenRouter](https://openrouter.ai/docs/guides/community/jev)
- Limites das primitivas [IND]: Choice aceita até 255 opções; Score usa uma rubrica de 2 a 10 níveis descritos. Todas as perguntas de uma requisição compartilham o state, mas "are answered independently". — [Deußer et al., arXiv 2609.37647](https://arxiv.org/pdf/2609.37647)
- Endpoints [DOC]: `POST https://openrouter.ai/api/alpha/decisions` (o caminho contém "alpha") e `POST https://openrouter.ai/api/v1/systemone`.
  - A requisição leva `model`, `state` (texto e imagens) e `questions`, um objeto com chaves; a resposta vem indexada pelo nome da pergunta e traz `usage.cost` em USD.
  - IDs: `typesafe/jev-1.14`, o alias `~typesafe/jev-latest` e `typesafe/jev-1.13`.
  - Imagem e Box são recursos iniciais cujo formato "can change between releases". O guia não rotula o Jev inteiro como alpha.

  — [Guia OpenRouter](https://openrouter.ai/docs/guides/community/jev)
- Várias perguntas por chamada [DOC]: o modelo aceita "one or more typed questions". — [Guia OpenRouter](https://openrouter.ai/docs/guides/community/jev)
- Várias perguntas por chamada [IND]: no GoEmotions, os autores mandaram 28 Noul em uma requisição (765 tokens de entrada contra 559 de uma pergunta só). — [Deußer et al.](https://arxiv.org/pdf/2609.37647)
- Mecanismo das várias perguntas, segundo a revisão: o estado é codificado uma vez e compartilhado entre M "cabeças" de decisão (o "parallel sampler"). — [Roitman, "Hitchhiker's Guide to System 1 Models", arXiv 2610.33775](https://arxiv.org/pdf/2610.33775)

**Contexto [DOC]**
- A janela é de 262.144 tokens (state + perguntas). Acima de ~32.000 bytes de texto, ou com imagem, entra o "long-context mode", que a TypeSafe descreve como mais lento e menos preciso. — [Guia OpenRouter](https://openrouter.ai/docs/guides/community/jev)
- O paper, sobre a 1.13, registra um limite de 32k tokens para o state mais a pergunta mais longa. — [Deußer et al.](https://arxiv.org/pdf/2609.37647)
- O guia não fala de histórico de conversa nem de memória. — [Guia OpenRouter](https://openrouter.ai/docs/guides/community/jev)

**Treino**
- O guia não descreve o treino. — [Guia OpenRouter](https://openrouter.ai/docs/guides/community/jev)
- A revisão diz que o treino usa "RLCD", método proprietário com quatro princípios divulgados: objetivo de calibração, regras de pontuação estritamente próprias (Brier, log-loss), só tarefas estruturadas com resultado verificável e nenhuma geração de texto livre. Encoder transformer bidirecional, número de parâmetros não divulgado. — [Roitman](https://arxiv.org/pdf/2610.33775)
- A revisão foi escrita com auxílio de LLM e pede verificação independente das afirmações. — [Roitman](https://arxiv.org/pdf/2610.33775)

**Latência**
- [DOC, via secundária]: "TypeSafe reports latencies of 70–500ms", "~200× speedup and ~400× cost reduction" contra LLM. O próprio autor da revisão chama isso de "vendor-reported" e diz que não há benchmark independente controlado. — [Roitman](https://arxiv.org/pdf/2610.33775)
- [IND]: latência média de 0,36 s por requisição, medida no cliente e com a rede incluída, a 32 requisições concorrentes. "Throughput was limited by the rate limit rather than by the service." — [Deußer et al.](https://arxiv.org/pdf/2609.37647)
- O guia do OpenRouter não traz número de latência. — [Guia OpenRouter](https://openrouter.ai/docs/guides/community/jev)

**Preço**
- [DOC]: US$ 0,042 por milhão de tokens de entrada; saída grátis. — [Página do modelo no OpenRouter](https://openrouter.ai/typesafe/jev-1.14); [Guia OpenRouter](https://openrouter.ai/docs/guides/community/jev)
- [IND]: 346.009 requisições e 217,9 milhões de tokens custaram US$ 9,15, em média 630 tokens por requisição. — [Deußer et al.](https://arxiv.org/pdf/2609.37647)

**Limite de taxa**
- O guia não publica limite de taxa. — [Guia OpenRouter](https://openrouter.ai/docs/guides/community/jev)
- O paper confirma que o limite existe, mas não dá o valor. — [Deußer et al.](https://arxiv.org/pdf/2609.37647)

**Desempenho e calibração [IND]**
- Avaliação zero-shot da jev-1.13.0 em 37 datasets:
  - 95–99% de acerto em IMDB, SST-2, HellaSwag e ARC.
  - Melhor que o Qwen3.8-27B em 27 de 37 datasets e melhor que o Gemma-4-E4B em todos.
  - ECE agregado das Choice de 0,028.

  — [Deußer et al.](https://arxiv.org/pdf/2609.37647)
- **Emoção é o ponto fraco**:
  - No dataset Emotion (rótulos tirados de hashtags, ruidosos), o acerto foi de 58,5% e o ECE de 0,279, o pior calibrado da suíte.
  - Sentimento em 5 classes (SST-5) teve 57,9%.
  - Score correlaciona bem com notas humanas em tarefas simples (STS-B ρ≈0,89; SST-5 ρ≈0,85) e mal em julgamentos finos (SummEval e HelpSteer2, ρ de 0,28 a 0,56).

  — [Deußer et al.](https://arxiv.org/pdf/2609.37647)
- **Lote de sim ou não superestima o "sim"**:
  - No GoEmotions (28 Noul), a média de P(sim) foi 0,209 contra uma taxa real de 0,041 (ECE 0,168).
  - "Because each Noul is answered in isolation, Jev has no notion that only one or two of 28 emotions usually apply."
  - O ranqueamento é bom (AUROC 0,873), mas com corte em 0,5 o macro-F1 cai para 0,243.
  - Ajustar os limiares sobe o macro-F1 para 0,353; o limiar mediano ótimo foi 0,86.

  — [Deußer et al.](https://arxiv.org/pdf/2609.37647)
- **Histórico pouco usado**:
  - Em tarefas sequenciais, 44,7% dos passos repetem um dos dois anteriores, e ele chega a repetir a mesma ação 46 vezes "although the history shows every repetition".
  - "Placing the history in the state is therefore not sufficient for a model that answers each request in a single pass to act on it."
  - Os autores sugerem que acompanhar o episódio fique "to the surrounding harness".

  — [Deußer et al.](https://arxiv.org/pdf/2609.37647)
- A calibração das Choice "does not carry over to the sequential setting": no ALFWorld o ECE foi de 0,247. — [Deußer et al.](https://arxiv.org/pdf/2609.37647)
- O desempenho cai muito em idiomas de poucos recursos, e a queda acompanha o idioma, não a tarefa. — [Deußer et al.](https://arxiv.org/pdf/2609.37647)

**Falhas que a própria TypeSafe lista [DOC]**
- São nove: leitura literal (responde ao que está escrito, não à intenção), matemática, datas, indireção e dupla negação, estado grande com detalhe irrelevante, conteúdo adversarial (instrução injetada no state muda a resposta), instruções contraditórias, viés pela primeira opção da Choice e geração de texto. — [TypeSafe, model-jaggedness jev-1.13](https://docs.typesafe.ai/model-jaggedness/jev-1.13)
- "Probabilities differ between models, so thresholds must be set for each model." — [Guia OpenRouter](https://openrouter.ai/docs/guides/community/jev)

**O rótulo "System One"**
- A revisão adota System 1/2 "as a conceptual analogy… not as a claim that neural network architectures implement human dual-process cognition in any mechanistic sense". — [Roitman](https://arxiv.org/pdf/2610.33775)
- A mesma revisão cita críticas à própria teoria dual: Osman; Keren e Schul; Kruglanski e Gigerenzer. — [Roitman](https://arxiv.org/pdf/2610.33775)

### Inferences
- [INF] O Jev é um classificador e avaliador rápido e calibrado, com probabilidades confiáveis em tarefas de gist. "System One" é rótulo de marketing e analogia computacional (uma passada, saída estruturada), não um modelo de intuição afetiva.
  - O que casa com o Sistema 1 de Kahneman é a velocidade e o paralelismo.
  - Não casam: associação, afeto aprendido por experiência, estado que persiste.
- [INF] O painel com 7 Noul de emoção numa chamada reproduz exatamente o caso GoEmotions. Duas consequências:
  - É de esperar P(sim) inflado em várias emoções ao mesmo tempo, o que vira o "painel no meio" ou "tudo um pouco ligado" que o design já teme.
  - Limiar fixo em 0,5 é errado. É preciso calibrar limiar por pergunta com as frases de teste, ou trocar as 7 Noul por uma Choice de emoção dominante, que distribui a probabilidade num simplex e já sai normalizada, mais Score para intensidade.
- [INF] Valência e excitação de 1 a 5 cabem bem em Score, mas a ordinalidade fina tem correlação moderada. Usar 3 níveis bem descritos em vez de 5 tende a ser mais estável. É hipótese a testar, não fato medido.
- [INF] A latência real (~0,36 s com a rede) é compatível com "frações de segundo" e com chegar antes de um LLM com cadeia de pensamento (segundos). O princípio 2 ("o tempo é ingrediente") é viável.
- [INF] Contexto de conversa: o Jev aceita o histórico no state, mas a evidência diz que ele usa pouco o histórico. O "estado do personagem" (humor, o que já foi dito) deve ser mantido por código e passado ao Jev como campos resumidos, não como transcrição longa. Isso também evita o long-context mode acima de 32 KB.
- [INF] A leitura literal e a falta de defesa contra injeção pesam: ironia e provocação do usuário podem enganar o instinto. Num personagem, isso pode ser aceitável como "instinto ingênuo", mas precisa estar nas frases de teste.
- [INF] O custo é desprezível. 10 frases de teste × 2 chamadas × ~1.000 tokens dá ~US$ 0,000001. O custo da conversa é dominado pelos LLMs.

### Gaps
- Limite de taxa numérico, SLA e retenção de dados: não publicados no guia, não confirmados.
- Desempenho em português brasileiro, especialmente ironia e gíria: nenhuma fonte mede. O português não é idioma de poucos recursos, então a queda deve ser pequena [INF], sem confirmação.
- Variância entre execuções (determinismo): o paper rodou cada requisição uma vez e não mediu.
- A latência de 70–500 ms "da TypeSafe" chegou por fonte secundária; não encontrei a página primária da TypeSafe com esses números.
- A data de lançamento (setembro de 2026) aparece só em fontes secundárias.
- Não li as páginas da Spring AI e da Vercel que apareceram na busca.

## 2. É sólido usar o mesmo Jev como instinto e como detector de conflito?

### Takeaway
Tecnicamente funciona e custa pouco, mas há três riscos documentáveis:
- **Ancoragem/eco:** o painel vai no state do detector.
- **Erro correlacionado:** mesmo modelo, mesmos vieses de leitura literal.
- **Pergunta mal posta:** "há conflito?" é indireção, falha listada pela própria TypeSafe.

O melhor é calcular o conflito em código, como uma distância entre o painel e a avaliação do rascunho, usando o Jev só para medir o rascunho com as mesmas perguntas.

### Cited Findings
- Em uma requisição, as perguntas são respondidas de forma independente sobre o mesmo state. — [Deußer et al.](https://arxiv.org/pdf/2609.37647)
- Falhas documentadas que pesam aqui: "indirection" e multi-hop, estado grande com detalhe irrelevante e instruções contraditórias. — [TypeSafe jaggedness](https://docs.typesafe.ai/model-jaggedness/jev-1.13)
- O Jev "does not treat state as hostile by default, so… misleading framing can change answers". Um painel colocado no state funciona como enquadramento. — [TypeSafe jaggedness](https://docs.typesafe.ai/model-jaggedness/jev-1.13)
- O Jev se sai bem em tarefas de NLI e contradição, mas com queda em ANLI. A suíte inclui detecção de contradição como caso de uso típico de System One. — [Deußer et al.](https://arxiv.org/pdf/2609.37647)
- O SOFAI separa os solvers rápidos e lentos de um **agente metacognitivo** distinto, que decide quando acionar o lento. O juiz não é o próprio solver rápido. — [Booch et al., "Thinking Fast and Slow in AI", arXiv 2010.06002](https://arxiv.org/abs/2010.06002v2); [AAAI 2021](https://ojs.aaai.org/index.php/AAAI/article/view/17765)
- No SwiftSage, a troca entre o rápido e o lento é uma heurística explícita escrita pelos autores, não um julgamento do módulo rápido. — [Lin et al., arXiv 2305.17390](https://arxiv.org/abs/2305.17390v2)

### Inferences
- [INF] Se o detector recebe o painel no state e uma pergunta como "o rascunho contradiz este estado emocional?", ele tende a ser enquadrado pelo painel e pela leitura literal. O risco é mais de **falso conflito ou falso acordo por enquadramento** do que de "eco" no sentido estrito.
- [INF] Desenho mais robusto, que mantém a escolha "Jev de novo" e corta o eco:
  - (a) Rodar no **rascunho** do racional as mesmas perguntas do painel (valência, excitação, emoção dominante), sem mostrar o painel.
  - (b) Calcular o conflito em código: diferença de valência e excitação, emoção dominante diferente, divergência entre as distribuições.
  - Assim o detector fica cego ao painel, como o racional, e a nota de conflito passa a ser uma medida reproduzível. É o papel de "metacognição" do SOFAI implementado como regra.
- [INF] Erro correlacionado: se o Jev lê mal uma ironia no instinto, lerá mal no detector também. Para os casos de teste com ironia, vale um juiz diferente (o LLM integrador ou um LLM pequeno) como controle.

### Gaps
- Nenhuma fonte testa o Jev julgando a coerência entre texto e um vetor afetivo. É inferência a validar nas 10 frases de teste.

## 3. O que as arquiteturas cognitivas com emoção e processos duplos implementam e o design não tem

### Takeaway
As arquiteturas clássicas modelam três coisas ausentes na V1:
- **Avaliação (appraisal)** explícita do evento em dimensões como relevância, congruência com metas, agência, controle e expectativa.
- **Humor** que persiste e decai em direção a uma linha de base, influenciando e sendo influenciado pela emoção.
- **Personalidade/linha de base** como parâmetros.

O design já reconhece "humor persistente" como ponto aberto. A literatura indica que ele é central, não opcional.

### Cited Findings
- **Soar + appraisal (Marinier, Laird e Lewis 2009):** une a teoria de controle cognitivo PEACTIDM à teoria de appraisal; a emoção nasce das avaliações feitas no próprio ciclo cognitivo. Os autores dizem que a integração serve para outras arquiteturas, como o ACT-R. — [Cognitive Systems Research 10 (2009) 48–69, PDF](https://web.eecs.umich.edu/~soar/sitemaker/docs/pubs/marinier_laird_lewis_jcsr_2008_computationalunification.pdf); [dblp](https://dblp1.uni-trier.de/rec/journals/cogsr/MarinierLL09.html)
- **EMA (Marsella e Gratch 2009):** modelo de processo de appraisal e coping. O argumento central é que um modelo de emoção precisa explicar reações **rápidas e lentas** e a dinâmica no tempo ("process validity" como critério de avaliação). — [Resumo, Northeastern](https://www.khoury.northeastern.edu/home/marsella/publications/abstracts/MarsellaCSR09-abstract.html); [PDF](https://www.cs.uky.edu/~sgware/reading/papers/marsella2009ema.pdf)
- **WASABI (Becker-Asano e Wachsmuth):**
  - Afeto no espaço PAD (prazer, ativação, dominância) com categorização em emoções discretas.
  - Influência mútua entre valência emocional e valência de humor, gerando um estado contínuo que se reequilibra sozinho.
  - Forças que devolvem o afeto ao ponto (0,0,0) e uma variável de tédio que sobe sem estímulo.
  - Emoções secundárias (esperança, alívio, "medo confirmado") eliciadas de forma congruente com o humor.

  — [AAMAS 2010, PDF](https://cs.uwaterloo.ca/~jhoey/teaching/cs886-affect/papers/WASABIAAMAS2010.pdf); [Becker-Asano 2009, core.ac.uk](https://core.ac.uk/download/15976642.pdf); [Visão geral do autor](https://becker-asano.de/index.php/research/wasabi/61-wasabi-architecture-overview); [Slide de aula, Waterloo](https://cs.uwaterloo.ca/~jhoey/teaching/cs886-affect/lecture6.pdf)
- **CLARION (Sun):** dois níveis, implícito (subsimbólico) e explícito (regras), com aprendizado entre níveis: regras extraídas de habilidades e habilidades treinadas por regras. — [Revisão arXiv 2607.23942](https://arxiv.org/pdf/2607.23942); [Wikipedia, Cognitive architecture](https://Www.wikipedia.org/wiki/Cognitive_architecture)
- **LIDA (Franklin):** implementa a teoria do espaço de trabalho global; coalizões competem por acesso escasso ao espaço de trabalho e a vencedora é transmitida à memória e à ação. — [Revisão arXiv 2607.23942](https://arxiv.org/pdf/2607.23942); [Wikipedia](https://Www.wikipedia.org/wiki/Cognitive_architecture)
- Levantamento de 195 arquiteturas: ACT-R, Soar, CLARION, ICARUS, EPIC e LIDA são as mais presentes. — [Kotseruba e Tsotsos, "40 years of cognitive architectures", AI Review](https://link.springer.com/article/10.1007%2Fs10462-018-9646-y)
- **LLMs com emoção:**
  - SENTIPOLIS identifica "emotional amnesia" em agentes LLM (emoção tratada como pista transitória) e corrige com um vetor PAD contínuo por agente. — [arXiv 2601.18027](https://arxiv.org/pdf/2601.18027)
  - Os agentes de "Can Generative Agents Predict Emotion?" comparam a experiência nova com memórias tomadas como "norma" e medem o afeto com o PANAS. — [arXiv 2402.04232](https://arxiv.org/pdf/2402.04232)
  - O EmotionBench (428 situações, 8 emoções negativas, construídas por appraisal) mede a mudança de afeto autorrelatado do LLM. — [arXiv 2308.03656](https://arxiv.org/html/2308.03656v5)
- Não pesquisei FAtiMA nem as extensões de afeto do ACT-R nesta rodada (ver Gaps).

### Inferences — manter, ajustar, descartar
- **Manter:**
  - A separação instinto/racional/integrador: tem precedente no SOFAI (rápido, lento e metacognição) e no SwiftSage.
  - O integrador como "difusor" no estilo do espaço de trabalho global: é o que o LIDA implementa.
  - O racional cego ao painel: mecanismo legítimo para garantir discordância.
- **Ajustar:**
  - (1) Trocar o painel de 7 "emoções sim/não" por **appraisal + afeto** à la EMA/Soar. Exemplo: Choice de emoção dominante; Noul de "relevante para mim?", "ameaça a meu objetivo?", "o outro é responsável?", "tenho controle?"; Score de valência e ativação.
    - Isso torna a "emoção com causa" (anti-objetivo 3) explicável pelas avaliações.
    - Reduz o problema das Noul em lote superestimando o "sim".
  - (2) **Humor persistente em código** (PAD com decaimento exponencial para uma linha de base de personalidade, à la WASABI) já na V1.5. Motivos:
    - Sem ele, o painel nasce do zero a cada mensagem, que é exatamente a "emotional amnesia".
    - O Jev usa mal o histórico, então o estado tem de ser do harness.
  - (3) Uma **linha de base de personalidade** (ponto de repouso do PAD, ganho de reatividade) como parâmetro do personagem.
  - (4) A urgência do rompante pode vir da combinação ativação alta + ameaça ou incongruência com meta, comparada a θ.
- **Descartar ou rebaixar:**
  - Usar o Jev para gerar o mapa de associações da V2 via muitas perguntas (falha "Generation": encadear escolhas "is slow and works poorly"; [TypeSafe jaggedness](https://docs.typesafe.ai/model-jaggedness/jev-1.13)). Embeddings são o caminho mais natural.
  - Tratar "System One" como fundamentação científica da intuição: é analogia. A justificativa correta é "rápido, calibrado e barato".

### Gaps
- Equações exatas e constantes de decaimento do WASABI: os resultados não excerptaram; a fonte primária é AAMAS 2010 (DOI 10.1007/s10458-009-9094-9).
- FAtiMA (modelo OCC, memória autobiográfica) e as extensões de afeto do ACT-R: não pesquisados nesta rodada por limite de chamadas.

## 4. Trabalhos recentes com LLM rápido/lento e com agentes "humanos", e como medir o sucesso do projeto

### Takeaway
Os sistemas rápido/lento com LLM (SwiftSage, SOFAI) mediram desempenho em tarefa, não humanidade. A referência para "soar humano" são os testes de Turing de Jones e Bergen, nos quais a persona foi o fator decisivo. Os critérios de pronto do projeto devem virar métricas numéricas reproduzíveis mais um teste cego com juízes.

### Cited Findings
- SwiftSage (NeurIPS 2023, spotlight):
  - Módulo rápido Swift (LM encoder-decoder pequeno, ajustado por imitação) + módulo lento Sage (GPT-4 para planejamento).
  - Combinação por heurística.
  - Média de 84,7 em 30 tipos de tarefa do ScienceWorld, acima de SayCan, ReAct e Reflexion, com menos tokens por ação.

  — [arXiv 2305.17390](https://arxiv.org/abs/2305.17390v2); [NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/4b0eea69deea512c9e2c469187643dc2-Abstract.html)
- SOFAI: solvers rápidos baseados em experiência, solvers lentos que raciocinam e um agente metacognitivo que decide quando acionar o lento. Avaliado depois em navegação em grade. — [arXiv 2010.06002](https://arxiv.org/abs/2010.06002v2); [arXiv 2201.07050](https://arxiv.org/pdf/2201.07050)
- Jones e Bergen 2025 (teste de Turing com três participantes, pré-print sem revisão por pares):
  - O GPT-4.5 com prompt de persona foi julgado humano 73% das vezes, mais que os humanos reais.
  - Llama-3.1-405B com persona: ~56%. GPT-4o sem persona: 21%.
  - Sem persona, o GPT-4.5 caiu; as reportagens divergem entre 36% e 49%.

  — [arXiv 2503.23674](https://arxiv.org/html/2503.23674v1); [Live Science](https://www.livescience.com/technology/artificial-intelligence/open-ai-gpt-4-5-is-the-first-ai-model-to-pass-an-authentic-turing-test-scientists-say)
- No teste anterior do mesmo grupo, com dois participantes, o GPT-4 com persona foi julgado humano 54% das vezes. — [Resumo da busca, LiveScience/Newsweek](https://www.newsweek.com/chatgt-ttest-test-artificial-intelligence-2055506)
- O EMA propõe "process validity" (a dinâmica da emoção no tempo) como critério de avaliação de um modelo de emoção. — [Marsella e Gratch 2009](https://www.khoury.northeastern.edu/home/marsella/publications/abstracts/MarsellaCSR09-abstract.html)
- A avaliação independente do Jev usa AUROC, ECE e limiares ajustados em amostra separada. São métricas diretamente aplicáveis ao painel. — [Deußer et al.](https://arxiv.org/pdf/2609.37647)

### Inferences — como medir os critérios de "pronto"
- **"Painéis claramente diferentes"**:
  - Medir a distância média entre as distribuições do painel das 10 frases (por exemplo, divergência de Jensen-Shannon na Choice de emoção e diferença absoluta em valência e ativação).
  - Medir a entropia média: painel "sempre no meio" = entropia alta e P(sim) espalhado.
  - Fixar o critério antes de rodar (exemplo: ≥ 3 emoções dominantes distintas em 10 frases). O valor exato é proposta para o dono do projeto decidir.
- **"Discordância observável"**:
  - Rodar o Jev no rascunho (seção 2) e contar em quantas frases a nota de conflito ultrapassa o corte.
  - Conferir com um juiz humano cego se a fala final mostra a resolução.
  - O SOFAI fornece o vocabulário: taxa de acionamento da metacognição.
- **"θ controla a frequência de rompantes"**:
  - Varrer θ (por exemplo, 0,5 a 0,95) num conjunto fixo de frases e mostrar a curva monotônica de % de rompantes.
  - Como o Jev é cobrado só pela entrada e é barato, a varredura custa centavos.
  - Pendência: rodar cada frase várias vezes para checar o determinismo, que ninguém mediu.
- **Humanidade (além da V1)**: teste cego em pares no estilo Jones e Bergen (sistema em camadas contra o mesmo LLM com persona e emoção só por prompt). É esse controle que isola a tese do projeto. Sem ele, o efeito de persona, que já explica 73% no GPT-4.5, confunde o resultado.
- **Process validity**: com humor persistente, medir se a emoção decai e se mensagens seguidas acumulam, que é o critério do EMA.

### Gaps
- Não achei trabalho que compare diretamente "emoção por prompt" com "emoção por módulo separado" em teste de humanidade. Essa é justamente a lacuna que o projeto pode preencher.
- Os números de Jones e Bergen sem persona divergem entre fontes (36% contra 49%); conferir na tabela do pré-print.
