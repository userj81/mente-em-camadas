defmodule MenteElixir.Humor do
  @moduledoc """
  Estado afetivo persistente como processo OTP vivo (`GenServer`).

  Diferente do protótipo por turno em Python, o humor em Elixir decai continuamente
  no tempo real entre mensagens (ticks autônomos) e emite sinal de interrupção/reflexo
  quando a urgência afetiva cruza o limiar de controle.
  """
  use GenServer

  defstruct valencia: 0.10,
            excitacao: 0.0,
            base_valencia: 0.10,
            base_excitacao: 0.0,
            inercia: 0.50,
            controle: 0.50,
            tick_ms: 5_000,
            rompantes: 0

  def start_link(opts \\ []) do
    name = Keyword.get(opts, :name, __MODULE__)
    GenServer.start_link(__MODULE__, opts, name: name)
  end

  def estado(pid \\ __MODULE__), do: GenServer.call(pid, :estado)

  def impactar(valencia_msg, excitacao_msg, pid \\ __MODULE__) do
    GenServer.call(pid, {:impactar, valencia_msg, excitacao_msg})
  end

  def resetar(pid \\ __MODULE__), do: GenServer.call(pid, :resetar)

  @impl true
  def init(opts) do
    tick_ms = Keyword.get(opts, :tick_ms, 5_000)
    state = %__MODULE__{
      base_valencia: Keyword.get(opts, :base_valencia, 0.10),
      base_excitacao: Keyword.get(opts, :base_excitacao, 0.0),
      valencia: Keyword.get(opts, :base_valencia, 0.10),
      excitacao: Keyword.get(opts, :base_excitacao, 0.0),
      inercia: Keyword.get(opts, :inercia, 0.50),
      tick_ms: tick_ms
    }

    if tick_ms > 0, do: Process.send_after(self(), :tick, tick_ms)
    {:ok, state}
  end

  @impl true
  def handle_call(:estado, _from, s), do: {:reply, Map.from_struct(s), s}

  @impl true
  def handle_call(:resetar, _from, s) do
    novo = %{s | valencia: s.base_valencia, excitacao: s.base_excitacao, controle: 0.50, rompantes: 0}
    {:reply, :ok, novo}
  end

  @impl true
  def handle_call({:impactar, v_msg, e_msg}, _from, s) do
    v = clamp(s.base_valencia + s.inercia * (s.valencia - s.base_valencia) + 0.5 * v_msg, -1.0, 1.0)
    e = clamp(s.base_excitacao + s.inercia * (s.excitacao - s.base_excitacao) + 0.5 * e_msg, 0.0, 1.0)
    urgencia = clamp(0.6 * e + 0.4 * abs(min(v, 0.0)), 0.0, 1.0)
    controle = clamp(0.50 - 0.25 * e - 0.10 * min(s.rompantes, 3), 0.10, 0.90)
    rompante? = urgencia - controle > 0.25
    novo = %{s | valencia: Float.round(v, 4), excitacao: Float.round(e, 4), controle: Float.round(controle, 4),
                 rompantes: s.rompantes + if(rompante?, do: 1, else: 0)}
    {:reply, %{valencia: novo.valencia, excitacao: novo.excitacao, urgencia: Float.round(urgencia, 4),
               controle: novo.controle, rompante: rompante?}, novo}
  end

  @impl true
  def handle_info(:tick, s) do
    v = s.base_valencia + 0.85 * (s.valencia - s.base_valencia)
    e = s.base_excitacao + 0.80 * (s.excitacao - s.base_excitacao)
    novo = %{s | valencia: Float.round(v, 4), excitacao: Float.round(e, 4)}
    if s.tick_ms > 0, do: Process.send_after(self(), :tick, s.tick_ms)
    {:noreply, novo}
  end

  defp clamp(x, lo, hi), do: x |> max(lo) |> min(hi)
end
