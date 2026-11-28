# Mente em Camadas

> 🚧 **Em desenvolvimento, e em público.** A V1 está **em construção**: o esqueleto roda de ponta a ponta com um backend
> de mentira (mock) e tem testes, mas **ainda não foi testada com os modelos reais**. Erros e mudanças de rumo ficam
> registrados no [diário](docs/diario/).

## A ideia em uma frase

Uma conversa soa mais humana quando a resposta nasce do **conflito** entre duas mentes de velocidades diferentes, e não
da ponderação limpa de um único modelo.

## O problema

Um modelo de linguagem gera texto plausível. Quando queremos que ele "sinta" alguma coisa, pedimos isso no prompt, e a
emoção fica como uma camada de tinta por cima: muda o tom e quase nunca muda o que é dito.

Não é assim que a gente funciona. O que reconhecemos como humano numa fala mora nos **vazamentos**: o rompante, a
hesitação, a frase que sai antes de pensar, a correção logo depois. Eles só aparecem quando partes da mente discordam e
quando uma delas chega antes da outra.

## A proposta

Três papéis, inspirados em ideias conhecidas da psicologia e da neurociência:

| Papel | Inspiração | O que faz |
| --- | --- | --- |
| **Instinto** | Sistema 1 (Kahneman) | Rápido, em probabilidades. Lê a mensagem e devolve um painel: ameaça, afeto, raiva, curiosidade, vontade de responder já |
| **Racional** | Sistema 2 (Kahneman) | Lento, em cadeia de pensamento. Escreve um rascunho de resposta **sem ver** o painel do instinto |
| **Integrador** | Intérprete (Gazzaniga), espaço de trabalho global (Baars) | O único que fala. Vê o rascunho e o painel, nunca o porquê de cada um, e junta os dois numa fala só |

```mermaid
flowchart LR
    M[Mensagem] --> I[Instinto<br/>frações de segundo]
    M --> R[Racional<br/>segundos]
    I -->|painel| X[Integrador]
    R -->|rascunho| X
    I -.->|reflexo| F[Fala]
    X --> F
```

A linha tracejada é o **reflexo** (um "hm", um suspiro, um silêncio), que sai direto para a fala antes de o racional
terminar.

As regras que seguram o desenho:

1. **A discordância é a característica central.** Nada no sistema existe para eliminá-la, só para administrá-la.
2. **O tempo é ingrediente.** O instinto pode falar antes de o racional terminar, e é daí que vem o vazamento.
3. **O racional é cego ao instinto.** Se visse o painel, os dois concordariam por contágio.
4. **O integrador só recebe resultados.** Como não sabe o porquê, racionaliza, como o intérprete de Gazzaniga.
5. **Poucos canais, capacidade limitada.** Só o que vence a competição entra na fala.
6. **O vazamento mexe no tom e na forma, nunca nos fatos.** O sistema pode soar imperfeito, mas não pode afirmar o que
   o racional sabe ser falso.

Não é uma tentativa de criar sentimento ou consciência. É uma **simulação funcional**: a pergunta é se a estrutura, sozinha,
muda a forma como o sistema fala.

## O plano

| Fase | O que entra | Estado |
| --- | --- | --- |
| **Desenho** | Conceito, fundamentos, princípios, critérios de pronto | ✅ [documento de design](docs/design.md) |
| **V1: instinto, razão e integrador** | Os três papéis em texto, reflexo, detector de conflito, modos regulado e rompante | 🚧 em construção (esqueleto + testes com mock; falta rodar com modelos reais) |
| **V2: campo associativo** | Cada palavra acende conceitos e abre "abas" na mente (ativação por propagação, memória de trabalho limitada) | ⏳ depois da V1 |
| **Voz e rosto** | Marcas de tom viram voz; o painel vira expressão facial (FACS) | ⏳ depois da V2 |

**A V1 fica pronta quando:** dez frases de teste produzirem painéis claramente diferentes, ao menos uma mostrar rascunho e
instinto discordando com o integrador resolvendo isso de forma visível, e mexer no limite de rompante mudar de fato a
frequência dos rompantes.

## Como rodar a V1

Python 3.10 ou mais novo, sem dependências em tempo de execução (só `pytest` para os testes).

```bash
# 1. sem rede e sem custo: backend mock (determinístico, só testa o encanamento)
python -m mente "Se você contar isso pra alguém, eu vou acabar com você." --debug
python -m mente "Quer saber? Esquece, você nunca me escuta mesmo!" --theta 0.5 --backend mock

# 2. com modelos reais: OpenRouter direto (gasta créditos)
export OPENROUTER_API_KEY=...        # a chave nunca vai para a linha de comando
python -m mente --backend openrouter --teto 0.50 --debug "Que horas o museu abre amanhã?"

# 3. avaliação das 10 frases de teste e dos 3 critérios de "Pronto quando" (grava em saidas/, fora do git)
python -m mente.avaliacao --backend mock
python -m mente.avaliacao --backend openrouter --teto 0.50

# 4. testes
pip install -e ".[dev]" && pytest
```

Flags da CLI: `--debug` (painel, rascunho, nota de conflito, modo e latências), `--theta` (limite de urgência para o
rompante, 0 a 1), `--backend mock|openrouter|gateway`, `--reavaliar` (devolve o conflito ao racional), `--teto` (para de
chamar ao atingir o gasto acumulado, em US$), `--saldo` (mostra o uso da chave). O backend `gateway` fala com um proxy
compatível configurado por variáveis de ambiente (`MENTE_GATEWAY_URL`, `MENTE_GATEWAY_TOKEN_FILE`).

Os modelos são configuráveis por variável: `MENTE_MODELO_RACIONAL`, `MENTE_MODELO_INTEGRADOR` (padrão
`minimax/minimax-m3`), `MENTE_MODELO_INSTINTO` e `MENTE_MODELO_CONFLITO` (padrão `typesafe/jev-1.14`).

**Estimativa de custo de uma rodada das 10 frases (a confirmar):** cerca de US$ 0,01 (até ~US$ 0,02 se o Jev cair no
fallback por LLM). É conta de tokens estimados, não medida: por frase, ~1.450 tokens de entrada no Jev (painel e
rascunho), ~330 de entrada e ~250 de saída no racional, ~700 de entrada e ~200 de saída no integrador. Preços por
milhão de tokens na listagem `GET /api/v1/models` do OpenRouter em 28/11/2026: Jev US$ 0,042 de entrada (saída
grátis) e MiniMax M3 US$ 0,23 de entrada e US$ 0,96 de saída.

### Como o código segue o desenho

| Papel | Módulo | Observação |
| --- | --- | --- |
| Instinto | `mente/instinto.py`, `mente/jev.py` | Jev devolve o painel; todo o formato da API do Jev mora em `jev.py` |
| Racional | `mente/racional.py` | Nenhuma função aceita o painel: ele não tem como entrar no prompt |
| Reflexo | `mente/reflexo.py` | Regras fixas, sai logo depois do instinto, antes do racional terminar |
| Detector de conflito | `mente/conflito.py` | O Jev avalia o **rascunho** com as perguntas do painel, sem ver o painel; o conflito é a distância entre os dois vetores, calculada em código |
| Portão | `mente/portao.py` | Rompante se urgência ≥ θ **e** há conflito; senão, regulado |
| Integrador | `mente/integrador.py`, `mente/verbalizacao.py` | Vê rascunho, painel, nota e modo; nunca a cadeia de pensamento |
| Voz | `mente/voz/` | Só interface e conversão de marcas para tags do ElevenLabs v3; não chama a API |

## Como acompanhar

- [`docs/design.md`](docs/design.md): o documento de design completo, com fundamentos, papéis, modos de saída e pontos
  em aberto.
- [`docs/diario/`](docs/diario/): o diário de desenvolvimento. Cada passo vira uma entrada datada.
- Issues estão abertas para perguntas, críticas e referências. Críticas ao desenho são especialmente bem-vindas.

## Licença

[MIT](LICENSE).
