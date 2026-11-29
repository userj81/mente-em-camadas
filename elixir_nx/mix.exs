defmodule MenteNx.MixProject do
  use Mix.Project

  def project do
    [
      app: :mente_nx,
      version: "0.1.0",
      elixir: "~> 1.18",
      start_permanent: Mix.env() == :prod,
      deps: deps()
    ]
  end

  def application do
    [
      extra_applications: [:logger]
    ]
  end

  defp deps do
    [
      {:nx, "~> 1.0"},
      {:exla, "~> 1.0"},
      {:bumblebee, "~> 0.8.0"}
    ]
  end
end
