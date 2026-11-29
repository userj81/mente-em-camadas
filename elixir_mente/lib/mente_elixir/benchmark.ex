defmodule MenteElixir.Benchmark do
  @moduledoc """
  Benchmark local (US$ 0,00) do motor sináptico em Elixir/OTP com 2.076, 10.000 e 50.000 conceitos.
  """
  alias MenteElixir.Rede

  def rodar do
    IO.puts("=== Benchmark Motor Sináptico Elixir/OTP ===")

    for n <- [2_076, 10_000, 50_000] do
      {:ok, ^n} = Rede.gerar_rede_sintetica(n, max(48, div(n, 50)))

      # Simula 5 turnos de uma conversa com 6 conceitos-semente ativados por turno
      tempos =
        for t <- 1..5 do
          base = t * 10
          sementes = %{
            "c#{base + 1}" => 0.92,
            "c#{base + 2}" => 0.85,
            "c#{base + 3}" => 0.74,
            "c11" => 0.65,
            "c12" => 0.58,
            "c#{min(n, base + 50)}" => 0.62
          }

          r = Rede.pulso(sementes)
          r.tempo_ms
        end

      est = Rede.estatisticas()
      media = Float.round(Enum.sum(tempos) / length(tempos), 3)
      max_t = Float.round(Enum.max(tempos), 3)

      IO.puts(
        "  n=#{String.pad_leading(Integer.to_string(n), 6)} conceitos | " <>
          "média=#{media} ms (máx=#{max_t} ms) | " <>
          "sinapses_hebb=#{est.sinapses_hebb} | restos=#{est.restos_ativos} | " <>
          "RAM_ETS=#{est.memoria_ets_mb} MB"
      )
    end
  end
end
