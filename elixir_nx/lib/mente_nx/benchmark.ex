defmodule MenteNx.Benchmark do
  @moduledoc """
  Benchmark completo 100% Elixir (US$ 0,00 de API):
  1. Escala Nx + EXLA em 2.076, 10.000 e 50.000 conceitos;
  2. Bumblebee local (`intfloat/multilingual-e5-small`, PT-BR) + Nx + Hebb calibrado
     em `testes/longas.json` (60 turnos, 28 retornos indiretos), comparando diretamente
     com a linha de base da API remota (`qwen3-embedding-8b`).
  """
  alias MenteNx.{Buscador, Embedder}

  def rodar_tudo do
    Buscador.benchmark_escala(384, 12)
    IO.puts("")
    rodar_bumblebee_longas()
  end

  def rodar_bumblebee_longas do
    IO.puts("=== Benchmark Bumblebee Local PT-BR (`intfloat/multilingual-e5-small`) + Nx + Hebb ===")
    t_load0 = System.monotonic_time(:millisecond)
    serving_lote = Embedder.carregar("intfloat/multilingual-e5-small", batch_size: 16, sequence_length: 64)
    serving = Embedder.carregar("intfloat/multilingual-e5-small", batch_size: 1, sequence_length: 64)
    t_load = System.monotonic_time(:millisecond) - t_load0
    IO.puts("  Modelo carregado e compilado via EXLA (batch=1 para fala ao vivo) em #{t_load} ms")

    # Carrega os 2.076 conceitos reais do projeto
    arq_conc = Path.expand("../../../conceitos/conceitos-v2.json", __DIR__)
    {:ok, dados_c} = arq_conc |> File.read!() |> JSON.decode()
    palavras = Enum.map(dados_c["conceitos"], & &1["palavra"])
    n_conc = length(palavras)

    cache_arq = Path.expand("../../../saidas/embeddings_e5_small_v2.nx", __DIR__)

    mat_n =
      if File.exists?(cache_arq) do
        t_c0 = System.monotonic_time(:millisecond)
        t = cache_arq |> File.read!() |> Nx.deserialize()
        IO.puts("  Cache de #{n_conc} conceitos carregado em #{System.monotonic_time(:millisecond) - t_c0} ms")
        t
      else
        t_e0 = System.monotonic_time(:millisecond)
        m = Embedder.embedar_lista(serving_lote, palavras, "passage: ") |> Buscador.normalizar_linhas()
        File.mkdir_p!(Path.dirname(cache_arq))
        File.write!(cache_arq, Nx.serialize(m))
        dt = System.monotonic_time(:millisecond) - t_e0
        IO.puts("  #{n_conc} conceitos embedados localmente em #{dt} ms (#{Float.round(dt / n_conc, 2)} ms/conceito)")
        m
      end

    # Mede latência de 1 mensagem real ponta a ponta (texto -> embedding Bumblebee -> top-12 Nx EXLA)
    _ = Nx.Serving.run(serving, "query: Meu pedido atrasou e quero cancelar")
    msg_teste = "query: O liquidificador veio queimado e cobraram duas vezes no meu cartão."

    tempos_msg =
      for _ <- 1..5 do
        t0 = System.monotonic_time(:microsecond)
        %{embedding: emb} = Nx.Serving.run(serving, msg_teste)
        q_n = Buscador.normalizar_vetor(emb)
        {vals, idxs} = Buscador.top_k_cosseno(mat_n, q_n, k: 12)
        _ = {Nx.to_flat_list(vals), Nx.to_flat_list(idxs)}
        (System.monotonic_time(:microsecond) - t0) / 1000.0
      end

    media_msg = Float.round(Enum.sum(tempos_msg) / length(tempos_msg), 2)
    IO.puts("  Latência ponta a ponta (Texto -> Bumblebee PT-BR -> Top-12 em 2.076 conceitos via EXLA): #{media_msg} ms/msg (US$ 0,00)")

    # Avaliação qualitativa em testes/longas.json (60 turnos, 28 retornos indiretos)
    arq_longas = Path.expand("../../../testes/longas.json", __DIR__)
    {:ok, dados_l} = arq_longas |> File.read!() |> JSON.decode()
    itens = if is_map(dados_l), do: dados_l["itens"], else: dados_l

    palavras_tuple = List.to_tuple(palavras)

    # Pré-computa top-8 sementes locais para os 60 turnos
    sem_map =
      for it <- itens, msg <- it["turnos"], into: %{} do
        %{embedding: emb} = Nx.Serving.run(serving, "query: " <> msg)
        q_n = Buscador.normalizar_vetor(emb)
        {vals, idxs} = Buscador.top_k_cosseno(mat_n, q_n, k: 8)
        sem =
          Enum.zip(Nx.to_flat_list(idxs), Nx.to_flat_list(vals))
          |> Map.new(fn {i, s} -> {elem(palavras_tuple, i), max(0.05, s * 1.0)} end)

        {msg, sem}
      end

    avaliar = fn p_dec, h_taxa, h_ganho ->
      {ac, tot, jacs} =
        Enum.reduce(itens, {0, 0, []}, fn it, {ac_acc, tot_acc, jac_acc} ->
          retornos = Map.new(it["retornos"] || %{}, fn {k, v} -> {String.to_integer(k), v} end)

          {_, _, _, _, ac2, tot2, jac2} =
            it["turnos"]
            |> Enum.with_index(1)
            |> Enum.reduce({%{}, %{}, %{}, %{}, ac_acc, tot_acc, jac_acc}, fn {msg, idx}, {restos, pesos, top_t, base_t, a_c, t_c, j_c} ->
              sem = Map.fetch!(sem_map, msg)
              base_top = sem |> Enum.sort_by(fn {k, v} -> {-v, k} end) |> Enum.take(8) |> MapSet.new(&elem(&1, 0))
              base_t = Map.put(base_t, idx, base_top)

              at =
                Enum.reduce(restos, sem, fn {k, r}, acc ->
                  rv = r * p_dec
                  if rv >= 0.05, do: Map.update(acc, k, rv, fn a -> a + (1.0 - a) * rv end), else: acc
                end)

              emp =
                Enum.reduce(sem, %{}, fn {k, a}, acc ->
                  Enum.reduce(pesos, acc, fn {{u, w_id}, w}, acc2 ->
                    outro = cond do
                      u == k -> w_id
                      w_id == k -> u
                      true -> nil
                    end

                    if outro && !Map.has_key?(sem, outro) do
                      e = a * w * h_ganho
                      if e >= 0.02, do: Map.update(acc2, outro, e, &max(&1, e)), else: acc2
                    else
                      acc2
                    end
                  end)
                end)

              at = Enum.reduce(emp, at, fn {k, e}, acc -> Map.update(acc, k, e, fn a -> a + (1.0 - a) * e end) end)
              escolhidos = at |> Enum.sort_by(fn {k, v} -> {-v, k} end) |> Enum.take(12) |> Enum.map(&elem(&1, 0))
              top_set = MapSet.new(escolhidos)
              top_t = Map.put(top_t, idx, top_set)

              # Atualiza Hebb apenas entre sementes diretas
              pesos =
                for {par, w} <- pesos, w * 0.95 >= 0.02, into: %{} do
                  {par, w * 0.95}
                end

              chaves = Map.keys(sem)
              max_a = sem |> Map.values() |> Enum.max(fn -> 1.0 end) |> max(1.0e-6)

              pesos =
                for c1 <- chaves, c2 <- chaves, c1 < c2, reduce: pesos do
                  acc ->
                    w = Map.get(acc, {c1, c2}, 0.0)
                    w2 = w + h_taxa * (sem[c1] / max_a) * (sem[c2] / max_a) * (0.8 - w)
                    Map.put(acc, {c1, c2}, w2)
                end

              restos = escolhidos |> Enum.take(8) |> Enum.filter(&Map.has_key?(sem, &1)) |> Map.new(&{&1, at[&1]})

              if Map.has_key?(retornos, idx) do
                orig = retornos[idx]
                inter = MapSet.intersection(top_set, Map.get(base_t, orig, MapSet.new()))
                uni = MapSet.union(top_set, Map.get(base_t, orig, MapSet.new()))
                j = if MapSet.size(uni) > 0, do: MapSet.size(inter) / MapSet.size(uni), else: 0.0
                {restos, pesos, top_t, base_t, a_c + if(MapSet.size(inter) > 0, do: 1, else: 0), t_c + 1, [j | j_c]}
              else
                {restos, pesos, top_t, base_t, a_c, t_c, j_c}
              end
            end)

          {ac2, tot2, jac2}
        end)

      {ac, tot, Float.round(Enum.sum(jacs) / max(1, length(jacs)), 4)}
    end

    {ac_f, tot, jac_f} = avaliar.(0.0, 0.0, 0.0)
    {ac_h, ^tot, jac_h} = avaliar.(0.0, 0.5, 0.5)
    IO.puts("  [longas.json 28 retornos · Bumblebee E5-small LOCAL]")
    IO.puts("    FIXO (baseline local)    : #{ac_f}/#{tot} | Jaccard=#{jac_f}")
    IO.puts("    H14 Hebb calibrado local : #{ac_h}/#{tot} | Jaccard=#{jac_h}")
  end
end
