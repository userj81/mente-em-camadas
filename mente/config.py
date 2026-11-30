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
    "memorias_busca": ("palavra", "vetorial"),
    "memoria_uso": ("informar", "transferir"),
    "via_rapida": ("nenhuma", "pauta_do_plano", "paralelo"),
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
    # H12: "informar" mostra as lembranças como contexto; "transferir" faz a lembrança colorir a leitura da mensagem
    memoria_uso: str = "informar"
    # H11: o que o racional sente (o painel) seleciona, omite, prioriza e pesa a pauta; nunca autoriza inventar
    pauta_afetiva: bool = False
    # H13: conflito de intenção (vontade impulsiva do instinto × dever pragmático do racional/sistema, com integração obrigatória)
    conflito_intencao: bool = False
    # H25: memória episódica cross-sessão em Elixir (:dets), resgatada em < 1 ms quando EstadoConversa traz cliente_id
    memoria_episodica: bool = False
    # Duas velocidades (v26): "pauta_do_plano" usa a pauta determinística do executor + sinal precoce em 0 ms quando o
    # planejador produziu fatos no turno; "paralelo" roda o racional em paralelo desde t=0 + sinal precoce.
    via_rapida: str = "nenhuma"
    # memória viva: "vetorial" busca por sentido (embeddings) e o Jev escolhe, entre os candidatos, as que importam
    memorias_busca: str = "palavra"
    memorias_candidatos: int = 6  # vizinhas por cosseno levadas ao Jev
    memorias_limiar: float = 0.20  # nota mínima do Jev (pergunta de escolha: as notas somam 1 com a opção "nenhuma")
    memorias_max: int = 2  # no máximo tantas passam
    modelo_embedding: str = field(default_factory=lambda: _env("MENTE_MODELO_EMBEDDING", "qwen/qwen3-embedding-8b"))
    # banco de conceitos: a mensagem acende conceitos e memórias vizinhas; as abas em foco entram no painel e na fala
    banco_conceitos: bool = False
    conceitos_id: str = "v1"  # conceitos/lista-<id>.txt e conceitos/conceitos-<id>.json
    abas_k: int = 5  # vizinhos por consulta (mensagem, cada palavra e cada conceito aceso)
    abas_decaimento: float = 0.5  # fator da propagação de um passo
    abas_limiar: float = 1.5  # similaridade mínima, em desvios-padrão acima da média (a escala do cosseno varia por modelo)
    abas_n: int = 4  # abas em foco
    # quem acende os conceitos: "embedding" (vizinhança de vetores) ou "jev" (cada conceito do banco é um neurônio:
    # uma pergunta de sim ou não por conceito, em poucas chamadas paralelas)
    conceitos_busca: str = "embedding"
    conceitos_minimo: float = 0.5  # no "jev", probabilidade mínima para o conceito acender
    conceitos_por_chamada: int = 100  # no "jev", perguntas por chamada
    # no "jev", inibição entre neurônios (H16): o conceito escolhido para uma aba abafa os parecidos, para as abas
    # cobrirem ideias diferentes. Parecido = cosseno entre os embeddings dos dois >= média + abas_parecidos_limiar
    # desvios das semelhanças entre pares de conceitos do banco (amostra fixa de abas_parecidos_amostra pares).
    # O limiar não foi calibrado.
    abas_inibir_parecidos: bool = False
    abas_parecidos_limiar: float = 2.0
    abas_parecidos_amostra: int = 4000
    # no "jev", camadas (H16): primeiro uma pergunta por grupo da lista (o tema), depois só os neurônios dos grupos
    # acesos. Nenhum dos três parâmetros foi calibrado.
    conceitos_camadas: bool = False
    camadas_minimo: float = 0.2  # probabilidade mínima para o grupo acender
    camadas_grupos_max: int = 10  # no máximo tantos grupos (os mais prováveis)
    camadas_exemplos: int = 6  # conceitos do grupo citados na pergunta dele
    abas_palavras_max: int = 12  # palavras relevantes da mensagem que acendem conceitos
    alfa_abas: float = 0.4  # peso das abas no painel final
    # H17: falso = as abas só mudam o estado (entram na mistura do painel) e não aparecem em palavras para quem fala
    abas_na_fala: bool = True
    # sinapses que aprendem (H14, sinapses.py): quatro peças locais, cada uma com a sua chave; exigem banco_conceitos.
    # O aprendido vive no estado da conversa. Nenhum dos parâmetros abaixo foi calibrado.
    sinapses_hebb: bool = False  # peso que se reforça entre itens que acendem juntos
    sinapses_persistencia: bool = False  # a ativação passa de um turno para o outro e decai
    sinapses_inibicao: bool = False  # entre os concorrentes, o forte abafa o fraco
    sinapses_disparo: bool = False  # só vira aba o que passa do limiar
    hebb_taxa: float = 0.5  # quanto do que falta para o teto um par ganha quando os dois acendem no máximo
    hebb_teto: float = 0.8  # peso máximo
    hebb_esquecimento: float = 0.05  # fração que todo peso perde a cada turno
    hebb_ganho: float = 1.0  # empurrão = ativação de quem acendeu × peso × ganho
    hebb_minimo: float = 0.02  # peso ou empurrão abaixo disto é descartado
    hebb_conjunto: int = 8  # quantos itens (os de maior pontuação) contam como acesos juntos
    persistencia_decaimento: float = 0.5  # fração da ativação que passa para o turno seguinte
    persistencia_minimo: float = 0.05  # resto menor que isto apaga
    persistencia_max: int = 16  # no máximo tantos itens guardados entre turnos
    inibicao_forca: float = 0.25  # cada um perde força × (maior pontuação − a própria)
    disparo_limiar: float = 0.08  # pontuação mínima para virar aba (vetor: ativação × intensidade; "jev": ativação)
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
    # ações no mundo simulado (H18, executor.py): desligado por padrão. "unico": o controle de modelo único escolhe as
    # ações do catálogo e fala numa chamada só
    # H18/H19/H21: "llm" = planejador LLM em paralelo ao racional; "jev" = o Jev em ciclo (neurônios de ação, dado que
    # falta, resolvido, humano); "llm_jev" = o planejador propõe e o Jev confere cada ação. "passos_max" limita o ciclo,
    # "retentativas" (H21) tenta de novo no mesmo turno e, se a falha persistir, passa para uma pessoa com o caso resumido.
    plano: dict = field(default_factory=lambda: {
        "forma": "nenhum", "confirmacao_validade": 2, "acoes_por_turno": 4,
        "passos_max": 4, "retentativas": 0, "limiar": 0.5, "limiar_sem_volta": None,
        "modelo": "", "modelo_decisor": "", "max_tokens": 400, "temperatura": 0.8, "decisor": "jev",
        "rotulo_pendente": "padrao", "trava_afirmacao": False,
        "fatos_acumulados": False, "sem_complemento": False})
    # H20 (atendimento.py): banco de atendimento e venda como segundo banco de neurônios do Jev. Cada item do banco é um
    # neurônio ("quando_se_aplica" vale para a fala do cliente?); os até ``maximo`` mais prováveis acima de ``minimo``
    # chegam ao integrador e ao planejador como "orientações de atendimento". ``fonte``: "atendimento" (o banco),
    # "persona" (as memórias da persona usadas como neurônios, que se juntam às memórias acesas), "ambos" ou
    # "empresa:<caminho>" (H22: o banco tirado do histórico de uma empresa por ``python -m mente.historico``).
    # Desligado por padrão. Nenhum dos limiares foi calibrado.
    atendimento: dict = field(default_factory=lambda: {
        "ativo": False, "banco": "atendimento-v1", "fonte": "atendimento", "maximo": 3, "minimo": 0.5,
        "por_chamada": 100, "persona_maximo": 2, "persona_minimo": 0.5})
    # H19 (falas.py): neurônios de fala. Uma conta única de força por fala-modelo: relevância (Jev) + proximidade
    # (embedding) + sintonia com o humor do painel + histórico de acerto − cansaço. "exemplo": a fala mais forte (acima
    # de ``limiar_exemplo``) vira exemplo de tom para o integrador; "reflexo": acima de ``limiar_reflexo`` e só quando o
    # planejador não executou nem propôs ação no turno, a fala sai direto, sem integrador. Pesos e limiares NÃO calibrados.
    falas: dict = field(default_factory=lambda: {
        "forma": "nenhuma", "banco": "falas-v1", "candidatos": 24, "limiar_exemplo": 0.35, "limiar_reflexo": 0.85,
        "cansaco_turnos": 3, "filtrar_reflexo": False,
        "pesos": {"relevancia": 0.40, "proximidade": 0.25, "sintonia": 0.15, "historico": 0.20, "cansaco": 0.30}})
    # H26 (cambio.py): câmbio automático em duas marchas. 1ª marcha = modelo leve (modelo_racional/integrador);
    # 2ª marcha = modelo_grande nos turnos de alta tensão emocional, rompante, conflito, atrito operacional ou caso aberto.
    cambio: dict = field(default_factory=lambda: {
        "ativo": False, "modelo_grande": "", "limiar_conflito": 0.35, "limiar_tensao": 0.60,
        "subir_sem_via_rapida": True, "subir_em_rompante": True, "subir_em_negacao": True})

    def __post_init__(self) -> None:
        if self.reavaliar and self.reavaliacao == "desligada":
            self.reavaliacao = "racional"
        for nome, validos in OPCOES.items():
            if getattr(self, nome) not in validos:
                raise ValueError(f"{nome}={getattr(self, nome)!r} inválido; use um de {validos}")
        if not 0.0 <= self.alfa_abas <= 1.0:
            raise ValueError(f"alfa_abas={self.alfa_abas!r} fora de 0 a 1")
        if min(self.memorias_candidatos, self.memorias_max, self.abas_k, self.abas_n) < 1:
            raise ValueError("memorias_candidatos, memorias_max, abas_k e abas_n devem ser >= 1")
        if self.conceitos_busca not in ("embedding", "jev", "elixir_jev"):
            raise ValueError('conceitos_busca deve ser "embedding", "jev" ou "elixir_jev"')
        if self.conceitos_busca in ("jev", "elixir_jev") and not self.banco_conceitos:
            raise ValueError('conceitos_busca = "jev" ou "elixir_jev" exige banco_conceitos')
        if self.conceitos_por_chamada < 1:
            raise ValueError("conceitos_por_chamada deve ser >= 1")
        if (self.abas_inibir_parecidos or self.conceitos_camadas) and self.conceitos_busca not in ("jev", "elixir_jev"):
            raise ValueError('abas_inibir_parecidos e conceitos_camadas só valem com conceitos_busca = "jev" ou "elixir_jev"')
        if self.abas_parecidos_amostra < 2:
            raise ValueError("abas_parecidos_amostra deve ser >= 2")
        if not 0.0 <= self.camadas_minimo <= 1.0:
            raise ValueError(f"camadas_minimo={self.camadas_minimo!r} fora de 0 a 1")
        if min(self.camadas_grupos_max, self.camadas_exemplos) < 1:
            raise ValueError("camadas_grupos_max e camadas_exemplos devem ser >= 1")
        if self.plano["forma"] not in ("nenhum", "unico", "unico_ciclo", "llm", "jev", "llm_jev"):
            raise ValueError('plano.forma deve ser "nenhum", "unico", "unico_ciclo", "llm", "jev" ou "llm_jev"')
        if self.plano["forma"] in ("unico", "unico_ciclo") and self.modo_geracao != "controle_persona":
            raise ValueError('plano.forma = "unico" ou "unico_ciclo" só vale no controle de persona única')
        if self.plano["forma"] in ("llm", "jev", "llm_jev") and self.modo_geracao != "camadas":
            raise ValueError("plano.forma llm, jev e llm_jev só valem no modo em camadas")
        if self.plano["passos_max"] < 1 or self.plano["retentativas"] < 0 or not 0.0 <= self.plano["limiar"] <= 1.0:
            raise ValueError("plano: passos_max >= 1, retentativas >= 0 e limiar de 0 a 1")
        if not 0.0 <= float(self.plano.get("temperatura", 0.8)) <= 2.0:
            raise ValueError("plano.temperatura deve ficar entre 0 e 2")
        if self.plano.get("decisor", "jev") not in ("jev", "llm"):
            raise ValueError('plano.decisor deve ser "jev" ou "llm"')
        if self.plano.get("rotulo_pendente", "padrao") not in ("padrao", "explicito"):
            raise ValueError('plano.rotulo_pendente deve ser "padrao" ou "explicito"')
        ta = self.plano.get("trava_afirmacao", False)
        if ta not in (False, True, "regex", "jev"):
            raise ValueError('plano.trava_afirmacao deve ser False, True, "regex" ou "jev"')
        lsv = self.plano.get("limiar_sem_volta")
        if lsv is not None and not 0.0 <= float(lsv) <= 1.0:
            raise ValueError("plano.limiar_sem_volta deve ficar entre 0 e 1")
        if self.plano.get("fatos_acumulados") and self.plano["forma"] not in ("llm", "jev", "llm_jev"):
            raise ValueError("plano.fatos_acumulados exige planejador nas camadas (llm, jev ou llm_jev)")
        if self.conflito_intencao and self.modo_geracao != "camadas":
            raise ValueError("conflito_intencao só vale no modo em camadas")
        if self.via_rapida != "nenhuma" and (self.modo_geracao != "camadas" or self.plano["forma"] not in ("llm", "jev", "llm_jev")):
            raise ValueError("via_rapida exige modo em camadas com planejador (llm, jev ou llm_jev)")
        if self.cambio.get("ativo"):
            if self.modo_geracao != "camadas":
                raise ValueError("cambio.ativo só vale no modo em camadas")
            if not str(self.cambio.get("modelo_grande", "")).strip():
                raise ValueError("cambio.ativo exige cambio.modelo_grande")
        self._validar_atendimento_e_falas()
        if self.banco_conceitos and self.modo_geracao != "camadas":
            raise ValueError("banco_conceitos só vale no modo em camadas")
        if self.sinapses_ligadas and not self.banco_conceitos:
            raise ValueError("as sinapses que aprendem exigem banco_conceitos")
        if not self.abas_na_fala and not self.banco_conceitos:
            raise ValueError("abas_na_fala = false exige banco_conceitos")
        for nome in ("hebb_taxa", "hebb_teto", "hebb_esquecimento", "hebb_minimo", "persistencia_decaimento",
                     "persistencia_minimo", "disparo_limiar"):
            if not 0.0 <= getattr(self, nome) <= 1.0:
                raise ValueError(f"{nome}={getattr(self, nome)!r} fora de 0 a 1")
        if min(self.hebb_ganho, self.inibicao_forca) < 0:
            raise ValueError("hebb_ganho e inibicao_forca não podem ser negativos")
        if self.hebb_conjunto < 2 or self.persistencia_max < 1:
            raise ValueError("hebb_conjunto deve ser >= 2 e persistencia_max >= 1")
        if self.memoria_uso == "transferir" and self.modo_geracao != "camadas":
            raise ValueError("memoria_uso = transferir só vale no modo em camadas")
        if self.pauta_afetiva and not (self.modo_geracao == "camadas" and self.racional_ve_painel
                                       and self.saida_racional == "pauta" and self.reavaliacao == "desligada"):
            # a revisão por conflito reescreveria a pauta sem o painel e misturaria os dois efeitos
            raise ValueError("pauta_afetiva exige camadas, racional_ve_painel, saida_racional = pauta e reavaliacao desligada")

    def _validar_atendimento_e_falas(self) -> None:
        a, f = self.atendimento, self.falas
        empresa = a["fonte"].startswith("empresa:") and bool(a["fonte"][len("empresa:"):].strip())
        if a["fonte"] not in ("atendimento", "persona", "ambos") and not empresa:
            raise ValueError('atendimento.fonte deve ser "atendimento", "persona", "ambos" ou "empresa:<caminho>"')
        if min(a["maximo"], a["por_chamada"], a["persona_maximo"]) < 1:
            raise ValueError("atendimento: maximo, por_chamada e persona_maximo devem ser >= 1")
        if not (0.0 <= a["minimo"] <= 1.0 and 0.0 <= a["persona_minimo"] <= 1.0):
            raise ValueError("atendimento: minimo e persona_minimo de 0 a 1")
        if a["ativo"] and self.modo_geracao != "camadas":
            raise ValueError("atendimento.ativo só vale no modo em camadas")
        if a["ativo"] and a["fonte"] in ("persona", "ambos") and not (self.memorias == "ligadas" and self.memorias_banco):
            raise ValueError("atendimento.fonte persona exige memorias ligadas e uma persona com memórias")
        if f["forma"] not in ("nenhuma", "exemplo", "reflexo"):
            raise ValueError('falas.forma deve ser "nenhuma", "exemplo" ou "reflexo"')
        if f["forma"] != "nenhuma" and self.modo_geracao != "camadas":
            raise ValueError("falas.forma só vale no modo em camadas")
        if f["forma"] == "reflexo" and self.plano["forma"] not in ("llm", "jev", "llm_jev"):
            raise ValueError("falas.forma reflexo exige planejador (saber se o turno agiu ou propôs ação)")
        if f["candidatos"] < 1 or f["cansaco_turnos"] < 1:
            raise ValueError("falas: candidatos e cansaco_turnos devem ser >= 1")
        if not (0.0 <= f["limiar_exemplo"] <= 1.0 and 0.0 <= f["limiar_reflexo"] <= 1.0):
            raise ValueError("falas: limiares de 0 a 1")
        pesos = f["pesos"]
        if set(pesos) != {"relevancia", "proximidade", "sintonia", "historico", "cansaco"} or min(pesos.values()) < 0:
            raise ValueError("falas.pesos: relevancia, proximidade, sintonia, historico e cansaco, todos >= 0")

    @property
    def sinapses_ligadas(self) -> bool:
        return self.sinapses_hebb or self.sinapses_persistencia or self.sinapses_inibicao or self.sinapses_disparo

    @property
    def modelo_do_controle(self) -> str:
        return self.modelo_controle or self.modelo_integrador

    @property
    def modelo_do_planejador(self) -> str:
        return self.plano["modelo"] or self.modelo_racional

    def para_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)
                if f.name not in ("backend", "teto_usd", "personagem", "memorias_banco", "persona_conhecimento")}
