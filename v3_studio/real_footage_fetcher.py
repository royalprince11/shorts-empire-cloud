"""
V9.3 Real Documentary Video Footage Fetcher (NASA Open Video Library + Black Title-Card Rejection)
- Probes multiple timestamps (8s, 18s, 28s, 40s) and rejects black intro title slates automatically!
"""
import re
import subprocess
from pathlib import Path
from typing import Optional, Set, Tuple

import httpx
import numpy as np
from PIL import Image

from .threejs_explainer import _find_ffmpeg

UA = "ShortsEmpireV93-Footage/1.0"


def _score_video_frame_richness(frame_jpg: Path) -> float:
    """Return 0.0 for black title cards / monochrome text slates; higher for rich real footage."""
    try:
        with Image.open(frame_jpg).convert("RGB") as im:
            arr = np.asarray(im.resize((96, 96)), dtype=np.float32)
            mean_lum = float(arr.mean())
            if mean_lum < 18.0:
                return 0.0
            black_frac = float((arr.max(axis=2) < 28.0).mean())
            if black_frac > 0.72:
                return 0.0
            # Reject pure monochrome white-on-black text slates (R~G~B across almost all pixels)
            chroma = np.abs(arr[:, :, 0] - arr[:, :, 1]) + np.abs(arr[:, :, 1] - arr[:, :, 2])
            if float(chroma.mean()) < 7.5 and black_frac > 0.45:
                return 0.0
            std = float(arr.std())
            if std < 18.0:
                return 0.0
            return std * (1.0 - black_frac * 0.7)
    except Exception:
        return 0.0


def _find_best_non_slate_start(raw_mp4: Path) -> Optional[int]:
    ff = _find_ffmpeg()
    if not ff or not raw_mp4.is_file():
        return None
    best_t, best_sc = None, 0.0
    for ts in (10, 20, 32, 46):
        snap = raw_mp4.with_suffix(f".probe_{ts}.jpg")
        try:
            r = subprocess.run(
                [ff, "-y", "-ss", str(ts), "-i", str(raw_mp4), "-frames:v", "1", "-q:v", "4", str(snap)],
                capture_output=True, timeout=15,
            )
            if r.returncode == 0 and snap.is_file():
                sc = _score_video_frame_richness(snap)
                if sc > best_sc:
                    best_sc = sc
                    best_t = ts
        except Exception:
            continue
        finally:
            snap.unlink(missing_ok=True)
    return best_t if best_sc >= 12.0 else None


def _normalize_vertical_clip(raw_mp4: Path, out_mp4: Path, start_sec: int, duration_sec: float = 8.0) -> bool:
    ff = _find_ffmpeg()
    if not ff or not raw_mp4.is_file():
        return False
    vf = (
        "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        "crop=1080:1920,"
        "eq=contrast=1.06:saturation=1.10:brightness=-0.02,"
        "vignette=PI/4.8,"
        "format=yuv420p"
    )
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ff, "-y", "-ss", str(start_sec), "-stream_loop", "-1", "-i", str(raw_mp4),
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
        items = ((r.json().get("collection") or {}).get("items") or [])[:8]
        _q_toks = {t for t in re.findall(r"[a-z0-9]+", clean_q.lower()) if len(t) > 2}
        _ban_meta = ("1981", "shuttle", "press conference", "interview", "gym", "acoustic", "fighter", "jet", "earth", "co2", "carbon dioxide", "b-roll")
        for it in items:
            _meta = (it.get("data") or [{}])[0] if isinstance(it.get("data"), list) and it.get("data") else {}
            _v11_title_match = f"{_meta.get('title', '')} {_meta.get('description', '')[:160]}".lower()
            if any(bw in _v11_title_match for bw in _ban_meta):
                continue
            if len(_q_toks) >= 2 and sum(1 for tk in _q_toks if tk in _v11_title_match) < 2:
                continue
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
                if written > 120_000:
                    best_t = _find_best_non_slate_start(raw_tmp)
                    if best_t is None:
                        continue  # Reject black title-card video!
                    if _normalize_vertical_clip(raw_tmp, out_mp4, start_sec=best_t, duration_sec=duration_sec):
                        used_urls.add(col_href)
                        used_urls.add(mp4_u)
                        return out_mp4, f"v93_nasa_video({clean_q[:18]}@{best_t}s)"
            finally:
                raw_tmp.unlink(missing_ok=True)
    except Exception as exc:
        return None, f"nasa_vid_err:{str(exc)[:55]}"
    return None, "nasa_vid_no_match"