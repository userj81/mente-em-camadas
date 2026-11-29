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
- Testes: 21. `pytest bancada/face_e_voz`

## Estado

29/11/2026: estudo 1 e modelo de referência prontos. Nada calibrado ainda; os números são propostas.

Próximos passos, na ordem:

1. Passar os painéis das rodadas já gravadas pelo modelo e ver quais músculos acendem em cada situação (F1, sem custo).
2. Renderizar a face a partir das unidades de ação e medir com detector aberto (F2, F3, sem custo).
3. Voz: gerar, medir tom, volume e ritmo, e ajustar os pesos (F4, F6; depende de teto de gasto).
