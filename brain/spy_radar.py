"""
Zero-Key YouTube Spy & Viral Outlier Radar:
- Resolves @handles to official YouTube channel_ids (cached in BrainMemory).
- Reads official YouTube Atom RSS feeds (zero API key, zero quota limits!) with exact view counts.
- Computes per-channel median views, Outlier Multiplier (e.g. 3.4x normal), and Views/Hour velocity.
- Fetches live Google News India RSS headlines per niche.
"""
from __future__ import annotations

import json

import re
import statistics
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Set, Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus

import httpx

from brain.memory import BrainMemory
from brain.watchlist import DEFAULT_WATCHLIST, NICHE_NEWS_FEEDS

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}


def resolve_handle_to_channel_id(handle: str) -> Optional[str]:
    h = handle.strip()
    if h.startswith("UC") and len(h) >= 20:
        return h
    if not h.startswith("@"):
        h = "@" + h
    urls = [f"https://www.youtube.com/{h}", f"https://www.youtube.com/{h}/videos"]
    patterns = (
        r'"externalId"\s*:\s*"(UC[A-Za-z0-9_\-]{20,28})"',
        r'https://www\.youtube\.com/channel/(UC[A-Za-z0-9_\-]{20,28})',
        r'"browseId"\s*:\s*"(UC[A-Za-z0-9_\-]{20,28})"',
    )
    try:
        with httpx.Client(
            timeout=14.0,
            headers=UA,
            cookies={"CONSENT": "YES+cb.20210328-17-p0.en+FX+417"},
            follow_redirects=True,
        ) as client:
            for u in urls:
                r = client.get(u)
                if r.status_code != 200:
                    continue
                txt = r.text
                for pat in patterns:
                    m = re.search(pat, txt)
                    if m:
                        return m.group(1)
    except Exception:
        pass
    return None


def fetch_channel_rss_videos(channel_id: str, handle: str, niche: str) -> Tuple[int, List[Dict[str, Any]]]:
    """Fetch latest 15 videos from official YouTube RSS feed with exact views & outlier multiplier."""
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    try:
        with httpx.Client(timeout=14.0, headers=UA, follow_redirects=True) as client:
            r = client.get(url)
        if r.status_code != 200 or "<feed" not in r.text[:400]:
            return 0, []
        root = ET.fromstring(r.text)
    except Exception:
        return 0, []

    now_utc = datetime.now(timezone.utc)
    raw_vids: List[Dict[str, Any]] = []
    for entry in root.findall("atom:entry", NS):
        vid_id = (entry.findtext("yt:videoId", default="", namespaces=NS) or "").strip()
        title = (entry.findtext("atom:title", default="", namespaces=NS) or "").strip()
        pub_str = (entry.findtext("atom:published", default="", namespaces=NS) or "").strip()
        link_el = entry.find("atom:link", NS)
        vid_url = link_el.attrib.get("href", f"https://www.youtube.com/watch?v={vid_id}") if link_el is not None else f"https://www.youtube.com/watch?v={vid_id}"

        views = 0
        stat_el = entry.find("media:group/media:community/media:statistics", NS)
        if stat_el is not None:
            try:
                views = int(stat_el.attrib.get("views", "0"))
            except ValueError:
                views = 0

        age_hours = 72.0
        if pub_str:
            try:
                dt = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
                age_hours = max(1.0, (now_utc - dt).total_seconds() / 3600.0)
            except Exception:
                pass

        if vid_id and title:
            raw_vids.append({
                "video_id": vid_id,
                "channel_handle": handle,
                "niche": niche,
                "title": title,
                "url": vid_url,
                "published_at": pub_str,
                "views": views,
                "views_per_hour": round(views / age_hours, 1),
                "age_hours": round(age_hours, 1),
            })

    if not raw_vids:
        return 0, []

    view_vals = [v["views"] for v in raw_vids if v["views"] > 0]
    median_v = int(statistics.median(view_vals)) if view_vals else 1
    for v in raw_vids:
        v["median_views"] = median_v
        v["outlier_score"] = round(v["views"] / float(max(1, median_v)), 2)

    return median_v, raw_vids


def _resolve_feeds_for_niche(niche: str) -> List[str]:
    """Return built-in RSS feeds or synthesize Google News RSS query from custom category keywords."""
    if niche in NICHE_NEWS_FEEDS:
        return list(NICHE_NEWS_FEEDS[niche])
    q = ""
    try:
        from brain.studio_config import load_studio_settings

        cats = load_studio_settings().get("categories") or {}
        cat_cfg = cats.get(niche) or {}
        kws = cat_cfg.get("keywords") or ""
        if isinstance(kws, str) and kws.strip():
            parts = [k.strip() for k in kws.split(",") if k.strip()]
            q = " OR ".join(parts[:5])
        elif isinstance(kws, list) and kws:
            q = " OR ".join(str(k).strip() for k in kws[:5] if str(k).strip())
        if not q and cat_cfg.get("label"):
            q = str(cat_cfg["label"]).strip()
    except Exception:
        q = ""
    if not q:
        q = niche.replace("_", " ").strip()
    if q:
        return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-IN&gl=IN&ceid=IN:en"]
    return list(NICHE_NEWS_FEEDS["finance_business"])


_YT_NICHE_SEARCH_QUERIES: Dict[str, str] = {
    "breaking_news": "India breaking news explained shorts",
    "cricket_sports": "India cricket IPL BCCI latest news",
    "finance_business": "India stock market RBI finance business case study",
    "tech_ai": "AI tech smartphone semiconductor breakthrough 2026",
    "india_geopolitics": "India geopolitics defence global strategy",
    "science_mystery": "space science discovery unexplained mystery",
    "history_untold": "untold Indian history ancient discovery",
}


def fetch_google_trends_india(limit: int = 12) -> List[str]:
    """Fetch real-time Indian search spike topics from Google Trends Daily RSS (zero API key)."""
    out: List[str] = []
    try:
        with httpx.Client(timeout=10.0, headers=UA, follow_redirects=True) as client:
            r = client.get("https://trends.google.com/trending/rss?geo=IN")
            if r.status_code != 200:
                return []
            root_el = ET.fromstring(r.text)
            for item in root_el.findall(".//item")[:limit]:
                t = (item.findtext("title") or "").strip()
                if t and len(t) >= 3:
                    out.append(f"[Google Trend IN] {t}")
    except Exception:
        pass
    return out[:limit]


def _parse_yt_views(text: str) -> int:
    s = str(text or "").strip().lower().replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*([kmb])?", s)
    if not m:
        return 0
    val = float(m.group(1))
    suf = (m.group(2) or "").lower()
    if suf == "k":
        val *= 1_000
    elif suf == "m":
        val *= 1_000_000
    elif suf == "b":
        val *= 1_000_000_000
    return int(val)


def fetch_youtube_live_trending(niche: str, limit: int = 6) -> List[Dict[str, Any]]:
    """Zero-API-key YouTube live weekly trending scanner (parses ytInitialData cleanly with K/M view support)."""
    q = _YT_NICHE_SEARCH_QUERIES.get(str(niche or "").lower(), f"{niche} India trending")
    out: List[Dict[str, Any]] = []
    try:
        hdrs = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept-Language": "en-IN,en;q=0.9",
            "Cookie": "CONSENT=YES+cb.20260101-00-p0.en+FX+111",
        }
        with httpx.Client(timeout=12.0, headers=hdrs, follow_redirects=True) as client:
            r = client.get("https://www.youtube.com/results", params={"search_query": q, "sp": "EgIIAw=="})
            if r.status_code != 200:
                return []
            html_s = r.text
            data = None
            for marker in ("var ytInitialData = ", 'window["ytInitialData"] = ', "ytInitialData = "):
                pos = html_s.find(marker)
                if pos != -1:
                    brace = html_s.find("{", pos)
                    if brace != -1:
                        try:
                            data, _ = json.JSONDecoder().raw_decode(html_s, brace)
                            break
                        except Exception:
                            continue
            if not isinstance(data, dict):
                return []
            stack: List[Any] = [data]
            seen_ids: Set[str] = set()
            while stack and len(out) < limit * 3:
                cur = stack.pop()
                if isinstance(cur, dict):
                    if "videoRenderer" in cur and isinstance(cur["videoRenderer"], dict):
                        vr = cur["videoRenderer"]
                        vid = str(vr.get("videoId") or "").strip()
                        runs = ((vr.get("title") or {}).get("runs") or [])
                        title = "".join(str(x.get("text") or "") for x in runs).strip()
                        v_txt = (
                            str((vr.get("viewCountText") or {}).get("simpleText") or "")
                            or str((vr.get("shortViewCountText") or {}).get("simpleText") or "")
                        )
                        views = _parse_yt_views(v_txt)
                        owner = "".join(str(x.get("text") or "") for x in (((vr.get("ownerText") or {}).get("runs")) or [])).strip()
                        if vid and vid not in seen_ids and len(title) >= 10 and views >= 5000:
                            seen_ids.add(vid)
                            out.append({
                                "video_id": vid,
                                "niche": niche,
                                "channel_handle": f"@{re.sub(r'[^a-zA-Z0-9]', '', owner)[:18] or 'YT_TREND'}",
                                "title": title[:140],
                                "url": f"https://www.youtube.com/watch?v={vid}",
                                "views": views,
                                "published_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                "views_per_hour": round(views / 48.0, 1),
                                "outlier_score": round(min(12.0, max(2.2, views / 25000.0)), 2),
                            })
                    else:
                        stack.extend(cur.values())
                elif isinstance(cur, list):
                    stack.extend(cur)
    except Exception as exc:
        print(f"[SpyRadar WARN] YouTube live trending skipped: {exc}")
    out.sort(key=lambda x: x["views"], reverse=True)
    return out[:limit]



def fetch_niche_live_news(niche: str, limit: int = 12) -> List[str]:
    feeds = _resolve_feeds_for_niche(niche)
    headlines: List[str] = []
    with httpx.Client(timeout=12.0, headers=UA, follow_redirects=True) as client:
        for u in feeds:
            try:
                r = client.get(u)
                if r.status_code != 200:
                    continue
                root = ET.fromstring(r.text)
                for item in root.findall(".//item")[:limit]:
                    t = (item.findtext("title") or "").strip()
                    if t:
                        headlines.append(t)
            except Exception:
                continue
    return headlines[:limit]


def scan_niche_radar(mem: BrainMemory, niche: str) -> Dict[str, Any]:
    """Scan all watched YouTubers in a niche, detect viral outliers, and gather live news."""
    mem.seed_watchlist(DEFAULT_WATCHLIST)
    channels = mem.get_watchlist(niche=niche)
    scanned_ok = 0
    all_vids: List[Dict[str, Any]] = []

    def _scan_one(ch: Dict[str, Any]) -> Tuple[str, Optional[str], int, List[Dict[str, Any]]]:
        handle = ch["handle"]
        cid = (ch.get("channel_id") or "").strip()
        if not cid:
            cid = resolve_handle_to_channel_id(handle) or ""
        if not cid:
            return handle, None, 0, []
        med, vids = fetch_channel_rss_videos(cid, handle, niche)
        return handle, cid, med, vids

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_scan_one, c) for c in channels]
        for fut in as_completed(futs):
            handle, cid, med, vids = fut.result()
            if cid and vids:
                mem.update_channel_meta(handle, cid, med)
                all_vids.extend(vids)
                scanned_ok += 1

    yt_live = fetch_youtube_live_trending(niche, limit=6)
    if yt_live:
        all_vids.extend(yt_live)
    saved = mem.save_outliers(all_vids)
    # Sort true outliers (>= 1.5x channel median OR high velocity)
    # Filter out paid brand-ad outliers (e.g. >25x promoted ad clips) so Brain trains on real organic winners
    ad_re = re.compile(r"\b(helps us grow|sponsored|official ad|commercial|promo code|buy now)\b", re.I)
    organic_vids = [v for v in all_vids if v["outlier_score"] <= 25.0 and not ad_re.search(v["title"])]
    outliers = sorted(organic_vids or all_vids, key=lambda x: (x["outlier_score"], x["views_per_hour"]), reverse=True)
    news = fetch_niche_live_news(niche, limit=12)
    gtrends = fetch_google_trends_india(limit=6)
    if gtrends:
        news = (news[:10] + gtrends[:4])[:14]

    print(
        f"[Brain-Radar] Niche={niche} | Scanned {scanned_ok}/{len(channels)} creators | "
        f"{saved} videos tracked | {len(news)} live headlines"
    )
    return {
        "niche": niche,
        "channels_scanned": scanned_ok,
        "videos_tracked": saved,
        "top_outliers": outliers[:12],
        "live_news": news,
    }
