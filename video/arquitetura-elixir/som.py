"""Trilha sintetizada da animação (numpy): um pad grave e um som curto em cada evento, nos mesmos tempos da cena.js."""
import json, pathlib, wave
import numpy as np
SR, DUR = 48000, 24.0
n = int(SR * DUR); t = np.arange(n) / SR
mix = np.zeros(n)
def env(dur, ataque=0.005, queda=None):
    m = int(SR * dur); x = np.arange(m) / SR; queda = queda or dur
    return np.minimum(1, x / ataque) * np.exp(-x / (queda / 4))
def poe(ini, sinal, ganho):
    i = int(ini * SR); f = min(n, i + len(sinal)); mix[i:f] += sinal[: f - i] * ganho
def tom(f, dur, ganho, ini, queda=None, harm=(1, .3, .1)):
    x = np.arange(int(SR * dur)) / SR
    s = sum(a * np.sin(2 * np.pi * f * (k + 1) * x) for k, a in enumerate(harm))
    poe(ini, s * env(dur, queda=queda), ganho)
rng = np.random.default_rng(3)
def ruido(dur, ganho, ini, corte=0.2):
    s = rng.standard_normal(int(SR * dur)); s = np.convolve(s, np.ones(int(1 / corte)) / int(1 / corte), "same")
    poe(ini, s * env(dur, ataque=dur * 0.4), ganho)
# pad: lá menor, entra devagar, abre no final
for f, a in [(55, .5), (110, .35), (164.8, .18), (220, .12)]:
    mix += a * np.sin(2 * np.pi * f * t + 0.3 * np.sin(2 * np.pi * 0.1 * t)) * np.clip(t / 2.5, 0, 1) * np.clip((DUR - t) / 1.5, 0, 1) * 0.10
# árvore: supervisor e 5 filhos
tom(440, .5, .25, .4); [tom(f, .4, .18, .85 + i * .22) for i, f in enumerate([523.3, 587.3, 659.3, 784, 880])]
ruido(.5, .25, 4.45)                          # mensagem viaja
[tom(880 * 1.5, .25, .14, 4.9 + i * .02) for i in range(4)]   # sementes
[tom(1318.5, .12, .05, 5.3 + i * .025) for i in range(16)]    # vizinhos
tom(196, .6, .12, 6.1, harm=(1, .5))          # inibição
ruido(.9, .2, 7.4)                            # voo
dados = json.loads(pathlib.Path("dados/cena.json").read_text())
for i, c in enumerate(dados["turnos"][0]["candidatos"]):
    tom(659.3 + 40 * (i % 5), .18, .06, 8.3 + i * .03)       # nascimento dos processos
    a, k = c["ativacao"], 0
    while a >= .05: a *= .75; k += 1
    tom(1046.5, .3, .07, 8.6 + k * .25 + .05)                # cada processo se encerra
for k in range(12): tom(2093, .03, .02, 8.6 + k * .25)       # tique do relógio
tom(330, .5, .15, 12.5); ruido(.5, .2, 13.8)                  # humor 1 e mensagem 2
tom(55, 1.4, .55, 14.5, harm=(1, .6, .3)); ruido(.8, .35, 14.5, .5)   # rompante
ruido(.6, .45, 16.3, .8); [tom(1760 + 200 * i, .2, .05, 16.3 + i * .03) for i in range(6)]   # queda
tom(523.3, .6, .18, 17.3); tom(784, .6, .14, 17.45)           # reergue
[tom(987.8, .15, .05, 20.2 + i * .05 + .9) for i in range(14)] # 14 ao Jev
for f in (220, 261.6, 329.6, 440): tom(f, 2.6, .12, 21.2, queda=2.6)   # acorde final
mix = mix / np.max(np.abs(mix)) * 0.8
pcm = (mix * 32767).astype("<i2")
with wave.open("saida/som.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print("ok saida/som.wav")
