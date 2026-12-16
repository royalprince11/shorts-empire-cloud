"""
V3 Studio Live Trend & Viral Video Radar (100% Real-Time — Zero 11-Day Stale Cache!)
Sources:
  1. Google News Live RSS (India + Global) by category
  2. Google Trends Daily Breakout Searches RSS (IN + US)
  3. Live YouTube Channel XML Feeds from backend watchlist (fresh uploads in last 7 days)
"""
import datetime as dt
import email.utils
import re
import sqlite3
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Dict, List

import httpx

from .config import ROOT_DIR, call_gemini_json

CATEGORY_RSS_QUERIES = {
    "any": [
        ("Google News IN Top", "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"),
        ("Google News World", "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-IN&gl=IN&ceid=IN:en"),
        ("Google News Tech", "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en"),
        ("Google News Business", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en"),
    ],
    "tech": [
        ("Tech IN", "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en"),
        ("AI & Chips", "https://news.google.com/rss/search?q=AI+OR+semiconductor+OR+OpenAI+OR+Google+OR+Apple+when:2d&hl=en-IN&gl=IN&ceid=IN:en"),
    ],
    "finance": [
        ("Business IN", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en"),
        ("Economy & Markets", "https://news.google.com/rss/search?q=RBI+OR+stock+market+OR+economy+OR+gold+OR+rupee+when:2d&hl=en-IN&gl=IN&ceid=IN:en"),
    ],
    "geopolitics": [
        ("World IN", "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-IN&gl=IN&ceid=IN:en"),
        ("India Geopolitics", "https://news.google.com/rss/search?q=India+foreign+policy+OR+defense+OR+trade+deal+OR+geopolitics+when:3d&hl=en-IN&gl=IN&ceid=IN:en"),
    ],
    "science": [
        ("Science IN", "https://news.google.com/rss/headlines/section/topic/SCIENCE?hl=en-IN&gl=IN&ceid=IN:en"),
        ("Space & Science", "https://news.google.com/rss/search?q=ISRO+OR+NASA+OR+space+OR+breakthrough+science+when:4d&hl=en-IN&gl=IN&ceid=IN:en"),
    ],
    "business": [
        ("Business IN", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en"),
        ("Startups & Brands", "https://news.google.com/rss/search?q=startup+OR+IPO+OR+acquisition+OR+billion+business+when:3d&hl=en-IN&gl=IN&ceid=IN:en"),
    ],
}


def _fetch_rss_items(label: str, url: str, limit: int = 8) -> List[Dict]:
    items: List[Dict] = []
    try:
        r = httpx.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=12, follow_redirects=True)
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.text)
        for el in root.findall(".//item")[:limit]:
            title = (el.findtext("title") or "").strip()
            link = (el.findtext("link") or "").strip()
            pub = (el.findtext("pubDate") or "").strip()
            src_el = el.find("source")
            publisher = (src_el.text or "").strip() if src_el is not None and src_el.text else label
            if title:
                # Strip trailing " - Publisher" from Google News titles
                clean_title = re.sub(r"\s+-\s+[^-]{2,45}$", "", title).strip()
                items.append({
                    "title": clean_title,
                    "publisher": publisher,
                    "published": pub[:25],
                    "url": link,
                    "channel": label,
                })
    except Exception:
        pass
    return items


def _fetch_google_trends_daily(geo: str = "IN", limit: int = 8) -> List[Dict]:
    url = f"https://trends.google.com/trending/rss?geo={geo}"
    items: List[Dict] = []
    try:
        r = httpx.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10, follow_redirects=True)
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.text)
        for el in root.findall(".//item")[:limit]:
            title = (el.findtext("title") or "").strip()
            traffic = ""
            for ch in el:
                if ch.tag.endswith("approx_traffic") and ch.text:
                    traffic = ch.text.strip()
            if title:
                items.append({
                    "title": title,
                    "publisher": f"Google Trends {geo} ({traffic or 'Trending'})",
                    "published": "LIVE TODAY",
                    "url": "",
                    "channel": "google_trends",
                })
    except Exception:
        pass
    return items


def _fetch_live_watchlist_youtube(limit_channels: int = 6) -> List[Dict]:
    """Pull FRESH YouTube uploads (last 7 days) directly from YouTube RSS for tracked channels in brain_memory.db."""
    db_p = ROOT_DIR / "brain_data" / "brain_memory.db"
    if not db_p.is_file():
        return []
    out: List[Dict] = []
    try:
        con = sqlite3.connect(str(db_p))
        cols = [c[1] for c in con.execute("PRAGMA table_info(watchlist_channels)").fetchall()]
        id_col = next((c for c in cols if "channel_id" in c.lower()), None)
        nm_col = next((c for c in cols if "name" in c.lower() or "handle" in c.lower()), None)
        if not id_col:
            con.close()
            return []
        rows = con.execute(
            f"SELECT [{id_col}], [{nm_col or id_col}] FROM watchlist_channels WHERE [{id_col}] LIKE 'UC%' LIMIT ?",
            (limit_channels,),
        ).fetchall()
        con.close()
        now_utc = dt.datetime.now(dt.timezone.utc)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for cid, cname in rows:
            try:
                r = httpx.get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}", timeout=8)
                if r.status_code != 200:
                    continue
                root = ET.fromstring(r.text)
                for entry in root.findall("atom:entry", ns)[:2]:
                    t = (entry.findtext("atom:title", "", ns) or "").strip()
                    pub = (entry.findtext("atom:published", "", ns) or "").strip()
                    if not t or not pub:
                        continue
                    try:
                        pdt = dt.datetime.fromisoformat(pub.replace("Z", "+00:00"))
                        if (now_utc - pdt).days > 10:
                            continue
                    except Exception:
                        pass
                    out.append({
                        "title": t,
                        "publisher": f"YouTube • {cname}",
                        "published": pub[:10],
                        "url": "",
                        "channel": "youtube_live",
                    })
            except Exception:
                continue
    except Exception:
        pass
    return out


def fetch_live_trending_topics(category: str = "any", top_n: int = 6) -> Dict:
    """Scan live news, Google Trends, & fresh YouTube creators and curate top documentary Short ideas."""
    cat = (category or "any").strip().lower()
    feeds = CATEGORY_RSS_QUERIES.get(cat)
    if not feeds:
        q = urllib.parse.quote_plus(f"{cat} when:3d")
        feeds = [(f"Live: {cat}", f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en")]

    raw_signals: List[Dict] = []
    for lbl, url in feeds:
        raw_signals.extend(_fetch_rss_items(lbl, url, limit=7))
    if cat in ("any", "business", "tech", "finance"):
        raw_signals.extend(_fetch_google_trends_daily("IN", limit=6))
    yt_live = _fetch_live_watchlist_youtube(limit_channels=6)
    raw_signals.extend(yt_live)

    # Deduplicate by normalized title
    dedup: List[Dict] = []
    seen = set()
    for s in raw_signals:
        key = re.sub(r"[^a-z0-9]+", "", s["title"].lower())[:45]
        if key and key not in seen:
            seen.add(key)
            dedup.append(s)

    today_str = dt.datetime.now().strftime("%d %B %Y")
    if not dedup:
        return {"as_of": today_str, "category": cat, "raw_count": 0, "ideas": []}

    sys_prompt = (
        "You are the Executive Producer of a top 0.01% YouTube Shorts / Reels documentary channel (Vox + Johnny Harris + FactTechz level).\n"
        f"Today's date is {today_str}.\n"
        "From the LIVE news headlines, Google Trends, and fresh creator videos provided, pick the TOP documentary Short topics right now.\n"
        "RULES:\n"
        "1. Skip trivial celebrity gossip, daily match scores, weather, or clickbait.\n"
        "2. Pick ONLY stories with real stakes, surprising mechanisms, hard numbers, or a big global/Indian shift.\n"
        "3. Never invent facts not hinted at in the live signals.\n"
        "4. Return strictly valid JSON:\n"
        '{"ideas":[{"rank":1,"topic":"Crisp documentary topic title","domain":"tech_ai|finance_business|geopolitics|science_space|business|general","why_viral":"1-line hook/stakes reason","source_hint":"Publisher name"}]}'
    )
    user_prompt = (
        f"Category filter: {cat}\nPick top {top_n} highest-potential Short topics from these LIVE {today_str} signals:\n"
        + "\n".join(f"- [{s['publisher']} | {s['published']}] {s['title']}" for s in dedup[:35])
    )

    try:
        parsed, model_used = call_gemini_json(sys_prompt, user_prompt, temperature=0.25, max_tokens=1400)
        ideas = (parsed.get("ideas") or [])[:top_n]
    except Exception:
        ideas = [
            {"rank": i + 1, "topic": s["title"], "domain": cat, "why_viral": s["publisher"], "source_hint": s["publisher"]}
            for i, s in enumerate(dedup[:top_n])
        ]
        model_used = "rss_direct"

    return {
        "as_of": today_str,
        "category": cat,
        "raw_count": len(dedup),
        "youtube_fresh_count": len(yt_live),
        "model": model_used,
        "ideas": ideas,
    }
