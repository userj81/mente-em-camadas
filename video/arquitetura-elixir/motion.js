// Motor de motion determinístico: cada quadro é função pura do tempo (window.seek(t)).
// Nada de transition, setTimeout ou requestAnimationFrame no render.
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, t) => a + (b - a) * t;

// Mola amortecida fechada, de 0 a 1. Sem quique perceptível com os valores padrão.
export function spring(t, k = 170, d = 26) {
  if (t <= 0) return 0;
  const w0 = Math.sqrt(k), z = d / (2 * w0);
  if (z < 1) {
    const wd = w0 * Math.sqrt(1 - z * z);
    return 1 - Math.exp(-z * w0 * t) * (Math.cos(wd * t) + (z * w0 / wd) * Math.sin(wd * t));
  }
  return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
}
export const easeInOut = (x) => { x = clamp(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };

// Entrada por mola e saída suave: devolve {o, y} para um elemento que entra em `ini` e sai em `fim`.
export function entraSai(t, ini, fim = Infinity, dist = 60, k = 160, d = 24) {
  const e = spring(t - ini, k, d);
  const s = fim === Infinity ? 0 : easeInOut((t - fim) / 0.35);
  return { o: clamp(e * 1.15) * (1 - s), y: (1 - e) * dist - s * dist * 0.6 };
}
export function aplica(el, { o = 1, x = 0, y = 0, s = 1, r = 0 } = {}) {
  el.style.opacity = o.toFixed(4);
  el.style.transform = `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) scale(${s.toFixed(4)}) rotate(${r.toFixed(3)}deg)`;
}

// Clipe de vídeo como sequência de quadros JPG (30 fps): mostra o quadro do instante tLocal.
// Determinístico: espera a imagem decodificar antes do print.
export async function quadro(img, pasta, tLocal, total, fps = 30) {
  const n = Math.min(total, Math.max(1, Math.floor(tLocal * fps) + 1));
  const src = `${pasta}/${String(n).padStart(4, "0")}.jpg`;
  if (img.dataset.src !== src) { img.dataset.src = src; img.src = src; await img.decode().catch(() => {}); }
}

// ---------- Do método Forja 3D (Ryan Farias, 18/11/2026), portado para seek(t) ----------
// Saída cúbica: o texto do Forja sobe de dentro de uma máscara com esta curva.
export const easeOut = (x) => { x = clamp(x); return 1 - Math.pow(1 - x, 3); };
const suave = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };

// Texto que sobe de dentro de uma janela e aparece; sai por fade. `el` tem overflow:hidden e um filho com o texto.
// dist = quanto do próprio tamanho o texto percorre (1 = sobe do fundo da janela). Devolve a opacidade.
export function mascara(el, t, ini, { dur = 0.6, sai = Infinity, durSai = 0.3, dist = 1 } = {}) {
  const e = easeOut((t - ini) / dur), s = sai === Infinity ? 0 : easeOut((t - sai) / durSai);
  const o = clamp(e) * (1 - s);
  el.style.visibility = o > 0.001 ? "visible" : "hidden";
  el.style.opacity = o.toFixed(4);
  (el.firstElementChild || el).style.transform = `translateY(${((1 - e) * 100 * dist).toFixed(2)}%)`;
  return o;
}

// Linha de chamada: ponto com anel que pulsa em A, linha que cresce de A até B e traço que segue de B para a direita
// (`sub` px, sublinha uma palavra). `g` é um <g> com circle.pt, circle.anel, line.ln e line.sub.
export function chamada(g, t, { a, b, ini, sai = Infinity, sub = 0, periodo = 1.5 }) {
  const v = clamp((t - ini) / 0.22) * (sai === Infinity ? 1 : 1 - clamp((t - sai) / 0.3));
  g.style.visibility = v > 0.001 ? "visible" : "hidden"; g.style.opacity = v.toFixed(4);
  if (v <= 0.001) return;
  const [pt, anel, ln, sb] = ["pt", "anel", "ln", "sub"].map((c) => g.querySelector("." + c));
  const pulso = ((((t - ini) % periodo) + periodo) % periodo) / periodo;
  for (const c of [pt, anel]) { c.setAttribute("cx", a[0]); c.setAttribute("cy", a[1]); }
  anel.setAttribute("r", (10 + 16 * pulso).toFixed(2)); anel.style.opacity = (0.6 * (1 - pulso)).toFixed(3);
  const p = easeOut((t - ini - 0.17) / 0.75);
  ln.setAttribute("x1", a[0]); ln.setAttribute("y1", a[1]);
  ln.setAttribute("x2", (a[0] + (b[0] - a[0]) * p).toFixed(2)); ln.setAttribute("y2", (a[1] + (b[1] - a[1]) * p).toFixed(2));
  if (sb) {
    const q = sub > 0 && p >= 1 ? easeOut((t - ini - 0.92) / 0.4) : 0;
    sb.setAttribute("x1", b[0]); sb.setAttribute("y1", b[1]);
    sb.setAttribute("x2", (b[0] + sub * q).toFixed(2)); sb.setAttribute("y2", b[1]); sb.style.opacity = q > 0 ? "1" : "0";
  }
}

// Transição em meio-tom: pontos quase pretos crescem até cobrir a tela e somem depois do corte.
// Limiar = 55% matriz de Bayer 8x8 + 45% varredura da esquerda para a direita. `p` = cobertura de 0 a 1.
const BAYER8 = (() => {
  let m = [[0]];
  while (m.length < 8) {
    const k = m.length;
    m = Array.from({ length: 2 * k }, (_, y) => Array.from({ length: 2 * k },
      (_, x) => 4 * m[y % k][x % k] + [[0, 2], [3, 1]][Math.floor(y / k)][Math.floor(x / k)]));
  }
  return m;
})();
export function meioTom(ctx, p, { celula = 48, cor = "rgb(8,7,7)", bayer = 0.55 } = {}) {
  const W = ctx.canvas.width, H = ctx.canvas.height;
  ctx.clearRect(0, 0, W, H);
  if (p <= 0) return;
  const cols = Math.floor(W / celula) + 1, rows = Math.floor(H / celula) + 1, R = celula * 0.78, q = suave(p);
  ctx.fillStyle = cor; ctx.beginPath();
  for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
    const lim = bayer * BAYER8[j % 8][i % 8] / 63 + (1 - bayer) * i / cols;
    const local = (q * 1.35 - lim) / 0.35;
    if (local <= 0) continue;
    const r = R * Math.min(1, local), cx = i * celula + celula / 2, cy = j * celula + celula / 2;
    ctx.moveTo(cx + r, cy); ctx.arc(cx, cy, r, 0, 2 * Math.PI);
  }
  ctx.fill();
}
// Cobertura do meio-tom: sobe `meia` s antes de cada corte, vale 1 no corte e desce `meia` s depois.
export function cobertura(t, cortes, meia = 0.375) {
  for (const c of cortes) if (Math.abs(t - c) <= meia) return 1 - Math.abs(t - c) / meia;
  return 0;
}

// Grão de filme determinístico: ruído cinza que muda a cada quadro (semente = número do quadro). Usar num canvas
// em meia resolução com mix-blend-mode: overlay e opacidade baixa; cinza 128 não altera a imagem.
export function grao(ctx, quadro, forca = 22) {
  const W = ctx.canvas.width, H = ctx.canvas.height, img = ctx.createImageData(W, H), d = img.data;
  let s = (Math.imul(quadro + 1, 2654435761) >>> 0) || 1;
  for (let i = 0; i < d.length; i += 4) {
    s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0;
    const v = 128 + (((s & 255) - 128) * forca) / 128;
    d[i] = d[i + 1] = d[i + 2] = v; d[i + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
}
