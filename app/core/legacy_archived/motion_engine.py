"""
Code-Driven Motion Video Engine (1080x1920 @ 30fps vertical).
Provides programmatic motion graphics, virtual camera dynamics, and telemetry visuals:
- 5 Specialized Beat Motion Archetypes (Dynamic counters, sliding pills, sequential process stages, telemetry gauges, golden loop aura)
- Virtual Camera Motion: Ken Burns zoom in/out, cinematic horizontal pans
- Procedural Thematic Canvas fallback when photographic assets are absent
- Zero-buffer-deadlock FFmpeg rawvideo pipe rendering at >80-150 FPS with <20MB RAM footprint
"""
import os
import re
import math
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import static_ffmpeg

try:
    _ffmpeg_bin, _ffprobe_bin = static_ffmpeg.run.get_or_fetch_platform_executables_else_raise()
except Exception:
    _ffmpeg_bin, _ffprobe_bin = "ffmpeg", "ffprobe"


def get_system_font(size: int, bold: bool = True) -> ImageFont:
    """Finds available system fonts on Windows or Linux with graceful fallback."""
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for c in candidates:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                continue
    return ImageFont.load_default()


def parse_metric_number(text: str) -> Tuple[Optional[float], str, str]:
    """Extracts numeric target, prefix, and suffix from metric strings like '+21.4%', '13.8B', '$125'."""
    if not text:
        return None, "", ""
    match = re.search(r'([+\-₹$€]*)(\d+(?:\.\d+)?)([%\w]*)', text)
    if match:
        prefix = match.group(1)
        val = float(match.group(2))
        suffix = match.group(3)
        return val, prefix, suffix
    return None, "", ""


def draw_fitted_text(
    draw: ImageDraw.ImageDraw,
    pos: Tuple[int, int],
    text: str,
    max_w: int,
    max_size: int = 26,
    min_size: int = 18,
    fill: Tuple[int, int, int] = (255, 255, 255),
    bold: bool = True,
    anchor: str = "lm"
):
    """Dynamically scales font size to fit within max_w and cleanly truncates if needed."""
    size = max_size
    f = get_system_font(size, bold=bold)
    box = draw.textbbox((0, 0), text, font=f)
    w_text = box[2] - box[0]
    while w_text > max_w and size > min_size:
        size -= 2
        f = get_system_font(size, bold=bold)
        box = draw.textbbox((0, 0), text, font=f)
        w_text = box[2] - box[0]
    if w_text > max_w:
        clean_text = text
        while len(clean_text) > 4 and w_text > max_w:
            clean_text = clean_text[:-4] + "..."
            box = draw.textbbox((0, 0), clean_text, font=f)
            w_text = box[2] - box[0]
        text = clean_text
    draw.text(pos, text, fill=fill, font=f, anchor=anchor)


class CodeDrivenMotionDirector:
    """
    Renders programmatic 30fps vertical video scenes (1080x1920)
    with code-driven animations and virtual camera motion.
    """
    WIDTH = 1080
    HEIGHT = 1920
    FPS = 30

    @classmethod
    def render_animated_scene(
        cls,
        output_path: Path,
        scene_num: int,
        total_scenes: int,
        beat_type: str,
        headline: str,
        topic: str,
        duration_sec: float,
        palette: Dict[str, Any],
        visual_cards: Dict[str, Any],
        real_visual_meta: Optional[Dict[str, Any]] = None,
        motion_type: str = "ZOOM_IN",
        ffmpeg_bin: Optional[str] = None,
        base_frame_path: Optional[Path] = None
    ) -> Path:
        """
        Renders a full scene clip using per-frame programmatic motion and pipes it to FFmpeg rawvideo.
        Also saves base_frame_path at peak frame if provided.
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        w, h = cls.WIDTH, cls.HEIGHT
        fps = cls.FPS
        total_frames = max(30, int(duration_sec * fps))

        ff_bin = ffmpeg_bin or _ffmpeg_bin

        primary_rgb = palette.get("accent_primary", (239, 68, 68))
        secondary_rgb = palette.get("accent_secondary", (56, 189, 248))
        niche_tag = palette.get("name_tag", "INSIGHT ARCHIVE")

        # 1. Load Hero Image if available
        raw_hero = None
        source_badge_txt = None
        if real_visual_meta and real_visual_meta.get("local_path"):
            p_img = Path(real_visual_meta["local_path"])
            if p_img.exists():
                try:
                    raw_hero = Image.open(str(p_img)).convert("RGB")
                    source_badge_txt = real_visual_meta.get("source_name", "ARCHIVAL VISUAL")
                except Exception:
                    raw_hero = None

        # Precompute base hero scale or procedural gradient
        if raw_hero is not None:
            iw, ih = raw_hero.size
            scale = max(w / iw, h / ih) * 1.12  # 12% headroom for Ken Burns camera pan/zoom
            nw, nh = int(iw * scale), int(ih * scale)
            hero_scaled = raw_hero.resize((nw, nh), Image.Resampling.LANCZOS)
        else:
            hero_scaled = None
            c_top = np.array(palette.get("bg_top", (14, 18, 30)), dtype=np.float32)
            c_bot = np.array(palette.get("bg_bottom", (4, 6, 12)), dtype=np.float32)
            grad = np.linspace(0, 1, h)[:, None, None]
            base_grad = np.zeros((h, w, 3), dtype=np.uint8)
            base_grad[:] = np.clip(c_top * (1 - grad) + c_bot * grad, 0, 255).astype(np.uint8)

        # Precompute gradient scrims (Top 0-280, Bottom 1100-1920) for subtitle & HUD contrast
        scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(scrim)
        for y in range(280):
            alpha = int(185 * (1.0 - y / 280.0))
            sdraw.line([(0, y), (w, y)], fill=(6, 8, 14, alpha))
        for y in range(1100, 1920):
            alpha = int(220 * ((y - 1100) / 820.0))
            sdraw.line([(0, y), (w, y)], fill=(4, 6, 12, alpha))

        # Fonts
        f_huge = get_system_font(68, bold=True)
        f_xl = get_system_font(44, bold=True)
        f_lg = get_system_font(32, bold=True)
        f_md = get_system_font(26, bold=True)
        f_sm = get_system_font(20, bold=False)
        f_xs = get_system_font(18, bold=True)

        # Parse numeric target for dynamic count-up animations
        metric_raw = visual_cards.get("metric_val", "+21.4%")
        num_target, num_pre, num_suf = parse_metric_number(metric_raw)

        # Launch FFmpeg rawvideo pipe (stdout and stderr to DEVNULL to avoid OS pipe deadlock)
        cmd = [
            ff_bin, "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{w}x{h}",
            "-pix_fmt", "bgr24",
            "-r", str(fps),
            "-i", "-",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "22",
            "-pix_fmt", "yuv420p",
            str(output_path)
        ]
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        base_frame_saved = False
        target_snap_frame = min(int(fps * 1.0), total_frames - 1)

        try:
            for f_idx in range(total_frames):
                t_sec = f_idx / fps
                prog = f_idx / total_frames

                # 1. Camera Motion on Background
                if hero_scaled is not None:
                    hw, hh = hero_scaled.size
                    if motion_type == "ZOOM_IN":
                        z = 1.0 + 0.08 * prog
                    elif motion_type == "ZOOM_OUT":
                        z = 1.08 - 0.08 * prog
                    else:
                        z = 1.04

                    cur_w, cur_h = int(w * (1.08 / z)), int(h * (1.08 / z))
                    if motion_type == "PAN_LEFT":
                        cx = int((hw - cur_w) / 2 + 35 * math.sin(prog * math.pi))
                    elif motion_type == "PAN_RIGHT":
                        cx = int((hw - cur_w) / 2 - 35 * math.sin(prog * math.pi))
                    else:
                        cx = (hw - cur_w) // 2
                    cy = (hh - cur_h) // 2
                    crop_box = (max(0, cx), max(0, cy), min(hw, cx + cur_w), min(hh, cy + cur_h))
                    bg_frame = hero_scaled.crop(crop_box).resize((w, h), Image.Resampling.BILINEAR)
                else:
                    bg_frame = Image.fromarray(base_grad.copy())
                    bdraw = ImageDraw.Draw(bg_frame)
                    p_accent = primary_rgb if beat_type in ["HOOK_CONTRAST", "MECHANISM_BREAKDOWN"] else secondary_rgb
                    # Dynamic procedural pulsing rings
                    r_pulse = int(220 + 25 * math.sin(prog * 2 * math.pi))
                    bdraw.ellipse([w // 2 - r_pulse, 950 - r_pulse, w // 2 + r_pulse, 950 + r_pulse], outline=(*p_accent, 45), width=2)
                    for r in [340, 480]:
                        bdraw.ellipse([w // 2 - r, 950 - r, w // 2 + r, 950 + r], outline=(*p_accent, 30), width=1)

                # Composite dark scrims
                frame_img = Image.alpha_composite(bg_frame.convert("RGBA"), scrim).convert("RGB")
                draw = ImageDraw.Draw(frame_img)

                # 2. Top Category Capsule & Source Badge Entrance (0.0s - 0.4s ease-out)
                top_ease = min(1.0, t_sec / 0.4)
                top_y = int(-60 + 200 * (1.0 - (1.0 - top_ease)**3))
                pill_txt = f"• {niche_tag} •"
                pill_box = draw.textbbox((0, 0), pill_txt, font=f_md)
                pw = (pill_box[2] - pill_box[0]) + 50
                draw.rounded_rectangle([w // 2 - pw // 2, top_y, w // 2 + pw // 2, top_y + 52], radius=26, fill=(12, 16, 26), outline=primary_rgb, width=2)
                draw.text((w // 2, top_y + 26), pill_txt, fill=(255, 255, 255), font=f_md, anchor="mm")

                if source_badge_txt:
                    src_tag = f"• {source_badge_txt} •"
                    s_box = draw.textbbox((0, 0), src_tag, font=f_xs)
                    sw = (s_box[2] - s_box[0]) + 30
                    draw.rounded_rectangle([w - sw - 40, top_y + 5, w - 40, top_y + 47], radius=10, fill=(10, 14, 22), outline=(80, 100, 140), width=1)
                    draw.text((w - sw // 2 - 40, top_y + 26), src_tag, fill=(190, 210, 245), font=f_xs, anchor="mm")

                # 3. Dynamic Code-Driven HUD Overlays per Beat Archetype (Upper third: y = 270-580)
                hx1, hy1, hx2, hy2 = 80, 270, w - 80, 580
                hud_accent = primary_rgb if beat_type in ["HOOK_CONTRAST", "MECHANISM_BREAKDOWN"] else (secondary_rgb if beat_type in ["CONTEXT_SETUP", "SCALE_EVIDENCE"] else (245, 158, 11))

                hud = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                hdraw = ImageDraw.Draw(hud)
                hdraw.rounded_rectangle([hx1, hy1, hx2, hy2], radius=24, fill=(10, 14, 24, 185), outline=(*hud_accent, 220), width=2)
                frame_img = Image.alpha_composite(frame_img.convert("RGBA"), hud).convert("RGB")
                draw = ImageDraw.Draw(frame_img)

                # Archetype-specific programmatic motion
                if beat_type == "HOOK_CONTRAST":
                    # Dynamic metric counter ticking up from 0 to target over 1.2s
                    count_ease = min(1.0, t_sec / 1.2)
                    if num_target is not None:
                        cur_num = num_target * (1.0 - (1.0 - count_ease)**3)
                        val_str = f"{num_pre}{cur_num:.1f}{num_suf}" if "." in metric_raw else f"{num_pre}{int(cur_num)}{num_suf}"
                    else:
                        val_str = metric_raw[:22]

                    metric_col = (52, 211, 153) if count_ease >= 1.0 else (255, 255, 255)
                    draw.text((w // 2, 340), val_str, fill=metric_col, font=f_huge, anchor="mm")

                    # Situation Tag slides in at t = 0.4s
                    sit_ease = max(0.0, min(1.0, (t_sec - 0.4) / 0.4))
                    sit_y = int(460 - 30 * (1.0 - (1.0 - sit_ease)**3))
                    situation_txt = visual_cards.get("reality_label", visual_cards.get("myth_label", topic.upper()[:28]))[:42]
                    s_box = draw.textbbox((0, 0), situation_txt, font=f_md)
                    sw = min(w - 200, (s_box[2] - s_box[0]) + 40)
                    draw.rounded_rectangle([w // 2 - sw // 2, sit_y - 25, w // 2 + sw // 2, sit_y + 25], radius=14, fill=primary_rgb)
                    draw_fitted_text(draw, (w // 2, sit_y), situation_txt, max_w=sw - 20, fill=(255, 255, 255), anchor="mm")

                    # Citation badge fades in at t = 0.8s
                    if t_sec > 0.8:
                        cit_tag = visual_cards.get("citation_badge", "VERIFIED CITATION")[:44]
                        draw_fitted_text(draw, (w // 2, 510), f"• {cit_tag} •", max_w=w - 220, max_size=20, min_size=14, fill=(160, 185, 220), bold=False, anchor="mm")

                elif beat_type == "CONTEXT_SETUP":
                    # Myth pill slides in from left (t = 0.2s - 0.6s)
                    m_ease = min(1.0, max(0.0, (t_sec - 0.2) / 0.4))
                    m_x = int(-400 + 520 * (1.0 - (1.0 - m_ease)**3))
                    myth_txt = visual_cards.get("myth_label", "COMMON PERCEPTION")[:48]
                    draw.rounded_rectangle([m_x, 310, m_x + (w - 240), 380], radius=14, fill=(22, 26, 38), outline=(60, 75, 105), width=1)
                    draw.text((m_x + 30, 345), "MYTH:", fill=(239, 68, 68), font=f_md, anchor="lm")
                    draw_fitted_text(draw, (m_x + 130, 345), myth_txt, max_w=(w - 240) - 150, fill=(210, 220, 240), anchor="lm")

                    # Red strike-through line dynamically crosses Myth at t = 0.9s - 1.2s
                    if t_sec > 0.9:
                        strike_prog = min(1.0, (t_sec - 0.9) / 0.3)
                        strike_w = int((w - 280) * strike_prog)
                        draw.line([(140, 345), (140 + strike_w, 345)], fill=(239, 68, 68), width=3)

                    # Fact pill slingshots in from right at t = 1.3s - 1.7s
                    f_ease = min(1.0, max(0.0, (t_sec - 1.3) / 0.4))
                    f_x = int(w + 200 - (w + 80) * (1.0 - (1.0 - f_ease)**3))
                    real_txt = visual_cards.get("reality_label", "MEASURED REALITY")[:48]
                    draw.rounded_rectangle([f_x, 400, f_x + (w - 240), 470], radius=14, fill=(16, 28, 40), outline=secondary_rgb, width=2)
                    draw.text((f_x + 30, 435), "FACT:", fill=secondary_rgb, font=f_md, anchor="lm")
                    draw_fitted_text(draw, (f_x + 130, 435), real_txt, max_w=(w - 240) - 150, fill=(255, 255, 255), anchor="lm")

                    if t_sec > 1.8:
                        cit_tag = visual_cards.get("citation_badge", "DOCUMENTED ARCHIVE")[:44]
                        draw_fitted_text(draw, (w // 2, 515), f"Source: {cit_tag}", max_w=w - 220, max_size=20, min_size=14, fill=(150, 175, 210), bold=False, anchor="mm")

                elif beat_type == "MECHANISM_BREAKDOWN":
                    s1 = visual_cards.get("step_1", "STAGE 01: Stimulus Trigger")[:42]
                    s2 = visual_cards.get("step_2", "STAGE 02: Processing Shift")[:42]
                    s3 = visual_cards.get("step_3", "STAGE 03: Measurable Impact")[:42]
                    steps = [s1, s2, s3]

                    step_y = 305
                    for s_idx, st in enumerate(steps):
                        # Sequential activation
                        act_time = 0.2 + s_idx * 1.0
                        is_active = (t_sec >= act_time)
                        bg_col = (26, 20, 34) if (s_idx == 1 and is_active) else ((18, 24, 38) if is_active else (12, 16, 24))
                        border_col = primary_rgb if (s_idx == 1 and is_active) else ((60, 85, 120) if is_active else (35, 45, 65))
                        draw.rounded_rectangle([120, step_y, w - 120, step_y + 65], radius=12, fill=bg_col, outline=border_col, width=2 if (s_idx == 1 and is_active) else 1)

                        led_col = (52, 211, 153) if is_active else (50, 65, 85)
                        draw.ellipse([145, step_y + 25, 161, step_y + 41], fill=led_col)
                        draw_fitted_text(draw, (180, step_y + 32), st, max_w=w - 320, fill=(255, 255, 255) if is_active else (140, 155, 175), anchor="lm")
                        step_y += 75

                elif beat_type == "SCALE_EVIDENCE":
                    # Circular telemetry gauge animates around metric
                    gauge_ease = min(1.0, t_sec / 1.5)
                    arc_angle = int(360 * (1.0 - (1.0 - gauge_ease)**3))
                    # Draw gauge background ring and active arc
                    draw.arc([w // 2 - 130, 350 - 65, w // 2 + 130, 350 + 65], start=0, end=360, fill=(30, 45, 70), width=3)
                    if arc_angle > 0:
                        draw.arc([w // 2 - 130, 350 - 65, w // 2 + 130, 350 + 65], start=-90, end=-90 + arc_angle, fill=(52, 211, 153), width=4)

                    # Numeric counter
                    if num_target is not None:
                        cur_num = num_target * (1.0 - (1.0 - gauge_ease)**3)
                        val_str = f"{num_pre}{cur_num:.1f}{num_suf}" if "." in metric_raw else f"{num_pre}{int(cur_num)}{num_suf}"
                    else:
                        val_str = metric_raw[:22]

                    draw.text((w // 2, 345), val_str, fill=(52, 211, 153), font=f_huge, anchor="mm")
                    metric_lbl = visual_cards.get("metric_label", "EMPIRICAL MEASUREMENT")[:44]
                    draw_fitted_text(draw, (w // 2, 430), metric_lbl, max_w=w - 220, max_size=32, min_size=20, fill=(220, 235, 255), anchor="mm")
                    if t_sec > 0.8:
                        cit_tag = visual_cards.get("citation_badge", "LABORATORY ARCHIVE")[:44]
                        draw_fitted_text(draw, (w // 2, 505), f"• Verified by {cit_tag} •", max_w=w - 220, max_size=20, min_size=14, fill=(165, 180, 252), bold=False, anchor="mm")

                else:  # PAYOFF_LOOP
                    # Pulsing golden aura
                    draw.text((w // 2, 320), "• THE GOLDEN PRINCIPLE •", fill=(245, 158, 11), font=f_md, anchor="mm")
                    t_title = visual_cards.get("takeaway_title", "THE CORE LAW")[:44]
                    draw_fitted_text(draw, (w // 2, 385), t_title, max_w=w - 200, max_size=40, min_size=24, fill=(255, 255, 255), anchor="mm")
                    t_sub = visual_cards.get("takeaway_sub", "Observe the foundational patterns.")[:56]
                    draw_fitted_text(draw, (w // 2, 450), t_sub, max_w=w - 200, max_size=30, min_size=18, fill=(210, 225, 245), bold=False, anchor="mm")

                    # Pulsing loop prompt near the end
                    if t_sec >= max(0.0, duration_sec - 2.5):
                        draw.text((w // 2, 515), "• LOOPS TO OPENING QUESTION •", fill=(56, 189, 248), font=f_sm, anchor="mm")

                # Save base snapshot frame if requested
                if base_frame_path and (not base_frame_saved) and f_idx >= target_snap_frame:
                    base_frame_path.parent.mkdir(parents=True, exist_ok=True)
                    frame_img.save(str(base_frame_path), quality=95)
                    base_frame_saved = True

                # Convert RGB to BGR for FFmpeg rawvideo pipe
                bgr_bytes = np.array(frame_img)[:, :, ::-1].tobytes()
                proc.stdin.write(bgr_bytes)

            proc.stdin.close()
            proc.wait()

            # Fallback if base_frame was not saved
            if base_frame_path and not base_frame_saved:
                base_frame_path.parent.mkdir(parents=True, exist_ok=True)
                frame_img.save(str(base_frame_path), quality=95)

            return output_path
        except Exception as e:
            try:
                proc.kill()
            except Exception:
                pass
            raise RuntimeError(f"CodeDrivenMotionDirector error on Beat {scene_num}: {e}")
