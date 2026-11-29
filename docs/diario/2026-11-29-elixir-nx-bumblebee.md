# 29/11/2026 · Pesquisa Prática do Ecossistema de IA em Elixir (`Nx`, `EXLA` e `Bumblebee`)

Testamos na prática, em máquina Apple Silicon (`arm64`) e a **custo US$ 0,00 de API**, quanto o ecossistema **Numerical
Elixir (`Nx 1.1` + `EXLA 1.1` + `Bumblebee 0.8`)** agrega à Mente em Camadas (`elixir_nx/`).

## 1. Busca vetorial exata compilada na BEAM (`Nx` + `EXLA`)

- **2.076 conceitos × 384d:** média **`0,110 ms`** (`3,04 MB`)
- **10.000 conceitos × 384d:** média **`0,216 ms`** (`14,65 MB`)
- **50.000 conceitos × 384d:** média **`0,971 ms`** (`73,24 MB`)

Somado ao motor sináptico `elixir_mente/` (`0,092 ms` em 50.000 conceitos), **toda a percepção vetorial + propagação de
Hebb em 50.000 conceitos roda nativamente em Elixir em ~1,06 ms**, eliminando Python do caminho crítico.

## 2. Embeddings locais PT-BR (`Bumblebee` `intfloat/multilingual-e5-small`, 118M)

- **Latência ponta a ponta (`Texto → Bumblebee → Top-12 EXLA`):** **`20,39 ms/mensagem`** (30× mais rápido que a chamada de
  rede de ~600 ms, a custo **US$ 0,00**).
- **Trade-off honesto de qualidade em `testes/longas.json` (28 retornos indiretos):**
  - `e5-small` (118M local): `4/28` fixo → `5/28` com Hebb (`Jaccard 0,0208 → 0,0293`, **+41%**);
  - `qwen3-embedding-8b` (8B remoto): `13/28` fixo → `17/28` com Hebb (`Jaccard 0,0721 → 0,1128`, **+56%**).

## 3. Conclusão prática

- **`Nx + EXLA`:** **aprovado sem ressalvas** para a arquitetura de produção em Elixir (`< 1 ms` em 50k conceitos).
- **`Bumblebee`:** excelente para modo offline / baixa latência (`20 ms`, US$ 0,00); para máxima sutileza em retornos
  indiretos em português, um modelo de embedding maior (ou `bge-m3` em teste futuro) entrega ~3× mais precisão semântica.
- **Confirmação independente de `H14`:** o Hebb calibrado melhorou o Jaccard nos dois embeddings (+56% no 8B e +41% no 118M).
- **`LangChain (Elixir)` e `Arcana`:** descartados (nosso núcleo `Elixir + Jev + Executor + H13` já é mais enxuto e seguro).
- **`Livebook` e `Membrane`:** guardados para a fase futura de painel visual e streaming de voz/interrupção em tempo real.
