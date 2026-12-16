"""
V3.5 Universal Three.js + GSAP + HyperFrames Explainer Engine
Renders butter-smooth 1080x1920 @ 30fps zero-B-frame CFR MP4 explainers in ~10-18s:
  1. render_threejs_world_corridor     : Natural Earth 1:10m + NOAA ETOPO1 relief 3D tilted map + elevated glowing route + camera fly-over
  2. render_threejs_mechanism_breakdown: Three.js PBR RoomEnvironment exploding 3D stack + 3D-tracked SVG elbow leader lines
  3. render_gsap_dark_graph            : Dark-mode GSAP tip-tracking spline graph + live counter
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .config import ROOT_DIR

KIT_ROOT = ROOT_DIR / "external_kits" / "claude-animation-skills"
KIT_DIR = KIT_ROOT / "kit"
VOX_WORLD_JSON = KIT_ROOT / "skills" / "vox" / "world.json"
GRAPH_BUILD_PY = KIT_ROOT / "skills" / "graph" / "build.py"

MOOD_ACCENTS = {
    "cyan_tech": ("#38BDF8", "#FACC15"),
    "gold_geo": ("#F59E0B", "#38BDF8"),
    "emerald_finance": ("#10B981", "#FACC15"),
    "amber_story": ("#FB923C", "#FDE047"),
}

PLACE_LATLON: Dict[str, Tuple[float, float]] = {
    "INDIA": (21.5, 78.96), "NEW DELHI": (28.61, 77.21), "MUMBAI": (19.08, 72.88),
    "BENGALURU": (12.97, 77.59), "ASANSOL": (23.68, 86.95), "WEST BENGAL": (23.5, 87.3), "KOLKATA": (22.57, 88.36), "RANIGANJ": (23.62, 87.13), "JHARKHAND": (23.61, 85.28), "DELHI": (28.61, 77.21), "BIHAR": (25.6, 85.1), "USA": (38.9, -96.5), "UNITED STATES": (38.9, -96.5),
    "US": (38.9, -96.5), "WASHINGTON": (38.9, -77.03), "MIAMI": (25.76, -80.19),
    "CHINA": (35.86, 104.2), "BEIJING": (39.9, 116.4), "TAIWAN": (23.7, 121.0),
    "JAPAN": (36.2, 138.25), "SOUTH KOREA": (35.91, 127.77), "RUSSIA": (61.5, 95.0),
    "IRAN": (32.43, 53.69), "HORMUZ": (26.56, 56.25), "STRAIT OF HORMUZ": (26.56, 56.25),
    "OMAN": (23.59, 58.38),
    "MUSCAT": (23.59, 58.38),
    "PERSIAN GULF": (26.0, 52.0),
    "DUBAI": (25.2, 55.27),
    "QATAR": (25.29, 51.53),
    "BAHRAIN": (26.07, 50.56),
    "KUWAIT": (29.38, 47.98),
    "SAUDI": (23.88, 45.08),
    "YEMEN": (15.55, 48.52),
    "SUEZ CANAL": (30.58, 32.27),
    "GAZA": (31.5, 34.47),
    "IRAQ": (33.22, 43.68),
    "TURKEY": (38.96, 35.24),
    "MALACCA": (2.5, 101.2),
    "SOUTH CHINA SEA": (12.0, 113.0),
    "BANGLADESH": (23.68, 90.36),
    "INDONESIA": (-0.79, 113.92),
    "KOREA": (35.91, 127.77),
    "UAE": (23.42, 53.85), "SAUDI ARABIA": (23.88, 45.08), "ISRAEL": (31.05, 34.85),
    "EUROPE": (50.1, 10.2), "UK": (54.0, -2.0), "GERMANY": (51.1, 10.4),
    "FRANCE": (46.2, 2.2), "PAKISTAN": (30.37, 69.35), "SINGAPORE": (1.35, 103.82),
    "AUSTRALIA": (-25.27, 133.77), "BRAZIL": (-14.23, -51.92), "CANADA": (56.13, -106.35),
    "UKRAINE": (48.38, 31.17), "RED SEA": (20.28, 38.51), "SUEZ": (30.58, 32.27),
}


def lookup_latlon(name: str, fallback: Tuple[float, float] = (21.5, 78.96)) -> Tuple[float, float]:
    k = (name or "").strip().upper()
    if k in PLACE_LATLON:
        return PLACE_LATLON[k]
    for key, val in PLACE_LATLON.items():
        if key in k or k in key:
            return val
    return fallback


def _find_ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    from v2_studio.voice_engine import find_ffmpeg
    return find_ffmpeg()


def _transcode_cfr30(src_mp4: Path, dst_mp4: Path) -> bool:
    """Normalize HyperFrames MP4 to Remotion-proof 1080x1920 30fps zero-B-frame CFR."""
    ff = _find_ffmpeg()
    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ff, "-y", "-i", str(src_mp4),
        "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=#060B14,fps=30,format=yuv420p",
        "-r", "30", "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-g", "15", "-keyint_min", "15", "-bf", "0",
        "-video_track_timescale", "30000", "-movflags", "+faststart",
        str(dst_mp4),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    return r.returncode == 0 and dst_mp4.is_file() and dst_mp4.stat().st_size > 40_000


def _render_hyperframes_template(template_html: str, spec: Dict, duration_sec: float, out_mp4: Path, three: bool = True) -> Tuple[bool, str]:
    if not (KIT_DIR / "anim.py").is_file() or not (KIT_DIR / "vendor" / "gsap.min.js").is_file():
        return False, "kit_not_installed"
    if str(KIT_DIR) not in sys.path:
        sys.path.insert(0, str(KIT_DIR))
    import anim  # type: ignore

    tmp_dir = Path(tempfile.mkdtemp(prefix="v35_hf_"))
    try:
        tmpl_p = tmp_dir / "template.html"
        tmpl_p.write_text(template_html, encoding="utf-8")
        work_dir = tmp_dir / "work"
        raw_mp4 = tmp_dir / "raw.mp4"
        anim.prepare(tmpl_p, spec, duration_sec, work_dir, three=three)
        r = anim.hyperframes("render", work_dir, "-o", raw_mp4, "--fps", 30, "-q", "high")
        if not raw_mp4.is_file() or raw_mp4.stat().st_size < 30_000:
            err = (r.stderr or r.stdout or "unknown")[-350:]
            return False, f"hf_fail:{err}"
        if not _transcode_cfr30(raw_mp4, out_mp4):
            return False, "cfr_transcode_fail"
        return True, "threejs_gsap_hf"
    except Exception as exc:
        return False, f"hf_exc:{str(exc)[:120]}"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# =========================================================================
# TEMPLATE A: 3D WORLD CORRIDOR MAP (Natural Earth + NOAA Relief + 3D Arc + Fly-Over)
# =========================================================================
WORLD_CORRIDOR_HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>
@font-face{font-family:'Archivo Black';font-weight:400;src:url(fonts/archivo-black-400-normal.woff2) format('woff2')}
@font-face{font-family:'Inter Tight';font-weight:800;src:url(fonts/inter-tight-latin-800-normal.woff2) format('woff2')}
@font-face{font-family:'JetBrains Mono';font-weight:500;src:url(fonts/jetbrains-mono-latin-500-normal.woff2) format('woff2')}
*{margin:0;padding:0;box-sizing:border-box}
html,body,#root{width:1080px;height:1920px;overflow:hidden;background:#050A14}
#c{position:absolute;inset:0;width:1080px;height:1920px;display:block}
#hud{position:absolute;inset:0;pointer-events:none}
.hdr{position:absolute;top:110px;left:60px;right:60px}
.eyebrow{display:inline-flex;align-items:center;gap:10px;padding:8px 18px;border-radius:999px;background:rgba(8,15,28,0.86);border:1.5px solid var(--accent-soft);font-family:'JetBrains Mono',monospace;font-size:19px;letter-spacing:2px;color:var(--accent);text-transform:uppercase;margin-bottom:14px}
.dot{width:9px;height:9px;border-radius:99px;background:var(--accent);box-shadow:0 0 12px var(--accent)}
.title{font-family:'Archivo Black',sans-serif;font-size:56px;line-height:1.06;letter-spacing:1px;color:#F8FAFC;text-transform:uppercase;text-shadow:0 8px 30px rgba(0,0,0,0.85)}
.pin-tag{position:absolute;transform:translate(-50%,-100%);padding:10px 20px;border-radius:12px;background:rgba(6,11,22,0.94);border:2px solid var(--pin-col);color:#F8FAFC;font-family:'Inter Tight',sans-serif;font-weight:800;font-size:26px;letter-spacing:1.4px;text-transform:uppercase;white-space:nowrap;box-shadow:0 12px 32px rgba(0,0,0,0.75);opacity:0}
.mid-badge{position:absolute;transform:translate(-50%,-50%);padding:12px 24px;border-radius:14px;background:var(--accent);color:#04101C;font-family:'Archivo Black',sans-serif;font-size:28px;letter-spacing:1px;text-transform:uppercase;white-space:nowrap;box-shadow:0 14px 38px rgba(0,0,0,0.75);opacity:0}
.vignette{position:absolute;inset:0;background:linear-gradient(180deg,rgba(5,10,20,0.78) 0%,rgba(5,10,20,0.06) 24%,rgba(5,10,20,0.0) 60%,rgba(5,10,20,0.90) 100%)}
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
<div id="hud">
  <div class="hdr" id="hdr">
    <div class="eyebrow"><span class="dot"></span><span id="eyebrowTxt">3D GEOPOLITICAL CORRIDOR</span></div>
    <div class="title" id="titleTxt">GLOBAL CORRIDOR</div>
  </div>
  <div class="pin-tag" id="tagA">ORIGIN</div>
  <div class="pin-tag" id="tagB">DEST</div>
  <div class="mid-badge" id="midBadge">CORRIDOR</div>
</div>
<script type="module">
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const SPEC = __SPEC__;
const DUR = __DURATION__;
const W = 1080, H = 1920;
const ACCENT = SPEC.accent || '#38BDF8';
const SEC = SPEC.secondary || '#FACC15';

document.documentElement.style.setProperty('--accent', ACCENT);
document.documentElement.style.setProperty('--accent-soft', ACCENT + '55');
document.getElementById('eyebrowTxt').textContent = (SPEC.eyebrow || '3D GEO CORRIDOR').toUpperCase();
document.getElementById('titleTxt').textContent = (SPEC.title || `${SPEC.from_name} → ${SPEC.to_name}`).toUpperCase();
const tagA = document.getElementById('tagA');
const tagB = document.getElementById('tagB');
const midBadge = document.getElementById('midBadge');
tagA.textContent = (SPEC.from_name || 'INDIA').toUpperCase();
tagB.textContent = (SPEC.to_name || 'USA').toUpperCase();
tagA.style.setProperty('--pin-col', ACCENT);
tagB.style.setProperty('--pin-col', SEC);
midBadge.textContent = (SPEC.badge || `${SPEC.from_name} ↔ ${SPEC.to_name}`).toUpperCase().slice(0, 26);

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, k) => a + (b - a) * k;
const smooth = (a, b, x) => { const t = clamp((x - a) / Math.max(1e-4, b - a)); return t * t * (3 - 2 * t); };

const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setSize(W, H, false);
renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.16;

const scene = new THREE.Scene();
scene.background = new THREE.Color('#050A14');
scene.fog = new THREE.FogExp2('#050A14', 0.008);

const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const camera = new THREE.PerspectiveCamera(46, W / H, 0.1, 220);
scene.add(new THREE.AmbientLight(0x88b4e6, 0.75));
const keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
keyLight.position.set(12, 32, 16);
scene.add(keyLight);
const rimLight = new THREE.DirectionalLight(new THREE.Color(ACCENT), 1.4);
rimLight.position.set(-16, 14, -12);
scene.add(rimLight);

// Natural Earth 1:10m + NOAA ETOPO1 Relief Canvas Texture (2048x1024)
const TW = 2048, TH = 1024;
const mapCan = document.createElement('canvas');
mapCan.width = TW; mapCan.height = TH;
const ctx = mapCan.getContext('2d');

ctx.fillStyle = '#071121';
ctx.fillRect(0, 0, TW, TH);

ctx.strokeStyle = 'rgba(56, 189, 248, 0.12)';
ctx.lineWidth = 1.2;
for (let lon = -180; lon <= 180; lon += 15) {
  const gx = ((lon + 180) / 360) * TW;
  ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, TH); ctx.stroke();
}
for (let lat = -75; lat <= 75; lat += 15) {
  const gy = ((90 - lat) / 180) * TH;
  ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(TW, gy); ctx.stroke();
}

const drawPolyList = (polys, fill, stroke, lw) => {
  ctx.beginPath();
  for (const ring of (polys || [])) {
    if (!ring || ring.length < 6) continue;
    let prevLon = ring[0] / 100;
    ctx.moveTo(((prevLon + 180) / 360) * TW, ((90 - ring[1] / 100) / 180) * TH);
    for (let i = 2; i < ring.length; i += 2) {
      const lon = ring[i] / 100, lat = ring[i + 1] / 100;
      const x = ((lon + 180) / 360) * TW;
      const y = ((90 - lat) / 180) * TH;
      if (Math.abs(lon - prevLon) > 180) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
      prevLon = lon;
    }
    ctx.closePath();
  }
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
};

const world = SPEC.world || {};
if (world.relief) {
  const img = await new Promise((resolve) => {
    const im = new Image();
    im.onload = () => resolve(im);
    im.onerror = () => resolve(null);
    im.src = 'data:image/jpeg;base64,' + world.relief;
  });
  ctx.save();
  drawPolyList(world.land, '#1B3052', null, 0);
  if (img) {
    ctx.clip();
    ctx.globalAlpha = 0.36;
    ctx.globalCompositeOperation = 'overlay';
    ctx.drawImage(img, 0, 0, TW, TH);
  }
  ctx.restore();
} else {
  drawPolyList(world.land, '#1B3052', null, 0);
}
drawPolyList(world.holes, '#071121', null, 0);
drawPolyList(world.lakes, '#0A182D', 'rgba(56,189,248,0.25)', 1.0);
drawPolyList(world.land, null, ACCENT + '99', 2.0);

const mapTex = new THREE.CanvasTexture(mapCan);
mapTex.anisotropy = 8;
mapTex.colorSpace = THREE.SRGBColorSpace;

const mapMat = new THREE.MeshStandardMaterial({ map: mapTex, roughness: 0.60, metalness: 0.16 });
for (const ox of [-36, 0, 36]) {
  const pl = new THREE.Mesh(new THREE.PlaneGeometry(36, 18), mapMat);
  pl.rotation.x = -Math.PI / 2;
  pl.position.set(ox, 0, 0);
  scene.add(pl);
}

// Exact shortest-path 3D coordinates (x = lon/10, z = -lat/10)
let [lat1, lon1] = SPEC.from_ll || [21.5, 78.96];
let [lat2, lon2] = SPEC.to_ll || [38.9, -96.5];
if (lon2 - lon1 > 180) lon2 -= 360;
else if (lon2 - lon1 < -180) lon2 += 360;

const pA = new THREE.Vector3(lon1 / 10, 0.05, -lat1 / 10);
const pB = new THREE.Vector3(lon2 / 10, 0.05, -lat2 / 10);
const distAB = Math.max(2.0, pA.distanceTo(pB));
const kScale = clamp(distAB / 9.0, 0.9, 2.3);
const arcHeight = Math.max(1.8, Math.min(6.4, distAB * 0.30));
const pMid = pA.clone().lerp(pB, 0.5).add(new THREE.Vector3(0, arcHeight, 0));

const curve = new THREE.QuadraticBezierCurve3(pA, pMid, pB);
const tubeGeo = new THREE.TubeGeometry(curve, 96, 0.085 * kScale, 12, false);
const totalIndices = tubeGeo.index ? tubeGeo.index.count : tubeGeo.attributes.position.count;
const tubeMat = new THREE.MeshStandardMaterial({
  color: new THREE.Color(ACCENT),
  emissive: new THREE.Color(ACCENT),
  emissiveIntensity: 2.0,
  roughness: 0.2,
  metalness: 0.3,
});
scene.add(new THREE.Mesh(tubeGeo, tubeMat));

const shadowPts = curve.getPoints(64).map(v => new THREE.Vector3(v.x, 0.03, v.z));
scene.add(new THREE.Line(
  new THREE.BufferGeometry().setFromPoints(shadowPts),
  new THREE.LineBasicMaterial({ color: new THREE.Color(ACCENT), transparent: true, opacity: 0.40 })
));

const tipOrb = new THREE.Mesh(
  new THREE.SphereGeometry(0.20 * kScale, 20, 16),
  new THREE.MeshBasicMaterial({ color: new THREE.Color(SEC) })
);
scene.add(tipOrb);

function makePin(pos, hexCol) {
  const g = new THREE.Group();
  g.position.copy(pos);
  const col = new THREE.Color(hexCol);
  const stem = new THREE.Mesh(
    new THREE.CylinderGeometry(0.05 * kScale, 0.02 * kScale, 0.95 * kScale, 16),
    new THREE.MeshStandardMaterial({ color: col, emissive: col, emissiveIntensity: 1.0 })
  );
  stem.position.y = 0.48 * kScale;
  g.add(stem);
  const head = new THREE.Mesh(
    new THREE.SphereGeometry(0.22 * kScale, 24, 20),
    new THREE.MeshStandardMaterial({ color: col, emissive: col, emissiveIntensity: 1.5, metalness: 0.4, roughness: 0.2 })
  );
  head.position.y = 1.02 * kScale;
  g.add(head);
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(0.32 * kScale, 0.46 * kScale, 32),
    new THREE.MeshBasicMaterial({ color: col, side: THREE.DoubleSide, transparent: true, opacity: 0.85 })
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.04;
  g.add(ring);
  scene.add(g);
  return { g, ring };
}
const pinA = makePin(pA, ACCENT);
const pinB = makePin(pB, SEC);

const proj2D = (v3) => {
  const p = v3.clone().project(camera);
  return [((p.x + 1) * 0.5) * W, ((1 - p.y) * 0.5) * H];
};

// Exact 9:16 portrait horizontal-FOV framing math so BOTH pins fit cleanly inside screen!
const dx = Math.abs(pB.x - pA.x);
const dz = Math.abs(pB.z - pA.z);
const fullDist = clamp(Math.max(dx * 2.65, dz * 1.85) + 5.5, 11.5, 54.0);
const closeDist = clamp(fullDist * 0.42, 7.5, 22.0);
const midGround = pA.clone().lerp(pB, 0.5);

function renderAt(t) {
  const u = clamp(t / Math.max(0.5, DUR));
  const pinAScale = smooth(0.02, 0.16, u);
  const arcProg = smooth(0.14, 0.72, u);
  const pinBScale = smooth(0.64, 0.80, u);

  pinA.g.scale.setScalar(Math.max(0.001, pinAScale));
  pinB.g.scale.setScalar(Math.max(0.001, pinBScale));
  const pulse = 1.0 + ((t * 1.35) % 1.0) * 1.9;
  pinA.ring.scale.setScalar(pulse);
  pinA.ring.material.opacity = (1.0 - ((t * 1.35) % 1.0)) * 0.80 * pinAScale;
  pinB.ring.scale.setScalar(pulse);
  pinB.ring.material.opacity = (1.0 - ((t * 1.35) % 1.0)) * 0.80 * pinBScale;

  tubeGeo.setDrawRange(0, Math.floor(totalIndices * arcProg));
  const tipPos = curve.getPoint(Math.max(0.001, arcProg));
  tipOrb.position.copy(tipPos);
  tipOrb.visible = arcProg > 0.02 && arcProg < 0.99;

  const flyTrack = smooth(0.14, 0.72, u);
  const pullBack = smooth(0.48, 0.94, u);
  const lookTgt = new THREE.Vector3().lerpVectors(pA, pB, flyTrack * 0.78).lerp(midGround, pullBack);
  const camDist = lerp(closeDist, fullDist, smooth(0.12, 0.90, u));
  const elev = lerp(0.88, 1.08, pullBack);
  const az = lerp(-0.14, 0.12, u);

  camera.position.set(
    lookTgt.x + Math.sin(az) * camDist * 0.45,
    Math.sin(elev) * camDist,
    lookTgt.z + Math.cos(elev) * camDist * 1.05
  );
  camera.lookAt(lookTgt.x, 0.4 * kScale, lookTgt.z);
  camera.updateMatrixWorld();

  renderer.render(scene, camera);

  const [ax, ay] = proj2D(pA.clone().add(new THREE.Vector3(0, 1.45 * kScale, 0)));
  tagA.style.left = clamp(ax, 140, 940) + 'px';
  tagA.style.top = clamp(ay, 340, 1320) + 'px';
  tagA.style.opacity = String(pinAScale);

  const [bx, by] = proj2D(pB.clone().add(new THREE.Vector3(0, 1.45 * kScale, 0)));
  tagB.style.left = clamp(bx, 140, 940) + 'px';
  tagB.style.top = clamp(by, 340, 1320) + 'px';
  tagB.style.opacity = String(pinBScale);

  const [mx, my] = proj2D(pMid.clone().add(new THREE.Vector3(0, 0.55 * kScale, 0)));
  midBadge.style.left = clamp(mx, 220, 860) + 'px';
  midBadge.style.top = clamp(my, 380, 1220) + 'px';
  midBadge.style.opacity = String(smooth(0.45, 0.68, u));
}

window.addEventListener('hf-seek', (e) => renderAt(e.detail.time));
renderAt(window.__hfThreeTime || 0);
window.__ready = true; window.__built = true;
</script>
</div>
</body></html>
'''


# =========================================================================
# TEMPLATE B: 3D PBR EXPLODED MECHANISM BREAKDOWN (With 3D-Tracked SVG Leader Lines!)
# =========================================================================
MECHANISM_BREAKDOWN_HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>
@font-face{font-family:'Archivo Black';font-weight:400;src:url(fonts/archivo-black-400-normal.woff2) format('woff2')}
@font-face{font-family:'Inter Tight';font-weight:800;src:url(fonts/inter-tight-latin-800-normal.woff2) format('woff2')}
@font-face{font-family:'JetBrains Mono';font-weight:500;src:url(fonts/jetbrains-mono-latin-500-normal.woff2) format('woff2')}
*{margin:0;padding:0;box-sizing:border-box}
html,body,#root{width:1080px;height:1920px;overflow:hidden;background:#060B14}
#c,#svg{position:absolute;inset:0;width:1080px;height:1920px;display:block}
#hud{position:absolute;inset:0;pointer-events:none}
.hdr{position:absolute;top:110px;left:60px;right:60px}
.eyebrow{display:inline-flex;align-items:center;gap:10px;padding:8px 18px;border-radius:999px;background:rgba(10,18,34,0.86);border:1.5px solid var(--accent-soft);font-family:'JetBrains Mono',monospace;font-size:19px;letter-spacing:2px;color:var(--accent);text-transform:uppercase;margin-bottom:14px}
.dot{width:9px;height:9px;border-radius:99px;background:var(--accent);box-shadow:0 0 12px var(--accent)}
.title{font-family:'Archivo Black',sans-serif;font-size:56px;line-height:1.06;letter-spacing:1px;color:#F8FAFC;text-transform:uppercase}
.lab{position:absolute;width:435px;padding:18px 22px;border-radius:16px;background:rgba(10,19,35,0.94);border:1.5px solid var(--card-border);border-left:6px solid var(--card-col);box-shadow:0 18px 46px rgba(0,0,0,0.72);opacity:0}
.lab-top{display:flex;align-items:center;gap:10px;margin-bottom:6px}
.lab-num{font-family:'JetBrains Mono',monospace;font-size:18px;font-weight:700;padding:3px 9px;border-radius:6px;background:var(--card-col);color:#04101C}
.lab-tag{font-family:'JetBrains Mono',monospace;font-size:17px;letter-spacing:1.6px;color:var(--card-col);text-transform:uppercase}
.lab-txt{font-family:'Inter Tight',sans-serif;font-weight:800;font-size:29px;line-height:1.15;color:#F8FAFC}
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
<svg id="svg" viewBox="0 0 1080 1920"></svg>
<div id="hud">
  <div class="hdr">
    <div class="eyebrow"><span class="dot"></span><span id="eyebrowTxt">3D ARCHITECTURE BREAKDOWN</span></div>
    <div class="title" id="titleTxt">SYSTEM MECHANISM</div>
  </div>
</div>
<script type="module">
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

const SPEC = __SPEC__;
const DUR = __DURATION__;
const W = 1080, H = 1920;
const ACCENT = SPEC.accent || '#38BDF8';
const SEC = SPEC.secondary || '#FACC15';

document.documentElement.style.setProperty('--accent', ACCENT);
document.documentElement.style.setProperty('--accent-soft', ACCENT + '55');
document.getElementById('eyebrowTxt').textContent = (SPEC.eyebrow || '3D SYSTEM BREAKDOWN').toUpperCase();
document.getElementById('titleTxt').textContent = (SPEC.title || 'HOW IT WORKS').toUpperCase();

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, k) => a + (b - a) * k;
const smooth = (a, b, x) => { const t = clamp((x - a) / Math.max(1e-4, b - a)); return t * t * (3 - 2 * t); };

const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setSize(W, H, false);
renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.18;

const scene = new THREE.Scene();
scene.background = new THREE.Color('#060B14');

const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const grid = new THREE.GridHelper(32, 32, new THREE.Color(ACCENT), 0x16243d);
grid.position.y = -4.6;
grid.material.transparent = true;
grid.material.opacity = 0.24;
scene.add(grid);

const camera = new THREE.PerspectiveCamera(38, W / H, 0.1, 120);
scene.add(new THREE.AmbientLight(0x9ec5ff, 0.55));
const keyL = new THREE.DirectionalLight(0xffffff, 2.3);
keyL.position.set(10, 18, 14);
scene.add(keyL);
const rimL = new THREE.DirectionalLight(new THREE.Color(ACCENT), 2.0);
rimL.position.set(-14, 6, -8);
scene.add(rimL);

// Sculpted PBR 3D Stack cleanly framed in left 44% of portrait screen!
const stack = new THREE.Group();
stack.position.set(-2.15, 0.20, 0);
stack.scale.setScalar(0.78);
scene.add(stack);

const matDark = new THREE.MeshStandardMaterial({ color: 0x0d182b, metalness: 0.85, roughness: 0.22 });
const matSlate = new THREE.MeshStandardMaterial({ color: 0x182b47, metalness: 0.78, roughness: 0.24 });
const matAccent = new THREE.MeshStandardMaterial({ color: new THREE.Color(ACCENT), emissive: new THREE.Color(ACCENT), emissiveIntensity: 1.4, metalness: 0.5, roughness: 0.2 });
const matSec = new THREE.MeshStandardMaterial({ color: new THREE.Color(SEC), emissive: new THREE.Color(SEC), emissiveIntensity: 1.5, metalness: 0.5, roughness: 0.2 });
const matGlass = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(ACCENT), transparent: true, opacity: 0.30, roughness: 0.1, metalness: 0.1, transmission: 0.45 });

const layers = [];

const g0 = new THREE.Group();
g0.add(new THREE.Mesh(new RoundedBoxGeometry(4.4, 0.58, 4.4, 5, 0.14), matSlate));
const rim0 = new THREE.Mesh(new THREE.TorusGeometry(1.45, 0.06, 16, 48), matAccent);
rim0.rotation.x = Math.PI / 2; rim0.position.y = 0.34; g0.add(rim0);
const cap0 = new THREE.Mesh(new THREE.CylinderGeometry(0.92, 1.05, 0.34, 32), matDark);
cap0.position.y = 0.42; g0.add(cap0);
const gem0 = new THREE.Mesh(new THREE.OctahedronGeometry(0.44, 0), matAccent);
gem0.position.y = 0.94; g0.add(gem0);
stack.add(g0);
layers.push({ g: g0, baseY: 0.82, expY: 3.35, anchor: new THREE.Vector3(2.2, 0.2, 0.4), col: ACCENT });

const g1 = new THREE.Group();
g1.add(new THREE.Mesh(new RoundedBoxGeometry(4.8, 0.46, 4.8, 5, 0.12), matGlass));
g1.add(new THREE.Mesh(new RoundedBoxGeometry(2.6, 0.54, 2.6, 4, 0.10), matDark));
for (const side of [-1.65, 1.65]) {
  const bar = new THREE.Mesh(new RoundedBoxGeometry(0.18, 0.12, 3.6, 2, 0.04), matAccent);
  bar.position.set(side, 0.24, 0); g1.add(bar);
}
stack.add(g1);
layers.push({ g: g1, baseY: 0.0, expY: 0.0, anchor: new THREE.Vector3(2.4, 0.0, 0.4), col: ACCENT });

const g2 = new THREE.Group();
g2.add(new THREE.Mesh(new RoundedBoxGeometry(5.2, 0.72, 5.2, 5, 0.16), matDark));
const trim2 = new THREE.Mesh(new RoundedBoxGeometry(5.32, 0.10, 5.32, 3, 0.03), matSec);
trim2.position.y = 0.22; g2.add(trim2);
for (const [bx, bz] of [[-1.9,-1.9],[1.9,-1.9],[-1.9,1.9],[1.9,1.9]]) {
  const bolt = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.82, 16), matSec);
  bolt.position.set(bx, 0.05, bz); g2.add(bolt);
}
stack.add(g2);
layers.push({ g: g2, baseY: -0.86, expY: -3.35, anchor: new THREE.Vector3(2.6, 0.1, 0.4), col: SEC });

const rods = [];
for (const [rx, rz] of [[-1.3, 1.3], [1.3, -1.3]]) {
  const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 6.2, 12), matAccent);
  rod.position.set(rx, 0, rz);
  stack.add(rod);
  rods.push(rod);
}
const pulses = [0, 1, 2].map((i) => {
  const sp = new THREE.Mesh(new THREE.SphereGeometry(0.15, 16, 12), new THREE.MeshBasicMaterial({ color: i === 2 ? new THREE.Color(SEC) : new THREE.Color(ACCENT) }));
  stack.add(sp);
  return sp;
});

const steps = (SPEC.steps || [
  { tag: '01 INPUT', text: 'KEY CATALYST' },
  { tag: '02 ENGINE', text: 'CORE MECHANISM' },
  { tag: '03 RESULT', text: 'STRATEGIC IMPACT' },
]).slice(0, 3);

const svg = document.getElementById('svg');
const hud = document.getElementById('hud');
const NS = 'http://www.w3.org/2000/svg';
const lineEls = [], dotEls = [], labEls = [];
const LX = 585;
const LY = [590, 910, 1230];

steps.forEach((st, i) => {
  const col = i === steps.length - 1 ? SEC : ACCENT;
  const pl = document.createElementNS(NS, 'polyline');
  pl.setAttribute('fill', 'none');
  pl.setAttribute('stroke', col);
  pl.setAttribute('stroke-width', '3.5');
  pl.setAttribute('stroke-linecap', 'round');
  pl.setAttribute('stroke-linejoin', 'round');
  svg.appendChild(pl);
  lineEls.push(pl);

  const c = document.createElementNS(NS, 'circle');
  c.setAttribute('r', '8');
  c.setAttribute('fill', col);
  c.setAttribute('stroke', '#060B14');
  c.setAttribute('stroke-width', '3');
  svg.appendChild(c);
  dotEls.push(c);

  const el = document.createElement('div');
  el.className = 'lab';
  el.style.setProperty('--card-col', col);
  el.style.setProperty('--card-border', col + '66');
  const cleanT = String(st.tag || 'STEP').replace(/^0?\d+\s*[-:.]?\s*/, '').trim() || 'STEP';
  el.innerHTML = `<div class="lab-top"><span class="lab-num">0${i + 1}</span><span class="lab-tag">${cleanT.toUpperCase()}</span></div><div class="lab-txt">${(st.text || '').toUpperCase()}</div>`;
  hud.appendChild(el);
  labEls.push(el);
});

const proj = (obj, localPt) => {
  const v = localPt.clone().applyMatrix4(obj.matrixWorld).project(camera);
  return [((v.x + 1) * 0.5) * W, ((1 - v.y) * 0.5) * H];
};

function renderAt(t) {
  const u = clamp(t / Math.max(0.5, DUR));
  const ex = smooth(0.08, 0.36, u);

  layers.forEach((L, idx) => {
    L.g.position.y = lerp(L.baseY, L.expY, ex) + Math.sin(t * 1.8 + idx * 1.4) * 0.06 * ex;
  });
  gem0.rotation.y = t * 1.5;
  gem0.rotation.x = Math.sin(t * 1.2) * 0.3;
  stack.rotation.y = lerp(-0.48, 0.30, u);
  stack.rotation.x = lerp(0.14, 0.04, ex);

  rods.forEach((r) => {
    r.scale.y = Math.max(0.01, ex);
    r.visible = ex > 0.08;
  });
  pulses.forEach((sp, i) => {
    const phase = (t * 0.85 + i * 0.33) % 1.0;
    const xSign = i % 2 === 0 ? -1.3 : 1.3;
    sp.position.set(xSign, lerp(3.1, -3.1, phase), -xSign);
    sp.visible = ex > 0.35;
  });

  const dist = lerp(19.5, 24.5, ex);
  camera.position.set(0.35, lerp(4.2, 5.2, ex), dist);
  camera.lookAt(0.35, 0.0, 0);
  camera.updateMatrixWorld();
  stack.updateMatrixWorld(true);

  renderer.render(scene, camera);

  const trigTimes = [0.24, 0.44, 0.64];
  steps.forEach((st, i) => {
    const L = layers[i];
    const startU = trigTimes[i] ?? 0.25 + i * 0.2;
    const a = smooth(startU, startU + 0.14, u);
    const [ax, ay] = proj(L.g, L.anchor);
    const ex2 = LX, ey = LY[i];
    const mx = Math.max(ax + 38, ex2 - 68);
    const pts = [[ax, ay], [mx, ey], [ex2, ey]];
    const d1 = Math.hypot(pts[1][0] - ax, pts[1][1] - ay);
    const d2 = Math.max(1, ex2 - mx);
    let rem = a * (d1 + d2);
    const out = [[ax, ay]];
    if (rem <= d1) out.push([ax + (pts[1][0] - ax) * (rem / Math.max(1, d1)), ay + (pts[1][1] - ay) * (rem / Math.max(1, d1))]);
    else { out.push(pts[1]); out.push([mx + (rem - d1), ey]); }

    lineEls[i].setAttribute('points', out.map(p => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' '));
    lineEls[i].setAttribute('opacity', a > 0.01 ? '0.92' : '0');
    dotEls[i].setAttribute('cx', ax.toFixed(1));
    dotEls[i].setAttribute('cy', ay.toFixed(1));
    dotEls[i].setAttribute('opacity', a > 0.01 ? '1' : '0');

    const la = smooth(startU + 0.06, startU + 0.20, u);
    labEls[i].style.opacity = String(la);
    labEls[i].style.transform = `translate(${LX + 10 + 22 * (1 - la)}px, ${ey - 64}px)`;
  });
}

window.addEventListener('hf-seek', (e) => renderAt(e.detail.time));
renderAt(window.__hfThreeTime || 0);
window.__ready = true; window.__built = true;
</script>
</div>
</body></html>
'''


def render_threejs_world_corridor(
    from_name: str,
    to_name: str,
    title: str,
    badge: str,
    out_mp4: Path,
    mood: str = "gold_geo",
    duration_sec: float = 8.0,
    from_ll: Optional[Tuple[float, float]] = None,
    to_ll: Optional[Tuple[float, float]] = None,
) -> Tuple[bool, str]:
    if not VOX_WORLD_JSON.is_file():
        return False, "world_json_missing"
    accent, sec = MOOD_ACCENTS.get(mood, ("#38BDF8", "#FACC15"))
    f_ll = list(from_ll) if from_ll else list(lookup_latlon(from_name, (21.5, 78.96)))
    t_ll = list(to_ll) if to_ll else list(lookup_latlon(to_name, (38.9, -96.5)))
    spec = {
        "eyebrow": "3D GEO CORRIDOR",
        "title": (title or f"{from_name} ↔ {to_name}")[:34],
        "from_name": (from_name or "INDIA")[:14],
        "to_name": (to_name or "USA")[:14],
        "from_ll": f_ll,
        "to_ll": t_ll,
        "badge": (badge or f"{from_name} ↔ {to_name}")[:26],
        "accent": accent,
        "secondary": sec,
        "world": json.loads(VOX_WORLD_JSON.read_text(encoding="utf-8")),
    }
    return _render_hyperframes_template(WORLD_CORRIDOR_HTML, spec, duration_sec, out_mp4, three=True)


def render_threejs_mechanism_breakdown(
    title: str,
    steps: List[Dict],
    out_mp4: Path,
    eyebrow: str = "3D SYSTEM BREAKDOWN",
    mood: str = "cyan_tech",
    duration_sec: float = 4.8,
) -> Tuple[bool, str]:
    accent, sec = MOOD_ACCENTS.get(mood, ("#38BDF8", "#FACC15"))
    clean_steps = []
    for i, st in enumerate((steps or [])[:3]):
        if isinstance(st, dict):
            clean_steps.append({
                "tag": str(st.get("tag") or f"STEP 0{i+1}")[:18],
                "text": str(st.get("text") or st.get("label") or f"Stage {i+1}")[:28],
            })
    while len(clean_steps) < 3:
        clean_steps.append({"tag": f"STEP 0{len(clean_steps)+1}", "text": "KEY MECHANISM"})
    spec = {
        "eyebrow": (eyebrow or "3D SYSTEM BREAKDOWN")[:26],
        "title": (title or "HOW IT WORKS")[:30],
        "steps": clean_steps,
        "accent": accent,
        "secondary": sec,
    }
    return _render_hyperframes_template(MECHANISM_BREAKDOWN_HTML, spec, duration_sec, out_mp4, three=True)


def render_gsap_dark_graph(
    title: str,
    points: List[Dict],
    out_mp4: Path,
    unit: str = "",
) -> Tuple[bool, str]:
    """Invoke battle-tested skills/graph/build.py in dark mode and transcode to 30fps CFR."""
    if not GRAPH_BUILD_PY.is_file() or len(points or []) < 2:
        return False, "graph_unavailable"
    vals = []
    labels = []
    for p in points[:8]:
        try:
            vals.append(max(0.0, float(p.get("value") or 0)))
            labels.append(str(p.get("label") or "")[:10])
        except Exception:
            continue
    if len(vals) < 2 or max(vals) <= 0:
        return False, "invalid_values"

    prefix = "$" if "$" in unit else ("₹" if "₹" in unit else "")
    suffix = unit.replace("$", "").replace("₹", "").strip()
    decs = 1 if any(abs(v - round(v)) > 0.01 for v in vals) else 0

    tmp_dir = Path(tempfile.mkdtemp(prefix="v35_graph_"))
    try:
        raw_mp4 = (tmp_dir / "graph_raw.mp4").resolve()
        spec = {
            "label": (title or "VERIFIED TREND").upper()[:32],
            "values": vals,
            "labels": labels,
            "final": vals[-1],
            "prefix": prefix,
            "suffix": suffix,
            "decimals": decs,
            "dark": True,
            "hold": 1.2,
            "out": str(raw_mp4),
        }
        sp_p = tmp_dir / "spec.json"
        sp_p.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(GRAPH_BUILD_PY), str(sp_p)], capture_output=True, text=True, timeout=90)
        if r.returncode != 0 or not raw_mp4.is_file():
            return False, f"graph_fail:{(r.stderr or r.stdout)[-200:]}"
        if not _transcode_cfr30(raw_mp4, out_mp4):
            return False, "graph_cfr_fail"
        return True, "gsap_dark_graph"
    except Exception as exc:
        return False, f"graph_exc:{str(exc)[:100]}"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)