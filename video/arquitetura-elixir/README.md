# Vídeo · o motor da mente em Elixir/OTP

Animação de 24 s (1920×1080, 30 qps, com som) que mostra a árvore de processos do `elixir_mente`, quadro a quadro em
Three.js. Resultado: `exports/mente-elixir-arquitetura.mp4`.

Os números da tela não são inventados: `gravar.exs` roda a `Rede` e o `Humor` reais com duas mensagens de exemplo e
grava `dados/turnos.json`; `preparar.py` reconstrói quais conceitos cada pulso tocou, pela mesma regra do `rede.ex`
(sementes + os 8 primeiros do grupo + o que persistiu do turno anterior), e confere a contagem com a da Rede (20 = 20,
15 = 15).

| Cena | O que mostra | Fonte |
|---|---|---|
| Árvore | Supervisor `one_for_one` e os 5 filhos | `application.ex` |
| Rede | 2.076 conceitos; a mensagem toca 20, a inibição deixa 13, em 0,47 ms | pulso real |
| Neurônios | cada quente vira processo; ativação × 0,75 por tick, encerra abaixo de 0,05 (tempo 8× acelerado) | `neuronio.ex` |
| Humor | 1ª mensagem: urgência 0,35 × controle 0,39; 2ª: 0,64 × 0,32, rompante | `Humor.impactar` real |
| Queda | o Humor cai e só ele é reiniciado | estratégia `one_for_one` |
| Final | 14 candidatos vão ao Jev numa chamada; o episódio vai para a Memória | pulso real do 2º turno |

Ressalva: hoje o servidor que o Python chama usa só a `Rede` e a `Memória`. Os neurônios-processo e o `Humor` estão na
árvore e testados, mas ainda não entram no fluxo de cada mensagem. O vídeo mostra a arquitetura, não o caminho atual.

## Refazer

```bash
cd elixir_mente && mix run ../video/arquitetura-elixir/gravar.exs && cd ../video/arquitetura-elixir
python3 preparar.py && python3 som.py          # dados/cena.json e saida/som.wav
# three.js 0.187 em vendor/three (fora do git, mesmo pacote da bancada do rosto)
python3 -m http.server 18782 --bind 127.0.0.1  # a página precisa de http
# render quadro a quadro: a página expõe window.seek(t) e window.DUR; grave cada quadro e junte com ffmpeg
```
