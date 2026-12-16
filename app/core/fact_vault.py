"""
Stage 1-4 Deep Research Brain & Structured Fact Vault (`FactVaultEngine`).

Executes before any script is written:
1. Parallel Multi-Source Retrieval:
   - Full clean news/web articles via `trafilatura` + search
   - Wikipedia summary & chronological timeline extract
   - Top 1-2 relevant YouTube video transcripts via `youtube-transcript-api` + `yt_dlp`
2. Structured `fact_vault.json` with Entity & Era Locking (`fact`, `entity`, `context`, `year`, `source_name`)
3. Visual Evidence Extraction: 1-2 short real verbatim headlines/quotes for Proof / Newspaper Cutout beats
4. Persists `fact_vault.json` and builds strict grounded context for scriptwriting.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, wait as cf_wait
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx

from app.config import DATA_DIR

log = logging.getLogger(__name__)

_BLOCKED_SOURCE_PAT = re.compile(r"(?:wikipedia\.org|wikimedia\.org|wikidata\.org)", re.I)
_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _slugify(txt: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (txt or "").lower()).strip("-")
    return (s[:64] or "topic")


def _clean_source_label(raw: Any, url: str = "") -> str:
    label = re.sub(
        r"\s*\([^)]*(?:LIMITED|LTD|INC|PVT|LLC|CORP|MEDIA|PLATFORMS)[^)]*\)",
        "",
        str(raw or ""),
        flags=re.I,
    ).strip(" -|:,")
    if label and not _BLOCKED_SOURCE_PAT.search(label):
        return label[:42]
    if url:
        host = (urlparse(url).hostname or "").removeprefix("www.")
        if host and not _BLOCKED_SOURCE_PAT.search(host):
            return host[:42]
    return "Editorial Archive"


def _lane_a_news_articles(topic: str, extra_signals: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Lane A: Fetch clean full articles via `trafilatura` + DuckDuckGo / editorial scraper."""
    out: List[Dict[str, Any]] = []
    seen_urls: set[str] = set()

    try:
        from app.core.media_sourcer import extract_live_articles_and_photos
        scraped = extract_live_articles_and_photos(topic, max_urls=5, per_url_timeout=4.5, max_images=10)
        for art in (scraped.get("articles") or []):
            u = str(art.get("url") or "").strip()
            body = str(art.get("article_body") or "").strip()
            title = str(art.get("title") or "").strip()
            if not u or u in seen_urls or _BLOCKED_SOURCE_PAT.search(u):
                continue
            if len(body) < 120 and len(title) < 20:
                continue
            seen_urls.add(u)
            pub = _clean_source_label(art.get("publisher_name") or art.get("credit_domain"), u)
            out.append({
                "source_type": "news_article",
                "title": title or topic,
                "url": u,
                "publisher_name": pub,
                "summary": str(art.get("summary") or body[:320]).strip(),
                "article_body": body[:5000],
                "article_images": art.get("article_images") or [],
            })
    except Exception as exc:
        log.debug("[FactVault-LaneA] extract_live_articles_and_photos note: %s", exc)

    # Enrich with direct Google News RSS + trafilatura extract if < 2 full articles retrieved
    if len(out) < 2:
        try:
            import trafilatura
            q_enc = urllib.parse.quote_plus(topic)
            rss_url = f"https://news.google.com/rss/search?q={q_enc}&hl=en-IN&gl=IN&ceid=IN:en"
            with httpx.Client(timeout=5.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as client:
                r = client.get(rss_url)
                if r.status_code == 200 and "<item>" in r.text:
                    items = re.findall(r"<item>(.*?)</item>", r.text, flags=re.S)[:5]
                    for item in items:
                        if len(out) >= 4:
                            break
                        t_m = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", item, flags=re.S)
                        l_m = re.search(r"<link>(.*?)</link>", item, flags=re.S)
                        s_m = re.search(r"<source[^>]*>(.*?)</source>", item, flags=re.S)
                        cand_url = (l_m.group(1) if l_m else "").strip()
                        cand_title = re.sub(r"<[^>]+>", "", (t_m.group(1) if t_m else "")).strip()
                        pub_raw = re.sub(r"<[^>]+>", "", (s_m.group(1) if s_m else "")).strip()
                        if not cand_url or cand_url in seen_urls or _BLOCKED_SOURCE_PAT.search(cand_url):
                            continue
                        try:
                            downloaded = trafilatura.fetch_url(cand_url)
                            ext_json = trafilatura.extract(
                                downloaded, output_format="json", include_comments=False
                            ) if downloaded else None
                            body = ""
                            if ext_json:
                                parsed = json.loads(ext_json)
                                body = str(parsed.get("text") or "").strip()
                                cand_title = str(parsed.get("title") or cand_title).strip()
                            if cand_title or body:
                                seen_urls.add(cand_url)
                                pub = _clean_source_label(pub_raw, cand_url)
                                out.append({
                                    "source_type": "news_article",
                                    "title": cand_title or topic,
                                    "url": cand_url,
                                    "publisher_name": pub,
                                    "summary": (body[:320] if body else cand_title),
                                    "article_body": (body[:4500] if body else cand_title),
                                    "article_images": [],
                                })
                        except Exception:
                            continue
        except Exception as exc:
            log.debug("[FactVault-LaneA] Google News trafilatura note: %s", exc)

    # Merge existing scraped signals passed from TrendRadar without duplicating URLs
    for sig in (extra_signals or []):
        u = str(sig.get("url") or "").strip()
        body = str(sig.get("article_body") or sig.get("summary") or "").strip()
        title = str(sig.get("title") or "").strip()
        if _BLOCKED_SOURCE_PAT.search(u):
            continue
        if u and u in seen_urls:
            continue
        if len(body) >= 60 or len(title) >= 20:
            if u:
                seen_urls.add(u)
            pub = _clean_source_label(sig.get("publisher_name"), u)
            out.append({
                "source_type": "news_article",
                "title": title or topic,
                "url": u,
                "publisher_name": pub,
                "summary": str(sig.get("summary") or body[:320]).strip(),
                "article_body": body[:4500],
                "article_images": sig.get("article_images") or [],
            })

    return out


def _extract_wiki_queries(topic: str) -> List[str]:
    clean = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(topic or "")).strip()
    stop = {
        "why", "how", "what", "when", "where", "who", "the", "a", "an", "is", "are", "was", "were",
        "has", "have", "had", "never", "ever", "actually", "really", "still", "from", "into", "over",
        "under", "with", "that", "this", "these", "those", "does", "did", "can", "could", "will",
        "would", "explained", "truth", "secret", "mystery", "facttechz", "hindi", "shorts", "new",
        "about", "behind", "inside", "between", "through", "than", "your", "their", "its", "of", "in", "on", "to", "for", "and",
    }
    words = [w for w in clean.split() if len(w) > 1]
    core = [w for w in words if w.lower() not in stop]
    # Also extract proper-noun phrases (capitalized runs)
    proper = re.findall(r"(?:[A-Z][a-zA-Z0-9\-]+(?:\s+[A-Z0-9][a-zA-Z0-9\-]+){0,3})", clean)
    proper = [p.strip() for p in proper if len(p.strip()) >= 4 and p.strip().lower() not in stop]

    queries: List[str] = []
    if core:
        queries.append(" ".join(core[:6]))
    for p in proper[:3]:
        if p not in queries:
            queries.append(p)
    if len(core) >= 2:
        q2 = " ".join(core[:3])
        if q2 not in queries:
            queries.append(q2)
    if clean and clean not in queries:
        queries.append(clean)
    return queries[:4]


def _lane_b_wikipedia_timeline(topic: str) -> Dict[str, Any]:
    """Lane B: Smart multi-query Wikipedia extractor with real URL, full extract & timeline."""
    headers = {"User-Agent": "EmpireShortsStudio/2.0 (https://github.com/royalprince11/Social-Media-Automation)"}
    out: Dict[str, Any] = {
        "source_type": "encyclopedic_archive",
        "source_name": "Wikipedia Research Archive",
        "title": "",
        "url": "",
        "summary": "",
        "timeline": [],
        "article_body": "",
    }
    try:
        queries = _extract_wiki_queries(topic)
        with httpx.Client(timeout=8.0, headers=headers, follow_redirects=True) as client:
            hits = []
            for q in queries:
                sr = client.get(
                    "https://en.wikipedia.org/w/api.php",
                    params={
                        "action": "query",
                        "list": "search",
                        "srsearch": q,
                        "srlimit": 3,
                        "format": "json",
                    },
                )
                if sr.status_code == 200:
                    cand = (sr.json().get("query") or {}).get("search") or []
                    if cand:
                        hits = cand
                        break
            if not hits:
                return out

            bodies: List[str] = []
            timeline_rows: List[str] = []
            for h_idx, h in enumerate(hits[:2]):
                page_title = str(h.get("title") or "").strip()
                if not page_title:
                    continue
                ex_r = client.get(
                    "https://en.wikipedia.org/w/api.php",
                    params={
                        "action": "query",
                        "prop": "extracts|info",
                        "inprop": "url",
                        "explaintext": 1,
                        "exchars": 5500,
                        "titles": page_title,
                        "format": "json",
                    },
                )
                if ex_r.status_code != 200:
                    continue
                pages = ((ex_r.json().get("query") or {}).get("pages") or {})
                for page_obj in pages.values():
                    extract = str(page_obj.get("extract") or "").strip()
                    fullurl = str(page_obj.get("fullurl") or "").strip()
                    if not extract:
                        continue
                    if h_idx == 0:
                        out["title"] = page_title
                        out["url"] = fullurl or f"https://en.wikipedia.org/wiki/{urllib.parse.quote(page_title.replace(' ', '_'))}"
                        out["summary"] = extract[:800]
                    bodies.append(f"[{page_title}]\n{extract[:3500]}")
                    for sent in _SENT_SPLIT_RE.split(extract[:5500]):
                        s_clean = " ".join(sent.split()).strip()
                        if 35 <= len(s_clean) <= 240 and (_YEAR_RE.search(s_clean) or re.search(r"\b\d+(?:[.,]\d+)?\s*(?:%|km|m|ft|million|billion|years|tons|degrees|kg|liters|hours|days)\b", s_clean, re.I)):
                            if s_clean not in timeline_rows:
                                timeline_rows.append(s_clean)
                        if len(timeline_rows) >= 12:
                            break
                    break

            out["article_body"] = "\n\n".join(bodies)[:6500]
            out["timeline"] = timeline_rows
    except Exception as exc:
        log.debug("[FactVault-LaneB] Wikipedia timeline skipped cleanly: %s", exc)
    return out


def _lane_c_youtube_transcripts(topic: str, max_videos: int = 2) -> List[Dict[str, Any]]:
    """Lane C: Search top relevant YouTube videos and pull transcripts via `youtube-transcript-api`."""
    results: List[Dict[str, Any]] = []
    entries: List[Dict[str, Any]] = []

    def _yt_search():
        if os.getenv("CLOUD_MODE") == "1": return []
        import yt_dlp
        opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "ignoreerrors": True,
            "extract_flat": True,
            "noplaylist": True,
            "socket_timeout": 4,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch3:{topic}", download=False)
        return [e for e in (info.get("entries") or []) if isinstance(e, dict)] if isinstance(info, dict) else []

    pool = ThreadPoolExecutor(max_workers=1)
    fut = pool.submit(_yt_search)
    try:
        entries = fut.result(timeout=6.0)
    except Exception as exc:
        log.debug("[FactVault-LaneC] ytsearch timeout/skip: %s", exc)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    if not entries:
        return results

    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        yt_api = YouTubeTranscriptApi()
    except Exception:
        return results

    for ent in entries:
        if len(results) >= max_videos:
            break
        vid_id = str(ent.get("id") or "").strip()
        if not vid_id:
            continue
        title = str(ent.get("title") or topic).strip()
        channel = str(ent.get("channel") or ent.get("uploader") or "YouTube").strip()
        transcript_text = ""
        try:
            if hasattr(yt_api, "fetch"):
                fetched = yt_api.fetch(vid_id, languages=["en", "hi", "en-IN", "en-US"])
                transcript_text = " ".join(
                    str(getattr(seg, "text", "") or (seg.get("text", "") if isinstance(seg, dict) else ""))
                    for seg in fetched
                )
            elif hasattr(YouTubeTranscriptApi, "get_transcript"):
                fetched = YouTubeTranscriptApi.get_transcript(vid_id, languages=["en", "hi"])
                transcript_text = " ".join(str(seg.get("text", "")) for seg in fetched if isinstance(seg, dict))
        except Exception as exc_tr:
            log.debug("[FactVault-LaneC] Transcript unavailable for %s (%s)", vid_id, type(exc_tr).__name__)
            continue

        clean_tr = " ".join(re.sub(r"\[[^\]]+\]", "", transcript_text).split())[:2400]
        if len(clean_tr) >= 80:
            results.append({
                "source_type": "youtube_transcript",
                "video_id": vid_id,
                "title": title,
                "channel": channel,
                "source_name": f"YouTube / {channel}",
                "url": f"https://www.youtube.com/watch?v={vid_id}",
                "transcript_excerpt": clean_tr,
            })

    return results


_NON_ENTITY_STARTERS = frozenset({
    "the", "this", "that", "these", "those", "there", "here", "when", "while",
    "where", "after", "before", "during", "since", "until", "however", "meanwhile",
    "although", "though", "because", "despite", "moreover", "furthermore", "also",
    "but", "and", "for", "from", "with", "into", "over", "under", "about", "what",
    "why", "how", "who", "which", "one", "two", "three", "four", "five", "new", "indian",
})


def _deterministic_fact_extract(topic: str, retrieval: Dict[str, Any], max_facts: int = 16) -> List[Dict[str, str]]:
    """Deterministic fallback extractor when LLM extraction is skipped or unavailable."""
    facts: List[Dict[str, str]] = []
    seen_f: set[str] = set()
    main_ent = " ".join(w for w in topic.split()[:3] if w.isalnum() or re.match(r"[\w'-]+", w)) or topic

    sources_feed: List[Tuple[str, str]] = []
    for art in (retrieval.get("articles") or []):
        pub = _clean_source_label(art.get("publisher_name"), art.get("url") or "")
        sources_feed.append((pub, f"{art.get('title', '')}. {art.get('article_body', '')}"))
    wiki = retrieval.get("wikipedia") or {}
    if wiki.get("timeline") or wiki.get("summary"):
        sources_feed.append((
            "Encyclopedic Timeline Archive",
            ". ".join(wiki.get("timeline") or []) + ". " + str(wiki.get("summary") or ""),
        ))
    for yt in (retrieval.get("youtube_transcripts") or []):
        sources_feed.append((yt.get("source_name") or "YouTube Archive", yt.get("transcript_excerpt") or ""))

    for src_name, blob in sources_feed:
        if len(facts) >= max_facts:
            break
        for sent in _SENT_SPLIT_RE.split(blob or ""):
            s = " ".join(sent.split()).strip()
            if not (40 <= len(s) <= 230):
                continue
            norm_k = re.sub(r"[^a-z0-9]+", "", s.lower())[:60]
            if not norm_k or norm_k in seen_f:
                continue
            ym = _YEAR_RE.search(s)
            ent_matches = [
                cand for cand in re.findall(r"\b[A-Z][a-zA-Z0-9'-]{2,}(?:\s+[A-Z][a-zA-Z0-9'-]{2,}){0,2}\b", s)
                if cand.split()[0].lower() not in _NON_ENTITY_STARTERS
            ]
            entity = ent_matches[0] if ent_matches else main_ent
            seen_f.add(norm_k)
            facts.append({
                "fact": s,
                "entity": entity[:48],
                "context": topic[:64],
                "year": ym.group(1) if ym else "",
                "source_name": _clean_source_label(src_name),
            })
            if len(facts) >= max_facts:
                break
    return facts


class FactVaultEngine:
    """4-Stage Deep Research Brain producing `fact_vault.json` and visual evidence."""

    @classmethod
    def stage1_multi_source_retrieve(
        cls,
        topic: str,
        extra_signals: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        clean_topic = (topic or "").strip()
        articles: List[Dict[str, Any]] = []
        wikipedia: Dict[str, Any] = {}
        yt_transcripts: List[Dict[str, Any]] = []

        pool = ThreadPoolExecutor(max_workers=3)
        f_news = pool.submit(_lane_a_news_articles, clean_topic, extra_signals)
        f_wiki = pool.submit(_lane_b_wikipedia_timeline, clean_topic)
        f_yt = pool.submit(_lane_c_youtube_transcripts, clean_topic, 2)
        try:
            cf_wait([f_news, f_wiki, f_yt], timeout=14.0)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

        if f_news.done() and not f_news.cancelled():
            try:
                articles = f_news.result() or []
            except Exception:
                articles = []
        if f_wiki.done() and not f_wiki.cancelled():
            try:
                wikipedia = f_wiki.result() or {}
            except Exception:
                wikipedia = {}
        if f_yt.done() and not f_yt.cancelled():
            try:
                yt_transcripts = f_yt.result() or []
            except Exception:
                yt_transcripts = []

        source_count = len(articles) + (1 if wikipedia.get("summary") else 0) + len(yt_transcripts)
        return {
            "topic": clean_topic,
            "articles": articles,
            "wikipedia": wikipedia,
            "youtube_transcripts": yt_transcripts,
            "sources_count": source_count,
        }

    @classmethod
    def stage2_build_fact_vault(
        cls,
        topic: str,
        niche: str,
        retrieval: Dict[str, Any],
        max_facts: int = 20,
    ) -> List[Dict[str, str]]:
        """Extracts entity-, number-, and URL-locked verified facts into structured `fact_vault`."""
        corpus_docs: List[Dict[str, Any]] = []
        source_url_map: Dict[str, str] = {}

        for art in (retrieval.get("articles") or [])[:5]:
            pub = str(art.get("publisher_name") or "Editorial Desk").strip()
            url = str(art.get("url") or "").strip()
            body = str(art.get("article_body") or art.get("summary") or "").strip()
            if len(body) < 80:
                continue
            if url:
                source_url_map[pub.lower()] = url
            corpus_docs.append({
                "source_name": pub,
                "source_url": url,
                "title": art.get("title") or topic,
                "text": body[:2200],
            })

        wiki = retrieval.get("wikipedia") or {}
        if wiki.get("summary") or wiki.get("article_body") or wiki.get("timeline"):
            w_url = str(wiki.get("url") or "").strip()
            w_name = f"Wikipedia: {wiki.get('title') or topic}"
            if w_url:
                source_url_map[w_name.lower()] = w_url
                source_url_map["wikipedia"] = w_url
                source_url_map["encyclopedic timeline archive"] = w_url
            corpus_docs.append({
                "source_name": w_name,
                "source_url": w_url,
                "title": wiki.get("title") or topic,
                "timeline": (wiki.get("timeline") or [])[:12],
                "text": str(wiki.get("article_body") or wiki.get("summary") or "")[:3600],
            })

        for yt in (retrieval.get("youtube_transcripts") or [])[:2]:
            txt = str(yt.get("transcript_excerpt") or "").strip()
            if len(txt) < 80:
                continue
            corpus_docs.append({
                "source_name": yt.get("source_name") or "YouTube Archive",
                "source_url": str(yt.get("url") or ""),
                "title": yt.get("title"),
                "text": txt[:1400],
            })

        extracted: List[Dict[str, str]] = []
        if corpus_docs:
            prompt = (
                f"Analyze this verified multi-source research corpus on '{topic}' (niche: {niche}).\n"
                "Extract 10 to 16 distinct, concrete, strictly verifiable facts (prioritize hard numbers, dates, measurements, mechanisms, and comparisons) grounded ONLY in the corpus.\n"
                "Return ONE valid JSON object with key `fact_vault` matching this EXACT schema:\n"
                "{\n"
                '  "fact_vault": [\n'
                "    {\n"
                '      "fact": "Concise verified claim with exact number/mechanism from corpus",\n'
                '      "entity": "Exact person, place, object, or organization",\n'
                '      "context": "Exact scientific/technical/event domain",\n'
                '      "year": "4-digit year if mentioned in corpus, else empty string",\n'
                '      "source_name": "Exact source_name from corpus",\n'
                '      "source_url": "Exact source_url from corpus"\n'
                "    }\n"
                "  ]\n"
                "}\n"
                "RULES: NEVER fabricate stats or copy the topic title as a fact. Use ONLY facts present in CORPUS.\n"
                "CORPUS:\n" + json.dumps(corpus_docs, ensure_ascii=False)
            )

            sarvam_key = (os.getenv("SARVAM_API_KEY") or "").strip()
            gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
            raw_json = None

            try:
                from app.core.research_engine import _extract_json_obj
                with httpx.Client(timeout=22.0) as client:
                    # 1. Fast & reliable Sarvam-105B
                    if sarvam_key and raw_json is None:
                        try:
                            resp = client.post(
                                "https://api.sarvam.ai/v1/chat/completions",
                                headers={"api-subscription-key": sarvam_key, "Content-Type": "application/json"},
                                json={
                                    "model": "sarvam-105b-conversations",
                                    "temperature": 0.15,
                                    "max_tokens": 2800,
                                    "messages": [
                                        {"role": "system", "content": "Return ONLY a valid JSON object with key fact_vault."},
                                        {"role": "user", "content": prompt},
                                    ],
                                },
                            )
                            if resp.status_code == 200:
                                txt = ((resp.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                                parsed = _extract_json_obj(txt)
                                if isinstance(parsed, dict) and parsed.get("fact_vault"):
                                    raw_json = parsed
                        except Exception as exc_s:
                            log.debug("[FactVault] Sarvam extraction note: %s", exc_s)

                    # 2. Gemini fallback (verified active models only)
                    if gemini_key and raw_json is None:
                        for model in ("gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash"):
                            try:
                                resp = client.post(
                                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                    headers={"x-goog-api-key": gemini_key},
                                    json={
                                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.15},
                                        "contents": [{"parts": [{"text": prompt}]}],
                                    },
                                )
                                if resp.status_code == 200:
                                    parts = (((resp.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                                    txt = "".join(p.get("text") or "" for p in parts if not p.get("thought"))
                                    parsed = _extract_json_obj(txt)
                                    if isinstance(parsed, dict) and parsed.get("fact_vault"):
                                        raw_json = parsed
                                        break
                            except Exception:
                                continue
            except Exception as exc_llm:
                log.debug("[FactVault] Stage 2 LLM fallback: %s", exc_llm)

            if isinstance(raw_json, dict):
                default_url = next((d["source_url"] for d in corpus_docs if d.get("source_url")), "")
                for row in (raw_json.get("fact_vault") or []):
                    if not isinstance(row, dict):
                        continue
                    fact_txt = " ".join(str(row.get("fact") or "").split()).strip()
                    if len(fact_txt) < 20 or fact_txt.lower().startswith("detailed factual breakdown"):
                        continue
                    sname = str(row.get("source_name") or "").strip() or (corpus_docs[0]["source_name"])
                    surl = str(row.get("source_url") or "").strip()
                    if not surl:
                        surl = source_url_map.get(sname.lower()) or source_url_map.get("wikipedia") or default_url
                    extracted.append({
                        "fact": fact_txt[:260],
                        "entity": str(row.get("entity") or topic)[:80],
                        "context": str(row.get("context") or niche)[:90],
                        "year": str(row.get("year") or "")[:12],
                        "source_name": sname[:70],
                        "source_url": surl[:300],
                    })
                    if len(extracted) >= max_facts:
                        break

        if len(extracted) < 4:
            det = _deterministic_fact_extract(topic, retrieval, max_facts=max_facts)
            default_url = str((retrieval.get("wikipedia") or {}).get("url") or "")
            if not default_url:
                default_url = next((str(a.get("url") or "") for a in (retrieval.get("articles") or []) if a.get("url")), "")
            seen_f = {x["fact"].lower() for x in extracted}
            for row in det:
                ft = str(row.get("fact") or "").strip()
                if ft and ft.lower() not in seen_f and not ft.lower().startswith("detailed factual breakdown"):
                    if not row.get("source_url"):
                        row["source_url"] = default_url
                    extracted.append(row)
                    seen_f.add(ft.lower())
                    if len(extracted) >= max_facts:
                        break

        return extracted[:max_facts]

    @classmethod
    def stage3_extract_visual_evidence(
        cls,
        topic: str,
        retrieval: Dict[str, Any],
        max_quotes: int = 2,
    ) -> List[Dict[str, str]]:
        """Extracts 1-2 short real verbatim headlines/quotes from scraped news articles."""
        out: List[Dict[str, str]] = []
        seen: set[str] = set()
        for art in (retrieval.get("articles") or []):
            if len(out) >= max_quotes:
                break
            url = str(art.get("url") or "").strip()
            if not url or _BLOCKED_SOURCE_PAT.search(url):
                continue
            pub = _clean_source_label(art.get("publisher_name"), url)
            title = " ".join(str(art.get("title") or "").split()).strip()
            body = " ".join(str(art.get("article_body") or "").split()).strip()

            # Prefer a sharp factual lead sentence from body or clean headline verbatim in article
            chosen_quote = ""
            for sent in _SENT_SPLIT_RE.split(body[:2500]):
                s_clean = " ".join(sent.split()).strip()
                if 42 <= len(s_clean) <= 138 and any(ch.isdigit() for ch in s_clean):
                    chosen_quote = s_clean
                    break
            if not chosen_quote and 28 <= len(title) <= 135:
                chosen_quote = title
            if not chosen_quote:
                continue
            key = re.sub(r"[^a-z0-9]+", "", chosen_quote.lower())[:48]
            if key in seen:
                continue
            seen.add(key)
            out.append({
                "quote": chosen_quote,
                "headline": title or chosen_quote,
                "publisher": pub,
                "url": url,
            })
        return out

    @classmethod
    def run_deep_research(
        cls,
        topic: str,
        niche: str = "",
        workspace: Optional[Path] = None,
        extra_signals: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Executes full 4-Stage Deep Research Pipeline and persists `fact_vault.json`."""
        t0 = time.monotonic()
        retrieval = cls.stage1_multi_source_retrieve(topic, extra_signals=extra_signals)
        fact_vault = cls.stage2_build_fact_vault(topic, niche, retrieval)
        visual_evidence = cls.stage3_extract_visual_evidence(topic, retrieval)

        payload = {
            "topic": topic,
            "niche": niche,
            "sources_count": retrieval.get("sources_count", 0),
            "articles_count": len(retrieval.get("articles") or []),
            "has_wikipedia_timeline": bool((retrieval.get("wikipedia") or {}).get("summary")),
            "youtube_transcripts_count": len(retrieval.get("youtube_transcripts") or []),
            "fact_vault": fact_vault,
            "visual_evidence": visual_evidence,
            "elapsed_sec": round(time.monotonic() - t0, 2),
        }

        if workspace:
            wd = Path(workspace)
            wd.mkdir(parents=True, exist_ok=True)
            (wd / "fact_vault.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        cache_dir = DATA_DIR / "fact_vaults"
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / f"{_slugify(topic)}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return payload
