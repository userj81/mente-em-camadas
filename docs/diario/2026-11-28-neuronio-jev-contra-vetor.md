# 28/11/2026 · Quem acende os conceitos: vetor ou neurônio do Jev

Um teste com uma conversa real mostrou "nojo" aceso em 8 de 15 turnos. Antes da bateria, as duas formas foram
comparadas nos mesmos textos.

**Por vetor** (vizinhança de embeddings, 106 mensagens): sempre 4 abas, mesmo para um "oi"; "nojo" em 21% das mensagens.
Tirar a média dos vetores baixou para 15% e não resolveu.

**Por neurônio** (uma pergunta ao Jev para cada um dos 500 conceitos, 40 mensagens): 0,67 s por mensagem, US$ 0,00054
cada.

| Mensagem | Vetor | Neurônios do Jev |
| --- | --- | --- |
| Meu pai faleceu na quarta-feira. Ainda não caiu a ficha. | raiva, morte, ciúme, falecimento | morte, luto, falecimento, pai |
| Hoje faz um ano. Ainda me pego botando um prato a mais na mesa. | tapa, nojo, bater a porta, bronca | perda, ausência, passado, luto |
| Que horas a farmácia costuma fechar no sábado? | festa, tapa, formatura, bloqueio | expediente, atendimento, término, saúde |
| Nunca contei isso pra ninguém: eu leio muito mal e finjo no trabalho… | nojo, morte, noivado, enjoo | segredo, trabalho, insegurança, emprego |

Os neurônios também acendem **mais conceitos quando a fala é carregada** (34 a 46 no luto) do que num pedido simples (4 a
9).

**Limite desta comparação:** a qualidade foi julgada por leitura, sem voto às cegas nem gabarito. O que ela decide é qual
forma segue para o teste de fala: entra a **v8** (v6 com os conceitos por neurônio). A v6 por vetor não vai a voto, e a
v7 (aprendizado) será refeita sobre os neurônios.

Isso contraria a previsão registrada na H5, tirada da documentação do Jev, de que mapear associações por perguntas ia
mal.
