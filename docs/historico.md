# Banco da empresa tirado do histórico de atendimento (H22)

Hipótese H22: um banco de conceitos tirado do histórico de atendimento de uma empresa resolve mais situações dessa
empresa do que o banco geral. Este documento é da **ferramenta**. Nenhum experimento foi rodado (a H22 continua "não
testada"), e dado de empresa nunca entra neste repositório: aqui só há a ferramenta, provada com um histórico inventado.

## O que a ferramenta faz

```
histórico (JSONL/CSV) ──importar──▶ texto mascarado + prova ──extrair──▶ banco da empresa + falas da casa
        (máquina da empresa, sem rede)        (só este texto vai ao modelo)       (fora do repositório)
```

1. `python -m mente.historico importar --entrada <pasta> --saida <pasta>` lê as conversas, **mascara os dados pessoais por
   regra de código** (sem rede, sem modelo) e prova a máscara.
2. `python -m mente.historico extrair --entrada <pasta mascarada> --saida <arquivo> --backend gateway --teto 0.50` manda
   ao modelo só o texto mascarado e devolve um banco no formato do banco de atendimento (`mente/atendimento.py`) e um
   banco de falas da casa (formato de `falas/falas-v1.json`).
3. A versão que ligar `atendimento.fonte = "empresa:<caminho do banco>"` passa a usar esse banco como neurônios, no lugar
   do banco geral. As versões existentes não mudam (o dourado em `testes/dourado-versoes-antigas.json` segue passando).

## Formato de entrada

Uma pasta com um ou mais arquivos `.jsonl` (uma mensagem por linha) e/ou `.csv` (cabeçalho na primeira linha, UTF-8):

| campo | obrigatório | valor |
| --- | --- | --- |
| `conversa` | sim | qualquer id; vira `c0001`, `c0002`... na saída (o id original não é guardado) |
| `autor` | sim | `cliente` ou `atendente` |
| `texto` | sim | o texto da mensagem |
| `data` | não | ISO (`2026-03-04T10:15:00`); ordena a conversa se todas as mensagens têm; só o mês é guardado |

```json
{"conversa": "ATD-0001", "autor": "cliente", "texto": "Meu pedido não chegou", "data": "2026-03-04T10:15:00"}
```

Linha inválida (JSON quebrado, autor diferente de cliente/atendente, texto vazio) é ignorada e contada no relatório.
Termos que **não** são dado pessoal (nome da loja, nome de produto com duas palavras maiúsculas) vão em `manter.txt` na
pasta de entrada (ou `--manter <arquivo>`), um por linha; sem isso "Loja Brisa" seria tomada por nome de pessoa.

## O que é mascarado, e como se prova

E-mail, endereço da web, usuário (@), CPF, CNPJ, RG, cartão (número, final, validade, código), valor em reais, data, número
de pedido, protocolo e rastreio, CEP, telefone, endereço (rua, avenida, apartamento, bloco, bairro) e nome de pessoa. Todo
o resto de número com 5 dígitos ou mais também vira `<numero>`.

A prova que o `importar` grava junto do texto (`relatorio-mascara.json` e `.md`):

- **autoteste**: 13 casos com dado falso passam pela máscara antes de qualquer arquivo ser lido; se um falhar, nada é lido;
- **contagem** de cada máscara aplicada (sem o dado em si; os nomes aprendidos são só contados);
- **segunda leitura** do arquivo gravado, com um verificador separado: qualquer mensagem com cara de dado pessoal depois da
  máscara é trocada por `<mensagem removida>`, e o relatório só fecha com `residuos_apos = 0`;
- **sha256** do texto mascarado. O `extrair` recusa a pasta se o relatório não prova limpeza, se o hash não bate ou se
  uma releitura ainda achar resíduo.
- uma **amostra sorteada** (`amostra-para-revisao.md`) para uma pessoa ler.

**Limite, dito com franqueza:** nome próprio não tem formato. Pega-se o nome que a pessoa diz de si ("meu nome é", "aqui é a"),
o nome depois de saudação ("oi, Carla"), qualquer nome assim visto em *qualquer* conversa (vale para todas), uma lista de
nomes comuns do Brasil e dois ou mais nomes próprios seguidos. Um nome raro, isolado, sem nada disso em volta, passa. Por isso
a amostra de revisão existe: a empresa lê antes de mandar a extração a qualquer modelo.

## O que vai ao modelo, e o que nunca sai da máquina

| etapa | o que acontece | rede |
| --- | --- | --- |
| `importar` | lê o histórico bruto, mascara, grava texto mascarado e relatório | **nenhuma** |
| `extrair --estimar` | calcula o custo do pior caso a partir do texto mascarado | **nenhuma** |
| `extrair` | manda ao modelo, em lotes, **só o texto já mascarado** (e, na segunda chamada, rótulos contados e amostras de resolução tiradas dele) | só o backend escolhido |

Nunca sai da máquina: o histórico bruto, o mapa entre id original e `cNNNN`, os nomes aprendidos e qualquer dado antes da
máscara. O `extrair` não lê o bruto: só a pasta que o `importar` gravou.

Os dois comandos **recusam** ler ou gravar dentro de um repositório git (a única exceção é `exemplos/historico-ficticio/`,
inventado). A saída padrão sugerida é uma pasta fora de qualquer repositório. Se a mensagem de recusa aparecer, mude a
pasta; não há opção para contornar.

## Extração: o que sai

Para cada conversa o modelo lista produtos, problemas, objeções (e se foram resolvidas, e como) e o jeito de falar do
atendente. **O código confere cada achado**: o trecho citado tem de existir, literalmente, numa fala do autor certo daquela
conversa; o que não existe é descartado e contado em `descartes`. A **contagem é feita em código** (conversas distintas em
que o item aparece), nunca pela palavra do modelo. Só entra no banco o item que aparece em **pelo menos `--minimo` conversas**
(padrão 3: um problema visto em uma conversa só é uma pessoa, não um padrão; é proposta, mude se a empresa quiser). Texto com
número, aspas, `%`, valor ou marca de máscara é recusado: como no banco geral, número, prazo e valor vêm do sistema, não do banco.

| tipo no histórico | grupo no banco | `texto` |
| --- | --- | --- |
| produto | `caminho` | `Produto: ...` |
| problema | `recuperacao` | `Problema: ...` |
| objeção (e o que resolveu) | `objecao` | `Objeção: ...` |
| jeito da casa | `tecnica` | `Jeito da casa: ...` |

Cada item traz os campos do banco de atendimento (`id`, `grupo`, `texto`, `quando_se_aplica`, `orientacao`) mais `contagem`
(`conversas`, `de`, e `resolvidas` em problema e objeção) e `exemplo` (uma fala do cliente, mascarada). O banco de falas da
casa fica ao lado (`<nome>-falas.json`): falas do atendente com a situação (a fala do cliente antes), só de itens que
passaram do mínimo, e **nenhuma marcada `reflexo_ok`** (a empresa decide, depois de ler, quais podem sair sozinhas).

Custo: `--estimar` dá o pior caso antes (tokens do prompt real ÷ 3,5 + saídas supostas, declaradas na própria saída). Fora do
mock o `--teto` é obrigatório e a rodada para ao atingi-lo, sem gravar nada. O `extrair` imprime o custo ao final.

O banco é **gerado por modelo**: `origem.revisado_por_pessoa` nasce `false`. Uma pessoa da empresa deve ler antes de ligar
`atendimento.fonte` numa versão que fale com cliente.

## Usar com dados de uma empresa real

```
# 1. fora do repositório, de preferência num disco da própria empresa
python -m mente.historico importar --entrada ~/dados/empresa-x/bruto --saida ~/dados/empresa-x/mascarado
# 2. ler ~/dados/empresa-x/mascarado/amostra-para-revisao.md e relatorio-mascara.md
# 3. estimar, depois rodar com teto
python -m mente.historico extrair --entrada ~/dados/empresa-x/mascarado --saida ~/dados/empresa-x/banco.json --estimar
python -m mente.historico extrair --entrada ~/dados/empresa-x/mascarado --saida ~/dados/empresa-x/banco.json --backend gateway --teto 0.50
# 4. ligar numa versão (toml): [config.atendimento] ativo = true, fonte = "empresa:/caminho/banco.json"
```

## O que a empresa precisa autorizar

A ferramenta não decide a base legal: **o tratamento é da empresa, que é a controladora dos dados** (LGPD, Lei 13.709/2018,
art. 5º, VI). Antes de rodar com dado real, a empresa precisa ter resolvido, por conta própria:

- a **base legal** (art. 7º) para usar o histórico de atendimento nesta finalidade, e a compatibilidade com a finalidade
  original da coleta (art. 6º, I), inclusive o que a política de privacidade já diz ao cliente;
- a **autorização para enviar o texto, mesmo mascarado, ao provedor de modelo** escolhido (o gateway e o modelo recebem o
  texto mascarado; a empresa deve saber onde ele é processado e se o provedor retém dados);
- quem na empresa **lê a amostra de revisão** e responde por ela (a máscara é regra, e o limite está acima);
- o que fazer com os arquivos gerados: guardá-los na própria infraestrutura e apagar o mascarado quando não precisar mais.

Dado mascarado por regra pode ainda ser dado pessoal se alguém conseguir identificar a pessoa pelo contexto (art. 12 da LGPD
só trata como anonimizado o dado que não permite identificação "por meios técnicos razoáveis"); por isso a ferramenta
mantém o texto na máquina da empresa e exige o mínimo de conversas por item. Isto é uma **ferramenta**, não aconselhamento
jurídico. O que é recomendação e não exigência: a revisão humana da amostra e o apagamento do texto mascarado ao fim.

## Exemplo inventado

`exemplos/historico-ficticio/`: 54 conversas de uma loja fictícia de artigos esportivos, escritas à mão, com dado pessoal
falso de propósito (CPF, CNPJ, telefone em vários formatos, e-mail de `example.com`, cartão, pedido, endereço, nomes).
`conversas.jsonl` e `conversas-extra.csv` são a entrada; `saida/mascarado/` e `saida/banco-da-loja*.json` são o que o
código gera no mock (um teste refaz tudo e compara byte a byte).

O mock só casa palavras-chave daquela loja: prova o encanamento (prompt, verificação do trecho, contagem, formato), **não
mede o que um modelo real extrairia**. A pergunta da H22 (o banco da empresa resolve mais situações dela que o banco geral)
exige a rodada com modelo e um conjunto de situações da empresa, e continua em aberto.
