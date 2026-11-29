defmodule MenteElixir.Servidor do
  @moduledoc """
  Servidor JSON-lines sobre stdin/stdout (zero portas TCP, zero dependências externas).

  O processo Python mantém um único worker Elixir quente entre turnos e envia 1 JSON por linha:
  - `{"cmd": "carregar", "caminho": "..."}`
  - `{"cmd": "pulso", "sementes": {"raiva": 0.9, ...}, "top_k": 24, "reset": false}`
  - `{"cmd": "registrar_episodio", "cliente": "C-101", "episodio": {...}}`
  - `{"cmd": "lembrar", "cliente": "C-101", "limite": 3}`
  - `{"cmd": "stats"}`
  """
  alias MenteElixir.{Memoria, Ponte, Rede}

  def loop do
    case IO.gets("") do
      :eof ->
        :ok

      {:error, _} ->
        :ok

      linha ->
        resp = processar(String.trim(linha))
        IO.puts(JSON.encode!(resp))
        loop()
    end
  end

  def processar("") do
    %{"ok" => false, "erro" => "vazio"}
  end

  def processar(linha) do
    case JSON.decode(linha) do
      {:ok, %{"cmd" => "carregar", "caminho" => cam}} ->
        case Ponte.carregar_arquivo_conceitos(cam) do
          {:ok, total} -> %{"ok" => true, "total" => total}
          {:error, r} -> %{"ok" => false, "erro" => inspect(r)}
        end

      {:ok, %{"cmd" => "pulso", "sementes" => sem} = req} when is_map(sem) ->
        opts =
          [top_k: Map.get(req, "top_k", 24)]
          |> then(fn o ->
            if Map.get(req, "sinapses", true) do
              o
            else
              o ++ [persistencia_decaimento: 0.0, hebb_taxa: 0.0, hebb_ganho: 0.0]
            end
          end)

        sementes_f = Map.new(sem, fn {k, v} -> {to_string(k), v * 1.0} end)
        r = Rede.pulso(sementes_f, opts)

        cands =
          Enum.map(r.candidatos_jev, fn c ->
            %{
              "id" => c.id,
              "grupo" => c.grupo,
              "ativacao" => c.ativacao,
              "pontuacao" => c.pontuacao,
              "via" => to_string(c.via)
            }
          end)

        %{
          "ok" => true,
          "turno" => r.turno,
          "total_nos" => r.total_nos,
          "tempo_ms" => r.tempo_ms,
          "sinapses_hebb" => r.sinapses_hebb,
          "candidatos" => cands
        }

      {:ok, %{"cmd" => "registrar_episodio", "cliente" => cid, "episodio" => ep}} ->
        {:ok, n} = Memoria.registrar(cid, ep)
        %{"ok" => true, "total_episodios" => n}

      {:ok, %{"cmd" => "lembrar", "cliente" => cid} = req} ->
        eps = Memoria.lembrar(cid, Map.get(req, "limite", 5))
        %{"ok" => true, "episodios" => eps}

      {:ok, %{"cmd" => "stats"}} ->
        %{"ok" => true, "stats" => Rede.estatisticas()}

      {:ok, outro} ->
        %{"ok" => false, "erro" => "comando desconhecido: #{inspect(outro)}"}

      {:error, err} ->
        %{"ok" => false, "erro" => "json invalido: #{inspect(err)}"}
    end
  end
end
