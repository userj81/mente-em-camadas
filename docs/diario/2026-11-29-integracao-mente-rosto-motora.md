# 2026-11-29 — Integração Unificada Mente ↔ Rosto 3D, Camada Motora Contínua e Músculos

> **Marco:** Merge limpo de `bancada/face-e-voz` (`278dc0e`) para o ramo principal (`main`, zero conflitos) e fechamento completo dos 5 passos da passagem de bastão (`para-antigravity-bancada-29nov.md`), mantendo intactos os 3 bloqueios da calibração de boca (sem contornar e sem downloads novos).

---

## 1. O Que Foi Construído e Integrado

| Peça | Arquivo | O que faz |
| :--- | :--- | :--- |
| **Músculos como camada do meio** | `bancada/face_e_voz/musculos.py` | Modela 18 músculos anatômicos (região, controlabilidade $\kappa_m$, inércia individual $\tau_{\text{sobe}}/\tau_{\text{desce}}$), arbitra via emocional × via voluntária músculo a músculo e traduz via tradutor plugável para o rig alvo (`arkit` 52 canais ou `aus`, pronto para `metahuman` sem tocar na matemática). |
| **Camada motora contínua (F13–F15)** | `bancada/face_e_voz/motora.py` | Área motora com estado persistente a 30 Hz: mantém a face viva em repouso (piscar, sacadas de olhar, micro-movimento), reage durante a escuta (`mensagem`, F15), exibe microexpressão pura no intervalo `racional.t - instinto.t`, assenta a máscara voluntária após `racional`, derruba a máscara em `rompante`, articula a boca/batidas em `fala` e segura o encerramento `fim` até o áudio terminar (evitando corte precoce da boca quando o pipeline emite `fim` 1 ms após `fala`). |
| **Ponte ao vivo Mente ↔ Rosto** | `bancada/face_e_voz/servidor.py`, `pagina/index.html`, `pagina/app.js` | `PonteCerebro` consome o SSE v0 da mente (`mente/eventos.py`), alimenta `CamadaMotora` a 30 Hz, sintetiza voz ao vivo no evento `fala` (respeitando cache e teto), transmite quadros vivos em `GET /api/fluxo` e encaminha mensagens de chat da própria página para `POST <mente_url>/conversar`. |
| **Gravador determinístico de vídeo** | `bancada/face_e_voz/gravar_video.py` | Grava `.mp4` (H.264 + AAC) quadro a quadro com WebGL real via Chrome local (CDP em biblioteca padrão, zero dependências externas) + `ffmpeg`, sincronizando o áudio exatamente em `tempos.fala`. |
| **Testes novos** | `test_musculos.py`, `test_motora.py`, `test_ponte_cerebro.py` | 9 testes novos (total na bancada: **68 passed**), incluindo teste ponta a ponta real subindo `mente/api.py` (SSE v0) + `bancada/face_e_voz/servidor.py` (`PonteCerebro` + `CamadaMotora`). |

---

## 2. Como Subir o Conjunto Ligado (Comandos e Portas)

Tudo escuta **exclusivamente em `127.0.0.1`** (porta `8765` evitada por conflito conhecido na máquina):

### Terminal 1 — Cérebro (API HTTP + SSE v0 na porta `8787`)
```bash
./rodar-gateway.sh -m mente.api --porta 8787 --eventos --eventos-arquivo saidas/eventos-vivo.jsonl
```
*(Alternativa CLI: `./rodar-gateway.sh -m mente.chat_vivo --versao v32-dalva-manaus --backend gateway --eventos-porta 8792`)*

### Terminal 2 — Rosto 3D + Camada Motora 30 Hz (porta `8791`)
```bash
python bancada/face_e_voz/servidor.py --porta 8791 \
  --eventos-url http://127.0.0.1:8787/eventos \
  --mente-url http://127.0.0.1:8787 \
  --versao v32-dalva-manaus
```
*(Para ligar também a voz ElevenLabs ao vivo, definir `MENTE_GATEWAY_URL`, `MENTE_GATEWAY_TOKEN_FILE`, `MENTE_VOZ_ID` e `MENTE_VOZ_TETO_CARACTERES` antes do comando.)*

Abrir **`http://127.0.0.1:8791`** no navegador: a página conecta automaticamente no stream 30 Hz (`GET /api/fluxo`), exibe `● cérebro conectado (SSE v0)` e permite digitar mensagens direto no painel **"Cérebro ao vivo"** para ver a Dalva escutar, micro-expressar, mascarar e falar em tempo real.

---

## 3. Vídeo Curto Gravado de Conversa Real com Som

- **Turno real executado (`v32-dalva-manaus` no gateway):**
  - Entrada: *"Oi Dalva! Meu pedido P-1003 atrasou de novo, tô pagando pedreiro parado na obra, que absurdo! O que aconteceu?"*
  - Resposta da Dalva: *"[suspira] Mana, foi o caminhão que quebrou dia 25/11. Nova previsão: 02/12. Posso confirmar pra você?"*
  - Tempos reais dos eventos v0: `mensagem` `0,00 s` → `instinto` `2,62 s` (microexpressão `0,66 s`) → `racional` `3,28 s` (máscara assentando `1,40 s`) → `fala` `4,69 s` (`8,0 s` de áudio ElevenLabs sincronizado).
- **Arquivo gerado (fora do Git):** `saidas/videos/rosto-conversa-real.mp4` (`1280×720`, 24 fps, H.264 + AAC, `10,9 s`, acabamento branco liso padrão).

---

## 4. O Que Segue Bloqueado (Calibração da Boca — Não Contornado)

Conforme `bancada/face_e_voz/divida-tecnica.md`, a calibração das tabelas `ALVOS`/`ALCANCE` de `fala.py` segue intocada aguardando 3 itens do dono do projeto:
1. Vídeo de ~1 minuto de uma pessoa lendo as 6 frases listadas em `divida-tecnica.md`.
2. Autorização para baixar o leitor de rosto local do MediaPipe (52 controles ARKit quadro a quadro).
3. Autorização para baixar o complemento gratuito Character DNA (MetaHuman no Blender), caso ainda falte controle após calibrar o rosto atual.

---

## 5. Gasto Desta Rodada
- **Mente (`v32-dalva-manaus`, 1 turno real):** US$ 0,0009 (total acumulado LLM ~US$ 4,38 de US$ 5,00; ~US$ 0,62 livres).
- **Voz (`ElevenLabs`, 91 caracteres novos, em cache para re-execuções):** US$ 0,0073 (total acumulado voz ~US$ 0,30 de US$ 2,00; ~US$ 1,70 livres).
- **Downloads novos da rede:** **0** (reutilizados os assets já autorizados localmente).
