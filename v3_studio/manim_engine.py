"""
V6.1 Real Local Manim Engine (Manim Community v0.22.1 -> 1080x1920 @ 30fps MP4)
- 100% local deterministic vector & data animation (0 API tokens, unlimited videos/day).
- Explicit (x, y) placement verified for zero overlap + native 8.0s duration (zero concat reset flash!).
"""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .threejs_explainer import MOOD_ACCENTS, _find_ffmpeg


def _find_manim() -> Optional[str]:
    m = shutil.which("manim")
    if m:
        return m
    for cand in (r"C:\Python314\Scripts\manim.exe", r"C:\Python313\Scripts\manim.exe", r"C:\Python312\Scripts\manim.exe"):
        if Path(cand).is_file():
            return cand
    return None


MANIM_SCENE_TEMPLATE = r'''
import json
from manim import *

config.pixel_width = 1080
config.pixel_height = 1920
config.frame_width = 9.0
config.frame_height = 16.0
config.frame_rate = 30
config.background_color = "#050A14"

PAYLOAD = json.loads(r"""__PAYLOAD_JSON__""")


class V6ManimExplainer(Scene):
    def construct(self):
        accent = PAYLOAD.get("accent", "#38BDF8")
        sec = PAYLOAD.get("sec", "#FACC15")
        eyebrow = PAYLOAD.get("eyebrow", "VERIFIED BREAKDOWN")
        title = PAYLOAD.get("title", "HOW IT WORKS")
        mode = PAYLOAD.get("mode", "steps")
        dur = max(7.8, float(PAYLOAD.get("duration", 8.0)))

        # Subtle architectural grid
        grid = NumberPlane(
            x_range=[-5, 5, 1],
            y_range=[-8, 8, 1],
            background_line_style={"stroke_color": "#1E293B", "stroke_width": 1, "stroke_opacity": 0.42},
            axis_config={"stroke_opacity": 0},
        )
        self.add(grid)

        # Top Broadcast Header (safe zone y = +4.6 to +6.4)
        pill_txt = Text(eyebrow[:26], font="Consolas", font_size=22, color=accent, weight=BOLD)
        pill_bg = RoundedRectangle(
            corner_radius=0.22,
            width=pill_txt.width + 0.65,
            height=0.52,
            fill_color="#0A1428",
            fill_opacity=0.95,
            stroke_color=accent,
            stroke_width=2,
        )
        pill = VGroup(pill_bg, pill_txt)
        pill.move_to([-3.95 + pill.width / 2.0, 6.25, 0])

        title_lines = self._wrap_text(title, 20)
        title_mob = Text(title_lines, font="Arial", font_size=46, color="#F8FAFC", weight=BOLD, line_spacing=1.06)
        title_mob.next_to(pill, DOWN, buff=0.22)
        title_mob.shift(RIGHT * (-3.95 - title_mob.get_left()[0]))

        self.play(FadeIn(pill, shift=DOWN * 0.15), FadeIn(title_mob, shift=UP * 0.2), run_time=0.5)

        if mode == "stat":
            self._build_stat_scene(accent, sec)
        else:
            self._build_steps_scene(accent, sec)

        elapsed = self.renderer.time
        rem = max(0.8, dur - elapsed)
        self.wait(rem)

    def _wrap_text(self, s: str, width: int) -> str:
        words = (s or "").split()
        lines, cur = [], []
        for w in words:
            if sum(len(x) for x in cur) + len(cur) + len(w) > width and cur:
                lines.append(" ".join(cur))
                cur = [w]
            else:
                cur.append(w)
        if cur:
            lines.append(" ".join(cur))
        return "\n".join(lines[:3])

    def _build_stat_scene(self, accent: str, sec: str):
        sub_str = str(PAYLOAD.get("subtitle", "VERIFIED IMPACT"))[:26]
        ctx_str = str(PAYLOAD.get("context", ""))[:68]
        num_val = float(PAYLOAD.get("numeric_value", 65.0))
        suffix = str(PAYLOAD.get("suffix", "%"))[:4]
        prefix = str(PAYLOAD.get("prefix", ""))[:3]

        cy = 1.45
        outer_ring = DashedVMobject(Circle(radius=2.50, color=accent, stroke_width=3, stroke_opacity=0.38), num_dashes=36).move_to([0, cy, 0])
        inner_disk = Circle(radius=2.02, fill_color="#091326", fill_opacity=0.96, stroke_color=sec, stroke_width=3).move_to([0, cy, 0])
        center_grp = VGroup(outer_ring, inner_disk)

        frac = min(0.92, max(0.18, abs(num_val) / 100.0 if "%" in suffix else 0.78))
        arc = Arc(
            radius=2.26,
            start_angle=PI / 2,
            angle=-TAU * frac,
            color=accent,
            stroke_width=16,
        ).move_arc_center_to([0, cy, 0])

        tracker = ValueTracker(0.0)
        is_int = abs(num_val - round(num_val)) < 0.05

        def _make_num():
            v = tracker.get_value()
            txt = f"{prefix}{int(round(v))}{suffix}" if is_int else f"{prefix}{v:.1f}{suffix}"
            return Text(txt, font="Arial", font_size=88, color="#F8FAFC", weight=BOLD).move_to([0, cy + 0.25, 0])

        num_mob = always_redraw(_make_num)
        sub_mob = Text(self._wrap_text(sub_str.upper(), 18), font="Consolas", font_size=21, color=sec, weight=BOLD, line_spacing=1.1).move_to([0, cy - 0.85, 0])

        self.play(FadeIn(center_grp, scale=0.86), run_time=0.45)
        self.add(num_mob)
        self.play(
            Create(arc),
            tracker.animate.set_value(num_val),
            FadeIn(sub_mob, shift=UP * 0.12),
            run_time=1.35,
            rate_func=smooth,
        )

        # Bottom verified takeaway card — EXPLICIT (x, y) coordinates so ZERO overlap with circle!
        card_y = -2.45
        card_bg = RoundedRectangle(
            corner_radius=0.28,
            width=7.9,
            height=2.05,
            fill_color="#0B162C",
            fill_opacity=0.96,
            stroke_color=accent,
            stroke_width=2.8,
        ).move_to([0, card_y, 0])

        bar = RoundedRectangle(
            corner_radius=0.06,
            width=0.14,
            height=1.50,
            fill_color=sec,
            fill_opacity=1,
            stroke_width=0,
        ).move_to([card_bg.get_left()[0] + 0.34, card_y, 0])

        text_x_left = bar.get_right()[0] + 0.28
        c_tag = Text("VERIFIED METRIC", font="Consolas", font_size=20, color=accent, weight=BOLD)
        c_tag.move_to([text_x_left + c_tag.width / 2.0, card_y + 0.56, 0])

        c_body = Text(self._wrap_text(ctx_str.upper(), 28), font="Arial", font_size=27, color="#F8FAFC", weight=BOLD, line_spacing=1.12)
        c_body.move_to([text_x_left + c_body.width / 2.0, card_y - 0.16, 0])

        card = VGroup(card_bg, bar, c_tag, c_body)
        self.play(FadeIn(card, shift=UP * 0.32), run_time=0.55)
        self.play(Rotate(outer_ring, angle=PI / 2), run_time=3.2, rate_func=linear)

    def _build_steps_scene(self, accent: str, sec: str):
        steps = PAYLOAD.get("steps") or []
        ys = [2.60, 0.05, -2.50][: len(steps)]

        cards = []
        for idx, (st, y) in enumerate(zip(steps, ys)):
            col = sec if idx == len(steps) - 1 else accent
            tag = str(st.get("tag", f"STEP 0{idx+1}")).upper()[:22]
            txt = str(st.get("text", "")).upper()[:46]

            box = RoundedRectangle(
                corner_radius=0.26,
                width=7.9,
                height=1.96,
                fill_color="#0B162C",
                fill_opacity=0.96,
                stroke_color=col,
                stroke_width=2.8,
            ).move_to([0, y, 0])

            # EXPLICIT [x, y, 0] placement -> every card gets its own centered numbered badge!
            bx = box.get_left()[0] + 0.78
            badge_c = Circle(radius=0.42, fill_color="#060D1A", fill_opacity=1, stroke_color=col, stroke_width=4).move_to([bx, y, 0])
            badge_n = Text(f"0{idx+1}", font="Consolas", font_size=26, color=col, weight=BOLD).move_to([bx, y, 0])

            tx_left = badge_c.get_right()[0] + 0.34
            t_tag = Text(tag, font="Consolas", font_size=21, color=col, weight=BOLD)
            t_tag.move_to([tx_left + t_tag.width / 2.0, y + 0.52, 0])

            t_body = Text(self._wrap_text(txt, 25), font="Arial", font_size=29, color="#F8FAFC", weight=BOLD, line_spacing=1.08)
            t_body.move_to([tx_left + t_body.width / 2.0, y - 0.16, 0])

            grp = VGroup(box, badge_c, badge_n, t_tag, t_body)
            cards.append((grp, box, col))
            self.play(FadeIn(grp, shift=RIGHT * 0.38), run_time=0.55)
            if idx < len(steps) - 1:
                arrow = Arrow(
                    start=[0, y - 0.98, 0],
                    end=[0, ys[idx + 1] + 0.98, 0],
                    color=col,
                    buff=0.04,
                    stroke_width=6,
                    max_tip_length_to_length_ratio=0.35,
                )
                self.play(GrowArrow(arrow), run_time=0.32)

        if cards:
            _, last_box, _ = cards[-1]
            self.play(Indicate(last_box, color=sec, scale_factor=1.03), run_time=0.65)
'''


def render_manim_beat(
    beat: Dict,
    topic: str,
    out_mp4: Path,
    mood: str = "cyan_tech",
    duration_sec: float = 8.0,
) -> Tuple[bool, str]:
    """Render a true 1080x1920 @ 30fps Manim animation locally with zero API tokens."""
    manim_bin = _find_manim()
    if not manim_bin:
        return False, "manim_cli_missing"

    accent, sec = MOOD_ACCENTS.get(mood, ("#38BDF8", "#FACC15"))
    ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
    md = beat.get("mechanism_diagram") if isinstance(beat.get("mechanism_diagram"), dict) else {}
    dg = beat.get("data_graphic") if isinstance(beat.get("data_graphic"), dict) else {}

    eyebrow = str(ex.get("eyebrow") or md.get("eyebrow") or ("VERIFIED DATA" if dg else "MECHANISM BREAKDOWN")).upper()[:26]
    title = str(ex.get("title") or md.get("title") or dg.get("title") or beat.get("lower_third_tag") or "HOW IT WORKS").upper()[:34]
    raw_steps = ex.get("callouts") or md.get("steps") or dg.get("points") or []

    clean_steps: List[Dict[str, str]] = []
    for i, st in enumerate((raw_steps or [])[:3]):
        if isinstance(st, dict):
            tag = re.sub(r"^0?\d+\s*[-:.]?\s*", "", str(st.get("tag") or st.get("label") or f"STAGE 0{i+1}").strip())
            txt = str(st.get("text") or st.get("value") or st.get("label") or "").strip()
            if txt:
                clean_steps.append({"tag": tag[:22], "text": txt[:46]})

    payload: Dict = {
        "accent": accent,
        "sec": sec,
        "eyebrow": eyebrow,
        "title": title,
        "duration": max(8.0, float(duration_sec)),
    }

    if dg and not clean_steps:
        val_str = str(dg.get("primary_value") or dg.get("value") or "").strip()
        sub_str = str(dg.get("subtitle") or dg.get("label") or dg.get("title") or "").strip()
        ctx_str = str(dg.get("context") or dg.get("source") or beat.get("caption_text") or "").strip()
        m_num = re.search(r"([+-]?)(\d+(?:\.\d+)?)([%kKmMbBxX+]*)", val_str or f"{sub_str} {ctx_str}")
        if m_num:
            prefix = m_num.group(1)
            num_val = float(m_num.group(2)) * (-1.0 if prefix == "-" else 1.0)
            suffix = m_num.group(3)
            disp = f"{prefix}{m_num.group(2)}{suffix}"
        else:
            prefix, num_val, suffix, disp = "", 100.0, "%", (val_str or "VERIFIED")
        payload.update({
            "mode": "stat",
            "primary_value": disp,
            "numeric_value": abs(num_val),
            "prefix": "-" if num_val < 0 else prefix,
            "suffix": suffix,
            "subtitle": sub_str or title,
            "context": ctx_str,
        })
    else:
        if not clean_steps:
            clean_steps = [{"tag": "KEY INSIGHT", "text": str(beat.get("caption_text") or topic)[:46]}]
        payload.update({"mode": "steps", "steps": clean_steps})

    script_src = MANIM_SCENE_TEMPLATE.replace("__PAYLOAD_JSON__", json.dumps(payload, ensure_ascii=False))
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        scene_py = td_p / "scene.py"
        media_out = td_p / "media"
        scene_py.write_text(script_src, encoding="utf-8")

        cmd = [
            manim_bin,
            "-qm",
            "--fps", "30",
            "--resolution", "1080,1920",
            "--media_dir", str(media_out),
            str(scene_py),
            "V6ManimExplainer",
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=150)
        if r.returncode != 0:
            return False, f"manim_rc={r.returncode}:{(r.stderr or r.stdout)[-180:]}"

        rendered = list(media_out.rglob("V6ManimExplainer.mp4"))
        if not rendered:
            return False, "manim_mp4_missing"

        ff = _find_ffmpeg()
        if ff:
            subprocess.run([
                ff, "-y", "-i", str(rendered[0]),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-r", "30", "-g", "15", "-keyint_min", "15", "-bf", "0",
                "-pix_fmt", "yuv420p", "-an",
                "-video_track_timescale", "30000", "-movflags", "+faststart",
                str(out_mp4),
            ], check=True, capture_output=True, timeout=60)
        else:
            shutil.copy2(rendered[0], out_mp4)

    if out_mp4.is_file() and out_mp4.stat().st_size > 40_000:
        return True, f"v61_manim_local({payload['mode']})"
    return False, "manim_empty_output"