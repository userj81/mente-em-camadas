defmodule MenteNxTest do
  use ExUnit.Case

  alias MenteNx.Buscador

  test "top_k_cosseno encontra exatamente o vetor mais próximo via EXLA" do
    mat =
      Nx.tensor([
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.7, 0.7, 0.0],
        [-1.0, 0.0, 0.0]
      ], type: :f32)
      |> Buscador.normalizar_linhas()

    q = Nx.tensor([0.9, 0.1, 0.0], type: :f32) |> Buscador.normalizar_vetor()
    {vals, idxs} = Buscador.top_k_cosseno(mat, q, k: 2)
    assert Nx.to_flat_list(idxs) == [0, 2]
    assert hd(Nx.to_flat_list(vals)) > 0.99
  end

  test "busca vetorial em 50.000 conceitos x 384d roda em < 50 ms via EXLA" do
    key = Nx.Random.key(7)
    {mat, key} = Nx.Random.normal(key, shape: {50_000, 384}, type: :f32)
    {q, _} = Nx.Random.normal(key, shape: {384}, type: :f32)
    mat_n = Buscador.normalizar_linhas(mat)
    q_n = Buscador.normalizar_vetor(q)

    # warm-up JIT
    _ = Buscador.top_k_cosseno(mat_n, q_n, k: 12)

    t0 = System.monotonic_time(:microsecond)
    {_vals, idxs} = Buscador.top_k_cosseno(mat_n, q_n, k: 12)
    lista = Nx.to_flat_list(idxs)
    dt_ms = (System.monotonic_time(:microsecond) - t0) / 1000.0

    assert length(lista) == 12
    assert dt_ms < 50.0
  end
end
