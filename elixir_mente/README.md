# Motor Sináptico em Elixir/OTP (`elixir_mente`)

Protótipo funcional do motor de sinapses vivas (`H14` + `H16`) em **Elixir/OTP** (BEAM), desenhado para escalar a Mente em Camadas de `2.076` para **10.000–50.000+ conceitos** sem explodir latência nem custo no Jev.

## Arquitetura OTP

- **`MenteElixir.Rede`**: rede sináptica em `ETS` (`:mente_nos`, `:mente_grupos`, `:mente_restos`, `:mente_pesos`) executando persistência com decaimento, propagação de 1 passo (Hebb + tema), inibição lateral, limiar de disparo e aprendizado de Hebb. Reduz 50.000 conceitos aos `top_k` (ex.: 20–40) candidatos quentes enviados numa única chamada ao Jev.
- **`MenteElixir.Neuronio`**: processo `GenServer` efêmero (`DynamicSupervisor` + `Registry`) para neurônios da memória de trabalho que decaem em tempo real entre mensagens e se encerram sozinhos ao cair abaixo do limiar.
- **`MenteElixir.Humor`**: processo `GenServer` de estado afetivo contínuo (valência, excitação, controle e sinal de rompante) com retorno autônomo ao repouso via ticks temporais.
- **`MenteElixir.Ponte`**: carrega `../conceitos/conceitos-v2.json` (2.076 conceitos rotulados pelo Jev) via `JSON` nativo do Elixir, sem dependências externas.

## Como rodar

```bash
cd elixir_mente
mix test
mix run -e "MenteElixir.Benchmark.rodar()"
```

## Benchmark medido (BEAM, Erlang/OTP 29 + Elixir 1.20)

| Conceitos na rede | Média por pulso (5 turnos) | Máximo | Sinapses Hebb aprendidas | RAM ETS |
| :---: | :---: | :---: | :---: | :---: |
| 2.076 | 0,186 ms | 0,445 ms | 81 | 0,52 MB |
| 10.000 | 0,087 ms | 0,128 ms | 81 | 2,40 MB |
| 50.000 | 0,092 ms | 0,117 ms | 81 | 11,87 MB |
