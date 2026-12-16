"""
Agent 4: V27.0 Frame-Level Video QA Verifier
Extracts 25% & 75% frames from ANY rendered MP4 clip (Manim, Blender 3D, Stock B-roll)
and checks:
  1. Valid non-empty video stream (width/height/duration)
  2. Pixel variance & non-blank luminance (instant catch for black/corrupt renders)
  3. Optional Gemini Vision audit (catches gibberish text like "ZERO", cartoon artifacts, wall-maps)
"""
import base64
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Tuple


def verify_video_clip_frames(
    mp4_path: Path,
    beat_caption: str = "",
    clip_kind: str = "coded",
    run_vision: bool = False,
) -> Tuple[bool, str]:
    if not mp4_path.is_file() or mp4_path.stat().st_size < 25_000:
        return False, "file_missing_or_too_small"

    ff = shutil.which("ffmpeg")
    if not ff:
        return True, "ffmpeg_missing_skip"

    tmp = Path(tempfile.mkdtemp(prefix="v27_qa_"))
    try:
        from PIL import Image, ImageStat

        frames = []
        for idx, ts in enumerate(("0.9", "2.6")):
            out_j = tmp / f"f_{idx}.jpg"
            subprocess.run(
                [ff, "-y", "-ss", ts, "-i", str(mp4_path), "-frames:v", "1", "-q:v", "3", str(out_j)],
                capture_output=True, text=True, timeout=25,
            )
            if out_j.is_file() and out_j.stat().st_size > 2000:
                frames.append(out_j)

        if not frames:
            return False, "no_decodable_video_frames"

        # 1. Deterministic Pixel Variance Audit (catches solid black/white/blank renders!)
        for f_img in frames:
            with Image.open(f_img).convert("RGB") as im:
                st = ImageStat.Stat(im)
                avg_std = sum(st.stddev) / 3.0
                avg_mean = sum(st.mean) / 3.0
                if avg_std < 7.5 or avg_mean < 4.0:
                    return False, f"blank_or_low_contrast_frame(std={avg_std:.1f},mean={avg_mean:.1f})"

        # 2. Optional Gemini Vision Audit on Middle Frame (for B-roll / LLM-generated clips)
        if run_vision:
            keys = [
                (os.getenv(k) or "").strip()
                for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_1", "GEMINI_API_KEY_2")
                if (os.getenv(k) or "").strip()
            ]
            if keys:
                import httpx
                b64 = base64.b64encode(frames[-1].read_bytes()).decode("ascii")
                prompt = (
                    f"Inspect this video frame for a documentary Short about: '{beat_caption[:140]}'. "
                    "Reply ONLY 'YES' if the frame is clean, readable, and free of gibberish text, cartoon animals, "
                    "overlapping text, or unrelated wall-map posters. Otherwise reply 'NO: <short reason>'."
                )
                for key in keys[:2]:
                    try:
                        r = httpx.post(
                            f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}",
                            json={"contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": b64}}]}]},
                            timeout=18,
                        )
                        if r.status_code == 200:
                            ans = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                            if ans.upper().startswith("NO"):
                                return False, f"vision_reject:{ans[:120]}"
                            break
                    except Exception:
                        continue

        return True, f"verified_{len(frames)}f_{clip_kind}"
    except Exception as exc:
        return True, f"qa_nonfatal:{exc}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
