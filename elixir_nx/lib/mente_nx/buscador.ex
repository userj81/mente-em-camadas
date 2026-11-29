defmodule MenteNx.Buscador do
  @moduledoc """
  Busca vetorial de alta escala compilada via Nx + EXLA (CPU/GPU) dentro da BEAM.

  Substitui o loop de cosseno em Python por 1 única multiplicação matricial compilada
  (`Nx.dot` + `Nx.top_k`), permitindo buscar em 2.076 a 50.000+ conceitos em milissegundos.
  """
  import Nx.Defn

  defn normalizar_linhas(matriz) do
    normas =
      matriz
      |> Nx.pow(2)
      |> Nx.sum(axes: [-1], keep_axes: true)
      |> Nx.sqrt()
      |> Nx.max(1.0e-8)

    Nx.divide(matriz, normas)
  end

  defn normalizar_vetor(v) do
    norma =
      v
      |> Nx.pow(2)
      |> Nx.sum()
      |> Nx.sqrt()
      |> Nx.max(1.0e-8)

    Nx.divide(v, norma)
  end

  defn top_k_cosseno(matriz_norm, vetor_norm, opts \\ []) do
    opts = keyword!(opts, k: 12)
    sims = Nx.dot(matriz_norm, vetor_norm)
    Nx.top_k(sims, k: opts[:k])
  end

  @doc """
  Mede a latência real de `top_k_cosseno` via EXLA para 2.076, 10.000 e 50.000 conceitos (dim=384).
  """
  def benchmark_escala(dim \\ 384, k \\ 12) do
    IO.puts("=== Benchmark Nx + EXLA (Busca Vetorial Nativa na BEAM, dim=#{dim}, top_k=#{k}) ===")
    key = Nx.Random.key(42)

    for n <- [2_076, 10_000, 50_000] do
      {mat, key} = Nx.Random.normal(key, shape: {n, dim}, type: :f32)
      {q, _key} = Nx.Random.normal(key, shape: {dim}, type: :f32)
      mat_n = normalizar_linhas(mat)
      q_n = normalizar_vetor(q)

      # Aquecimento do JIT EXLA para este shape
      _ = top_k_cosseno(mat_n, q_n, k: k)

      tempos =
        for _ <- 1..10 do
          t0 = System.monotonic_time(:microsecond)
          {vals, idxs} = top_k_cosseno(mat_n, q_n, k: k)
          _ = Nx.to_flat_list(vals)
          _ = Nx.to_flat_list(idxs)
          (System.monotonic_time(:microsecond) - t0) / 1000.0
        end

      media = Float.round(Enum.sum(tempos) / length(tempos), 3)
      min_t = Float.round(Enum.min(tempos), 3)
      ram_mb = Float.round(n * dim * 4 / (1024 * 1024), 2)

      IO.puts(
        "  n=#{String.pad_leading(Integer.to_string(n), 6)} conceitos × #{dim}d | " <>
          "média=#{media} ms (mín=#{min_t} ms) | tensor=#{ram_mb} MB"
      )
    end
  end
end
