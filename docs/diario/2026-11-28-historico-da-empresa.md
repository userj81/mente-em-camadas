# 28/11/2026 · Ferramenta do histórico de uma empresa (H22)

Pronta e testada só com dados inventados ([como usar](../historico.md)).

- `python -m mente.historico importar` lê conversas (JSONL ou CSV) e **mascara dados pessoais antes de qualquer outra
  etapa**, por regra de código e sem rede. Grava um relatório com a contagem por tipo, um autoteste e uma segunda
  leitura que tem de achar zero resíduo; mensagem com resíduo sai inteira.
- `python -m mente.historico extrair` só aceita pasta já mascarada e manda ao modelo só o texto mascarado. O que o
  modelo cita é conferido contra a conversa; o que não existe é descartado. Item precisa aparecer em 3 conversas.
- Entrada e saída são recusadas dentro de um repositório git (exceto o exemplo).
- Exemplo: 54 conversas de uma loja fictícia, com dados pessoais falsos de propósito, viraram um banco de 19 itens e 85
  falas da casa.

**Limites:** a máscara de nome é por regra, e um nome raro e isolado pode passar; por isso sai uma amostra para revisão
humana. A qualidade da extração não foi medida com modelo real. Usar dados de uma empresa real depende da autorização
dela, que é a controladora dos dados.
