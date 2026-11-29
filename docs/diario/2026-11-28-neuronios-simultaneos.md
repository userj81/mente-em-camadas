# 28/11/2026 · Quantos neurônios do Jev cabem ao mesmo tempo

Sondagem real: cada pergunta de sim ou não ("a mensagem faz pensar em tal conceito?") conta como um neurônio.
Modelo `typesafe/jev-1.14`, US$ 0,042 por milhão de tokens de entrada, saída grátis.

| Chamadas ao mesmo tempo | Perguntas por chamada | Neurônios | Erros | Tempo total | Custo |
| --- | --- | --- | --- | --- | --- |
| 1 | 1 | 1 | 0 | 0,62 s | US$ 0,000012 |
| 25 | 1 | 25 | 0 | 0,76 s | US$ 0,0003 |
| 100 | 1 | 100 | 0 | 1,59 s | US$ 0,0012 |
| 250 | 1 | 250 | 6 | 65 s | US$ 0,0030 |
| 1 | 50 | 50 | 0 | 0,54 s | US$ 0,00005 |
| 1 | 250 | 250 | 0 | 0,73 s | US$ 0,0002 |
| 20 | 50 | 1.000 | 0 | 0,75 s | US$ 0,0009 |
| 40 | 100 | **4.000** | 0 | **0,91 s** | US$ 0,0032 |

- **Milhares de neurônios em menos de um segundo funcionam quando vão agrupados** em poucas chamadas.
- Uma chamada por neurônio não escala: com 250 conexões ao mesmo tempo houve quedas e esperas de um minuto. O limite
  pode estar no caminho da rede usado aqui, não só no provedor.
- Agrupado, o texto da situação vai uma vez por chamada, e o custo por neurônio cai cerca de quatro vezes.
- **Não medido:** se a resposta de cada neurônio muda quando ele vai sozinho ou junto de outros 99, e a repetibilidade.

## Embeddings

O modelo gratuito previsto foi recusado pela política de dados da conta usada (retenção zero), e a bateria das sinapses
parou nas versões que dependiam dele. Comparação dos modelos permitidos no gabarito de memória (68 turnos anotados, 13
memórias por persona; acerto = memória certa entre as 6 candidatas):

| Modelo | Em 1º | Entre as 6 |
| --- | --- | --- |
| **qwen/qwen3-embedding-8b** (escolhido, o mais barato dos dois melhores) | 62% | 96% |
| openai/text-embedding-3-small | 62% | 96% |
| baai/bge-m3 | 46% | 90% |
| perplexity/pplx-embed-v1-0.6b | 54% | 88% |
| intfloat/multilingual-e5-large | 46% | 79% |
| thenlper/gte-base | 22% | 74% |

O gabarito foi escrito junto com a bateria, sem segunda pessoa conferindo.
