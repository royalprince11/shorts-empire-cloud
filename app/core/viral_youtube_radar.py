"""
Zero-Cost 100+ Viral YouTubers Radar & 3 Content Modes Engine.
Uses YouTube's official public Atom RSS feeds + view-count outlier scoring (0 API quota, 0 yt-dlp blocks).
"""
from __future__ import annotations

import json
import logging
import re
import statistics
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
CHANNELS_PATH = ROOT / "data" / "india_channels.json"
RADAR_CACHE_PATH = ROOT / "workspace" / "viral_youtube_radar_cache.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "en-IN,en;q=0.9",
}

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}

CONTENT_MODES: Dict[str, Dict[str, str]] = {
    "facttechz": {
        "label": "FactTechz Curiosity & Mind-Blowing Facts",
        "hook_style": "High-contrast shocking fact or stakes in first 2 seconds (NEVER 'Kya aapko pata hai' or 'Did you know')",
        "prompt_directive": (
            "CONTENT MODE: FACTTECHZ CURIOSITY & HIDDEN TRUTHS.\n"
            "- Open with a jaw-dropping curiosity gap or counter-intuitive mystery.\n"
            "- Build suspense beat-by-beat like FactTechz / GetSetFly / Veritasium Hindi.\n"
            "- Pack 6 to 8 REAL verifiable numbers, measurements, thresholds, and named technical terms (zero vague textbook filler!).\n"
            "- Include at least 1 concrete side-by-side comparison (e.g., X vs Y numbers, distance saved, time limit, or benchmark score).\n"
            "- Keep Hinglish crisp, investigative, fast-paced like top-tier Veritasium / FactTechz / tech breakdown reels.\n"
            "- End with a mind-bending takeaway + comment-bait question."
        ),
    },
    "ai_hacks": {
        "label": "Viral AI Tools, Prompts & Tech Hacks",
        "hook_style": "Direct utility + FOMO hook ('Yeh 1 free AI tool aapka 5 ghante ka kaam 2 minute mein karega!')",
        "prompt_directive": (
            "CONTENT MODE: VIRAL AI HACKS & TECH SHORTCUTS.\n"
            "- Open with an urgent time-saving or money-saving outcome viewers want today.\n"
            "- Explain the exact AI tool/feature/workflow in simple Hinglish steps (no jargon walls).\n"
            "- Include a concrete before/after comparison or real number/speedup.\n"
            "- End with a practical CTA ('Comment mein batao kaunsa task automate karna hai')."
        ),
    },
    "news": {
        "label": "Breaking News, Business & Geopolitics",
        "hook_style": "High-stakes impact hook ('Abhi-abhi aayi badi khabar jo seedha aapki jeb par asar dalegi!')",
        "prompt_directive": (
            "CONTENT MODE: BREAKING NEWS & IMPACT EXPLAINER.\n"
            "- Lead with the sharpest real-world Indian impact, numbers, and named entities.\n"
            "- Stay 100% factual, crisp, and documentary-grade with zero fluff.\n"
            "- Connect the headline -> hidden reason -> what happens next."
        ),
    },
}


def load_channels(mode: str = "all") -> List[Dict[str, Any]]:
    if not CHANNELS_PATH.is_file():
        return []
    rows = json.loads(CHANNELS_PATH.read_text(encoding="utf-8"))
    m = (mode or "all").strip().lower()
    if m in ("all", ""):
        return rows
    return [r for r in rows if str(r.get("mode", "")).lower() == m]


def _save_channels(rows: List[Dict[str, Any]]) -> None:
    try:
        CHANNELS_PATH.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        log.warning("[YouTubeRadar] Failed saving channel cache: %s", exc)


def resolve_channel_id(handle: str, client: httpx.Client) -> Optional[str]:
    h = handle.strip()
    if not h:
        return None
    if h.startswith("UC") and len(h) >= 20:
        return h
    if not h.startswith("@"):
        h = "@" + h
    try:
        r = client.get(f"https://www.youtube.com/{h}", follow_redirects=True, timeout=8.0)
        if r.status_code != 200:
            return None
        html = r.text
        for pat in (
            r'"externalId":"(UC[A-Za-z0-9_-]{20,28})"',
            r'https://www\.youtube\.com/channel/(UC[A-Za-z0-9_-]{20,28})',
            r'"browseId":"(UC[A-Za-z0-9_-]{20,28})"',
        ):
            m = re.search(pat, html)
            if m:
                return m.group(1)
    except Exception:
        return None
    return None


def fetch_channel_rss(channel_entry: Dict[str, Any], max_age_days: int = 14) -> List[Dict[str, Any]]:
    cid = str(channel_entry.get("channel_id") or "").strip()
    if not cid:
        return []
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
    try:
        r = httpx.get(url, headers=HEADERS, timeout=8.0)
        if r.status_code != 200 or not r.text.strip():
            return []
        root = ET.fromstring(r.text)
    except Exception:
        return []

    ch_name = (root.findtext("atom:title", default="", namespaces=NS) or channel_entry.get("handle") or cid).strip()
    entries = root.findall("atom:entry", NS)
    parsed = []
    now = datetime.now(timezone.utc)

    for ent in entries:
        vid = (ent.findtext("yt:videoId", default="", namespaces=NS) or "").strip()
        title = (ent.findtext("atom:title", default="", namespaces=NS) or "").strip()
        pub_raw = (ent.findtext("atom:published", default="", namespaces=NS) or "").strip()
        if not vid or not title:
            continue
        views = 0
        stat = ent.find("media:group/media:community/media:statistics", NS)
        if stat is not None:
            try:
                views = int(stat.attrib.get("views", "0"))
            except ValueError:
                views = 0
        age_hours = 168.0
        try:
            dt = datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
            age_hours = max(1.0, (now - dt).total_seconds() / 3600.0)
        except Exception:
            pass
        parsed.append({
            "video_id": vid,
            "title": title,
            "url": f"https://www.youtube.com/watch?v={vid}",
            "channel_name": ch_name,
            "handle": channel_entry.get("handle", ""),
            "mode": channel_entry.get("mode", "news"),
            "views": views,
            "age_hours": round(age_hours, 1),
            "published": pub_raw,
        })

    if not parsed:
        return []

    view_vals = [p["views"] for p in parsed if p["views"] > 0]
    median_views = float(statistics.median(view_vals)) if view_vals else 1000.0
    baseline = max(median_views, 2000.0)

    out = []
    max_hours = max_age_days * 24.0
    for p in parsed:
        if p["age_hours"] > max_hours:
            continue
        outlier_ratio = round(p["views"] / baseline, 2) if p["views"] > 0 else 0.0
        vph = round(p["views"] / max(1.0, p["age_hours"]), 1)
        viral_score = round(min(100.0, (outlier_ratio * 28.0) + min(45.0, (vph / 250.0) * 15.0) + (15.0 if p["age_hours"] <= 48 else 5.0)), 1)
        p["median_views"] = int(median_views)
        p["outlier_ratio"] = outlier_ratio
        p["views_per_hour"] = vph
        p["viral_score"] = viral_score
        out.append(p)
    return out


class ViralYouTubeRadar:
    @classmethod
    def scan(
        cls,
        mode: str = "all",
        max_channels: int = 30,
        max_age_days: int = 14,
        top_n: int = 20,
        resolve_missing: bool = True,
    ) -> Dict[str, Any]:
        all_rows = load_channels("all")
        m = (mode or "all").strip().lower()
        selected = [r for r in all_rows if m in ("all", "") or str(r.get("mode", "")).lower() == m]

        if m in ("all", "") and max_channels < len(selected):
            per_mode = max(1, max_channels // 3)
            picked = []
            for mk in ("facttechz", "ai_hacks", "news"):
                picked.extend([r for r in selected if r.get("mode") == mk][:per_mode])
            selected = picked
        else:
            selected = selected[:max_channels]

        dirty = False
        missing = [r for r in selected if not r.get("channel_id")]
        if resolve_missing and missing:
            def _res_one(row):
                with httpx.Client(headers=HEADERS) as cl:
                    return row, resolve_channel_id(row["handle"], cl)

            with ThreadPoolExecutor(max_workers=10) as pool:
                for fut in as_completed([pool.submit(_res_one, r) for r in missing]):
                    row, cid = fut.result()
                    if cid:
                        row["channel_id"] = cid
                        dirty = True
            if dirty:
                _save_channels(all_rows)

        items: List[Dict[str, Any]] = []
        active = [r for r in selected if r.get("channel_id")]
        with ThreadPoolExecutor(max_workers=12) as pool:
            futs = [pool.submit(fetch_channel_rss, r, max_age_days) for r in active]
            for fut in as_completed(futs):
                try:
                    items.extend(fut.result())
                except Exception:
                    pass

        seen = set()
        uniq = []
        for it in sorted(items, key=lambda x: (x["viral_score"], x["outlier_ratio"], x["views"]), reverse=True):
            if it["video_id"] in seen:
                continue
            seen.add(it["video_id"])
            uniq.append(it)

        result = {
            "mode": m,
            "channels_scanned": len(active),
            "total_candidates": len(uniq),
            "scanned_at": int(time.time()),
            "items": uniq[:top_n],
        }
        try:
            RADAR_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            RADAR_CACHE_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        return result
