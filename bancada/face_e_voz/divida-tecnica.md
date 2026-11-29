# Dívida técnica da bancada face e voz

Registrada em 29/11/2026, quando o idealizador encerrou a fase 1 e deixou o restante para a fase 2.

## A boca ainda não convence

- **Sintoma:** o movimento da boca não combina com a fala; parece pouco muscular.
- **Causa provável 1:** as posições de cada som e os tempos em [`fala.py`](fala.py) são propostas, nunca medidas.
- **Causa provável 2:** o rosto tem cerca de 20 controles de boca, para uma região com mais de uma dezena de músculos
  por lado, além de mandíbula e língua.
- **Como pagar:**
  1. Gravar um minuto de vídeo de uma pessoa lendo seis frases (lista abaixo).
  2. Ler o vídeo com um leitor de rosto local que devolve os mesmos 52 controles, quadro a quadro.
  3. Trocar as posições propostas pelas medidas e comparar boca calculada com boca real até o erro cair.
  4. Se ainda faltar movimento, testar um rosto com mais controles (MetaHuman dentro do Blender, complemento gratuito).
- **Frases:** "Papai comprou um bom pão para a mamãe." · "A fila da farmácia virou a avenida." · "Tudo bem, eu resolvo
  isso para você agora." · "O chuveiro da Júlia chia de manhã cedo." · "Você viu o que aconteceu ontem à noite?" ·
  "Olha, eu entendo, mas não foi isso que a gente combinou."

## Outras pendências

- **Camada motora contínua** ([`camada-motora.md`](camada-motora.md)): a face ainda é calculada por turno; não reage
  enquanto ouve.
- **Músculos como camada do meio:** a matemática calcula unidades de ação, não a ativação de cada músculo.
- **Movimento não revisado:** a conferência foi por quadro parado. Falta gravar o rosto falando, com som, para revisão.
- **Ligação com o cérebro:** depende do fluxo de eventos ([`contrato-de-eventos.md`](contrato-de-eventos.md)).
- **Regras de leitura simplificadas:** a letra "x" e nomes estrangeiros podem sair com o som errado.
- **Fala lenta na voz:** o melhor resultado foi ritmo × 0,87, longe do que o modelo pede para tristeza.
- **Hipóteses F1 a F15 sem medição com gente assistindo.**
- **Fase 2** ([`fase-2-ver-o-rosto.md`](fase-2-ver-o-rosto.md)): ler o rosto de quem fala.
