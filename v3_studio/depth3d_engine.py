"""
V3.8 Photorealistic 3D Depth-Mesh Engine (Depth-Anything-V2 ONNX + FLUX.1-schnell + Three.js GLSL)
Delivers Netflix / Vox / Lemmino style immersive 3D camera fly-throughs from ANY real news photo
or bespoke photorealistic scene — ZERO plastic geometry, ZERO square dots, ZERO mismatched stock!
"""
import base64
import io
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import httpx
import numpy as np
from PIL import Image

from .config import ROOT_DIR, get_gemini_keys, load_env_file
from .threejs_explainer import MOOD_ACCENTS, _render_hyperframes_template

DEPTH_MODEL_DIR = ROOT_DIR / "models_cache" / "depth_anything_v2_small"
_DEPTH_SESS = None


def _get_depth_session():
    """Download once (~99MB) and cache Depth-Anything-V2-Small ONNX session on CPU."""
    global _DEPTH_SESS
    if _DEPTH_SESS is not None:
        return _DEPTH_SESS
    import onnxruntime as ort
    from huggingface_hub import hf_hub_download

    DEPTH_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    onnx_path = DEPTH_MODEL_DIR / "onnx" / "model.onnx"
    if not onnx_path.is_file():
        print("  [V3.8-Depth] Downloading Depth-Anything-V2-Small ONNX (~99MB, one-time cache)...")
        dl_p = hf_hub_download(
            repo_id="onnx-community/depth-anything-v2-small",
            filename="onnx/model.onnx",
            local_dir=str(DEPTH_MODEL_DIR),
        )
        onnx_path = Path(dl_p)

    so = ort.SessionOptions()
    so.intra_op_num_threads = min(6, max(2, (os.cpu_count() or 4) // 2))
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    _DEPTH_SESS = ort.InferenceSession(str(onnx_path), sess_options=so, providers=["CPUExecutionProvider"])
    return _DEPTH_SESS


def estimate_depth_map(img_path: Path, out_depth_jpg: Path) -> Path:
    """Compute smooth 0..255 Depth-Anything-V2 disparity map (bright=near, dark=far) for clean 3D mesh."""
    sess = _get_depth_session()
    inp = sess.get_inputs()[0]

    with Image.open(img_path).convert("RGB") as im:
        orig_w, orig_h = im.size
        rgb = np.array(im)

    # Depth-Anything-V2 standard 518x518 ImageNet normalization
    resized = cv2.resize(rgb, (518, 518), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    norm = (resized - mean) / std
    chw = np.transpose(norm, (2, 0, 1))[None, ...].astype(np.float32)

    pred = sess.run(None, {inp.name: chw})[0]
    depth = np.squeeze(pred).astype(np.float32)

    # Robust percentile scaling + smooth edge-preserving filter (eliminates 3D mesh spikes!)
    p2, p98 = np.percentile(depth, [2, 98])
    denom = max(1e-5, float(p98 - p2))
    d_norm = np.clip((depth - p2) / denom, 0.0, 1.0)
    d_full = cv2.resize(d_norm, (orig_w, orig_h), interpolation=cv2.INTER_CUBIC)
    k = max(11, (min(orig_w, orig_h) // 45) | 1)
    d_smooth = cv2.GaussianBlur(d_full, (k, k), 0)
    d_u8 = np.clip(d_smooth * 255.0, 0, 255).astype(np.uint8)

    out_depth_jpg.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(d_u8, mode="L").save(out_depth_jpg, "JPEG", quality=92)
    return out_depth_jpg


def _fit_9_16_jpeg(raw_bytes: bytes, out_jpg: Path) -> bool:
    try:
        im = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        w, h = im.size
        target_ratio = 9.0 / 16.0
        cur_ratio = w / float(h)
        if cur_ratio > target_ratio * 1.06:
            new_w = int(round(h * target_ratio))
            x0 = (w - new_w) // 2
            im = im.crop((x0, 0, x0 + new_w, h))
        elif cur_ratio < target_ratio * 0.94:
            new_h = int(round(w / target_ratio))
            y0 = (h - new_h) // 2
            im = im.crop((0, y0, w, y0 + new_h))
        im = im.resize((768, 1366), Image.LANCZOS)
        out_jpg.parent.mkdir(parents=True, exist_ok=True)
        im.save(out_jpg, "JPEG", quality=93)
        return True
    except Exception:
        return False


def generate_photorealistic_scene(prompt: str, out_jpg: Path) -> Tuple[bool, str]:
    """Generate a National-Geographic / Unreal-5 photorealistic 9:16 frame via Cloudflare FLUX.1-schnell or Gemini Image."""
    load_env_file()
    clean_prompt = (
        f"{prompt.strip()}. Ultra-photorealistic National Geographic documentary cinematography, "
        "35mm IMAX lens, dramatic atmospheric volumetric lighting, deep 3D perspective foreground to background, "
        "sharp physical textures, moody natural color grading. NO text, NO words, NO logos, NO watermark, NO cartoon, NO illustration."
    )

    # Tier 1: Cloudflare Workers AI FLUX.1-schnell (Free, fast, ultra-realistic!)
    acc = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    tok = (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
    if acc and tok:
        url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-1-schnell"
        headers = {"Authorization": f"Bearer {tok}"}
        for payload in (
            {"prompt": clean_prompt, "steps": 6, "width": 768, "height": 1344},
            {"prompt": clean_prompt, "steps": 6},
        ):
            try:
                r = httpx.post(url, headers=headers, json=payload, timeout=45)
                if r.status_code == 200:
                    ct = r.headers.get("content-type", "")
                    if "json" in ct:
                        b64 = (r.json().get("result") or {}).get("image") or ""
                        if b64 and _fit_9_16_jpeg(base64.b64decode(b64), out_jpg):
                            return True, "cf_flux_schnell"
                    elif len(r.content) > 10_000 and _fit_9_16_jpeg(r.content, out_jpg):
                        return True, "cf_flux_schnell"
            except Exception:
                continue

    # Tier 2: Gemini Native Image Generation (gemini-2.5-flash-image / gemini-3.1-flash-image)
    keys = get_gemini_keys()
    for model in ("gemini-2.5-flash-image", "gemini-3.1-flash-image"):
        for key in keys[:2]:
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json={
                        "contents": [{"parts": [{"text": clean_prompt}]}],
                        "generationConfig": {"responseModalities": ["IMAGE"]},
                    },
                    timeout=45,
                )
                if r.status_code == 200:
                    parts = r.json()["candidates"][0]["content"]["parts"]
                    for p in parts:
                        inline = p.get("inlineData") or p.get("inline_data")
                        if inline and inline.get("data"):
                            if _fit_9_16_jpeg(base64.b64decode(inline["data"]), out_jpg):
                                return True, f"gemini:{model}"
                if r.status_code in (400, 404):
                    break
            except Exception:
                continue

    return False, "image_gen_failed"


def build_cinematic_3d_prompt(beat: Dict, topic: str, mode: str) -> str:
    """Turn ANY beat + topic (Space, Biology, Tech, History, Finance, Disaster) into a vivid 3D scene prompt."""
    custom = str(beat.get("scene_3d_prompt") or "").strip()
    cap = str(beat.get("caption_text") or "").strip()
    rat = str(beat.get("visual_rationale") or "").strip()
    ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
    ex_title = str(ex.get("title") or "").strip()
    core = custom or rat or ex_title or cap or topic
    return (
        f"Hyper-realistic first-person 3D documentary scene for '{topic}': {core}. "
        "Strong foreground depth framing, vivid detailed hero subject in midground, dramatic volumetric lighting, "
        "sharp physical textures for strong 3D camera parallax."
    )


# =========================================================================
# THREE.JS GLSL 3D DISPLACED DEPTH-MESH CAMERA FLY-THROUGH TEMPLATE
# =========================================================================
DEPTH_3D_HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>
@font-face{font-family:'Archivo Black';font-weight:400;src:url(fonts/archivo-black-400-normal.woff2) format('woff2')}
@font-face{font-family:'Inter Tight';font-weight:800;src:url(fonts/inter-tight-latin-800-normal.woff2) format('woff2')}
@font-face{font-family:'JetBrains Mono';font-weight:500;src:url(fonts/jetbrains-mono-latin-500-normal.woff2) format('woff2')}
*{margin:0;padding:0;box-sizing:border-box}
html,body,#root{width:1080px;height:1920px;overflow:hidden;background:#04070E}
#c{position:absolute;inset:0;width:1080px;height:1920px;display:block}
.scrim{position:absolute;inset:0;background:linear-gradient(180deg, rgba(4,7,14,0.82) 0%, rgba(4,7,14,0.08) 23%, rgba(4,7,14,0.0) 64%, rgba(4,7,14,0.92) 100%);pointer-events:none}
#hud{position:absolute;inset:0;pointer-events:none}
.hdr{position:absolute;top:106px;left:56px;right:56px}
.eyebrow{display:inline-flex;align-items:center;gap:10px;padding:7px 16px;border-radius:999px;background:rgba(5,9,18,0.80);border:1.5px solid var(--accent-soft);font-family:'JetBrains Mono',monospace;font-size:18px;letter-spacing:2px;color:var(--accent);text-transform:uppercase;margin-bottom:12px}
.dot{width:9px;height:9px;border-radius:99px;background:var(--accent);box-shadow:0 0 12px var(--accent)}
.title{font-family:'Archivo Black',sans-serif;font-size:52px;line-height:1.05;letter-spacing:1px;color:#F8FAFC;text-transform:uppercase;text-shadow:0 8px 28px rgba(0,0,0,0.95)}
.callout{position:absolute;left:56px;right:56px;top:1315px;display:flex;align-items:center;gap:18px;padding:18px 24px;border-radius:18px;background:rgba(5,9,18,0.88);border:1.5px solid var(--accent-soft);border-left:6px solid var(--accent);box-shadow:0 20px 50px rgba(0,0,0,0.82);opacity:0}
.cb-badge{font-family:'JetBrains Mono',monospace;font-size:17px;font-weight:700;padding:6px 12px;border-radius:8px;background:var(--accent);color:#040810;letter-spacing:1.2px;text-transform:uppercase;white-space:nowrap}
.cb-txt{font-family:'Inter Tight',sans-serif;font-weight:800;font-size:29px;color:#F8FAFC;letter-spacing:0.4px;text-transform:uppercase}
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
<div class="scrim" id="scrim"></div>
<div id="hud">
  <div class="hdr" id="hdr">
    <div class="eyebrow"><span class="dot"></span><span id="eyebrowTxt">3D RECONSTRUCTION</span></div>
    <div class="title" id="titleTxt">INSIDE THE SCENE</div>
  </div>
  <div class="callout" id="cb">
    <span class="cb-badge" id="cbBadge">STAGE 01</span>
    <span class="cb-txt" id="cbTxt">DETAILS</span>
  </div>
</div>
<script type="module">
import * as THREE from "three";

const SPEC = __SPEC__;
const DUR = __DURATION__;
const W = 1080, H = 1920;
const MOTION = SPEC.motion || 'dramatic_dive';
const SHOW_HUD = Boolean(SPEC.show_hud);
const ACCENT = SPEC.accent || '#F59E0B';

document.documentElement.style.setProperty('--accent', ACCENT);
document.documentElement.style.setProperty('--accent-soft', ACCENT + '66');
document.getElementById('hud').style.display = SHOW_HUD ? 'block' : 'none';
document.getElementById('scrim').style.display = SHOW_HUD ? 'block' : 'none';
document.getElementById('eyebrowTxt').textContent = (SPEC.eyebrow || '3D RECONSTRUCTION').toUpperCase();
document.getElementById('titleTxt').textContent = (SPEC.title || '').toUpperCase();

const cbEl = document.getElementById('cb');
const cbBadge = document.getElementById('cbBadge');
const cbTxt = document.getElementById('cbTxt');
const steps = (SPEC.steps || []).slice(0, 3);

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, k) => a + (b - a) * k;
const smooth = (a, b, x) => { const t = clamp((x - a) / Math.max(1e-4, b - a)); return t * t * (3 - 2 * t); };

const loadTex = (b64, isColor) => new Promise((resolve, reject) => {
  const img = new Image();
  img.onload = () => {
    const tex = new THREE.Texture(img);
    tex.needsUpdate = true;
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.anisotropy = 8;
    tex.wrapS = THREE.ClampToEdgeWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
    if (isColor) tex.colorSpace = THREE.SRGBColorSpace;
    resolve({ tex, w: img.naturalWidth, h: img.naturalHeight });
  };
  img.onerror = reject;
  img.src = 'data:image/jpeg;base64,' + b64;
});

const [colorObj, depthObj] = await Promise.all([
  loadTex(SPEC.color_b64, true),
  loadTex(SPEC.depth_b64, false),
]);

const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setSize(W, H, false);
renderer.setPixelRatio(1);
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color('#04070E');

const camera = new THREE.PerspectiveCamera(42, W / H, 0.05, 50);

// Compute plane dimensions to cover 9:16 portrait cleanly with overscan for 3D camera parallax
const imgAspect = colorObj.w / Math.max(1, colorObj.h);
const viewAspect = W / H;
const baseH = 2.65;
let planeH = baseH;
let planeW = planeH * imgAspect;
if (planeW < baseH * viewAspect * 1.18) {
  planeW = baseH * viewAspect * 1.18;
  planeH = planeW / imgAspect;
}
if (planeH < baseH * 1.18) {
  planeH = baseH * 1.18;
  planeW = planeH * imgAspect;
}

// High-density 220x220 3D Mesh Displaced by Depth-Anything-V2 Map!
const geo = new THREE.PlaneGeometry(planeW, planeH, 220, 220);
const uniforms = {
  uColor: { value: colorObj.tex },
  uDepth: { value: depthObj.tex },
  uDisp:  { value: Number(SPEC.disp_scale || 0.72) },
  uFlash: { value: 0.0 },
};

const mat = new THREE.ShaderMaterial({
  uniforms,
  vertexShader: `
    uniform sampler2D uDepth;
    uniform float uDisp;
    varying vec2 vUv;
    varying float vDepth;
    void main() {
      vUv = uv;
      float d = texture2D(uDepth, uv).r;
      // Smooth border taper prevents any edge tear during 3D camera orbit/dolly
      vec2 e = smoothstep(0.0, 0.045, uv) * smoothstep(0.0, 0.045, 1.0 - uv);
      float mask = e.x * e.y;
      vDepth = d;
      vec3 p = position;
      p.z += (d - 0.5) * uDisp * mask;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
    }
  `,
  fragmentShader: `
    uniform sampler2D uColor;
    uniform float uFlash;
    varying vec2 vUv;
    varying float vDepth;
    void main() {
      vec3 col = texture2D(uColor, vUv).rgb;
      // Preserve crisp photographic lighting + optional warm shockwave glow in background depth
      col = mix(col, vec3(1.0, 0.56, 0.18), uFlash * (1.0 - vDepth * 0.75) * 0.42);
      gl_FragColor = vec4(col, 1.0);
    }
  `,
});

const mesh = new THREE.Mesh(geo, mat);
scene.add(mesh);

function renderAt(t) {
  const u = clamp(t / Math.max(0.5, DUR));
  const eu = smooth(0.0, 1.0, u);

  let cx = 0, cy = 0, cz = 2.68, lx = 0, ly = 0;
  let flash = 0.0;

  if (MOTION === 'dramatic_dive') {
    // True 3D perspective push-in straight into the scene's depth!
    cz = lerp(2.74, 2.02, eu);
    cx = lerp(-0.14, 0.15, eu) + Math.sin(t * 1.4) * 0.015;
    cy = lerp(0.08, -0.07, eu) + Math.cos(t * 1.7) * 0.012;
    lx = lerp(0.04, -0.04, eu);
    ly = lerp(-0.02, 0.02, eu);
  } else if (MOTION === 'shock_push') {
    // Push-in + physical shockwave camera jolt & warm subterranean flash
    cz = lerp(2.72, 2.06, eu);
    const hit = smooth(0.24, 0.38, u) * (1.0 - smooth(0.38, 0.78, u));
    flash = hit;
    cx = lerp(-0.10, 0.12, eu) + Math.sin(t * 46) * 0.055 * hit;
    cy = lerp(0.05, -0.04, eu) + Math.cos(t * 51) * 0.045 * hit;
    lx = Math.sin(t * 32) * 0.02 * hit;
  } else if (MOTION === 'orbit_reveal') {
    // Wide 3D Parallax Arc (foreground elements sweep noticeably across background!)
    cz = lerp(2.68, 2.16, eu);
    cx = lerp(-0.22, 0.22, eu);
    cy = lerp(0.10, -0.08, eu);
    lx = lerp(0.05, -0.05, eu);
  } else {
    // clean_parallax (for verified real breaking-news photos — smooth Netflix 3D dolly!)
    const dir = (Number(SPEC.dir_sign) || 1);
    cz = lerp(2.68, 2.22, eu);
    cx = lerp(-0.12 * dir, 0.12 * dir, eu);
    cy = lerp(0.04, -0.04, eu);
    lx = lerp(0.03 * dir, -0.03 * dir, eu);
  }

  uniforms.uFlash.value = flash;
  camera.position.set(cx, cy, cz);
  camera.lookAt(lx, ly, 0.0);
  renderer.render(scene, camera);

  if (SHOW_HUD && steps.length > 0) {
    const idx = Math.min(steps.length - 1, Math.floor(u * steps.length));
    const st = steps[idx];
    const loc = (u * steps.length) - idx;
    const al = smooth(0.0, 0.18, loc) * (1.0 - smooth(0.88, 1.0, loc) * 0.2);
    const tag = String(st.tag || `STAGE 0${idx + 1}`).replace(/^0?\d+\s*[-:.]?\s*/, '').trim() || `STAGE 0${idx + 1}`;
    cbBadge.textContent = tag.toUpperCase();
    cbTxt.textContent = String(st.text || '').toUpperCase();
    cbEl.style.opacity = String(al);
    cbEl.style.transform = `translateY(${(1 - al) * 16}px)`;
  }
}

window.addEventListener('hf-seek', (e) => renderAt(e.detail.time));
renderAt(window.__hfThreeTime || 0);
window.__ready = true; window.__built = true;
</script>
</div>
</body></html>
'''


def _img_to_b64(p: Path, max_side: int = 1280) -> str:
    with Image.open(p) as im:
        im = im.convert("RGB") if im.mode != "L" else im
        if max(im.size) > max_side:
            im.thumbnail((max_side, max_side), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=90)
        return base64.b64encode(buf.getvalue()).decode("ascii")


def render_depth3d_from_image(
    img_path: Path,
    out_mp4: Path,
    motion: str = "clean_parallax",
    show_hud: bool = False,
    eyebrow: str = "",
    title: str = "",
    steps: Optional[List[Dict]] = None,
    mood: str = "amber_story",
    duration_sec: float = 5.8,
    dir_sign: int = 1,
    disp_scale: float = 0.72,
) -> Tuple[bool, str]:
    """Turn ANY photorealistic image into a butter-smooth 3D Depth-Mesh Camera Fly-Through MP4!"""
    if not img_path.is_file():
        return False, "missing_input_image"
    depth_jpg = img_path.with_name(img_path.stem + "_depth.jpg")
    estimate_depth_map(img_path, depth_jpg)

    accent, _ = MOOD_ACCENTS.get(mood, ("#F59E0B", "#38BDF8"))
    clean_steps = []
    for i, st in enumerate((steps or [])[:3]):
        if isinstance(st, dict):
            raw_t = re.sub(r"^0?\d+\s*[-:.]?\s*", "", str(st.get("tag") or "").strip())
            clean_steps.append({
                "tag": (raw_t or f"STAGE 0{i+1}")[:18],
                "text": str(st.get("text") or st.get("label") or "")[:30],
            })

    spec = {
        "color_b64": _img_to_b64(img_path, max_side=1280),
        "depth_b64": _img_to_b64(depth_jpg, max_side=1024),
        "motion": motion,
        "show_hud": show_hud,
        "eyebrow": (eyebrow or "3D RECONSTRUCTION")[:28],
        "title": (title or "")[:32],
        "steps": clean_steps,
        "accent": accent,
        "dir_sign": dir_sign,
        "disp_scale": disp_scale,
    }
    return _render_hyperframes_template(DEPTH_3D_HTML, spec, duration_sec, out_mp4, three=True)


def render_photorealistic_3d_explainer(
    mode: str,
    beat: Dict,
    topic: str,
    out_mp4: Path,
    mood: str = "amber_story",
    duration_sec: float = 5.8,
) -> Tuple[bool, str]:
    """Generate a bespoke photorealistic scene + Depth-Anything-V2 3D Fly-Through MP4 for ANY topic!"""
    ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
    scene_jpg = out_mp4.with_suffix(".scene.jpg")
    prompt = build_cinematic_3d_prompt(beat, topic, mode)

    ok_img, img_src = generate_photorealistic_scene(prompt, scene_jpg)
    if not ok_img or not scene_jpg.is_file():
        return False, f"scene_gen_fail:{img_src}"

    norm = (mode or "").replace("3d_", "").lower()
    motion = "shock_push" if norm == "blast_impact" else ("orbit_reveal" if norm == "rescue_bypass" else "dramatic_dive")
    ok_3d, src_3d = render_depth3d_from_image(
        img_path=scene_jpg,
        out_mp4=out_mp4,
        motion=motion,
        show_hud=not (str(beat.get('role') or '').upper() == 'HOOK' or int(beat.get('id') or beat.get('beat_id') or 0) == 1),
        eyebrow=str(ex.get("eyebrow") or "3D RECONSTRUCTION"),
        title=str(ex.get("title") or beat.get("lower_third_tag") or ""),
        steps=ex.get("callouts") or (beat.get("mechanism_diagram") or {}).get("steps") or [],
        mood=mood,
        duration_sec=duration_sec,
        disp_scale=0.44,
    )
    if ok_3d:
        return True, f"v38_depth3d({img_src}+{motion})"
    return False, src_3d