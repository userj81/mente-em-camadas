defmodule MenteElixirTest do
  use ExUnit.Case, async: false

  alias MenteElixir.{Humor, Memoria, Neuronio, Ponte, Rede, Servidor}

  setup do
    Rede.limpar()
    Humor.resetar()
    Memoria.limpar()
    :ok
  end

  test "sinapses de Hebb reforçam coativação e propagam no turno seguinte" do
    {:ok, 4} =
      Rede.carregar_conceitos([
        %{id: "atraso", grupo: "entrega", intensidade: 0.8},
        %{id: "raiva", grupo: "afeto", intensidade: 0.9},
        %{id: "estorno", grupo: "dinheiro", intensidade: 0.7},
        %{id: "calma", grupo: "afeto", intensidade: 0.3}
      ])

    # Turno 1: atraso + raiva acendem juntos → cria sinapse de Hebb entre os dois
    r1 = Rede.pulso(%{"atraso" => 0.9, "raiva" => 0.85})
    assert r1.sinapses_hebb >= 1

    # Turno 2: só 'atraso' chega; 'raiva' deve acender via persistência + empurrão de Hebb
    r2 = Rede.pulso(%{"atraso" => 0.8})
    ids = Enum.map(r2.candidatos_jev, & &1.id)
    assert "atraso" in ids
    assert "raiva" in ids
  end

  test "escala para 50.000 conceitos mantendo pulso abaixo de 25 ms" do
    {:ok, 50_000} = Rede.gerar_rede_sintetica(50_000, 500)
    r1 = Rede.pulso(%{"c10" => 0.95, "c20" => 0.88, "c30" => 0.72, "c40" => 0.65})
    r2 = Rede.pulso(%{"c10" => 0.90, "c55" => 0.80, "c999" => 0.75})

    assert r2.total_nos == 50_000
    assert length(r2.candidatos_jev) <= 40
    assert r1.tempo_ms < 25.0
    assert r2.tempo_ms < 25.0
  end

  test "humor persistente reage a impacto negativo e dispara sinal de rompante" do
    res1 = Humor.impactar(-0.95, 0.95)
    assert res1.valencia < 0.0
    assert res1.excitacao > 0.4

    res2 = Humor.impactar(-1.0, 1.0)
    assert res2.rompante == true
  end

  test "neurônio vivo em GenServer excita, acumula cansaço e decai até encerrar" do
    est1 = Neuronio.excitar("luto", 0.8, tick_ms: 25, decaimento: 0.4, minimo: 0.1)
    assert est1.ativacao == 0.8
    assert {:ok, _} = Neuronio.estado("luto")

    # Após alguns ticks autônomos, decai abaixo do mínimo e encerra o processo sozinho
    Process.sleep(160)
    assert Neuronio.estado("luto") == :inativo
  end

  test "carrega os 2.076 conceitos reais de conceitos/conceitos-v2.json e executa pulso em < 10 ms" do
    arq = Path.expand("../../conceitos/conceitos-v2.json", __DIR__)

    if File.exists?(arq) do
      {:ok, total} = Ponte.carregar_arquivo_conceitos(arq)
      assert total == 2_076

      r1 = Rede.pulso(%{"raiva" => 0.9, "atraso" => 0.85, "reclamação" => 0.8})
      assert r1.total_nos == 2_076
      assert r1.tempo_ms < 10.0
      assert r1.sinapses_hebb >= 1
    end
  end

  test "memória episódica em DETS grava e resgata atendimentos anteriores via Servidor JSON" do
    req1 = JSON.encode!(%{"cmd" => "registrar_episodio", "cliente" => "C-101",
                          "episodio" => %{"pedido" => "P-1001", "desfecho" => "troca_aberta"}})
    assert %{"ok" => true, "total_episodios" => 1} = Servidor.processar(req1)

    req2 = JSON.encode!(%{"cmd" => "lembrar", "cliente" => "C-101", "limite" => 3})
    assert %{"ok" => true, "episodios" => [%{"pedido" => "P-1001", "desfecho" => "troca_aberta"}]} =
             Servidor.processar(req2)
  end
end
