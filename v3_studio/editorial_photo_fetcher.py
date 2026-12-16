"""
V7.2.1 Real Editorial Photo Fetcher & Smooth 2.5D Motionizer (0 Paid APIs, Cloud-CPU Safe)
- Source 1: Verified news article `og:image` / `twitter:image`.
- Source 2: Wikipedia Lead Photo API (curated high-res editorial photography for any real-world topic).
- Source 3: NASA Open Image Library API (real space/science photography, no API key).
- Source 4: Wikimedia Commons progressive search (shortens query automatically if 4 words miss).
"""
import hashlib
import html
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin

import httpx
import numpy as np
from PIL import Image

from .threejs_explainer import _find_ffmpeg

UA = "ShortsEmpireEditorialBot/1.0 (https://github.com/royalprince11/shorts-empire-cloud)"
BAD_URL_WORDS = (
    "logo", "favicon", "avatar", "icon", "sprite", "badge", "banner-ad", "placeholder",
    "default-image", "pixel", "tracking", "gravatar", "doubleclick", "1x1", ".svg", ".gif",
    "flag_of_", "coat_of_arms", "commons-logo", "wikimedia-button",
)


def extract_urls_from_factsheet(factsheet: Dict) -> List[str]:
    urls: List[str] = []
    seen: Set[str] = set()

    def _walk(obj):
        if isinstance(obj, str):
            for m in re.findall(r"https?://[^\s\"'<>)\]]+", obj):
                u = m.rstrip(".,;:")
                if u not in seen:
                    seen.add(u)
                    urls.append(u)
        elif isinstance(obj, dict):
            for v in obj.values():
                _walk(v)
        elif isinstance(obj, list):
            for v in obj:
                _walk(v)

    _walk(factsheet or {})
    return urls[:16]


def _validate_and_save_photo(raw_bytes: bytes, out_jpg: Path, used_hashes: Set[str]) -> bool:
    if not raw_bytes or len(raw_bytes) < 16_000:
        return False
    tmp = out_jpg.with_suffix(".raw_dl")
    try:
        tmp.write_bytes(raw_bytes)
        with Image.open(tmp) as im:
            im = im.convert("RGB")
            w, h = im.size
            if w < 520 or h < 340:
                return False
            aspect = w / float(h)
            if aspect > 3.2 or aspect < 0.35:
                return False
            arr = np.asarray(im.resize((64, 64)), dtype=np.float32)
            if float(arr.std()) < 16.0:
                return False
            if float((arr.mean(axis=2) > 242).mean()) > 0.68:
                return False
            dhash = hashlib.md5(arr.astype(np.uint8).tobytes()).hexdigest()
            if dhash in used_hashes:
                return False
            used_hashes.add(dhash)
            out_jpg.parent.mkdir(parents=True, exist_ok=True)
            im.save(out_jpg, "JPEG", quality=92)
            return True
    except Exception:
        return False
    finally:
        tmp.unlink(missing_ok=True)


def _download_image(url: str, out_jpg: Path, used_urls: Set[str], used_hashes: Set[str]) -> bool:
    if not url or url in used_urls:
        return False
    low = url.lower()
    if any(b in low for b in BAD_URL_WORDS):
        return False
    try:
        r = httpx.get(url, headers={"User-Agent": UA, "Accept": "image/*,*/*;q=0.8"}, follow_redirects=True, timeout=14)
        if r.status_code != 200:
            return False
        ctype = (r.headers.get("content-type") or "").lower()
        if "image" not in ctype and not any(low.endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp")):
            return False
        if _validate_and_save_photo(r.content, out_jpg, used_hashes):
            used_urls.add(url)
            return True
    except Exception:
        return False
    return False


def fetch_og_images_from_articles(article_urls: List[str], cache_pool: List[str]) -> List[str]:
    if cache_pool:
        return cache_pool
    meta_pat = re.compile(
        r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image(?::src)?)["\'][^>]+content=["\']([^"\']+)["\']|'
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image|twitter:image(?::src)?)["\']',
        flags=re.I,
    )
    found: List[str] = []
    seen: Set[str] = set()
    for aurl in article_urls[:10]:
        try:
            r = httpx.get(aurl, headers={"User-Agent": UA}, follow_redirects=True, timeout=9)
            if r.status_code != 200:
                continue
            head = r.text[:45_000]
            for m in meta_pat.finditer(head):
                raw_u = html.unescape((m.group(1) or m.group(2) or "").strip())
                if not raw_u:
                    continue
                img_u = urljoin(str(r.url), raw_u)
                low = img_u.lower()
                if img_u.startswith("http") and img_u not in seen and not any(b in low for b in BAD_URL_WORDS):
                    seen.add(img_u)
                    found.append(img_u)
        except Exception:
            continue
    cache_pool.extend(found)
    return cache_pool


def fetch_wikipedia_real_photo(query: str, out_jpg: Path, used_urls: Set[str], used_hashes: Set[str]) -> Tuple[Optional[Path], str]:
    """Fetch curated high-res lead editorial photos from English Wikipedia articles (0 API key)."""
    clean_q = re.sub(r"[^a-zA-Z0-9\s-]", " ", query or "").strip()
    words = [w for w in clean_q.split() if len(w) > 1][:6]
    if not words:
        return None, "empty_query"
    q_str = " ".join(words)
    try:
        r = httpx.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": q_str,
                "gsrlimit": "6",
                "prop": "pageimages",
                "piprop": "original|thumbnail",
                "pithumbsize": "1400",
                "redirects": "1",
                "format": "json",
            },
            headers={"User-Agent": UA},
            timeout=14,
        )
        if r.status_code != 200:
            return None, f"wiki_http_{r.status_code}"
        pages = ((r.json().get("query") or {}).get("pages") or {}).values()
        cands = []
        for pg in pages:
            idx = int(pg.get("index") or 99)
            thumb = (pg.get("thumbnail") or {}).get("source") or ""
            orig = (pg.get("original") or {}).get("source") or ""
            u = thumb or orig
            if u and not any(b in u.lower() for b in BAD_URL_WORDS):
                cands.append((idx, u))
        cands.sort(key=lambda x: x[0])
        for _, u in cands[:5]:
            if _download_image(u, out_jpg, used_urls, used_hashes):
                return out_jpg, f"wikipedia_photo({q_str[:24]})"
    except Exception as exc:
        return None, f"wiki_err:{str(exc)[:60]}"
    return None, "wiki_no_match"


def fetch_nasa_real_photo(query: str, out_jpg: Path, used_urls: Set[str], used_hashes: Set[str]) -> Tuple[Optional[Path], str]:
    """Fetch real NASA photography for space/science queries (100% free, 0 API key)."""
    clean_q = " ".join(re.findall(r"[A-Za-z0-9]+", query or "")[:4])
    if not clean_q:
        return None, "empty_nasa_q"
    try:
        r = httpx.get(
            "https://images-api.nasa.gov/search",
            params={"q": clean_q, "media_type": "image"},
            headers={"User-Agent": UA},
            timeout=14,
        )
        if r.status_code != 200:
            return None, f"nasa_http_{r.status_code}"
        items = ((r.json().get("collection") or {}).get("items") or [])[:8]
        for it in items:
            for lk in (it.get("links") or []):
                href = str(lk.get("href") or "")
                if href.startswith("http") and _download_image(href, out_jpg, used_urls, used_hashes):
                    return out_jpg, f"nasa_real({clean_q[:22]})"
    except Exception as exc:
        return None, f"nasa_err:{str(exc)[:60]}"
    return None, "nasa_no_match"


def fetch_wikimedia_real_photo(query: str, out_jpg: Path, used_urls: Set[str], used_hashes: Set[str]) -> Tuple[Optional[Path], str]:
    """Progressive Wikimedia Commons bitmap search (tries full query, then top 2 keywords)."""
    clean_q = re.sub(r"[^a-zA-Z0-9\s-]", " ", query or "").strip()
    words = [w for w in clean_q.split() if len(w) > 2]
    if not words:
        return None, "empty_query"
    attempts = [" ".join(words[:4])]
    if len(words) > 2:
        attempts.append(" ".join(words[:2]))

    for q_str in attempts:
        try:
            r = httpx.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrnamespace": "6",
                    "gsrlimit": "10",
                    "gsrsearch": q_str,
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime",
                    "iiurlwidth": "1400",
                    "format": "json",
                },
                headers={"User-Agent": UA},
                timeout=14,
            )
            if r.status_code != 200:
                continue
            pages = ((r.json().get("query") or {}).get("pages") or {}).values()
            cands = []
            for pg in pages:
                title = str(pg.get("title") or "").lower()
                if any(b in title for b in ("diagram", "logo", "flag", "map", "chart", "icon", "signature", "seal", "coat of arms")):
                    continue
                infos = pg.get("imageinfo") or []
                if not infos:
                    continue
                ii = infos[0]
                mime = str(ii.get("mime") or "").lower()
                if mime not in ("image/jpeg", "image/png", "image/webp"):
                    continue
                w = int(ii.get("width") or 0)
                h = int(ii.get("height") or 0)
                if w < 600 or h < 380:
                    continue
                url = str(ii.get("thumburl") or ii.get("url") or "")
                if url:
                    cands.append((w * h, url))
            cands.sort(reverse=True)
            for _, u in cands[:5]:
                if _download_image(u, out_jpg, used_urls, used_hashes):
                    return out_jpg, f"wikimedia_real({q_str[:24]})"
        except Exception:
            continue
    return None, "wikimedia_no_match"


def fetch_real_editorial_photo(
    beat: Dict,
    topic: str,
    factsheet: Dict,
    out_jpg: Path,
    used_urls: Set[str],
    used_hashes: Set[str],
    og_cache: List[str],
) -> Tuple[Optional[Path], str]:
    """Fetch a verified real-world editorial photo: News OG -> NASA (if space) -> Wikipedia -> Wikimedia."""
    art_urls = extract_urls_from_factsheet(factsheet)
    if art_urls:
        og_list = fetch_og_images_from_articles(art_urls, og_cache)
        for u in list(og_list):
            if u in used_urls:
                continue
            if _download_image(u, out_jpg, used_urls, used_hashes):
                return out_jpg, "news_og_real_photo"

    queries = [
        str(beat.get("must_show") or "").strip(),
        str(beat.get("search_query") or "").strip(),
        " ".join(re.findall(r"[A-Za-z0-9]+", topic)[:5]),
    ]
    blob = f"{topic} {' '.join(queries)}".lower()
    is_space = any(w in blob for w in ("jwst", "webb", "nasa", "galaxy", "black hole", "space", "rocket", "saturn", "mars", "moon", "telescope", "planet", "cosmos", "star", "nebula", "orbit"))

    for q in queries:
        if not q:
            continue
        if is_space:
            p, prov = fetch_nasa_real_photo(q, out_jpg, used_urls, used_hashes)
            if p and p.is_file():
                return p, prov
        p, prov = fetch_wikipedia_real_photo(q, out_jpg, used_urls, used_hashes)
        if p and p.is_file():
            return p, prov
        p, prov = fetch_wikimedia_real_photo(q, out_jpg, used_urls, used_hashes)
        if p and p.is_file():
            return p, prov
    return None, "no_editorial_photo"


def motionize_image_to_1080p(
    img_path: Path,
    out_mp4: Path,
    duration_sec: float = 8.0,
    move_idx: int = 0,
) -> Tuple[bool, str]:
    """2x-supersampled FFmpeg Ken-Burns documentary camera motion (1080x1920 @ 30fps, 8.0s)."""
    ff = _find_ffmpeg()
    if not ff or not img_path.is_file():
        return False, "missing_ffmpeg_or_img"

    frames = max(180, int(round(max(7.8, duration_sec) * 30)))
    moves = (
        f"z='1.0+0.13*(on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        f"z='1.13-0.13*(on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        f"z='1.12':x='(iw-iw/zoom)*(on/{frames})':y='ih/2-(ih/zoom/2)'",
        f"z='1.12':x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)'",
    )
    move_names = ("zoom_in", "zoom_out", "pan_right", "pan_left")
    m_i = move_idx % len(moves)

    vf = (
        f"scale=2160:3840:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop=2160:3840,"
        f"zoompan={moves[m_i]}:d={frames}:s=1080x1920:fps=30,"
        f"eq=contrast=1.06:saturation=1.08:brightness=-0.02,"
        f"vignette=PI/4.8,"
        f"format=yuv420p"
    )
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ff, "-y", "-i", str(img_path),
        "-vf", vf, "-t", f"{frames / 30.0:.2f}", "-r", "30", "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-g", "15", "-keyint_min", "15", "-bf", "0",
        "-video_track_timescale", "30000", "-movflags", "+faststart",
        str(out_mp4),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if r.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 40_000:
        return True, f"v72_motion2d({move_names[m_i]})"
    return False, f"motionize_fail:{(r.stderr or '')[-160:]}"