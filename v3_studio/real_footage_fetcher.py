"""
V9.1 Real Documentary Video Footage Fetcher (NASA Open Video Library — 0 Paid APIs, Zero Pexels/Pixabay)
"""
import re
import subprocess
from pathlib import Path
from typing import Optional, Set, Tuple

import httpx

from .threejs_explainer import _find_ffmpeg

UA = "ShortsEmpireV91-Footage/1.0"


def _normalize_vertical_clip(raw_mp4: Path, out_mp4: Path, duration_sec: float = 8.0) -> bool:
    ff = _find_ffmpeg()
    if not ff or not raw_mp4.is_file():
        return False
    vf = (
        "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        "crop=1080:1920,"
        "eq=contrast=1.06:saturation=1.08:brightness=-0.02,"
        "vignette=PI/4.8,"
        "format=yuv420p"
    )
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ff, "-y", "-ss", "2", "-stream_loop", "-1", "-i", str(raw_mp4),
        "-t", f"{max(7.8, duration_sec):.2f}",
        "-vf", vf, "-r", "30", "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-g", "15", "-keyint_min", "15", "-bf", "0",
        "-video_track_timescale", "30000", "-movflags", "+faststart",
        str(out_mp4),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=65)
    return r.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 60_000


def fetch_nasa_real_video(
    query: str,
    out_mp4: Path,
    used_urls: Set[str],
    duration_sec: float = 8.0,
) -> Tuple[Optional[Path], str]:
    clean_q = " ".join(re.findall(r"[A-Za-z0-9]+", query or "")[:4])
    if not clean_q:
        return None, "empty_query"
    try:
        r = httpx.get(
            "https://images-api.nasa.gov/search",
            params={"q": clean_q, "media_type": "video"},
            headers={"User-Agent": UA},
            timeout=14,
        )
        if r.status_code != 200:
            return None, f"nasa_vid_http_{r.status_code}"
        items = ((r.json().get("collection") or {}).get("items") or [])[:6]
        for it in items:
            col_href = str(it.get("href") or "")
            if not col_href.startswith("http") or col_href in used_urls:
                continue
            r2 = httpx.get(col_href, headers={"User-Agent": UA}, timeout=12)
            if r2.status_code != 200:
                continue
            urls = [str(u) for u in (r2.json() or []) if isinstance(u, str) and u.lower().endswith(".mp4")]
            mp4_u = next((u for u in urls if "~medium.mp4" in u.lower()), None) or next((u for u in urls if "~small.mp4" in u.lower()), None) or (urls[0] if urls else "")
            if not mp4_u or mp4_u in used_urls:
                continue
            raw_tmp = out_mp4.with_suffix(".nasa_raw.mp4")
            try:
                with httpx.stream("GET", mp4_u, headers={"User-Agent": UA}, follow_redirects=True, timeout=25) as resp:
                    if resp.status_code != 200:
                        continue
                    written = 0
                    with raw_tmp.open("wb") as f:
                        for chunk in resp.iter_bytes(65536):
                            f.write(chunk)
                            written += len(chunk)
                            if written > 16_000_000:
                                break
                if written > 120_000 and _normalize_vertical_clip(raw_tmp, out_mp4, duration_sec=duration_sec):
                    used_urls.add(col_href)
                    used_urls.add(mp4_u)
                    return out_mp4, f"v91_nasa_video({clean_q[:20]})"
            finally:
                raw_tmp.unlink(missing_ok=True)
    except Exception as exc:
        return None, f"nasa_vid_err:{str(exc)[:55]}"
    return None, "nasa_vid_no_match"