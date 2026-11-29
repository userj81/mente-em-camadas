"""Camada motora contínua da face (Hipóteses F13–F15, bancada face e voz).

Módulo com estado próprio que roda quadro a quadro (30 Hz por padrão), recebe os
eventos do contrato v0 (``mensagem``, ``instinto``, ``racional``, ``fala``, ``fim``)
enquanto acontecem e mantém a face viva entre turnos e durante a escuta.

Três vias disputam os mesmos músculos (``camada-motora.md``):
1. Via emocional (rápida, involuntária): chega no evento ``instinto`` -> microexpressão.
2. Via voluntária (lenta, máscara e exibição intencional): chega no evento ``racional``.
3. Via da articulação (boca e batidas prosódicas): entra no evento ``fala``.

Não pensa e não chama LLM: só recebe sinais e devolve movimento a cada quadro.
"""

from __future__ import annotations

import math
import random
from types import SimpleNamespace

import expressao as ex
import fala as fa
import musculos as mu
import vida as vd

SORRISO_EDUCADO_MUSC = mu.de_aus({"AU12": 0.45})
_PAR = ("Left", "Right")
_ABRE = {"jawOpen", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthUpperUpLeft", "mouthUpperUpRight"}

# Impulsos curtos por reflexo do instinto (quando vier no evento instinto)
_REFLEXO_IMPULSO: dict[str, dict[str, float]] = {
    "bufa": {"corrugador": 0.35, "orbicular_boca_tenso": 0.35, "levantador_asa_nariz": 0.25},
    "suspira": {"frontal_medial": 0.28, "masseter_relaxa": 0.22, "flexor_pescoco": 0.18},
    "ri": {"zigomatico_maior": 0.45, "orbicular_orbital": 0.35, "depressor_labio": 0.2},
    "hesita": {"corrugador": 0.22, "orbicular_boca_pressao": 0.30},
    "acolhe": {"zigomatico_maior": 0.30, "orbicular_orbital": 0.22, "frontal_medial": 0.15},
    "firme": {"corrugador": 0.30, "orbicular_palpebral": 0.25, "orbicular_boca_pressao": 0.25},
}


def _painel_neutro() -> SimpleNamespace:
    return SimpleNamespace(
        ameaca=0.0, raiva=0.0, afeto=0.0, curiosidade=0.0,
        vergonha=0.0, provocar=0.0, responder_ja=0.0, valencia=3.0, excitacao=2.6,
    )


def _painel_de_dict(d: dict | None) -> SimpleNamespace:
    base = vars(_painel_neutro()).copy()
    if d:
        for k in base:
            if k in d and d[k] is not None:
                base[k] = float(d[k])
    return SimpleNamespace(**base)


class CamadaMotora:
    """Área motora dedicada à expressão facial contínua, guiada por eventos v0."""

    def __init__(self, fps: int = 30, exibicao_padrao: dict[str, float] | None = None, semente: int = 7) -> None:
        self.fps = fps
        self.exibicao_padrao = dict(exibicao_padrao) if exibicao_padrao is not None else dict(SORRISO_EDUCADO_MUSC)
        self.rng = random.Random(semente)
        self.t_global: float = 0.0
        self.fase: str = "repouso"  # repouso | ouvindo | instinto | racional | falando
        self.turno_atual: int = 0

        # Estado contínuo dos músculos (nunca reseta entre turnos!)
        self.estado_musculos: dict[str, float] = mu.repouso()
        self.via_emocional: dict[str, float] = mu.repouso()
        self.via_voluntaria: dict[str, float] = mu.repouso()
        self.humor_residual: dict[str, float] = mu.repouso()

        # Controle e máscara
        self.painel = _painel_neutro()
        self.controle_alvo: float = 0.7
        self.conflito_atual: float = 0.0
        self.mascara_atual: float = 0.0
        self.mascara_ativa: bool = False
        self.t_inicio_mascara: float = 0.0
        self.rompante_ativo: bool = False

        # Vida contínua (olhar, piscar, assimetria e micro-movimento)
        self.delta_lado: float = self.rng.uniform(0.05, 0.12) * self.rng.choice((-1, 1))
        self.fases_onda: list[float] = [self.rng.uniform(0, 6.28) for _ in range(9)]
        self.olhar_x: float = 0.0
        self.olhar_y: float = 0.0
        self.olhar_alvo_x: float = 0.0
        self.olhar_alvo_y: float = 0.0
        self.prox_olhar: float = 1.4
        self.pisca_t: float = -1.0  # >= 0 significa piscando agora
        self.prox_pisca: float = self.rng.uniform(1.0, 2.6)

        # Via da articulação (ativa durante a fala)
        self.t_inicio_fala: float = 0.0
        self.boca_trilha: list[dict] = []
        self.env_fala: list[float] = []
        self.batidas_fala: list[float] = []
        self.duracao_fala: float = 0.0
        self.texto_fala: str = ""
        self._fim_pendente: dict | None = None

    # ------------------------------------------------------------------ eventos v0
    def receber(self, evento: dict, alinhamento: dict | None = None,
                envelope: list[float] | None = None, duracao_audio: float | None = None) -> None:
        """Consome um evento do contrato v0 (mensagem, instinto, racional, fala, fim)."""
        tipo = evento.get("tipo")
        if "turno" in evento:
            self.turno_atual = int(evento["turno"])

        if tipo == "mensagem":
            self.fase = "ouvindo"
            self.mascara_ativa = False
            self.rompante_ativo = False
            self.boca_trilha = []
            self.env_fala = []
            self.batidas_fala = []
            # F15: enquanto ouve, foca o olhar em quem fala com leve atenção (curiosidade suave)
            self.olhar_alvo_x, self.olhar_alvo_y = 0.0, 0.05
            self.prox_olhar = self.t_global + 1.8
            self.via_emocional = {
                k: max(self.humor_residual.get(k, 0.0), 0.12 if k in ("frontal_medial", "frontal_lateral") else 0.0)
                for k in mu.POR_ID
            }

        elif tipo == "instinto":
            self.fase = "instinto"
            self.painel = _painel_de_dict(evento.get("painel"))
            self.via_emocional = mu.de_painel(self.painel)
            reflexo = str(evento.get("reflexo") or "").strip().lower()
            if reflexo in _REFLEXO_IMPULSO:
                for mid, bonus in _REFLEXO_IMPULSO[reflexo].items():
                    self.via_emocional[mid] = min(1.0, self.via_emocional.get(mid, 0.0) + bonus)
            # Antes do racional chegar, máscara = 0 -> microexpressão pura!
            self.mascara_ativa = False
            self.mascara_atual = 0.0
            self._ajustar_olhar_emocional()

        elif tipo == "racional":
            self.fase = "racional"
            self.controle_alvo = max(0.0, min(1.0, float(evento.get("controle", 0.7))))
            self.conflito_atual = max(0.0, min(1.0, float(evento.get("conflito", 0.0))))
            # Via voluntária com intenção própria: sorriso educado se há controle e desprazer/conflito,
            # ou postura calma/neutra se não há conflito.
            s = ex.sinais(self.painel)
            precisa_mascara = (s["raiva"] > 0.25 or s["desprazer"] > 0.25 or self.conflito_atual > 0.25)
            self.via_voluntaria = dict(self.exibicao_padrao) if precisa_mascara else mu.repouso()
            self.mascara_ativa = True
            self.t_inicio_mascara = self.t_global
            # Breve desvio de olhar ao formular a resposta (exceto na raiva alta que encara)
            if s["raiva"] < 0.5 and s["vergonha"] < 0.4:
                lado = 1.0 if self.delta_lado > 0 else -1.0
                self.olhar_alvo_x, self.olhar_alvo_y = 0.35 * lado, 0.22
                self.prox_olhar = self.t_global + 0.55

        elif tipo == "fala":
            self.fase = "falando"
            self._fim_pendente = None
            self.texto_fala = str(evento.get("texto", ""))
            self.rompante_ativo = bool(evento.get("rompante", False))
            if self.rompante_ativo:
                # Rompante derruba a máscara voluntária temporariamente para a emoção crua vazar
                self.controle_alvo = min(self.controle_alvo, 0.15)
            self.t_inicio_fala = self.t_global
            # Olho volta para o interlocutor ao falar
            s = ex.sinais(self.painel)
            self.olhar_alvo_x = 0.0
            self.olhar_alvo_y = -0.25 * min(1.0, s["vergonha"] + 0.6 * s["tristeza"])
            self.prox_olhar = self.t_global + 1.5
            self._preparar_articulacao(alinhamento, envelope, duracao_audio)

        elif tipo == "fim":
            # O pipeline emite 'fim' logo após entregar o texto; se a boca ainda está articulando o áudio,
            # segura a transição para repouso até a fala terminar de tocar.
            if self.fase == "falando" and self.boca_trilha and (self.t_global - self.t_inicio_fala) < self.duracao_fala:
                self._fim_pendente = dict(evento)
                return
            self._encerrar_turno(evento)

    def _encerrar_turno(self, evento: dict) -> None:
        self._fim_pendente = None
        self.fase = "repouso"
        self.boca_trilha = []
        self.env_fala = []
        self.batidas_fala = []
        self.rompante_ativo = False
        # Atualiza humor residual se vier no evento fim (a face lembra levemente o clima!)
        hum = evento.get("humor")
        if isinstance(hum, dict) and "valencia" in hum:
            p_hum = _painel_neutro()
            p_hum.valencia = float(hum.get("valencia", 3.0))
            p_hum.excitacao = float(hum.get("excitacao", 2.6))
            base_h = mu.de_painel(p_hum)
            self.humor_residual = {k: round(v * 0.35, 4) for k, v in base_h.items()}
        self.via_emocional = dict(self.humor_residual)
        self.via_voluntaria = mu.repouso()
        self.mascara_ativa = False

    def _ajustar_olhar_emocional(self) -> None:
        s = ex.sinais(self.painel)
        lado = 1.0 if self.delta_lado > 0 else -1.0
        if s["ameaca"] > 0.5:
            self.olhar_alvo_x, self.olhar_alvo_y = 0.50 * lado, 0.10
            self.prox_olhar = self.t_global + 0.40
        elif s["vergonha"] + 0.6 * s["tristeza"] > 0.4:
            foge = min(1.0, s["vergonha"] + 0.6 * s["tristeza"])
            self.olhar_alvo_x, self.olhar_alvo_y = 0.20 * lado, -0.65 * foge
            self.prox_olhar = self.t_global + 1.2
        else:
            self.olhar_alvo_x, self.olhar_alvo_y = 0.0, 0.0
            self.prox_olhar = self.t_global + 1.4

    def _preparar_articulacao(self, alinhamento: dict | None, envelope: list[float] | None,
                              duracao_audio: float | None) -> None:
        if alinhamento and alinhamento.get("characters"):
            fones = fa.fonemas(alinhamento)
            dur = duracao_audio or (max(alinhamento.get("character_end_times_seconds") or [0.0]) + 0.2)
            self.boca_trilha = fa.trilha(fones, dur, fps=self.fps)
            self.duracao_fala = dur
        elif self.texto_fala:
            # Fallback leve sem áudio: gera tempos aproximados de fala (14 caracteres/s)
            chars = list(self.texto_fala)
            dt_c = 1.0 / 14.0
            alin_sint = {
                "characters": chars,
                "character_start_times_seconds": [round(i * dt_c, 3) for i in range(len(chars))],
                "character_end_times_seconds": [round((i + 1) * dt_c, 3) for i in range(len(chars))],
            }
            dur = duracao_audio or max(0.6, len(chars) * dt_c + 0.2)
            self.boca_trilha = fa.trilha(fa.fonemas(alin_sint), dur, fps=self.fps)
            self.duracao_fala = dur
        else:
            self.boca_trilha = []
            self.duracao_fala = 0.0
        self.env_fala = list(envelope) if envelope else []
        self.batidas_fala = vd.batidas(self.env_fala, fps=self.fps) if self.env_fala else []

    # ------------------------------------------------------------------ passo 30 Hz
    def avancar(self, dt: float | None = None) -> dict:
        """Avança a camada motora em ``dt`` segundos e devolve o quadro pronto para o 3D."""
        dt = (1.0 / self.fps) if dt is None else float(dt)
        self.t_global += dt
        t = self.t_global
        s = ex.sinais(self.painel)
        exc = s["excitacao"]

        # 1. Máscara voluntária (sobe suave após o evento racional; cai suave no repouso)
        if self.mascara_ativa:
            m_alvo = self.controle_alvo
            self.mascara_atual += (m_alvo - self.mascara_atual) * (1.0 - math.exp(-dt / 0.30))
        else:
            self.mascara_atual += (0.0 - self.mascara_atual) * (1.0 - math.exp(-dt / 0.55))

        # 2. Arbitragem entre via emocional e via voluntária + inércia muscular
        alvo_musc = mu.arbitrar(self.via_emocional, self.via_voluntaria, self.mascara_atual)
        self.estado_musculos = mu.passo(self.estado_musculos, alvo_musc, dt)

        # 3. Tradução músculos -> blendshapes ARKit
        trad = mu.traduzir(self.estado_musculos, rig="arkit")
        b = dict(trad["blendshapes"])
        cabeca_baixo = trad["cabeca"]["baixo_graus"]

        # 4. Via da articulação (boca + batidas prosódicas durante a fala)
        t_fala = t - self.t_inicio_fala
        if self._fim_pendente is not None and t_fala >= self.duracao_fala:
            self._encerrar_turno(self._fim_pendente)
        i_fala = int(round(t_fala * self.fps))
        falando = self.fase == "falando" and 0 <= i_fala < len(self.boca_trilha)
        vol = self.env_fala[i_fala] if (falando and i_fala < len(self.env_fala)) else (0.55 if falando else 0.0)

        # Respiração da expressão durante a fala
        relaxa = (0.74 + 0.26 * math.exp(-t_fala / 2.5)) if (self.fase == "falando" and t_fala > 0) else 1.0
        ganho = relaxa * (0.9 + 0.3 * vol) if falando else relaxa
        b = {n: min(1.0, v * ganho) for n, v in b.items()}

        # Batidas de sílaba forte
        pulso = 0.0
        if falando and self.batidas_fala:
            pulso = min(1.0, sum(math.exp(-((t_fala - (bt + 0.03)) / 0.11) ** 2) for bt in self.batidas_fala))
            pulso *= (0.55 + 0.45 * exc)
            franze = max(s["raiva"], s["desprazer"] * 0.7) > 0.35
            if franze:
                for n in ("browDown", "eyeSquint"):
                    for p in _PAR:
                        b[n + p] = min(1.0, b.get(n + p, 0.0) + 0.16 * pulso)
            else:
                b["browInnerUp"] = min(1.0, b.get("browInnerUp", 0.0) + 0.20 * pulso)
                for p in _PAR:
                    b["browOuterUp" + p] = min(1.0, b.get("browOuterUp" + p, 0.0) + 0.14 * pulso)

        # Boca som a som (fala.py)
        fecha = 0.0
        if falando:
            forma = self.boca_trilha[i_fala]
            fecha = forma.get("_fecha", 0.0)
            forca = 0.7 + 0.5 * vol
            for n, v in forma.items():
                if n != "_fecha":
                    b[n] = min(1.0, b.get(n, 0.0) + v * (forca if n in _ABRE else 1.0))

        # 5. Micro-movimento + assimetria espontânea
        micro = 0.5 + 0.8 * exc
        onda0 = vd._ondas(t, self.fases_onda[0:3])
        onda1 = vd._ondas(t, self.fases_onda[3:6])
        onda2 = vd._ondas(t * 0.8, self.fases_onda[6:9])
        b["browInnerUp"] = max(0.0, b.get("browInnerUp", 0.0) + 0.025 * micro * onda0)
        b = vd._lados(b, self.delta_lado, s["provocar"])

        if fecha > 0:
            b["mouthClose"] = min(1.0, fecha * b.get("jawOpen", 0.0))
            for n in ("mouthUpperUpLeft", "mouthUpperUpRight", "mouthLowerDownLeft", "mouthLowerDownRight",
                      "mouthFunnel", "mouthStretchLeft", "mouthStretchRight"):
                if n in b:
                    b[n] *= 1.0 - fecha

        # 6. Olhar contínuo (sacadas rápidas ~60 ms + micro-deriva)
        if t >= self.prox_olhar:
            foge = min(1.0, s["vergonha"] + 0.6 * s["tristeza"])
            encara = max(s["raiva"], 0.6 * s["ameaca"])
            if self.fase == "ouvindo":
                # Durante a escuta, olha atento para quem fala com variações mínimas
                self.olhar_alvo_x = self.rng.uniform(-0.08, 0.08)
                self.olhar_alvo_y = self.rng.uniform(-0.04, 0.08)
                self.prox_olhar = t + self.rng.uniform(1.4, 2.4)
            elif abs(self.olhar_alvo_x) > 0.15:
                self.olhar_alvo_x, self.olhar_alvo_y = 0.0, -0.25 * foge
                self.prox_olhar = t + max(1.0, 2.2 + 2.0 * encara - 1.0 * foge)
            else:
                self.olhar_alvo_x = self.rng.uniform(0.20, 0.45) * self.rng.choice((-1, 1))
                self.olhar_alvo_y = self.rng.uniform(-0.12, 0.18) - 0.45 * foge
                self.prox_olhar = t + self.rng.uniform(0.35, 0.70)

        f_sacada = min(1.0, dt / 0.06)
        self.olhar_x += (self.olhar_alvo_x - self.olhar_x) * f_sacada
        self.olhar_y += (self.olhar_alvo_y - self.olhar_y) * f_sacada
        ox = self.olhar_x + 0.02 * vd._ondas(t * 3.1, self.fases_onda[3:6])
        oy = self.olhar_y

        for n, val in (("eyeLookOutLeft", ox), ("eyeLookInRight", ox), ("eyeLookInLeft", -ox), ("eyeLookOutRight", -ox),
                       ("eyeLookUpLeft", oy), ("eyeLookUpRight", oy), ("eyeLookDownLeft", -oy), ("eyeLookDownRight", -oy)):
            if val > 0:
                b[n] = min(1.0, 0.7 * val)

        # 7. Piscar contínuo (14 a 28/min conforme excitação, metade com medo)
        pisca = 0.0
        if self.pisca_t >= 0.0:
            self.pisca_t += dt
            if self.pisca_t < 0.10:
                pisca = math.sin(math.pi * self.pisca_t / 0.20)
            elif self.pisca_t < 0.28:
                pisca = math.cos(math.pi * (self.pisca_t - 0.10) / 0.36)
            else:
                self.pisca_t = -1.0
        elif t >= self.prox_pisca:
            self.pisca_t = 0.0
            por_min = max(6.0, (14.0 + 14.0 * exc) * (1.0 - 0.5 * s["ameaca"]))
            media = 60.0 / por_min
            self.prox_pisca = t + max(0.7, self.rng.gauss(media, media * 0.30))

        for p in _PAR:
            b["eyeBlink" + p] = max(b.get("eyeBlink" + p, 0.0), pisca)
        if oy < 0:
            for p in _PAR:
                b["eyeBlink" + p] = max(b["eyeBlink" + p], 0.35 * -oy)

        # 8. Cabeça viva (incluindo leve inclinação de escuta em F15)
        lado = 1.0 if self.delta_lado > 0 else -1.0
        escuta_inclina = (2.4 * lado) if self.fase == "ouvindo" else 0.0
        base_baixo = 4.0 * s["raiva"] + 7.0 * s["tristeza"] - 4.0 * s["ameaca"] - 2.0 * s["afeto"]
        base_inclina = lado * (5.0 * s["curiosidade"] + 3.0 * s["afeto"] + 2.0 * s["provocar"]) + escuta_inclina
        cabeca = {
            "baixo_graus": round(cabeca_baixo + base_baixo * relaxa + 2.6 * pulso - 6.0 * oy * 0.35 + 0.7 * micro * onda1, 3),
            "lado_graus": round(7.0 * ox * 0.35 + 0.9 * micro * onda2, 3),
            "inclina_graus": round(base_inclina * relaxa + 0.6 * micro * onda0, 3),
        }

        return {
            "t": round(t, 4),
            "fase": self.fase,
            "turno": self.turno_atual,
            "blendshapes": {n: round(v, 4) for n, v in b.items() if v > 0.002},
            "cabeca": cabeca,
            "olhar": {"x": round(ox, 3), "y": round(oy, 3)},
            "mascara": round(self.mascara_atual, 3),
            "vazamento": round(mu.vazamento(self.via_emocional, self.controle_alvo), 3),
            "musculos": {k: round(v, 3) for k, v in self.estado_musculos.items() if v > 0.005},
        }


def simular_eventos(eventos_lista: list[dict], fps: int = 30, alinhamento: dict | None = None,
                    envelope: list[float] | None = None, duracao_audio: float | None = None,
                    extra_pos_fim: float = 0.8) -> list[dict]:
    """Roda uma lista de eventos v0 pela camada motora contínua, gerando todos os quadros."""
    if not eventos_lista:
        return []
    ordenados = sorted(eventos_lista, key=lambda e: float(e.get("t", 0.0)))
    mot = CamadaMotora(fps=fps)
    dt = 1.0 / fps
    t_fim = max(float(e.get("t", 0.0)) for e in ordenados)
    if duracao_audio:
        ev_fala = next((e for e in ordenados if e.get("tipo") == "fala"), None)
        if ev_fala is not None:
            t_fim = max(t_fim, float(ev_fala.get("t", 0.0)) + duracao_audio)
    t_total = t_fim + extra_pos_fim

    quadros: list[dict] = []
    idx = 0
    passos = max(1, int(round(t_total * fps)))
    for i in range(passos + 1):
        t_alvo = i * dt
        while idx < len(ordenados) and float(ordenados[idx].get("t", 0.0)) <= t_alvo + 1e-6:
            ev = ordenados[idx]
            if ev.get("tipo") == "fala":
                mot.receber(ev, alinhamento=alinhamento, envelope=envelope, duracao_audio=duracao_audio)
            else:
                mot.receber(ev)
            idx += 1
        quadros.append(mot.avancar(dt))
    return quadros
