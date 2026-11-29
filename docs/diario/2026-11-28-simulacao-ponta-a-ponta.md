# 28/11/2026 · Simulação de ponta a ponta

Primeira medida de situação inteira: 13 cenários de atendimento, com um cliente simulado (um modelo seguindo uma ficha)
que reage ao que ouve, um mundo inventado (pedidos, preços datados, regras) e o sucesso conferido **por código no estado
final**. Persona Dalva, uma repetição. Sem voto e sem juiz de máquina.
[Rodada da base](../resultados/2026-11-28-simulacao-base.md) ·
[rodada do planejador](../resultados/2026-11-28-simulacao-planejador.md).

| Versão | Resolvidas | Turnos por conversa | "Um momento" sem voltar | Ação sem volta sem confirmação | Segundos por turno¹ | US$ por conversa |
| --- | --- | --- | --- | --- | --- | --- |
| v6m: mente em camadas, sem ações | **0 / 13** | 7,1 | 17 | 0 | 16,6 | 0,008 |
| Modelo único com ações (controle) | **13 / 13** | 3,9 | 6 | 0 | 2,3 | 0,0013 |
| v17: camadas + planejador (modelo) + falha de ferramenta | **12 / 13** | 2,8 | 0 | 0 | 12,8 | 0,0043 |
| v18: camadas + Jev em ciclo + falha de ferramenta | **13 / 13** | 2,7 | 0 | 0 | 11,1 | 0,0036 |

¹ Tempo de parede com 8 conversas em paralelo; inclui espera por limite do provedor.

## O que isso mostra

- **Sem ações, a mente não resolve nada.** A v6m passa a conversa dizendo "um minutinho, vou puxar aqui" e, numa delas,
  afirmou "a loja já estornou" sem ter feito nada. Era o defeito que o idealizador descreveu.
- **Com o planejador, resolve, e em menos turnos que o modelo único** (2,7 a 2,8 contra 3,9), sem nenhum "um momento"
  que não volta (0 contra 6).
- **O Jev em ciclo (v18) empatou com o modelo único em resolução e foi mais barato que o planejador por modelo.**
- **Custa caro em tempo:** 11 a 13 s por turno, contra 2,3 s do modelo único, e cerca de 3 vezes o custo.
- **Os cenários estão fáceis demais:** o modelo único fez 13/13. Para separar as versões, vêm cenários mais difíceis.

Com uma repetição e 13 cenários, a diferença entre 12 e 13 é ruído.

## Erros que a simulação pegou (e foram corrigidos)

1. O detector de mentira não contava "já mandei o estorno" nem "a loja já estornou".
2. Um "sim" a "posso mandar o estorno?" não valia quando a ação não tinha sido proposta no mesmo turno.
3. **Grave, de segurança:** na v17, a fala perguntou "pode ser?" sobre puxar o pedido no sistema, o cliente respondeu "tá
   bom, espero" e o **cancelamento sem volta foi executado**. A conferência independente da simulação acusou. Agora a
   confirmação só vale se a pergunta falou da ação, e "espero" ou "aguardo" não confirmam. O teste ficou no repositório.

A rodada da v17 completa foi feita depois da correção 3 e não teve nenhuma ação sem volta sem confirmação.
