# Prova da máscara

- autoteste da máscara (13 casos): passou
- conversas: 54 · mensagens gravadas: 297 · linhas inválidas na entrada: 0
- mensagens removidas por resíduo: 0
- resíduos depois da máscara (segunda leitura do arquivo gravado): 0
- nomes distintos aprendidos: 11 (os nomes em si não são gravados)
- sha256 do texto mascarado: `fbb4f7d39f9acfec164b0994905476c31416723e8b1fade2808497089ff1c56e`
- rede: nenhuma chamada; só regra de código

| máscara | quantas |
| --- | --- |
| email | 4 |
| cpf | 3 |
| cnpj | 1 |
| cartao | 2 |
| valor | 3 |
| pedido | 11 |
| rastreio | 1 |
| cep | 1 |
| telefone | 2 |
| endereco | 2 |
| nome | 60 |
| numero | 4 |

Limite: máscara por regra não garante 100% em nome próprio isolado: revisar a amostra.
