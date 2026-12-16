import json
import logging
import os
from urllib.parse import urlparse as _urlparse

def _clean_sb_url(raw: str) -> str:
    raw = str(raw or "").strip().strip('"').strip("'")
    if not raw:
        return ""
    if not raw.startswith(("http://", "https://")):
        raw = "https://" + raw
    parsed = _urlparse(raw)
    return f"{parsed.scheme}://{parsed.netloc}".rstrip("/") if parsed.netloc else raw.rstrip("/")

import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import httpx

log = logging.getLogger(__name__)

HISTORY_PATH = Path("data/topic_history.json")

BANNED_TITLE_PAT = re.compile(
    r"\b(unboxing|first\s+look|giveaway|vlog|reaction|roast|prank|meme|trailer|teaser|"
    r"live\s+stream|q\s*&\s*a|haul|behind\s+the\s+scenes|shorts\s+compilation|subscribe|"
    r"my\s+new|room\s+tour|setup\s+tour|buying|cheap\s+vs\s+expensive)\b",
    re.I,
)

COMPETITOR_NOISE_PAT = re.compile(
    r"\b(facttechz|fact\s*techz|getsetfly\w*|dhruv\s+rathee|nitish\s+rajput|mohak\s+mangal|"
    r"think\s+school|aevy\s+tv|technical\s+guruji|zem\s+tv|kurzgesagt|veritasium|"
    r"shorts|ytshorts|youtubeshorts|viral|trending|must\s+watch|shocking\s+truth|"
    r"explained\s+in\s+hindi|in\s+hindi)\b",
    re.I,
)

MODE_RSS_QUERIES = {
    "facttechz": [
        "NASA OR ISRO OR James Webb OR space discovery OR physics breakthrough",
        "deep ocean OR volcano OR human brain OR earth science discovery",
    ],
    "ai_hacks": [
        "OpenAI OR Anthropic OR Google Gemini OR NVIDIA AI new model release",
        "AI coding agent OR open weights LLM OR AI benchmark breakthrough",
    ],
    "news": [
        "India economy OR RBI OR UPI OR ISRO OR semiconductor policy",
        "India geopolitics OR global trade OR energy infrastructure news",
    ],
}

EVERGREEN_BACKUP = {
    "facttechz": [
        "Why Deep Sea Submarines Implode Faster Than Your Brain Can Feel Pain",
        "How Voyager 1 Still Sends Signals From 24 Billion Kilometers Away",
        "Why Time Runs Slightly Faster on Mount Everest Than at Sea Level",
        "Why Antarctica Has a Blood Red Waterfall That Never Freezes",
        "Why the Ocean Floor Is Less Mapped Than the Surface of Mars",
    ],
    "ai_hacks": [
        "How Autonomous AI Coding Agents Debug Entire Repositories in Minutes",
        "Why Open-Weight AI Models Are Disrupting Paid Cloud Subscriptions",
        "How 1 Million Token Context Windows Analyze Entire Codebases at Once",
    ],
    "news": [
        "How India UPI Cross-Border Payments Are Expanding Across Global Markets",
        "Why India Semiconductor Mission Is Reshaping Global Chip Supply Chains",
    ],
}


def _norm_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip()


def sanitize_topic_title(raw: str) -> str:
    txt = str(raw or "").strip()
    txt = re.sub(r"#\w+", " ", txt)
    txt = re.sub(r"\s*[\|\-–—:]\s*(?:facttechz|zem\s*tv|getsetfly\w*|technical\s+guruji|dhruv\s+rathee).*$", "", txt, flags=re.I)
    txt = COMPETITOR_NOISE_PAT.sub(" ", txt)
    txt = re.sub(r"\bexplained\s*$", "", txt, flags=re.I)
    txt = re.sub(r"[\[\](){}\"']", " ", txt)
    txt = " ".join(txt.split()).strip(" -:|,.")
    return txt


def load_topic_history() -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    if HISTORY_PATH.is_file():
        try:
            data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                rows.extend(data)
        except Exception:
            pass
    sb_url = _clean_sb_url(os.getenv("SUPABASE_URL") or "")
    sb_key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if sb_url and sb_key:
        try:
            with httpx.Client(timeout=8.0) as client:
                r = client.get(
                    f"{sb_url}/rest/v1/topic_history",
                    headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
                    params={"select": "topic,content_mode,source,created_at", "order": "created_at.desc", "limit": "80"},
                )
                if r.status_code == 200:
                    for item in (r.json() or []):
                        if isinstance(item, dict) and item.get("topic"):
                            rows.append({
                                "topic": str(item["topic"]),
                                "mode": str(item.get("content_mode") or "facttechz"),
                                "source": str(item.get("source") or "supabase"),
                            })
        except Exception as exc:
            log.debug("[TopicAutopilot] Supabase topic_history read skipped: %s", exc)
    return rows


def record_topic_used(topic: str, mode: str, source: str = "autopilot") -> None:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    hist = load_topic_history()
    norm = _norm_key(topic)
    if any(_norm_key(h.get("topic", "")) == norm for h in hist[-80:]):
        return
    hist.append({
        "topic": topic.strip(),
        "mode": mode,
        "source": source,
        "used_at_utc": datetime.now(timezone.utc).isoformat(),
    })
    HISTORY_PATH.write_text(json.dumps(hist[-120:], ensure_ascii=False, indent=2), encoding="utf-8")


def _is_recent_duplicate(candidate: str, history: List[Dict[str, str]]) -> bool:
    c_words = set(_norm_key(candidate).split())
    if len(c_words) < 3:
        return True
    for row in history[-60:]:
        h_words = set(_norm_key(row.get("topic", "")).split())
        if not h_words:
            continue
        overlap = len(c_words & h_words) / max(1, min(len(c_words), len(h_words)))
        if overlap >= 0.65:
            return True
    return False


def _fetch_google_news_rss(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    q = urllib.parse.quote_plus(query)
    url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
    out: List[Dict[str, Any]] = []
    try:
        with httpx.Client(timeout=12.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as client:
            r = client.get(url)
            if r.status_code != 200:
                return []
        root = ET.fromstring(r.text)
        for item in root.findall(".//item")[:limit]:
            raw_title = (item.findtext("title") or "").strip()
            clean_title = sanitize_topic_title(re.sub(r"\s+-\s+[^-]+$", "", raw_title))
            link = (item.findtext("link") or "").strip()
            if len(clean_title) >= 22 and not BANNED_TITLE_PAT.search(clean_title):
                out.append({"title": clean_title, "url": link, "source": "google_news_rss", "score": 88.0})
    except Exception as exc:
        log.warning("[TopicAutopilot] Google News RSS failed (%s): %s", query[:30], exc)
    return out


def _fetch_hackernews_ai(limit: int = 10) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    ai_kw = re.compile(r"\b(ai|llm|gpt|claude|gemini|nvidia|agent|model|open[- ]source|robot|chip|gpu|anthropic|openai)\b", re.I)
    try:
        with httpx.Client(timeout=10.0) as client:
            ids = client.get("https://hacker-news.firebaseio.com/v0/topstories.json").json()[:35]
            for sid in ids:
                if len(out) >= limit:
                    break
                item = client.get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json").json() or {}
                title = sanitize_topic_title(str(item.get("title") or ""))
                score = int(item.get("score") or 0)
                if title and score >= 90 and ai_kw.search(title) and not BANNED_TITLE_PAT.search(title):
                    out.append({
                        "title": title,
                        "url": str(item.get("url") or f"https://news.ycombinator.com/item?id={sid}"),
                        "source": "hackernews_top",
                        "score": min(99.0, 76.0 + score / 15.0),
                    })
    except Exception as exc:
        log.warning("[TopicAutopilot] HackerNews fetch failed: %s", exc)
    return out


def _sharpen_explainer_angle(raw_title: str, mode: str) -> str:
    clean_raw = sanitize_topic_title(raw_title)
    s_key = (os.getenv("SARVAM_API_KEY") or "").strip()
    if not s_key:
        return clean_raw
    prompt = (
        f"Rewrite this into ONE clean, factual English explainer topic title (7-12 words) suitable for Wikipedia/news research.\n"
        f"RULES: Keep the exact real entity/science/tech subject. NEVER include any YouTuber/channel name, '#shorts', or 'Explained'.\n"
        f"Mode: {mode}\n"
        f"Source Headline: {clean_raw}\n"
        f"Return ONLY the clean topic line."
    )
    try:
        with httpx.Client(
            timeout=12.0,
            headers={"api-subscription-key": s_key, "Content-Type": "application/json"},
        ) as client:
            r = client.post(
                "https://api.sarvam.ai/v1/chat/completions",
                json={
                    "model": "sarvam-105b-conversations",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.25,
                    "max_tokens": 55,
                },
            )
            if r.status_code == 200:
                txt = (r.json().get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
                txt = sanitize_topic_title(txt.splitlines()[0])
                if 18 <= len(txt) <= 105 and not BANNED_TITLE_PAT.search(txt):
                    return txt
    except Exception:
        pass
    return clean_raw


def pick_fresh_topic(content_mode: str = "facttechz", channel_id: str = "channel_04", record: bool = False) -> Dict[str, Any]:
    mode = (content_mode or "facttechz").strip().lower()
    if mode not in MODE_RSS_QUERIES:
        mode = "facttechz"
    history = load_topic_history()
    candidates: List[Dict[str, Any]] = []

    # 1. HackerNews Top AI/Tech stories (highest signal for ai_hacks)
    if mode == "ai_hacks":
        candidates.extend(_fetch_hackernews_ai(limit=8))

    # 2. Credible Google News India RSS (clean researchable entities & real articles)
    for q in MODE_RSS_QUERIES[mode]:
        candidates.extend(_fetch_google_news_rss(q, limit=6))

    # 3. Filtered YouTube Public Atom RSS Outliers (strictly cleaned of unboxing/competitor tags)
    try:
        from app.core.viral_youtube_radar import ViralYouTubeRadar
        scan = ViralYouTubeRadar.scan(mode=mode, max_channels=12, max_age_days=14, top_n=10, resolve_missing=False)
        for it in (scan.get("items") or []):
            raw_t = str(it.get("title") or "").strip()
            if BANNED_TITLE_PAT.search(raw_t):
                continue
            clean_t = sanitize_topic_title(raw_t)
            if len(clean_t) >= 22 and len(clean_t.split()) >= 4:
                candidates.append({
                    "title": clean_t,
                    "url": str(it.get("url") or ""),
                    "source": f"youtube_rss:{it.get('channel_name', '')}",
                    "score": min(86.0, float(it.get("viral_score") or 72.0)),
                })
    except Exception as exc:
        log.warning("[TopicAutopilot] ViralYouTubeRadar skipped: %s", exc)

    candidates.sort(key=lambda x: float(x.get("score") or 0), reverse=True)
    for cand in candidates:
        title = cand["title"]
        if BANNED_TITLE_PAT.search(title) or _is_recent_duplicate(title, history):
            continue
        angle = _sharpen_explainer_angle(title, mode)
        if _is_recent_duplicate(angle, history):
            continue
        if record:
            record_topic_used(angle, mode, cand["source"])
        return {
            "topic": angle,
            "raw_headline": title,
            "source": cand["source"],
            "source_url": cand.get("url", ""),
            "score": cand.get("score", 82.0),
        }

    backups = EVERGREEN_BACKUP.get(mode, EVERGREEN_BACKUP["facttechz"])
    for b in backups:
        if not _is_recent_duplicate(b, history):
            if record:
                record_topic_used(b, mode, "evergreen_backup")
            return {"topic": b, "raw_headline": b, "source": "evergreen_backup", "source_url": "", "score": 75.0}

    chosen = backups[datetime.now(timezone.utc).timetuple().tm_yday % len(backups)]
    return {"topic": chosen, "raw_headline": chosen, "source": "evergreen_rotate", "source_url": "", "score": 75.0}
