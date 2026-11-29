# Bancada Experimental de IA Nativa em Elixir (`elixir_nx`)

Avaliação empírica (custo US$ 0,00 de API) de **Numerical Elixir (`Nx 1.1` + `EXLA 1.1`)** e **`Bumblebee 0.8`** rodando
nativamente na BEAM (Apple Silicon `arm64`, 10 cores) sobre os `2.076` conceitos reais do projeto (`conceitos-v2.json`) e
os `60` turnos / `28` retornos indiretos de `testes/longas.json`.

## 1. Busca Vetorial Matricial (`Nx` + `EXLA`, dim=384, `top_k=12`)

| Conceitos na matriz | Média (10 rodadas) | Mínimo | RAM do tensor (`f32`) |
| :---: | :---: | :---: | :---: |
| 2.076 | **0,110 ms** | 0,081 ms | 3,04 MB |
| 10.000 | **0,216 ms** | 0,165 ms | 14,65 MB |
| **50.000** | **0,971 ms** | **0,843 ms** | 73,24 MB |

## 2. Embeddings Locais PT-BR (`Bumblebee` `intfloat/multilingual-e5-small`) × API (`qwen3-embedding-8b`)

- **Latência ponta a ponta (`Texto → Embedding local PT-BR → Top-12 via EXLA em 2.076 conceitos`):** **`20,39 ms/msg`** (30× mais rápido que a API remota, custo **US$ 0,00**).
- **Indexação inicial dos `2.076` conceitos:** `26,5 s` (`12,76 ms/conceito`), depois carrega do cache em disco em `119 ms`.
- **Qualidade semântica em `testes/longas.json` (28 retornos indiretos):**

| Embedding | Fixo (baseline) | H14 Hebb calibrado (`p=0, g=0,5`) | Ganho do Hebb | Custo / msg |
| :--- | :---: | :---: | :---: | :---: |
| `qwen/qwen3-embedding-8b` (API, 8B) | 13/28 (46%) · Jaccard `0,0721` | **17/28 (61%) · Jaccard `0,1128`** | **+56% Jaccard** | ~US$ 0,00001 |
| `intfloat/multilingual-e5-small` (Local, 118M) | 4/28 (14%) · Jaccard `0,0208` | **5/28 (18%) · Jaccard `0,0293`** | **+41% Jaccard** | **US$ 0,00** |

## 3. Veredito Arquitetural

1. **`Nx + EXLA` entra definitivamente no roadmap de produção:** fazer busca vetorial exata em **50.000 conceitos em `0,97 ms`** + propagação de Hebb em **`0,09 ms`** dentro da mesma VM BEAM elimina o loop vetorial em Python.
2. **Híbrido recomendado:** manter `Nx + EXLA` na BEAM para a matriz inteira de conceitos e sinapses; usar `Bumblebee` local quando a prioridade for **offline / 20 ms / custo zero**, ou embeddings maiores (`qwen3-embedding-8b` / `bge-m3`) quando a prioridade for **máxima sutileza em retornos indiretos de PT-BR**.

## Como rodar

```bash
cd elixir_nx
mix deps.get
mix test
mix run -e "MenteNx.Benchmark.rodar_tudo()"
```
