"""
V3.6 Universal Three.js + GSAP 3D Spatial Cutaway Explainer Engine
Renders Zack D. Films / Fern / Professor-of-How caliber 3D cross-section explainers
with animated volumetric effects, camera dive, and 3D-tracked SVG leader pins:
  - 3d_underground_shaft : Layered earth/structure cutaway + inclined multi-level shaft + trapped SOS zone
  - 3d_blast_impact      : Expanding pressure shockwave + collapsed debris blockage + rising toxic gas/ventilation failure
  - 3d_rescue_bypass     : Blocked main path (red) vs fresh-air base & glowing alternative rescue corridor advancing
"""
import re
from pathlib import Path
from typing import Dict, List, Tuple

from .threejs_explainer import MOOD_ACCENTS, _render_hyperframes_template

CUTAWAY_3D_HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>
@font-face{font-family:'Archivo Black';font-weight:400;src:url(fonts/archivo-black-400-normal.woff2) format('woff2')}
@font-face{font-family:'Inter Tight';font-weight:800;src:url(fonts/inter-tight-latin-800-normal.woff2) format('woff2')}
@font-face{font-family:'JetBrains Mono';font-weight:500;src:url(fonts/jetbrains-mono-latin-500-normal.woff2) format('woff2')}
*{margin:0;padding:0;box-sizing:border-box}
html,body,#root{width:1080px;height:1920px;overflow:hidden;background:#050912}
#c,#svg{position:absolute;inset:0;width:1080px;height:1920px;display:block}
#hud{position:absolute;inset:0;pointer-events:none}
.vignette{position:absolute;inset:0;background:linear-gradient(180deg,rgba(5,9,18,0.82) 0%,rgba(5,9,18,0.06) 22%,rgba(5,9,18,0.0) 62%,rgba(5,9,18,0.92) 100%);pointer-events:none}
.hdr{position:absolute;top:108px;left:58px;right:58px}
.eyebrow{display:inline-flex;align-items:center;gap:10px;padding:8px 18px;border-radius:999px;background:rgba(9,16,30,0.88);border:1.5px solid var(--accent-soft);font-family:'JetBrains Mono',monospace;font-size:19px;letter-spacing:2px;color:var(--accent);text-transform:uppercase;margin-bottom:14px}
.dot{width:9px;height:9px;border-radius:99px;background:var(--accent);box-shadow:0 0 12px var(--accent)}
.title{font-family:'Archivo Black',sans-serif;font-size:54px;line-height:1.06;letter-spacing:1px;color:#F8FAFC;text-transform:uppercase;text-shadow:0 8px 30px rgba(0,0,0,0.85)}
.pin-card{position:absolute;max-width:440px;padding:14px 18px;border-radius:14px;background:rgba(7,13,25,0.93);border:1.5px solid var(--p-border);border-left:5px solid var(--p-col);box-shadow:0 16px 40px rgba(0,0,0,0.75);opacity:0}
.pin-top{display:flex;align-items:center;gap:9px;margin-bottom:4px}
.pin-num{font-family:'JetBrains Mono',monospace;font-size:16px;font-weight:700;padding:2px 8px;border-radius:5px;background:var(--p-col);color:#04101C}
.pin-tag{font-family:'JetBrains Mono',monospace;font-size:16px;letter-spacing:1.4px;color:var(--p-col);text-transform:uppercase}
.pin-txt{font-family:'Inter Tight',sans-serif;font-weight:800;font-size:26px;line-height:1.15;color:#F8FAFC}
.depth-bar{position:absolute;left:42px;top:430px;height:860px;width:44px;display:flex;flex-direction:column;justify-content:space-between;align-items:center;opacity:0.82}
.depth-tick{font-family:'JetBrains Mono',monospace;font-size:15px;color:#94A3B8;background:rgba(5,9,18,0.8);padding:3px 7px;border-radius:5px;border:1px solid rgba(148,163,184,0.25)}
</style>
<script>
let __rr = false; window.__built = false;
Object.defineProperty(window, '__renderReady', { configurable: true, get: () => __rr && window.__built, set: (v) => { __rr = v; } });
</script>
<script type="importmap">{"imports":{"three":"./vendor/three/three.module.js","three/addons/":"./vendor/three/addons/"}}</script>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-fps="30" data-width="1080" data-height="1920">
<canvas id="c" width="1080" height="1920"></canvas>
<div class="vignette"></div>
<svg id="svg" viewBox="0 0 1080 1920"></svg>
<div id="hud">
  <div class="hdr">
    <div class="eyebrow"><span class="dot"></span><span id="eyebrowTxt">3D CROSS-SECTION</span></div>
    <div class="title" id="titleTxt">UNDERGROUND CUTAWAY</div>
  </div>
  <div class="depth-bar" id="depthBar">
    <div class="depth-tick">0M</div>
    <div class="depth-tick">L-10</div>
    <div class="depth-tick">L-20</div>
    <div class="depth-tick">L-27</div>
    <div class="depth-tick">L-32</div>
  </div>
</div>
<script type="module">
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

const SPEC = __SPEC__;
const DUR = __DURATION__;
const MODE = SPEC.mode || 'underground_shaft';
const W = 1080, H = 1920;
const ACCENT = SPEC.accent || '#F59E0B';
const SEC = SPEC.secondary || '#38BDF8';
const DANGER = '#EF4444';
const SAFE = '#10B981';

document.documentElement.style.setProperty('--accent', ACCENT);
document.documentElement.style.setProperty('--accent-soft', ACCENT + '55');
document.getElementById('eyebrowTxt').textContent = (SPEC.eyebrow || '3D CROSS-SECTION EXPLAINER').toUpperCase();
document.getElementById('titleTxt').textContent = (SPEC.title || 'INSIDE THE TUNNEL').toUpperCase();

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, k) => a + (b - a) * k;
const smooth = (a, b, x) => { const t = clamp((x - a) / Math.max(1e-4, b - a)); return t * t * (3 - 2 * t); };

const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setSize(W, H, false);
renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.20;

const scene = new THREE.Scene();
scene.background = new THREE.Color('#050912');
scene.fog = new THREE.FogExp2('#050912', 0.018);

const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const camera = new THREE.PerspectiveCamera(40, W / H, 0.1, 140);
scene.add(new THREE.AmbientLight(0x8bb6e8, 0.65));
const sun = new THREE.DirectionalLight(0xffffff, 2.2);
sun.position.set(12, 20, 16);
scene.add(sun);
const rim = new THREE.DirectionalLight(new THREE.Color(ACCENT), 1.6);
rim.position.set(-14, 6, 10);
scene.add(rim);

// =========================================================================
// BUILD SLICED-OPEN 3D GEOLOGICAL CROSS-SECTION DIORAMA (Depth Z: -5.5 .. 0)
// Front face (Z = 0) is completely open so viewer sees inside the underground levels!
// =========================================================================
const world = new THREE.Group();
world.position.set(0, -0.35, 0);
scene.add(world);

const strataDefs = [
  { y: 3.45, h: 0.45, col: 0x263829, rough: 0.85, met: 0.05 }, // Surface soil/grass
  { y: 2.30, h: 1.85, col: 0x2c241d, rough: 0.88, met: 0.08 }, // Upper sandstone/earth
  { y: 0.45, h: 1.85, col: 0x1d2330, rough: 0.82, met: 0.14 }, // Shale & rock
  { y: -1.45, h: 1.95, col: 0x11151e, rough: 0.72, met: 0.28 }, // Deep coal seam
  { y: -3.20, h: 1.55, col: 0x0b0f18, rough: 0.80, met: 0.20 }, // Bedrock base
];

strataDefs.forEach((s, i) => {
  const mat = new THREE.MeshStandardMaterial({ color: s.col, roughness: s.rough, metalness: s.met });
  const blk = new THREE.Mesh(new RoundedBoxGeometry(10.8, s.h, 4.6, 3, 0.08), mat);
  blk.position.set(0, s.y, -2.35);
  world.add(blk);

  // Subtle glowing geological seam line along front cutaway face
  const seam = new THREE.Mesh(
    new THREE.BoxGeometry(10.82, 0.035, 0.05),
    new THREE.MeshBasicMaterial({ color: i === 3 ? new THREE.Color(ACCENT) : 0x334e73, transparent: true, opacity: i === 3 ? 0.65 : 0.35 })
  );
  seam.position.set(0, s.y + s.h * 0.5, -0.02);
  world.add(seam);
});

// Surface Pithead Derrick Tower & Rescue Camp Lights at Top-Left (x=-3.2, y=3.7)
const steelMat = new THREE.MeshStandardMaterial({ color: 0x64748b, metalness: 0.82, roughness: 0.28 });
const pitTower = new THREE.Group();
pitTower.position.set(-3.2, 3.68, -0.9);
for (const lx of [-0.45, 0.45]) {
  const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.08, 1.85, 8), steelMat);
  leg.position.set(lx, 0.92, 0);
  leg.rotation.z = lx > 0 ? 0.14 : -0.14;
  pitTower.add(leg);
}
const wheel = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.05, 12, 24), new THREE.MeshStandardMaterial({ color: new THREE.Color(ACCENT), emissive: new THREE.Color(ACCENT), emissiveIntensity: 1.1 }));
wheel.position.set(0, 1.68, 0);
pitTower.add(wheel);
const headHouse = new THREE.Mesh(new RoundedBoxGeometry(1.4, 0.72, 1.1, 3, 0.08), new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.6, roughness: 0.35 }));
headHouse.position.set(1.1, 0.36, -0.2);
pitTower.add(headHouse);
world.add(pitTower);

// =========================================================================
// MAIN INCLINE HAULAGE SHAFT (Descending Surface -> Level 27 -> Level 32 Deep Pocket)
// Carved cleanly right along the cutaway plane (z = -0.15) so it's crystal-clear!
// =========================================================================
const pSurface = new THREE.Vector3(-3.2, 3.65, -0.12);
const pMidL15  = new THREE.Vector3(-1.1, 1.35, -0.12);
const pBlastL27 = new THREE.Vector3(0.85, -0.85, -0.12);
const pTrappedL32 = new THREE.Vector3(2.85, -2.55, -0.12);

const mainCurve = new THREE.CatmullRomCurve3([pSurface, pMidL15, pBlastL27, pTrappedL32]);

// Outer dark tunnel bore housing
const boreGeo = new THREE.TubeGeometry(mainCurve, 64, 0.48, 14, false);
const boreMat = new THREE.MeshStandardMaterial({ color: 0x050810, roughness: 0.95, side: THREE.DoubleSide });
world.add(new THREE.Mesh(boreGeo, boreMat));

// Steel support ribs along the incline shaft
for (let i = 1; i <= 14; i++) {
  const u = i / 15;
  const pt = mainCurve.getPoint(u);
  const tan = mainCurve.getTangent(u);
  const rib = new THREE.Mesh(new THREE.TorusGeometry(0.49, 0.04, 8, 18), steelMat);
  rib.position.copy(pt);
  rib.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), tan);
  world.add(rib);
}

// Glowing Main Path Core (Animated progress!)
const mainLineCol = MODE === 'rescue_bypass' ? DANGER : ACCENT;
const coreGeo = new THREE.TubeGeometry(mainCurve, 80, 0.11, 10, false);
const coreTotalIdx = coreGeo.index ? coreGeo.index.count : coreGeo.attributes.position.count;
const coreMat = new THREE.MeshStandardMaterial({
  color: new THREE.Color(mainLineCol),
  emissive: new THREE.Color(mainLineCol),
  emissiveIntensity: 1.9,
  roughness: 0.2,
});
world.add(new THREE.Mesh(coreGeo, coreMat));

// Horizontal Gallery Branches (Levels 10, 20, 27, 32)
[
  { p: new THREE.Vector3(-2.1, 2.35, -0.12), w: 2.6 },
  { p: new THREE.Vector3(-0.3, 0.55, -0.12), w: 3.0 },
  { p: pBlastL27.clone(), w: 3.4 },
  { p: pTrappedL32.clone().add(new THREE.Vector3(0.4, 0, 0)), w: 3.2 },
].forEach((gal) => {
  const gMesh = new THREE.Mesh(
    new RoundedBoxGeometry(gal.w, 0.52, 0.65, 2, 0.06),
    new THREE.MeshStandardMaterial({ color: 0x090f1b, roughness: 0.9, metalness: 0.2 })
  );
  gMesh.position.copy(gal.p);
  world.add(gMesh);
});

// Deep Trapped Miners Pocket (Pulsing SOS Beacons at Level 32!)
const sosGroup = new THREE.Group();
sosGroup.position.copy(pTrappedL32);
const sosLights = [];
for (let k = 0; k < 5; k++) {
  const dot = new THREE.Mesh(
    new THREE.SphereGeometry(0.14, 16, 12),
    new THREE.MeshBasicMaterial({ color: k % 2 === 0 ? 0xfacc15 : 0xf97316 })
  );
  dot.position.set(-0.5 + k * 0.32, -0.05 + (k % 2) * 0.12, 0.22);
  sosGroup.add(dot);
  sosLights.push(dot);
}
const sosRing = new THREE.Mesh(
  new THREE.RingGeometry(0.45, 0.58, 32),
  new THREE.MeshBasicMaterial({ color: 0xef4444, side: THREE.DoubleSide, transparent: true, opacity: 0.85 })
);
sosRing.position.set(0.2, 0, 0.35);
sosGroup.add(sosRing);
world.add(sosGroup);

// =========================================================================
// MODE-SPECIFIC 3D PHYSICAL EFFECTS (Shockwave / Toxic Gas / Alternative Bypass!)
// =========================================================================
// 1. Blast Shockwave + Rockfall Debris Blockage at Level 27
const blastGroup = new THREE.Group();
blastGroup.position.copy(pBlastL27);
const shockSphere = new THREE.Mesh(
  new THREE.SphereGeometry(1.0, 24, 18),
  new THREE.MeshBasicMaterial({ color: 0xff5722, transparent: true, opacity: 0.0, wireframe: false })
);
blastGroup.add(shockSphere);
const shockRing = new THREE.Mesh(
  new THREE.TorusGeometry(1.0, 0.08, 12, 36),
  new THREE.MeshBasicMaterial({ color: 0xfacc15, transparent: true, opacity: 0.0 })
);
blastGroup.add(shockRing);

const debrisMeshes = [];
for (let d = 0; d < 10; d++) {
  const rk = new THREE.Mesh(
    new THREE.DodecahedronGeometry(0.18 + (d % 3) * 0.07, 0),
    new THREE.MeshStandardMaterial({ color: 0x3b2f2a, roughness: 0.92, metalness: 0.1 })
  );
  rk.position.set(((d % 5) - 2) * 0.22, ((d % 3) - 1) * 0.16, 0.25 + (d % 2) * 0.12);
  blastGroup.add(rk);
  debrisMeshes.push(rk);
}
blastGroup.visible = (MODE === 'blast_impact' || MODE === 'rescue_bypass');
world.add(blastGroup);

// 2. Rising Toxic Methane / CO Gas Plume Particles
const gasParticles = [];
if (MODE === 'blast_impact' || MODE === 'underground_shaft') {
  const gasMat = new THREE.MeshBasicMaterial({ color: MODE === 'blast_impact' ? 0x84cc16 : 0xf59e0b, transparent: true, opacity: 0.34 });
  for (let g = 0; g < 18; g++) {
    const puff = new THREE.Mesh(new THREE.IcosahedronGeometry(0.24 + (g % 3) * 0.12, 1), gasMat.clone());
    puff.userData = {
      seed: g * 0.73,
      baseX: pBlastL27.x + ((g % 5) - 2) * 0.45,
      baseY: pBlastL27.y - 0.3 + (g % 4) * 0.35,
    };
    world.add(puff);
    gasParticles.push(puff);
  }
}

// 3. Alternative Rescue Corridor / Fresh-Air Bypass Shaft (Mode: rescue_bypass!)
let bypassGeo = null, bypassTotalIdx = 0, bypassOrb = null;
const oxyParticles = [];
if (MODE === 'rescue_bypass') {
  const pAltTop = new THREE.Vector3(3.15, 3.65, -0.05);
  const pAltMid = new THREE.Vector3(3.25, 0.45, -0.05);
  const pAltEnd = pTrappedL32.clone().add(new THREE.Vector3(0.45, 0.15, 0.08));
  const altCurve = new THREE.CatmullRomCurve3([pAltTop, pAltMid, pAltEnd]);

  // Casing tube
  world.add(new THREE.Mesh(
    new THREE.TubeGeometry(altCurve, 56, 0.28, 12, false),
    new THREE.MeshStandardMaterial({ color: 0x0a2520, transparent: true, opacity: 0.65, roughness: 0.5 })
  ));
  bypassGeo = new THREE.TubeGeometry(altCurve, 72, 0.13, 12, false);
  bypassTotalIdx = bypassGeo.index ? bypassGeo.index.count : bypassGeo.attributes.position.count;
  world.add(new THREE.Mesh(bypassGeo, new THREE.MeshStandardMaterial({
    color: new THREE.Color(SAFE),
    emissive: new THREE.Color(SAFE),
    emissiveIntensity: 2.2,
  })));
  bypassOrb = new THREE.Mesh(new THREE.SphereGeometry(0.24, 18, 14), new THREE.MeshBasicMaterial({ color: 0x38bdf8 }));
  world.add(bypassOrb);

  // Rescue drill rig on top-right surface
  const rig = new THREE.Mesh(new RoundedBoxGeometry(0.95, 1.35, 0.95, 3, 0.08), new THREE.MeshStandardMaterial({ color: new THREE.Color(SAFE), metalness: 0.6, roughness: 0.25 }));
  rig.position.set(3.15, 4.35, -0.1);
  world.add(rig);

  // Oxygen / rescue pulse particles traveling down the bypass route
  for (let o = 0; o < 6; o++) {
    const op = new THREE.Mesh(new THREE.SphereGeometry(0.12, 12, 10), new THREE.MeshBasicMaterial({ color: 0x38bdf8 }));
    op.userData = { curve: altCurve, offset: o / 6 };
    world.add(op);
    oxyParticles.push(op);
  }
}

// =========================================================================
// 3D-TRACKED LEADER LINES + CRISP HUD CALLOUT PINS
// =========================================================================
const steps = (SPEC.steps || [
  { tag: 'SURFACE', text: 'PITHEAD ENTRY' },
  { tag: 'HAZARD', text: 'LEVEL 27 BLOCKAGE' },
  { tag: 'DEEP ZONE', text: 'LEVEL 32 TRAPPED' },
]).slice(0, 3);

// Anchor each callout directly to its real 3D physical location inside the cutaway!
const anchors = MODE === 'rescue_bypass'
  ? [new THREE.Vector3(3.15, 3.2, 0.1), pBlastL27.clone().add(new THREE.Vector3(0, 0, 0.2)), pTrappedL32.clone().add(new THREE.Vector3(0.2, 0, 0.2))]
  : MODE === 'blast_impact'
  ? [pMidL15.clone().add(new THREE.Vector3(0, 0.4, 0.2)), pBlastL27.clone().add(new THREE.Vector3(0, 0, 0.2)), pTrappedL32.clone().add(new THREE.Vector3(0, 0, 0.2))]
  : [pSurface.clone().add(new THREE.Vector3(0, 0.2, 0.2)), pBlastL27.clone().add(new THREE.Vector3(0, 0, 0.2)), pTrappedL32.clone().add(new THREE.Vector3(0, 0, 0.2))];

const cardSlots = [
  { x: 560, y: 420 },
  { x: 560, y: 840 },
  { x: 110, y: 1265 },
];

const svg = document.getElementById('svg');
const hud = document.getElementById('hud');
const NS = 'http://www.w3.org/2000/svg';
const lineEls = [], dotEls = [], cardEls = [];

steps.forEach((st, i) => {
  const col = (MODE === 'rescue_bypass' && i === 0) ? SAFE : (i === 1 && MODE !== 'underground_shaft' ? DANGER : (i === 2 ? SEC : ACCENT));
  const pl = document.createElementNS(NS, 'polyline');
  pl.setAttribute('fill', 'none'); pl.setAttribute('stroke', col);
  pl.setAttribute('stroke-width', '3.5'); pl.setAttribute('stroke-linecap', 'round'); pl.setAttribute('stroke-linejoin', 'round');
  svg.appendChild(pl); lineEls.push(pl);

  const c = document.createElementNS(NS, 'circle');
  c.setAttribute('r', '8.5'); c.setAttribute('fill', col); c.setAttribute('stroke', '#050912'); c.setAttribute('stroke-width', '3');
  svg.appendChild(c); dotEls.push(c);

  const cleanTag = String(st.tag || `STEP`).replace(/^0?\d+\s*[-:.]?\s*/, '').trim() || 'DETAIL';
  const el = document.createElement('div');
  el.className = 'pin-card';
  el.style.setProperty('--p-col', col);
  el.style.setProperty('--p-border', col + '66');
  el.innerHTML = `<div class="pin-top"><span class="pin-num">0${i + 1}</span><span class="pin-tag">${cleanTag.toUpperCase()}</span></div><div class="pin-txt">${String(st.text || '').toUpperCase()}</div>`;
  hud.appendChild(el); cardEls.push(el);
});

const proj2D = (v3) => {
  const wp = v3.clone().applyMatrix4(world.matrixWorld);
  const p = wp.project(camera);
  return [((p.x + 1) * 0.5) * W, ((1 - p.y) * 0.5) * H];
};

function renderAt(t) {
  const u = clamp(t / Math.max(0.5, DUR));

  // Animate pithead pulley + SOS distress beacon
  wheel.rotation.z = -t * 2.2;
  const sosPulse = 1.0 + ((t * 1.6) % 1.0) * 1.9;
  sosRing.scale.setScalar(sosPulse);
  sosRing.material.opacity = (1.0 - ((t * 1.6) % 1.0)) * 0.85;
  sosLights.forEach((l, li) => {
    l.scale.setScalar(0.85 + 0.35 * Math.sin(t * 7 + li));
  });

  // Main shaft reveal
  const shaftProg = MODE === 'underground_shaft' ? smooth(0.05, 0.78, u) : 1.0;
  coreGeo.setDrawRange(0, Math.floor(coreTotalIdx * shaftProg));

  // Mode: Blast shockwave + debris + toxic gas plume
  if (MODE === 'blast_impact') {
    const bProg = smooth(0.12, 0.42, u);
    const fadeOut = 1.0 - smooth(0.38, 0.65, u);
    shockSphere.scale.setScalar(0.2 + bProg * 2.4);
    shockSphere.material.opacity = 0.48 * fadeOut * (bProg > 0.02 ? 1 : 0);
    shockRing.scale.setScalar(0.2 + bProg * 2.8);
    shockRing.material.opacity = 0.85 * fadeOut * (bProg > 0.02 ? 1 : 0);
    debrisMeshes.forEach((rk, di) => {
      const drop = smooth(0.22, 0.48, u);
      rk.position.y = lerp(0.85, ((di % 3) - 1) * 0.18, drop);
      rk.rotation.x = t * 0.5 + di;
    });
  }

  gasParticles.forEach((puff) => {
    const ph = ((t * 0.35 + puff.userData.seed) % 1.0);
    puff.position.set(
      puff.userData.baseX + Math.sin(t * 2.1 + puff.userData.seed) * 0.42,
      puff.userData.baseY + ph * 3.4,
      0.28 + Math.cos(t + puff.userData.seed) * 0.15
    );
    puff.scale.setScalar(0.65 + ph * 1.15);
    puff.material.opacity = Math.sin(ph * Math.PI) * 0.34;
  });

  // Mode: Alternative Rescue Bypass Advance
  if (MODE === 'rescue_bypass' && bypassGeo) {
    const bp = smooth(0.14, 0.82, u);
    bypassGeo.setDrawRange(0, Math.floor(bypassTotalIdx * bp));
    const altCurve = oxyParticles[0].userData.curve;
    bypassOrb.position.copy(altCurve.getPoint(Math.max(0.001, bp)));
    bypassOrb.visible = bp > 0.02;
    oxyParticles.forEach((op) => {
      const ou = ((t * 0.55 + op.userData.offset) % 1.0) * bp;
      op.position.copy(op.userData.curve.getPoint(Math.max(0.001, ou)));
      op.visible = bp > 0.15;
    });
  }

  // Smooth Cinematic 3D Camera Dive (Subtle 3/4 Cutaway Orbit -> Dive into Depth!)
  const camY = MODE === 'underground_shaft' ? lerp(2.2, -0.8, smooth(0.05, 0.88, u))
             : MODE === 'blast_impact' ? lerp(0.6, -1.0, smooth(0.08, 0.85, u))
             : lerp(1.5, -0.4, smooth(0.06, 0.90, u));
  const camX = lerp(-2.2, 1.8, u);
  const camZ = lerp(17.2, 15.6, smooth(0.1, 0.85, u));

  camera.position.set(camX, camY + 0.6, camZ);
  camera.lookAt(lerp(-0.4, 0.5, u), camY - 0.1, -0.4);
  camera.updateMatrixWorld();
  world.updateMatrixWorld(true);

  renderer.render(scene, camera);

  // Project 3D-tracked leader lines & staggered callout cards
  const trigs = [0.14, 0.40, 0.64];
  steps.forEach((st, i) => {
    const startU = trigs[i] ?? 0.2 * i;
    const a = smooth(startU, startU + 0.14, u);
    const [ax, ay] = proj2D(anchors[i]);
    const slot = cardSlots[i];
    const ex = i === 2 ? slot.x + 210 : slot.x;
    const ey = i === 2 ? slot.y : slot.y + 42;
    const mx = i === 2 ? ex : (ax + ex) * 0.5;
    const my = ey;
    const pts = [[ax, ay], [mx, my], [ex, ey]];
    const d1 = Math.hypot(mx - ax, my - ay);
    const d2 = Math.hypot(ex - mx, ey - my);
    let rem = a * (d1 + d2);
    const out = [[ax, ay]];
    if (rem <= d1) out.push([ax + (mx - ax) * (rem / Math.max(1, d1)), ay + (my - ay) * (rem / Math.max(1, d1))]);
    else { out.push([mx, my]); out.push([mx + (ex - mx) * ((rem - d1) / Math.max(1, d2)), my + (ey - my) * ((rem - d1) / Math.max(1, d2))]); }

    lineEls[i].setAttribute('points', out.map(p => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' '));
    lineEls[i].setAttribute('opacity', a > 0.01 ? '0.92' : '0');
    dotEls[i].setAttribute('cx', ax.toFixed(1));
    dotEls[i].setAttribute('cy', ay.toFixed(1));
    dotEls[i].setAttribute('opacity', a > 0.01 ? '1' : '0');

    const la = smooth(startU + 0.06, startU + 0.20, u);
    cardEls[i].style.opacity = String(la);
    cardEls[i].style.left = slot.x + 'px';
    cardEls[i].style.top = (slot.y + 18 * (1 - la)) + 'px';
  });
}

window.addEventListener('hf-seek', (e) => renderAt(e.detail.time));
renderAt(window.__hfThreeTime || 0);
window.__ready = true; window.__built = true;
</script>
</div>
</body></html>
'''


def _clean_tag(raw: str, fallback: str) -> str:
    s = re.sub(r"^0?\d+\s*[-:.]?\s*", "", (raw or "").strip())
    return (s or fallback)[:18]


def render_threejs_cutaway_explainer(
    mode: str,
    title: str,
    steps: List[Dict],
    out_mp4: Path,
    eyebrow: str = "3D CROSS-SECTION",
    mood: str = "amber_story",
    duration_sec: float = 4.8,
) -> Tuple[bool, str]:
    """Render a 3D spatial cutaway explainer (`underground_shaft` | `blast_impact` | `rescue_bypass`)."""
    norm_mode = (mode or "underground_shaft").replace("3d_", "").strip().lower()
    if norm_mode not in ("underground_shaft", "blast_impact", "rescue_bypass"):
        norm_mode = "underground_shaft"
    accent, sec = MOOD_ACCENTS.get(mood, ("#F59E0B", "#38BDF8"))
    clean_steps = []
    for i, st in enumerate((steps or [])[:3]):
        if isinstance(st, dict):
            clean_steps.append({
                "tag": _clean_tag(str(st.get("tag") or ""), f"STAGE {i+1}"),
                "text": str(st.get("text") or st.get("label") or f"Detail {i+1}")[:28],
            })
    while len(clean_steps) < 3:
        clean_steps.append({"tag": f"ZONE {len(clean_steps)+1}", "text": "KEY DEPTH POINT"})
    spec = {
        "mode": norm_mode,
        "eyebrow": (eyebrow or "3D CROSS-SECTION")[:28],
        "title": (title or "INSIDE THE MECHANISM")[:32],
        "steps": clean_steps,
        "accent": accent,
        "secondary": sec,
    }
    return _render_hyperframes_template(CUTAWAY_3D_HTML, spec, duration_sec, out_mp4, three=True)