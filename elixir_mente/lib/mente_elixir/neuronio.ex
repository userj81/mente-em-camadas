defmodule MenteElixir.Neuronio do
  @moduledoc """
  Neurônio vivo da memória de trabalho (`GenServer`).

  Cada conceito ou memória que entra em foco pode viver como processo leve na BEAM,
  mantendo ativação residual, fadiga (cansaço), conexões sinápticas locais e decaimento
  autônomo no tempo. Quando sua ativação cai abaixo do mínimo, o processo se encerra
  sozinho (`:normal`), mantendo a memória de trabalho enxuta.
  """
  use GenServer, restart: :transient

  defstruct [:id, :grupo, ativacao: 0.0, intensidade: 0.5, cansaco: 0.0,
             decaimento: 0.75, minimo: 0.05, tick_ms: 2_000, vizinhos: %{}]

  def via(id), do: {:via, Registry, {MenteElixir.NeuronRegistry, id}}

  def start_link(opts) do
    id = Keyword.fetch!(opts, :id)
    GenServer.start_link(__MODULE__, opts, name: via(id))
  end

  def excitar(id, energia, opts \\ []) do
    case Registry.lookup(MenteElixir.NeuronRegistry, id) do
      [{pid, _}] ->
        GenServer.call(pid, {:excitar, energia})

      [] ->
        init_opts = Keyword.merge([id: id, ativacao: energia], opts)
        case DynamicSupervisor.start_child(MenteElixir.NeuronSupervisor, {__MODULE__, init_opts}) do
          {:ok, pid} -> GenServer.call(pid, :estado)
          {:error, {:already_started, pid}} -> GenServer.call(pid, {:excitar, energia})
        end
    end
  end

  def estado(id) do
    case Registry.lookup(MenteElixir.NeuronRegistry, id) do
      [{pid, _}] -> {:ok, GenServer.call(pid, :estado)}
      [] -> :inativo
    end
  end

  @impl true
  def init(opts) do
    tick_ms = Keyword.get(opts, :tick_ms, 2_000)
    s = %__MODULE__{
      id: Keyword.fetch!(opts, :id),
      grupo: Keyword.get(opts, :grupo, "geral"),
      ativacao: min(1.0, Keyword.get(opts, :ativacao, 0.0)),
      intensidade: Keyword.get(opts, :intensidade, 0.5),
      decaimento: Keyword.get(opts, :decaimento, 0.75),
      minimo: Keyword.get(opts, :minimo, 0.05),
      tick_ms: tick_ms,
      vizinhos: Keyword.get(opts, :vizinhos, %{})
    }

    if tick_ms > 0, do: Process.send_after(self(), :decair, tick_ms)
    {:ok, s}
  end

  @impl true
  def handle_call(:estado, _from, s), do: {:reply, Map.from_struct(s), s}

  @impl true
  def handle_call({:excitar, energia}, _from, s) do
    efetiva = energia * (1.0 - 0.3 * s.cansaco)
    nova_a = min(1.0, s.ativacao + (1.0 - s.ativacao) * efetiva)
    novo_c = min(1.0, s.cansaco + 0.25)
    novo = %{s | ativacao: Float.round(nova_a, 4), cansaco: Float.round(novo_c, 4)}
    {:reply, Map.from_struct(novo), novo}
  end

  @impl true
  def handle_info(:decair, s) do
    nova_a = s.ativacao * s.decaimento
    novo_c = max(0.0, s.cansaco - 0.15)

    if nova_a < s.minimo do
      {:stop, :normal, %{s | ativacao: 0.0}}
    else
      if s.tick_ms > 0, do: Process.send_after(self(), :decair, s.tick_ms)
      {:noreply, %{s | ativacao: Float.round(nova_a, 4), cansaco: Float.round(novo_c, 4)}}
    end
  end
end
