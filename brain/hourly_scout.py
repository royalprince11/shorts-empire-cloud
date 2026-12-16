"""
Zero-Cost Hourly Multi-Source Intel Scout:
- Scrapes Indian & Global News, AI/Tech, Geopolitics, Space, History, Finance & Cricket feeds concurrently (~20s, 0 LLM calls!).
- Extracts real article images & video enclosures directly from RSS/Atom XML.
- Deduplicates & clusters same news across multiple websites into a Cross-Source Heat Score.
- Stores cleanly in SQLite (`intel_feed`) + Supabase (`intel_feed` + `shorts-vault/_state/intel_feed.json`)
  + Optional Google Sheets Webhook (`GSHEET_WEBHOOK_URL`) + auto-prunes records >7 days old.

Usage:
  python -m brain.hourly_scout
  python -m brain.hourly_scout --limit-per-niche 4
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx

from brain.intel_sources import INTEL_FEEDS, total_feed_count

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "brain_data" / "brain_memory.db"
IST = timezone(timedelta(hours=5, minutes=30))
UA = {"User-Agent": "ShortsEmpireIntelScout/3.0 (+https://github.com/royalprince11/Social-Media-Automation)"}

_STOP_WORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "over", "after", "amid",
    "says", "said", "will", "have", "has", "are", "was", "were", "new", "live", "news",
    "latest", "update", "updates", "india", "indian", "today", "report", "reports",
    "watch", "video", "photos", "here", "why", "how", "what", "when", "who",
}

_BAD_IMG_SUBSTR = (
    "pixel", "1x1", "favicon", "logo", "icon", "avatar", "sprite", "doubleclick",
    "feedburner", "gravatar", "tracking", ".svg", ".gif",
)


def _load_dotenv() -> None:
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        if "=" in ln and not ln.strip().startswith("#"):
            k, v = ln.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _ist_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


def _find_first(el: ET.Element, *tags: str) -> Optional[ET.Element]:
    for tg in tags:
        hit = el.find(tg)
        if hit is not None:
            return hit
    return None


def _clean_html(s: str) -> str:
    txt = re.sub(r"<!\[CDATA\[([\s\S]*?)\]\]>", r"\1", str(s or ""))
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = txt.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\s+", " ", txt).strip()


def _title_tokens(title: str) -> Set[str]:
    return {t for t in re.findall(r"[a-z0-9]{3,}", str(title or "").lower()) if t not in _STOP_WORDS}


def _extract_media_from_element(el: ET.Element, raw_desc: str) -> Tuple[List[str], List[str]]:
    imgs: List[str] = []
    vids: List[str] = []
    seen: Set[str] = set()

    def _add_img(u: str) -> None:
        u = str(u or "").strip().replace("&amp;", "&")
        if u.startswith("http") and u not in seen and not any(b in u.lower() for b in _BAD_IMG_SUBSTR):
            seen.add(u)
            imgs.append(u)

    def _add_vid(u: str) -> None:
        u = str(u or "").strip().replace("&amp;", "&")
        if u.startswith("http") and u not in seen:
            seen.add(u)
            vids.append(u)

    for child in el.iter():
        tag = child.tag.lower().split("}")[-1]
        if tag in ("content", "thumbnail", "enclosure"):
            u = child.attrib.get("url") or child.attrib.get("href") or ""
            mtype = (child.attrib.get("type") or child.attrib.get("medium") or "").lower()
            if "video" in mtype or u.lower().endswith((".mp4", ".m3u8", ".webm")):
                _add_vid(u)
            elif u:
                _add_img(u)

    for m in re.findall(r'<img[^>]+src=["\'](https?://[^"\']+)["\']', raw_desc or "", re.I):
        _add_img(m)

    return imgs[:3], vids[:2]


def _fetch_one_feed(niche: str, source_name: str, region: str, url: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    try:
        with httpx.Client(timeout=httpx.Timeout(9.0, connect=5.0), headers=UA, follow_redirects=True) as client:
            r = client.get(url)
        if r.status_code != 200 or not r.text:
            return []
        xml_txt = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", r.text)
        root = ET.fromstring(xml_txt)
    except Exception:
        return []

    # Support both RSS (<item>) and Atom (<entry>)
    entries = root.findall(".//item")
    is_atom = False
    if not entries:
        entries = root.findall(".//{http://www.w3.org/2005/Atom}entry") or root.findall(".//entry")
        is_atom = True

    for el in entries[:10]:
        if is_atom:
            t_el = _find_first(el, "{http://www.w3.org/2005/Atom}title", "title")
            l_el = _find_first(el, "{http://www.w3.org/2005/Atom}link", "link")
            d_el = _find_first(el, "{http://www.w3.org/2005/Atom}summary", "{http://www.w3.org/2005/Atom}content", "summary")
            p_el = _find_first(el, "{http://www.w3.org/2005/Atom}published", "{http://www.w3.org/2005/Atom}updated")
            title = _clean_html(t_el.text if t_el is not None else "")
            link = (l_el.attrib.get("href") if l_el is not None else "") or ""
            raw_desc = (d_el.text if d_el is not None else "") or ""
            pub = (p_el.text if p_el is not None else "") or ""
        else:
            title = _clean_html(el.findtext("title") or "")
            link = (el.findtext("link") or "").strip()
            raw_desc = (el.findtext("description") or "") + " " + (el.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or "")
            pub = (el.findtext("pubDate") or "").strip()

        # Strip trailing Google News " - Publisher" suffix
        title = re.sub(r"\s+-\s+[A-Za-z0-9\s.&|]{2,40}$", "", title).strip()
        if len(title) < 18 or not link.startswith("http"):
            continue

        imgs, vids = _extract_media_from_element(el, raw_desc)
        summary = _clean_html(raw_desc)[:220]
        items.append({
            "niche": niche,
            "region": region,
            "source": source_name,
            "title": title[:180],
            "url": link[:400],
            "summary": summary,
            "published_at": pub[:36],
            "image_urls": imgs,
            "video_urls": vids,
        })
    return items


def _fetch_hackernews_ai(limit: int = 10) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    ai_re = re.compile(r"\b(ai|llm|gpt|claude|gemini|nvidia|agent|model|open[- ]source|robot|chip|gpu|openai|anthropic|quantum|apple|google|meta|tesla)\b", re.I)
    try:
        with httpx.Client(timeout=8.0, headers=UA) as client:
            r = client.get("https://hacker-news.firebaseio.com/v0/topstories.json")
            if r.status_code != 200:
                return []
            ids = (r.json() or [])[:25]
            for sid in ids:
                if len(out) >= limit:
                    break
                ir = client.get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json")
                if ir.status_code != 200:
                    continue
                s = ir.json() or {}
                t = str(s.get("title") or "").strip()
                if t and int(s.get("score") or 0) >= 60 and ai_re.search(t):
                    out.append({
                        "niche": "tech_ai",
                        "region": "GLOBAL",
                        "source": f"HackerNews ({s.get('score')} pts)",
                        "title": t[:180],
                        "url": str(s.get("url") or f"https://news.ycombinator.com/item?id={sid}"),
                        "summary": f"Trending on HackerNews with {s.get('score')} points",
                        "published_at": _ist_iso(),
                        "image_urls": [],
                        "video_urls": [],
                    })
    except Exception:
        pass
    return out


def cluster_and_score_intel(raw_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Merge duplicate stories across websites -> boost Cross-Source Heat Score & combine real image URLs."""
    clusters: List[Dict[str, Any]] = []
    now_iso = _ist_iso()

    for it in raw_items:
        toks = _title_tokens(it["title"])
        if len(toks) < 2:
            continue

        matched = None
        for c in clusters:
            if c["niche"] != it["niche"]:
                continue
            ov = len(toks & c["_tokens"])
            denom = max(1, min(len(toks), len(c["_tokens"])))
            if ov >= 3 and (ov / denom) >= 0.55:
                matched = c
                break

        if matched is not None:
            if it["source"] not in matched["sources"]:
                matched["sources"].append(it["source"])
                matched["heat_score"] += 1
            for im in it["image_urls"]:
                if im not in matched["image_urls"] and len(matched["image_urls"]) < 5:
                    matched["image_urls"].append(im)
            for vd in it["video_urls"]:
                if vd not in matched["video_urls"] and len(matched["video_urls"]) < 3:
                    matched["video_urls"].append(vd)
            if not matched["summary"] and it["summary"]:
                matched["summary"] = it["summary"]
            if it["region"] == "IN":
                matched["region"] = "IN"
        else:
            story_key = hashlib.sha1(f"{it['niche']}:{' '.join(sorted(list(toks))[:6])}".encode("utf-8")).hexdigest()[:20]
            clusters.append({
                "story_key": story_key,
                "niche": it["niche"],
                "region": it["region"],
                "title": it["title"],
                "url": it["url"],
                "summary": it["summary"],
                "sources": [it["source"]],
                "heat_score": 1 + (1 if it["image_urls"] else 0),
                "image_urls": list(it["image_urls"][:5]),
                "video_urls": list(it["video_urls"][:3]),
                "published_at": it["published_at"] or now_iso,
                "scraped_at": now_iso,
                "_tokens": toks,
            })

    for c in clusters:
        c.pop("_tokens", None)
        # India-relevance & media bonus for final ranking
        c["heat_score"] = int(len(c["sources"]) * 2 + (1 if c["image_urls"] else 0) + (1 if c["region"] == "IN" else 0))

    clusters.sort(key=lambda x: (x["heat_score"], len(x["image_urls"])), reverse=True)
    return clusters


def _init_intel_sqlite() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(DB_PATH)) as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS intel_feed (
                story_key TEXT PRIMARY KEY,
                niche TEXT NOT NULL,
                region TEXT DEFAULT 'IN',
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                summary TEXT DEFAULT '',
                sources_json TEXT DEFAULT '[]',
                heat_score INTEGER DEFAULT 1,
                image_urls_json TEXT DEFAULT '[]',
                video_urls_json TEXT DEFAULT '[]',
                published_at TEXT DEFAULT '',
                scraped_at TEXT NOT NULL
            )
            """
        )


def save_intel_everywhere(clusters: List[Dict[str, Any]], stats: Dict[str, Any]) -> Dict[str, Any]:
    _init_intel_sqlite()
    top_rows = clusters[:220]
    cutoff = (datetime.now(IST) - timedelta(days=7)).isoformat(timespec="seconds")

    # 1. Local SQLite (fast + auto-prune > 7 days)
    with sqlite3.connect(str(DB_PATH)) as con:
        for c in top_rows:
            con.execute(
                """
                INSERT INTO intel_feed
                  (story_key, niche, region, title, url, summary, sources_json, heat_score, image_urls_json, video_urls_json, published_at, scraped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(story_key) DO UPDATE SET
                  heat_score=MAX(intel_feed.heat_score, excluded.heat_score),
                  sources_json=excluded.sources_json,
                  image_urls_json=CASE WHEN length(excluded.image_urls_json) > length(intel_feed.image_urls_json) THEN excluded.image_urls_json ELSE intel_feed.image_urls_json END,
                  scraped_at=excluded.scraped_at
                """,
                (
                    c["story_key"], c["niche"], c["region"], c["title"], c["url"], c["summary"],
                    json.dumps(c["sources"], ensure_ascii=False), int(c["heat_score"]),
                    json.dumps(c["image_urls"], ensure_ascii=False), json.dumps(c["video_urls"], ensure_ascii=False),
                    c["published_at"], c["scraped_at"],
                ),
            )
        con.execute("DELETE FROM intel_feed WHERE scraped_at < ?", (cutoff,))

    out_status = {"sqlite_saved": len(top_rows), "supabase_table": False, "supabase_vault": False, "gsheet": "not_configured"}

    # 2. Supabase Storage Vault (_state/intel_feed.json) + Postgres table (if created)
    sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    sb_key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    if sb_url and sb_key:
        vault_payload = {
            "updated_at_ist": _ist_iso(),
            "stats": stats,
            "items": top_rows[:160],
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                vr = client.post(
                    f"{sb_url}/storage/v1/object/shorts-vault/_state/intel_feed.json",
                    headers={
                        "apikey": sb_key,
                        "Authorization": f"Bearer {sb_key}",
                        "Content-Type": "application/json",
                        "x-upsert": "true",
                    },
                    content=json.dumps(vault_payload, ensure_ascii=False).encode("utf-8"),
                )
                out_status["supabase_vault"] = vr.status_code in (200, 201)

                rest_h = {
                    "apikey": sb_key,
                    "Content-Type": "application/json",
                    "Prefer": "resolution=merge-duplicates,return=minimal",
                }
                if sb_key.startswith("eyJ"):
                    rest_h["Authorization"] = f"Bearer {sb_key}"
                sb_rows = [
                    {
                        "story_key": c["story_key"],
                        "niche": c["niche"],
                        "region": c["region"],
                        "title": c["title"],
                        "url": c["url"],
                        "summary": c["summary"],
                        "sources_json": c["sources"],
                        "heat_score": c["heat_score"],
                        "image_urls_json": c["image_urls"],
                        "video_urls_json": c["video_urls"],
                        "published_at": c["published_at"],
                        "scraped_at": c["scraped_at"],
                    }
                    for c in top_rows[:120]
                ]
                tr = client.post(f"{sb_url}/rest/v1/intel_feed?on_conflict=story_key", headers=rest_h, json=sb_rows)
                out_status["supabase_table"] = tr.status_code in (200, 201, 204)
        except Exception as exc:
            out_status["supabase_error"] = str(exc)[:140]

    # 3. Optional Google Sheets Apps Script Webhook Mirror (Never crashes pipeline!)
    gs_url = (os.getenv("GSHEET_WEBHOOK_URL") or "").strip()
    if gs_url.startswith("http"):
        try:
            sheet_rows = [
                {
                    "scraped_at": c["scraped_at"],
                    "niche": c["niche"],
                    "region": c["region"],
                    "heat_score": c["heat_score"],
                    "title": c["title"],
                    "sources": ", ".join(c["sources"][:4]),
                    "images_count": len(c["image_urls"]),
                    "url": c["url"],
                }
                for c in top_rows[:40]
            ]
            with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                gr = client.post(gs_url, json={"tab": "Intel_Feed", "rows": sheet_rows})
            out_status["gsheet"] = "synced" if gr.status_code in (200, 201, 302) else f"http_{gr.status_code}"
        except Exception as exc:
            out_status["gsheet"] = f"skipped:{str(exc)[:60]}"

    return out_status


_GENERIC_CROSS_NICHE = {
    "international", "national", "global", "world", "action", "suspended", "suspension",
    "banned", "ban", "illegal", "legal", "rules", "rule", "test", "testing", "report",
    "reported", "confirmed", "official", "crisis", "shock", "big", "major", "massive",
    "change", "changes", "forced", "forces", "relief", "cut", "cuts", "launch", "launched",
    "startup", "company", "market", "record", "historic", "first", "second", "third",
    "past", "future", "years", "month", "week", "today", "overnight", "against", "under",
    "strict", "review", "update", "breaking", "alert", "exclusive", "inside", "truth",
}


def query_cached_intel_images(topic: str, limit: int = 8, niche: str = "") -> List[Dict[str, str]]:
    """Retrieve pre-scraped real photos strictly from the SAME niche with >=2 distinctive topic tokens."""
    toks = {t for t in _title_tokens(topic) if t not in _GENERIC_CROSS_NICHE}
    if len(toks) < 2:
        toks = _title_tokens(topic)
    if not toks:
        return []
    niche_clean = str(niche or "").strip().lower()
    min_ov = 2 if len(toks) >= 2 else 1

    candidates: List[Tuple[int, Dict[str, str]]] = []
    seen_u: Set[str] = set()

    def _consider(row_niche: str, title: str, srcs: List[str], imgs: List[str]) -> None:
        if niche_clean and row_niche and str(row_niche).strip().lower() != niche_clean:
            return
        t_toks = {t for t in _title_tokens(title) if t not in _GENERIC_CROSS_NICHE}
        ov = len(toks & t_toks)
        if ov < min_ov:
            return
        src_lbl = str(srcs[0] if srcs else "INTEL NEWS").upper()[:18]
        for u in imgs:
            if u and u not in seen_u:
                seen_u.add(u)
                candidates.append((ov, {"url": u, "description": title, "source": f"LIVE \u2022 {src_lbl}"}))

    if DB_PATH.is_file():
        try:
            with sqlite3.connect(str(DB_PATH)) as con:
                if niche_clean:
                    rows = con.execute(
                        "SELECT niche, title, sources_json, image_urls_json FROM intel_feed WHERE niche=? ORDER BY scraped_at DESC LIMIT 160",
                        (niche_clean,),
                    ).fetchall()
                else:
                    rows = con.execute(
                        "SELECT niche, title, sources_json, image_urls_json FROM intel_feed ORDER BY scraped_at DESC LIMIT 200"
                    ).fetchall()
            for r_niche, title, srcs_j, imgs_j in rows:
                _consider(r_niche, title, json.loads(srcs_j or "[]"), json.loads(imgs_j or "[]"))
        except Exception:
            pass

    if not candidates:
        sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
        if sb_url:
            try:
                r = httpx.get(f"{sb_url}/storage/v1/object/public/shorts-vault/_state/intel_feed.json", timeout=8.0)
                if r.status_code == 200:
                    for it in (r.json().get("items") or []):
                        _consider(str(it.get("niche") or ""), str(it.get("title") or ""), it.get("sources") or [], it.get("image_urls") or [])
            except Exception:
                pass

    candidates.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in candidates[:limit]]



def run_hourly_scout(limit_per_niche: int = 0) -> Dict[str, Any]:
    _load_dotenv()
    tasks: List[Tuple[str, str, str, str]] = []
    for niche, feeds in INTEL_FEEDS.items():
        subset = feeds[:limit_per_niche] if limit_per_niche > 0 else feeds
        for src_name, reg, url in subset:
            tasks.append((niche, src_name, reg, url))

    raw_items: List[Dict[str, Any]] = []
    feeds_ok = 0
    with ThreadPoolExecutor(max_workers=16) as pool:
        futs = [pool.submit(_fetch_one_feed, n, s, reg, u) for (n, s, reg, u) in tasks]
        for fut in as_completed(futs):
            res = fut.result()
            if res:
                feeds_ok += 1
                raw_items.extend(res)

    raw_items.extend(_fetch_hackernews_ai(limit=8))
    clusters = cluster_and_score_intel(raw_items)

    with_imgs = sum(1 for c in clusters if c["image_urls"])
    in_count = sum(1 for c in clusters if c["region"] == "IN")
    stats = {
        "feeds_configured": total_feed_count(),
        "feeds_queried": len(tasks),
        "feeds_succeeded": feeds_ok,
        "raw_articles": len(raw_items),
        "unique_stories": len(clusters),
        "stories_with_real_images": with_imgs,
        "india_stories": in_count,
    }
    sync_res = save_intel_everywhere(clusters, stats)
    print(
        f"[HourlyScout] Feeds OK={feeds_ok}/{len(tasks)} | Raw={len(raw_items)} -> Unique={len(clusters)} "
        f"| India={in_count} | WithImages={with_imgs} | Sync={sync_res}"
    )
    if clusters:
        print("  Top 5 Heated Stories:")
        for c in clusters[:5]:
            print(f"   - [Heat {c['heat_score']} | {c['niche']} | {len(c['image_urls'])} imgs | {len(c['sources'])} srcs] {c['title'][:85]}")
    try:
        from brain.agent_ledger import record_agent_event
        top_t = str(clusters[0]["title"])[:70] if clusters else "No stories"
        record_agent_event(
            "A01",
            f"Scanned {feeds_ok}/{len(tasks)} feeds -> {len(clusters)} unique stories ({in_count} India, {with_imgs} w/ media). Top: {top_t}",
            status="ok" if clusters else "warn",
            niche="all",
            metrics={"feeds_ok": feeds_ok, "unique": len(clusters), "india": in_count, "with_media": with_imgs},
            mark_hourly=True,
        )
    except Exception:
        pass
    return {"stats": stats, "sync": sync_res, "top": clusters[:10]}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Shorts Empire Hourly Multi-Source Intel Scout")
    ap.add_argument("--limit-per-niche", type=int, default=0, help="Limit feeds per niche (0 = ALL)")
    args = ap.parse_args()
    run_hourly_scout(limit_per_niche=args.limit_per_niche)


if __name__ == "__main__":
    main()
