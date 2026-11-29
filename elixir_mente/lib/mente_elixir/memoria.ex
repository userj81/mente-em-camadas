defmodule MenteElixir.Memoria do
  @moduledoc """
  Memória episódica persistente em disco (`:dets`) da Mente em Camadas.

  Permite que a mente lembre do próprio trabalho entre conversas distintas (ideia original
  do projeto): cada atendimento concluído grava um episódio curado (cliente, pedido/assunto,
  conceitos acesos, desfecho) em `:dets`, sobrevive a reinícios da BEAM e pode ser resgatado
  em conversas futuras em < 1 ms.
  """
  use GenServer

  def start_link(opts \\ []) do
    name = Keyword.get(opts, :name, __MODULE__)
    GenServer.start_link(__MODULE__, opts, name: name)
  end

  def registrar(cliente_id, episodio, pid \\ __MODULE__) when is_map(episodio) do
    GenServer.call(pid, {:registrar, to_string(cliente_id), episodio})
  end

  def lembrar(cliente_id, limite \\ 5, pid \\ __MODULE__) do
    GenServer.call(pid, {:lembrar, to_string(cliente_id), limite})
  end

  def limpar(pid \\ __MODULE__), do: GenServer.call(pid, :limpar)

  @impl true
  def init(opts) do
    caminho = Keyword.get(opts, :arquivo, Path.expand("../../saidas/memoria_episodica.dets", __DIR__))
    File.mkdir_p!(Path.dirname(caminho))
    tab_name = Keyword.get(opts, :tabela, :mente_episodios)
    {:ok, tab} = :dets.open_file(tab_name, file: String.to_charlist(caminho), type: :set)
    {:ok, %{tab: tab}}
  end

  @impl true
  def handle_call({:registrar, cid, ep}, _from, s) do
    atuais =
      case :dets.lookup(s.tab, cid) do
        [{^cid, lista}] -> lista
        [] -> []
      end

    novo_ep = Map.put_new(ep, "ts", System.system_time(:second))
    atualizado = Enum.take([novo_ep | atuais], 20)
    :ok = :dets.insert(s.tab, {cid, atualizado})
    :ok = :dets.sync(s.tab)
    {:reply, {:ok, length(atualizado)}, s}
  end

  @impl true
  def handle_call({:lembrar, cid, limite}, _from, s) do
    lista =
      case :dets.lookup(s.tab, cid) do
        [{^cid, l}] -> Enum.take(l, limite)
        [] -> []
      end

    {:reply, lista, s}
  end

  @impl true
  def handle_call(:limpar, _from, s) do
    :ok = :dets.delete_all_objects(s.tab)
    :ok = :dets.sync(s.tab)
    {:reply, :ok, s}
  end

  @impl true
  def terminate(_reason, s) do
    :dets.close(s.tab)
    :ok
  end
end
