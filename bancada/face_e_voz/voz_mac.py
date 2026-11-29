"""Voz do sistema (macOS, comando ``say``) recebendo a prosódia calculada em ``expressao.py``. Sem custo e sem rede.

O que a voz obedece foi medido em 29/11/2026 (ver ``voz-do-mac.md``): tom (``pbas``), ritmo (``rate``) e troca no meio
da frase. Não obedece a variação da melodia (``pmod``) nem a volume (``volm``) no arquivo. Por isso:
- a variação da melodia é desenhada aqui, mudando o tom palavra por palavra;
- o volume é aplicado depois, como ganho no arquivo.

As constantes abaixo são da voz Luciana, a única em que a melodia por palavra não alterou a duração da fala.
"""

from __future__ import annotations

import array
import math
import subprocess
import wave

VOZ = "Luciana"
RITMO_BASE = 175  # palavras por minuto sem comando
RITMO_MIN, RITMO_MAX = 150, 320  # abaixo de 150 a Luciana não desacelera mais (medido)
ST_POR_UNIDADE_SOBE = 0.7  # semitons por unidade de pbas, medido
ST_POR_UNIDADE_DESCE = 1.3
VARIACAO_BASE_ST = 3.4  # distância entre os percentis 10 e 90 do tom, sem comando
PALAVRAS_DO_FINAL = 3
FINAL_ST = 3.0  # quanto o final sobe ou cai com contorno = ±1


def _unidades(st: float) -> int:
    return round(st / (ST_POR_UNIDADE_SOBE if st >= 0 else ST_POR_UNIDADE_DESCE))


def melodia(n_palavras: int, prosodia: dict[str, float]) -> list[float]:
    """Desvio de tom de cada palavra, em semitons: tom do estado + onda da variação + rampa do final da frase."""
    extra = max(0.0, VARIACAO_BASE_ST * (prosodia["amplitude_f0"] - 1))  # só dá para alargar, não estreitar
    saida = []
    for i in range(n_palavras):
        st = prosodia["f0_st"] + (extra / 2) * math.sin(2 * math.pi * i / 5)
        falta = n_palavras - 1 - i
        if falta < PALAVRAS_DO_FINAL:
            st += prosodia["contorno"] * FINAL_ST * (PALAVRAS_DO_FINAL - falta) / PALAVRAS_DO_FINAL
        saida.append(st)
    return saida


def comandos(texto: str, prosodia: dict[str, float]) -> str:
    """Texto com os comandos embutidos do ``say``: ritmo no começo e tom relativo antes de cada palavra."""
    palavras = texto.split()
    ritmo = round(min(RITMO_MAX, max(RITMO_MIN, RITMO_BASE * prosodia["ritmo"])))
    partes = [f"[[rate {ritmo}]]"]
    anterior = 0
    for palavra, st in zip(palavras, melodia(len(palavras), prosodia)):
        alvo = _unidades(st)
        if alvo != anterior:
            partes.append(f"[[pbas {alvo - anterior:+d}]]")
            anterior = alvo
        partes.append(palavra)
    return " ".join(partes)


def aplicar_ganho(caminho: str, db: float) -> None:
    """Volume como ganho no arquivo (16 bits), com teto para não estourar."""
    with wave.open(caminho) as w:
        params, dados = w.getparams(), array.array("h", w.readframes(w.getnframes()))
    pico = max(1, max(abs(x) for x in dados))
    fator = min(10 ** (db / 20), 32000 / pico)
    dados = array.array("h", (int(x * fator) for x in dados))
    with wave.open(caminho, "wb") as w:
        w.setparams(params)
        w.writeframes(dados.tobytes())


def falar(texto: str, prosodia: dict[str, float], saida_wav: str, voz: str = VOZ) -> str:
    """Gera o arquivo de áudio com a prosódia pedida. Devolve o texto com comandos que foi enviado."""
    cmd = comandos(texto, prosodia)
    subprocess.run(["say", "-v", voz, "-o", saida_wav, "--data-format=LEI16@22050", cmd], check=True)
    aplicar_ganho(saida_wav, prosodia["intensidade_db"])
    return cmd
