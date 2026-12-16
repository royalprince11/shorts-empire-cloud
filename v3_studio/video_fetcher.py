"""
V3.7 Strict Fail-Closed HD B-Roll Fetcher
- ZERO generic fallbacks ("business", "crowd", "city-skyline" permanently banned!).
- FAIL-CLOSED Gemini Vision Gate: if Vision rejects OR times out OR errors, clip is DROPPED (never blind-passed!).
- Blocks irrelevant stock (concert crowds, US dollar bills, jungle combat soldiers, blurry glasses).
"""
import base64
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional, Set, Tuple

import httpx

_BLOCKED_CLIP_IDS = {
    "46635-720.mp4",  # Blurry blue eyeglasses
    "14084-720.mp4",  # Music concert crowd cheering with phones
    "24021-720.mp4",  # Jungle combat soldiers with rifles
    "47005-720.mp4",  # Pile of US $100 dollar bills
}

_BANNED_SLUGS = {
    "crowd", "people", "business", "money", "cash", "concert", "party",
    "military", "army", "soldiers", "war", "city", "city-skyline", "technology",
}


def _find_ffmpeg() -> Optional[str]:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        from v2_studio.voice_engine import find_ffmpeg
        return find_ffmpeg()
    except Exception:
        return None


def _build_strict_slugs(query: str) -> List[str]:
    """Only allow concrete, visually unambiguous environment slugs — NEVER generic guesses."""
    qlow = (query or "").lower()
    slugs: List[str] = []
    if any(k in qlow for k in ("server", "data cent", "rack", "supercomputer")):
        slugs.extend(["server-room", "data-center"])
    elif any(k in qlow for k in ("chip", "microchip", "silicon", "wafer", "circuit")):
        slugs.extend(["circuit-board", "microchip"])
    elif any(k in qlow for k in ("cargo ship", "container", "shipping", "port", "oil tanker")):
        slugs.extend(["cargo-ship", "shipping-containers"])
    elif any(k in qlow for k in ("mine", "tunnel", "underground", "coal", "excavation")):
        slugs.extend(["underground-tunnel", "cave", "mine"])
    elif any(k in qlow for k in ("aircraft", "airplane", "plane", "runway", "airlift")):
        slugs.extend(["airplane-runway", "cargo-plane"])
    elif any(k in qlow for k in ("factory", "assembly", "robotic", "manufacturing")):
        slugs.extend(["factory", "industrial-robot"])
    elif any(k in qlow for k in ("skyscraper", "tower", "headquarters")):
        slugs.extend(["office-building", "modern-architecture"])
    # Notice: NO generic else fallback! Specific people/events (e.g. NDRF/Army/Ministers) should use verified real photos, NEVER random stock!
    return [s for s in slugs if s not in _BANNED_SLUGS]


def search_mixkit_hd_videos(query: str, limit: int = 5) -> List[str]:
    slugs = _build_strict_slugs(query)
    if not slugs:
        return []
    found: List[str] = []
    seen = set()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    for sl in slugs:
        if len(found) >= limit:
            break
        try:
            r = httpx.get(f"https://mixkit.co/free-stock-video/{sl}/", headers=headers, timeout=10, follow_redirects=True)
            if r.status_code != 200:
                continue
            urls = re.findall(r"https://assets\.mixkit\.co/videos/\d+/\d+-720\.mp4", r.text)
            for u in urls:
                cid = u.rsplit("/", 1)[-1]
                if u not in seen and cid not in _BLOCKED_CLIP_IDS:
                    seen.add(u)
                    found.append(u)
                    if len(found) >= limit:
                        break
        except Exception:
            continue
    return found


def _vision_check_clip(mp4_path: Path, query: str) -> Tuple[bool, str]:
    """STRICT FAIL-CLOSED Gemini Vision Gate: returns True ONLY if Vision explicitly confirms 'YES'."""
    from .config import get_gemini_keys
    keys = get_gemini_keys()
    ff = _find_ffmpeg()
    if not keys or not ff:
        return False, "no_vision_key_fail_closed"
    tmp_j = mp4_path.with_suffix(".qa.jpg")
    try:
        subprocess.run([ff, "-y", "-ss", "1.5", "-i", str(mp4_path), "-frames:v", "1", "-q:v", "4", str(tmp_j)], capture_output=True, timeout=15)
        if not tmp_j.is_file():
            return False, "frame_extract_failed"
        b64 = base64.b64encode(tmp_j.read_bytes()).decode("ascii")
        prompt = (
            f"You are a ruthless Documentary Editor verifying stock video for this exact need: '{query}'.\n"
            "STRICTLY REJECT (reply 'NO: <reason>') if the frame shows:\n"
            "- Money/dollar bills, concert/party crowds, lifestyle/fitness, unrelated soldiers in a forest, eyeglasses, cartoons, or anything that does NOT directly match the exact need.\n"
            "Reply ONLY 'YES: <3-word visual>' if it genuinely and directly matches, else 'NO: <reason>'."
        )
        for model in ("gemini-2.5-flash-lite", "gemini-flash-lite-latest"):
            for key in keys[:3]:
                try:
                    r = httpx.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                        json={"contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": b64}}]}], "generationConfig": {"temperature": 0.05, "maxOutputTokens": 50}},
                        timeout=16,
                    )
                    if r.status_code == 200:
                        ans = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                        return ans.upper().startswith("YES"), ans[:70]
                    if r.status_code in (400, 404):
                        break
                except Exception:
                    continue
        return False, "vision_unavailable_fail_closed"
    finally:
        tmp_j.unlink(missing_ok=True)


def fetch_and_encode_hd_clip(
    query: str,
    out_mp4: Path,
    used_video_urls: Set[str],
    max_sec: float = 6.5,
) -> Tuple[bool, str]:
    ff = _find_ffmpeg()
    if not ff:
        return False, "ffmpeg_missing"
    urls = [u for u in search_mixkit_hd_videos(query, limit=6) if u not in used_video_urls]
    if not urls:
        return False, "no_strict_broll_match"

    tmp_dir = Path(tempfile.mkdtemp(prefix="v37_broll_"))
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        for u in urls[:3]:
            raw_mp4 = tmp_dir / "raw.mp4"
            try:
                with httpx.stream("GET", u, headers=headers, timeout=16, follow_redirects=True) as resp:
                    if resp.status_code != 200:
                        continue
                    with open(raw_mp4, "wb") as f:
                        total = 0
                        for chunk in resp.iter_bytes(65536):
                            f.write(chunk)
                            total += len(chunk)
                            if total > 16_000_000:
                                break
                if not raw_mp4.is_file() or raw_mp4.stat().st_size < 60_000:
                    continue

                out_mp4.parent.mkdir(parents=True, exist_ok=True)
                vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,eq=contrast=1.06:saturation=1.06,fps=30,format=yuv420p"
                cmd = [
                    ff, "-y", "-stream_loop", "1", "-i", str(raw_mp4),
                    "-t", f"{max_sec:.2f}", "-vf", vf, "-r", "30", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-g", "15", "-keyint_min", "15", "-bf", "0",
                    "-video_track_timescale", "30000", "-movflags", "+faststart",
                    str(out_mp4),
                ]
                rf = subprocess.run(cmd, capture_output=True, text=True, timeout=80)
                if rf.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 80_000:
                    from engines.v27_agents.verifier import verify_video_clip_frames
                    v_ok, _ = verify_video_clip_frames(out_mp4, query, clip_kind="broll", run_vision=False)
                    if v_ok:
                        vis_ok, vis_msg = _vision_check_clip(out_mp4, query)
                        if vis_ok:
                            used_video_urls.add(u)
                            return True, f"mixkit_verified:{u.rsplit('/', 1)[-1]} ({vis_msg})"
                        print(f"    [V3.7-Broll REJECT] {u.rsplit('/', 1)[-1]} -> {vis_msg}")
                    out_mp4.unlink(missing_ok=True)
            except Exception:
                continue
        return False, "all_broll_rejected_by_vision"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)