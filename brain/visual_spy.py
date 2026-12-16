"""
Safe YouTuber Non-Face Visual Spy:
- Inspects a top-performing YouTube video on the target topic (via yt-dlp + ffmpeg keyframes).
- Uses Gemini Vision (when quota allows) to extract ONLY non-face visual cues:
  concrete physical objects, locations, product angles, diagrams, and pacing rhythm.
- NEVER reuses a YouTuber's face, watermarked clips, or copyrighted frames directly:
  instead produces clean web_image_queries so visual_engine.py fetches original HD web/news/Wikimedia photos!
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

def find_ffmpeg() -> str:
    return os.getenv("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg"


def _extract_topic_visual_queries(topic: str, niche: str, ref_titles: List[str]) -> List[str]:
    """Deterministic zero-cost visual search query builder when video/vision inspection is unavailable."""
    base = re.sub(r"[^A-Za-z0-9\s\-]", " ", f"{topic}").strip()
    words = [w for w in base.split() if len(w) >= 3]
    short_subj = " ".join(words[:5]) if words else topic[:48]

    niche_angles = {
        "tech_ai": [f"{short_subj} hardware official", f"{short_subj} technology closeup", "AI data center server racks"],
        "finance_business": [f"{short_subj} headquarters", f"{short_subj} India market", "Mumbai financial district skyline"],
        "breaking_news": [f"{short_subj} India news", f"{short_subj} official press", f"{short_subj} location"],
        "india_geopolitics": [f"{short_subj} summit", f"{short_subj} map border", "New Delhi Raisina Hill government"],
        "science_mystery": [f"{short_subj} NASA ISRO", f"{short_subj} space telescope", f"{short_subj} discovery"],
        "history_untold": [f"{short_subj} archaeological site", f"{short_subj} ancient artifact", f"{short_subj} heritage monument"],
        "cricket_sports": [f"{short_subj} stadium match", f"{short_subj} cricket pitch", "Indian cricket stadium floodlights"],
    }
    queries = list(niche_angles.get(niche, [f"{short_subj} official", f"{short_subj} documentary"]))
    for rt in ref_titles[:2]:
        clean_rt = re.sub(r"[^A-Za-z0-9\s]", " ", str(rt or "")).strip()
        rt_words = [w for w in clean_rt.split() if len(w) >= 4][:4]
        if len(rt_words) >= 2:
            q = " ".join(rt_words)
            if q.lower() not in [x.lower() for x in queries]:
                queries.append(q)
    return queries[:6]


def build_youtuber_visual_blueprint(
    topic: str,
    niche: str,
    outlier_videos: Optional[List[Dict[str, Any]]] = None,
    enable_frame_scan: bool = True,
) -> Dict[str, Any]:
    """
    Analyze matching YouTuber video visuals (strictly non-face) and return a clean visual blueprint:
      {
        "source_video_url": "...",
        "source_channel": "@...",
        "non_face_cues": ["...", ...],
        "web_queries": ["...", ...],
        "recommended_archetypes": ["real_photo", "news_collage", ...],
        "mode": "vision_keyframes" | "metadata_heuristic"
      }
    """
    outliers = outlier_videos or []
    ref_titles = [str(o.get("title") or "") for o in outliers[:5] if o.get("title")]
    fallback_queries = _extract_topic_visual_queries(topic, niche, ref_titles)

    # Pick the closest matching outlier video URL if any
    topic_toks = {t for t in re.findall(r"[a-z0-9]{4,}", topic.lower())}
    chosen_url = ""
    chosen_ch = ""
    best_ov = 0
    for o in outliers:
        t_o = str(o.get("title") or "").lower()
        ov = len(topic_toks & set(re.findall(r"[a-z0-9]{4,}", t_o)))
        if ov > best_ov and str(o.get("url") or "").startswith("http"):
            best_ov = ov
            chosen_url = str(o["url"])
            chosen_ch = str(o.get("channel_handle") or "")

    blueprint: Dict[str, Any] = {
        "source_video_url": chosen_url,
        "source_channel": chosen_ch,
        "non_face_cues": [],
        "web_queries": fallback_queries,
        "recommended_archetypes": [],
        "mode": "metadata_heuristic",
    }

    g_key = ((os.getenv("GEMINI_API_KEY") or (os.getenv("GEMINI_API_KEYS") or "").split(",")[0].strip()) or "").strip()
    yt_dlp = shutil.which("yt-dlp")
    if not (enable_frame_scan and g_key and yt_dlp):
        return blueprint

    # Fast keyframe scan of 1 top relevant YouTube video (max 25s slice, deleted immediately after!)
    with tempfile.TemporaryDirectory(prefix="vspy_") as td:
        td_p = Path(td)
        try:
            clean_topic_q = re.sub(r"[^A-Za-z0-9\s]", " ", topic)[:55].strip()
            target = chosen_url if chosen_url else f"ytsearch1:{clean_topic_q} shorts OR explainer"
            raw_mp4 = td_p / "ref.mp4"
            ff = find_ffmpeg()
            dl_cmd = [
                yt_dlp, target,
                "-f", "worstvideo[height>=360][ext=mp4]/worst[ext=mp4]/best[height<=480]",
                "--download-sections", "*5-30",
                "--ffmpeg-location", str(Path(ff).parent),
                "--no-playlist", "--no-warnings", "--socket-timeout", "10",
                "-o", str(raw_mp4),
            ]
            r_dl = subprocess.run(dl_cmd, capture_output=True, text=True, timeout=25)
            actual = raw_mp4 if raw_mp4.is_file() else next(iter(td_p.glob("ref*")), None)
            if r_dl.returncode != 0 or not actual or not actual.is_file() or actual.stat().st_size < 25000:
                return blueprint

            # Extract 4 evenly spaced frames
            frames_b64: List[str] = []
            for idx, ts in enumerate(("2", "8", "14", "20")):
                fp = td_p / f"f{idx}.jpg"
                subprocess.run(
                    [ff, "-y", "-ss", ts, "-i", str(actual), "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "5", str(fp)],
                    capture_output=True,
                    timeout=10,
                )
                if fp.is_file() and fp.stat().st_size > 1500:
                    frames_b64.append(base64.b64encode(fp.read_bytes()).decode("ascii"))
            if not frames_b64:
                return blueprint

            from v2_studio.visual_engine import _call_gemini_vision

            prompt = (
                f"You are analyzing a reference YouTube video about: '{topic}'. "
                "IGNORE any presenter/YouTuber talking-head faces or channel watermarks completely. "
                "Extract ONLY the useful NON-FACE B-roll visual concepts (real-world locations, products, objects, landmarks, maps, data cards) shown in these frames. "
                "Return ONLY JSON: "
                '{"non_face_cues": ["3-5 short visual scene descriptions without faces"], '
                '"web_queries": ["4-5 clean 3-5 word English Google/web photo search queries to fetch original HD photos"], '
                '"recommended_archetypes": ["2-3 best archetypes from: real_photo, news_collage, spec_grid, timeline_reveal, headline_cutout, stat_card, map_zoom, brand_collage"]}'
            )
            parts: List[Dict[str, Any]] = [{"text": prompt}]
            for b64 in frames_b64:
                parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64}})

            ok, txt, _ = _call_gemini_vision(g_key, parts)
            if ok and txt:
                s = txt[txt.find("{") : txt.rfind("}") + 1] if "{" in txt and "}" in txt else ""
                if s:
                    parsed = json.loads(s)
                    cues = [str(x).strip()[:90] for x in (parsed.get("non_face_cues") or []) if str(x).strip()][:5]
                    wqs = [str(x).strip()[:60] for x in (parsed.get("web_queries") or []) if str(x).strip()][:6]
                    archs = [str(x).strip() for x in (parsed.get("recommended_archetypes") or []) if str(x).strip()][:4]
                    if wqs or cues:
                        blueprint["non_face_cues"] = cues
                        blueprint["web_queries"] = (wqs + fallback_queries)[:6]
                        blueprint["recommended_archetypes"] = archs
                        blueprint["mode"] = "vision_keyframes"
                        print(f"[VisualSpy] Extracted {len(cues)} non-face visual cues & {len(wqs)} web queries from YouTube reference!")
        except Exception as exc:
            print(f"[VisualSpy WARN] Graceful heuristic fallback: {str(exc)[:80]}")

    return blueprint
