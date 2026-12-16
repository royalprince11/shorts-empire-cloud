"""
V3.7 Immersive First-Person POV 3D Engine (Three.js PBR + Volumetric Headlamp Beams + Displaced Rock Geometry)
Puts the viewer INSIDE the 3D environment at eye level (Netflix / Fern / Lemmino spatial feel):
  - 3d_underground_shaft : First-person descent INSIDE a jagged rocky coal-mine tunnel with steel arch ribs,
                           wet mine-cart rails, swaying cage lamps, floating dust motes & pulsing SOS light ahead.
  - 3d_blast_impact      : First-person view inside tunnel as methane gas ignites -> blinding orange shockwave
                           rushes toward the camera, debris collapses across the passage & volumetric smoke rolls in.
  - 3d_rescue_bypass     : First-person fly-through from debris-blocked main shaft into glowing emerald/cyan
                           emergency bypass bore with fresh-air oxygen streams rushing toward trapped miners.
"""
import re
from pathlib import Path
from typing import Dict, List, Tuple

from .threejs_explainer import MOOD_ACCENTS, _render_hyperframes_template

IMMERSIVE_POV_HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>
@font-face{font-family:'Archivo Black';font-weight:400;src:url(fonts/archivo-black-400-normal.woff2) format('woff2')}
@font-face{font-family:'Inter Tight';font-weight:800;src:url(fonts/inter-tight-latin-800-normal.woff2) format('woff2')}
@font-face{font-family:'JetBrains Mono';font-weight:500;src:url(fonts/jetbrains-mono-latin-500-normal.woff2) format('woff2')}
*{margin:0;padding:0;box-sizing:border-box}
html,body,#root{width:1080px;height:1920px;overflow:hidden;background:#030508}
#c{position:absolute;inset:0;width:1080px;height:1920px;display:block}
.cinematic-vignette{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 48%, rgba(0,0,0,0) 36%, rgba(2,4,8,0.82) 100%), linear-gradient(180deg, rgba(2,4,8,0.86) 0%, rgba(2,4,8,0.0) 22%, rgba(2,4,8,0.0) 68%, rgba(2,4,8,0.92) 100%);pointer-events:none}
#hud{position:absolute;inset:0;pointer-events:none}
.top-bar{position:absolute;top:104px;left:56px;right:56px;display:flex;justify-content:space-between;align-items:flex-start}
.hdr-left{max-width:740px}
.eyebrow{display:inline-flex;align-items:center;gap:10px;padding:7px 16px;border-radius:999px;background:rgba(5,9,16,0.78);border:1.5px solid var(--accent-soft);font-family:'JetBrains Mono',monospace;font-size:18px;letter-spacing:2px;color:var(--accent);text-transform:uppercase;margin-bottom:12px}
.rec-dot{width:9px;height:9px;border-radius:99px;background:#EF4444;box-shadow:0 0 12px #EF4444}
.title{font-family:'Archivo Black',sans-serif;font-size:52px;line-height:1.05;letter-spacing:1px;color:#F8FAFC;text-transform:uppercase;text-shadow:0 8px 28px rgba(0,0,0,0.95)}
.telemetry{padding:12px 18px;border-radius:12px;background:rgba(5,9,16,0.80);border:1px solid rgba(255,255,255,0.16);font-family:'JetBrains Mono',monospace;text-align:right}
.tel-lbl{font-size:15px;letter-spacing:1.6px;color:#94A3B8}
.tel-val{font-size:30px;font-weight:700;color:var(--accent);margin-top:2px}
.callout-banner{position:absolute;left:56px;right:56px;top:1310px;display:flex;align-items:center;gap:18px;padding:18px 24px;border-radius:18px;background:rgba(5,9,18,0.88);border:1.5px solid var(--accent-soft);border-left:6px solid var(--accent);box-shadow:0 20px 50px rgba(0,0,0,0.8);opacity:0}
.cb-badge{font-family:'JetBrains Mono',monospace;font-size:17px;font-weight:700;padding:6px 12px;border-radius:8px;background:var(--accent);color:#040810;letter-spacing:1.2px;text-transform:uppercase;white-space:nowrap}
.cb-txt{font-family:'Inter Tight',sans-serif;font-weight:800;font-size:30px;color:#F8FAFC;letter-spacing:0.4px;text-transform:uppercase}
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
<div class="cinematic-vignette"></div>
<div id="hud">
  <div class="top-bar">
    <div class="hdr-left">
      <div class="eyebrow"><span class="rec-dot"></span><span id="eyebrowTxt">3D POV SIMULATION</span></div>
      <div class="title" id="titleTxt">INSIDE THE MINE</div>
    </div>
    <div class="telemetry">
      <div class="tel-lbl">DEPTH</div>
      <div class="tel-val" id="depthVal">-120M</div>
    </div>
  </div>
  <div class="callout-banner" id="cb">
    <span class="cb-badge" id="cbBadge">ZONE 01</span>
    <span class="cb-txt" id="cbTxt">DEEP INCLINE SHAFT</span>
  </div>
</div>
<script type="module">
import * as THREE from "three";

const SPEC = __SPEC__;
const DUR = __DURATION__;
const MODE = SPEC.mode || 'underground_shaft';
const W = 1080, H = 1920;
const ACCENT = MODE === 'rescue_bypass' ? '#10B981' : (MODE === 'blast_impact' ? '#F97316' : (SPEC.accent || '#F59E0B'));

document.documentElement.style.setProperty('--accent', ACCENT);
document.documentElement.style.setProperty('--accent-soft', ACCENT + '66');
document.getElementById('eyebrowTxt').textContent = (SPEC.eyebrow || '3D POV SIMULATION').toUpperCase();
document.getElementById('titleTxt').textContent = (SPEC.title || 'INSIDE THE TUNNEL').toUpperCase();
const depthVal = document.getElementById('depthVal');
const cbEl = document.getElementById('cb');
const cbBadge = document.getElementById('cbBadge');
const cbTxt = document.getElementById('cbTxt');
const steps = (SPEC.steps || [
  { tag: 'DEPTH', text: '1,190M INCLINE HAULAGE' },
  { tag: 'HAZARD', text: 'TOXIC METHANE & SMOKE' },
  { tag: 'TRAPPED', text: '50+ MINERS AT LEVEL 32' },
]).slice(0, 3);

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, k) => a + (b - a) * k;
const smooth = (a, b, x) => { const t = clamp((x - a) / Math.max(1e-4, b - a)); return t * t * (3 - 2 * t); };

// Deterministic PRNG for organic rocky surfaces & dust
let _seed = 4219;
const rand = () => { _seed = (_seed * 16807) % 2147483647; return (_seed - 1) / 2147483646; };

const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setSize(W, H, false);
renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.32;

const scene = new THREE.Scene();
const fogHex = MODE === 'blast_impact' ? 0x160a05 : (MODE === 'rescue_bypass' ? 0x051412 : 0x070a0f);
scene.background = new THREE.Color(fogHex);
scene.fog = new THREE.FogExp2(fogHex, 0.048);

const camera = new THREE.PerspectiveCamera(62, W / H, 0.12, 95);

// =========================================================================
// PROCEDURAL 512x512 PBR COAL-ROCK ALBEDO + BUMP TEXTURES (Hyper-Tactile!)
// =========================================================================
function makeRockTextures() {
  const S = 512;
  const colCan = document.createElement('canvas'); colCan.width = S; colCan.height = S;
  const cCtx = colCan.getContext('2d');
  const bmpCan = document.createElement('canvas'); bmpCan.width = S; bmpCan.height = S;
  const bCtx = bmpCan.getContext('2d');

  cCtx.fillStyle = '#1b1d22'; cCtx.fillRect(0, 0, S, S);
  bCtx.fillStyle = '#808080'; bCtx.fillRect(0, 0, S, S);

  // Layer jagged stratified coal/shale cracks & rock facets
  for (let i = 0; i < 900; i++) {
    const x = rand() * S, y = rand() * S;
    const rw = 14 + rand() * 72, rh = 8 + rand() * 34;
    const lum = Math.floor(14 + rand() * 44);
    const warm = rand() > 0.72 ? 12 : 0;
    cCtx.fillStyle = `rgb(${lum + warm}, ${lum + Math.floor(warm * 0.6)}, ${lum + 3})`;
    cCtx.fillRect(x, y, rw, rh);
    const bl = Math.floor(40 + rand() * 195);
    bCtx.fillStyle = `rgb(${bl},${bl},${bl})`;
    bCtx.fillRect(x, y, rw, rh);
  }
  // Sharp dark mineral fracture veins
  for (let v = 0; v < 90; v++) {
    cCtx.strokeStyle = 'rgba(4,5,8,0.72)';
    bCtx.strokeStyle = 'rgba(10,10,10,0.9)';
    cCtx.lineWidth = 1.5 + rand() * 3;
    bCtx.lineWidth = cCtx.lineWidth;
    let vx = rand() * S, vy = rand() * S;
    cCtx.beginPath(); bCtx.beginPath();
    cCtx.moveTo(vx, vy); bCtx.moveTo(vx, vy);
    for (let s = 0; s < 5; s++) {
      vx += (rand() - 0.5) * 90; vy += (rand() - 0.5) * 40;
      cCtx.lineTo(vx, vy); bCtx.lineTo(vx, vy);
    }
    cCtx.stroke(); bCtx.stroke();
  }
  const map = new THREE.CanvasTexture(colCan);
  map.wrapS = map.wrapT = THREE.RepeatWrapping; map.repeat.set(6, 18); map.colorSpace = THREE.SRGBColorSpace;
  const bump = new THREE.CanvasTexture(bmpCan);
  bump.wrapS = bump.wrapT = THREE.RepeatWrapping; bump.repeat.set(6, 18);
  return { map, bump };
}
const rockTex = makeRockTextures();

// =========================================================================
// BUILD TRUE 3D ORGANIC ROCKY TUNNEL (Camera Flies INSIDE It!)
// =========================================================================
const tunnelCurve = new THREE.CatmullRomCurve3([
  new THREE.Vector3(0.0, 0.0, 2.0),
  new THREE.Vector3(0.35, -0.35, -14.0),
  new THREE.Vector3(-0.65, -0.95, -30.0),
  new THREE.Vector3(0.25, -1.65, -48.0),
  new THREE.Vector3(0.0, -2.10, -64.0),
]);

// Displaced organic rocky tunnel shell (Inside faces visible via BackSide!)
const tunnelGeo = new THREE.TubeGeometry(tunnelCurve, 130, 3.15, 22, false);
const posAttr = tunnelGeo.attributes.position;
for (let i = 0; i < posAttr.count; i++) {
  const vx = posAttr.getX(i), vy = posAttr.getY(i), vz = posAttr.getZ(i);
  const n = Math.sin(vx * 2.7 + vz * 0.9) * 0.24 + Math.cos(vy * 3.1 - vz * 1.3) * 0.20 + Math.sin(vz * 2.4 + vx * 1.8) * 0.14;
  // Flatten the tunnel floor slightly so rails sit naturally
  const centerU = clamp((2.0 - vz) / 66.0, 0, 1);
  const cPt = tunnelCurve.getPoint(centerU);
  const relY = vy - cPt.y;
  if (relY < -1.85) {
    posAttr.setY(i, cPt.y - 1.95 + n * 0.12);
  } else {
    const dirX = vx - cPt.x, dirY = vy - cPt.y;
    const mag = Math.max(0.1, Math.hypot(dirX, dirY));
    posAttr.setX(i, vx + (dirX / mag) * n);
    posAttr.setY(i, vy + (dirY / mag) * n);
  }
}
tunnelGeo.computeVertexNormals();

const rockMat = new THREE.MeshStandardMaterial({
  map: rockTex.map,
  bumpMap: rockTex.bump,
  bumpScale: 0.42,
  roughness: 0.84,
  metalness: 0.14,
  side: THREE.BackSide,
});
scene.add(new THREE.Mesh(tunnelGeo, rockMat));

// Wet reflective dark coal-water floor strip + Steel Mine-Cart Rails + Wooden Sleepers!
const rustSteel = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.85, roughness: 0.35 });
const woodMat = new THREE.MeshStandardMaterial({ color: 0x2d2118, roughness: 0.92, metalness: 0.04 });
const railOffsetL = [], railOffsetR = [];

for (let i = 0; i <= 54; i++) {
  const u = i / 54;
  const pt = tunnelCurve.getPoint(u);
  const tan = tunnelCurve.getTangent(u).normalize();
  const right = new THREE.Vector3().crossVectors(tan, new THREE.Vector3(0, 1, 0)).normalize();
  const floorPt = pt.clone().add(new THREE.Vector3(0, -1.88, 0));

  railOffsetL.push(floorPt.clone().addScaledVector(right, -0.78).add(new THREE.Vector3(0, 0.08, 0)));
  railOffsetR.push(floorPt.clone().addScaledVector(right, 0.78).add(new THREE.Vector3(0, 0.08, 0)));

  // Wooden railway sleeper tie
  const tie = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.10, 0.24), woodMat);
  tie.position.copy(floorPt);
  tie.lookAt(floorPt.clone().add(tan));
  scene.add(tie);
}
for (const pts of [railOffsetL, railOffsetR]) {
  const rCurve = new THREE.CatmullRomCurve3(pts);
  scene.add(new THREE.Mesh(new THREE.TubeGeometry(rCurve, 72, 0.055, 8, false), rustSteel));
}

// Heavy Steel Arched Tunnel Ribs + Overhead Ventilation Duct + Hanging Cage Lamps with Volumetric Cones!
const ductMat = new THREE.MeshStandardMaterial({
  color: MODE === 'rescue_bypass' ? 0x0f766e : 0x334155,
  emissive: MODE === 'rescue_bypass' ? new THREE.Color(0x10b981) : new THREE.Color(0x000000),
  emissiveIntensity: MODE === 'rescue_bypass' ? 0.55 : 0.0,
  metalness: 0.72,
  roughness: 0.32,
});
const ductPts = [];
for (let i = 0; i <= 36; i++) {
  const pt = tunnelCurve.getPoint(i / 36);
  ductPts.push(pt.clone().add(new THREE.Vector3(1.55, 1.55, 0)));
}
scene.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(ductPts), 64, 0.36, 12, false), ductMat));

const lamps = [];
for (let i = 1; i <= 15; i++) {
  const u = i / 16;
  const pt = tunnelCurve.getPoint(u);
  const tan = tunnelCurve.getTangent(u).normalize();

  // Steel Rib Arch framing the tunnel ceiling & walls
  const rib = new THREE.Mesh(new THREE.TorusGeometry(2.86, 0.11, 8, 20, Math.PI * 1.18), rustSteel);
  rib.position.copy(pt).add(new THREE.Vector3(0, -0.25, 0));
  rib.rotation.z = -Math.PI * 0.09;
  const qLook = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), tan);
  rib.quaternion.premultiply(qLook);
  scene.add(rib);

  // Every 2nd rib has a real industrial hanging mine lamp + volumetric light cone!
  if (i % 2 === 0) {
    const lCol = MODE === 'rescue_bypass' ? 0x10b981 : (i >= 12 ? 0xef4444 : 0xffb347);
    const lPos = pt.clone().add(new THREE.Vector3(0, 2.15, 0));
    const bulb = new THREE.Mesh(
      new THREE.SphereGeometry(0.14, 12, 10),
      new THREE.MeshBasicMaterial({ color: lCol })
    );
    bulb.position.copy(lPos);
    scene.add(bulb);

    // Soft additive volumetric dust-light cone under each lamp!
    const cone = new THREE.Mesh(
      new THREE.ConeGeometry(1.75, 4.1, 18, 1, true),
      new THREE.MeshBasicMaterial({
        color: lCol,
        transparent: true,
        opacity: 0.11,
        side: THREE.DoubleSide,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      })
    );
    cone.position.copy(lPos).add(new THREE.Vector3(0, -2.05, 0));
    scene.add(cone);

    const pLight = new THREE.PointLight(lCol, 14, 15, 1.6);
    pLight.position.copy(lPos).add(new THREE.Vector3(0, -0.35, 0));
    scene.add(pLight);
    lamps.push({ pLight, cone, baseI: 14, seed: i * 1.9 });
  }
}

// First-Person Miner Headlamp Attached Directly to Camera!
const headLamp = new THREE.SpotLight(0xfff4e0, 48, 36, Math.PI * 0.28, 0.55, 1.3);
const headTarget = new THREE.Object3D();
scene.add(headLamp);
scene.add(headTarget);
headLamp.target = headTarget;
scene.add(new THREE.AmbientLight(0x28364d, 0.85));

// =========================================================================
// FLOATING 3D DUST MOTES & VOLUMETRIC GAS/OXYGEN STREAM PARTICLES
// =========================================================================
const dustCount = 420;
const dustPos = new Float32Array(dustCount * 3);
for (let i = 0; i < dustCount; i++) {
  const u = rand();
  const pt = tunnelCurve.getPoint(u);
  dustPos[i * 3] = pt.x + (rand() - 0.5) * 4.8;
  dustPos[i * 3 + 1] = pt.y + (rand() - 0.5) * 3.4;
  dustPos[i * 3 + 2] = pt.z + (rand() - 0.5) * 3.0;
}
const dustGeo = new THREE.BufferGeometry();
dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
const dustMat = new THREE.PointsMaterial({
  color: MODE === 'rescue_bypass' ? 0x67e8f9 : (MODE === 'blast_impact' ? 0xfdba74 : 0xffe8b6),
  size: 0.085,
  transparent: true,
  opacity: 0.72,
  blending: THREE.AdditiveBlending,
  depthWrite: false,
});
const dustPoints = new THREE.Points(dustGeo, dustMat);
scene.add(dustPoints);

// =========================================================================
// DEEP TUNNEL FOCAL EVENT (Collapse Wall / Blast Fireball / Rescue Bypass Light!)
// =========================================================================
const endPt = tunnelCurve.getPoint(0.76);
const collapseGroup = new THREE.Group();
collapseGroup.position.copy(endPt);

// Jagged 3D Rockfall Boulders blocking the deep shaft
const boulderMat = new THREE.MeshStandardMaterial({ map: rockTex.map, bumpMap: rockTex.bump, bumpScale: 0.5, color: 0x3b332d, roughness: 0.9 });
const boulders = [];
for (let b = 0; b < 24; b++) {
  const r = 0.45 + rand() * 0.72;
  const rk = new THREE.Mesh(new THREE.DodecahedronGeometry(r, 1), boulderMat);
  const bx = (rand() - 0.5) * 4.4;
  const by = -1.6 + rand() * 3.2;
  const bz = (rand() - 0.5) * 3.2;
  rk.position.set(bx, by, bz);
  rk.rotation.set(rand() * 3, rand() * 3, rand() * 3);
  rk.userData = { targetY: by, startY: by + 3.8 };
  collapseGroup.add(rk);
  boulders.push(rk);
}
scene.add(collapseGroup);

// Blast Fireball & Shockwave Ring (Mode: blast_impact)
const blastCore = new THREE.Mesh(
  new THREE.SphereGeometry(1.4, 24, 18),
  new THREE.MeshBasicMaterial({ color: 0xff6b1a, transparent: true, opacity: 0.0, blending: THREE.AdditiveBlending, depthWrite: false })
);
blastCore.position.copy(endPt).add(new THREE.Vector3(0, 0.2, -2.5));
scene.add(blastCore);
const blastLight = new THREE.PointLight(0xff5500, 0, 45, 1.2);
blastLight.position.copy(blastCore.position);
scene.add(blastLight);

// Glowing Rescue Bypass Portal & Oxygen Stream (Mode: rescue_bypass)
const bypassPortal = new THREE.Mesh(
  new THREE.TorusGeometry(1.65, 0.14, 14, 36),
  new THREE.MeshBasicMaterial({ color: 0x10b981, transparent: true, opacity: 0.9 })
);
bypassPortal.position.copy(endPt).add(new THREE.Vector3(0.4, 0.1, 2.2));
bypassPortal.visible = (MODE === 'rescue_bypass');
scene.add(bypassPortal);
if (MODE === 'rescue_bypass') {
  collapseGroup.position.x -= 2.4; // Move rockfall to left side so glowing green rescue bypass opens on right!
  const safeGlow = new THREE.PointLight(0x10b981, 36, 28, 1.3);
  safeGlow.position.copy(bypassPortal.position);
  scene.add(safeGlow);
}

// =========================================================================
// RENDER AT TIME t (TRUE FIRST-PERSON IMMERSIVE CAMERA RIDE!)
// =========================================================================
function renderAt(t) {
  const u = clamp(t / Math.max(0.5, DUR));

  // First-person camera flies smoothly INSIDE the tunnel toward the deep zone!
  const travelU = lerp(0.04, 0.56, smooth(0.0, 1.0, u));
  const camPt = tunnelCurve.getPoint(travelU);
  const lookPt = tunnelCurve.getPoint(Math.min(0.95, travelU + 0.18));

  // Natural handheld documentary breathing + blast camera shake!
  let shakeX = Math.sin(t * 2.8) * 0.055;
  let shakeY = Math.cos(t * 3.6) * 0.045;

  if (MODE === 'blast_impact') {
    const bHit = smooth(0.28, 0.42, u);
    const bDecay = 1.0 - smooth(0.42, 0.85, u);
    const intensity = bHit * bDecay;
    shakeX += Math.sin(t * 48) * 0.32 * intensity;
    shakeY += Math.cos(t * 53) * 0.26 * intensity;

    blastCore.scale.setScalar(0.5 + bHit * 4.2);
    blastCore.material.opacity = 0.72 * intensity;
    blastLight.intensity = 160 * intensity;

    boulders.forEach((rk) => {
      const drop = smooth(0.32, 0.62, u);
      rk.position.y = lerp(rk.userData.startY, rk.userData.targetY, drop);
    });
  } else {
    boulders.forEach((rk) => { rk.position.y = rk.userData.targetY; });
  }

  camera.position.set(camPt.x + shakeX, camPt.y - 0.18 + shakeY, camPt.z);
  camera.lookAt(lookPt.x, lookPt.y - 0.25, lookPt.z);

  // Aim miner headlamp slightly ahead in the tunnel
  headLamp.position.copy(camera.position).add(new THREE.Vector3(0.22, 0.28, 0.1));
  headTarget.position.copy(lookPt);

  // Realistic subtle electrical flicker on mine lamps
  lamps.forEach((lp) => {
    const flick = 0.84 + 0.16 * Math.sin(t * 11 + lp.seed) * Math.cos(t * 4.3);
    lp.pLight.intensity = lp.baseI * flick;
    lp.cone.material.opacity = 0.10 * flick;
  });

  // Drift dust motes gently through the air
  dustPoints.position.z = (t * 1.4) % 4.0;
  dustPoints.position.y = Math.sin(t * 0.9) * 0.15;

  if (MODE === 'rescue_bypass') {
    bypassPortal.rotation.z = t * 1.1;
  }

  renderer.render(scene, camera);

  // Live Depth Meter + Sequential Bottom Callout Pill
  const meters = Math.round(lerp(180, 1190, u));
  depthVal.textContent = `-${meters}M`;

  const stepIdx = Math.min(steps.length - 1, Math.floor(u * steps.length));
  const curStep = steps[stepIdx];
  const localU = (u * steps.length) - stepIdx;
  const pillAlpha = smooth(0.0, 0.18, localU) * (1.0 - smooth(0.88, 1.0, localU) * 0.25);
  const cleanTag = String(curStep.tag || `STAGE ${stepIdx + 1}`).replace(/^0?\d+\s*[-:.]?\s*/, '').trim() || `STAGE ${stepIdx + 1}`;
  cbBadge.textContent = cleanTag.toUpperCase();
  cbTxt.textContent = String(curStep.text || '').toUpperCase();
  cbEl.style.opacity = String(pillAlpha);
  cbEl.style.transform = `translateY(${(1 - pillAlpha) * 16}px)`;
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


def render_immersive_3d_pov(
    mode: str,
    title: str,
    steps: List[Dict],
    out_mp4: Path,
    eyebrow: str = "3D POV SIMULATION",
    mood: str = "amber_story",
    duration_sec: float = 4.8,
) -> Tuple[bool, str]:
    norm_mode = (mode or "underground_shaft").replace("3d_", "").strip().lower()
    if norm_mode not in ("underground_shaft", "blast_impact", "rescue_bypass"):
        norm_mode = "underground_shaft"
    accent, sec = MOOD_ACCENTS.get(mood, ("#F59E0B", "#38BDF8"))
    clean_steps = []
    for i, st in enumerate((steps or [])[:3]):
        if isinstance(st, dict):
            clean_steps.append({
                "tag": _clean_tag(str(st.get("tag") or ""), f"ZONE 0{i+1}"),
                "text": str(st.get("text") or st.get("label") or f"Detail {i+1}")[:30],
            })
    while len(clean_steps) < 3:
        clean_steps.append({"tag": f"ZONE 0{len(clean_steps)+1}", "text": "DEEP TUNNEL SECTION"})
    spec = {
        "mode": norm_mode,
        "eyebrow": (eyebrow or "3D POV SIMULATION")[:28],
        "title": (title or "INSIDE THE TUNNEL")[:32],
        "steps": clean_steps,
        "accent": accent,
        "secondary": sec,
    }
    return _render_hyperframes_template(IMMERSIVE_POV_HTML, spec, duration_sec, out_mp4, three=True)