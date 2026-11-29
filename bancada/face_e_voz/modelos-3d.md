# Rosto 3D em tempo real: o que existe pronto e o que escolher

29/11/2026 · bancada face e voz · levantamento 1

Licenças e disponibilidade abaixo ainda precisam ser conferidas na página de cada projeto antes de baixar qualquer
arquivo. O que a busca não confirmou está marcado.

## A conclusão primeiro

- **Rosto com músculo simulado de verdade, pronto e em tempo real, não achei.** Simulação anatômica (músculo, gordura e
  pele deformando por física) existe em pesquisa e em estúdio de cinema, e não roda em tempo real num arquivo aberto.
- **O que existe pronto resolve o que queremos:** rostos com **blendshapes**, deformações prontas que se misturam de 0 a
  1. O padrão mais usado tem 52, com os nomes do ARKit, e cada um corresponde de perto a uma unidade de ação do FACS, ou
  seja, a um músculo. A saída do nosso modelo vira comando de rosto por uma tabela ([`ponte_3d.py`](ponte_3d.py)).
- **Escolha:** rosto com os 52 blendshapes do ARKit, renderizado no navegador com three.js, recebendo os quadros do
  cérebro em tempo real. Como a ponte fala o padrão, trocar de rosto depois não muda o cálculo.

## Opções

| Opção | O que é | A favor | Contra |
| --- | --- | --- | --- |
| **Cabeça de exemplo do three.js** (`facecap.glb`) | Cabeça com os 52 blendshapes, usada no exemplo oficial de face do three.js | Um arquivo, roda no navegador, serve para provar a ponte em um dia | Só a cabeça; licença do arquivo não confirmada na busca |
| **ICT-FaceKit** (USC) | Modelo de face de laboratório, com expressões baseadas em FACS | O mais próximo de "FACS de verdade"; usado como base pela NVIDIA | Licença do repositório não confirmada; a versão de alta resolução é vendida para uso comercial; precisa de conversão para o navegador |
| **TalkingHead** (met4citizen) | Classe pronta de avatar falante em three.js, com sincronia labial | Já traz fala, expressões e piscar; descrita como MIT em tabela de terceiros | Sincronia labial pronta para inglês, finlandês, lituano e alemão; português teria de ser escrito; usa avatares de um serviço cuja situação atual não conferi |
| **MetaHuman** (Epic) | O rosto mais realista disponível, com rig de face completo | Qualidade de cinema; a Epic diz que pode ser usado em qualquer motor; grátis abaixo de US$ 1 milhão de receita | Pesado; pede o Unreal para criar; caminho para o navegador não confirmado |
| **FLAME** (Max Planck) | Modelo estatístico de cabeça usado em pesquisa | Padrão acadêmico | Licença de pesquisa, com cadastro; não vem com blendshapes de FACS prontos |
| **Atlas anatômico em 3D** (Z-Anatomy) | Os músculos da face como malhas, no Blender | Mostra a anatomia real | É atlas: os músculos não movem a pele |

## Como fica a ligação

```
mensagem → instinto (painel) ─┐
                              ├→ expressao.py → ponte_3d.py → quadros (30 por segundo) → rosto no navegador
          racional (controle) ┘                             └→ prosódia (tom, volume, ritmo) → voz
```

Cada quadro é um JSON pequeno: nome do blendshape e valor de 0 a 1, mais a inclinação da cabeça. A linha do tempo de um
turno já sai com a microexpressão (a face sentida aparece quando o instinto chega) e com a máscara (assenta quando o
racional chega).

## Voz

- **Sem custo, para começar:** a voz do próprio sistema pelo navegador, que aceita tom, ritmo e volume por fala. O
  resultado é robótico, mas prova que a razão de entonação chega ao som.
- **Com qualidade:** motor de voz pago, que devolve o tempo de cada letra; desse tempo sai o movimento da boca. Depende de
  teto de gasto.
- **Boca:** falta um mapa de sons do português para formas de boca. Nenhuma das opções acima traz isso pronto.

## Ordem de trabalho

1. Página com a cabeça de exemplo recebendo os quadros de `ponte_3d.py`, com painel de teste (depende de baixar o
   three.js e o arquivo da cabeça).
2. Ligar ao cérebro: a cada mensagem, o painel real alimenta o rosto.
3. Voz do sistema com a prosódia calculada; boca movendo pelo texto.
4. Trocar por um rosto melhor e por voz paga, se os passos anteriores se provarem.

## Fontes

- [ICT Face Model, USC Vision and Graphics Lab](https://vgl.ict.usc.edu/Data/ICTFaceModel)
- [NVIDIA Maxine, versões do modelo de face](https://docs.nvidia.com/maxine/ar/latest/Appendix/C3DMMVersions.html)
- [Licença do MetaHuman](https://www.metahuman.com/license)
- [TalkingHead, README](https://unpkg.com/@met4citizen/talkinghead@1.7.0/README.md)
- [Comparação de soluções de sincronia labial](https://osmurshed.github.io/lip-sync-test/lipsync_solutions_comparison.html)
- [FLAME](https://flame.is.tue.mpg.de/)

## Cabeça em uso desde 29/11/2026: gerada no Blender com o MakeHuman

O boneco de exemplo foi julgado robotizado pelo idealizador. A página passou a carregar uma cabeça com pele, olhos,
dentes, língua, cílios, sobrancelhas e cabelo, montada por [`modelo/montar_cabeca.py`](modelo/montar_cabeca.py).

- **Ferramentas:** Blender com o complemento MPFB (GPL-3.0) e três pacotes do MakeHuman: `makehuman_system_assets`,
  `skins01` e `faceunits01`. O site do MakeHuman declara os três como CC0.
- **Canais:** os mesmos 52 do padrão ARKit, com os mesmos nomes que `ponte_3d.py` já gera. O MPFB repassa cada canal
  às peças que precisam acompanhar (o cílio fecha com a pálpebra, o dente de baixo desce com a mandíbula).
- **Arquivo:** `pagina/vendor/cabeca.glb`, cerca de 13 MB, fora do repositório. Para gerar:
  `blender --background --python modelo/montar_cabeca.py -- pagina/vendor/cabeca.glb [pele] [cabelo] [olhos]`.
- **Sem o arquivo**, a página cai no boneco de exemplo. `?modelo=boneco` força o boneco, para comparar.
- **Limites vistos:** não há rugas de expressão nem pele que desliza; a linha do cabelo é recortada; a malha tem
  cerca de 4,5 mil vértices na cabeça. Continua abaixo de um MetaHuman, que fica para quando houver máquina.
