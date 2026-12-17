"""
V9.3 Bespoke Auto-Aligned Animated Proof Engine
- Dynamic Topic Theme Colors (cosmos_gold, crimson_alert, emerald_wealth, bio_coral, solar_amber, cyber_cyan)
- Strict SVG ViewBox + Centering + 5% Safety-Inset Normalizer -> ZERO right-shift or bottom clipping!
- 3-Tier LLM Codegen (All Gemini Buckets -> Live NVIDIA NIM -> Cloudflare)
"""
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import httpx
import numpy as np
from PIL import Image

from .config import (
    _v721_discover_gemini_text_models,
    _v724_discover_nvidia_models,
    get_gemini_keys,
    load_env_file,
)
from .theme_engine_v93 import pick_topic_theme
from .threejs_explainer import KIT_DIR, _find_ffmpeg, _render_hyperframes_template

LAYOUT_SPECS = {
    "schematic_cutaway": (
        "CLEAN TECHNICAL CROSS-SECTION: Draw crisp labeled hardware/system parts centered in the canvas, "
        "animated signal/light paths (stroke-dashoffset arrows), and 2-3 clear callouts. Keep EVERYTHING inside x: 70..900, y: 60..940!"
    ),
    "horizontal_bar_chart": (
        "BOLD COMPARISON BAR CHART: Draw 2-3 large horizontal comparison bars with glowing fills, "
        "clear labels above each bar, big bold numeric values, and a clean bottom takeaway strip inside x: 70..900, y: 80..920!"
    ),
    "split_vs_comparison": (
        "TOP-VS-BOTTOM COMPARISON CARDS: Two symmetrical full-width cards (y: 60..440 and y: 500..880) comparing "
        "'BEFORE / OLD' vs 'AFTER / NEW' with distinct iconography and clear numbers. ZERO overflow!"
    ),
    "timeline_chain": (
        "3-STAGE VISUAL FLOW: 3 evenly spaced milestone nodes connected by glowing animated paths from top (y=120) "
        "to bottom (y=860) with bold icons and 4-word labels inside x: 80..890!"
    ),
}

SHELL_HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>
@font-face{font-family:'Archivo Black';font-weight:400;src:url(fonts/archivo-black-400-normal.woff2) format('woff2')}
@font-face{font-family:'Inter Tight';font-weight:800;src:url(fonts/inter-tight-latin-800-normal.woff2) format('woff2')}
@font-face{font-family:'JetBrains Mono';font-weight:500;src:url(fonts/jetbrains-mono-latin-500-normal.woff2) format('woff2')}
*{margin:0;padding:0;box-sizing:border-box}
html,body,#root{width:1080px;height:1920px;overflow:hidden;background:__BG__;color:#F8FAFC;font-family:'Inter Tight',sans-serif}
.bg-grid{position:absolute;inset:0;background-image:radial-gradient(circle at 50% 38%, __ACCENT__26 0%, transparent 58%), radial-gradient(circle at 80% 78%, __SEC__18 0%, transparent 50%), linear-gradient(rgba(255,255,255,0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.045) 1px, transparent 1px);background-size:100% 100%, 100% 100%, 54px 54px, 54px 54px}
.hdr{position:absolute;top:102px;left:58px;right:58px;z-index:20}
.eyebrow{display:inline-flex;align-items:center;gap:10px;padding:7px 16px;border-radius:999px;background:rgba(8,10,18,0.88);border:1.5px solid __ACCENT__88;font-family:'JetBrains Mono',monospace;font-size:18px;letter-spacing:2px;color:__ACCENT__;text-transform:uppercase;margin-bottom:12px}
.dot{width:9px;height:9px;border-radius:99px;background:__ACCENT__;box-shadow:0 0 12px __ACCENT__}
.title{font-family:'Archivo Black',sans-serif;font-size:46px;line-height:1.08;letter-spacing:0.6px;color:#F8FAFC;text-transform:uppercase}
#stage{position:absolute;left:44px;top:296px;width:992px;height:1040px;display:flex;align-items:center;justify-content:center;overflow:hidden}
#stage > svg{width:100% !important;height:100% !important;max-width:992px !important;max-height:1040px !important;display:block !important;margin:0 auto !important}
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
    console.error("V9.3 custom anim error:", err);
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


def normalize_svg_viewport(stage_html: str) -> str:
    """
    Guarantees every LLM-generated SVG is centered, scaled cleanly inside #stage,
    and padded by a 5% inner safety inset so NOTHING ever clips on the right or bottom!
    """
    m = re.search(r"<svg\b([^>]*)>(.*)</svg>", stage_html, flags=re.S | re.I)
    if not m:
        return stage_html
    attrs, inner = m.group(1), m.group(2)
    # Extract or default viewBox
    mv = re.search(r'viewBox\s*=\s*["\']([^"\']+)["\']', attrs, flags=re.I)
    if mv:
        parts = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", mv.group(1))]
        if len(parts) == 4 and parts[2] > 0 and parts[3] > 0:
            vx, vy, vw, vh = parts
            # Expand viewBox by 6% on every side for guaranteed zero clipping!
            pad_x, pad_y = vw * 0.06, vh * 0.06
            vb_str = f"{vx - pad_x:.1f} {vy - pad_y:.1f} {vw + 2*pad_x:.1f} {vh + 2*pad_y:.1f}"
        else:
            vb_str = "-50 -50 1072 1160"
    else:
        vb_str = "-50 -50 1072 1160"

    # Strip fixed width/height/viewBox/preserveAspectRatio/style to enforce clean centered fit
    clean_attrs = re.sub(r'\b(?:width|height|viewBox|preserveAspectRatio|style)\s*=\s*["\'][^"\']*["\']', "", attrs, flags=re.I).strip()
    return f'<svg {clean_attrs} viewBox="{vb_str}" width="100%" height="100%" preserveAspectRatio="xMidYMid meet">{inner}</svg>'


def _parse_code_response(raw: str) -> Tuple[str, str, str]:
    def _grab(tag: str) -> str:
        m = re.search(rf"===\s*{tag}\s*===\s*(.*?)\s*===\s*END_{tag}\s*===", raw, flags=re.S | re.I)
        if not m:
            return ""
        return re.sub(r"^```[a-zA-Z0-9_-]*\s*|\s*```$", "", m.group(1).strip(), flags=re.S).strip()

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


def _call_llm_for_code(prompt: str) -> Tuple[Optional[Tuple[str, str, str]], str]:
    load_env_file()
    errs: List[str] = []
    keys = get_gemini_keys()
    models = _v721_discover_gemini_text_models(keys)
    for model in models[:8]:
        gen_cfg: Dict = {"maxOutputTokens": 10240}
        if "2.5" in model:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
        elif any(v in model for v in ("gemini-3", "gemini-4")):
            gen_cfg["thinkingConfig"] = {"thinkingLevel": "LOW"}
        dead = False
        for k_idx, key in enumerate(keys[:3], 1):
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg},
                    timeout=40,
                )
                if r.status_code == 200:
                    parts = ((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                    raw = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
                    html, js, css = _parse_code_response(raw)
                    if html and js:
                        return (html, js, css), f"{model}#k{k_idx}"
                    errs.append(f"{model}:no_blocks")
                elif r.status_code in (400, 404):
                    errs.append(f"{model}:HTTP{r.status_code}")
                    dead = True
                    break
                else:
                    errs.append(f"{model}#k{k_idx}:HTTP{r.status_code}")
            except Exception as exc:
                errs.append(f"{model}#k{k_idx}:{str(exc)[:40]}")
            if dead:
                break

    nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if nv_key:
        for nv_model in _v724_discover_nvidia_models(nv_key)[:5]:
            try:
                r = httpx.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"},
                    json={"model": nv_model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.25, "max_tokens": 4096},
                    timeout=45,
                )
                if r.status_code == 200:
                    raw = str(r.json()["choices"][0]["message"]["content"] or "")
                    html, js, css = _parse_code_response(raw)
                    if html and js:
                        return (html, js, css), f"nvidia:{nv_model}"
                else:
                    errs.append(f"nv:{nv_model}:HTTP{r.status_code}")
            except Exception as exc:
                errs.append(f"nv:{nv_model}:{str(exc)[:40]}")

    cf_acc = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    cf_tok = (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
    if cf_acc and cf_tok:
        for cf_model in ("@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-8b-instruct-fast"):
            try:
                r = httpx.post(
                    f"https://api.cloudflare.com/client/v4/accounts/{cf_acc}/ai/run/{cf_model}",
                    headers={"Authorization": f"Bearer {cf_tok}", "Content-Type": "application/json"},
                    json={"messages": [{"role": "user", "content": prompt}], "max_tokens": 4096},
                    timeout=45,
                )
                if r.status_code == 200:
                    raw = str((r.json().get("result") or {}).get("response") or "")
                    html, js, css = _parse_code_response(raw)
                    if html and js:
                        return (html, js, css), f"cf:{cf_model}"
            except Exception as exc:
                errs.append(f"cf:{cf_model}:{str(exc)[:40]}")

    return None, " | ".join(errs[-4:])


def _is_safe_offline_snippet(html: str, js: str, css: str) -> Tuple[bool, str]:
    cleaned = re.sub(r"https?://www\.w3\.org/\d+/(?:svg|xlink|xhtml)", "", f"{html}\n{js}\n{css}", flags=re.I)
    blob = cleaned.lower()
    for b in ("http://", "https://", "<img", "<script", "fetch(", "xmlhttprequest", "setinterval(", "requestanimationframe(", "window.location", "document.write"):
        if b in blob:
            return False, f"banned:{b}"
    if len(html.strip()) < 90 or len(js.strip()) < 30:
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
                low_std = float(arr[arr.shape[0] // 2 :, :, :].std())
                best_std = max(best_std, std)
                if std > 14.0 and bright_frac > 0.04 and low_std > 9.0:
                    return True, f"ok(std={std:.1f})"
        except Exception:
            continue
        finally:
            snap.unlink(missing_ok=True)
    return False, f"weak_or_blank(std={best_std:.1f})"


def render_custom_gsap_explainer(
    beat: Dict,
    topic: str,
    out_mp4: Path,
    mood: str = "cyan_tech",
    duration_sec: float = 8.0,
    layout_hint: str = "schematic_cutaway",
) -> Tuple[bool, str]:
    if not (KIT_DIR / "anim.py").is_file():
        return False, "kit_not_installed"

    dur = max(7.8, float(duration_sec))
    th = pick_topic_theme(topic, mood)
    bg_col, panel_col, accent, sec = th["bg"], th["panel"], th["accent"], th["secondary"]

    ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
    md = beat.get("mechanism_diagram") if isinstance(beat.get("mechanism_diagram"), dict) else {}
    dg = beat.get("data_graphic") if isinstance(beat.get("data_graphic"), dict) else {}

    eyebrow = str(ex.get("eyebrow") or md.get("eyebrow") or ("VERIFIED DATA" if dg else "VISUAL BREAKDOWN")).upper()[:26]
    title = str(ex.get("title") or md.get("title") or dg.get("title") or beat.get("lower_third_tag") or "HOW IT WORKS").upper()[:30]
    steps = ex.get("callouts") or md.get("steps") or dg.get("points") or []
    rationale = str(beat.get("visual_rationale") or "")
    caption = str(beat.get("caption_text") or "")
    layout_rule = LAYOUT_SPECS.get(layout_hint, LAYOUT_SPECS["schematic_cutaway"])

    prompt = f"""You are a senior Vox / Kurzgesagt broadcast motion-graphics designer.
Design a SYMMETRICAL, PERFECTLY CENTERED animated inline SVG + GSAP 3.12 visual inside `viewBox="0 0 972 1000"` specifically illustrating THIS beat:
- TOPIC: {topic}
- THEME: {th['name']} (Bg `{bg_col}`, Panel `{panel_col}`, Primary `{accent}`, Secondary `{sec}`, Text `#F8FAFC`, Muted `#94A3B8`)
- TITLE: {title}
- SPOKEN LINE: {caption}
- VISUAL GOAL: {rationale}
- STEPS: {json.dumps(steps, ensure_ascii=False)}
- DATA: {json.dumps(dg, ensure_ascii=False)}
- FONTS: `'Archivo Black'`, `'Inter Tight'`, `'JetBrains Mono'`.

MANDATORY LAYOUT ({layout_hint}):
{layout_rule}

STRICT ALIGNMENT & SAFETY RULES (ZERO CLIPPING!):
1. Use `<svg viewBox="0 0 972 1000">` and keep EVERY single shape, card, and text strictly inside `x: 60..912` and `y: 50..940`!
2. Center all hero cards horizontally (`x="60" width="852"` -> exact center at `x=486`) so left & right margins are 100% symmetrical.
3. Legible font `>= 26px`, short labels (max 24 chars per line), ZERO overlapping or clipped text.
4. Animate smoothly on existing GSAP timeline `tl` from `0` to `4.6s` and hold cleanly until `{dur:.1f}s`.
5. Pure inline SVG + GSAP JS only. NO external URLs, NO `<img>`, NO `fetch`, NO `setInterval`.

Output ONLY these exact delimiter blocks:

===STAGE_HTML===
<svg viewBox="0 0 972 1000">
...centered bespoke animated visual...
</svg>
===END_STAGE_HTML===

===GSAP_JS===
// GSAP timeline calls using `tl`
===END_GSAP_JS===
"""

    for attempt in range(2):
        parsed, llm_src = _call_llm_for_code(prompt)
        if not parsed:
            print(f"    [V9.3-CustomAnim try {attempt+1}] llm_fail: {llm_src}", flush=True)
            continue
        stage_html, gsap_js, extra_css = parsed
        ok_safe, why_safe = _is_safe_offline_snippet(stage_html, gsap_js, extra_css)
        if not ok_safe:
            print(f"    [V9.3-CustomAnim try {attempt+1}] rejected({llm_src}): {why_safe}", flush=True)
            continue
        stage_html = normalize_svg_viewport(stage_html)
        full_html = (
            SHELL_HTML
            .replace("__BG__", bg_col)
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
                return True, f"v93_custom_gsap({th['name']},{layout_hint},{llm_src})"
            print(f"    [V9.3-CustomAnim try {attempt+1}] visual_check_fail: {why_v}", flush=True)
        else:
            print(f"    [V9.3-CustomAnim try {attempt+1}] hf_fail: {src[:100]}", flush=True)
        out_mp4.unlink(missing_ok=True)

    return False, "v93_custom_gsap_unavailable"