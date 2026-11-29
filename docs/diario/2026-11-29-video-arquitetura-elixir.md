# 29/11/2026 · vídeo curto da arquitetura em Elixir

Pedido: uma animação de poucos segundos que explique o motor em Elixir, só a parte mental.

Feito: `video/arquitetura-elixir/`, 24 s em 1920×1080 com som, quadro a quadro em Three.js. Os números saem da Rede e do
Humor reais (`gravar.exs`), com duas mensagens de exemplo:

- 1ª mensagem: dos 2.076 conceitos, a Rede tocou 20, a inibição deixou 13, em 0,47 ms; o Humor segurou (urgência 0,35,
  controle 0,39).
- 2ª mensagem: tocou 15 (4 vieram da persistência do turno anterior), 14 seguiram ao Jev em 0,08 ms; rompante
  (0,64 − 0,32 = 0,32 > 0,25).

Achados ao montar:

1. O servidor que o Python chama usa só `Rede` e `Memoria`. `Neuronio` e `Humor` estão na árvore e têm teste, mas não
   entram no fluxo de cada mensagem. O vídeo mostra a arquitetura e o README diz isso.
2. A propagação por tema pega os 8 primeiros conceitos do grupo na ordem do arquivo, não os mais próximos da semente:
   "atraso na entrega" acendeu "ciúme" e "inveja". Hipótese para a frente principal: vizinhos por semelhança (vetor ou
   co-ocorrência) contra os 8 primeiros, medido na simulação.
