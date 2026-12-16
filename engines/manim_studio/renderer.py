"""
V27.0 Manim CE 9:16 Explainer Engine (Inspired by makefinks/manim-generator)
Works for ANY domain (Tech/AI, Finance, Science, History, Geopolitics, Business):
  Step 1: Optional LLM Bespoke Scene Code-Gen + AST Safety Check + Zero-LaTeX Guard + Traceback Auto-Fix
  Step 2: 4 Rock-Solid Built-in Studio Templates (concept_flow, metric_compare, timeline_evolution, split_versus)
  Step 3: Safe 9:16 Vertical Framing (All content in y in [-2.0, +6.2] -> NEVER collides with bottom captions!)
  Step 4: Remotion-proof 1080x1920 30fps CFR zero-B-frame MP4 output.
"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, Optional, Tuple


_FORBIDDEN_CALLS = {"Tex", "MathTex", "SingleStringMathTex", "open", "eval", "exec", "__import__", "system", "popen"}


def _is_safe_manim_code(code: str) -> Tuple[bool, str]:
    if not code or "class ExplainerScene(Scene):" not in code:
        return False, "missing ExplainerScene(Scene)"
    if any(bad in code for bad in ("MathTex(", "Tex(", "os.system", "subprocess", "import os", "import sys")):
        return False, "forbidden_latex_or_os_call"
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return False, f"syntax_error: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = getattr(node.func, "id", "") or getattr(node.func, "attr", "")
            if fn in _FORBIDDEN_CALLS:
                return False, f"forbidden_call:{fn}"
    return True, "ok"


def _call_gemini_for_manim(spec: Dict, prev_code: str = "", prev_error: str = "") -> str:
    """Use Gemini (from .env keys) to write a bespoke 9:16 Manim CE scene for this exact beat fact."""
    keys = [
        (os.getenv(k) or "").strip()
        for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_1", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_4")
        if (os.getenv(k) or "").strip()
    ]
    if not keys:
        return ""
    try:
        import httpx
    except Exception:
        return ""

    sys_rules = (
        "You are an expert Manim Community Edition v0.22 animator for 9:16 vertical documentary Shorts (Professor Of How + Vox style).\n"
        "STRICT RULES:\n"
        "1. Output ONLY raw Python code (no markdown fences). Start with `from manim import *`.\n"
        "2. Define `class ExplainerScene(Scene): def construct(self):`.\n"
        "3. NEVER use `Tex` or `MathTex` (LaTeX is NOT installed). Use ONLY `Text(..., font='Arial')`.\n"
        "4. Canvas is vertical 9:16: `frame_width=9.0`, `frame_height=16.0` (x in [-4.5, 4.5], y in [-8, 8]).\n"
        "5. SAFE ZONE: Keep ALL objects strictly inside x in [-3.8, 3.8] and y in [-1.8, 6.0]. NEVER put anything below y=-2.0 (captions live there!).\n"
        "6. Total animation duration MUST be 3.8 to 4.8 seconds. Dark studio background `#071122`, bright accents `#FACC15` (gold), `#38BDF8` (cyan), `#FFFFFF`.\n"
        "7. Every label must be crisp English (<=26 chars per line) and strictly match the given fact. Never overlap text."
    )
    user_msg = f"Create a custom visual explainer animation for this beat JSON:\n{json.dumps(spec, ensure_ascii=False)}"
    if prev_code and prev_error:
        user_msg += f"\n\nYour previous code failed with error:\n{prev_error[:400]}\nFix the code cleanly:\n{prev_code[:1800]}"

    for key in keys[:2]:
        try:
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}",
                json={
                    "contents": [{"parts": [{"text": sys_rules + "\n\n" + user_msg}]}],
                    "generationConfig": {"temperature": 0.35, "maxOutputTokens": 1800},
                },
                timeout=22,
            )
            if r.status_code == 200:
                txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                m = re.search(r"```(?:python)?\s*([\s\S]*?)```", txt)
                return (m.group(1) if m else txt).strip()
        except Exception:
            continue
    return ""


def _build_deterministic_manim_code(spec: Dict) -> str:
    """Zero-crash, high-polish 9:16 Manim CE studio templates for ANY domain (Tech, Finance, Science, History, Geopolitics)."""
    tmpl = str(spec.get("template") or "concept_flow").strip().lower()
    eyebrow = str(spec.get("eyebrow") or "VISUAL BREAKDOWN").upper()[:26]
    headline = str(spec.get("headline") or "HOW IT WORKS").upper()[:28]
    accent = str(spec.get("accent") or "#FACC15")
    secondary = str(spec.get("secondary") or "#38BDF8")
    items = spec.get("items") or []
    steps = spec.get("steps") or []

    payload_json = json.dumps(
        {
            "template": tmpl,
            "eyebrow": eyebrow,
            "headline": headline,
            "accent": accent,
            "secondary": secondary,
            "items": items[:4],
            "steps": steps[:3],
            "left_title": str(spec.get("left_title") or "BEFORE")[:14],
            "left_val": str(spec.get("left_val") or "STAGE 1")[:16],
            "right_title": str(spec.get("right_title") or "AFTER")[:14],
            "right_val": str(spec.get("right_val") or "STAGE 2")[:16],
        },
        ensure_ascii=False,
    )

    return f"""from manim import *
import json

config.pixel_width = 720
config.pixel_height = 1280
config.frame_width = 9.0
config.frame_height = 16.0
config.frame_rate = 30
config.background_color = "#071122"

SPEC = json.loads({payload_json!r})

class ExplainerScene(Scene):
    def construct(self):
        ACC = SPEC["accent"]
        SEC = SPEC["secondary"]

        # Subtle studio grid background
        grid = NumberPlane(
            x_range=[-5, 5, 1], y_range=[-8, 8, 1],
            background_line_style={{"stroke_color": "#1E3A5F", "stroke_width": 1.2, "stroke_opacity": 0.35}},
            axis_config={{"stroke_opacity": 0.0}},
        )
        self.add(grid)

        # Header Block (Safely in top zone y=4.6..6.0)
        pill = RoundedRectangle(width=4.6, height=0.62, corner_radius=0.31, fill_color="#0E294D", fill_opacity=0.95, stroke_color=SEC, stroke_width=2.5)
        pill.move_to([0, 5.75, 0])
        eb = Text(SPEC["eyebrow"], font="Arial", font_size=22, color="#BAE6FD", weight=BOLD).move_to(pill)
        if eb.width > 4.2:
            eb.scale_to_fit_width(4.2)

        title = Text(SPEC["headline"], font="Arial", font_size=36, color=WHITE, weight=BOLD).move_to([0, 4.75, 0])
        if title.width > 7.6:
            title.scale_to_fit_width(7.6)

        self.play(FadeIn(pill, shift=DOWN*0.25), FadeIn(eb), Write(title), run_time=0.65)

        tmpl = SPEC["template"]

        if tmpl == "metric_compare" and len(SPEC["items"]) >= 2:
            rows = SPEC["items"][:4]
            max_v = max([abs(float(r.get("value") or 1)) for r in rows] + [1.0])
            start_y = 3.25
            gap = 1.32
            anims = []
            for idx, r in enumerate(rows):
                y = start_y - idx * gap
                val = abs(float(r.get("value") or 1))
                frac = max(0.14, val / max_v)
                hi = bool(r.get("highlight"))
                col = ACC if hi else SEC

                lbl = Text(str(r.get("label") or f"ITEM {{idx+1}}").upper()[:12], font="Arial", font_size=26, color=ACC if hi else WHITE, weight=BOLD)
                lbl.move_to([-3.55, y + 0.34, 0], aligned_edge=LEFT)
                disp = Text(str(r.get("display") or f"{{val:g}}")[:10], font="Arial", font_size=28, color=col, weight=BOLD)
                disp.move_to([3.55, y + 0.34, 0], aligned_edge=RIGHT)

                track = RoundedRectangle(width=7.1, height=0.46, corner_radius=0.14, fill_color="#0F2340", fill_opacity=0.95, stroke_color="#1E3A5F", stroke_width=1.5)
                track.move_to([0, y - 0.14, 0])
                bar_w = max(0.65, 7.1 * frac)
                bar = RoundedRectangle(width=bar_w, height=0.46, corner_radius=0.14, fill_color=col, fill_opacity=0.95, stroke_width=0)
                bar.move_to([-3.55 + bar_w / 2.0, y - 0.14, 0])

                self.play(FadeIn(lbl), FadeIn(track), GrowFromEdge(bar, LEFT), FadeIn(disp, shift=LEFT*0.2), run_time=0.55)
            self.wait(1.1)

        elif tmpl == "timeline_evolution" and len(SPEC["items"]) >= 2:
            pts = SPEC["items"][:4]
            vals = [abs(float(p.get("value") or 1)) for p in pts]
            vmin, vmax = min(vals), max(vals)
            span = max(0.1, vmax - vmin)
            box = RoundedRectangle(width=7.6, height=4.8, corner_radius=0.3, fill_color="#0B1B33", fill_opacity=0.92, stroke_color=SEC, stroke_width=2.2)
            box.move_to([0, 1.35, 0])
            self.play(FadeIn(box), run_time=0.4)

            coords = []
            n = len(pts)
            for i, p in enumerate(pts):
                x = -2.85 + (5.7 * i / max(1, n - 1))
                y = 0.0 + ((abs(float(p.get("value") or 1)) - vmin) / span) * 2.45
                coords.append([x, y, 0])

            path = VMobject(color=ACC, stroke_width=7)
            path.set_points_as_corners(coords)
            self.play(Create(path), run_time=1.3)

            for i, (co, p) in enumerate(zip(coords, pts)):
                dot = Dot(co, radius=0.16, color=ACC if i == n - 1 else SEC)
                ring = Circle(radius=0.28, color=ACC if i == n - 1 else SEC, stroke_width=3).move_to(co)
                v_txt = Text(str(p.get("display") or p.get("value"))[:8], font="Arial", font_size=24, color=WHITE, weight=BOLD).next_to(dot, UP, buff=0.22)
                l_txt = Text(str(p.get("label") or "")[:8], font="Arial", font_size=22, color="#94A3B8", weight=BOLD).next_to(dot, DOWN, buff=0.26)
                self.play(FadeIn(dot, scale=1.3), Create(ring), FadeIn(v_txt), FadeIn(l_txt), run_time=0.35)
            self.wait(0.9)

        elif tmpl == "split_versus":
            c_left = RoundedRectangle(width=3.55, height=4.4, corner_radius=0.28, fill_color="#0E2240", fill_opacity=0.95, stroke_color=SEC, stroke_width=3)
            c_left.move_to([-1.98, 1.45, 0])
            c_right = RoundedRectangle(width=3.55, height=4.4, corner_radius=0.28, fill_color="#1D1A0E", fill_opacity=0.95, stroke_color=ACC, stroke_width=3)
            c_right.move_to([1.98, 1.45, 0])

            lt = Text(SPEC["left_title"].upper(), font="Arial", font_size=24, color="#7DD3FC", weight=BOLD).move_to([-1.98, 2.75, 0])
            lv = Text(SPEC["left_val"].upper(), font="Arial", font_size=36, color=WHITE, weight=BOLD).move_to([-1.98, 1.30, 0])
            if lv.width > 3.1:
                lv.scale_to_fit_width(3.1)

            rt = Text(SPEC["right_title"].upper(), font="Arial", font_size=24, color=ACC, weight=BOLD).move_to([1.98, 2.75, 0])
            rv = Text(SPEC["right_val"].upper(), font="Arial", font_size=36, color=ACC, weight=BOLD).move_to([1.98, 1.30, 0])
            if rv.width > 3.1:
                rv.scale_to_fit_width(3.1)

            vs_bg = Circle(radius=0.46, fill_color="#EF4444", fill_opacity=1.0, stroke_color=WHITE, stroke_width=3).move_to([0, 1.45, 0])
            vs_txt = Text("VS", font="Arial", font_size=26, color=WHITE, weight=BOLD).move_to(vs_bg)

            self.play(FadeIn(c_left, shift=RIGHT*0.4), Write(lt), FadeIn(lv, scale=1.15), run_time=0.8)
            self.play(FadeIn(c_right, shift=LEFT*0.4), Write(rt), FadeIn(rv, scale=1.15), run_time=0.8)
            self.play(GrowFromCenter(vs_bg), Write(vs_txt), run_time=0.5)
            self.wait(1.2)

        else:
            # concept_flow: 3-step vertical mechanism / cause-effect diagram (works for ANY topic!)
            steps = SPEC["steps"] or [
                {{"tag": "01 TRIGGER", "text": SPEC["headline"][:22]}},
                {{"tag": "02 MECHANISM", "text": "CORE SYSTEM SHIFT"}},
                {{"tag": "03 OUTCOME", "text": "MEASURABLE IMPACT"}},
            ]
            ys = [3.15, 1.25, -0.65]
            prev_box = None
            for idx, st in enumerate(steps[:3]):
                y = ys[idx]
                is_last = (idx == len(steps[:3]) - 1)
                col = ACC if is_last else SEC
                card = RoundedRectangle(width=7.4, height=1.32, corner_radius=0.24, fill_color="#0D1F3B" if not is_last else "#1C190B", fill_opacity=0.95, stroke_color=col, stroke_width=3)
                card.move_to([0, y, 0])
                tag = Text(str(st.get("tag") or f"STEP 0{{idx+1}}").upper()[:18], font="Arial", font_size=20, color=col, weight=BOLD)
                tag.move_to([-3.25, y + 0.30, 0], aligned_edge=LEFT)
                body = Text(str(st.get("text") or "").upper()[:28], font="Arial", font_size=27, color=WHITE, weight=BOLD)
                if body.width > 6.5:
                    body.scale_to_fit_width(6.5)
                body.move_to([-3.25, y - 0.18, 0], aligned_edge=LEFT)

                if prev_box is not None:
                    arr = Arrow(prev_box.get_bottom(), card.get_top(), buff=0.08, color=col, stroke_width=6, max_tip_length_to_length_ratio=0.35)
                    self.play(GrowArrow(arr), run_time=0.35)
                self.play(FadeIn(card, shift=UP*0.25), FadeIn(tag), Write(body), run_time=0.65)
                prev_box = card
            self.wait(1.0)
"""


def _run_manim_script(script_code: str, tmp_dir: Path) -> Tuple[Optional[Path], str]:
    tmp_dir.mkdir(parents=True, exist_ok=True)
    sc_path = tmp_dir / "scene.py"
    # Guarantee 9:16 config header is always present
    header = (
        "from manim import *\n"
        "config.pixel_width = 720\n"
        "config.pixel_height = 1280\n"
        "config.frame_width = 9.0\n"
        "config.frame_height = 16.0\n"
        "config.frame_rate = 30\n"
        "config.background_color = '#071122'\n\n"
    )
    body = script_code
    if "config.pixel_width" not in body:
        body = header + re.sub(r"^\s*from\s+manim\s+import\s+\*\s*", "", body, flags=re.M)
    sc_path.write_text(body, encoding="utf-8")

    r = subprocess.run(
        [sys.executable, "-m", "manim", "render", "--media_dir", str(tmp_dir / "media"), str(sc_path), "ExplainerScene"],
        capture_output=True, text=True, timeout=90,
    )
    mp4s = list((tmp_dir / "media").rglob("ExplainerScene.mp4"))
    if r.returncode == 0 and mp4s and mp4s[0].stat().st_size > 20_000:
        return mp4s[0], "ok"
    return None, (r.stderr or r.stdout or "manim_failed")[-500:]


def _encode_remotion_cfr(src_mp4: Path, dst_mp4: Path, min_sec: float = 5.8) -> bool:
    ff = shutil.which("ffmpeg")
    if not ff:
        shutil.copy2(src_mp4, dst_mp4)
        return dst_mp4.is_file()
    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    # Pad last crisp frame cleanly with tpad so animation stays readable until beat ends (no jarring jump!)
    vf = (
        "scale=1080:1920:flags=lanczos,setsar=1,"
        "tpad=stop_mode=clone:stop_duration=3.0,"
        "fps=30,setpts=N/30/TB,format=yuv420p"
    )
    cmd = [
        ff, "-y", "-i", str(src_mp4),
        "-t", f"{max(4.5, min_sec):.2f}",
        "-vf", vf, "-r", "30", "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-g", "15", "-keyint_min", "15", "-bf", "0",
        "-video_track_timescale", "30000", "-movflags", "+faststart",
        str(dst_mp4),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    return r.returncode == 0 and dst_mp4.is_file() and dst_mp4.stat().st_size > 30_000


def render_manim_explainer_clip(
    spec: Dict,
    out_mp4: Path,
    allow_llm_codegen: bool = True,
) -> Tuple[bool, str]:
    tmp_dir = Path(tempfile.mkdtemp(prefix="manim_v27_"))
    t0 = time.time()
    try:
        raw_mp4 = None
        src_tag = "manim_template"

        # Optional LLM Bespoke Code-Gen + Self-Healing Retry (makefinks/manim-generator pattern)
        if allow_llm_codegen and spec.get("use_llm_manim", False):
            prev_code, prev_err = "", ""
            for attempt in range(2):
                code = _call_gemini_for_manim(spec, prev_code=prev_code, prev_error=prev_err)
                ok_s, why_s = _is_safe_manim_code(code)
                if not ok_s:
                    prev_code, prev_err = code, why_s
                    continue
                cand_mp4, err_txt = _run_manim_script(code, tmp_dir / f"llm_{attempt}")
                if cand_mp4:
                    raw_mp4 = cand_mp4
                    src_tag = f"manim_llm_a{attempt+1}"
                    break
                prev_code, prev_err = code, err_txt

        # Guaranteed Zero-Crash Studio Template Render
        if raw_mp4 is None:
            det_code = _build_deterministic_manim_code(spec)
            raw_mp4, err_d = _run_manim_script(det_code, tmp_dir / "det")
            if raw_mp4 is None:
                print(f"  [ManimStudio WARN] Template render failed: {err_d[:240]}")
                return False, "manim_render_failed"
            src_tag = f"manim_{spec.get('template', 'concept_flow')}"

        if _encode_remotion_cfr(raw_mp4, out_mp4, min_sec=5.8):
            print(f"  [ManimStudio OK] {src_tag} -> {out_mp4.name} ({out_mp4.stat().st_size//1024} KB) in {time.time()-t0:.1f}s")
            return True, src_tag
        return False, "manim_ffmpeg_failed"
    except Exception as exc:
        print(f"  [ManimStudio ERR] {exc}")
        return False, "manim_exception"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
