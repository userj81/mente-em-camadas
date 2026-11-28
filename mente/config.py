"""Configuração. Tudo ajustável por variável de ambiente, flag da CLI ou, para as versões da mente, por arquivo.

Os valores padrão reproduzem a V1 (versão ``v1-base``). Cada opção abaixo é uma variante testável: uma versão em
``versoes/<id>.toml`` liga uma delas e nada mais.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields


def _env(nome: str, padrao: str) -> str:
    return os.environ.get(nome, padrao)


# Valores aceitos por opção (validados ao carregar uma versão).
OPCOES = {
    "painel_formato": ("sim_nao", "choice_score"),
    "urgencia_formula": ("base", "relativa"),
    "conflito_modo": ("tardio", "dois_tempos"),
    "reavaliacao": ("desligada", "racional", "instinto"),
    "modo_geracao": ("camadas", "controle_persona"),
    "personagem_em": ("nenhum", "integrador", "ambos"),
    "limite_comprimento": ("nenhum", "proporcional"),
    "memorias": ("desligadas", "ligadas"),
    "conhecimento": ("livre", "limitado"),
    "saida_racional": ("rascunho", "pauta"),
    "cacoetes": ("regras", "nenhum"),
    "voz_interior": ("nenhuma", "do_painel", "da_mensagem"),
}


@dataclass
class Config:
    backend: str = "mock"  # mock | openrouter | gateway
    theta: float = 0.75  # limite de urgência para o rompante
    limiar_conflito: float = 0.30  # distância mínima entre painel e rascunho para haver conflito (a calibrar)
    cortes: dict = field(default_factory=dict)  # cortes por dimensão da verbalização (ver verbalizacao.CORTES_PADRAO)
    reavaliar: bool = False  # legado: equivale a reavaliacao="racional"
    fallback_llm: bool = True  # se o Jev não responder, pergunta por LLM comum
    teto_usd: float | None = None  # trava de gasto acumulado (None = sem trava)
    modelo_instinto: str = field(default_factory=lambda: _env("MENTE_MODELO_INSTINTO", "typesafe/jev-1.14"))
    modelo_conflito: str = field(default_factory=lambda: _env("MENTE_MODELO_CONFLITO", "typesafe/jev-1.14"))
    modelo_racional: str = field(default_factory=lambda: _env("MENTE_MODELO_RACIONAL", "minimax/minimax-m3"))
    modelo_integrador: str = field(default_factory=lambda: _env("MENTE_MODELO_INTEGRADOR", "minimax/minimax-m3"))
    modelo_fallback: str = field(default_factory=lambda: _env("MENTE_MODELO_FALLBACK", "minimax/minimax-m3"))
    max_tokens_racional: int = 700
    max_tokens_integrador: int = 600

    # --- variantes do estudo (padrão = V1) ---
    painel_formato: str = "sim_nao"
    urgencia_formula: str = "base"
    controle: dict = field(default_factory=lambda: {
        "base": 0.50,  # controle disponível sem carga, excitação nem rompantes recentes
        "peso_excitacao": 0.25,
        "peso_carga": 0.10,
        "peso_rompantes": 0.15,
        "janela_rompantes": 5,  # turnos
        "palavras_carga_maxima": 60,  # a carga chega a 1 com esse número de palavras na mensagem
    })
    conflito_modo: str = "tardio"
    limiar_precoce: float = 0.60  # energia de conflito do painel (0 a 1) a partir da qual o sinal precoce dispara
    reavaliacao: str = "desligada"
    humor: dict = field(default_factory=lambda: {
        "ativo": False,
        "base_valencia": 0.10,  # humor em -1 (muito negativo) a 1 (muito positivo); 0 = neutro
        "base_excitacao": 0.0,
        "inercia": 0.50,
        "escala_impacto": 0.50,
        "ganho": 1.0,  # quanto do humor entra no painel
    })
    racional_ve_painel: bool = False
    instinto_conteudo: bool = False
    modo_geracao: str = "camadas"
    personagem_em: str = "nenhum"
    persona_id: str = ""  # personas/<id>.json: ficha + banco de memórias
    personagem: dict = field(default_factory=dict)  # ficha da persona (carregada pela versão)
    memorias: str = "desligadas"  # "ligadas": memórias acesas entram no instinto e no integrador
    memorias_top_k: int = 3
    memorias_banco: list = field(default_factory=list)
    conhecimento: str = "livre"  # H8: "limitado" = a persona define o que sabe e o que não sabe (racional, integrador e controle recebem a fronteira)
    persona_conhecimento: dict = field(default_factory=dict)  # {"sabe", "nao_sabe"} da persona
    saida_racional: str = "rascunho"  # "pauta": o racional entrega fatos e pontos (sem frases prontas) e o integrador escreve a fala
    cacoetes: str = "regras"  # "nenhum": a verbalização não injeta marcas fixas nem "quer dizer" por regra; o integrador decide
    voz_interior: str = "nenhuma"  # H10: "do_painel" | "da_mensagem": o sentimento em palavras, por modelo leve, para o integrador
    modelo_voz_interior: str = field(default_factory=lambda: _env("MENTE_MODELO_VOZ_INTERIOR", "mistralai/mistral-nemo"))
    max_tokens_voz_interior: int = 120
    limite_comprimento: str = "nenhum"
    comprimento: dict = field(default_factory=lambda: {"palavras_min": 12, "palavras_max": 60})
    modelo_controle: str = field(default_factory=lambda: _env("MENTE_MODELO_CONTROLE", ""))  # vazio = modelo do integrador
    max_tokens_controle: int = 600

    def __post_init__(self) -> None:
        if self.reavaliar and self.reavaliacao == "desligada":
            self.reavaliacao = "racional"
        for nome, validos in OPCOES.items():
            if getattr(self, nome) not in validos:
                raise ValueError(f"{nome}={getattr(self, nome)!r} inválido; use um de {validos}")

    @property
    def modelo_do_controle(self) -> str:
        return self.modelo_controle or self.modelo_integrador

    def para_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)
                if f.name not in ("backend", "teto_usd", "personagem", "memorias_banco", "persona_conhecimento")}
