"""Vida: o que faz a face deixar de ser pose e virar comportamento. Tudo calculado, sem modelo e sem sorteio solto.

Entra a linha do tempo da emoção (``ponte_3d.quadros``), a boca (``boca.boca``) e o volume da fala ao longo do tempo
(``envelope``). Sai a linha do tempo final, quadro a quadro, com sete camadas somadas:

1. assimetria: os dois lados da face nunca são iguais; provocação é de um lado só;
2. respiração da expressão: a emoção relaxa durante a fala e reacende nas sílabas fortes;
3. batidas da fala: em cada sílaba forte, a cabeça acena e a sobrancelha age (sobe, ou franze mais se há desprazer);
4. boca com força: a abertura acompanha o volume real do áudio;
5. olhar: encara, desvia para pensar, volta para falar, foge para baixo na vergonha; a cabeça acompanha um pouco;
6. piscar: ritmo ligado à excitação, de preferência nas pausas da fala e nas trocas de olhar;
7. micro-movimento: oscilação lenta e pequena de sobrancelha e cabeça, maior com a excitação.

As direções vêm da literatura citada em ``estudo.md`` e ``vida.md``; as magnitudes são propostas da bancada. A mesma
semente gera sempre o mesmo movimento (dá para testar e comparar).
"""

from __future__ import annotations

import array
import math
import random
import wave

import expressao as ex

FPS = 30
_PAR = ("Left", "Right")
_ABRE = {"jawOpen", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthUpperUpLeft", "mouthUpperUpRight"}


# ---------- volume da fala ----------
def envelope(caminho_wav: str, fps: int = FPS) -> list[float]:
    """Volume por quadro, de 0 a 1 (RMS normalizado pelo trecho mais forte e suavizado)."""
    with wave.open(caminho_wav) as w:
        sr, canais = w.getframerate(), w.getnchannels()
        dados = array.array("h", w.readframes(w.getnframes()))
    if canais == 2:
        dados = dados[::2]
    passo = max(1, sr // fps)
    rms = []
    for i in range(0, len(dados), passo):
        bloco = dados[i:i + passo]
        rms.append(math.sqrt(sum(x * x for x in bloco) / max(1, len(bloco))))
    if not rms:
        return []
    topo = sorted(rms)[int(len(rms) * 0.95)] or 1.0
    bruto = [min(1.0, x / topo) for x in rms]
    suave, y = [], 0.0
    for x in bruto:  # ataque rápido, queda lenta
        y += (x - y) * (0.6 if x > y else 0.25)
        suave.append(y)
    return suave


def batidas(env: list[float], fps: int = FPS, limiar: float = 0.62, intervalo: float = 0.42) -> list[float]:
    """Instantes (s) das sílabas fortes: picos locais do volume, separados por um intervalo mínimo."""
    saida: list[float] = []
    for i in range(1, len(env) - 1):
        if env[i] >= limiar and env[i] >= env[i - 1] and env[i] > env[i + 1]:
            t = i / fps
            if not saida or t - saida[-1] >= intervalo:
                saida.append(t)
    return saida


# ---------- peças ----------
def _sino(t: float, centro: float, largura: float) -> float:
    return math.exp(-((t - centro) / largura) ** 2)


def _ondas(t: float, fases: list[float]) -> float:
    """Oscilação lenta e sem repetição aparente, de −1 a 1 (três senos de frequências que não se casam)."""
    return (math.sin(0.61 * t * 2 * math.pi * 0.31 + fases[0]) + math.sin(2 * math.pi * 0.17 * t + fases[1])
            + 0.6 * math.sin(2 * math.pi * 0.43 * t + fases[2])) / 2.6


def _interp(chaves: list[dict], t: float) -> dict[str, float]:
    if not chaves or t <= chaves[0]["t"] or t >= chaves[-1]["t"]:
        return {}
    i = 1
    while chaves[i]["t"] < t:
        i += 1
    a, b = chaves[i - 1], chaves[i]
    f = (t - a["t"]) / max(1e-6, b["t"] - a["t"])
    f = f * f * (3 - 2 * f)  # entrada e saída suaves entre um som e outro
    nomes = set(a["blendshapes"]) | set(b["blendshapes"])
    return {n: a["blendshapes"].get(n, 0.0) * (1 - f) + b["blendshapes"].get(n, 0.0) * f for n in nomes}


def plano_do_olhar(sinais: dict, tempos: dict, rng: random.Random) -> list[tuple[float, float, float]]:
    """Lista de (instante, x, y): para onde o olho vai. x e y de −1 a 1; (0, 0) é encarar quem ouve."""
    lado = rng.choice((-1, 1))
    foge = sinais["vergonha"] + 0.6 * sinais["tristeza"]
    encara = max(sinais["raiva"], 0.6 * sinais["ameaca"])
    plano = [(0.0, 0.0, 0.0)]
    t_i, t_f, fim = tempos["instinto"], tempos["fala"], tempos["fim"]
    if sinais["ameaca"] > 0.5:  # susto: o olho dispara para o lado e volta
        plano += [(t_i + 0.05, 0.55 * lado, 0.1), (t_i + 0.45, 0.0, 0.0)]
    elif foge > 0.4:  # vergonha e tristeza: para baixo
        plano += [(t_i + 0.15, 0.2 * lado, -0.7 * min(1.0, foge))]
    elif encara < 0.5:  # pensar: desvia para cima e para o lado antes de falar
        plano += [(t_i + 0.25, 0.45 * lado, 0.3)]
    plano.append((max(t_i + 0.5, t_f - 0.15), 0.0, -0.25 * min(1.0, foge)))  # volta para falar
    t = t_f + rng.uniform(1.2, 2.2)
    pausa = 2.4 + 2.5 * encara - 1.2 * min(1.0, foge)  # quem tem raiva encara; quem tem vergonha foge mais
    while t < fim - 1.0:
        dx, dy = rng.uniform(0.25, 0.5) * rng.choice((-1, 1)), rng.uniform(-0.15, 0.2) - 0.5 * min(1.0, foge)
        plano += [(t, dx, dy), (t + rng.uniform(0.35, 0.7), 0.0, -0.25 * min(1.0, foge))]
        t += max(1.2, pausa + rng.uniform(-0.6, 0.6))
    return sorted(plano)


def _olhar_em(plano: list[tuple[float, float, float]], t: float) -> tuple[float, float]:
    """O olho salta (sacada de cerca de 60 ms) e fica; não desliza."""
    x = y = 0.0
    for i, (ti, xi, yi) in enumerate(plano):
        if t < ti:
            break
        f = min(1.0, (t - ti) / 0.06)
        ax, ay = (plano[i - 1][1], plano[i - 1][2]) if i else (0.0, 0.0)
        x, y = ax + (xi - ax) * f, ay + (yi - ay) * f
    return x, y


def plano_de_piscadas(sinais: dict, tempos: dict, pausas: list[float], olhares: list[float],
                      rng: random.Random) -> list[float]:
    """Instantes das piscadas. Mais excitação, mais piscadas; medo segura o olho aberto."""
    por_minuto = (14 + 14 * sinais["excitacao"]) * (1 - 0.5 * sinais["ameaca"])
    media = 60.0 / por_minuto
    saida, t = [], rng.uniform(0.4, 1.2)
    ancoras = sorted(pausas + olhares)
    while t < tempos["fim"]:
        perto = [a for a in ancoras if abs(a - t) < 0.5]  # puxa a piscada para a pausa ou a troca de olhar
        saida.append(perto[0] if perto else t)
        t = saida[-1] + max(0.6, rng.gauss(media, media * 0.35))
    return saida


def _piscar_em(piscadas: list[float], t: float) -> float:
    for p in piscadas:
        d = t - p
        if 0 <= d < 0.1:
            return math.sin(math.pi * d / 0.2)  # fecha em 100 ms
        if 0.1 <= d < 0.28:
            return math.cos(math.pi * (d - 0.1) / 0.36)  # abre mais devagar
    return 0.0


def _lados(b: dict[str, float], delta: float, um_lado_so: float) -> dict[str, float]:
    """Assimetria: um lado um pouco mais forte; na provocação, o sorriso fica quase só de um lado."""
    saida = {}
    for nome, v in b.items():
        if nome.endswith("Left"):
            v *= 1 + delta
        elif nome.endswith("Right"):
            v *= 1 - delta
            if nome in ("mouthSmileRight", "mouthDimpleRight"):
                v *= 1 - 0.75 * um_lado_so
        saida[nome] = min(1.0, v)
    return saida


# ---------- a linha do tempo final ----------
def animar(quadros: list[dict], chaves_boca: list[dict], env: list[float], painel, tempos: dict,
           pausas: list[float] | None = None, semente: int = 7, boca_por_quadro: list[dict] | None = None) -> list[dict]:
    """Soma as sete camadas à linha do tempo da emoção. ``pausas``: instantes (s da fala) de silêncio entre palavras."""
    s = ex.sinais(painel)
    rng = random.Random(semente)
    exc = s["excitacao"]
    delta = rng.uniform(0.05, 0.13) * rng.choice((-1, 1))
    fases = [rng.uniform(0, 6.28) for _ in range(9)]
    t_f = tempos["fala"]
    bats = [t_f + b for b in batidas(env)]
    plano = plano_do_olhar(s, tempos, rng)
    piscadas = plano_de_piscadas(s, tempos, [t_f + p for p in (pausas or [])], [p[0] for p in plano[1:]], rng)
    franze = max(s["raiva"], s["desprazer"] * 0.7) > 0.35  # na batida, a sobrancelha desce em vez de subir
    lado = 1 if delta > 0 else -1
    base_baixo = 4 * s["raiva"] + 7 * s["tristeza"] - 4 * s["ameaca"] - 2 * s["afeto"]
    base_inclina = lado * (5 * s["curiosidade"] + 3 * s["afeto"] + 2 * s["provocar"])
    saida = []
    for q in quadros:
        t = q["t"]
        i_env = int(round((t - t_f) * FPS))
        vol = env[i_env] if 0 <= i_env < len(env) else 0.0
        falando = 0 <= i_env < len(env)
        # 2. respiração da expressão
        relaxa = 0.74 + 0.26 * math.exp(-(t - t_f) / 2.5) if t > t_f else 1.0
        ganho = relaxa * (0.9 + 0.3 * vol) if falando else relaxa
        b = {n: min(1.0, v * ganho) for n, v in q["blendshapes"].items()}
        # 3. batidas da fala
        pulso = sum(_sino(t, bt + 0.03, 0.11) for bt in bats)
        pulso = min(1.0, pulso) * (0.55 + 0.45 * exc)
        if franze:
            for n in ("browDown", "eyeSquint"):
                for p in _PAR:
                    b[n + p] = min(1.0, b.get(n + p, 0.0) + 0.16 * pulso)
        else:
            b["browInnerUp"] = min(1.0, b.get("browInnerUp", 0.0) + 0.20 * pulso)
            for p in _PAR:
                b["browOuterUp" + p] = min(1.0, b.get("browOuterUp" + p, 0.0) + 0.14 * pulso)
        # 4. boca com força
        fecha = 0.0
        if falando and boca_por_quadro is not None:
            # som a som (fala.py): só a abertura acompanha o volume; forma do lábio e contato não dependem dele
            forma = boca_por_quadro[i_env] if i_env < len(boca_por_quadro) else {}
            fecha = forma.get("_fecha", 0.0)
            forca = 0.7 + 0.5 * vol
            for n, v in forma.items():
                if n != "_fecha":
                    b[n] = min(1.0, b.get(n, 0.0) + v * (forca if n in _ABRE else 1.0))
        elif falando:
            forca = 0.5 + 0.75 * vol
            for n, v in _interp(chaves_boca, t - t_f).items():
                b[n] = min(1.0, b.get(n, 0.0) + v * forca)
        # 7. micro-movimento
        micro = 0.5 + 0.8 * exc
        b["browInnerUp"] = max(0.0, b.get("browInnerUp", 0.0) + 0.025 * micro * _ondas(t, fases[0:3]))
        b = _lados(b, delta, s["provocar"])
        if fecha > 0:  # o contato dos lábios vence a emoção: fecha por cima de qualquer abertura e desfaz o sorriso aberto
            b["mouthClose"] = min(1.0, fecha * b.get("jawOpen", 0.0))
            for n in ("mouthUpperUpLeft", "mouthUpperUpRight", "mouthLowerDownLeft", "mouthLowerDownRight",
                      "mouthFunnel", "mouthStretchLeft", "mouthStretchRight"):
                if n in b:
                    b[n] *= 1 - fecha
        # 5. olhar
        ox, oy = _olhar_em(plano, t)
        ox += 0.02 * _ondas(t * 3.1, fases[3:6])  # o olho nunca fica parado de todo
        # 6. piscar
        pisca = _piscar_em(piscadas, t)
        for p in _PAR:
            b["eyeBlink" + p] = max(b.get("eyeBlink" + p, 0.0), pisca)
        for n, val in (("eyeLookOutLeft", ox), ("eyeLookInRight", ox), ("eyeLookInLeft", -ox), ("eyeLookOutRight", -ox),
                       ("eyeLookUpLeft", oy), ("eyeLookUpRight", oy), ("eyeLookDownLeft", -oy), ("eyeLookDownRight", -oy)):
            if val > 0:
                b[n] = min(1.0, 0.7 * val)
        if oy < 0:  # a pálpebra acompanha o olho que desce
            for p in _PAR:
                b["eyeBlink" + p] = max(b["eyeBlink" + p], 0.35 * -oy)
        cabeca = {
            "baixo_graus": q["cabeca"]["baixo_graus"] + base_baixo * relaxa + 2.6 * pulso - 6 * oy * 0.35
            + 0.7 * micro * _ondas(t, fases[3:6]),
            "lado_graus": 7 * ox * 0.35 + 0.9 * micro * _ondas(t * 0.8, fases[6:9]),
            "inclina_graus": base_inclina * relaxa + 0.6 * micro * _ondas(t * 0.6, fases[0:3]),
        }
        saida.append({"t": t, "blendshapes": {n: round(v, 4) for n, v in b.items() if v > 0.002},
                      "cabeca": {k: round(v, 3) for k, v in cabeca.items()}, "olhar": {"x": round(ox, 3), "y": round(oy, 3)}})
    return saida
