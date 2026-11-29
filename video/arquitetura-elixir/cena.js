// Animação: o motor da Mente em Camadas em Elixir/OTP.
// Cada quadro é função pura do tempo (window.seek(t)). Os números vêm de dados/cena.json,
// gravado rodando a Rede e o Humor reais do elixir_mente (gravar.exs → preparar.py).
import * as THREE from "three";
import { clamp, lerp, easeInOut, easeOut, spring } from "./motion.js";

const W = 1920, H = 1080;
const DUR = 24.0;
const dados = await (await fetch("./dados/cena.json")).json();
const [T1, T2] = dados.turnos;

// ---------------------------------------------------------------- tempos
const T = {
  arvore: 0.4, tituloSai: 2.8,
  rede: 3.4, msg1: 4.0, sem: 4.9, viz: 5.3, inib: 6.1,
  voo: 7.4, nasce: 8.3, tick0: 8.6, tick: 0.25,
  humor: 12.0, h1: 12.5, h2: 13.7,
  queda: 16.3, reergue: 17.3,
  final: 19.6, jev: 20.2, mem: 21.6, fimTexto: 21.2,
};
const LEGENDAS = [
  [3.5, 7.4, "A mensagem acende só os vizinhos dela"],
  [7.8, 11.7, "Conceito quente vira processo e esfria sozinho"],
  [12.1, 15.9, "O Humor acumula: na segunda, a urgência vence"],
  [16.0, 19.6, "Se um processo cai, o supervisor reergue só ele"],
];

// ---------------------------------------------------------------- base
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(W, H);
renderer.setClearColor(0x04060b);
document.body.prepend(renderer.domElement);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(40, W / H, 0.1, 200);

let semente = 7;
const rnd = () => { semente |= 0; semente = (semente + 0x6d2b79f5) | 0; let x = Math.imul(semente ^ (semente >>> 15), 1 | semente);
  x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x; return ((x ^ (x >>> 14)) >>> 0) / 4294967296; };
const gauss = () => { let u = rnd() || 1e-9, v = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };

function texturaBrilho() {
  const c = document.createElement("canvas"); c.width = c.height = 128;
  const g = c.getContext("2d"), r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.25, "rgba(255,255,255,.45)"); r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r; g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}
const BRILHO = texturaBrilho();
const COR_GRUPO = { raiva: "#ff5a4f", tristeza: "#5b8cff", afeto: "#ff7ac8", curiosidade: "#ffc04d",
                    vergonha: "#b07dff", provocacao: "#4dffc3", neutro: "#6f7d96" };

// ---------------------------------------------------------------- nós da árvore
const camada = document.getElementById("camada");
function no(nome, sub, pos, cor, raio = 0.5) {
  const g = new THREE.Group(); g.position.copy(pos);
  const bola = new THREE.Mesh(new THREE.SphereGeometry(raio, 40, 24), new THREE.MeshBasicMaterial({ color: cor, transparent: true }));
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: BRILHO, color: cor, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
  halo.scale.setScalar(raio * 6);
  g.add(halo, bola); scene.add(g);
  const el = document.createElement("div"); el.className = "rot"; el.innerHTML = `<b>${nome}</b><i>${sub}</i>`; camada.appendChild(el);
  return { g, bola, halo, el, raio, cor: new THREE.Color(cor), pos: pos.clone() };
}
const P = (x, y, z = 0) => new THREE.Vector3(x, y, z);
const SUP = no("Supervisor", "um por um", P(0, 5.2), "#e9eef7", 0.62);
const filhos = {
  REG: no("Registro", "endereço dos neurônios", P(-8, 1.8), "#8fa3c7"),
  DYN: no("Neurônios", "supervisor dinâmico", P(-4, 1.8), "#ffb14d"),
  HUM: no("Humor", "processo de estado", P(0, 1.8), "#58a6ff"),
  MEM: no("Memória", "episódios em disco", P(4, 1.8), "#7ee0a1"),
  REDE: no("Rede", "2.076 conceitos em ETS", P(8, 1.8), "#c58bff"),
};
const JEV = no("Jev", "modelo · 1 chamada por turno", P(0, -7.6), "#ffd9c2", 0.7);
const ordem = ["REG", "DYN", "HUM", "MEM", "REDE"];

function linha(cor, op = 0.5) {
  const geo = new THREE.BufferGeometry().setFromPoints([P(0, 0), P(0, 0)]);
  const l = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: cor, transparent: true, opacity: op }));
  scene.add(l); return l;
}
function poeLinha(l, a, b, prog = 1, op = null) {
  const p = l.geometry.attributes.position;
  p.setXYZ(0, a.x, a.y, a.z); const c = a.clone().lerp(b, clamp(prog)); p.setXYZ(1, c.x, c.y, c.z); p.needsUpdate = true;
  if (op !== null) l.material.opacity = op; l.visible = prog > 0.001 && l.material.opacity > 0.001;
}
const arestas = Object.fromEntries(ordem.map(k => [k, linha("#3a4760", 0.9)]));

// ---------------------------------------------------------------- nuvem da Rede (2.076 pontos)
const CR = P(8, -3.6);
const N = dados.ids.length;
const grupos = [...new Set(dados.grupos)];
const dirGrupo = {};
grupos.forEach((g, i) => { const y = 1 - (i + 0.5) / grupos.length * 2, r = Math.sqrt(1 - y * y), th = i * 2.399963;
  dirGrupo[g] = P(Math.cos(th) * r, y, Math.sin(th) * r); });
const conta = {}; dados.grupos.forEach(g => conta[g] = (conta[g] || 0) + 1);
const pos = new Float32Array(N * 3), cor = new Float32Array(N * 3), alfa = new Float32Array(N), tam = new Float32Array(N);
const base = [];
for (let i = 0; i < N; i++) {
  const g = dados.grupos[i], d = dirGrupo[g], esp = 0.28 + 0.5 * Math.sqrt(conta[g] / N);
  const v = d.clone().multiplyScalar(1.55).add(P(gauss() * esp, gauss() * esp, gauss() * esp)).add(CR);
  base.push(v); pos.set([v.x, v.y, v.z], i * 3);
  const c = new THREE.Color(COR_GRUPO[g] || "#6f7d96"); cor.set([c.r, c.g, c.b], i * 3);
}
const geoNuvem = new THREE.BufferGeometry();
geoNuvem.setAttribute("position", new THREE.BufferAttribute(pos, 3));
geoNuvem.setAttribute("cor", new THREE.BufferAttribute(cor, 3));
geoNuvem.setAttribute("alfa", new THREE.BufferAttribute(alfa, 1));
geoNuvem.setAttribute("tam", new THREE.BufferAttribute(tam, 1));
const nuvem = new THREE.Points(geoNuvem, new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  vertexShader: `attribute vec3 cor; attribute float alfa; attribute float tam; varying vec3 vc; varying float va;
    void main(){ vc = cor; va = alfa; vec4 mv = modelViewMatrix * vec4(position, 1.0); gl_PointSize = tam * (420.0 / -mv.z); gl_Position = projectionMatrix * mv; }`,
  fragmentShader: `varying vec3 vc; varying float va;
    void main(){ float d = length(gl_PointCoord - 0.5); float a = smoothstep(0.5, 0.0, d); a = pow(a, 1.5); gl_FragColor = vec4(vc * a * va, a * va); }`,
}));
scene.add(nuvem);
const idx = Object.fromEntries(dados.ids.map((p, i) => [p, i]));
let ANG = 0;
const posR = (i) => { const b = base[i], dx = b.x - CR.x, dz = b.z - CR.z, c = Math.cos(ANG), s = Math.sin(ANG);
  return P(CR.x + dx * c - dz * s, b.y, CR.z + dx * s + dz * c); };

// linhas de propagação semente → vizinho (turno 1)
const propag = T1.tocados.filter(x => x.de && x.de !== "turno anterior").map(x => ({ ...x, l: linha(COR_GRUPO[dados.grupos[idx[x.id]]], 0.7) }));
// rótulos dos conceitos
function rotConc(txt, corTxt) { const el = document.createElement("div"); el.className = "conc"; el.textContent = txt; el.style.color = corTxt; camada.appendChild(el); return el; }
const rotSem = T1.sementes.map(s => ({ id: s, el: rotConc(s, "#ffd9c2") }));
const inibidos = T1.tocados.filter(x => !x.passa);
const rotInib = inibidos.slice(0, 3).map(x => ({ id: x.id, el: rotConc(x.id, "#8f9bb3") }));

// ---------------------------------------------------------------- neurônios-processo (turno 1)
const CN = P(-4, -2.9);
const vivos = T1.candidatos.map((c, i) => {
  const ang = i / T1.candidatos.length * Math.PI * 2 + 0.3, rr = 1.7 + (i % 2) * 0.75;
  const alvo = CN.clone().add(P(Math.cos(ang) * rr * 1.25, Math.sin(ang) * rr * 0.7, 0));
  const m = new THREE.Mesh(new THREE.SphereGeometry(0.22, 24, 16), new THREE.MeshBasicMaterial({ color: COR_GRUPO[c.grupo], transparent: true }));
  const h = new THREE.Sprite(new THREE.SpriteMaterial({ map: BRILHO, color: COR_GRUPO[c.grupo], transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
  const anel = new THREE.Mesh(new THREE.RingGeometry(0.3, 0.36, 48), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, side: THREE.DoubleSide }));
  scene.add(m, h, anel);
  const ld = linha("#ffb14d", 0.25), lr = linha("#8fa3c7", 0.12);
  // ticks até cair abaixo de 0,05 (neuronio.ex: ativação × 0,75 a cada tick, encerra abaixo do mínimo)
  let a = c.ativacao, n = 0; while (a >= 0.05) { a *= 0.75; n++; }
  const el = [0, 1, 3, 11].includes(i) ? rotConc(c.id, "#ffe3c4") : null;
  return { c, alvo, m, h, anel, ld, lr, ticks: n, el, origem: idx[c.id] };
});
const VOAM = new THREE.Group(); scene.add(VOAM);
function faisca(corH, s = 0.8) { const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: BRILHO, color: corH, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false })); sp.scale.setScalar(s); VOAM.add(sp); return sp; }
const voo1 = vivos.map(v => faisca(COR_GRUPO[v.c.grupo]));
const voo2 = T2.candidatos.map(c => faisca(COR_GRUPO[c.grupo], 0.9));
const msgF = faisca("#ffd9c2", 1.4), msgF2 = faisca("#ffd9c2", 1.4), epis = faisca("#7ee0a1", 1.2), aviso = faisca("#ffffff", 1.2);

// onda do rompante e cacos da queda
const onda = new THREE.Mesh(new THREE.RingGeometry(0.9, 1.0, 64), new THREE.MeshBasicMaterial({ color: "#ff5a4f", transparent: true, side: THREE.DoubleSide }));
scene.add(onda);
const cacos = Array.from({ length: 9 }, (_, i) => { const m = new THREE.Mesh(new THREE.TetrahedronGeometry(0.16), new THREE.MeshBasicMaterial({ color: "#ff5a4f", transparent: true }));
  scene.add(m); const a = i / 9 * Math.PI * 2; return { m, d: P(Math.cos(a), Math.sin(a) * 0.8 + 0.3, Math.sin(a * 3) * 0.4) }; });

// ---------------------------------------------------------------- câmera
const CAM = [
  [0.0, P(0, 3.6, 27), P(0, 3.4)], [2.9, P(0, 3.4, 24.5), P(0, 3.2)],
  [3.7, P(8.6, -2.6, 10.5), P(8, -3.6)], [7.3, P(8.9, -2.9, 9.4), P(8, -3.6)],
  [8.2, P(-4, -0.6, 15.5), P(-4, -1.2)], [11.6, P(-4.2, -0.8, 14.6), P(-4, -1.2)],
  [12.4, P(0, 0.2, 16), P(0, -0.6)], [15.8, P(0, 0.1, 15.2), P(0, -0.6)],
  [16.5, P(0, 2.2, 22), P(0, 2.4)], [19.5, P(0, 2.2, 21.2), P(0, 2.4)],
  [20.6, P(0, -2.2, 32), P(0, -2.6)], [DUR, P(0, -2.2, 33.5), P(0, -2.6)],
];
function poeCamera(t) {
  let i = 0; while (i < CAM.length - 2 && t > CAM[i + 1][0]) i++;
  const [ta, pa, aa] = CAM[i], [tb, pb, ab] = CAM[i + 1];
  const k = easeInOut((t - ta) / (tb - ta));
  camera.position.copy(pa).lerp(pb, k); camera.lookAt(aa.clone().lerp(ab, k));
  camera.updateMatrixWorld();
}

// ---------------------------------------------------------------- texto
const $ = id => document.getElementById(id);
const fmt = x => x.toFixed(2).replace(".", ",");
function projeta(el, v, dy = 0, op = 1) {
  const p = v.clone().project(camera);
  const vis = op > 0.01 && p.z < 1 && Math.abs(p.x) < 1.15 && Math.abs(p.y) < 1.15;
  el.style.display = vis ? "block" : "none"; if (!vis) return;
  el.style.left = ((p.x + 1) / 2 * W).toFixed(1) + "px"; el.style.top = ((1 - p.y) / 2 * H + dy).toFixed(1) + "px";
  el.style.opacity = op.toFixed(3);
}
const janela = (t, a, b, f = 0.35) => clamp((t - a) / f) * (1 - clamp((t - b + f) / f));
function digita(el, txt, t, ini, cps = 34, fim = Infinity) {
  const n = Math.floor(clamp((t - ini) * cps, 0, txt.length));
  const o = janela(t, ini - 0.2, fim);
  el.style.opacity = o.toFixed(3);
  el.innerHTML = o > 0 ? `“${txt.slice(0, n)}${n >= txt.length ? "”" : ""}<span class="cursor" style="opacity:${n < txt.length ? 1 : 0}"></span>` : "";
}

// ---------------------------------------------------------------- quadro
const tmp = new THREE.Vector3();
function arco(a, b, k, alt = 2.2) { const m = a.clone().lerp(b, 0.5); m.y += alt; const u = 1 - k;
  return a.clone().multiplyScalar(u * u).add(m.multiplyScalar(2 * u * k)).add(b.clone().multiplyScalar(k * k)); }

function quadro(t) {
  poeCamera(t);

  // título de abertura
  const ot = janela(t, 0.2, T.tituloSai, 0.5);
  $("titulo").style.opacity = ot.toFixed(3); $("titulo").style.transform = `translateY(${((1 - easeOut((t - 0.2) / 0.8)) * 20).toFixed(1)}px)`;

  // árvore: supervisor primeiro, filhos caem em sequência
  const sS = spring(t - T.arvore);
  SUP.g.scale.setScalar(Math.max(0.001, sS)); projeta(SUP.el, SUP.pos.clone().add(P(0, 0.95)), -70, clamp(sS));
  ordem.forEach((k, i) => {
    const f = filhos[k], ini = T.arvore + 0.45 + i * 0.22, s = spring(t - ini);
    let esc = Math.max(0.001, s), corB = f.cor, opB = 1;
    if (k === "HUM") {
      // rompante: vermelho e pulso; queda: some; reergue: mola de novo
      const rom = clamp((t - (T.h2 + 0.8)) / 0.2) * (1 - clamp((t - T.queda + 0.9) / 0.6));
      corB = f.cor.clone().lerp(new THREE.Color("#ff5a4f"), Math.max(rom, clamp((t - T.queda + 0.35) / 0.3)));
      if (t >= T.queda && t < T.reergue) esc = 0.001;
      if (t >= T.reergue) esc = Math.max(0.001, spring(t - T.reergue, 120, 14));
      if (t >= T.reergue) corB = f.cor;
    }
    f.bola.material.color.copy(corB); f.halo.material.color.copy(corB);
    f.g.scale.setScalar(esc);
    f.g.position.copy(f.pos).add(P(0, (1 - clamp(s)) * 1.5, 0));
    poeLinha(arestas[k], SUP.pos, f.g.position, easeOut((t - ini + 0.25) / 0.5), 0.9);
    let rotTxt = null;
    if (k === "HUM") rotTxt = t >= T.reergue && t < T.final ? `<b>Humor</b><i>reiniciado do repouso</i>` : `<b>Humor</b><i>processo de estado</i>`;
    if (rotTxt && f.el.dataset.t !== rotTxt) { f.el.innerHTML = rotTxt; f.el.dataset.t = rotTxt; }
    const sub = f.el.querySelector("i"); if (sub) sub.style.opacity = (1 - clamp((t - T.final) / 0.4)).toFixed(3);
    projeta(f.el, f.g.position.clone().add(P(0, -0.75)), 0, clamp(s) * (t >= T.queda && t < T.reergue && k === "HUM" ? 0 : 1));
  });

  // aviso do supervisor descendo até o Humor (queda → reinício)
  const ka = (t - (T.queda + 0.25)) / 0.7;
  aviso.visible = ka > 0 && ka < 1; if (aviso.visible) aviso.position.copy(SUP.pos).lerp(filhos.HUM.pos, easeInOut(ka));
  cacos.forEach(c => { const k = (t - T.queda) / 0.9; c.m.visible = k > 0 && k < 1;
    if (c.m.visible) { c.m.position.copy(filhos.HUM.pos).add(c.d.clone().multiplyScalar(easeOut(k) * 2.2)); c.m.material.opacity = 1 - k; c.m.rotation.set(k * 6, k * 4, 0); } });

  // Jev aparece no final
  const sJ = spring(t - T.final - 0.2);
  JEV.g.scale.setScalar(Math.max(0.001, sJ)); projeta(JEV.el, JEV.pos.clone().add(P(0, -1.0)), 0, clamp(sJ));

  // ---- nuvem
  const fundo = 0.5 * clamp((t - T.rede + 0.4) / 0.8);
  ANG = 0.10 * t;
  for (let i = 0; i < N; i++) { const v = posR(i); pos[i * 3] = v.x; pos[i * 3 + 1] = v.y; pos[i * 3 + 2] = v.z; }
  geoNuvem.attributes.position.needsUpdate = true;
  const t1 = new Map(T1.tocados.map(x => [x.id, x]));
  const t2 = new Map(T2.candidatos.map(c => [c.id, c]));
  for (let i = 0; i < N; i++) { alfa[i] = fundo; tam[i] = 0.32; }
  const kSem = clamp((t - T.sem) / 0.3), kInib = clamp((t - T.inib) / 0.5), saiT1 = clamp((t - T.voo) / 0.6);
  T1.tocados.forEach(x => {
    const i = idx[x.id]; const ehSem = !x.de;
    const ini = ehSem ? T.sem : T.viz + 0.5 * (propag.findIndex(p => p.id === x.id) / Math.max(1, propag.length));
    const acende = clamp((t - ini) / 0.3);
    let a = acende * (ehSem ? 1 : 0.85);
    if (!x.passa) a *= 1 - 0.85 * kInib;
    a *= 1 - 0.9 * saiT1;
    alfa[i] = Math.max(alfa[i], a); tam[i] = 0.32 + acende * (ehSem ? 1.4 : 0.9) * (x.passa ? 1 : 1 - 0.6 * kInib);
  });
  // turno 2 no final: os 14 candidatos acendem antes de voar ao Jev
  const k2 = clamp((t - T.final) / 0.35) * (1 - clamp((t - T.jev - 0.3) / 0.5));
  T2.candidatos.forEach(c => { const i = idx[c.id]; alfa[i] = Math.max(alfa[i], k2); tam[i] = Math.max(tam[i], 0.32 + 1.0 * k2); });
  geoNuvem.attributes.alfa.needsUpdate = true; geoNuvem.attributes.tam.needsUpdate = true;
  nuvem.visible = fundo > 0;

  propag.forEach((p, j) => {
    const a = posR(idx[p.de]), b = posR(idx[p.id]), ini = T.viz + 0.5 * (j / propag.length);
    const op = 0.65 * clamp((t - ini) / 0.2) * (1 - clamp((t - T.inib) / 0.6));
    poeLinha(p.l, a, b, easeOut((t - ini) / 0.35), op);
  });
  rotSem.forEach((r, j) => projeta(r.el, posR(idx[r.id]), [44, -52, -52, 80][j % 4], clamp((t - T.sem) / 0.3) * (1 - clamp((t - T.inib - 0.4) / 0.4))));
  rotInib.forEach(r => { projeta(r.el, posR(idx[r.id]), 30, clamp((t - T.inib) / 0.3) * (1 - clamp((t - T.voo + 0.2) / 0.3)));
    r.el.style.textDecoration = "line-through"; });

  // mensagem 1 viajando até a Rede
  const km = (t - (T.msg1 + 0.5)) / 0.45;
  msgF.visible = km > 0 && km < 1; if (msgF.visible) msgF.position.copy(arco(CR.clone().add(P(-3, 4)), CR, easeInOut(km), 0.5));

  // contador da Rede
  const c1 = clamp((t - T.sem) / 0.2);
  if (t > T.rede && t < T.voo + 0.3) {
    const toc = t > T.viz + 0.5 ? T1.avaliados : t > T.sem ? T1.sementes.length : 0;
    const passam = t > T.inib + 0.3 ? T1.candidatos.length : "—";
    $("contador").innerHTML = `conceitos na rede <em>${N.toLocaleString("pt-BR")}</em><br>tocados <em>${toc}</em><br>passam da inibição <em>${passam}</em><br>tempo do pulso <em>${t > T.inib + 0.3 ? fmt(T1.tempo_ms) + " ms" : "—"}</em>`;
    $("contador").style.opacity = (clamp((t - T.rede) / 0.4) * (1 - clamp((t - T.voo) / 0.3))).toFixed(3);
  } else $("contador").style.opacity = 0;
  void c1;

  digita($("msg"), T1.texto, t, T.msg1, 34, T.voo);
  if (t > T.h2 - 0.4 && t < T.humor + 4.2) digita($("msg"), T2.texto, t, T.h2 - 0.2, 30, T.queda - 0.3);

  // ---- voo dos 13 quentes até os neurônios e vida de cada processo
  vivos.forEach((v, i) => {
    const kv = (t - T.voo - i * 0.035) / 0.9;
    voo1[i].visible = kv > 0 && kv < 1;
    if (voo1[i].visible) voo1[i].position.copy(arco(posR(v.origem), v.alvo, easeInOut(kv), 3.0));
    const nasce = T.nasce + i * 0.03;
    const vivo = t >= nasce;
    const passados = Math.max(0, Math.floor((t - T.tick0) / T.tick));
    const morreu = vivo && passados >= v.ticks;
    const a = v.c.ativacao * Math.pow(0.75, Math.min(passados, v.ticks));
    const tMorte = T.tick0 + v.ticks * T.tick;
    const kMorte = clamp((t - tMorte) / 0.3);
    const s = vivo ? spring(t - nasce, 200, 18) : 0;
    const raio = 0.45 + a * 1.25;
    const vis = vivo && kMorte < 1;
    v.m.visible = v.h.visible = v.anel.visible = vis;
    if (vis) {
      v.m.position.copy(v.alvo); v.h.position.copy(v.alvo); v.anel.position.copy(v.alvo);
      v.m.scale.setScalar(Math.max(0.001, s * raio * (morreu ? 1 + kMorte * 0.8 : 1)));
      v.m.material.opacity = morreu ? 1 - kMorte : 1;
      v.h.scale.setScalar(s * (0.6 + a * 3.2)); v.h.material.opacity = (morreu ? 1 - kMorte : 1) * (0.4 + a);
      // anel = ativação restante (fecha conforme esfria); pisca a cada tick
      const pis = 1 - clamp(((t - T.tick0) % T.tick) / 0.12);
      v.anel.scale.setScalar(Math.max(0.001, s * raio * 1.05)); v.anel.material.opacity = morreu ? 0 : 0.25 + 0.55 * pis * (t > T.tick0 ? 1 : 0);
    }
    const opL = vis ? 1 - kMorte : 0;
    poeLinha(v.ld, filhos.DYN.pos, v.alvo, vivo ? easeOut((t - nasce) / 0.3) : 0, 0.28 * opL);
    poeLinha(v.lr, filhos.REG.pos, v.alvo, vivo ? easeOut((t - nasce - 0.1) / 0.3) : 0, 0.12 * opL);
    if (v.el) { projeta(v.el, v.alvo, -(28 + raio * 26), vis ? (1 - kMorte) * clamp((t - nasce) / 0.3) : 0);
      if (vis) v.el.textContent = `${v.c.id} ${fmt(a)}`; }
  });
  const vivosAgora = vivos.filter(v => t >= T.nasce && Math.floor(Math.max(0, t - T.tick0) / T.tick) < v.ticks).length;
  if (t > T.nasce - 0.2 && t < T.humor) {
    $("tag").innerHTML = `processos vivos <b style="color:#fff">${vivosAgora}</b><br>ativação × 0,75 por tick<br>morre abaixo de 0,05<br>tempo acelerado 8×`;
    $("tag").style.opacity = (clamp((t - T.nasce + 0.2) / 0.3) * (1 - clamp((t - T.humor + 0.3) / 0.3))).toFixed(3);
  } else $("tag").style.opacity = 0;

  // ---- Humor
  const oH = janela(t, T.humor + 0.2, T.queda - 0.1, 0.4);
  $("humor").style.opacity = oH.toFixed(3);
  if (oH > 0) {
    const h1 = T1.humor, h2 = T2.humor;
    const k = easeInOut((t - T.h2 - 0.15) / 0.6);
    const u = t < T.h2 ? h1.urgencia * easeOut((t - T.h1) / 0.6) : lerp(h1.urgencia, h2.urgencia, k);
    const c = t < T.h2 ? h1.controle * easeOut((t - T.h1) / 0.6) : lerp(h1.controle, h2.controle, k);
    $("bu").style.width = (u * 100).toFixed(1) + "%"; $("bc").style.width = (c * 100).toFixed(1) + "%";
    $("vu").textContent = fmt(u); $("vc").textContent = fmt(c);
    const rom = t > T.h2 + 0.8;
    const v = $("veredito");
    v.innerHTML = t < T.h1 + 0.5 ? "" : rom ? `<span style="color:#ff5a4f">rompante</span> <span style="font-size:26px;color:#c7d2e6">urgência − controle = ${fmt(h2.urgencia - h2.controle)} &gt; 0,25</span>`
      : t < T.h2 ? `<span style="color:#7ee0a1">primeira mensagem: segura</span>` : "";
  }
  const kM2 = (t - T.h2 - 0.1) / 0.45;
  msgF2.visible = kM2 > 0 && kM2 < 1; if (msgF2.visible) msgF2.position.copy(arco(P(0, 4.5), filhos.HUM.pos, easeInOut(kM2), 0.3));
  const kO = (t - T.h2 - 0.8) / 0.8;
  onda.visible = kO > 0 && kO < 1; if (onda.visible) { onda.position.copy(filhos.HUM.pos); onda.scale.setScalar(0.6 + easeOut(kO) * 4); onda.material.opacity = 1 - kO; onda.lookAt(camera.position); }

  // ---- final: 14 candidatos ao Jev, episódio gravado na Memória
  T2.candidatos.forEach((c, i) => {
    const kv = (t - T.jev - i * 0.05) / 1.0; voo2[i].visible = kv > 0 && kv < 1;
    if (voo2[i].visible) voo2[i].position.copy(arco(posR(idx[c.id]), JEV.pos, easeInOut(kv), -1.5));
  });
  const ke = (t - T.mem) / 0.9;
  epis.visible = ke > 0 && ke < 1; if (epis.visible) epis.position.copy(arco(JEV.pos, filhos.MEM.pos, easeInOut(ke), 2.5));
  JEV.halo.scale.setScalar(JEV.raio * 6 * (1 + 0.5 * clamp(1 - Math.abs(t - T.jev - 1.4) / 0.4)));

  const oF = clamp((t - T.fimTexto) / 0.5);
  $("fim").style.opacity = oF.toFixed(3);
  $("fim").querySelector("b").textContent = `2.076 conceitos → ${T2.candidatos.length} ao Jev em ${fmt(T2.tempo_ms)} ms`;

  // legenda
  const leg = LEGENDAS.find(([a, b]) => t >= a - 0.3 && t < b + 0.1);
  $("legenda").textContent = leg ? leg[2] : "";
  $("legenda").style.opacity = leg ? janela(t, leg[0], leg[1], 0.3).toFixed(3) : 0;

  renderer.render(scene, camera);
}

window.DUR = DUR;
window.seek = (t) => { quadro(t); };
const q = new URLSearchParams(location.search).get("t");
quadro(q ? Number(q) : 0);
if (new URLSearchParams(location.search).has("tocar")) {
  const t0 = performance.now(); const lp = () => { quadro(((performance.now() - t0) / 1000) % DUR); requestAnimationFrame(lp); }; lp();
}
