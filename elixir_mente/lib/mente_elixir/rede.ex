defmodule MenteElixir.Rede do
  @moduledoc """
  Motor Sináptico de Alta Escala em Elixir/OTP (H14 + H16 em 10.000–50.000+ conceitos).

  Arquitetura em duas camadas para escalar sem explodir o custo do Jev:
  1. Camada Local em BEAM/ETS (< 10 ms, US$ 0,00):
     - Guarda todos os conceitos (id, grupo, intensidade), restos de persistência e pesos de Hebb em ETS;
     - Ao receber as sementes ativadas pela mensagem, aplica em paralelo:
       (a) Persistência com decaimento do turno anterior (`a + (1 - a) * b`);
       (b) Propagação de 1 passo pelas sinapses aprendidas (Hebb) + vizinhos do mesmo tema;
       (c) Inibição lateral (`max(0, s - forca * (maior - s))`) e limiar de disparo;
       (d) Aprendizado de Hebb (esquecimento global + reforço dos `hebb_conjunto` vencedores);
     - Devolve apenas os `top_k` candidatos quentes (ex.: 20–40) que serão enviados ao Jev em 1 chamada.
  2. Camada Jev (externa, ~0,4 s):
     - Avalia somente os `top_k` candidatos quentes filtrados pela rede sináptica.
  """
  use GenServer

  @cfg_padrao %{
    persistencia_decaimento: 0.15,
    persistencia_minimo: 0.05,
    persistencia_max: 64,
    hebb_taxa: 0.50,
    hebb_teto: 0.80,
    hebb_esquecimento: 0.05,
    hebb_ganho: 0.50,
    hebb_minimo: 0.02,
    hebb_conjunto: 8,
    inibicao_forca: 0.25,
    disparo_limiar: 0.08,
    top_k: 40
  }

  def start_link(opts \\ []) do
    name = Keyword.get(opts, :name, __MODULE__)
    GenServer.start_link(__MODULE__, opts, name: name)
  end

  def carregar_conceitos(conceitos, pid \\ __MODULE__) when is_list(conceitos) do
    GenServer.call(pid, {:carregar_conceitos, conceitos}, 30_000)
  end

  def gerar_rede_sintetica(n, grupos \\ 100, pid \\ __MODULE__) do
    GenServer.call(pid, {:gerar_sintetica, n, grupos}, 30_000)
  end

  def pulso(sementes, opts \\ [], pid \\ __MODULE__) when is_map(sementes) do
    GenServer.call(pid, {:pulso, sementes, opts}, 30_000)
  end

  def estatisticas(pid \\ __MODULE__), do: GenServer.call(pid, :estatisticas)

  def limpar(pid \\ __MODULE__), do: GenServer.call(pid, :limpar)

  @impl true
  def init(_opts) do
    t_nos = :ets.new(:mente_nos, [:set, :protected, read_concurrency: true])
    t_grupos = :ets.new(:mente_grupos, [:bag, :protected, read_concurrency: true])
    t_restos = :ets.new(:mente_restos, [:set, :protected])
    t_pesos = :ets.new(:mente_pesos, [:set, :protected])

    {:ok, %{nos: t_nos, grupos: t_grupos, restos: t_restos, pesos: t_pesos,
            adjacencia: %{}, turno: 0, total_nos: 0}}
  end

  @impl true
  def handle_call(:limpar, _from, s) do
    Enum.each([s.nos, s.grupos, s.restos, s.pesos], &:ets.delete_all_objects/1)
    {:reply, :ok, %{s | adjacencia: %{}, turno: 0, total_nos: 0}}
  end

  @impl true
  def handle_call({:carregar_conceitos, conceitos}, _from, s) do
    Enum.each([s.nos, s.grupos, s.restos, s.pesos], &:ets.delete_all_objects/1)
    rows =
      Enum.map(conceitos, fn c ->
        id = to_string(c[:id] || c["id"] || c[:palavra] || c["palavra"])
        grupo = to_string(c[:grupo] || c["grupo"] || "geral")
        intensidade = (c[:intensidade] || c["intensidade"] || 0.5) * 1.0
        {id, grupo, intensidade}
      end)

    :ets.insert(s.nos, rows)
    :ets.insert(s.grupos, Enum.map(rows, fn {id, g, _} -> {g, id} end))
    {:reply, {:ok, length(rows)}, %{s | adjacencia: %{}, turno: 0, total_nos: length(rows)}}
  end

  @impl true
  def handle_call({:gerar_sintetica, n, num_grupos}, _from, s) do
    Enum.each([s.nos, s.grupos, s.restos, s.pesos], &:ets.delete_all_objects/1)

    rows =
      for i <- 1..n do
        id = "c#{i}"
        grupo = "g#{rem(i, num_grupos)}"
        intensidade = 0.25 + rem(i * 37, 75) / 100.0
        {id, grupo, intensidade}
      end

    :ets.insert(s.nos, rows)
    :ets.insert(s.grupos, Enum.map(rows, fn {id, g, _} -> {g, id} end))
    {:reply, {:ok, n}, %{s | adjacencia: %{}, turno: 0, total_nos: n}}
  end

  @impl true
  def handle_call(:estatisticas, _from, s) do
    mem_bytes =
      ([s.nos, s.grupos, s.restos, s.pesos]
       |> Enum.map(&:ets.info(&1, :memory))
       |> Enum.sum()) * :erlang.system_info(:wordsize)

    {:reply,
     %{
       total_nos: s.total_nos,
       turnos: s.turno,
       restos_ativos: :ets.info(s.restos, :size),
       sinapses_hebb: :ets.info(s.pesos, :size),
       memoria_ets_mb: Float.round(mem_bytes / (1024 * 1024), 3)
     }, s}
  end

  @impl true
  def handle_call({:pulso, sementes, opts}, _from, s) do
    t0 = System.monotonic_time(:microsecond)
    cfg = Map.merge(@cfg_padrao, Map.new(opts))

    # 1. Persistência: traz o que ficou aceso no turno anterior com decaimento
    restos =
      :ets.tab2list(s.restos)
      |> Enum.reduce(%{}, fn {id, a}, acc ->
        r = a * cfg.persistencia_decaimento
        if r >= cfg.persistencia_minimo, do: Map.put(acc, id, r), else: acc
      end)

    # Junta sementes da mensagem com os restos: a + (1 - a) * b
    ativos_base =
      Enum.reduce(sementes, restos, fn {id, a}, acc ->
        Map.update(acc, id, a, fn b -> a + (1.0 - a) * b end)
      end)

    # 2. Propagação de 1 passo: sinapses de Hebb + co-membros de tema (limitado por grupo para O(ativos))
    empurroes_hebb =
      Enum.reduce(ativos_base, %{}, fn {id, a}, acc ->
        case Map.get(s.adjacencia, id) do
          nil ->
            acc

          parceiros ->
            Enum.reduce(parceiros, acc, fn {outro, w}, acc2 ->
              emp = a * w * cfg.hebb_ganho
              if emp >= cfg.hebb_minimo do
                Map.update(acc2, outro, emp, &max(&1, emp))
              else
                acc2
              end
            end)
        end
      end)

    # Propagação leve dentro dos temas das sementes (até 8 vizinhos por tema aceso)
    empurroes_tema =
      sementes
      |> Enum.reduce(%{}, fn {id, a}, acc ->
        case :ets.lookup(s.nos, id) do
          [{^id, grupo, _}] ->
            :ets.lookup(s.grupos, grupo)
            |> Enum.take(8)
            |> Enum.reduce(acc, fn {^grupo, viz}, acc2 ->
              if viz == id do
                acc2
              else
                emp = a * 0.35
                Map.update(acc2, viz, emp, &max(&1, emp))
              end
            end)

          _ ->
            acc
        end
      end)

    empurroes = Map.merge(empurroes_tema, empurroes_hebb, fn _k, v1, v2 -> max(v1, v2) end)

    # Combina base + empurrões (marcando quem só veio por empurrão para não auto-reforçar Hebb)
    combinados =
      Enum.reduce(empurroes, ativos_base, fn {id, emp}, acc ->
        Map.update(acc, id, emp, fn a -> a + (1.0 - a) * emp end)
      end)

    # 3. Pontuação (ativação × intensidade), Inibição Lateral e Limiar de Disparo
    pontuados =
      Enum.map(combinados, fn {id, a} ->
        {grupo, inten} =
          case :ets.lookup(s.nos, id) do
            [{^id, g, i}] -> {g, i}
            _ -> {"geral", 0.5}
          end

        {id, grupo, a, a * inten, Map.has_key?(ativos_base, id)}
      end)

    maior =
      pontuados
      |> Enum.map(&elem(&1, 3))
      |> Enum.max(fn -> 0.0 end)

    sobreviventes =
      pontuados
      |> Enum.map(fn {id, grupo, a, sc, direto?} ->
        sc_pos = max(0.0, sc - cfg.inibicao_forca * (maior - sc))
        {id, grupo, a, sc_pos, direto?}
      end)
      |> Enum.filter(fn {_, _, _, sc_pos, _} -> sc_pos >= cfg.disparo_limiar end)
      |> Enum.sort_by(fn {id, _, _, sc_pos, _} -> {-sc_pos, id} end)

    candidatos =
      sobreviventes
      |> Enum.take(cfg.top_k)
      |> Enum.map(fn {id, grupo, a, sc, direto?} ->
        %{id: id, grupo: grupo, ativacao: Float.round(a, 4), pontuacao: Float.round(sc, 4),
          via: if(direto?, do: :direto, else: :sinapse)}
      end)

    # 4. Aprendizado de Hebb (esquecimento + reforço dos top `hebb_conjunto` que acenderam diretamente)
    novo_adj = atualizar_hebb(s.pesos, sobreviventes, cfg)

    # 5. Guardar restos para o turno seguinte (só diretos após inibição)
    :ets.delete_all_objects(s.restos)

    sobreviventes
    |> Enum.filter(&elem(&1, 4))
    |> Enum.take(cfg.persistencia_max)
    |> Enum.each(fn {id, _, a, _, _} -> :ets.insert(s.restos, {id, a}) end)

    elapsed_us = System.monotonic_time(:microsecond) - t0
    novo_s = %{s | adjacencia: novo_adj, turno: s.turno + 1}

    resp = %{
      turno: novo_s.turno,
      total_nos: s.total_nos,
      avaliados: map_size(combinados),
      sobreviventes: length(sobreviventes),
      candidatos_jev: candidatos,
      tempo_ms: Float.round(elapsed_us / 1000.0, 3),
      sinapses_hebb: :ets.info(s.pesos, :size)
    }

    {:reply, resp, novo_s}
  end

  defp atualizar_hebb(t_pesos, sobreviventes, cfg) do
    # Esquecimento dos pesos existentes
    atuais =
      :ets.tab2list(t_pesos)
      |> Enum.reduce(%{}, fn {par, w}, acc ->
        w2 = w * (1.0 - cfg.hebb_esquecimento)
        if w2 >= cfg.hebb_minimo, do: Map.put(acc, par, w2), else: acc
      end)

    # Top diretos para reforço de Hebb
    top_dir =
      sobreviventes
      |> Enum.filter(&elem(&1, 4))
      |> Enum.take(cfg.hebb_conjunto)

    max_a = top_dir |> Enum.map(&elem(&1, 2)) |> Enum.max(fn -> 1.0 end) |> max(1.0e-6)
    norm = Enum.map(top_dir, fn {id, _, a, _, _} -> {id, a / max_a} end)

    atualizados =
      for {id1, x1} <- norm, {id2, x2} <- norm, id1 < id2, reduce: atuais do
        acc ->
          par = {id1, id2}
          w = Map.get(acc, par, 0.0)
          w_novo = w + cfg.hebb_taxa * x1 * x2 * (cfg.hebb_teto - w)
          if w_novo >= cfg.hebb_minimo, do: Map.put(acc, par, w_novo), else: acc
      end

    :ets.delete_all_objects(t_pesos)
    :ets.insert(t_pesos, Enum.to_list(atualizados))

    Enum.reduce(atualizados, %{}, fn {{a, b}, w}, adj ->
      adj
      |> Map.update(a, [{b, w}], &[{b, w} | &1])
      |> Map.update(b, [{a, w}], &[{a, w} | &1])
    end)
  end
end
