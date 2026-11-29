# Grava os números do vídeo rodando a Rede e o Humor reais do elixir_mente.
# Uso (de dentro de elixir_mente/): mix run ../video/arquitetura-elixir/gravar.exs
alias MenteElixir.{Rede, Humor, Ponte}
{:ok, n} = Ponte.carregar_arquivo_conceitos(Path.expand("../conceitos/conceitos-v2.json"))
Humor.resetar()
msgs = [
  %{texto: "Meu pedido tá atrasado faz uma hora", v: -0.6, e: 0.9,
    sementes: %{"atraso na entrega" => 0.9, "impaciência" => 0.7, "ansiedade de espera" => 0.6, "perder a hora" => 0.4}},
  %{texto: "Vou cancelar tudo!", v: -0.9, e: 1.0,
    sementes: %{"cancelamento" => 0.95, "frustração" => 0.7, "cliente irritado" => 0.6, "descaso" => 0.5}}
]
turnos = Enum.map(msgs, fn m ->
  r = Rede.pulso(m.sementes)
  h = Humor.impactar(m.v, m.e)
  %{texto: m.texto, sementes: m.sementes, rede: r, humor: h}
end)
File.write!(Path.expand("../video/arquitetura-elixir/dados/turnos.json"), JSON.encode!(%{conceitos: n, turnos: turnos}))
IO.puts("ok #{n} conceitos")
Enum.each(turnos, fn t -> IO.puts("#{t.texto}: avaliados #{t.rede.avaliados}, sobreviventes #{t.rede.sobreviventes}, cand #{length(t.rede.candidatos_jev)}, #{t.rede.tempo_ms} ms, hebb #{t.rede.sinapses_hebb} | humor #{inspect(t.humor)}") end)
