"""
V7.2 Bespoke Non-Repeating Animated Proof Engine (Gemini 3.x SVG+GSAP -> HyperFrames 8.0s @ 30fps)
- Enforces 5 distinct visual metaphors so NO two beats ever share the same circular ring or stacked-box curve!
- Pure 2D SVG + GSAP (`three=False`): 100% reliable on headless Ubuntu GitHub Actions (zero WebGL failures).
"""
import json
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import httpx
import numpy as np
from PIL import Image

from .config import get_gemini_keys, load_env_file
from .threejs_explainer import KIT_DIR, MOOD_ACCENTS, _find_ffmpeg, _render_hyperframes_template

_CACHED_TEXT_MODELS: List[str] = []

LAYOUT_SPECS = {
    "schematic_cutaway": (
        "TECHNICAL CROSS-SECTION / ARCHITECTURE DIAGRAM: Draw labeled physical hardware/system blocks, "
        "animated signal/data flow paths (stroke-dashoffset arrows), glowing trigger nodes, and callout pointers. "
        "DO NOT draw a circular progress ring or 3 plain stacked boxes!"
    ),
    "horizontal_bar_chart": (
        "DRAMATIC ANIMATED COMPARISON BAR CHART: Draw bold horizontal or vertical comparison bars with glowing fills, "
        "baseline vs peak markers, animated numeric readouts, and a crisp bottom insight banner. "
        "DO NOT draw a circular donut/ring gauge!"
    ),
    "split_vs_comparison": (
        "SPLIT TOP-VS-BOTTOM OR LEFT-VS-RIGHT COMPARISON PANEL: Contrast 'WHAT YOU SEE / BEFORE' vs 'WHAT ACTUALLY HAPPENS / AFTER' "
        "with distinct iconography, red/cyan accent badges, and an animated divider sweep. "
        "DO NOT draw a circular progress ring!"
    ),
    "code_terminal_trace": (
        "DARK FORENSIC TERMINAL / SYSTEM TELEMETRY MONITOR: Draw a sleek macOS/Linux dark terminal window with "
        "highlighted lines appearing sequentially, warning alert badges, memory/signal waveform bars, and a verdict stamp. "
        "DO NOT draw a circular ring!"
    ),
    "timeline_chain": (
        "ANIMATED CAUSE-AND-EFFECT CHAIN: Draw staggered diagonal/zigzag milestone nodes connected by glowing animated vector paths "
        "and small geometric icons showing escalation from trigger to consequence. DO NOT draw a circular ring!"
    ),
}

SHELL_HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>
@font-face{font-family:'Archivo Black';font-weight:400;src:url(fonts/archivo-black-400-normal.woff2) format('woff2')}
@font-face{font-family:'Inter Tight';font-weight:800;src:url(fonts/inter-tight-latin-800-normal.woff2) format('woff2')}
@font-face{font-family:'JetBrains Mono';font-weight:500;src:url(fonts/jetbrains-mono-latin-500-normal.woff2) format('woff2')}
*{margin:0;padding:0;box-sizing:border-box}
html,body,#root{width:1080px;height:1920px;overflow:hidden;background:#050A14;color:#F8FAFC;font-family:'Inter Tight',sans-serif}
.bg-grid{position:absolute;inset:0;background-image:radial-gradient(circle at 50% 38%, __ACCENT__22 0%, transparent 58%), linear-gradient(rgba(148,163,184,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.06) 1px, transparent 1px);background-size:100% 100%, 54px 54px, 54px 54px}
.hdr{position:absolute;top:102px;left:58px;right:58px;z-index:20}
.eyebrow{display:inline-flex;align-items:center;gap:10px;padding:7px 16px;border-radius:999px;background:rgba(8,15,28,0.92);border:1.5px solid __ACCENT__66;font-family:'JetBrains Mono',monospace;font-size:18px;letter-spacing:2px;color:__ACCENT__;text-transform:uppercase;margin-bottom:12px}
.dot{width:9px;height:9px;border-radius:99px;background:__ACCENT__;box-shadow:0 0 12px __ACCENT__}
.title{font-family:'Archivo Black',sans-serif;font-size:48px;line-height:1.06;letter-spacing:0.8px;color:#F8FAFC;text-transform:uppercase}
#stage{position:absolute;left:54px;top:300px;width:972px;height:1060px;overflow:hidden}
__EXTRA_CSS__
</style>
<script src="vendor/gsap.min.js"></script>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-fps="30" data-width="1080" data-height="1920">
<div class="bg-grid"></div>
<div class="hdr">
  <div class="eyebrow"><span class="dot"></span><span>__EYEBROW__</span></div>
  <div class="title">__TITLE__</div>
</div>
<div id="stage">
__STAGE_HTML__
</div>
<script>
(function(){
  const tl = gsap.timeline({ paused: true });
  const ACCENT = "__ACCENT__";
  const SEC = "__SEC__";
  const DUR = __DURATION__;
  try {
__GSAP_JS__
  } catch (err) {
    console.error("V7.2 custom anim error:", err);
  }
  tl.set({}, {}, DUR);
  window.__timelines = window.__timelines || {};
  window.__timelines["main"] = tl;
})();
</script>
</div>
</body></html>
"""


def _esc_html(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _discover_live_gemini_models(keys: List[str]) -> List[str]:
    global _CACHED_TEXT_MODELS
    if _CACHED_TEXT_MODELS:
        return _CACHED_TEXT_MODELS
    skip_words = ("tts", "image", "imagen", "veo", "embed", "aqa", "audio", "robotics", "computer-use", "deep-research", "vision", "live", "gemma", "cyber")
    found: List[str] = []
    for k in keys[:2]:
        try:
            r = httpx.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={k}", timeout=12)
            if r.status_code != 200:
                continue
            for m in (r.json().get("models") or []):
                if "generateContent" not in (m.get("supportedGenerationMethods") or []):
                    continue
                name = str(m.get("name") or "").replace("models/", "")
                low = name.lower()
                if not low.startswith("gemini-") or any(w in low for w in skip_words):
                    continue
                found.append(name)
            if found:
                break
        except Exception:
            continue

    def _rank(name: str):
        low = name.lower()
        nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", low)]
        ver = nums[0] if nums else 0.0
        is_flash = 2 if ("flash" in low and "lite" not in low) else (1 if "flash" in low else 0)
        is_stable = 1 if ("preview" not in low and "exp" not in low) else 0
        return (is_flash, ver, is_stable, name)

    ranked = sorted(set(found), key=_rank, reverse=True)
    if ranked:
        _CACHED_TEXT_MODELS = ranked[:6]
        return _CACHED_TEXT_MODELS
    return ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash"]


def _parse_delimited_code(raw: str) -> Tuple[str, str, str]:
    def _grab(tag: str) -> str:
        m = re.search(rf"===\s*{tag}\s*===\s*(.*?)\s*===\s*END_{tag}\s*===", raw, flags=re.S | re.I)
        if not m:
            return ""
        val = m.group(1).strip()
        return re.sub(r"^```[a-zA-Z0-9_-]*\s*|\s*```$", "", val, flags=re.S).strip()

    html = _grab("STAGE_HTML")
    js = _grab("GSAP_JS")
    css = _grab("EXTRA_CSS")
    if not html:
        m_svg = re.search(r"(<svg\b[^>]*>.*?</svg>)", raw, flags=re.S | re.I)
        if m_svg:
            html = m_svg.group(1).strip()
    if not js:
        m_js = re.search(r"```(?:js|javascript)\s*(.*?)```", raw, flags=re.S | re.I)
        if m_js:
            js = m_js.group(1).strip()
    return html, js, css


def _call_gemini_code(prompt: str) -> Tuple[Optional[Tuple[str, str, str]], str]:
    load_env_file()
    keys = get_gemini_keys()
    if not keys:
        return None, "no_keys"
    models = _discover_live_gemini_models(keys)
    errors: List[str] = []

    for model in models[:3]:
        gen_cfg: Dict = {"maxOutputTokens": 12288}
        if "2.5" in model:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
        elif any(v in model for v in ("gemini-3", "gemini-4")):
            gen_cfg["thinkingConfig"] = {"thinkingLevel": "LOW"}

        for key in keys[:2]:
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg},
                    timeout=75,
                )
                if r.status_code == 200:
                    cands = r.json().get("candidates") or []
                    if not cands:
                        continue
                    parts = (cands[0].get("content") or {}).get("parts") or []
                    raw = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
                    html, js, css = _parse_delimited_code(raw)
                    if html and js:
                        return (html, js, css), model
                    errors.append(f"{model}:missing_blocks")
                else:
                    errors.append(f"{model}:HTTP_{r.status_code}")
                    if r.status_code in (400, 404):
                        break
            except Exception as exc:
                errors.append(f"{model}:{str(exc)[:60]}")
                continue
    return None, " | ".join(errors[-3:])


def _is_safe_offline_snippet(html: str, js: str, css: str) -> Tuple[bool, str]:
    cleaned = re.sub(r"https?://www\.w3\.org/\d+/(?:svg|xlink|xhtml)", "", f"{html}\n{js}\n{css}", flags=re.I)
    blob = cleaned.lower()
    banned = ("http://", "https://", "<img", "<script", "fetch(", "xmlhttprequest", "setinterval(", "requestanimationframe(", "window.location", "document.write")
    for b in banned:
        if b in blob:
            return False, f"banned:{b}"
    if len(html.strip()) < 80 or len(js.strip()) < 30:
        return False, "too_short"
    if "tl." not in js and "gsap." not in js:
        return False, "no_gsap"
    return True, "ok"


def _verify_rendered_frame_not_blank(mp4_path: Path) -> Tuple[bool, str]:
    ff = _find_ffmpeg()
    if not ff or not mp4_path.is_file():
        return False, "missing_mp4"
    best_std = 0.0
    for ts in ("2.8", "4.5"):
        snap = mp4_path.with_suffix(f".chk{ts}.jpg")
        try:
            subprocess.run([ff, "-y", "-ss", ts, "-i", str(mp4_path), "-frames:v", "1", "-q:v", "3", str(snap)], capture_output=True, timeout=20)
            if not snap.is_file():
                continue
            with Image.open(snap).convert("RGB") as im:
                w, h = im.size
                crop = im.crop((int(w * 0.06), int(h * 0.18), int(w * 0.94), int(h * 0.72)))
                arr = np.asarray(crop, dtype=np.float32)
                std = float(arr.std())
                bright_frac = float((arr.max(axis=2) > 45).mean())
                # Also ensure lower half of stage isn't a dead black void
                low_half = arr[arr.shape[0] // 2 :, :, :]
                low_std = float(low_half.std())
                best_std = max(best_std, std)
                if std > 15.0 and bright_frac > 0.04 and low_std > 10.0:
                    return True, f"ok(std={std:.1f})"
        except Exception:
            continue
        finally:
            snap.unlink(missing_ok=True)
    return False, f"weak_or_blank(std={best_std:.1f})"


def _build_bar_fallback(dg: Dict, beat: Dict, accent: str, sec: str) -> Tuple[str, str, str]:
    """Distinct Horizontal Telemetry Bar Layout (NEVER a repeated circular ring!)."""
    val = str(dg.get("primary_value") or dg.get("value") or "").strip()
    sub = str(dg.get("subtitle") or dg.get("label") or dg.get("title") or beat.get("lower_third_tag") or "VERIFIED IMPACT").strip()
    ctx = str(dg.get("context") or dg.get("source") or beat.get("caption_text") or "").strip()[:64]
    if not val:
        m = re.search(r"([+-]?\d[\d,\.%+kKmMbB]*)", f"{sub} {ctx}")
        val = m.group(1) if m else "VERIFIED"

    html = f"""
<svg viewBox="0 0 972 1060" width="972" height="1060">
  <rect x="44" y="60" width="884" height="390" rx="28" fill="#0A1426" stroke="{accent}" stroke-opacity="0.6" stroke-width="3"/>
  <text x="94" y="132" fill="{accent}" font-family="JetBrains Mono" font-size="24" letter-spacing="3">MEASURED SHIFT</text>
  <text id="heroNum" x="94" y="290" fill="#F8FAFC" font-family="Archivo Black" font-size="136" opacity="0">{_esc_html(val[:10].upper())}</text>
  <text id="heroSub" x="94" y="365" fill="{sec}" font-family="Inter Tight" font-size="34" font-weight="800" opacity="0">{_esc_html(sub[:30].upper())}</text>
  <rect x="94" y="400" width="784" height="18" rx="9" fill="#1E293B"/>
  <rect id="barFill" x="94" y="400" width="10" height="18" rx="9" fill="{accent}"/>

  <g id="cardB" opacity="0">
    <rect x="44" y="510" width="884" height="210" rx="26" fill="#0D192E" stroke="{sec}" stroke-opacity="0.55" stroke-width="2.5"/>
    <rect x="44" y="510" width="12" height="210" rx="6" fill="{sec}"/>
    <text x="94" y="576" fill="{sec}" font-family="JetBrains Mono" font-size="22" letter-spacing="2">KEY FACT VERIFIED</text>
    <text x="94" y="646" fill="#F8FAFC" font-family="Inter Tight" font-size="34" font-weight="800">{_esc_html(ctx[:36].upper())}</text>
    <text x="94" y="692" fill="#94A3B8" font-family="Inter Tight" font-size="28" font-weight="700">{_esc_html(ctx[36:72].upper())}</text>
  </g>
</svg>
"""
    js = """
tl.fromTo("#heroNum", { opacity: 0, y: 36 }, { opacity: 1, y: 0, duration: 0.7, ease: "power3.out" }, 0.2);
tl.fromTo("#heroSub", { opacity: 0, x: -24 }, { opacity: 1, x: 0, duration: 0.55, ease: "power2.out" }, 0.6);
tl.to("#barFill", { attr: { width: 690 }, duration: 1.4, ease: "power3.out" }, 0.45);
tl.fromTo("#cardB", { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.65, ease: "power3.out" }, 1.15);
"""
    return html, js, ""


def _build_split_fallback(steps: List[Dict], beat: Dict, accent: str, sec: str) -> Tuple[str, str, str]:
    """Distinct Terminal / Process Card Layout for mechanism beats."""
    clean = []
    for i, st in enumerate((steps or [])[:3]):
        if isinstance(st, dict):
            tag = re.sub(r"^0?\d+\s*[-:.]?\s*", "", str(st.get("tag") or f"PHASE 0{i+1}").strip())
            txt = str(st.get("text") or st.get("label") or "").strip()
            if txt:
                clean.append((tag[:20], txt[:36]))
    if not clean:
        return _build_bar_fallback(beat.get("data_graphic") or {}, beat, accent, sec)

    rows = []
    js_lines = ['tl.fromTo("#termWin", { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.55, ease: "power3.out" }, 0.15);']
    for i, (tag, txt) in enumerate(clean):
        y = 195 + i * 245
        col = sec if i == len(clean) - 1 else accent
        rows.append(
            f'<g id="r{i}" opacity="0">'
            f'  <rect x="74" y="{y}" width="824" height="196" rx="20" fill="#0B162C" stroke="{col}" stroke-opacity="0.6" stroke-width="2.5"/>'
            f'  <rect x="74" y="{y}" width="12" height="196" rx="6" fill="{col}"/>'
            f'  <text x="116" y="{y + 62}" fill="{col}" font-family="JetBrains Mono" font-size="22" letter-spacing="2">[{i+1}] {_esc_html(tag.upper())}</text>'
            f'  <text x="116" y="{y + 134}" fill="#F8FAFC" font-family="Inter Tight" font-size="36" font-weight="800">{_esc_html(txt.upper())}</text>'
            f'</g>'
        )
        js_lines.append(f'tl.fromTo("#r{i}", {{ opacity: 0, x: 40 }}, {{ opacity: 1, x: 0, duration: 0.6, ease: "power3.out" }}, {0.5 + i * 0.9:.2f});')

    html = (
        '<svg viewBox="0 0 972 1060" width="972" height="1060">'
        '<g id="termWin" opacity="0">'
        f'  <rect x="36" y="42" width="900" height="920" rx="28" fill="#07101F" stroke="{accent}" stroke-opacity="0.35" stroke-width="2"/>'
        '  <circle cx="84" cy="96" r="11" fill="#EF4444"/><circle cx="122" cy="96" r="11" fill="#F59E0B"/><circle cx="160" cy="96" r="11" fill="#22C55E"/>'
        '  <text x="206" y="104" fill="#94A3B8" font-family="JetBrains Mono" font-size="20" letter-spacing="2">SYSTEM_BREAKDOWN.LOG</text>'
        '  <line x1="36" y1="142" x2="936" y2="142" stroke="#1E293B" stroke-width="2"/>'
        '</g>'
        + "\n".join(rows)
        + "</svg>"
    )
    return html, "\n".join(js_lines), ""


def render_custom_gsap_explainer(
    beat: Dict,
    topic: str,
    out_mp4: Path,
    mood: str = "cyan_tech",
    duration_sec: float = 8.0,
    layout_hint: str = "schematic_cutaway",
) -> Tuple[bool, str]:
    """Generate and render a bespoke, non-repeating SVG+GSAP animated visual (8.0s native hold)."""
    if not (KIT_DIR / "anim.py").is_file():
        return False, "kit_not_installed"

    dur = max(7.8, float(duration_sec))
    accent, sec = MOOD_ACCENTS.get(mood, ("#38BDF8", "#FACC15"))
    ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
    md = beat.get("mechanism_diagram") if isinstance(beat.get("mechanism_diagram"), dict) else {}
    dg = beat.get("data_graphic") if isinstance(beat.get("data_graphic"), dict) else {}

    eyebrow = str(ex.get("eyebrow") or md.get("eyebrow") or ("VERIFIED DATA" if dg else "SYSTEM BREAKDOWN")).upper()[:26]
    title = str(ex.get("title") or md.get("title") or dg.get("title") or beat.get("lower_third_tag") or "HOW IT WORKS").upper()[:32]
    steps = ex.get("callouts") or md.get("steps") or dg.get("points") or []
    rationale = str(beat.get("visual_rationale") or "")
    caption = str(beat.get("caption_text") or "")
    layout_rule = LAYOUT_SPECS.get(layout_hint, LAYOUT_SPECS["schematic_cutaway"])

    prompt = f"""You are a senior Vox / Kurzgesagt / Professor Of How broadcast motion-graphics designer.
Design a BESPOKE animated inline SVG + GSAP 3.12 visual inside a 972x1060 container (`#stage`) specifically illustrating THIS beat:
- TOPIC: {topic}
- TITLE: {title}
- SPOKEN LINE: {caption}
- VISUAL GOAL: {rationale}
- STEPS: {json.dumps(steps, ensure_ascii=False)}
- DATA OBJECT: {json.dumps(dg, ensure_ascii=False)}
- COLORS: Dark bg `#050A14`, Primary `{accent}`, Secondary `{sec}`, Danger `#EF4444`, Panel `#0C172B`, White `#F8FAFC`, Muted `#94A3B8`.
- LOADED FONTS: `'Archivo Black'`, `'Inter Tight'`, `'JetBrains Mono'`.

MANDATORY LAYOUT STYLE FOR THIS BEAT ({layout_hint}):
{layout_rule}

STRICT VISUAL & FACTUAL RULES:
1. Fill BOTH upper (`y=30..500`) and lower (`y=520..980`) halves of the 972x1060 stage boldly — ZERO empty black voids!
2. Keep ALL artwork & text inside `x: 28..944, y: 28..1000`, legible font `>= 24px`, ZERO overlapping text.
3. NEVER invent fake statistics or numbers not present in STEPS/DATA OBJECT/SPOKEN LINE.
4. Animate step-by-step on existing GSAP timeline `tl` between `0` and `4.8s` (and hold final completed state cleanly until `{dur:.1f}s`).
5. Pure inline SVG + GSAP JS only. NO external URLs, NO `<img>`, NO `fetch`, NO `setInterval`.

Output ONLY these exact delimiter blocks:

===STAGE_HTML===
<svg viewBox="0 0 972 1060" width="972" height="1060">
...your bespoke schematic/chart...
</svg>
===END_STAGE_HTML===

===GSAP_JS===
// GSAP timeline calls using `tl`
===END_GSAP_JS===
"""

    for attempt in range(2):
        parsed, g_src = _call_gemini_code(prompt)
        if not parsed:
            print(f"    [V7.2-CustomAnim try {attempt+1}] gemini_fail: {g_src}", flush=True)
            continue
        stage_html, gsap_js, extra_css = parsed
        ok_safe, why_safe = _is_safe_offline_snippet(stage_html, gsap_js, extra_css)
        if not ok_safe:
            print(f"    [V7.2-CustomAnim try {attempt+1}] rejected({g_src}): {why_safe}", flush=True)
            continue

        full_html = (
            SHELL_HTML
            .replace("__ACCENT__", accent)
            .replace("__SEC__", sec)
            .replace("__EYEBROW__", _esc_html(eyebrow))
            .replace("__TITLE__", _esc_html(title))
            .replace("__EXTRA_CSS__", extra_css)
            .replace("__STAGE_HTML__", stage_html)
            .replace("__GSAP_JS__", gsap_js)
        )
        ok, src = _render_hyperframes_template(full_html, {}, dur, out_mp4, three=False)
        if ok:
            ok_v, why_v = _verify_rendered_frame_not_blank(out_mp4)
            if ok_v:
                return True, f"v72_custom_gsap({layout_hint},{g_src})"
            print(f"    [V7.2-CustomAnim try {attempt+1}] visual_check_fail: {why_v}", flush=True)
        else:
            print(f"    [V7.2-CustomAnim try {attempt+1}] hf_fail: {src[:100]}", flush=True)
        out_mp4.unlink(missing_ok=True)

    # Distinct clean fallback (Horizontal Bar or Terminal Log — never repeated circle!)
    if dg and not steps:
        fb_html, fb_js, fb_css = _build_bar_fallback(dg, beat, accent, sec)
        fb_tag = "v72_bar_fallback"
    else:
        fb_html, fb_js, fb_css = _build_split_fallback(steps, beat, accent, sec)
        fb_tag = "v72_terminal_fallback"

    full_fb = (
        SHELL_HTML
        .replace("__ACCENT__", accent)
        .replace("__SEC__", sec)
        .replace("__EYEBROW__", _esc_html(eyebrow))
        .replace("__TITLE__", _esc_html(title))
        .replace("__EXTRA_CSS__", fb_css)
        .replace("__STAGE_HTML__", fb_html)
        .replace("__GSAP_JS__", fb_js)
    )
    ok_fb, src_fb = _render_hyperframes_template(full_fb, {}, dur, out_mp4, three=False)
    if ok_fb:
        return True, fb_tag
    return False, f"dyn_anim_failed:{src_fb}"