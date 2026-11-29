import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const $ = (id) => document.getElementById(id);
const param = new URLSearchParams(location.search);
const congelar = param.has('t') ? parseFloat(param.get('t')) : null; // quadro fixo, para conferência por captura

// AU -> nome curto do que se vê (para as barras) e blendshape que a representa na leitura
const AUS = {
  AU1: ['testa', 'browInnerUp'], AU2: ['sobrancelha', 'browOuterUpLeft'], AU4: ['franze', 'browDownLeft'],
  AU5: ['olho', 'eyeWideLeft'], AU6: ['bochecha', 'cheekSquintLeft'], AU7: ['pálpebra', 'eyeSquintLeft'],
  AU12: ['sorriso', 'mouthSmileLeft'], AU15: ['canto ↓', 'mouthFrownLeft'], AU20: ['estica', 'mouthStretchLeft'],
  AU23: ['afina', 'mouthRollUpper'], AU24: ['pressiona', 'mouthPressLeft'], AU26: ['queixo', 'jawOpen'],
};

const tela = $('tela');
const renderer = new THREE.WebGLRenderer({ canvas: tela, antialias: true, preserveDrawingBuffer: congelar !== null });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
const cena = new THREE.Scene();
cena.background = new THREE.Color(0x15171a);
cena.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
cena.environmentIntensity = 0.5;
const luzPrincipal = new THREE.DirectionalLight(0xfff4e6, 2.2); // de cima e de lado, para a forma do rosto aparecer
luzPrincipal.position.set(-2.5, 3.5, 5);
const luzContra = new THREE.DirectionalLight(0xbfd4ff, 0.7);
luzContra.position.set(3.5, 1.5, -2);
cena.add(luzPrincipal, luzContra);
const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 50);
camera.position.set(0, 0.2, 6.6);
camera.lookAt(0, 0.2, 0);

function ajustar() {
  const { clientWidth: w, clientHeight: h } = tela.parentElement;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
addEventListener('resize', ajustar);
ajustar();

let cabeca = null, raiz = null;
const malhas = []; // [{ malha, indice: { nomeDoCanal: posição } }]
const canal = (n) => n.replace('blendShape1.', '').replace(/_L$/, 'Left').replace(/_R$/, 'Right');
const carregador = new GLTFLoader()
  .setKTX2Loader(new KTX2Loader().setTranscoderPath('./vendor/three/examples/jsm/libs/basis/').detectSupport(renderer))
  .setMeshoptDecoder(MeshoptDecoder);

function receber(gltf, ajustarTamanho) {
  raiz = new THREE.Group();
  raiz.add(gltf.scene);
  cena.add(raiz);
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    if (o.morphTargetDictionary) {
      const indice = {};
      for (const [k, i] of Object.entries(o.morphTargetDictionary)) indice[canal(k)] = i;
      malhas.push({ malha: o, indice });
      if (!cabeca || Object.keys(indice).length > Object.keys(cabeca.morphTargetDictionary).length) cabeca = o;
    }
    // pele, olhos e dentes são opacos; cabelo, cílios e sobrancelhas são recortados pela transparência da textura
    const m = o.material, comPele = param.has('pele');
    const suave = /cilios|sobrancelhas/.test(o.name), recorte = /cabelo|olhos/.test(o.name);
    Object.assign(m, { transparent: suave, depthWrite: !suave, alphaTest: recorte ? 0.5 : (suave ? 0.02 : 0),
      side: o.name === 'cabelo' || suave ? THREE.DoubleSide : THREE.FrontSide });
    if (suave) o.renderOrder = 2;
    if (o.name === 'cabelo') { m.color.set(0x4a3426); m.roughness = 0.75; }
    if (!comPele) { // acabamento padrão: massa clara e lisa, sem textura de pele; ?pele traz a textura de volta
      if (o.name === 'cabelo' || o.name === 'cilios') o.visible = false;
      if (o.name === 'cabeca') { m.map = null; m.normalMap = null; m.color.set(0xc8c2b9); m.roughness = 0.7; m.metalness = 0; }
      if (o.name === 'dentes') { m.map = null; m.color.set(0xf3f1ec); m.roughness = 0.35; }
      if (o.name === 'lingua') { m.map = null; m.color.set(0x9a6f6c); }
      if (o.name === 'sobrancelhas') { m.color.set(0x8a857e); m.opacity = 0.9; }
      m.needsUpdate = true;
    }
  });
  if (ajustarTamanho) { // cabeça gerada no Blender: centraliza e põe na altura que a câmera espera
    const caixa = new THREE.Box3().setFromObject(cabeca), tam = caixa.getSize(new THREE.Vector3()), meio = caixa.getCenter(new THREE.Vector3());
    const k = 4.0 / tam.y; // o corte dos ombros fica fora do quadro
    gltf.scene.scale.setScalar(k);
    gltf.scene.position.set(-meio.x * k, 1.7 - caixa.max.y * k, -meio.z * k);
  }
  $('fase').textContent = 'pronto';
  iniciar();
}
const semRosto = (e) => { $('erro').textContent = 'Não consegui carregar o rosto. Veja o README da pasta da página.'; console.error(e); };
const boneco = () => carregador.load('./vendor/facecap.glb', (g) => receber(g, false), undefined, semRosto);
if (param.get('modelo') === 'boneco') boneco();
else carregador.load('./vendor/cabeca.glb', (g) => receber(g, true), undefined, boneco);

// ---------- turno ----------
let turno = null, t0 = 0, audio = null, tocando = false;
const alvo = {}; // blendshape -> valor do quadro atual

function quadroEm(t) { // interpola entre os dois quadros vizinhos (a linha do tempo vem a 30 por segundo)
  const q = turno.quadros, x = Math.min(q.length - 1, Math.max(0, t * 30)), i = Math.floor(x), f = x - i;
  const a = q[i], b = q[Math.min(q.length - 1, i + 1)];
  if (f < 0.001 || a === b) return a;
  const mix = (u, v) => { const s = {}; for (const n of new Set([...Object.keys(u), ...Object.keys(v)])) s[n] = (u[n] || 0) * (1 - f) + (v[n] || 0) * f; return s; };
  return { t, blendshapes: mix(a.blendshapes, b.blendshapes), cabeca: mix(a.cabeca, b.cabeca) };
}

const rad = THREE.MathUtils.degToRad;
function aplicar(t) {
  const q = turno ? quadroEm(t) : { blendshapes: {}, cabeca: {} };
  for (const n in alvo) alvo[n] = 0;
  for (const [n, v] of Object.entries(q.blendshapes)) alvo[n] = v;
  if (cabeca) {
    for (const { malha, indice } of malhas) {
      malha.morphTargetInfluences.fill(0);
      for (const [n, v] of Object.entries(alvo)) if (indice[n] !== undefined) malha.morphTargetInfluences[indice[n]] = v;
    }
    raiz.rotation.set(rad(q.cabeca.baixo_graus || 0), rad(q.cabeca.lado_graus || 0), rad(q.cabeca.inclina_graus || 0));
  }
  return q;
}

function fase(t) {
  const T = turno.tempos;
  if (t < T.instinto) return 'mensagem chegou';
  if (t < T.racional) return '<b>instinto</b> · a face sentida sai inteira';
  if (t < T.fala) return '<b>racional</b> · a máscara assenta';
  if (t < T.fim - 0.8) return '<b>fala</b>';
  return 'fim do turno';
}

function barras(q) {
  const linhas = Object.entries(AUS).map(([au, [nome, bs]]) => {
    const v = q.blendshapes[bs] || 0, s = (turno && turno.sentida[au]) || 0;
    return `<div class="barra"><span>${nome}</span><i><b style="width:${(v * 100).toFixed(0)}%"></b>` +
      (s > 0.02 ? `<u style="left:calc(${(s * 100).toFixed(0)}% - 1px)"></u>` : '') + `</i><em>${v.toFixed(2)}</em></div>`;
  });
  $('musculos').innerHTML = linhas.join('');
}

function numeros() {
  const p = turno.prosodia, sinal = (x, u) => `${x > 0 ? '+' : ''}${String(x).replace('.', ',')}${u}`;
  const vezes = (x) => `× ${String(x).replace('.', ',')}`;
  const linhas = [
    ['Controle disponível', String(turno.controle).replace('.', ',')],
    ['Vazamento da face', `${Math.round(turno.vazamento * 100)}%`],
    ['Etiqueta da voz', turno.etiqueta || 'nenhuma'],
    ['Tom pedido', sinal(p.f0_st, ' st')],
    ['Melodia pedida', vezes(p.amplitude_f0)],
    ['Ritmo pedido', vezes(p.ritmo)],
    ['Volume pedido', sinal(p.intensidade_db, ' dB')],
    ['Voz', turno.audio ? 'ElevenLabs' : 'sem áudio'],
  ];
  $('numeros').innerHTML = linhas.map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('');
}

const AJUSTES = [['raiva', 'Raiva', 0, 1], ['ameaca', 'Medo', 0, 1], ['afeto', 'Afeto', 0, 1], ['curiosidade', 'Curiosidade', 0, 1],
  ['vergonha', 'Vergonha', 0, 1], ['provocar', 'Provocação', 0, 1], ['valencia', 'Valência', 1, 5], ['excitacao', 'Excitação', 1, 5],
  ['controle', 'Controle', 0, 1]];
const virgula = (x) => Number(x).toFixed(2).replace('.', ',');

function montarAjustes() {
  $('ajustes').innerHTML = AJUSTES.map(([k, nome, lo, hi]) =>
    `<div class="ajuste"><label for="aj-${k}">${nome}</label><input type="range" id="aj-${k}" min="${lo}" max="${hi}" step="0.05" value="${lo ? 3 : (k === 'controle' ? 0.5 : 0)}"><output id="ajv-${k}"></output></div>`).join('');
  mostrarAjustes();
  let espera = null;
  const mudou = () => { mostrarAjustes(); clearTimeout(espera); espera = setTimeout(previa, 250); };
  $('ajustes').addEventListener('input', mudou);
  $('educada').addEventListener('change', mudou);
}
function mostrarAjustes() { for (const [k] of AJUSTES) $(`ajv-${k}`).textContent = virgula($(`aj-${k}`).value); }
function lerAjustes() {
  const painel = { responder_ja: 0 };
  for (const [k] of AJUSTES) if (k !== 'controle') painel[k] = parseFloat($(`aj-${k}`).value);
  painel.responder_ja = Math.max(painel.raiva, painel.ameaca);
  return { painel, controle: parseFloat($('aj-controle').value), educada: $('educada').checked };
}
function porAjustes(t) {
  for (const [k] of AJUSTES) if (k !== 'controle' && t.painel[k] !== undefined) $(`aj-${k}`).value = t.painel[k];
  $('aj-controle').value = t.controle;
  $('educada').checked = !!t.educada;
  mostrarAjustes();
}

async function pedir(rota, corpo) {
  const r = await fetch(rota, corpo ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) } : undefined);
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.erro || 'O servidor local não respondeu. Rode servidor.py.');
  return d;
}

function comecar(novo, estado) {
  turno = novo;
  for (const b of document.querySelectorAll('#estados button')) b.setAttribute('aria-pressed', b.dataset.estado === estado);
  $('legenda').textContent = turno.texto;
  numeros();
  if (audio) { audio.pause(); audio = null; }
  t0 = performance.now() / 1000;
  tocando = true;
  if (turno.audio && congelar === null) {
    audio = new Audio(turno.audio);
    const meu = audio;
    setTimeout(() => { if (audio === meu) meu.play().catch(() => { $('erro').textContent = 'O navegador bloqueou o som. Clique de novo.'; }); },
      turno.tempos.fala * 1000);
  }
}

async function tocar(estado) {
  $('erro').textContent = '';
  try { const t = await pedir(`/api/turno?estado=${encodeURIComponent(estado)}`); porAjustes(t); comecar(t, estado); }
  catch (e) { $('erro').textContent = e.message; }
}

async function previa() {
  $('erro').textContent = '';
  try { comecar(await pedir('/api/previa', lerAjustes()), null); } catch (e) { $('erro').textContent = e.message; }
}

function mostrarSaldo(s) {
  $('saldo').textContent = s.ligada
    ? `Voz ao vivo: ${s.usados} de ${s.teto} caracteres usados (US$ ${String(s.usd_gasto).replace('.', ',')}). Frase repetida não é cobrada.`
    : 'Voz ao vivo desligada neste servidor. Os estados gravados e o ajuste da face funcionam sem ela.';
  $('falar').disabled = !s.ligada;
}

async function falar() {
  const texto = $('frase').value.trim();
  $('erro').textContent = '';
  if (!texto) { $('erro').textContent = 'Escreva a frase que o rosto vai dizer.'; return; }
  $('falar').disabled = true; $('falar').textContent = 'Gerando a voz…';
  try { const t = await pedir('/api/falar', { ...lerAjustes(), texto }); mostrarSaldo(t.saldo); comecar(t, null); }
  catch (e) { $('erro').textContent = e.message; }
  $('falar').textContent = 'Falar'; $('falar').disabled = false;
}

async function iniciar() {
  montarAjustes();
  $('falar').addEventListener('click', falar);
  try {
    const estados = await pedir('/api/estados');
    $('estados').innerHTML = estados.map((e) => `<button data-estado="${e.estado}" aria-pressed="false">${e.rotulo}</button>`).join('');
    $('estados').addEventListener('click', (ev) => { const b = ev.target.closest('button'); if (b) tocar(b.dataset.estado); });
    mostrarSaldo(await pedir('/api/saldo'));
  } catch (e) { $('erro').textContent = e.message; }
  if (param.get('estado')) await tocar(param.get('estado')); else await previa();
  renderer.setAnimationLoop(quadro);
}

let marcado = false;
function quadro() {
  const agora = performance.now() / 1000;
  let t = 0;
  if (turno) {
    // durante a fala, o relógio é o do áudio: boca e som não se separam
    if (congelar !== null) t = congelar;
    else if (audio && !audio.paused && audio.currentTime > 0) t = turno.tempos.fala + audio.currentTime;
    else t = agora - t0;
    if (t > turno.tempos.fim && congelar === null) { if (turno.segurar) { t0 += turno.tempos.fim - 2.0; t = 2.0; } else { tocando = false; previa(); } }
  }
  const q = aplicar(turno && (tocando || congelar !== null) ? t : 0, agora);
  if (turno) { $('fase').innerHTML = tocando || congelar !== null ? fase(t) : 'fim do turno'; barras(tocando || congelar !== null ? q : { blendshapes: {} }); }
  renderer.render(cena, camera);
  if (congelar !== null && turno && !marcado) { marcado = true; document.title = 'pronto'; }
}
