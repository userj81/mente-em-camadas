defmodule MenteElixir.Application do
  @moduledoc """
  Árvore de supervisão OTP do motor sináptico da Mente em Camadas.

  Mantém vivos:
  - `MenteElixir.NeuronRegistry`: endereçamento de neurônios-processo ativos (memória de trabalho);
  - `MenteElixir.NeuronSupervisor`: `DynamicSupervisor` para neurônios vivos com decaimento temporal real;
  - `MenteElixir.Humor`: estado afetivo contínuo com retorno autônomo ao repouso;
  - `MenteElixir.Rede`: rede sináptica em ETS para escalar a 10.000–50.000+ conceitos com < 10 ms.
  """
  use Application

  @impl true
  def start(_type, _args) do
    children = [
      {Registry, keys: :unique, name: MenteElixir.NeuronRegistry},
      {DynamicSupervisor, strategy: :one_for_one, name: MenteElixir.NeuronSupervisor},
      MenteElixir.Humor,
      MenteElixir.Memoria,
      MenteElixir.Rede
    ]

    opts = [strategy: :one_for_one, name: MenteElixir.Supervisor]
    Supervisor.start_link(children, opts)
  end
end
