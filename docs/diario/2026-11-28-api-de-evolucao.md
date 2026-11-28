# 28/11/2026 · A API de evolução: versões, rodadas e comparação

A regra do projeto é decidir por teste, não por opinião. Hoje ela virou máquina: cada escolha de desenho é uma **versão**
(um arquivo), a mesma bateria roda contra várias versões, tudo é medido e um juiz cego compara as falas. Nada disto foi
rodado com modelos reais ainda; **toda a verificação foi com o backend mock**, que prova o encanamento e os princípios, não
qual versão vence.

## O que foi montado

- **Versões declarativas** em `versoes/<id>.toml`, cada uma com ficha de hipótese (hipótese, fonte no estudo, métrica,
  critérios de confirmação e refutação, escritos antes de rodar). Hash de cada versão em `versoes/REGISTRO.json`: versão
  existente não se sobrescreve, mudança = versão nova. Um teste confere que cada variante muda só o que declara em relação à base.
- **Pipeline lendo a versão**, sem quebrar os 40 testes da V1: `v1-base` reproduz a V1 (a configuração padrão é idêntica).
- **Variantes do estudo** como opções: painel Choice + Score; urgência relativa ao controle; detector de conflito em dois
  tempos; reavaliação desligada / só racional / voltando ao instinto; humor persistente; racional cego ou vendo o painel (H1/H2);
  instinto com intuição de conteúdo (H3); e o **controle de persona única**, contra o qual se compara todo "soar humano".
- **Pedidos da primeira rodada real:** persona (ficha + banco de memórias, recuperação por gatilho) no racional e/ou no
  integrador; modelo do racional e do integrador como variante; limite de comprimento proporcional à excitação; checagem de
  escrita não latina (o integrador vazou caracteres chineses), de voz de assistente e de mistura de idioma.
- **Conceito da imperfeição:** sensibilidade ao instinto (H7: o mesmo rascunho com painel real e com painel neutro; ligável por
  rodada porque dobra as chamadas do integrador), par H7 forte × leve; H8 com conhecimento limitado pela persona e métrica de
  onisciência (3 perguntas fora do mundo da persona na bateria).
- **Rodadas e comparação:** SQLite em `saidas/`, caderno de observação por rodada, juiz cego com prompt versionado
  (`juizes/juiz-v1.toml`), `comparar` com métricas lado a lado, placar, custo e veredito calculado a partir dos critérios da ficha.
  API HTTP em 127.0.0.1 (biblioteca padrão) e CLI equivalente.

## Decisões de implementação, e por quê

- **Sem dependências novas:** `http.server`, `sqlite3`, `tomllib` (por isso Python 3.11 ou mais novo).
- **Registro de hashes no git**, não no banco: a imutabilidade vale em qualquer clone e uma mudança de versão aparece no diff.
- **Racional que vê o painel num módulo separado** (`racional_informado.py`): `racional.py` continua provadamente cego, e o teste
  de princípios roda em todas as versões.
- **Memórias só no instinto e no integrador;** o detector de conflito continua vendo apenas mensagem e rascunho.
- **Cada variante tem o seu controle** (`controle-sem-ficha`, `controle-persona`, `controle-persona-sem-memorias`,
  `controle-persona-limitado`): comparar uma versão sem persona com um controle com persona não isola nada.
- **Erro de fato deixou de ser veto** (ajuste de conceito do dono do projeto): fica medido e mostrado. Continua proibido o
  integrador alterar fato afirmado pelo racional, medido como `taxa_contradicao_com_o_racional` (números na fala que o
  rascunho não tem). Esta proxy não mede erro do próprio racional, que exigiria gabarito.
- **Erro de provedor não derruba a rodada** (alguns modelos podem recusar por política de dados): vira registro na situação e
  no caderno; a versão é pulada depois de dois erros seguidos.
- **Teto de custo** checado antes de cada chamada: a rodada passa do teto no máximo pelo custo de uma chamada.

## Limites desta etapa

- Heurísticas declaradas: carga cognitiva = tamanho da mensagem; onisciência = sem marca de humildade e com 25 palavras ou
  mais; sinal precoce = energia de coativação das probabilidades do reflexo. Os cortes são propostas a calibrar com o dado real.
- A curva de rompantes × θ usa o controle observado na rodada (o controle depende do caminho).
- O preço do modelo do juiz é suposição; os dos demais vêm da listagem do OpenRouter de 28/11/2026 (`precos.toml`).
- A persona de exemplo é mínima e só serve aos testes; as personas reais entram como versões novas.

## Próximo passo

Rodar a primeira bateria real (comando e estimativa no README, seção "A primeira bateria real"), copiar o caderno para
`docs/resultados/` e registrar no diário o que cada ficha de hipótese disse.
