defmodule MenteNx.Embedder do
  @moduledoc """
  Embeddings locais em Português direto na BEAM via Bumblebee + EXLA (custo US$ 0,00).

  Usa `intfloat/multilingual-e5-small` (384 dimensões, excelente em PT-BR e ultraleve).
  """
  @modelo_padrao "intfloat/multilingual-e5-small"

  def carregar(repo \\ @modelo_padrao, opts \\ []) do
    batch_size = Keyword.get(opts, :batch_size, 16)
    seq_len = Keyword.get(opts, :sequence_length, 128)
    {:ok, model_info} = Bumblebee.load_model({:hf, repo})
    {:ok, tokenizer} = Bumblebee.load_tokenizer({:hf, repo})

    Bumblebee.Text.TextEmbedding.text_embedding(
      model_info,
      tokenizer,
      compile: [batch_size: batch_size, sequence_length: seq_len],
      defn_options: [compiler: EXLA],
      output_pool: :mean_pooling,
      output_attribute: :hidden_state,
      embedding_processor: :l2_norm
    )
  end

  def embedar_lista(serving, textos, prefixo \\ "query: ") when is_list(textos) do
    entrada = Enum.map(textos, &(prefixo <> &1))

    entrada
    |> Enum.chunk_every(16)
    |> Enum.flat_map(fn lote ->
      Nx.Serving.run(serving, lote)
      |> Enum.map(& &1.embedding)
    end)
    |> Nx.stack()
  end
end
