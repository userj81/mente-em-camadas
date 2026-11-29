defmodule MenteElixir.Ponte do
  @moduledoc """
  Ponte entre o laboratório Python (`conceitos/conceitos-v2.json`) e o motor sináptico Elixir/OTP.

  Usa o módulo `JSON` nativo do Elixir 1.18+ (zero dependências externas) para carregar os 2.076 conceitos
  rotulados pelo Jev, executar o pulso sináptico (H14) em microssegundos e devolver os candidatos quentes
  que o Python/Jev avalia numa única chamada.
  """
  alias MenteElixir.Rede

  def carregar_arquivo_conceitos(caminho, pid \\ Rede) do
    with {:ok, bruto} <- File.read(caminho),
         {:ok, dados} <- JSON.decode(bruto) do
      itens = Map.get(dados, "conceitos") || Map.get(dados, "itens", [])

      conceitos =
        Enum.map(itens, fn item ->
          carga = Map.get(item, "carga", %{})
          intensidade =
            case Map.get(carga, "intensidade") do
              v when is_number(v) -> min(1.0, max(0.1, v * 1.0))
              _ ->
                val = abs(Map.get(carga, "valencia", 0.0) * 1.0)
                exc = Map.get(carga, "excitacao", 0.5) * 1.0
                min(1.0, max(0.1, (val + exc) / 2.0))
            end

          %{
            id: Map.fetch!(item, "palavra"),
            grupo: Map.get(item, "grupo") || Map.get(carga, "emocao", "geral"),
            intensidade: intensidade
          }
        end)

      Rede.carregar_conceitos(conceitos, pid)
    end
  end
end
