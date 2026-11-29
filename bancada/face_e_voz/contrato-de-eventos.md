# Contrato de eventos por turno (proposta)

29/11/2026 · bancada face e voz · versão 0, a combinar com a frente principal

Um formato só para o que a mente publica a cada turno. O rosto 3D, a voz e qualquer painel de observação leem o mesmo
fluxo, e nenhuma das frentes precisa importar o código da outra.

## Formato

Uma linha JSON por evento (JSON Lines), na ordem em que as coisas acontecem. `t` é o tempo em segundos desde a chegada
da mensagem. Campo desconhecido é ignorado por quem lê; campo novo não quebra ninguém.

```json
{"v": 0, "tipo": "mensagem", "turno": 12, "t": 0.0, "texto": "Isso não foi o que a gente combinou."}
{"v": 0, "tipo": "instinto", "turno": 12, "t": 0.41, "painel": {"ameaca": 0.2, "raiva": 0.8, "afeto": 0.0, "curiosidade": 0.1, "vergonha": 0.0, "provocar": 0.0, "responder_ja": 0.9, "valencia": 1.5, "excitacao": 4.6}, "reflexo": "bufa"}
{"v": 0, "tipo": "racional", "turno": 12, "t": 3.2, "controle": 0.7, "conflito": 0.55}
{"v": 0, "tipo": "fala", "turno": 12, "t": 3.9, "texto": "Entendo. Vou ver isso agora.", "rompante": false}
{"v": 0, "tipo": "fim", "turno": 12, "t": 4.0}
```

| Evento | Quando | Campos | Quem usa |
| --- | --- | --- | --- |
| `mensagem` | a mensagem chega | `texto` | relógio do turno |
| `instinto` | o painel fica pronto | `painel` (as 9 dimensões de `mente.painel.Painel`), `reflexo` ou `null` | face sentida, microexpressão |
| `racional` | a pauta fica pronta | `controle` (0 a 1), `conflito` (0 a 1) | máscara da face, degrau da voz |
| `fala` | o integrador entrega | `texto`, `rompante` | voz e boca |
| `fim` | o turno acaba | | soltar a face |

Opcionais, para observação: `sinapses` (conceitos acesos e força), `humor` (valência e excitação persistentes), `acao`
(ação executada no mundo).

## Regras

- Quem publica é a mente (`mente/`, frente principal). Quem lê é a bancada e os painéis.
- Os valores são os que a mente já calcula; o contrato não pede cálculo novo.
- Os tempos são os reais do turno. A diferença entre `instinto.t` e `racional.t` é a duração da microexpressão.
- Transporte de partida: arquivo `.jsonl` por conversa e, ao vivo, o mesmo conteúdo por eventos enviados pelo servidor
  (SSE) em porta local.
- Nenhum dado de pessoa real nos exemplos do repositório.
