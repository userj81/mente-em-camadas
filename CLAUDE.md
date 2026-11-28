# Regras do projeto Mente em Camadas

## Desenvolvimento em público
- O projeto é 100% público. Tudo que ficar pronto (código, estudo, resultado de rodada, entrada do diário) é commitado
  **e publicado** (`git push`) na hora, sem esperar pedido.
- Cada etapa concluída ganha uma entrada datada em `docs/diario/`.

## O que nunca entra no repositório
- Chaves, tokens, senhas e qualquer arquivo `.env`.
- Caminhos da máquina local, nomes de serviços ou gateways privados, endereços de servidores.
- Informação de outros projetos pessoais ou de clientes.
- Dados pessoais (e-mail, telefone, nome de terceiros).
- Antes de cada push: `gitleaks` limpo e a trava local `pre-push` passando. Push bloqueado não é contornado.

## Ciência como referência
- A literatura é ponto de partida, não regra. Uma escolha sem base científica vira **hipótese do projeto**, com
  experimento, métrica e critério de confirmação definidos antes de rodar. Resultado medido aqui prevalece.

## Decisão por teste, não por opinião
- O conceito está dado. Quando houver duas formas de fazer, **não se pergunta qual preferir**: constroem-se as duas
  (A e B), roda-se a mesma bateria de frases nas duas e escolhe-se a que medir melhor. A escolha e os números vão para
  o diário.
- Continua dependendo do dono do projeto só o que não é teste: gasto acima do teto combinado, chaves e senhas, e
  apagar algo sem volta.
