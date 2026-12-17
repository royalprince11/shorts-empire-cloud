"""
V9.3 Real Editorial Photo Fetcher & Topic-Themed Multi-Style Motionizer (Zero Publisher Logos)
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

UA = "ShortsEmpireV93-Editorial/1.0 (https://github.com/royalprince11/shorts-empire-cloud)"
BAD_URL_WORDS = (
    "logo", "favicon", "avatar", "icon", "sprite", "badge", "banner-ad", "placeholder",
    "default-image", "default_image", "brand", "masthead", "og-default", "social-share",
    "pixel", "tracking", "gravatar", "doubleclick", "1x1", ".svg", ".gif",
    "flag_of_", "coat_of_arms", "commons-logo", "wikimedia-button", "bbc_news_logo", "illustration", "artist_concept", "infographic",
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


def _is_flat_logo_or_graphic(im: Image.Image) -> bool:
    small = im.convert("RGB").resize((64, 64))
    arr = np.asarray(small, dtype=np.uint8)
    if float(arr.astype(np.float32).std()) < 18.0:
        return True
    if float((arr.mean(axis=2) > 240).mean()) > 0.62:
        return True
    q = (arr // 32).astype(np.int32)
    bins = q[:, :, 0] * 64 + q[:, :, 1] * 8 + q[:, :, 2]
    counts = np.bincount(bins.ravel(), minlength=512)
    return (float(np.sort(counts)[-3:].sum()) / float(bins.size)) > 0.72


def _validate_and_save_photo(raw_bytes: bytes, out_jpg: Path, used_hashes: Set[str]) -> bool:
    if not raw_bytes or len(raw_bytes) < 18_000:
        return False
    tmp = out_jpg.with_suffix(".raw_dl")
    try:
        tmp.write_bytes(raw_bytes)
        with Image.open(tmp) as im:
            im = im.convert("RGB")
            w, h = im.size
            if w < 560 or h < 360:
                return False
            aspect = w / float(h)
            if aspect > 2.8 or aspect < 0.35:
                return False
            if _is_flat_logo_or_graphic(im):
                return False
            arr = np.asarray(im.resize((64, 64)), dtype=np.uint8)
            dhash = hashlib.md5(arr.tobytes()).hexdigest()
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


def fetch_nasa_real_photo(query: str, out_jpg: Path, used_urls: Set[str], used_hashes: Set[str]) -> Tuple[Optional[Path], str]:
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
        items = ((r.json().get("collection") or {}).get("items") or [])[:10]
        for it in items:
            for lk in (it.get("links") or []):
                href = str(lk.get("href") or "")
                if href.startswith("http") and _download_image(href, out_jpg, used_urls, used_hashes):
                    return out_jpg, f"nasa_real({clean_q[:22]})"
    except Exception as exc:
        return None, f"nasa_err:{str(exc)[:55]}"
    return None, "nasa_no_match"


def fetch_wikipedia_real_photo(query: str, out_jpg: Path, used_urls: Set[str], used_hashes: Set[str]) -> Tuple[Optional[Path], str]:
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
            u = (pg.get("thumbnail") or {}).get("source") or (pg.get("original") or {}).get("source") or ""
            if u and not any(b in u.lower() for b in BAD_URL_WORDS):
                cands.append((idx, u))
        cands.sort(key=lambda x: x[0])
        for _, u in cands[:5]:
            if _download_image(u, out_jpg, used_urls, used_hashes):
                return out_jpg, f"wikipedia_photo({q_str[:22]})"
    except Exception as exc:
        return None, f"wiki_err:{str(exc)[:55]}"
    return None, "wiki_no_match"


def fetch_wikimedia_real_photo(query: str, out_jpg: Path, used_urls: Set[str], used_hashes: Set[str]) -> Tuple[Optional[Path], str]:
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
                if str(ii.get("mime") or "").lower() not in ("image/jpeg", "image/png", "image/webp"):
                    continue
                w, h = int(ii.get("width") or 0), int(ii.get("height") or 0)
                if w < 600 or h < 380:
                    continue
                u = str(ii.get("thumburl") or ii.get("url") or "")
                if u:
                    cands.append((w * h, u))
            cands.sort(reverse=True)
            for _, u in cands[:5]:
                if _download_image(u, out_jpg, used_urls, used_hashes):
                    return out_jpg, f"wikimedia_real({q_str[:22]})"
        except Exception:
            continue
    return None, "wikimedia_no_match"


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
    for aurl in article_urls[:8]:
        try:
            r = httpx.get(aurl, headers={"User-Agent": UA}, follow_redirects=True, timeout=8)
            if r.status_code != 200:
                continue
            for m in meta_pat.finditer(r.text[:45_000]):
                raw_u = html.unescape((m.group(1) or m.group(2) or "").strip())
                if not raw_u:
                    continue
                img_u = urljoin(str(r.url), raw_u)
                if img_u.startswith("http") and img_u not in seen and not any(b in img_u.lower() for b in BAD_URL_WORDS):
                    seen.add(img_u)
                    found.append(img_u)
        except Exception:
            continue
    cache_pool.extend(found)
    return cache_pool


def fetch_real_editorial_photo(
    beat: Dict,
    topic: str,
    factsheet: Dict,
    out_jpg: Path,
    used_urls: Set[str],
    used_hashes: Set[str],
    og_cache: List[str],
) -> Tuple[Optional[Path], str]:
    _topic_core = " ".join(re.findall(r"[A-Za-z0-9]+", topic)[:5])
    _is_sci_space = any(w in (topic or "").lower() for w in ("space", "nasa", "roman", "hubble", "jwst", "webb", "star", "galaxy", "planet", "cosmos", "supernova", "telescope", "mars", "moon", "rocket", "black hole", "nebula", "orbit"))
    _offtopic_metaphors = ("city", "block", "building", "skyscraper", "street", "stadium", "football", "house", "highway", "tv", "television", "screen", "car", "office", "crowd")
    def _v103_sanitize_topic_queries(raw_q: str) -> str:
        q = (raw_q or "").strip()
        if not q:
            return ""
        ql = q.lower()
        if _is_sci_space and any(m in ql for m in _offtopic_metaphors):
            return _topic_core
        return q

    queries = [
        _v103_sanitize_topic_queries(str(beat.get("must_show") or "")),
        _v103_sanitize_topic_queries(str(beat.get("search_query") or "")),
        _topic_core,
    ]
    blob = f"{topic} {' '.join(queries)}".lower()
    is_space = any(w in blob for w in ("roman", "jwst", "webb", "hubble", "nasa", "spacex", "galaxy", "black hole", "space", "rocket", "saturn", "mars", "moon", "telescope", "planet", "cosmos", "star", "nebula", "orbit", "supernova", "meteor"))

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

    art_urls = extract_urls_from_factsheet(factsheet)
    if art_urls:
        for u in list(fetch_og_images_from_articles(art_urls, og_cache)):
            if u not in used_urls and _download_image(u, out_jpg, used_urls, used_hashes):
                return out_jpg, "news_og_verified_photo"

    return None, "no_editorial_photo"


def motionize_image_to_1080p(
    img_path: Path,
    out_mp4: Path,
    duration_sec: float = 8.0,
    move_idx: int = 0,
    border_hex: str = "0xF59E0B",
) -> Tuple[bool, str]:
    """
    V9.3 Topic-Themed Multi-Style Motionizer (1080x1920 @ 30fps):
    - Alternates between Vox Dark-Glass Framed Landscape (with dynamic topic border!)
      and Full-Bleed Documentary Camera Motion so photos never look repetitive.
    """
    ff = _find_ffmpeg()
    if not ff or not img_path.is_file():
        return False, "missing_ffmpeg_or_img"

    with Image.open(img_path) as im:
        w, h = im.size
    dur = max(7.8, float(duration_sec))
    frames = max(180, int(round(dur * 30)))
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    aspect = w / float(max(1, h))
    bcol = border_hex if border_hex.startswith("0x") else ("0x" + border_hex.lstrip("#"))

    if aspect > 1.25 and (move_idx % 2 == 0 or aspect > 1.55):
        fg_w = 1004
        fg_h = max(560, min(1120, int(round(fg_w * h / float(w))) & ~1))
        z_expr = f"1.0+0.11*(on/{frames})" if (move_idx % 4 < 2) else f"1.11-0.11*(on/{frames})"
        fc = (
            f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop=1080:1920,boxblur=24:4,eq=brightness=-0.26:saturation=0.80[bg];"
            f"[1:v]scale={fg_w*2}:{fg_h*2}:flags=lanczos,"
            f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={fg_w}x{fg_h}:fps=30,"
            f"eq=contrast=1.07:saturation=1.09,pad={fg_w+6}:{fg_h+6}:3:3:color={bcol}[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2-45:shortest=1,vignette=PI/5,format=yuv420p[out]"
        )
        cmd = [
            ff, "-y",
            "-loop", "1", "-framerate", "30", "-t", f"{dur:.2f}", "-i", str(img_path),
            "-i", str(img_path),
            "-filter_complex", fc, "-map", "[out]",
            "-t", f"{dur:.2f}", "-r", "30", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-g", "15", "-keyint_min", "15", "-bf", "0",
            "-video_track_timescale", "30000", "-movflags", "+faststart",
            str(out_mp4),
        ]
        tag = f"v93_vox_framed({bcol})"
    else:
        moves = (
            f"z='1.02+0.11*(on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
            f"z='1.13-0.11*(on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
            f"z='1.12':x='(iw-iw/zoom)*(on/{frames})':y='ih/2-(ih/zoom/2)'",
        )
        vf = (
            f"scale=2160:3840:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop=2160:3840,zoompan={moves[move_idx % 3]}:d={frames}:s=1080x1920:fps=30,"
            f"eq=contrast=1.07:saturation=1.10:brightness=-0.03,vignette=PI/4.6,format=yuv420p"
        )
        cmd = [
            ff, "-y", "-i", str(img_path),
            "-vf", vf, "-t", f"{dur:.2f}", "-r", "30", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-g", "15", "-keyint_min", "15", "-bf", "0",
            "-video_track_timescale", "30000", "-movflags", "+faststart",
            str(out_mp4),
        ]
        tag = "v93_fullbleed_motion"

    r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if r.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 40_000:
        return True, tag
    return False, f"motionize_fail:{(r.stderr or '')[-180:]}"