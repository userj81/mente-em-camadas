# Bancada face e voz

Frente de estudo separada: a razão matemática entre o que a mente sente, o que a face mostra e como a voz sai.

## Regras de convivência

Duas frentes trabalham neste repositório ao mesmo tempo. Para não haver conflito:

| | Frente principal (validação da mente) | Esta bancada |
| --- | --- | --- |
| Ramo | `main` | `bancada/face-e-voz` |
| Pastas | `mente/`, `versoes/`, `testes/`, `docs/`, `elixir_mente/`, `conceitos/`, `personas/` | só `bancada/face_e_voz/` |
| Hipóteses | H1, H2, ... em `docs/hipoteses.md` | F1, F2, ... em [`estudo.md`](estudo.md) |

- A bancada **só cria arquivos dentro desta pasta**. Não edita nenhum arquivo de fora.
- A bancada **lê** o projeto (o painel do instinto, o controle), sem alterar.
- A bancada não publica no `main`. Quando um resultado estiver medido, a entrada no `main` é feita numa junção só,
  combinada com a frente principal.
- Para pegar o que a frente principal publicou: `git merge main` neste ramo. Como as pastas não se cruzam, não há
  conflito.

## O que há aqui

- [`estudo.md`](estudo.md): como os músculos da face e a voz respondem à emoção, e as quatro contas do modelo.
- [`expressao.py`](expressao.py): o modelo de referência, sem dependências.
- [`modelos-3d.md`](modelos-3d.md): rostos 3D prontos, o que escolher e a ordem de trabalho.
- [`ponte_3d.py`](ponte_3d.py): unidades de ação para os 52 blendshapes do ARKit e a linha do tempo de um turno.
- [`fase-2-ver-o-rosto.md`](fase-2-ver-o-rosto.md): fase 2, a mente lê o rosto de quem fala pela câmera (registrada, não iniciada).
- [`voz-do-mac.md`](voz-do-mac.md): o que a voz do sistema obedece, medido, e o laço pedido × medido.
- [`voz_mac.py`](voz_mac.py): prosódia calculada para comandos da voz do sistema.
- [`voz-eleven.md`](voz-eleven.md): o que o ElevenLabs obedece, medido, e a comparação com a voz do sistema.
- [`voz_eleven.py`](voz_eleven.py): o cálculo escolhe o degrau da etiqueta de emoção; só monta o pedido, não chama a rede.
- [`boca.py`](boca.py): tempo de cada letra para formas de boca.
- [`servidor.py`](servidor.py) e [`pagina/`](pagina/): o rosto 3D no navegador. `sh pagina/baixar.sh` uma vez, depois `python servidor.py` e abrir http://127.0.0.1:8791
- [`contrato-de-eventos.md`](contrato-de-eventos.md): proposta do formato que a mente publica a cada turno.
- [`falar.py`](falar.py): voz gerada na hora, com teto de caracteres e sem cobrar frase repetida. Desligada por padrão; liga com as variáveis do backend `gateway` do projeto mais `MENTE_VOZ_ID` e `MENTE_VOZ_TETO_CARACTERES`.
- [`vida.py`](vida.py) e [`vida.md`](vida.md): sete camadas que tiram a face da pose fixa (assimetria, olhar, piscar, cabeça e sobrancelha seguindo a fala). Hipóteses F10 a F12.
- [`camada-motora.md`](camada-motora.md): proposta de uma área dedicada à expressão, com três vias de entrada (emocional, voluntária, articulação) e estado próprio. Hipóteses F13 a F15.
- [`modelo/montar_cabeca.py`](modelo/montar_cabeca.py): monta no Blender, com o MakeHuman, a cabeça com pele, olhos e cabelo que a página usa.
- [`fala.py`](fala.py): a boca movida pelo som do português (não pela letra), com coarticulação e fechamento obrigatório dos lábios em p, b, m e do lábio nos dentes em f, v.
- [`divida-tecnica.md`](divida-tecnica.md): o que ficou para a fase 2 e como resolver cada item.
- Testes: 59. `pytest bancada/face_e_voz`

## Estado

29/11/2026 · **foco: fase 1.** A fase 2 está só documentada.

Fase 1, rosto 3D e voz em tempo real:

- Feito: estudo, modelo de expressão, ponte para os 52 blendshapes, voz do sistema com tom, ritmo, melodia e volume; ElevenLabs por etiquetas em degraus.
- Feito também: página com o rosto 3D, 9 estados de teste, boca movendo com o áudio gravado.
- Feito também: controles de sentimento na página e fala ao vivo (frase digitada, voz gerada na hora).
- Falta: ligação com o cérebro a cada mensagem (depende do contrato de eventos); mapa de sons do português para a boca; fala lenta.
- Nada calibrado na face ainda; na voz, o laço pedido × medido está em `voz-do-mac.md`.

Fase 2, a mente lê o rosto de quem fala: registrada em `fase-2-ver-o-rosto.md`, começa depois da fase 1.
