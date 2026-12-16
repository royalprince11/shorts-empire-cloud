"""
Real News Website Screenshot & Verified Evidence Capturer (V6 — Ad-Trimmed & Source-Locked):
- Layer 1: Isolated Headless Chrome / Edge / Remotion chrome-headless-shell.
- Layer 2: Microlink Cloud Chromium Screenshot API fallback.
- Layer 3: Thum.io instant screenshot fallback.
- Smart Top-Ad & Blank-Header Trimmer: strips empty white/gray ADVERTISEMENT boxes from top of Indian news pages.
- Strict Publisher Source Lock: NEVER shows an unrelated website when narration names a specific publication.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

_PAYWALL_DOMAINS = (
    "bloomberg.com", "wsj.com", "ft.com", "nytimes.com", "economist.com",
    "theinformation.com", "barrons.com", "washingtonpost.com", "businessinsider.com",
)


def find_browser_candidates() -> List[str]:
    found: List[str] = []
    seen = set()

    def _add(p: Optional[str]) -> None:
        if p and Path(p).is_file() and p not in seen:
            seen.add(p)
            found.append(p)

    _add((os.getenv("CHROME_BIN") or os.getenv("CHROMIUM_BIN") or "").strip())
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        _add(shutil.which(name))
    for win_p in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        _add(win_p)

    rem_cache = Path(__file__).resolve().parents[1] / "engines" / "remotion_studio" / "node_modules" / ".remotion"
    if rem_cache.is_dir():
        for pat in ("**/chrome-headless-shell.exe", "**/chrome-headless-shell", "**/chrome.exe", "**/chrome"):
            for cand in rem_cache.glob(pat):
                _add(str(cand))
    return found


def find_browser_bin() -> Optional[str]:
    cands = find_browser_candidates()
    return cands[0] if cands else None


def clean_domain(url: str) -> str:
    try:
        host = urllib.parse.urlparse(str(url or "")).netloc.lower()
        return re.sub(r"^www\.", "", host)
    except Exception:
        return ""


def fetch_favicon(domain: str, out_dir: Path, rel_prefix: str) -> str:
    dom = clean_domain(f"https://{domain}") if "://" not in domain else clean_domain(domain)
    if not dom:
        return ""
    slug = re.sub(r"[^a-z0-9]+", "_", dom).strip("_")[:32]
    out_p = out_dir / f"fav_{slug}.png"
    if out_p.is_file() and out_p.stat().st_size > 150:
        return f"{rel_prefix}/{out_p.name}"
    try:
        with httpx.Client(timeout=6.0, headers=UA, follow_redirects=True) as client:
            r = client.get(f"https://www.google.com/s2/favicons?domain={urllib.parse.quote(dom)}&sz=64")
        if r.status_code == 200 and len(r.content) > 150:
            out_p.write_bytes(r.content)
            return f"{rel_prefix}/{out_p.name}"
    except Exception:
        pass
    return ""


def _url_allowed_for_shot(url: str) -> bool:
    if not str(url or "").startswith("http"):
        return False
    dom = clean_domain(url)
    if not dom or any(dom.endswith(pw) for pw in _PAYWALL_DOMAINS):
        return False
    if url.lower().split("?")[0].endswith((".pdf", ".mp4", ".jpg", ".png", ".webp")):
        return False
    return True


def _trim_top_ad_band(im: Image.Image) -> Image.Image:
    """Detect and crop out blank white/gray top ADVERTISEMENT boxes common on Indian news portals."""
    w, h = im.size
    if h < 480:
        return im
    probe_w = 120
    probe_h = max(60, int(h * (probe_w / float(w))))
    gray = im.convert("L").resize((probe_w, probe_h))
    px = gray.load()

    # Scan top 34% rows: a row is "mostly empty ad/whitespace" if >86% pixels are very bright (>228) and low contrast
    max_scan = int(probe_h * 0.34)
    blank_streak_end = 0
    consecutive_content = 0
    for y in range(max_scan):
        bright = 0
        edges = 0
        for x in range(1, probe_w - 1):
            v = px[x, y]
            if v > 224:
                bright += 1
            if abs(v - px[x - 1, y]) > 22:
                edges += 1
        bright_frac = bright / float(probe_w)
        edge_frac = edges / float(probe_w)
        if bright_frac > 0.85 and edge_frac < 0.08:
            blank_streak_end = y
            consecutive_content = 0
        else:
            consecutive_content += 1
            if consecutive_content >= 10:
                break

    # Crop only if we found a real top blank/ad zone (>= 9% of image height)
    if blank_streak_end >= int(probe_h * 0.09):
        crop_y = int((blank_streak_end / float(probe_h)) * h)
        crop_y = min(crop_y, int(h * 0.32))
        if h - crop_y >= 420:
            return im.crop((0, crop_y, w, h))
    return im


def _validate_screenshot_image(png_path: Path) -> bool:
    if not png_path.is_file() or png_path.stat().st_size < 16000:
        return False
    try:
        with Image.open(png_path) as im:
            im = im.convert("RGB")
            w, h = im.size
            if w < 540 or h < 340:
                return False
            small = im.resize((40, 40))
            px = list(small.getdata())
            white_f = sum(1 for (r, g, b) in px if r > 246 and g > 246 and b > 246) / float(len(px))
            black_f = sum(1 for (r, g, b) in px if r < 14 and g < 14 and b < 14) / float(len(px))
            if white_f > 0.84 or black_f > 0.86:
                return False

            # Strip top empty ADVERTISEMENT band first
            im = _trim_top_ad_band(im)
            w, h = im.size
            # Re-verify top 35% isn't still an empty white box
            top_small = im.crop((0, 0, w, int(h * 0.35))).resize((40, 18))
            tpx = list(top_small.getdata())
            if sum(1 for (r, g, b) in tpx if r > 236 and g > 236 and b > 236) / float(len(tpx)) > 0.86:
                return False

            crop_h = min(h, int(w * 0.78))
            im = im.crop((0, 0, w, crop_h)).resize((1040, int(1040 * crop_h / w)), Image.Resampling.LANCZOS)
            im.save(png_path, "PNG")
            return True
    except Exception:
        return False


def _capture_via_browser(url: str, out_png: Path) -> Tuple[bool, str]:
    cands = find_browser_candidates()
    for browser in cands[:2]:
        bname = Path(browser).name.lower()
        is_shell = "headless-shell" in bname
        flag_sets = ([],) if is_shell else (["--headless=new"], ["--headless"])
        with tempfile.TemporaryDirectory(prefix="shot_prof_") as prof_dir:
            for extra in flag_sets:
                cmd = [
                    browser,
                    *extra,
                    f"--user-data-dir={prof_dir}",
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    "--disable-extensions",
                    "--no-first-run",
                    "--disable-default-apps",
                    "--disable-blink-features=AutomationControlled",
                    "--hide-scrollbars",
                    "--window-size=1240,1080",
                    f"--screenshot={out_png}",
                    url,
                ]
                try:
                    subprocess.run(cmd, capture_output=True, timeout=20)
                    if _validate_screenshot_image(out_png):
                        return True, f"browser:{bname}"
                except Exception:
                    pass
                out_png.unlink(missing_ok=True)
    return False, "browser_failed"


def _capture_via_microlink(url: str, out_png: Path) -> Tuple[bool, str]:
    try:
        api_u = (
            "https://api.microlink.io/?url="
            + urllib.parse.quote(url, safe="")
            + "&screenshot=true&viewport.width=1240&viewport.height=1020"
        )
        with httpx.Client(timeout=20.0, headers=UA, follow_redirects=True) as client:
            r = client.get(api_u)
            if r.status_code == 200:
                shot_u = ((r.json().get("data") or {}).get("screenshot") or {}).get("url") or ""
                if shot_u.startswith("http"):
                    ir = client.get(shot_u)
                    if ir.status_code == 200 and len(ir.content) > 16000:
                        out_png.parent.mkdir(parents=True, exist_ok=True)
                        out_png.write_bytes(ir.content)
                        if _validate_screenshot_image(out_png):
                            return True, "microlink"
        out_png.unlink(missing_ok=True)
    except Exception:
        out_png.unlink(missing_ok=True)
    return False, "microlink_failed"


def _capture_via_thumio(url: str, out_png: Path) -> Tuple[bool, str]:
    try:
        api_u = f"https://image.thum.io/get/width/1240/crop/1020/noanimate/{url}"
        with httpx.Client(timeout=20.0, headers=UA, follow_redirects=True) as client:
            r = client.get(api_u)
        if r.status_code == 200 and "image/" in (r.headers.get("content-type") or "").lower() and len(r.content) > 16000:
            out_png.parent.mkdir(parents=True, exist_ok=True)
            out_png.write_bytes(r.content)
            if _validate_screenshot_image(out_png):
                return True, "thumio"
        out_png.unlink(missing_ok=True)
    except Exception:
        out_png.unlink(missing_ok=True)
    return False, "thumio_failed"


def capture_live_article_screenshot(url: str, out_png: Path) -> Tuple[bool, str]:
    if not _url_allowed_for_shot(url):
        return False, "paywall_or_invalid_url"
    out_png.parent.mkdir(parents=True, exist_ok=True)

    for fn in (_capture_via_browser, _capture_via_microlink, _capture_via_thumio):
        ok, via = fn(url, out_png)
        if ok:
            return True, via
    return False, "all_layers_failed"


def _publisher_matches_article(publisher_hint: str, article: Dict[str, Any]) -> bool:
    hint = re.sub(r"[^a-z0-9]+", "", str(publisher_hint or "").lower())
    if not hint or hint in ("verifiedreport", "newsreport", "industryreport", "report"):
        return True
    apub = re.sub(r"[^a-z0-9]+", "", str(article.get("publisher") or "").lower())
    adom = re.sub(r"[^a-z0-9]+", "", clean_domain(str(article.get("url") or "")))
    return (hint in apub) or (apub and apub in hint) or (hint in adom)


def match_best_article(
    articles: List[Dict[str, Any]],
    publisher_hint: str = "",
    caption_text: str = "",
    card_headline: str = "",
    require_publisher_match: bool = False,
) -> Optional[Dict[str, Any]]:
    if not articles:
        return None
    query_toks = set(re.findall(r"[a-z0-9]{3,}", f"{publisher_hint} {caption_text} {card_headline}".lower()))
    best_a = None
    best_sc = -1
    for a in articles:
        pub_ok = _publisher_matches_article(publisher_hint, a)
        if require_publisher_match and not pub_ok:
            continue
        sc = 12 if pub_ok else 0
        apub = str(a.get("publisher") or "").lower()
        adom = clean_domain(str(a.get("url") or ""))
        atoks = set(re.findall(r"[a-z0-9]{3,}", f"{a.get('title', '')} {a.get('snippet', '')} {apub}".lower()))
        sc += len(query_toks & atoks)
        if not any(adom.endswith(pw) for pw in _PAYWALL_DOMAINS):
            sc += 2
        if sc > best_sc:
            best_sc = sc
            best_a = a
    return best_a


def resolve_evidence_for_beat(
    articles: List[Dict[str, Any]],
    out_dir: Path,
    rel_prefix: str,
    beat_id: int,
    publisher_hint: str = "",
    caption_text: str = "",
    card_headline: str = "",
    allow_live_capture: bool = True,
) -> Dict[str, Any]:
    """Strict source-locked evidence: live screenshot ONLY if domain matches the cited source (or no specific source was named)."""
    # Detect if narration explicitly names a specific news outlet
    specific_pub = bool(
        publisher_hint
        and re.sub(r"[^a-z]+", "", publisher_hint.lower()) not in ("", "verifiedreport", "newsreport", "industryreport", "report")
    )

    art = match_best_article(articles, publisher_hint, caption_text, card_headline, require_publisher_match=specific_pub)
    exact_source_matched = art is not None

    if art is None and not specific_pub:
        art = match_best_article(articles, "", caption_text, card_headline, require_publisher_match=False)

    url = str((art or {}).get("url") or "").strip()
    dom = clean_domain(url)
    pub = str((art or {}).get("publisher") or publisher_hint or (dom.split(".")[0].title() if dom else "Verified Report")).strip()
    pub_date = str((art or {}).get("published") or "").strip()[:16]
    author = str((art or {}).get("author") or "").strip()[:36]
    fav_rel = fetch_favicon(dom, out_dir, rel_prefix) if dom else ""

    shot_rel = ""
    # Only capture live screenshot when URL genuinely belongs to the cited publisher (prevents Moneycontrol vs ai.net mismatch!)
    if allow_live_capture and url and (exact_source_matched or not specific_pub):
        shot_p = out_dir / f"web_shot_{beat_id:02d}.png"
        ok_s, via = capture_live_article_screenshot(url, shot_p)
        if ok_s:
            shot_rel = f"{rel_prefix}/{shot_p.name}"
            print(f"  [LiveWebShot OK beat {beat_id}] Captured ad-trimmed REAL website screenshot via {via} -> {dom}")

    return {
        "evidence_screenshot_url": shot_rel,
        "article_url": url if exact_source_matched else "",
        "article_domain": dom if exact_source_matched else "",
        "article_publisher": pub,
        "article_date": pub_date,
        "article_author": author,
        "favicon_url": fav_rel if exact_source_matched else "",
        "source_locked": exact_source_matched,
    }
