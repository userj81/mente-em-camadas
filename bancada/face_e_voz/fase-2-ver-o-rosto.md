# Fase 2: a mente vê o rosto de quem fala

29/11/2026 · bancada face e voz · ideia do idealizador, registrada para depois da fase 1 (rosto 3D e voz)

> Tirar foto a cada segundo da pessoa falando, da expressão dela, e fazer um processador dessa imagem que gere impulsos
> distintos para a IA. Com a nossa mesma lógica, a IA reage ao que está vendo no rosto da pessoa.

## Como se encaixa

É a fase 1 ao contrário, com a mesma tabela:

```
fase 1:  painel da mente → unidades de ação → blendshapes → rosto 3D da mente
fase 2:  câmera → blendshapes do rosto da pessoa → unidades de ação → impulsos → painel da mente
```

- **Leitura do rosto:** existem detectores abertos que rodam no navegador e devolvem, por quadro, os mesmos 52
  blendshapes que o rosto 3D usa (a conferir: MediaPipe Face Landmarker). A tabela de [`ponte_3d.py`](ponte_3d.py),
  invertida, devolve as unidades de ação.
- **Impulso, não diagnóstico:** o que entra na mente é "a testa da pessoa franziu 0,7", e o instinto pesa isso junto com o
  texto. O sistema não afirma "a pessoa está com raiva": a literatura mostra que a mesma face aparece em emoções
  diferentes (Barrett et al., 2019).
- **A mente passa a ter um segundo canal de entrada.** Hoje o instinto só lê a mensagem. Com a face, ele recebe o que a
  pessoa mostra enquanto fala e enquanto ouve, inclusive quando o texto diz outra coisa.

## Decisões de desenho

- **Ler a 30 quadros por segundo e entregar um resumo por segundo.** Uma foto por segundo perde a microexpressão, que dura
  menos de meio segundo. O detector roda local e sem custo na velocidade da câmera; a mente recebe, a cada segundo, o
  pico e a média de cada unidade de ação.
- **A imagem não sai do navegador e não é gravada.** Só os números das unidades de ação seguem para a mente.
- **Espelhamento:** pessoas reagem com a própria face à face do outro em 300 a 400 ms, sem decidir (Dimberg e Thunberg,
  1998). A face da mente pode fazer o mesmo, pelo caminho do instinto, antes de qualquer fala.

## Hipóteses

| F | Hipótese | Como medir |
| --- | --- | --- |
| F7 | Unidades de ação lidas do rosto, como entrada do instinto, mudam o painel na direção esperada | Vídeos com expressão conhecida; comparar o painel com e sem a face |
| F8 | O resumo por segundo (pico e média) preserva o que importa da leitura a 30 quadros | Mesmo vídeo: resumo × sequência completa |
| F9 | O espelhamento rápido da face da mente faz a conversa parecer mais atenta | Com e sem espelhamento; medida a definir |

## Dado pessoal

- Imagem do rosto é dado pessoal, e o dado biométrico é dado sensível (LGPD, art. 5º, II). O tratamento de dado sensível
  pede consentimento específico e destacado, salvo as exceções da lei (art. 11).
- O outro lado: uso por pessoa natural para fim exclusivamente particular e não econômico fica fora da lei (art. 4º, I).
  Testar com o próprio rosto, no próprio computador, cai aí.
- Para uso com terceiros: pedir a câmera com aviso claro do que é lido, processar no aparelho e não guardar imagem
  reduz o que há para proteger. Como cada operação resolve isso com os próprios usuários é decisão dela.
- Neste repositório público não entra imagem nem leitura de rosto de pessoa real.

## Depende de

A fase 1 pronta (rosto 3D recebendo quadros) e um campo novo de entrada no instinto, que é mudança no núcleo da mente e
por isso é combinada com a frente principal antes de ser feita.
