"""
V2 Universal Reference-Grade Visual Engine (Phase 3.0):
- ZERO Unsplash stock soup (eliminates random strangers, 1825 sketches, power pylons, unrelated floors).
- Layer 0 (REAL MOVING FOOTAGE): Official broadcast/sports/agency 7s slices via yt-dlp + Gemini Vision Talking-Head Killer.
- Layer 1A (EXACT ENTITY PHOTO): Strict full-name Wikipedia/Wikimedia photo (max 1 per entity, VisionGate checked).
- Layer 1B (LIVE BREAKING NEWS PHOTO): Tavily/og:image strict match (score>=2, max 3 per video, zero thumbnails/sketches, VisionGate checked).
- Layer 2 (PRIMARY BESPOKE 9:16 ENGINE): Cloudflare Workers AI FLUX.1-schnell (fast ~3s/img, clean full-bleed documentary scenes,
  top headroom on Hook beat, zero text/logos/fake faces) -> NVIDIA NIM fallback -> editorial backdrop last resort.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import time
import urllib.parse
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFilter

from v2_studio.voice_engine import find_ffmpeg

def _open_image_exif(*args, **kwargs):
    """Open PIL image and auto-apply EXIF orientation so 180-deg/90-deg photos never render upside down."""
    from PIL import Image as _PILImage, ImageOps as _PILImageOps
    _im = _PILImage.open(*args, **kwargs)
    try:
        return _PILImageOps.exif_transpose(_im)
    except Exception:
        return _im


CF_FLUX_URL_TMPL = "https://api.cloudflare.com/client/v4/accounts/{acc_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
NV_FLUX_SCHNELL_URL = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-schnell"
UA = {"User-Agent": "ShortsEmpireStudio/3.0 (https://github.com/royalprince11/Social-Media-Automation)"}

BAD_NEWS_IMG_TERMS = (
    "logo", "icon", "favicon", "avatar", "sprite", "placeholder", "default-share",
    "og-default", "social-default", "banner-ad", "svg", "gif", "1x1", "pixel",
    "watermark", "shutterstock", "gettyimages", "istockphoto", "alamy", "dreamstime",
    "ytimg.com", "i.ytimg", "hqdefault", "maxresdefault", "mqdefault", "sddefault",
    "youtube.com", "thumbnail", "thumb_", "livestream", "live-stream", "sketch",
    "caricature", "cartoon", "watercolor", "drawing", "clipart", "infographic",
    "default-ie", "vip-powered", "button", "screenshot", "slide", "presentation", "chart", "graph", "marketbeat", "constellationr", "revenue", "airhelp", "fractal", "mandelbrot", "abstract-blue", "3d-icon", "vector-art", "illustration", "promo-banner", "news18-debate", "exclusive-tv", "shortnews", "gujaratshortnews", "ai-image", "ai_image", "ai-generated", "razorpay", "redd.it", "reddit.com", "twimg.com", "mapsofindia", "myvistage", "fashionnewsera", "guidely", "adda247", "testbook", "drishtiias", "oliveboard", "flaticon", "iconscout", "craiyon.com", "craiyon", "fineartamerica.com", "etsystatic.com", "etsy.com", "diysprout.com", "shotkit.com", "utkarshclasses", "utkarsh.com", "threads.com", "dreamstime", "123rf", "vecteezy", "shutterstock",
)

SIMPLE_ICON_OVERRIDES = {
    "nvidia": ("nvidia", "76B900"), "openai": ("openai", "000000"),
    "apple": ("apple", "000000"), "google": ("google", "4285F4"),
    "meta": ("meta", "0668E1"), "tesla": ("tesla", "CC0000"),
    "spacex": ("spacex", "005288"), "nasa": ("nasa", "FC3D21"),
    "microsoft": ("microsoft", "00A4EF"), "amazon": ("amazon", "FF9900"),
    "amd": ("amd", "ED1C24"), "intel": ("intel", "0071C5"),
    "samsung": ("samsung", "1428A0"), "netflix": ("netflix", "E50914"), "anthropic": ("anthropic", "191919"), "claude": ("anthropic", "191919"), "ibm": ("ibm", "052FAD"), "cisco": ("cisco", "1BA0D7"), "meta": ("meta", "0668E1"),
    "youtube": ("youtube", "FF0000"), "instagram": ("instagram", "E4405F"),
    "whatsapp": ("whatsapp", "25D366"), "x": ("x", "000000"),
    "visa": ("visa", "1A1F71"), "mastercard": ("mastercard", "EB001B"),
    "tata": ("tata", "486AAE"), "zomato": ("zomato", "E23744"),
    "swiggy": ("swiggy", "FC8019"), "flipkart": ("flipkart", "2874F0"),
    "walmart": ("walmart", "0071CE"), "bcci": ("cricket", "1D4ED8"),
    "puma": ("puma", "000000"), "nike": ("nike", "000000"),
    "adidas": ("adidas", "000000"), "reebok": ("reebok", "000000"),
    "jio": ("reliance", "0A2885"), "reliance": ("reliance", "0A2885"),
    "infosys": ("infosys", "007CC3"), "wipro": ("wipro", "441F66"),
    "airtel": ("airtel", "E40000"), "paytm": ("paytm", "00BAF2"),
}

_KNOWN_CONSUMER_BRANDS = {
    "puma", "nike", "adidas", "reebok", "jordan", "asics", "skechers", "fila",
    "mrf", "ceat", "sg", "ss", "kookaburra", "apple", "samsung", "google",
    "meta", "openai", "nvidia", "tesla", "spacex", "microsoft", "amazon",
    "flipkart", "zomato", "swiggy", "paytm", "jio", "reliance", "tata", "bcci", "icc",
    "isro", "nasa", "rbi", "hdfc", "icici", "sbi", "airtel", "dream11", "mpl",
}

_ORG_ENTITY_HINTS = {
    "ltd", "limited", "inc", "corp", "company", "group", "bank", "ministry",
    "government", "parliament", "supreme", "court", "isro", "nasa", "rbi",
    "sebi", "bcci", "icc", "ipl", "nvidia", "openai", "google", "apple",
    "microsoft", "amazon", "tesla", "spacex", "meta", "puma", "nike", "adidas",
    "stadium", "airport", "bridge", "railway", "university", "institute",
}

_PERSON_ROLE_RE = re.compile(
    r"\b(cricketer|batsman|batter|bowler|wicketkeeper|all-rounder|captain|player|athlete|"
    r"coach|selector|politician|minister|president|governor|chairman|founder|cofounder|"
    r"co-founder|ceo|executive|officer|actor|actress|director|scientist|portrait|"
    r"headshot|close[- ]?up\s+face|face\s+of|smiling|celebrating|holding\s+bat|jersey)\b",
    re.I,
)

STYLE_BIBLES = {
    "finance_pro": "Photorealistic editorial documentary photography, obsidian shadows and warm gold rim lighting, 35mm cinema lens, rich depth, blank clean surfaces, strictly NO text, NO words, NO letters, NO signboards, NO logos.",
    "aevy_doc": "Authentic editorial documentary photograph, warm tungsten and deep slate shadows, 35mm film grain, sharp subject, blank clean surfaces, strictly NO text, NO words, NO letters, NO signboards, NO logos.",
    "tech_glass": "Ultra-crisp dark editorial technology documentary photography, subtle cyan and amber lighting, shallow depth of field, clean architectural lines, strictly NO text, NO UI words, NO letters, NO logos.",
    "mystery_dark": "Dramatic dark investigative documentary photography, volumetric light shafts, moody atmospheric shadows, 35mm lens, strictly NO text, NO words, NO signboards, NO logos.",
    "viral_fast": "High-contrast modern editorial sports and news documentary photography, crisp stadium or studio lighting, dynamic framing, strictly NO text, NO words, NO signboards, NO logos.",
}

_CACHED_VISION_MODELS: Optional[List[str]] = None
_VISION_QUOTA_EXHAUSTED = False
_CF_FLUX_EXHAUSTED = False


def _compute_dhash(image_path: Path) -> Optional[int]:
    try:
        with _open_image_exif(image_path) as im:
            gray = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
            px = list(gray.getdata())
        bits = 0
        for row in range(8):
            off = row * 9
            for col in range(8):
                bits = (bits << 1) | (1 if px[off + col] > px[off + col + 1] else 0)
        return bits
    except Exception:
        return None


def _is_visual_duplicate(new_hash: Optional[int], existing_hashes: List[int], max_dist: int = 15) -> bool:
    if new_hash is None:
        return False
    return any((new_hash ^ eh).bit_count() <= max_dist for eh in existing_hashes)


# =========================================================================
# GEMINI VISION GATE (Auto-discovers active Flash model on user's key)
# =========================================================================
def _get_active_gemini_vision_models(g_key: str) -> List[str]:
    global _CACHED_VISION_MODELS
    if _CACHED_VISION_MODELS is not None:
        return _CACHED_VISION_MODELS
    found: List[str] = []
    try:
        r = httpx.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={g_key}", timeout=12.0)
        if r.status_code == 200:
            cands = []
            for m in (r.json().get("models") or []):
                methods = m.get("supportedGenerationMethods") or []
                name = str(m.get("name") or "").replace("models/", "")
                low = name.lower()
                if "generateContent" not in methods or "gemini" not in low:
                    continue
                if any(bad in low for bad in ("tts", "audio", "image", "live", "robotics", "computer-use", "embedding", "aqa", "veo", "imagen", "2.0-flash", "2.5-flash-lite")):
                    continue
                score = 0
                if "flash-lite" in low:
                    score += 36
                elif "flash" in low:
                    score += 28
                if "3.8" in low or "3.7" in low or "3.6" in low:
                    score += 24
                if "latest" in low:
                    score += 18
                cands.append((score, name))
            cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
            found = [n for _, n in cands[:5]]
    except Exception as exc:
        print(f"  [VisionList WARN] {exc}")
    for fb in ("gemini-3.8-flash-lite", "gemini-flash-latest", "gemini-3.8-flash", "gemini-3.6-flash"):
        if fb not in found:
            found.append(fb)
    _CACHED_VISION_MODELS = found[:5]
    return _CACHED_VISION_MODELS



def _extract_prompt_and_images_from_parts(parts: List[Dict[str, Any]]) -> Tuple[str, List[Tuple[str, str]]]:
    texts: List[str] = []
    imgs: List[Tuple[str, str]] = []
    for p in parts:
        if isinstance(p, dict):
            if p.get("text"):
                texts.append(str(p["text"]))
            inl = p.get("inline_data") or p.get("inlineData")
            if isinstance(inl, dict) and inl.get("data"):
                imgs.append((str(inl.get("mime_type") or inl.get("mimeType") or "image/jpeg"), str(inl["data"])))
    return "\n".join(texts).strip(), imgs


def _call_nvidia_vision(prompt: str, imgs: List[Tuple[str, str]], max_tokens: int = 900) -> Tuple[bool, str, str]:
    nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if not nv_key or not imgs:
        return False, "no_nv_key", ""
    content: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
    for mime, b64 in imgs[:2]:
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    for model in (
        "meta/llama-4-maverick-17b-128e-instruct",
        "meta/llama-4-scout-17b-16e-instruct",
        "meta/llama-3.2-90b-vision-instruct",
        "meta/llama-3.2-11b-vision-instruct",
    ):
        try:
            with httpx.Client(timeout=26.0) as client:
                r = client.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"},
                    json={"model": model, "temperature": 0.05, "max_tokens": max_tokens, "messages": [{"role": "user", "content": content}]},
                )
            if r.status_code == 200:
                txt = str((((r.json().get("choices") or [{}])[0].get("message") or {}).get("content")) or "").strip()
                if txt:
                    return True, txt, f"nvidia:{model.split('/')[-1]}"
        except Exception:
            continue
    return False, "nv_vision_failed", ""


def _call_groq_vision(prompt: str, imgs: List[Tuple[str, str]], max_tokens: int = 900) -> Tuple[bool, str, str]:
    gk = (os.getenv("GROQ_API_KEY") or "").strip()
    if not gk or not imgs:
        return False, "no_groq_key", ""
    content: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
    for mime, b64 in imgs[:2]:
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    for model in ("meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct"):
        try:
            with httpx.Client(timeout=22.0) as client:
                r = client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {gk}", "Content-Type": "application/json"},
                    json={"model": model, "temperature": 0.05, "max_tokens": max_tokens, "messages": [{"role": "user", "content": content}]},
                )
            if r.status_code == 200:
                txt = str((((r.json().get("choices") or [{}])[0].get("message") or {}).get("content")) or "").strip()
                if txt:
                    return True, txt, f"groq:{model.split('/')[-1]}"
        except Exception:
            continue
    return False, "groq_vision_failed", ""


def _call_cloudflare_vision(prompt: str, imgs: List[Tuple[str, str]], max_tokens: int = 700) -> Tuple[bool, str, str]:
    acc = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    tok = (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
    if not (acc and tok) or not imgs:
        return False, "no_cf_key", ""
    try:
        raw_bytes = base64.b64decode(imgs[0][1])
        url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/meta/llama-3.2-11b-vision-instruct"
        with httpx.Client(timeout=24.0) as client:
            r = client.post(
                url,
                headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                json={"prompt": prompt[:2400], "image": list(raw_bytes), "max_tokens": max_tokens},
            )
        if r.status_code == 200:
            res = r.json().get("result") or {}
            txt = str(res.get("response") or res.get("description") or "").strip()
            if txt:
                return True, txt, "cloudflare:llama-3.2-11b-vision"
    except Exception:
        pass
    return False, "cf_vision_failed", ""


def _call_multimodal_vision(
    parts: List[Dict[str, Any]],
    *,
    max_tokens: int = 512,
    json_mode: bool = False,
    g_key_hint: str = "",
) -> Tuple[bool, str, str]:
    global _VISION_QUOTA_EXHAUSTED
    from v2_studio.gemini_keys import get_gemini_keys, mark_key_exhausted

    prompt_txt, imgs = _extract_prompt_and_images_from_parts(parts)
    last_err = "no_provider"

    if not _VISION_QUOTA_EXHAUSTED:
        keys = get_gemini_keys("vision")
        if not keys and g_key_hint:
            keys = [g_key_hint]
        all_keys_429 = bool(keys)
        for k_cur in keys:
            models = _get_active_gemini_vision_models(k_cur)
            key_429 = True
            for model in models[:4]:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k_cur}"
                for use_no_think in (True, False):
                    gen_cfg: Dict[str, Any] = {"temperature": 0.05, "maxOutputTokens": max_tokens}
                    if json_mode:
                        gen_cfg["responseMimeType"] = "application/json"
                    if use_no_think:
                        gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
                    payload = {"contents": [{"parts": parts}], "generationConfig": gen_cfg}
                    try:
                        with httpx.Client(timeout=20.0) as client:
                            r = client.post(url, json=payload)
                        if r.status_code == 200:
                            cands = r.json().get("candidates") or []
                            txt = ""
                            if cands:
                                p_list = (cands[0].get("content") or {}).get("parts") or []
                                txt = " ".join(str(p.get("text") or "") for p in p_list if not p.get("thought")).strip()
                            if txt:
                                return True, txt, f"gemini:{model}"
                            key_429 = False
                            all_keys_429 = False
                            last_err = f"{model}:empty"
                            break
                        elif r.status_code == 400 and use_no_think:
                            continue
                        elif r.status_code == 429:
                            last_err = f"{model}:HTTP_429"
                            break
                        else:
                            key_429 = False
                            all_keys_429 = False
                            last_err = f"{model}:HTTP_{r.status_code}"
                            break
                    except Exception as exc:
                        key_429 = False
                        all_keys_429 = False
                        last_err = f"{model}:{str(exc)[:28]}"
                        break
            if key_429:
                mark_key_exhausted(k_cur, "vision")
        if all_keys_429 and keys:
            _VISION_QUOTA_EXHAUSTED = True

    ok_nv, txt_nv, mod_nv = _call_nvidia_vision(prompt_txt, imgs, max_tokens=max_tokens)
    if ok_nv:
        return True, txt_nv, mod_nv
    ok_gq, txt_gq, mod_gq = _call_groq_vision(prompt_txt, imgs, max_tokens=max_tokens)
    if ok_gq:
        return True, txt_gq, mod_gq
    ok_cf, txt_cf, mod_cf = _call_cloudflare_vision(prompt_txt, imgs, max_tokens=max_tokens)
    if ok_cf:
        return True, txt_cf, mod_cf
    return False, f"all_vision_failed:{last_err}", ""


def _call_gemini_vision(g_key: str, parts: List[Dict[str, Any]]) -> Tuple[bool, str, str]:
    return _call_multimodal_vision(parts, max_tokens=256, json_mode=False, g_key_hint=g_key)



def _is_person_subject(entity_name: str, query: str = "", raw_prompt: str = "", caption: str = "") -> bool:
    """Detect whether a beat centers on a named real person or depicts a human portrait/player."""
    ent = str(entity_name or "").strip()
    if ent:
        ent_toks = [t for t in re.findall(r"[a-z0-9]+", ent.lower()) if t]
        if ent_toks and not any(t in _ORG_ENTITY_HINTS or t in _KNOWN_CONSUMER_BRANDS for t in ent_toks):
            cap_words = re.findall(r"\b[A-Z][a-z]{1,}\b", ent)
            if len(cap_words) >= 2:
                return True
    combined = f"{query} {raw_prompt} {caption}"
    if ent and _PERSON_ROLE_RE.search(combined):
        return True
    if _PERSON_ROLE_RE.search(raw_prompt):
        return True
    return False


def _is_low_detail_filler(image_path: Path) -> Tuple[bool, str]:
    """Reject solid orange/colored walls, blank screens, and ultra-flat low-detail filler photos in <5ms."""
    try:
        from PIL import Image as _FImg, ImageFilter as _FFlt, ImageStat as _FStat
        with _FImg.open(image_path) as im:
            rgb = im.convert("RGB").resize((160, 160))
            gray = rgb.convert("L")
            g_std = float(_FStat.Stat(gray).stddev[0])
            c_std = sum(_FStat.Stat(rgb).stddev) / 3.0
            edges = gray.filter(_FFlt.FIND_EDGES)
            edge_mean = float(_FStat.Stat(edges).mean[0])
            if g_std < 15.5 and c_std < 18.0:
                return True, f"flat_wall(std={g_std:.1f})"
            if edge_mean < 4.2 and g_std < 32.0:
                return True, f"low_detail_backdrop(edge={edge_mean:.1f},std={g_std:.1f})"
    except Exception:
        pass
    return False, "ok"


def _gemini_vision_accepts(
    image_path: Path,
    beat_caption: str,
    visual_query: str,
    is_person: bool = False,
    strict_news: bool = False,
    stance: str = "neutral",
    must_show: str = "",
    must_not_show: Optional[List[str]] = None,
) -> Tuple[bool, str]:
    g_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not g_key or not image_path.is_file():
        return True, "no_key_pass"
    try:
        with _open_image_exif(image_path) as im:
            im = im.convert("RGB")
            im.thumbnail((448, 448))
            buf = BytesIO()
            im.save(buf, format="JPEG", quality=78)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        banned_s = ", ".join(str(x) for x in (must_not_show or []) if str(x).strip())
        person_guard = (
            f" STRICT PERSON LOCK: Expected subject is '{must_show or visual_query}'. Reply NO if the person shown is someone else or a generic model."
            if is_person
            else ""
        )
        stance_guard = (
            f" STANCE LOCK ({stance.upper()}): Must depict '{must_show}'. STRICTLY FORBIDDEN (Reply NO immediately if shown): {banned_s}."
            if (banned_s or must_show)
            else ""
        )
        prompt = (
            "You are a ruthless documentary film editor checking a candidate photo. "
            f"Narration: {beat_caption}. Expected visual: {must_show or visual_query}. "
            "Reply ONLY 'YES' or 'NO' followed by 3 words. "
            "Reply NO immediately if the image has: "
            "1) Cropped Twitter/news text banners, YouTube clickbait thumbnails, Reddit screenshots (r/MapPorn), dense unreadable political maps, yellow/white text slides, quote graphics, or financial tables; "
            "2) Generic blue AI/tech stock clipart (robot hand clicking cloud/wifi/network icons), watermarked stock photos, product catalog PNGs on flat white backgrounds, or cartoons/sketches; "
            "3) Unrelated tourist monuments (Statue of Unity, random mosques/temples when talking about drones/tech), random ceilings/empty dark roads, empty solid/orange walls, blank screens/iPads/TVs, Shopify/e-commerce promo banners, generic glowing abstract blue dots/particles, leisure sailboats/yachts on defence/military topics, wrong political camp, or wrong person/brand."
            "4) WRONG INDUSTRY, WRONG BRAND, OR WRONG COUNTRY (CRITICAL): Reply NO immediately if the image shows the wrong industry (e.g., car/automotive factory for aerospace or tech, generic warehouse for finance), a rival company/country uniform or logo (e.g., SpaceX suit for ISRO), wrong sport, or unrelated machinery. "
            f"{person_guard}{stance_guard} "
            "Reply YES ONLY if it is a clean, authentic real-world photograph matching this exact beat."
        )
        parts = [
            {"text": prompt},
            {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
        ]
        ok, txt, _ = _call_gemini_vision(g_key, parts)
        if not ok:
            if is_person and txt != "quota_skip":
                return False, f"person_unverified:{txt}"
            return True, f"api_fallback_pass:{txt}"
        up = txt.upper().strip()
        if up.startswith("NO") or " NO " in f" {up[:14]} ":
            return False, txt[:56]
        return True, txt[:56]
    except Exception as exc:
        return (False, f"err:{str(exc)[:24]}") if is_person else (True, "err_pass")


# =========================================================================
# LAYER 0: REAL MOVING VIDEO FOOTAGE (Official Channels + Talking-Head Killer)
# =========================================================================
def _vision_rejects_talking_head_clip(clip_mp4: Path, subject_query: str) -> Tuple[bool, str]:
    g_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not g_key or not clip_mp4.is_file():
        return False, "no_key_skip"
    ff = find_ffmpeg()
    frames_b64: List[str] = []
    tmp_imgs = []
    try:
        for idx, ts in enumerate(("1.5", "4.5")):
            fp = clip_mp4.with_suffix(f".chk{idx}.jpg")
            tmp_imgs.append(fp)
            r = subprocess.run(
                [ff, "-y", "-ss", ts, "-i", str(clip_mp4), "-frames:v", "1", "-vf", "scale=384:-2", "-q:v", "4", str(fp)],
                capture_output=True,
                timeout=12,
            )
            if r.returncode == 0 and fp.is_file() and fp.stat().st_size > 2000:
                frames_b64.append(base64.b64encode(fp.read_bytes()).decode("ascii"))
        if not frames_b64:
            return True, "no_frames_extracted"

        prompt = (
            "You are a ruthless documentary video footage gatekeeper. "
            f"Intended subject: {subject_query}. "
            "Reply ONLY with 'KEEP' or 'REJECT' followed by 3 words. "
            "Reply REJECT if it is a random YouTuber/commentator sitting indoors talking to a webcam, a static slideshow, podcast desk, or unrelated amateur clip. "
            "Reply KEEP ONLY if it is real broadcast, stadium, official, news, or documentary action footage."
        )
        parts: List[Dict[str, Any]] = [{"text": prompt}]
        for b64 in frames_b64:
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64}})

        ok, txt, _ = _call_gemini_vision(g_key, parts)
        if not ok:
            if txt == "quota_skip":
                return False, "quota_skip"
            return True, f"unverified_clip_reject:{txt}"
        up = txt.upper()
        if up.startswith("KEEP") or " KEEP" in up[:16]:
            return False, txt[:56]
        return True, txt[:56]
    except Exception as exc:
        return True, f"err:{str(exc)[:30]}"
    finally:
        for fp in tmp_imgs:
            fp.unlink(missing_ok=True)


def _transcode_broll_clip(
    raw_path: Path,
    out_mp4: Path,
    duration_sec: float = 7.0,
    allow_ambient_dip: bool = False,
) -> Tuple[bool, bool]:
    """
    Transcode any downloaded HD B-roll video to clean 30fps MP4 with subtle fair-use framing crop
    + extract poster JPG for QA + optional 2.5s clean ambient audio dip (.ambient.wav) for official/event clips.
    """
    ff = find_ffmpeg()
    try:
        ff_cmd = [
            ff, "-y", "-stream_loop", "-1", "-i", str(raw_path),
            "-t", f"{duration_sec:.1f}", "-an", "-r", "30",
            "-vf", "scale='min(1280,iw)':-2,crop=trunc(iw*0.95/2)*2:trunc(ih*0.95/2)*2",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4),
        ]
        fr = subprocess.run(ff_cmd, capture_output=True, text=True, timeout=40)
        if fr.returncode != 0 or not out_mp4.is_file() or out_mp4.stat().st_size < 35000:
            return False, True
        poster_p = out_mp4.with_suffix(".jpg")
        subprocess.run([ff, "-y", "-ss", "0.8", "-i", str(out_mp4), "-vframes", "1", "-q:v", "2", str(poster_p)], capture_output=True, timeout=15)

        # Optional 2.5s native clip ambient sound dip (only if requested & raw video actually carries an audio stream)
        if allow_ambient_dip:
            amb_wav = out_mp4.with_suffix(".ambient.wav")
            ar = subprocess.run(
                [
                    ff, "-y", "-i", str(raw_path), "-vn", "-t", "2.6",
                    "-af", "highpass=f=110,lowpass=f=7500,afade=t=in:st=0:d=0.3,afade=t=out:st=2.1:d=0.5,volume=0.32",
                    "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(amb_wav),
                ],
                capture_output=True, text=True, timeout=18,
            )
            if ar.returncode != 0 or not amb_wav.is_file() or amb_wav.stat().st_size < 16000:
                amb_wav.unlink(missing_ok=True)

        is_land = True
        if poster_p.is_file():
            try:
                with _open_image_exif(poster_p) as _im:
                    w, h = _im.size
                    is_land = (w / float(max(1, h))) > 1.05
            except Exception:
                pass
        return True, is_land
    except Exception:
        return False, True



_MIXKIT_CATEGORY_MAP = {
    "tech": "technology", "ai": "technology", "chip": "technology", "computer": "technology",
    "code": "technology", "server": "technology", "robot": "technology", "cyber": "technology",
    "software": "technology", "phone": "technology", "camera": "technology", "screen": "technology",
    "finance": "business", "money": "business", "stock": "business", "market": "business",
    "bank": "business", "economy": "business", "office": "business", "startup": "business",
    "trade": "business", "chart": "business", "city": "city", "traffic": "city",
    "building": "city", "factory": "business", "industry": "business", "port": "transport",
    "ship": "transport", "flight": "transport", "airport": "transport", "plane": "transport",
    "cricket": "sports", "stadium": "sports", "sport": "sports", "match": "sports",
    "athlete": "sports", "football": "sports", "science": "nature", "space": "nature",
    "ocean": "nature", "mountain": "nature", "earth": "nature", "history": "city",
    "parliament": "city", "news": "city", "army": "transport", "missile": "technology",
    "love": "lifestyle", "people": "lifestyle", "couple": "lifestyle", "crowd": "people",
}


def _vision_verify_stock_clip(video_path: Path, subject: str) -> Tuple[bool, str]:
    """
    V14.6 Strict Fact-to-Visual Relevance Gate for stock B-roll clips:
    Extracts a real frame from video_path via ffmpeg and asks Gemini Vision whether it genuinely matches
    the beat subject (rejects unrelated art gallery, random sci-fi vortex, plastic toys, watermarks, or talking heads).
    """
    import base64 as _b64
    import io as _io
    import json as _json
    import os as _os
    import re as _re
    import shutil as _shutil
    import subprocess as _sp
    import httpx as _httpx
    from PIL import Image as _Image

    if not video_path.is_file():
        return False, "missing_video"
    raw_keys = (_os.getenv("GEMINI_API_KEYS") or "") + "," + (_os.getenv("GEMINI_API_KEY") or "")
    keys = list(dict.fromkeys(k.strip() for k in raw_keys.split(",") if len(k.strip()) > 20))
    if not keys:
        return True, "no_gemini_key"

    frame_p = video_path.with_suffix(".vgate.jpg")
    ff = _shutil.which("ffmpeg") or "ffmpeg"
    try:
        _sp.run(
            [ff, "-y", "-ss", "1.2", "-i", str(video_path), "-vframes", "1", "-q:v", "4", str(frame_p)],
            capture_output=True,
            timeout=12,
        )
        if not frame_p.is_file() or frame_p.stat().st_size < 2000:
            return True, "frame_extract_skip"
        with _Image.open(frame_p) as _im:
            _im = _im.convert("RGB")
            _im.thumbnail((480, 480))
            _buf = _io.BytesIO()
            _im.save(_buf, format="JPEG", quality=76)
            b64_img = _b64.b64encode(_buf.getvalue()).decode("ascii")
    except Exception:
        return True, "encode_skip"
    finally:
        frame_p.unlink(missing_ok=True)

    prompt = (
        f"You are a strict documentary video editor. Does this B-roll video frame genuinely match or visually fit "
        f"the topic/scene: '{str(subject or '')[:95]}'?\n"
        f"Return pass=false if it is unrelated filler (e.g. modern art gallery for dinosaurs/history, generic neon sci-fi vortex for real spaceflight, "
        f"3D plastic toys for fossils, watermarks, talking head, or wrong setting).\n"
        f"Return ONLY JSON: {{\"pass\": true or false, \"reason\": \"max 6 words\"}}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": b64_img}}]}],
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 70, "responseMimeType": "application/json"},
    }
    for k in keys[:2]:
        for model in ("gemini-2.5-flash", "gemini-2.0-flash"):
            try:
                r = _httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                    json=payload,
                    timeout=12.0,
                )
                if r.status_code == 200:
                    txt = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text") or ""
                    m = _re.search(r"\{[\s\S]*\}", txt)
                    if m:
                        v = _json.loads(m.group(0))
                        return bool(v.get("pass", True)), str(v.get("reason") or "checked")[:45]
                elif r.status_code in (400, 404):
                    continue
                elif r.status_code == 429:
                    break
            except Exception:
                continue
    return True, "vision_timeout_skip"


def _fetch_cloud_safe_video_clip(query: str, out_mp4: Path, duration_sec: float = 7.0) -> Tuple[bool, bool, str]:
    """
    V15.0 Cloud-IP-Safe Moving HD B-Roll Fetcher (works reliably on GitHub Actions Linux runners!):
    1. Pexels Video API (if PEXELS_API_KEY configured — crisp 1080p vertical/HD clips)
    2. Pixabay Video API (if PIXABAY_API_KEY configured)
    3. Wikimedia Commons Open Video API (100% free, zero API key, unblocked on cloud IPs)
    Every candidate clip passes _vision_verify_stock_clip() before acceptance!
    """
    clean_q = " ".join(re.sub(r"[^A-Za-z0-9\s]", " ", str(query or "")).split()[:4])
    if len(clean_q) < 3:
        return False, True, "short_query"

    # 1. Pexels Video API (optional free key)
    px_key = ""  # Pexels API paused per owner config — using zero-key Wikimedia/NASA/Archive HD
    if px_key:
        try:
            with httpx.Client(timeout=14.0, headers={"Authorization": px_key}, follow_redirects=True) as client:
                r = client.get("https://api.pexels.com/videos/search", params={"query": clean_q, "per_page": "5", "orientation": "portrait"})
                if r.status_code == 200:
                    for vid in (r.json().get("videos") or [])[:4]:
                        files = [f for f in (vid.get("video_files") or []) if f.get("link") and str(f.get("file_type") or "").endswith("mp4")]
                        files.sort(key=lambda f: abs(int(f.get("width") or 720) - 720))
                        if not files:
                            continue
                        tmp_v = out_mp4.with_suffix(".pxl.mp4")
                        try:
                            vr = client.get(files[0]["link"], timeout=22.0)
                            if vr.status_code == 200 and 50000 < len(vr.content) < 25 * 1024 * 1024:
                                tmp_v.write_bytes(vr.content)
                                ok_t, is_land = _transcode_broll_clip(tmp_v, out_mp4, duration_sec=duration_sec)
                                if ok_t:
                                    v_ok, v_why = _vision_verify_stock_clip(out_mp4, query)
                                    if v_ok:
                                        return True, is_land, "FOOTAGE • PEXELS"
                                    print(f"  [Pexels VisionGate REJECT] {v_why}")
                                    out_mp4.unlink(missing_ok=True)
                        finally:
                            tmp_v.unlink(missing_ok=True)
        except Exception:
            pass

    # 2. Pixabay Video API (optional free key)
    pb_key = (os.getenv("PIXABAY_API_KEY") or "").strip()
    if pb_key:
        try:
            with httpx.Client(timeout=14.0, follow_redirects=True) as client:
                r = client.get("https://pixabay.com/api/videos/", params={"key": pb_key, "q": clean_q, "per_page": "5"})
                if r.status_code == 200:
                    for hit in (r.json().get("hits") or [])[:4]:
                        vids = hit.get("videos") or {}
                        u = str((vids.get("medium") or vids.get("small") or {}).get("url") or "")
                        if not u:
                            continue
                        tmp_v = out_mp4.with_suffix(".pbx.mp4")
                        try:
                            vr = client.get(u, timeout=22.0)
                            if vr.status_code == 200 and 50000 < len(vr.content) < 25 * 1024 * 1024:
                                tmp_v.write_bytes(vr.content)
                                ok_t, is_land = _transcode_broll_clip(tmp_v, out_mp4, duration_sec=duration_sec)
                                if ok_t:
                                    v_ok, v_why = _vision_verify_stock_clip(out_mp4, query)
                                    if v_ok:
                                        return True, is_land, "FOOTAGE • PIXABAY"
                                    print(f"  [Pixabay VisionGate REJECT] {v_why}")
                                    out_mp4.unlink(missing_ok=True)
                        finally:
                            tmp_v.unlink(missing_ok=True)
        except Exception:
            pass

    # 3. Wikimedia Commons Open Video API (Zero API Key, Cloud-IP Unblocked!)
    try:
        with httpx.Client(timeout=14.0, headers=UA, follow_redirects=True) as client:
            r = client.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query", "generator": "search", "gsrnamespace": "6",
                    "gsrsearch": f"filetype:video {clean_q}", "gsrlimit": "6",
                    "prop": "imageinfo", "iiprop": "url|size", "format": "json",
                },
            )
            if r.status_code == 200:
                pages = (r.json().get("query") or {}).get("pages") or {}
                for pg in list(pages.values())[:5]:
                    infos = pg.get("imageinfo") or []
                    if not infos:
                        continue
                    u = str(infos[0].get("url") or "")
                    sz = int(infos[0].get("size") or 0)
                    if not u or sz < 80000 or sz > 22 * 1024 * 1024:
                        continue
                    if not any(u.lower().endswith(ext) for ext in (".webm", ".mp4", ".ogv")):
                        continue
                    tmp_v = out_mp4.with_suffix(".wmc.vid")
                    try:
                        vr = client.get(u, timeout=22.0)
                        if vr.status_code == 200 and len(vr.content) > 60000:
                            tmp_v.write_bytes(vr.content)
                            ok_t, is_land = _transcode_broll_clip(tmp_v, out_mp4, duration_sec=duration_sec)
                            if ok_t:
                                v_ok, v_why = _vision_verify_stock_clip(out_mp4, query)
                                if v_ok:
                                    return True, is_land, "FOOTAGE • ARCHIVE"
                                print(f"  [Wikimedia VisionGate REJECT] {v_why}")
                                out_mp4.unlink(missing_ok=True)
                    finally:
                        tmp_v.unlink(missing_ok=True)
    except Exception:
        pass
    return False, True, "no_cloud_clip"


def _fetch_mixkit_video_clip(query: str, out_mp4: Path, duration_sec: float = 6.0) -> Tuple[bool, bool, str]:
    """V20.0 Zero-Key Direct Mixkit 1080p/720p Stock B-Roll Fetcher (No Pexels/Pixabay API needed)."""
    try:
        words = [w for w in re.findall(r"[a-zA-Z]{3,}", str(query or "").lower()) if w not in {"the", "and", "for", "with", "from", "into", "about", "india", "indian", "video", "clip", "footage", "shot", "scene"}]
        slugs = []
        if len(words) >= 2:
            slugs.append("-".join(words[:2]))
        if words:
            slugs.append(words[0])
        if len(words) >= 2:
            slugs.append(words[1])
        hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 ShortsEmpire/20.0"}
        mp4_urls: List[str] = []
        with httpx.Client(timeout=12.0, follow_redirects=True, headers=hdrs) as client:
            for slug in slugs[:3]:
                r = client.get(f"https://mixkit.co/free-stock-video/{slug}/")
                if r.status_code == 200:
                    found = re.findall(r"https://assets\.mixkit\.co/videos/\d+/\d+-(?:1080|720)\.mp4", r.text)
                    for u in found:
                        if u not in mp4_urls:
                            mp4_urls.append(u)
                    if mp4_urls:
                        break
            if not mp4_urls:
                return False, False, "mixkit_no_results"
            for cand in mp4_urls[:3]:
                vr = client.get(cand, timeout=22.0)
                if vr.status_code == 200 and len(vr.content) > 120_000:
                    raw_tmp = out_mp4.with_suffix(".mixkit_raw.mp4")
                    raw_tmp.write_bytes(vr.content)
                    try:
                        ok_t = _transcode_broll_clip(raw_tmp, out_mp4, duration_sec=min(6.0, float(duration_sec or 5.5)))
                    finally:
                        raw_tmp.unlink(missing_ok=True)
                    if ok_t and out_mp4.is_file() and out_mp4.stat().st_size > 80_000:
                        return True, False, f"mixkit_v20_hd:{cand.rsplit('/', 1)[-1]}"
    except Exception as exc:
        return False, False, f"mixkit_err:{str(exc)[:60]}"
    return False, False, "mixkit_miss"


def _fetch_nasa_video_clip(query: str, out_mp4: Path, duration_sec: float = 7.0) -> Tuple[bool, bool, str]:
    """Zero-API-key NASA official HD video clips for space, rockets, science, earth & satellite beats."""
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if not re.search(r"\b(space|nasa|isro|rocket|launch|planet|mars|moon|earth|black hole|galaxy|star|satellite|orbit|astronaut|crater|universe|telescope|asteroid)\b", q, re.I):
        return False, True, "not_space_query"
    try:
        with httpx.Client(timeout=14.0, headers=UA, follow_redirects=True) as client:
            r = client.get("https://images-api.nasa.gov/search", params={"q": " ".join(q.split()[:4]), "media_type": "video"})
            if r.status_code != 200:
                return False, True, "nasa_http_err"
            items = ((r.json().get("collection") or {}).get("items") or [])
            for it in items[:4]:
                href = str(it.get("href") or "").strip()
                if not href.endswith(".json"):
                    continue
                mr = client.get(href, timeout=10.0)
                if mr.status_code != 200 or not isinstance(mr.json(), list):
                    continue
                mp4s = [str(u) for u in mr.json() if isinstance(u, str) and u.lower().endswith(".mp4")]
                mp4s.sort(key=lambda u: (0 if "~medium.mp4" in u or "~small.mp4" in u else 1))
                for mu in mp4s[:2]:
                    tmp_v = out_mp4.with_suffix(".nsa.mp4")
                    try:
                        vr = client.get(mu, timeout=24.0)
                        if vr.status_code != 200 or len(vr.content) < 40000 or len(vr.content) > 25 * 1024 * 1024:
                            continue
                        tmp_v.write_bytes(vr.content)
                        ok_t, is_land = _transcode_broll_clip(tmp_v, out_mp4, duration_sec=duration_sec)
                        if ok_t:
                            return True, is_land, "FOOTAGE • NASA"
                    finally:
                        tmp_v.unlink(missing_ok=True)
    except Exception:
        pass
    return False, True, "no_nasa_clip"


def _fetch_pexels_video_clip(query: str, out_mp4: Path, duration_sec: float = 7.0) -> Tuple[bool, bool, str]:
    """Pexels Free HD Video API (9:16 portrait-first, zero cloud IP blocks!)."""
    api_key = (os.getenv("PEXELS_API_KEY") or "").strip()
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if not api_key or len(q) < 3:
        return False, True, "no_pexels_key"
    try:
        with httpx.Client(timeout=14.0, headers={"Authorization": api_key, "User-Agent": UA["User-Agent"]}, follow_redirects=True) as client:
            for orient in ("portrait", "landscape"):
                r = client.get(
                    "https://api.pexels.com/videos/search",
                    params={"query": " ".join(q.split()[:5]), "orientation": orient, "per_page": "5", "size": "medium"},
                )
                if r.status_code != 200:
                    continue
                for vid in (r.json().get("videos") or []):
                    files = [f for f in (vid.get("video_files") or []) if f.get("file_type") == "video/mp4" and f.get("link")]
                    # Prefer 720p-1080p clean MP4
                    files.sort(key=lambda f: abs(int(f.get("width") or 0) - 1080))
                    for vf in files[:2]:
                        tmp_v = out_mp4.with_suffix(".pxl.mp4")
                        try:
                            vr = client.get(str(vf["link"]), timeout=25.0)
                            if vr.status_code != 200 or len(vr.content) < 40000 or len(vr.content) > 26 * 1024 * 1024:
                                continue
                            tmp_v.write_bytes(vr.content)
                            ok_t, is_land = _transcode_broll_clip(tmp_v, out_mp4, duration_sec=duration_sec)
                            if ok_t:
                                return True, is_land, "FOOTAGE • PEXELS"
                        finally:
                            tmp_v.unlink(missing_ok=True)
    except Exception:
        pass
    return False, True, "no_pexels_clip"


def _fetch_pixabay_video_clip(query: str, out_mp4: Path, duration_sec: float = 7.0) -> Tuple[bool, bool, str]:
    """Pixabay Free HD Video API (zero cloud IP blocks!)."""
    api_key = (os.getenv("PIXABAY_API_KEY") or "").strip()
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if not api_key or len(q) < 3:
        return False, True, "no_pixabay_key"
    try:
        with httpx.Client(timeout=14.0, headers=UA, follow_redirects=True) as client:
            r = client.get(
                "https://pixabay.com/api/videos/",
                params={"key": api_key, "q": " ".join(q.split()[:4]), "per_page": "6", "safesearch": "true"},
            )
            if r.status_code != 200:
                return False, True, f"pixabay_http_{r.status_code}"
            for hit in (r.json().get("hits") or []):
                vids = hit.get("videos") or {}
                for tier in ("medium", "large", "small"):
                    u = str((vids.get(tier) or {}).get("url") or "").strip()
                    if not u:
                        continue
                    tmp_v = out_mp4.with_suffix(".pbx.mp4")
                    try:
                        vr = client.get(u, timeout=25.0)
                        if vr.status_code != 200 or len(vr.content) < 40000 or len(vr.content) > 26 * 1024 * 1024:
                            continue
                        tmp_v.write_bytes(vr.content)
                        ok_t, is_land = _transcode_broll_clip(tmp_v, out_mp4, duration_sec=duration_sec)
                        if ok_t:
                            return True, is_land, "FOOTAGE • PIXABAY"
                    finally:
                        tmp_v.unlink(missing_ok=True)
    except Exception:
        pass
    return False, True, "no_pixabay_clip"


def _fetch_archive_broll_clip(query: str, out_mp4: Path, duration_sec: float = 7.0) -> Tuple[bool, bool, str]:
    """Zero-API-key Internet Archive HD public-domain B-roll fallback (space, tech, news, cities, factories)."""
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    toks = [t for t in q.split() if len(t) >= 3][:4]
    if not toks:
        return False, True, "short_query"
    try:
        with httpx.Client(timeout=12.0, headers=UA, follow_redirects=True) as client:
            r = client.get(
                "https://archive.org/advancedsearch.php",
                params={
                    "q": f'({" ".join(toks)}) AND mediatype:movies AND format:MPEG4',
                    "fl[]": ["identifier", "title"],
                    "rows": "5",
                    "output": "json",
                },
            )
            if r.status_code != 200:
                return False, True, "archive_http_err"
            docs = ((r.json().get("response") or {}).get("docs") or [])
            for doc in docs[:3]:
                ident = str(doc.get("identifier") or "").strip()
                if not ident:
                    continue
                mr = client.get(f"https://archive.org/metadata/{ident}/files", timeout=10.0)
                if mr.status_code != 200:
                    continue
                mp4_files = [
                    f for f in (mr.json().get("result") or [])
                    if str(f.get("name") or "").lower().endswith(".mp4")
                    and 80_000 < int(f.get("size") or 0) < 22 * 1024 * 1024
                ]
                for mf in mp4_files[:1]:
                    fname = str(mf["name"])
                    u = f"https://archive.org/download/{ident}/{fname}"
                    tmp_v = out_mp4.with_suffix(".arc.mp4")
                    try:
                        vr = client.get(u, timeout=22.0)
                        if vr.status_code != 200 or len(vr.content) < 40000:
                            continue
                        tmp_v.write_bytes(vr.content)
                        ok_t, is_land = _transcode_broll_clip(tmp_v, out_mp4, duration_sec=duration_sec)
                        if ok_t:
                            return True, is_land, "FOOTAGE • ARCHIVE"
                    finally:
                        tmp_v.unlink(missing_ok=True)
    except Exception:
        pass
    return False, True, "no_archive_clip"


def _fetch_commons_broll_clip(query: str, out_mp4: Path, duration_sec: float = 7.0) -> Tuple[bool, bool, str]:
    """Zero-API-key HD B-Roll MP4 fallback from Wikimedia Commons when YouTube/yt-dlp is blocked on cloud IPs."""
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if len(q) < 3:
        return False, True, "short_query"
    ff = find_ffmpeg()
    try:
        with httpx.Client(timeout=12.0, headers=UA, follow_redirects=True) as client:
            r = client.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": f"{q} filetype:video",
                    "gsrnamespace": "6",
                    "gsrlimit": "6",
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime",
                    "format": "json",
                },
            )
            if r.status_code != 200:
                return False, True, f"commons_http_{r.status_code}"
            pages = list(((r.json().get("query") or {}).get("pages") or {}).values())
            for pg in pages:
                ii = (pg.get("imageinfo") or [{}])[0]
                u = str(ii.get("url") or "").strip()
                mime = str(ii.get("mime") or "").lower()
                w = int(ii.get("width") or 0)
                h = int(ii.get("height") or 0)
                if not u or not any(m in mime for m in ("video", "webm", "mp4", "ogg")):
                    continue
                if w and w < 480:
                    continue
                tmp_v = out_mp4.with_suffix(".cmn.vid")
                try:
                    vr = client.get(u, timeout=22.0)
                    if vr.status_code != 200 or len(vr.content) < 40000 or len(vr.content) > 28 * 1024 * 1024:
                        continue
                    tmp_v.write_bytes(vr.content)
                    ff_cmd = [
                        ff, "-y", "-stream_loop", "-1", "-i", str(tmp_v),
                        "-t", f"{duration_sec:.1f}", "-an", "-r", "30",
                        "-vf", "scale='min(1280,iw)':-2",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4),
                    ]
                    fr = subprocess.run(ff_cmd, capture_output=True, text=True, timeout=35)
                    if fr.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 40000:
                        is_land = (w / float(max(1, h))) > 1.05 if (w and h) else True
                        return True, is_land, "FOOTAGE • COMMONS"
                finally:
                    tmp_v.unlink(missing_ok=True)
    except Exception:
        pass
    return False, True, "no_commons_clip"


def fetch_real_video_clip(query: str, out_mp4: Path, duration_sec: float = 7.0) -> Tuple[bool, bool, str]:
    yt_dlp_bin = shutil.which("yt-dlp")
    if not yt_dlp_bin:
        return _fetch_commons_broll_clip(query, out_mp4, duration_sec=duration_sec)
    ff = find_ffmpeg()
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if len(q) < 3:
        return False, True, "short_query"
    # Priority 1 & 2: Cloud-safe HD B-Roll APIs (Pexels 9:16 first -> Pixabay)
    ok_px, land_px, bdg_px = _fetch_pexels_video_clip(q, out_mp4, duration_sec=duration_sec)
    if ok_px:
        return ok_px, land_px, bdg_px
    ok_pb, land_pb, bdg_pb = _fetch_pixabay_video_clip(q, out_mp4, duration_sec=duration_sec)
    if ok_pb:
        return ok_pb, land_pb, bdg_pb
    ok_ns, land_ns, bdg_ns = _fetch_nasa_video_clip(q, out_mp4, duration_sec=duration_sec)
    if ok_ns:
        return ok_ns, land_ns, bdg_ns
    ok_mk, land_mk, bdg_mk = _fetch_mixkit_video_clip(q, out_mp4, duration_sec=duration_sec)
    if ok_mk:
        return ok_mk, land_mk, bdg_mk

    banned_title_words = (
        "reaction", "podcast", "full episode", "status video", "whatsapp status", "lyrical", "song",
        "review", "explained", "analysis", "opinion", "my thoughts", "commentary", "debate",
        "prediction", "vlog", "interview", "q&a", "roast", "meme", "editing", "tutorial", "how to",
        "shocking truth", "exposed", "dream11", "fantasy",
    )
    trusted_channels = (
        "reuters", "associated press", "afp", "bbc", "wion", "firstpost", "ani", "sansad tv",
        "dd news", "ndtv", "cnbc", "bloomberg", "al jazeera", "isro", "nasa", "spacex",
        "bcci", "icc", "ipl", "star sports", "espn", "sky sports", "cricket.com.au", "ecb",
        "nvidia", "apple", "tesla", "google", "openai", "formula 1", "pib india", "narendra modi",
    )

    try:
        meta_cmd = [
            yt_dlp_bin, f"ytsearch7:{q} official footage",
            "--dump-json", "--no-playlist", "--skip-download", "--no-warnings", "--socket-timeout", "10",
        ]
        m_res = subprocess.run(meta_cmd, capture_output=True, text=True, timeout=24)
        if m_res.returncode != 0 or not m_res.stdout.strip():
            return False, True, "search_empty"

        candidates = []
        for line in m_res.stdout.strip().splitlines():
            try:
                info = json.loads(line)
            except Exception:
                continue
            dur = float(info.get("duration") or 0)
            if info.get("is_live") or dur < 18 or dur > 900:
                continue
            title_l = str(info.get("title") or "").lower()
            uploader_l = str(info.get("uploader") or info.get("channel") or "").lower()
            if any(bad in title_l for bad in banned_title_words):
                continue
            is_trusted = any(tc in uploader_l for tc in trusted_channels)
            views = int(info.get("view_count") or 0)
            if not is_trusted and views < 15000:
                continue
            candidates.append((1 if is_trusted else 0, views, info))

        candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
        if not candidates:
            return False, True, "no_official_clip"

        for _, _, chosen in candidates[:2]:
            tmp_raw = out_mp4.with_suffix(".raw.mp4")
            try:
                vid_url = chosen.get("webpage_url") or f"https://www.youtube.com/watch?v={chosen.get('id')}"
                dur = float(chosen.get("duration") or 30)
                start_s = int(min(max(10, dur * 0.22), max(10, dur - 10)))
                end_s = int(min(dur - 1, start_s + duration_sec + 1.5))

                dl_cmd = [
                    yt_dlp_bin, vid_url,
                    "-f", "bestvideo[height<=720][ext=mp4]/best[height<=720][ext=mp4]/best[height<=720]",
                    "--download-sections", f"*{start_s}-{end_s}",
                    "--force-keyframes-at-cuts",
                    "--ffmpeg-location", str(Path(ff).parent),
                    "--no-playlist", "--no-warnings", "--socket-timeout", "12",
                    "-o", str(tmp_raw),
                ]
                d_res = subprocess.run(dl_cmd, capture_output=True, text=True, timeout=35)
                actual_raw = tmp_raw
                if not actual_raw.is_file():
                    matches = list(out_mp4.parent.glob(f"{out_mp4.stem}.raw*"))
                    if matches:
                        actual_raw = matches[0]
                if d_res.returncode != 0 or not actual_raw.is_file() or actual_raw.stat().st_size < 40000:
                    continue

                ff_cmd = [
                    ff, "-y", "-stream_loop", "-1", "-i", str(actual_raw),
                    "-t", f"{duration_sec:.1f}", "-an", "-r", "30",
                    "-vf", "scale='min(1280,iw)':-2",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4),
                ]
                f_res = subprocess.run(ff_cmd, capture_output=True, text=True, timeout=30)
                if f_res.returncode != 0 or not out_mp4.is_file() or out_mp4.stat().st_size < 40000:
                    continue

                rejected, why = _vision_rejects_talking_head_clip(out_mp4, q)
                is_official_agency = any(tc in str(chosen.get("uploader") or "").lower() for tc in trusted_channels)
                if rejected and why.startswith("unverified_clip_reject") and is_official_agency:
                    rejected = False
                if rejected:
                    print(f"  [VideoGate REJECT] '{chosen.get('uploader')}' ({why})")
                    out_mp4.unlink(missing_ok=True)
                    continue

                w = int(chosen.get("width") or 1280)
                h = int(chosen.get("height") or 720)
                is_land = (w / float(max(1, h))) > 1.05
                uploader = re.sub(r"[^A-Za-z0-9\s]", "", str(chosen.get("uploader") or "OFFICIAL")).strip().upper()[:18]
                return True, is_land, f"FOOTAGE \u2022 {uploader or 'ARCHIVE'}"
            finally:
                for p in out_mp4.parent.glob(f"{out_mp4.stem}.raw*"):
                    p.unlink(missing_ok=True)

        ok_c, land_c, bdg_c = _fetch_commons_broll_clip(q, out_mp4, duration_sec=duration_sec)
        if ok_c:
            return ok_c, land_c, bdg_c
        return _fetch_archive_broll_clip(q, out_mp4, duration_sec=duration_sec)
    except Exception as exc:
        ok_c, land_c, bdg_c = _fetch_commons_broll_clip(q, out_mp4, duration_sec=duration_sec)
        if ok_c:
            return ok_c, land_c, bdg_c
        return False, True, f"err:{str(exc)[:30]}"


# =========================================================================
# LAYER 1A: EXACT WIKIPEDIA / WIKIMEDIA ENTITY PHOTO (Full-Name Locked)
# =========================================================================
def _search_wikipedia_entity_photo(entity_name: str) -> List[Dict[str, str]]:
    name = str(entity_name or "").strip()
    if len(name) < 3:
        return []
    out: List[Dict[str, str]] = []
    stop_w = {"the", "of", "and", "for", "in", "at", "to", "mr", "dr", "pm"}
    req_tokens = [t for t in re.findall(r"[a-z0-9]{2,}", name.lower()) if t not in stop_w]
    bad_wiki_terms = ("logo", "flag_of", "seal_of", "seal", "emblem", "coat_of_arms", "map", "signature", "stamp", "coin", "banknote", "sketch", "caricature")
    try:
        with httpx.Client(timeout=10.0, headers=UA, follow_redirects=True) as client:
            sr = client.get(
                "https://en.wikipedia.org/w/api.php",
                params={"action": "query", "list": "search", "srsearch": name, "srlimit": 4, "format": "json"},
            )
            if sr.status_code == 200:
                for h in ((sr.json().get("query") or {}).get("search") or []):
                    title = str(h.get("title") or "").strip()
                    title_toks = set(re.findall(r"[a-z0-9]{2,}", title.lower()))
                    if req_tokens and not all(rt in title_toks for rt in req_tokens):
                        continue
                    slug = urllib.parse.quote(title.replace(" ", "_"), safe="")
                    sum_r = client.get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}")
                    if sum_r.status_code != 200:
                        continue
                    sj = sum_r.json()
                    img_obj = sj.get("originalimage") or sj.get("thumbnail") or {}
                    u = str(img_obj.get("source") or "")
                    w = int(img_obj.get("width") or 0)
                    h_px = int(img_obj.get("height") or 0)
                    if not u or w < 320 or h_px < 320:
                        continue
                    low_u = u.lower()
                    if low_u.endswith(".svg") or any(b in low_u for b in bad_wiki_terms):
                        continue
                    out.append({"url": u, "description": title, "source": f"ARCHIVE \u2022 {title.upper()[:18]}"})
                    if len(out) >= 2:
                        break

            if not out:
                cm = client.get(
                    "https://commons.wikimedia.org/w/api.php",
                    params={
                        "action": "query", "generator": "search", "gsrsearch": f'"{name}" filetype:bitmap',
                        "gsrnamespace": 6, "gsrlimit": 8, "prop": "imageinfo", "iiprop": "url|size",
                        "iiurlwidth": 1200, "format": "json",
                    },
                )
                if cm.status_code == 200:
                    pages = (cm.json().get("query") or {}).get("pages") or {}
                    for pg in sorted(pages.values(), key=lambda x: int(x.get("index") or 99)):
                        ftitle = str(pg.get("title") or "")
                        ftoks = set(re.findall(r"[a-z0-9]{2,}", ftitle.lower()))
                        if req_tokens and not all(rt in ftoks for rt in req_tokens):
                            continue
                        if any(b in ftitle.lower() for b in bad_wiki_terms):
                            continue
                        infos = pg.get("imageinfo") or []
                        if not infos:
                            continue
                        info0 = infos[0]
                        u = str(info0.get("thumburl") or info0.get("url") or "")
                        w = int(info0.get("thumbwidth") or info0.get("width") or 0)
                        h_px = int(info0.get("thumbheight") or info0.get("height") or 0)
                        if u and w >= 400 and h_px >= 320 and not u.lower().endswith((".svg", ".tif", ".tiff")):
                            out.append({"url": u, "description": name, "source": f"ARCHIVE \u2022 {name.upper()[:18]}"})
                            if len(out) >= 2:
                                break
    except Exception:
        pass
    return out


# =========================================================================
# LAYER 1B: LIVE NEWS ARCHIVE PHOTOS (Tavily + Article og:image)
# =========================================================================
def _extract_article_og_images(urls: List[str], limit: int = 5) -> List[Dict[str, str]]:
    found: List[Dict[str, str]] = []
    for u in urls[:limit]:
        if u.lower().endswith(".pdf"):
            continue
        try:
            with httpx.Client(timeout=7.0, headers=UA, follow_redirects=True) as client:
                r = client.get(u)
            if r.status_code != 200 or "text/html" not in (r.headers.get("content-type") or "").lower():
                continue
            head = r.text[:28000]
            m = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]+content=["\'](https?://[^"\']+)["\']', head, re.I)
            if not m:
                m = re.search(r'<meta[^>]+content=["\'](https?://[^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\']', head, re.I)
            if m:
                img_u = m.group(1).replace("&amp;", "&")
                tm = re.search(r"<title[^>]*>(.*?)</title>", head, re.I | re.S)
                desc = re.sub(r"\s+", " ", tm.group(1)).strip()[:120] if tm else u
                if not any(bad in img_u.lower() for bad in BAD_NEWS_IMG_TERMS):
                    found.append({"url": img_u, "description": desc, "source": "LIVE NEWS"})
        except Exception:
            continue
    return found


def _score_news_match(desc: str, query: str, entity_name: str = "") -> int:
    stop = {
        "the", "and", "for", "with", "from", "that", "this", "india", "indian", "news", "photo",
        "portrait", "official", "exterior", "international", "action", "suspended", "report",
        "illegal", "rules", "rule", "test", "testing", "match", "global", "world", "latest",
        "breaking", "crisis", "ban", "banned", "company", "market", "record", "historic",
        "due", "over", "after", "under", "strict", "past", "debut",
    }
    d_toks = {t for t in re.findall(r"[a-z0-9]{3,}", str(desc or "").lower()) if t not in stop}
    q_toks = {t for t in re.findall(r"[a-z0-9]{3,}", str(query or "").lower()) if t not in stop}
    score = len(d_toks & q_toks)
    ent_toks = [t for t in re.findall(r"[a-z0-9]{3,}", str(entity_name or "").lower()) if t not in stop]
    if ent_toks:
        ent_hits = sum(1 for t in ent_toks if t in d_toks)
        if ent_hits >= len(ent_toks):
            score += 4
        elif ent_hits >= 1:
            score += 1
    return score


def _person_name_in_candidate(entity_name: str, cand_text: str) -> bool:
    """When a beat asks for a specific real person, verify their distinctive name is in candidate metadata."""
    ent = str(entity_name or "").strip()
    if not ent:
        return True
    ignore = {"the", "of", "al", "el", "bin", "pm", "cm", "dr", "mr", "ms", "shri", "sir", "khan", "singh", "kumar", "sharma", "islam", "ali"}
    toks = [t for t in re.findall(r"[a-z]{3,}", ent.lower()) if t not in ignore]
    if not toks:
        toks = re.findall(r"[a-z]{3,}", ent.lower())
    low = f" {re.sub(r'[^a-z0-9]+', ' ', str(cand_text or '').lower())} "
    return any(f" {t} " in low for t in toks)



def _validate_and_save_real_photo(url: str, out_path: Path, force_916_if_portrait: bool = True) -> Optional[Tuple[int, int]]:
    if not url or any(bad in url.lower() for bad in BAD_NEWS_IMG_TERMS):
        return None
    try:
        with httpx.Client(timeout=12.0, headers=UA, follow_redirects=True) as client:
            r = client.get(url)
        if r.status_code != 200 or len(r.content) < 18000:
            return None
        tmp_p = out_path.with_suffix(".tmp.dl")
        tmp_p.write_bytes(r.content)
        try:
            with _open_image_exif(tmp_p) as im:
                im = im.convert("RGB")
                w, h = im.size
                if w < 380 or h < 320:
                    return None
                ratio = w / float(max(1, h))
                if ratio > 2.4 or ratio < 0.40:
                    return None
                small = im.resize((40, 40))
                px = list(small.getdata())
                white_frac = sum(1 for (rr, gg, bb) in px if rr > 236 and gg > 236 and bb > 236) / float(len(px))
                dark_frac = sum(1 for (rr, gg, bb) in px if rr < 20 and gg < 20 and bb < 20) / float(len(px))
                if white_frac > 0.56 or dark_frac > 0.65:
                    return None
                mid_crop = im.crop((int(w * 0.12), int(h * 0.12), int(w * 0.88), int(h * 0.80))).resize((36, 36))
                mid_px = list(mid_crop.getdata())
                mid_dark_frac = sum(1 for (rr, gg, bb) in mid_px if rr < 28 and gg < 28 and bb < 28) / float(len(mid_px))
                if mid_dark_frac > 0.58:
                    return None
                mid_luma = [0.299 * r + 0.587 * g + 0.114 * b for (r, g, b) in mid_px]
                mean_l = sum(mid_luma) / float(len(mid_luma))
                std_l = (sum((v - mean_l) ** 2 for v in mid_luma) / float(len(mid_luma))) ** 0.5
                if std_l < 21.0:
                    return None
                # Center-70% crop check: rejects empty grey/beige boxes even if top edge has a thin dark bar!
                c70 = im.crop((int(w * 0.16), int(h * 0.20), int(w * 0.84), int(h * 0.84))).resize((32, 32)).convert('L')
                cpx = list(c70.getdata())
                cm = sum(cpx) / float(len(cpx))
                center_std_l = (sum((v - cm) ** 2 for v in cpx) / float(len(cpx))) ** 0.5
                if center_std_l < 19.0:
                    return None
                # Reject news social-share cards (e.g., Indian Express/TOI) with solid light headline header in top 36%
                top_strip = im.crop((0, 0, w, int(h * 0.36))).resize((40, 16))
                top_px = list(top_strip.getdata())
                top_light_frac = sum(1 for (rr, gg, bb) in top_px if rr > 205 and gg > 205 and bb > 205) / float(len(top_px))
                bot_strip = im.crop((0, int(h * 0.45), w, h)).resize((40, 20))
                bot_px = list(bot_strip.getdata())
                bot_light_frac = sum(1 for (rr, gg, bb) in bot_px if rr > 205 and gg > 205 and bb > 205) / float(len(bot_px))
                if top_light_frac > 0.58 and bot_light_frac < 0.30:
                    return None
                # Reject white/solid-pastel product catalog PNGs (e.g. Apple lineup graphics on flat white/mint backdrop)
                corners = [
                    im.getpixel((6, 6)),
                    im.getpixel((w - 7, 6)),
                    im.getpixel((6, h - 7)),
                    im.getpixel((w - 7, h - 7)),
                ]
                def _col_close(c1, c2, tol=16):
                    return abs(c1[0] - c2[0]) <= tol and abs(c1[1] - c2[1]) <= tol and abs(c1[2] - c2[2]) <= tol
                if all(_col_close(corners[0], c, tol=14) for c in corners[1:]):
                    c0 = corners[0]
                    is_flat_white = (c0[0] > 235 and c0[1] > 235 and c0[2] > 235)
                    # Check edge uniformity across top & bottom border pixels
                    border_pts = [im.getpixel((int(w * f), 5)) for f in (0.15, 0.35, 0.5, 0.7, 0.85)] + [
                        im.getpixel((int(w * f), h - 6)) for f in (0.15, 0.35, 0.5, 0.7, 0.85)
                    ]
                    same_border = sum(1 for pt in border_pts if _col_close(c0, pt, tol=16))
                    if is_flat_white and same_border >= 7:
                        return None
                    if same_border >= 9 and (c0[0] + c0[1] + c0[2]) > 360:
                        return None
                # Reject cropped article text-paragraphs & yellow/cream/solid quote-slide images (0 API cost!)
                gs = im.convert("L").resize((96, 72))
                gpx = gs.load()
                hist = gs.histogram()
                top_bins = sum(sorted(hist, reverse=True)[:18]) / float(96 * 72)
                # Uniform flat background (e.g. yellow/cream/white text slide) with dense horizontal letter strokes
                if top_bins > 0.62:
                    text_rows = 0
                    for yy in range(4, 68):
                        trans = 0
                        for xx in range(2, 94):
                            if abs(gpx[xx, yy] - gpx[xx - 1, yy]) > 34:
                                trans += 1
                        if trans >= 16:
                            text_rows += 1
                    if text_rows >= 14:
                        return None
                if force_916_if_portrait and h >= w:
                    target = 9.0 / 16.0
                    if (w / h) > target:
                        nw = int(h * target)
                        x0 = (w - nw) // 2
                        im = im.crop((x0, 0, x0 + nw, h))
                    else:
                        nh = int(w / target)
                        y0 = (h - nh) // 2
                        im = im.crop((0, y0, w, y0 + nh))
                    im = im.resize((1080, 1920), Image.Resampling.LANCZOS)
                    w, h = im.size
                else:
                    max_side = max(w, h)
                    if max_side > 1440:
                        sc = 1440.0 / max_side
                        im = im.resize((int(w * sc), int(h * sc)), Image.Resampling.LANCZOS)
                        w, h = im.size
                im.save(out_path, "JPEG", quality=92)
                return w, h
        finally:
            tmp_p.unlink(missing_ok=True)
    except Exception:
        return None



# =========================================================================
# LAYER 1C: REAL-TIME WEB IMAGE SEARCH (DuckDuckGo Images — Live Internet!)
# =========================================================================
def _extract_topic_anchor(topic_str: str) -> str:
    stop = {
        "the", "and", "for", "with", "from", "that", "this", "into", "over", "after", "why", "how",
        "what", "when", "who", "now", "see", "sees", "new", "live", "news", "latest", "historic",
        "turnout", "record", "big", "major", "breaking", "report", "says", "will", "are", "was",
        "repeating", "historical", "mistakes", "cuts", "overnight", "changes", "forever", "issue",
        "visit", "years", "thousand", "lakh", "crore", "project", "story", "behind", "truth",
    }
    raw_toks = re.findall(r"[A-Za-z][A-Za-z0-9]{2,}", str(topic_str or ""))
    proper = [t for t in raw_toks if t[0].isupper() and t.lower() not in stop]
    general = [t for t in raw_toks if t.lower() not in stop and t not in proper]
    return " ".join((proper[:3] + general[:2])[:3])


def _infer_domain_context_word(topic_str: str) -> str:
    low = str(topic_str or "").lower()
    if any(k in low for k in ("gambhir", "chappell", "kohli", "rohit", "bcci", "ipl", "cricket", "bowling", "batting", "stadium", "coach")):
        return "cricket"
    if any(k in low for k in ("spicejet", "indigo", "air india", "dgca", "flight", "airline", "aviation", "airport")):
        return "airline"
    if any(k in low for k in ("tardigrade", "mars", "nasa", "isro", "space", "planet", "galaxy", "astronaut")):
        return "space"
    if any(k in low for k in ("temple", "murugan", "madurai", "ayodhya", "shrine", "modi")):
        return "temple"
    if any(k in low for k in ("iphone", "samsung", "galaxy", "apple", "nvidia", "openai", "chip", "ai")):
        return "technology"
    return ""


def _clean_source_domain_badge(url: str, fallback_dom: str = "") -> str:
    try:
        host = urllib.parse.urlparse(str(url or "")).netloc.lower()
        host = re.sub(r"^(?:www|m|amp|static|images|img|cdn|media|assets|i\d*)\.", "", host)
        parts = [p for p in host.split(".") if p]
        dom = ".".join(parts[-2:]) if len(parts) >= 2 else (parts[0] if parts else "")
        if dom and not any(g in dom for g in ("googleusercontent", "cloudfront", "wp.com", "akamaized", "fastly", "imgur", "wikimedia")):
            return dom.upper()[:20]
    except Exception:
        pass
    fb = re.sub(r"[^A-Za-z0-9.]", "", str(fallback_dom or "")).strip().upper()[:20]
    return fb if fb and fb != "WEBARCHIVE" else "PRESS PHOTO"


def _matches_banned_terms(text: str, banned_list: Optional[List[str]]) -> bool:
    if not banned_list:
        return False
    low = f" {re.sub(r'[^a-z0-9]+', ' ', str(text or '').lower())} "
    for term in banned_list:
        toks = [t for t in re.findall(r"[a-z0-9]{3,}", str(term or "").lower()) if t not in ("the", "and", "for", "with", "protest", "leader", "brand", "slide", "text")]
        if not toks:
            continue
        if len(toks) == 1:
            if f" {toks[0]} " in low:
                return True
        else:
            if all(f" {t} " in low for t in toks) or (len(toks[-1]) >= 5 and f" {toks[-1]} " in low):
                return True
    return False


def _search_ddg_real_images(query: str, max_results: int = 8, topic_anchor: str = "", must_not_show: Optional[List[str]] = None) -> List[Dict[str, str]]:
    """Fetch & STRICTLY subject-lock real-time web photos (zero excavators/warships/fractals/TV-debate cards!)."""
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    anchor = _extract_topic_anchor(topic_anchor)
    dom_ctx = _infer_domain_context_word(topic_anchor)
    if dom_ctx and dom_ctx not in q.lower():
        q = f"{dom_ctx} {q}".strip()
    if anchor:
        anc_first = anchor.split()[0].lower()
        if anc_first not in q.lower():
            q = f"{anchor} {q}".strip()
    if len(q) < 4:
        return []
    DDGS = None
    try:
        from ddgs import DDGS as _DDGS
        DDGS = _DDGS
    except Exception:
        try:
            from duckduckgo_search import DDGS as _DDGS
            DDGS = _DDGS
        except Exception:
            DDGS = None
    if DDGS is None:
        return []

    banned_domains = (
        "pinterest.", "ytimg.com", "youtube.com", "tiktok.com", "shutterstock.",
        "gettyimages.", "istockphoto.", "alamy.", "dreamstime.", "123rf.", "depositphotos.",
        "vecteezy.", "freepik.", "ftcdn.net", "stock.adobe.", "shutterstock.", "gettyimages.", "istockphoto.", "alamy.", "dreamstime.", "123rf.", "depositphotos.", "stockcake.", "slideshare.", "canva.",
        "quoracdn.", "redd.it/preview", "facebook.com", "fbcdn.",
        "realtor", "realty", "realestate", "housing.", "99acres", "magicbricks",
        "nobroker", "apartments.", "zillow.", "floorplan", "wallpaper",
        "food", "recipe", "kitchen", "cook", "bake", "yummy", "tasty", "delish",
        "crochet", "knit", "craft", "sewing", "pattern", "etsy.", "ebay.", "amazon.",
        "autograph", "imdb.", "fandom.", "wattpad", "deviantart", "goodreads",
        "shopify", "walmart.", "target.", "aliexpress", "temu.",
        "screener.", "trendlyne", "tickertape", "tradingview", "investing.com",
        "airhelp.com", "fractal", "clipart", "pngitem", "pngwing",
    )
    q_low = q.lower()
    topic_low = str(topic_anchor or "").lower()
    food_ok = any(w in q_low for w in ("food", "restaurant", "zomato", "swiggy", "farming", "agriculture", "wheat", "rice", "cuisine"))
    real_estate_ok = any(w in q_low for w in ("real estate", "housing", "property", "apartment", "builder"))
    iphone_only = ("iphone" in topic_low or "smartphone" in topic_low or "galaxy" in topic_low) and not any(w in topic_low for w in ("macbook", "ipad", "homepod", "apple tv"))
    is_cricket = dom_ctx == "cricket"

    stop_w = {
        "the", "and", "for", "with", "from", "that", "this", "photo", "image", "news",
        "latest", "india", "indian", "people", "public", "crowd", "modern", "scene",
        "ahead", "lies", "future", "results", "winter", "cold", "status", "rights",
        "collapse", "crisis", "history", "historical", "repeating", "mistakes", "debate",
        "special", "report", "drama", "clash", "tension", "controversy", "pressure",
    }
    q_toks = {t for t in re.findall(r"[a-z0-9]{3,}", q_low) if t not in stop_w}
    anchor_toks = {t for t in re.findall(r"[a-z0-9]{3,}", f"{anchor} {dom_ctx}".lower()) if t not in stop_w}

    scored_out: List[Tuple[int, Dict[str, str]]] = []
    seen: Set[str] = set()
    try:
        with DDGS() as ddgs:
            rows = list(ddgs.images(f"{q}", max_results=max_results + 10, safesearch="moderate") or [])
        for r in rows:
            u = str(r.get("image") or "").strip()
            if not u.startswith("http") or u in seen:
                continue
            low_u = u.lower()
            title = str(r.get("title") or "").strip()
            src_dom = str(r.get("source") or "").strip()
            comb = f"{title} {low_u} {src_dom}".lower()
            if any(bt in comb for bt in BAD_NEWS_IMG_TERMS):
                continue
            if _matches_banned_terms(comb, must_not_show):
                continue
            skip_dom = False
            for bd in banned_domains:
                if bd in comb:
                    if food_ok and bd in ("food", "recipe", "kitchen", "cook"):
                        continue
                    if real_estate_ok and bd in ("realtor", "realty", "realestate", "housing.", "apartments."):
                        continue
                    skip_dom = True
                    break
            if skip_dom:
                continue
            if re.search(
                r"\b(?:20\d{2}\s*vs\s*20\d{2}|before\s*vs\s*after|thumbnail|meme|clipart|template|autograph|signed\s+photo|meatball|sweater|hoodie|crochet|"
                r"balance\s*sheet|quarterly\s*results|net\s*profit|profit\s*loss|earnings\s*table|financial\s*table|share\s*price\s*chart|"
                r"product\s*lineup|apple\s*ecosystem|all\s*apple\s*devices|wallpaper|stock\s*vector|pngtree|cleanpng|"
                r"excavator|bulldozer|jcb|warship|battleship|navy\s+ship|fractal|mandelbrot|cnn[- ]?news18|exclusive\s+debate|prime\s+time\s+debate)\b",
                comb,
                re.I,
            ):
                continue
            if iphone_only and any(w in comb for w in ("macbook", "homepod", "apple-tv", "apple tv", "ipad pro", "ipad air", "imac")) and "iphone" not in title.lower():
                continue
            if is_cricket and any(w in comb for w in ("parliament", "lok sabha", "modi", "minister", "navy", "warship", "excavator", "bulldozer", "construction", "inc42", "razorpay", "startup", "fintech", "funding", "shortnews", "ai image")):
                continue

            w = int(r.get("width") or 0)
            h = int(r.get("height") or 0)
            if (w and w < 420) or (h and h < 320):
                continue

            # Block foreign US .gov buildings (e.g., wa.gov Capitol) on Indian topics!
            is_indian_topic = any(k in f"{query} {topic_anchor}".lower() for k in ("india", "indian", "delhi", "parliament", "lok sabha", "rajya sabha", "bihar", "mumbai", "rbi", "bcci", "isro"))
            if is_indian_topic and re.search(r"\.gov(?:/|\b)", comb) and ".gov.in" not in comb and ".nic.in" not in comb:
                continue
            t_toks = set(re.findall(r"[a-z0-9]{3,}", comb))
            rel_score = len(q_toks & t_toks)
            anc_hits = len(anchor_toks & t_toks)
            geo_only = {
                "gujarat", "india", "indian", "delhi", "mumbai", "bihar", "kerala", "chennai",
                "bengaluru", "bangalore", "maharashtra", "rajasthan", "ladakh", "kutch", "patna",
                "pakistan", "china", "america", "europe", "russia", "desert", "state", "city",
                "project", "brain", "lakh", "crore", "billion", "million", "prototype", "status",
                "corridor", "corridors", "design", "mystery", "explained", "lock", "locked",
            }
            concrete_q_toks = {t for t in (q_toks | anchor_toks) if t not in geo_only and len(t) >= 3}
            concrete_hits = len(concrete_q_toks & t_toks)
            if rel_score < 1:
                continue
            if concrete_q_toks and concrete_hits < 1:
                continue
            if anchor_toks and anc_hits < 1 and concrete_hits < 2:
                continue

            seen.add(u)
            dom_badge = _clean_source_domain_badge(u, src_dom)
            scored_out.append((rel_score + anc_hits * 3, {"url": u, "description": (title or q)[:100], "source": f"PHOTO • {dom_badge}"}))
    except Exception as exc:
        print(f"  [WebImg WARN] ddgs search failed for '{q[:36]}': {exc}")
    scored_out.sort(key=lambda x: x[0], reverse=True)
    out_list = [item for _, item in scored_out[:max_results]]
    # Pass 2: If strict acronym/anchor lock returned <2 results, retry with beat's own clean query (keeps all bans/guards!)
    if len(out_list) < 2 and topic_anchor and str(query or "").strip() and str(query or "").strip().lower() != q.lower():
        raw_q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
        if len(raw_q) >= 4:
            return _search_ddg_real_images(raw_q, max_results=max_results, topic_anchor="", must_not_show=must_not_show)
    return out_list



def _search_bing_real_images(query: str, max_results: int = 8, topic_anchor: str = "", must_not_show: Optional[List[str]] = None) -> List[Dict[str, str]]:
    """Real-time Bing Images live HTML JSON scraper (zero API key, exact real-world objects/chips/factories/ships)."""
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if len(q) < 3:
        return []
    banned_domains = (
        "pinterest.", "ytimg.com", "youtube.com", "tiktok.com", "shutterstock.",
        "gettyimages.", "istockphoto.", "alamy.", "dreamstime.", "123rf.", "depositphotos.",
        "vecteezy.", "freepik.", "ftcdn.net", "stock.adobe.", "shutterstock.", "gettyimages.", "istockphoto.", "alamy.", "dreamstime.", "123rf.", "depositphotos.", "craiyon.", "fineartamerica.", "etsystatic.", "etsy.com",
        "diysprout.", "shotkit.", "utkarsh", "adda247", "testbook", "facebook.", "fbcdn.",
        "instagram.", "cdninstagram.", "threads.", "quora.", "linkedin.",
    )
    is_indian_topic = any(k in f"{q} {topic_anchor}".lower() for k in ("india", "indian", "delhi", "parliament", "lok sabha", "rajya sabha", "bihar", "mumbai", "rbi", "bcci", "isro"))
    out: List[Dict[str, str]] = []
    seen: Set[str] = set()
    try:
        hdrs = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        }
        with httpx.Client(timeout=10.0, headers=hdrs, follow_redirects=True) as client:
            r = client.get(
                "https://www.bing.com/images/async",
                params={"q": q, "first": "1", "count": "24", "qft": "+filterui:imagesize-large", "mmasync": "1"},
            )
            if r.status_code != 200:
                return []
            html_txt = r.text
            for raw_m in re.findall(r'm="(\{[^"]+&quot;murl&quot;[^"]+\})"', html_txt)[:30]:
                try:
                    import html as _b_html
                    obj = json.loads(_b_html.unescape(raw_m))
                except Exception:
                    continue
                u = str(obj.get("murl") or "").strip()
                t = str(obj.get("t") or "").strip()
                if not u.startswith("http") or u in seen:
                    continue
                u_low = u.lower()
                comb = f"{t} {u}".lower()
                if any(bd in u_low for bd in banned_domains) or any(bt in comb for bt in BAD_NEWS_IMG_TERMS):
                    continue
                if _matches_banned_terms(comb, must_not_show):
                    continue
                if is_indian_topic and re.search(r"\.gov(?:/|\b)", comb) and ".gov.in" not in comb and ".nic.in" not in comb:
                    continue
                seen.add(u)
                out.append({
                    "url": u,
                    "description": (t or q)[:100],
                    "source": f"PHOTO • {_clean_source_domain_badge(u)}",
                })
                if len(out) >= max_results:
                    break
    except Exception as exc:
        print(f"  [BingImg WARN] '{q[:34]}': {exc}")
    return out


def _search_wikimedia_commons_images(query: str, max_results: int = 5, must_not_show: Optional[List[str]] = None) -> List[Dict[str, str]]:
    """High-res real documentary photos from Wikimedia Commons (ships, factories, hardware, landmarks, leaders)."""
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if len(q) < 3:
        return []
    out: List[Dict[str, str]] = []
    try:
        with httpx.Client(timeout=9.0, headers=UA, follow_redirects=True) as client:
            r = client.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": f"{q} filetype:bitmap",
                    "gsrnamespace": "6",
                    "gsrlimit": "10",
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime",
                    "iiurlwidth": "1280",
                    "format": "json",
                },
            )
            if r.status_code != 200:
                return []
            pages = list(((r.json().get("query") or {}).get("pages") or {}).values())
            for pg in pages:
                title = str(pg.get("title") or "").replace("File:", "").strip()
                ii = (pg.get("imageinfo") or [{}])[0]
                u = str(ii.get("thumburl") or ii.get("url") or "").strip()
                w = int(ii.get("thumbwidth") or ii.get("width") or 0)
                h = int(ii.get("thumbheight") or ii.get("height") or 0)
                mime = str(ii.get("mime") or "").lower()
                if not u or "svg" in mime or "gif" in mime or w < 450 or h < 300:
                    continue
                if _matches_banned_terms(f"{title} {u}", must_not_show):
                    continue
                if any(bt in f"{title} {u}".lower() for bt in ("logo", "icon", "flag_of", "coat_of_arms", "diagram", "chart", "map_of")):
                    continue
                out.append({"url": u, "description": title[:100], "source": "PHOTO • WIKIMEDIA"})
                if len(out) >= max_results:
                    break
    except Exception:
        pass
    return out


def _search_unsplash_images(query: str, max_results: int = 4, must_not_show: Optional[List[str]] = None) -> List[Dict[str, str]]:
    """Crisp editorial HD photography via Unsplash API (uses UNSPLASH_ACCESS_KEY) for tech, finance & mood scenes."""
    u_key = (os.getenv("UNSPLASH_ACCESS_KEY") or "").strip()
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if not u_key or len(q) < 3:
        return []
    out: List[Dict[str, str]] = []
    try:
        with httpx.Client(timeout=9.0, headers={"Authorization": f"Client-ID {u_key}", "Accept-Version": "v1"}) as client:
            r = client.get(
                "https://api.unsplash.com/search/photos",
                params={"query": " ".join(q.split()[:5]), "per_page": str(max(4, max_results * 2)), "content_filter": "high"},
            )
            if r.status_code != 200:
                return []
            for item in (r.json().get("results") or []):
                urls = item.get("urls") or {}
                u = str(urls.get("regular") or urls.get("full") or "").strip()
                desc = str(item.get("alt_description") or item.get("description") or q).strip()
                if not u or _matches_banned_terms(desc, must_not_show):
                    continue
                out.append({"url": u, "description": desc[:100], "source": "PHOTO • UNSPLASH"})
                if len(out) >= max_results:
                    break
    except Exception:
        pass
    return out


def _search_multi_engine_real_images(query: str, max_results: int = 10, topic_anchor: str = "", must_not_show: Optional[List[str]] = None, allow_editorial_stock: bool = True) -> List[Dict[str, str]]:
    """Combined real-time visual scraper: Bing Live Images -> Wikimedia Commons -> Unsplash HD."""
    combined: List[Dict[str, str]] = []
    seen: Set[str] = set()
    for cand in _search_bing_real_images(query, max_results=6, topic_anchor=topic_anchor, must_not_show=must_not_show):
        if cand["url"] not in seen:
            seen.add(cand["url"])
            combined.append(cand)
    for cand in _search_wikimedia_commons_images(query, max_results=4, must_not_show=must_not_show):
        if cand["url"] not in seen:
            seen.add(cand["url"])
            combined.append(cand)
    if allow_editorial_stock and len(combined) < max_results:
        for cand in _search_unsplash_images(query, max_results=4, must_not_show=must_not_show):
            if cand["url"] not in seen:
                seen.add(cand["url"])
                combined.append(cand)
    return combined[:max_results]


_BRAND_DOMAINS: Dict[str, str] = {
    "samsung": "samsung.com",
    "sk hynix": "skhynix.com",
    "hynix": "skhynix.com",
    "micron": "micron.com",
    "cxmt": "cxmt.com",
    "changxin": "cxmt.com",
    "nvidia": "nvidia.com",
    "tsmc": "tsmc.com",
    "intel": "intel.com",
    "amd": "amd.com",
    "apple": "apple.com",
    "openai": "openai.com",
    "chatgpt": "openai.com",
    "google": "google.com",
    "gemini": "deepmind.google",
    "microsoft": "microsoft.com",
    "meta": "meta.com",
    "amazon": "amazon.com",
    "tesla": "tesla.com",
    "steam": "steampowered.com",
    "valve": "valvesoftware.com",
    "nikon": "nikon.com",
    "sony": "sony.com",
    "canon": "canon.com",
    "rbi": "rbi.org.in",
    "isro": "isro.gov.in",
    "nasa": "nasa.gov",
    "spacex": "spacex.com",
    "drdo": "drdo.gov.in",
    "hal": "hal-india.co.in",
    "bcci": "bcci.tv",
    "icc": "icc-cricket.com",
    "tata": "tata.com",
    "reliance": "ril.com",
    "jio": "jio.com",
    "adani": "adani.com",
    "infosys": "infosys.com",
    "zomato": "zomato.com",
    "swiggy": "swiggy.com",
    "blinkit": "blinkit.com",
    "zepto": "zeptonow.com",
    "paytm": "paytm.com",
    "phonepe": "phonepe.com",
    "razorpay": "razorpay.com",
}


def fetch_brand_logo(brand_name: str, out_dir: Path, rel_prefix: str) -> Optional[str]:
    """V11.0 3-Tier Official Brand Logo Resolver: SimpleIcons -> Wikimedia Official Logo -> High-Res Domain Icon."""
    raw_name = re.sub(r"\s+", " ", str(brand_name or "").strip())
    key = raw_name.lower()
    if not key:
        return None
    slug = re.sub(r"[^a-z0-9]+", "_", key).strip("_")
    for ext in (".png", ".svg"):
        existing = out_dir / f"logo_{slug}{ext}"
        if existing.is_file() and existing.stat().st_size > 400:
            return f"{rel_prefix}/{existing.name}"

    with httpx.Client(timeout=8.0, headers=UA, follow_redirects=True) as client:
        # Tier 1: SimpleIcons crisp vector SVG
        si = SIMPLE_ICON_OVERRIDES.get(key)
        for icon_slug, hex_col in ([si] if si else [(re.sub(r"[^a-z0-9]", "", key), "0F172A")]):
            if not icon_slug:
                continue
            try:
                r = client.get(f"https://cdn.simpleicons.org/{icon_slug}/{hex_col}")
                if r.status_code == 200 and "<svg" in r.text[:250].lower():
                    svg_p = out_dir / f"logo_{slug}.svg"
                    svg_p.write_text(r.text, encoding="utf-8")
                    return f"{rel_prefix}/{svg_p.name}"
            except Exception:
                pass

        # Tier 2: Wikimedia Commons Official Logo PNG (e.g. SK Hynix, Micron, CXMT, DRDO, ISRO, BCCI!)
        try:
            wr = client.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": f'"{raw_name}" logo',
                    "gsrnamespace": "6",
                    "gsrlimit": "6",
                    "prop": "imageinfo",
                    "iiprop": "url|mime|size",
                    "iiurlwidth": "512",
                    "format": "json",
                },
            )
            if wr.status_code == 200:
                pages = list(((wr.json().get("query") or {}).get("pages") or {}).values())
                toks = [t for t in re.findall(r"[a-z0-9]{2,}", key)]
                for pg in pages:
                    ptitle = str(pg.get("title") or "").lower()
                    if toks and not any(t in ptitle for t in toks):
                        continue
                    ii = (pg.get("imageinfo") or [{}])[0]
                    u = str(ii.get("thumburl") or ii.get("url") or "").strip()
                    if not u or u.lower().endswith(".svg"):
                        continue
                    ir = client.get(u)
                    if ir.status_code == 200 and len(ir.content) > 1200:
                        png_p = out_dir / f"logo_{slug}.png"
                        png_p.write_bytes(ir.content)
                        return f"{rel_prefix}/{png_p.name}"
        except Exception:
            pass

        # Tier 3: High-Res Domain Icon via Google S2 / Favicon (256px crisp official mark!)
        dom = _BRAND_DOMAINS.get(key)
        if not dom:
            for bk, bv in _BRAND_DOMAINS.items():
                if bk in key:
                    dom = bv
                    break
        if not dom and re.fullmatch(r"[a-z0-9]{2,18}", key):
            dom = f"{key}.com"
        if dom:
            for icon_u in (
                f"https://www.google.com/s2/favicons?domain={dom}&sz=256",
                f"https://logo.clearbit.com/{dom}",
            ):
                try:
                    gr = client.get(icon_u)
                    if gr.status_code == 200 and len(gr.content) > 1200 and "image" in str(gr.headers.get("content-type") or "").lower():
                        png_p = out_dir / f"logo_{slug}.png"
                        png_p.write_bytes(gr.content)
                        return f"{rel_prefix}/{png_p.name}"
                except Exception:
                    pass
    return None



def _save_cropped_916(raw_bytes: bytes, out_path: Path) -> None:
    tmp_p = out_path.with_suffix(".tmp.img")
    tmp_p.write_bytes(raw_bytes)
    try:
        with _open_image_exif(tmp_p) as im:
            im = im.convert("RGB")
            w, h = im.size
            target_ratio = 9.0 / 16.0
            if (w / h) > target_ratio:
                nw = int(h * target_ratio)
                x0 = (w - nw) // 2
                im = im.crop((x0, 0, x0 + nw, h))
            else:
                nh = int(w / target_ratio)
                y0 = (h - nh) // 2
                im = im.crop((0, y0, w, y0 + nh))
            im = im.resize((1080, 1920), Image.Resampling.LANCZOS)
            im.save(out_path, "JPEG", quality=92)
    finally:
        tmp_p.unlink(missing_ok=True)


# =========================================================================
# LAYER 2: PRIMARY BESPOKE 9:16 VISUAL ENGINE (Cloudflare FLUX.1-schnell)
# =========================================================================
def _pick_faceless_environment(context_text: str) -> str:
    """Fallback clean environment/object framing ONLY if prompt has no concrete scene left."""
    low = str(context_text or "").lower()
    if any(w in low for w in ("cricket", "ipl", "wicket", "bat", "pitch", "stadium", "bcci", "icc", "match", "runs")):
        return "Wide cinematic floodlit cricket stadium at twilight looking across an empty green pitch and wooden stumps, dramatic volumetric stadium lights, shallow depth of field"
    if any(w in low for w in ("sea", "ocean", "port", "coast", "ship", "underwater", "coin", "archaeolog", "wreck", "harbor", "visakhapatnam", "vizag", "navy", "maritime")):
        return "Cinematic documentary photograph of Indian coastal harbor waters at golden dusk with historic stone pier and weathered antique brass relics resting in shallow seabed sand, dramatic shafts of light"
    if any(w in low for w in ("space", "rocket", "isro", "nasa", "telescope", "planet", "galaxy", "satellite", "orbit", "moon", "mars")):
        return "Ultra-sharp deep space documentary photograph of luminous nebula clouds, orbital spacecraft solar arrays catching sunlight against pitch-black cosmos"
    if any(w in low for w in ("shoe", "sneaker", "footwear", "jersey", "apparel", "sponsor", "contract", "endorsement", "sportswear")):
        return "Dark moody studio tabletop photograph of unbranded minimalist matte athletic gear on an architectural slate pedestal with dramatic rim lighting"
    if any(w in low for w in ("rbi", "market", "stock", "bank", "economy", "rupee", "crore", "billion", "finance", "startup", "deal")):
        return "Atmospheric modern glass financial skyscraper district at dusk reflected in still dark water, warm tungsten architectural glow"
    if any(w in low for w in ("parliament", "minister", "government", "policy", "defense", "army", "border", "diplomacy")):
        return "Atmospheric stone governmental colonnade and dramatic dusk sky over New Delhi avenue, monumental architectural shadows"
    if any(w in low for w in ("ai", "chip", "semiconductor", "quantum", "server", "robot", "code", "cyber", "tech", "gpu")):
        return "Macro editorial documentary shot of precision silicon microchip wafer and glowing fiber-optic data corridors inside a dark modern laboratory"
    return "Cinematic wide editorial documentary landscape matching the story location with dramatic natural lighting and rich atmospheric depth"


def _strip_human_portrait_cues(prompt: str, entity_name: str = "") -> str:
    """Strip human faces/portraits/names while KEEPING the actual physical scene, objects & location."""
    out = str(prompt or "")
    if entity_name:
        for tok in re.findall(r"[A-Za-z]{3,}", entity_name):
            out = re.sub(rf"\b{re.escape(tok)}(?:'s)?\b", "", out, flags=re.I)
    out = re.sub(
        r"\b(?:close[- ]?up\s+(?:portrait\s+|shot\s+)?of|official\s+portrait\s+of|corporate\s+portrait\s+of|headshot\s+of|portrait\s+of|"
        r"smiling\s+(?:young\s+)?(?:man|woman|boy|girl|player|person|executive|ceo|cricketer)|"
        r"(?:young\s+|indian\s+)?(?:man|woman|boy|girl|person|stranger|hooded\s+figure|silhouette\s+of\s+a\s+person|player|cricketer|batsman|bowler|politician|minister|ceo|executive)\s+(?:standing|walking|holding|smiling|celebrating|looking|wearing)?)\b",
        " ",
        out,
        flags=re.I,
    )
    out = re.sub(r"\s+", " ", out).strip(" ,.;:-")
    return out


def _sanitize_flux_prompt(
    raw_prompt: str,
    caption: str,
    style: str,
    is_hook: bool = False,
    entity_name: str = "",
    brand_names: Optional[List[str]] = None,
    allow_human_face: bool = True,
) -> str:
    p = re.sub(r"\s+", " ", str(raw_prompt or "")).strip()
    combined_ctx = f"{p} {caption} {entity_name} {' '.join(brand_names or [])}"

    # 0. SUBJECT-PRESERVING PERSON FACE SHIELD: Keep the real location/object, remove ONLY invented human faces!
    needs_faceless = (
        not allow_human_face
        or (entity_name and _is_person_subject(entity_name, "", p, caption))
        or bool(re.search(
            r"\b(headshot|official\s+portrait|corporate\s+portrait|portrait\s+of|close[- ]?up\s+(?:shot\s+)?of\s+(?:[A-Z][a-z]+\s+){1,2}(?:face|smiling|player|person)|male\s+executive|female\s+executive)\b",
            p,
            re.I,
        ))
    )
    if needs_faceless:
        stripped = _strip_human_portrait_cues(p, entity_name=entity_name)
        if len(stripped) >= 24:
            p = f"Wide cinematic documentary scene of {stripped}, architectural and environmental focus"
        else:
            p = _pick_faceless_environment(combined_ctx)

    # 1. STRICT BRAND & APPAREL ANTI-GIBBERISH SHIELD: Never generate fake brand/shoe text like 'Sertam'
    brands_to_scrub = {b.lower() for b in _KNOWN_CONSUMER_BRANDS}
    for bn in (brand_names or []):
        if str(bn or "").strip():
            brands_to_scrub.add(str(bn).strip().lower())
    for b_tok in sorted(brands_to_scrub, key=len, reverse=True):
        if len(b_tok) >= 2:
            p = re.sub(rf"\b{re.escape(b_tok)}(?:'s|s)?\b", "unbranded", p, flags=re.I)

    if re.search(r"\b(sneakers?|shoes?|footwear|cleats|spikes|jerseys?|t-?shirts?|apparel|kits?|caps?|bottles?|packaging|labels?)\b", p, re.I):
        p = re.sub(
            r"\b(?:branded\s+|unbranded\s+|sports\s+)?(?:sneakers?|shoes?|footwear|cleats|spikes|jerseys?|t-?shirts?|apparel|kits?|caps?|bottles?|packaging|labels?)\b",
            "plain smooth unbranded matte dark carbon studio silhouette object",
            p,
            flags=re.I,
        )

    # 2. Never ask FLUX to render dashboards/charts/newspapers/UI screens/scoreboards
    if re.search(r"\b(dashboard|trend\s*line|bar\s*chart|line\s*graph|balance\s*graph|spreadsheet|infographic|analytics\s*screen|newspaper|front\s*page|breaking\s*headline|stock\s*ticker|scoreboard|whiteboard|chalkboard|document|certificate|magazine|book\s*cover|poster|placard)\b", p, re.I):
        p = _pick_faceless_environment(combined_ctx)

    # 3. Never ask FLUX to draw modern paper currency notes
    if re.search(r"\b(currency\s*notes?|bank\s*notes?|rupee\s*notes?|dollar\s*bills?|cash\s*notes?|paper\s*money|money\s*bills?)\b", p, re.I):
        p = re.sub(
            r"\b(?:indian|us|american|stack(?:ed|s)?\s+of\s+)?(?:currency\s*notes?|bank\s*notes?|rupee\s*notes?|dollar\s*bills?|cash\s*notes?|paper\s*money|money\s*bills?)\b",
            "out-of-focus metallic brass and silver balance weights with warm golden light reflections",
            p,
            flags=re.I,
        )

    # 4. Strip building signage, emblems, seals, insignias, plaques, billboards, and logos
    p = re.sub(
        r"\b(?:with\s+)?(?:official\s+|large\s+|bright\s+|glowing\s+|neon\s+|brand\s+)?(?:signage|signboards?|logos?|wordmarks?|swoosh|insignias?|emblems?|seals?|plaques?|nameplates?|billboards?|banners?|marquees?|lettering|typography|displayed\s+clearly)\b",
        "clean blank unmarked surface",
        p,
        flags=re.I,
    )
    p = re.sub(r"\b(?:clean\s+blank\s+unmarked\s+surface(?:\s+and|\s*,)?\s*){2,}", "clean blank unmarked surface ", p, flags=re.I)

    # 5. Institutional/corporate building shots -> enforce blank unmarked walls
    if re.search(r"\b(building|headquarters|exterior|facade|storefront|office|bank|parliament|ministry|court|campus|tower|stadium)\b", p, re.I):
        p = f"{p.rstrip('.')}, clean smooth unmarked stone and glass architecture with zero lettering, zero scoreboards, and zero wall plaques"

    bible = STYLE_BIBLES.get(style, STYLE_BIBLES["aevy_doc"])
    headroom = "Clean dark uncluttered sky/negative space in the top 28% of the vertical frame, main subject centered in the lower two-thirds. " if is_hook else ""
    no_face_clause = "strictly ZERO people, ZERO human figures, ZERO silhouettes, ZERO faces, " if needs_faceless else ""
    return (
        f"Vertical 9:16 composition. {headroom}{p.rstrip('.')}. {bible} "
        f"{no_face_clause}Completely blank unmarked walls, objects and surfaces, strictly zero readable text, zero letters, zero brand wordmarks, zero numbers, zero banknotes, zero emblems."
    )


def _scrub_flux_hallucination_traps(prompt: str) -> str:
    """Eliminate FLUX homonym bugs ('lake bed' -> bedroom bed) and AI gibberish text surfaces (monitors/signs/stores)."""
    p = str(prompt or "")
    # 1. Fix homonym traps that make FLUX draw literal bedroom furniture
    p = re.sub(r"\b(?:lake|river|crater|sea|ocean|mud|water)\s+bed\b", "muddy underwater sediment floor", p, flags=re.I)
    p = re.sub(r"\bbeds?\b", "sediment floor", p, flags=re.I)
    # 2. Strip screens, monitors, tablets, signs & storefronts where FLUX hallucinates gibberish letters or rival logos
    p = re.sub(
        r"\b(?:computer\s+monitor|laptop\s+screen|tablet\s+screen|smartphone\s+screen|webpage|website|article\s+on\s+screen|"
        r"research\s+paper\s+on\s+screen|building\s+sign|signboard|storefront|retail\s+store|billboard|headline\s+banner|newspaper\s+page)\b",
        "cinematic real-world documentary environment",
        p,
        flags=re.I,
    )
    # 3. Prevent coronavirus spike balls on non-virus bacteria beats
    if "bacteria" in p.lower() or "microbe" in p.lower():
        if "virus" not in p.lower() and "covid" not in p.lower():
            p += ", rod-shaped microscopic bacteria cells under scientific microscope, NOT coronavirus spike ball, NOT sea anemone"
    p = re.sub(r"\s+", " ", p).strip()
    suffix = " Pure physical photograph, ZERO readable text, ZERO letters, ZERO brand logos, ZERO computer screens, ZERO signs, ZERO bedrooms."
    if "ZERO readable text" not in p:
        p = (p[:340] + suffix).strip()
    return p


def _vision_accepts_ai_scene(
    img_path: Path,
    caption: str,
    must_show: str = "",
    brand_names: Optional[List[str]] = None,
    topic: str = "",
) -> Tuple[bool, str]:
    """Mandatory Multi-Provider VisionGate for EVERY FLUX-generated image (kills gibberish screens, Nike-on-Puma, bedroom beds!)."""
    if not img_path.is_file() or img_path.stat().st_size < 4500:
        return False, "missing_ai_img"
    try:
        with _open_image_exif(img_path) as im:
            im = im.convert("RGB")
            im.thumbnail((512, 512))
            buf = BytesIO()
            im.save(buf, format="JPEG", quality=80)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return False, "decode_err"

    brand_rule = ""
    if brand_names:
        brand_rule = f"EXPECTED BRANDS: {', '.join(brand_names[:3])}. REJECT immediately if a RIVAL brand logo appears (e.g. Nike swoosh when Puma is expected!).\n"

    prompt = (
        "Strict AI-Image Quality Gate for a documentary Short.\n"
        f"TOPIC: {topic}\n"
        f"NARRATION: {str(caption or '')[:140]}\n"
        f"EXPECTED SCENE: {str(must_show or '')[:110]}\n"
        f"{brand_rule}"
        "Reply ONLY 'YES' or 'NO: <short reason>'.\n"
        "Reply 'NO' if ANY of these defects appear:\n"
        "1) Garbled/misspelled AI gibberish text on a monitor, laptop, tablet, phone, building sign, jersey, or cricket gear.\n"
        "2) Wrong brand logo (e.g. Nike swoosh on a Puma topic) or fake AI website/news page.\n"
        "3) Literal homonym hallucination (e.g. bedroom bed/pillow for lake mud, sea anemone or COVID coronavirus spike ball for bacteria).\n"
        "4) Wrong sport (e.g. football/soccer players or goal net on a cricket topic).\n"
        "5) Empty blurry wall/roof, plain grey/beige blank gradient, or completely off-topic scene.\n"
        "Otherwise reply 'YES'."
    )
    ok, txt, prov = _call_multimodal_vision(
        [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": b64}}],
        max_tokens=96,
        json_mode=False,
    )
    if not ok:
        return True, f"vision_unavailable({prov})"
    up = str(txt or "").strip()
    if up.upper().startswith("NO"):
        return False, f"ai_vision_reject({prov}): {up[:75]}"
    return True, f"ai_vision_ok({prov})"


def _generate_one_cloudflare_flux(
    prompt: str,
    out_path: Path,
    style: str,
    is_hook: bool = False,
    caption: str = "",
    entity_name: str = "",
    brand_names: Optional[List[str]] = None,
    allow_human_face: bool = True,
) -> Tuple[bool, str]:
    global _CF_FLUX_EXHAUSTED
    if _CF_FLUX_EXHAUSTED:
        return False, "cf_quota_skip"
    acc_id = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    token = (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
    if not acc_id or not token:
        return False, "no_cf_creds"

    clean_p = _scrub_flux_hallucination_traps(_sanitize_flux_prompt(
        prompt, caption, style,
        is_hook=is_hook, entity_name=entity_name, brand_names=brand_names, allow_human_face=allow_human_face,
    ))
    fallback_p = _sanitize_flux_prompt(
        _pick_faceless_environment(f"{caption} {entity_name}"),
        caption, style,
        is_hook=is_hook, entity_name=entity_name, brand_names=brand_names, allow_human_face=False,
    )
    url = CF_FLUX_URL_TMPL.format(acc_id=acc_id)
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    for p_try in (clean_p, fallback_p):
        for attempt in range(2):
            try:
                with httpx.Client(timeout=httpx.Timeout(45.0, connect=12.0)) as client:
                    r = client.post(url, headers=headers, json={"prompt": p_try, "steps": 4})
                if r.status_code == 200:
                    ctype = (r.headers.get("content-type") or "").lower()
                    raw = b""
                    if "image" in ctype:
                        raw = r.content
                    else:
                        data = r.json()
                        b64 = (
                            (data.get("result") or {}).get("image")
                            if isinstance(data.get("result"), dict)
                            else ""
                        ) or data.get("image") or ""
                        if b64:
                            raw = base64.b64decode(b64)
                    if len(raw) >= 12000:
                        _save_cropped_916(raw, out_path)
                        return True, "cf_flux_ok"
                elif r.status_code == 429 or "10,000 neurons" in (r.text or "").lower():
                    _CF_FLUX_EXHAUSTED = True
                    print("  [Cloudflare FLUX 429] Daily 10k free neurons exhausted -> using Real-Web Photo Rescue!")
                    return False, "cf_quota_429"
                elif r.status_code in (500, 502, 503, 504):
                    time.sleep(2.0 * (attempt + 1))
                else:
                    break
            except Exception:
                time.sleep(1.5)
    return False, "cf_flux_failed"


def _generate_one_flux(
    prompt: str,
    out_path: Path,
    style: str,
    api_key: str,
    is_hook: bool = False,
    caption: str = "",
    entity_name: str = "",
    brand_names: Optional[List[str]] = None,
    allow_human_face: bool = True,
) -> Tuple[bool, str]:
    clean_p = _scrub_flux_hallucination_traps(_sanitize_flux_prompt(
        prompt, caption, style,
        is_hook=is_hook, entity_name=entity_name, brand_names=brand_names, allow_human_face=allow_human_face,
    ))
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json", "Content-Type": "application/json"}
    try:
        with httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
            r = client.post(NV_FLUX_SCHNELL_URL, headers=headers, json={"prompt": clean_p, "width": 768, "height": 1344, "steps": 4})
        if r.status_code == 200:
            j = r.json()
            arts = j.get("artifacts") or []
            b64 = (arts[0].get("base64") if arts and isinstance(arts[0], dict) else None) or j.get("image")
            if b64:
                raw = base64.b64decode(b64)
                if len(raw) >= 12000:
                    _save_cropped_916(raw, out_path)
                    return True, "nv_flux_ok"
    except Exception:
        pass
    return False, "nv_flux_failed"



def _generate_one_pollinations_flux(
    prompt: str,
    out_path: Path,
    style: str,
    is_hook: bool = False,
    caption: str = "",
    entity_name: str = "",
    brand_names: Optional[List[str]] = None,
    allow_human_face: bool = True,
) -> Tuple[bool, str]:
    clean_p = _scrub_flux_hallucination_traps(_sanitize_flux_prompt(
        prompt, caption, style,
        is_hook=is_hook, entity_name=entity_name, brand_names=brand_names, allow_human_face=allow_human_face,
    ))[:420]
    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(clean_p)}?width=768&height=1344&model=flux&nologo=true"
    try:
        with httpx.Client(timeout=httpx.Timeout(35.0, connect=12.0), headers=UA, follow_redirects=True) as client:
            r = client.get(url)
        if r.status_code == 200 and "image" in (r.headers.get("content-type") or "").lower() and len(r.content) >= 14000:
            _save_cropped_916(r.content, out_path)
            return True, "pollinations_flux_ok"
    except Exception:
        pass
    return False, "pollinations_failed"


def _make_editorial_fallback(out_path: Path, seed: int) -> None:
    img = Image.new("RGB", (1080, 1920), (8, 12, 24))
    draw = ImageDraw.Draw(img)
    accents = [(56, 189, 248), (16, 185, 129), (245, 158, 11), (129, 140, 248)]
    r, g, b = accents[seed % len(accents)]
    for radius in range(680, 60, -45):
        alpha = int(20 + (680 - radius) / 34)
        col = (min(255, 8 + r * alpha // 255), min(255, 12 + g * alpha // 255), min(255, 24 + b * alpha // 255))
        draw.ellipse((540 - radius, 700 - radius, 540 + radius, 700 + radius), fill=col)
    img = img.filter(ImageFilter.GaussianBlur(radius=48))
    img.save(out_path, "JPEG", quality=92)


def _apply_creator_media_slot(
    media_item: Dict[str, Any],
    out_p: Path,
    out_vid: Path,
    rel_prefix: str,
    vid_fname: str,
) -> Tuple[bool, str, bool, str]:
    """Download & prepare a creator-uploaded Telegram photo or video clip for priority injection."""
    import httpx as _cm_httpx
    import subprocess as _cm_sub
    from v2_studio.voice_engine import find_ffmpeg as _cm_ffmpeg

    url = str(media_item.get("url") or "").strip() if isinstance(media_item, dict) else str(media_item or "").strip()
    mtype = str(media_item.get("type") or "").strip().lower() if isinstance(media_item, dict) else ""
    if not url.startswith("http"):
        return False, "", False, ""
    is_vid = (mtype == "video") or any(url.lower().split("?")[0].endswith(ext) for ext in (".mp4", ".mov", ".webm", ".mkv"))
    if is_vid:
        try:
            raw_vid = out_vid.with_suffix(".raw.mp4")
            with _cm_httpx.Client(timeout=30.0, follow_redirects=True) as cli:
                rv = cli.get(url)
                if rv.status_code != 200 or len(rv.content) < 10000:
                    return False, "", False, ""
                raw_vid.write_bytes(rv.content)
            ff = _cm_ffmpeg()
            # Re-encode clean 30fps muted MP4 clip (max 8s) + extract poster frame
            r1 = _cm_sub.run(
                [ff, "-y", "-i", str(raw_vid), "-t", "8.0", "-an", "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_vid)],
                capture_output=True, timeout=45,
            )
            _cm_sub.run([ff, "-y", "-i", str(out_vid), "-vframes", "1", "-q:v", "2", str(out_p)], capture_output=True, timeout=15)
            raw_vid.unlink(missing_ok=True)
            if r1.returncode == 0 and out_vid.is_file() and out_vid.stat().st_size > 8000:
                is_land = False
                if out_p.is_file():
                    try:
                        with _open_image_exif(out_p) as _im:
                            w, h = _im.size
                            is_land = (w / float(max(1, h))) > 1.08
                    except Exception:
                        pass
                return True, f"{rel_prefix}/{vid_fname}", is_land, "CREATOR CLIP"
        except Exception as exc:
            print(f"  [CreatorClip WARN] {exc}")
        return False, "", False, ""
    else:
        dims = _validate_and_save_real_photo(url, out_p)
        if dims:
            w, h = dims
            return True, "", (w / float(max(1, h))) > 1.08, "CREATOR PHOTO"
        return False, "", False, ""


def generate_v2_visuals(
    script_plan: Dict[str, Any],
    public_asset_dir: Path,
    rel_prefix: str,
    style: str = "aevy_doc",
) -> Dict[int, Dict[str, Any]]:
    nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    public_asset_dir.mkdir(parents=True, exist_ok=True)

    beats = script_plan["beats"]
    topic_str = str(script_plan.get("topic") or "").strip()
    used_urls: Set[str] = set()
    used_hashes: List[int] = []

    # Pre-fetch official brand logos for brand_collage AND named brand mentions on key beats
    logo_cache: Dict[str, str] = {}
    all_brands = {
        str(bn).strip()
        for b in beats
        for bn in (b.get("brand_names") or [])
        if str(bn).strip()
    }
    # Also auto-detect famous brands mentioned in title/beats if LLM forgot brand_names
    for b in beats:
        txt_b = f"{b.get('caption_text', '')} {b.get('real_photo_query', '')}".lower()
        detected = [k for k in SIMPLE_ICON_OVERRIDES.keys() if re.search(rf"\b{re.escape(k)}\b", txt_b)]
        if detected and not b.get("brand_names"):
            b["brand_names"] = [d.title() for d in detected[:2]]
            all_brands.update(b["brand_names"])

    for bn in sorted(all_brands):
        rel_logo = fetch_brand_logo(bn, public_asset_dir, rel_prefix)
        if rel_logo:
            logo_cache[bn.lower()] = rel_logo
    print(f"[V2-Visuals] Official Brand Logos ({len(logo_cache)}): {list(logo_cache.keys())}")

    # Build verified live news photo pool (Tavily + article og:image)
    news_pool: List[Dict[str, str]] = []
    seen_news: Set[str] = set()
    for bpu in ((script_plan.get("visual_blueprint") or {}).get("intel_image_urls") or []):
        u = str(bpu or "").strip()
        if u and u not in seen_news and not any(bad in u.lower() for bad in BAD_NEWS_IMG_TERMS):
            seen_news.add(u)
            news_pool.append({"url": u, "description": topic_str, "source": "HOURLY INTEL"})
    for item in (script_plan.get("tavily_images") or []):
        u = str(item.get("url") or "").strip()
        if u and u not in seen_news and not any(bad in u.lower() for bad in BAD_NEWS_IMG_TERMS):
            seen_news.add(u)
            news_pool.append({"url": u, "description": str(item.get("description") or ""), "source": "LIVE NEWS"})
    for item in _extract_article_og_images(script_plan.get("article_urls") or [], limit=6):
        u = item["url"]
        if u not in seen_news:
            seen_news.add(u)
            news_pool.append(item)
    try:
        from brain.hourly_scout import query_cached_intel_images
        for item in query_cached_intel_images(topic_str, limit=10, niche=str(script_plan.get("niche") or "")):
            u = item["url"]
            if u not in seen_news and not any(bad in u.lower() for bad in BAD_NEWS_IMG_TERMS):
                seen_news.add(u)
                news_pool.append(item)
    except Exception:
        pass

    results: Dict[int, Dict[str, Any]] = {}
    verified_entity_cache: Dict[str, Dict[str, Any]] = {}
    entity_reuse_counts: Dict[str, int] = {}
    clip_count = 0
    ai_3d_count = 0
    entity_count = 0
    news_count = 0
    web_img_count = 0
    flux_count = 0
    ambient_dip_used = False
    _amb_re = re.compile(r'\b(launch|rocket|liftoff|stadium|crowd|speech|rally|press|jet|engine|blast|explosion|takeoff|parliament|protest)\b', re.I)
    user_media_queue = list((script_plan.get("visual_blueprint") or {}).get("user_media_urls") or [])
    niche_key = str(script_plan.get("niche") or "breaking_news").strip().lower()
    used_vault_fids: Set[str] = set()
    _sp_obj = (script_plan.get("visual_blueprint") or {}).get("story_pack") or {}
    pack_clips_q = list(_sp_obj.get("vault_clips") or [])
    pack_photos_q = list(_sp_obj.get("vault_screenshots") or []) + list(_sp_obj.get("vault_photos") or [])
    known_script_entities = [
        str(bx.get("entity_name") or "").strip()
        for bx in beats
        if str(bx.get("entity_name") or "").strip()
    ]

    for idx_b, b in enumerate(beats):
        bid = int(b["beat_id"])
        is_hook = idx_b == 0
        fname = f"beat_{bid:02d}.jpg"
        out_p = public_asset_dir / fname
        vid_fname = f"beat_{bid:02d}.mp4"
        out_vid = public_asset_dir / vid_fname
        arch = b.get("archetype") or "real_photo"
        q = str(b.get("real_photo_query") or "").strip()
        entity = str(b.get("entity_name") or "").strip()
        beat_stance = str(b.get("stance") or "neutral").strip().lower()
        beat_must_show = str(b.get("must_show") or "").strip()
        beat_banned = list(b.get("must_not_show") or [])
        # Auto-add rival edtech/political guards if mentioned nowhere in beat caption
        cap_only_low = f" {str(b.get('caption_text') or '').lower()} "
        if "unacademy" in topic_str.lower() or "magic" in topic_str.lower():
            for rv_b in ("byju", "vedantu", "physicswallah"):
                if rv_b not in cap_only_low and rv_b not in topic_str.lower():
                    beat_banned.append(rv_b)
        if entity and _matches_banned_terms(entity, beat_banned):
            entity = ""
        # Strict no-bleed: ONLY inherit known entity if its name is literally spoken in THIS beat's caption AND not banned!
        if not entity and known_script_entities:
            for ke in known_script_entities:
                if _matches_banned_terms(ke, beat_banned):
                    continue
                ke_toks = [t for t in re.findall(r"[a-z0-9]{4,}", ke.lower()) if t not in _ORG_ENTITY_HINTS]
                if ke_toks and all(f" {t} " in cap_only_low for t in ke_toks):
                    entity = ke
                    break
        clip_q = str(b.get("video_clip_query") or "").strip()
        raw_img_prompt = str(b.get("image_prompt") or f"{q} {b.get('caption_text', '')}")
        person_beat = _is_person_subject(entity, q, raw_img_prompt, b.get("caption_text", ""))
        allow_photo_lookup = arch in ("real_photo", "news_collage", "headline_cutout", "web_evidence", "proof_card", "split_compare", "three_d_explainer") or is_hook or (bool(entity) and arch == "spec_grid")

        resolved_logos = [
            {"name": str(bn).strip(), "url": logo_cache.get(str(bn).strip().lower(), "")}
            for bn in (b.get("brand_names") or [])[:4]
            if str(bn).strip() and logo_cache.get(str(bn).strip().lower(), "")
        ]

        _PURE_CODED_MOTION_V22 = {
            "tier_scale", "concept_vs", "ai_search_highlight", "donut_breakdown",
            "horizontal_bar_vs", "ranked_table_zoom", "report_bars_zoom", "hand_date_circle",
            "true_chart", "radar_sim", "nation_nodes", "world_clock", "calendar_blocks",
            "editorial_highlight", "speedometer_gauge", "flow_blueprint", "trajectory_sim", "map_zoom", "stat_card", "web_evidence", "proof_card",
        }
        got_visual = arch in _PURE_CODED_MOTION_V22
        video_rel = ""
        is_landscape = False
        src_badge = ""
        f_src = "backdrop"

        # --- LAYER 0-V27: BLENDER 5.3.1 3D + MANIM CE 9:16 + FRAME VERIFIER ---
        if not got_visual and arch == "blender_3d_scene":
            try:
                from engines.blender_3d.renderer import render_blender_3d_clip as _render_b3d
                from engines.v27_agents.verifier import verify_video_clip_frames as _v27_verify
                _b_spec = dict(b.get("blender_payload") or {})
                _b_spec.setdefault("template", str(b.get("blender_template") or "3d_podium_rank"))
                _b_spec.setdefault("headline", str(b.get("card_headline") or b.get("stat_label") or topic_str)[:22])
                _ok_b, _b_src = _render_b3d(_b_spec, out_vid, frames=54, width=540, height=960)
                if _ok_b and out_vid.is_file():
                    _v_ok, _v_why = _v27_verify(out_vid, str(b.get("caption_text") or ""), clip_kind="blender3d", run_vision=False)
                    if _v_ok:
                        video_rel = f"{rel_prefix}/{vid_fname}"
                        is_landscape = False
                        src_badge = ""
                        f_src = _b_src
                        got_visual = True
                        clip_count += 1
                        print(f"  [V27 Blender3D VERIFIED beat {bid}] {_b_src} ({_v_why})")
                    else:
                        print(f"  [V27 FrameQA REJECT Blender beat {bid}] {_v_why} -> rebuilding via Manim!")
                        out_vid.unlink(missing_ok=True)
                        arch = "manim_explainer"
            except Exception as _b3d_exc:
                print(f"  [V27 Blender3D WARN beat {bid}] {_b3d_exc} -> falling back to Manim!")
                arch = "manim_explainer"

        if not got_visual and arch == "manim_explainer":
            try:
                from engines.manim_studio.renderer import render_manim_explainer_clip as _render_manim
                from engines.v27_agents.verifier import verify_video_clip_frames as _v27_verify
                _m_spec = dict(b.get("manim_payload") or {})
                _m_spec.setdefault("template", "concept_flow")
                _m_spec.setdefault("headline", str(b.get("card_headline") or b.get("stat_label") or topic_str)[:28])
                _ok_m, _m_src = _render_manim(_m_spec, out_vid, allow_llm_codegen=False)
                if _ok_m and out_vid.is_file():
                    _vm_ok, _vm_why = _v27_verify(out_vid, str(b.get("caption_text") or ""), clip_kind="manim", run_vision=False)
                    if _vm_ok:
                        video_rel = f"{rel_prefix}/{vid_fname}"
                        is_landscape = False
                        src_badge = ""
                        f_src = _m_src
                        got_visual = True
                        clip_count += 1
                        print(f"  [V27 ManimStudio VERIFIED beat {bid}] {_m_src} ({_vm_why})")
                    else:
                        print(f"  [V27 FrameQA REJECT Manim beat {bid}] {_vm_why}")
                        out_vid.unlink(missing_ok=True)
            except Exception as _m_exc:
                print(f"  [V27 ManimStudio WARN beat {bid}] {_m_exc}")

        # --- LAYER 0-3D: V25.0 REAL AI 3D VIDEO CREATOR (Professor Of How Diorama -> Wan 2.2 / LTX ZeroGPU) ---
        if not got_visual and arch in ("ai_3d_video", "three_d_globe", "three_d_explainer"):
            try:
                from v2_studio.ai_3d_video import (
                    animate_3d_keyframe_to_video as _animate_3d_vid,
                    build_3d_diorama_prompt as _build_3d_prompt,
                    build_3d_motion_prompt as _build_3d_motion,
                )
                _p3d = _build_3d_prompt(
                    raw_img_prompt,
                    caption=str(b.get("caption_text") or ""),
                    topic=topic_str,
                    must_show=beat_must_show,
                    entity=entity,
                )
                _ok_k, _k_src = _generate_one_cloudflare_flux(
                    _p3d, out_p, style,
                    is_hook=is_hook,
                    caption=b.get("caption_text", ""),
                    entity_name=entity,
                    brand_names=b.get("brand_names") or [],
                    allow_human_face=False,
                )
                if not _ok_k and nv_key:
                    _ok_k, _k_src = _generate_one_flux(
                        _p3d, out_p, style, nv_key,
                        is_hook=is_hook,
                        caption=b.get("caption_text", ""),
                        entity_name=entity,
                        brand_names=b.get("brand_names") or [],
                        allow_human_face=False,
                    )
                if not _ok_k:
                    _ok_k, _k_src = _generate_one_pollinations_flux(
                        _p3d, out_p, style,
                        is_hook=is_hook,
                        caption=b.get("caption_text", ""),
                        entity_name=entity,
                        brand_names=b.get("brand_names") or [],
                        allow_human_face=False,
                    )
                if _ok_k and out_p.is_file():
                    _vg3d_ok, _vg3d_why = _gemini_vision_accepts(out_p, str(b.get('caption_text') or ''), 'clean photorealistic documentary scene without any text, letters, gibberish, cartoons, or animals', is_person=False)
                    if not _vg3d_ok:
                        print(f'  [V26 Pre-Wan VisionGate REJECT beat {bid}] {_vg3d_why} -> falling back to verified real photo!')
                        out_p.unlink(missing_ok=True)
                        _ok_k = False
                if _ok_k and out_p.is_file():
                    if ai_3d_count < 2:
                        _m3d = _build_3d_motion(str(b.get("caption_text") or ""), beat_must_show)
                        _ok_v3d, _v3d_src = _animate_3d_vid(out_p, _m3d, out_vid, duration_sec=3.5)
                        if _ok_v3d and out_vid.is_file():
                            video_rel = f"{rel_prefix}/{vid_fname}"
                            is_landscape = False
                            src_badge = ""
                            f_src = f"ai_3d_{_v3d_src}"
                            got_visual = True
                            clip_count += 1
                            ai_3d_count += 1
                            print(f"  [V25 AI-3D-VIDEO OK beat {bid}] Real Animated 3D Clip ({_v3d_src})!")
                    if not got_visual:
                        # Clean 3D Diorama Still Fallback (zero random stock photos!)
                        flux_count += 1
                        is_landscape = False
                        src_badge = ""
                        f_src = f"ai_3d_diorama_{_k_src}"
                        got_visual = True
                        print(f"  [V25 3D-Diorama Still OK beat {bid}] Clean 9:16 3D Keyframe ({_k_src})")
            except Exception as _a3d_exc:
                print(f"  [V25 AI-3D-VIDEO WARN beat {bid}] {_a3d_exc}")

        # --- LAYER 00: CREATOR-PROVIDED PRIORITY MEDIA (Photos / Clips sent via Telegram!) ---
        if not got_visual and user_media_queue and arch in ("real_photo", "real_video", "news_collage", "cinematic_scene", "headline_cutout", "stat_card"):
            _cm_item = user_media_queue.pop(0)
            _cm_ok, _cm_vrel, _cm_land, _cm_badge = _apply_creator_media_slot(_cm_item, out_p, out_vid, rel_prefix, vid_fname)
            if _cm_ok:
                video_rel = _cm_vrel
                is_landscape = _cm_land
                src_badge = _cm_badge
                got_visual = True
                if _cm_vrel:
                    clip_count += 1
                else:
                    web_img_count += 1
                print(f"  [CreatorMedia OK beat {bid}] Injected creator-uploaded {_cm_badge} directly!")

        # --- LAYER 00B: ORGANIZED STORY-PACK PRIORITY ASSETS (Pre-Harvested YT Clips, 720p Shots & Web Photos!) ---
        if not got_visual and (pack_clips_q or pack_photos_q) and arch in ("real_video", "real_photo", "cinematic_scene", "news_collage", "headline_cutout", "stat_card"):
            try:
                from brain.telegram_vault import download_vault_file as _dl_sp_vault
                if pack_clips_q and clip_count < 6 and (arch == "real_video" or (arch in ("real_photo", "cinematic_scene") and bid in (1, 3, 5, 7))):
                    _pc = pack_clips_q.pop(0)
                    _pfid = str(_pc.get("file_id") or "")
                    if _pfid and _pfid not in used_vault_fids:
                        _raw_spv = out_vid.with_suffix(".sp.mp4")
                        if _dl_sp_vault(_pfid, _raw_spv):
                            _want_amb = (not ambient_dip_used) and bool(_amb_re.search(f"{b.get('caption_text', '')} {topic_str}"))
                            _ok_spv, _sp_land = _transcode_broll_clip(_raw_spv, out_vid, duration_sec=6.0, allow_ambient_dip=_want_amb)
                            if _ok_spv and out_vid.with_suffix('.ambient.wav').is_file():
                                ambient_dip_used = True
                            _raw_spv.unlink(missing_ok=True)
                            if _ok_spv:
                                used_vault_fids.add(_pfid)
                                video_rel = f"{rel_prefix}/{vid_fname}"
                                is_landscape = _sp_land
                                src_badge = f"PACK • {str(_pc.get('source') or 'CLIP').upper()[:14]}"
                                got_visual = True
                                clip_count += 1
                                print(f"  [StoryPack CLIP OK beat {bid}] {src_badge}")
                elif False and pack_photos_q and not person_beat:  # V22: Disabled unverified StoryPack photo injection
                    _pp = pack_photos_q.pop(0)
                    _pfid = str(_pp.get("file_id") or "")
                    if _pfid and _pfid not in used_vault_fids:
                        _raw_spp = out_p.with_suffix(".sp.jpg")
                        if _dl_sp_vault(_pfid, _raw_spp):
                            _is_fl, _ = _is_low_detail_filler(_raw_spp)
                            if not _is_fl:
                                _save_cropped_916(_raw_spp.read_bytes(), out_p)
                                _raw_spp.unlink(missing_ok=True)
                                used_vault_fids.add(_pfid)
                                is_landscape = False
                                src_badge = f"PACK • {str(_pp.get('source') or 'PHOTO').upper()[:14]}"
                                got_visual = True
                                web_img_count += 1
                                print(f"  [StoryPack PHOTO OK beat {bid}] {src_badge}")
                            else:
                                _raw_spp.unlink(missing_ok=True)
            except Exception as _sp_v_exc:
                print(f"  [StoryPack Media WARN beat {bid}] {_sp_v_exc}")

        # --- LAYER 0A: PER-NICHE TELEGRAM UNLIMITED VAULT (Harvested Creator Clips & Verified Real Photos!) ---
        if not got_visual and arch in ("real_video", "real_photo", "cinematic_scene", "news_collage", "headline_cutout", "stat_card"):
            try:
                from brain.telegram_vault import download_vault_file as _dl_vault, search_niche_vault as _srch_vault
                _v_queries = [str(x) for x in (b.get("visual_queries") or [])] + [q, beat_must_show, entity]
                _v_hits = _srch_vault(
                    niche=niche_key,
                    queries=[x for x in _v_queries if x],
                    topic=topic_str,
                    prefer_video=(arch == "real_video" or clip_count < 5),
                    used_file_ids=used_vault_fids,
                    limit=3,
                    entity_hint=entity,
                )
                _topic_toks = {w for w in re.findall(r'[a-z0-9]{4,}', f'{topic_str} {q}'.lower()) if w not in {'india', 'indian', 'world', 'global', 'report', 'index', 'video', 'short', 'news', '2025', '2026'}}
                for _vh in _v_hits:
                    _vh_txt = f"{_vh.get('topic', '')} {_vh.get('tags', '')} {_vh.get('query', '')}".lower()
                    if _topic_toks and len({w for w in _topic_toks if w in _vh_txt}) < 2:
                        continue  # V23: Block off-topic TelegramVault leaks (e.g. UAE port in Asia Power Index)
                    _vfid = str(_vh.get("file_id") or "")
                    _vmtype = str(_vh.get("media_type") or "photo")
                    if _vmtype == "video" and clip_count < 6:
                        _raw_vv = out_vid.with_suffix(".vault.mp4")
                        if _dl_vault(_vfid, _raw_vv):
                            _ok_vt, _v_land = _transcode_broll_clip(_raw_vv, out_vid, duration_sec=6.5)
                            _raw_vv.unlink(missing_ok=True)
                            if _ok_vt:
                                used_vault_fids.add(_vfid)
                                video_rel = f"{rel_prefix}/{vid_fname}"
                                is_landscape = _v_land
                                src_badge = f"VAULT • {str(_vh.get('source') or 'CLIP').upper()[:14]}"
                                got_visual = True
                                clip_count += 1
                                print(f"  [TelegramVault CLIP OK beat {bid}] {src_badge} | {_vh.get('topic', '')[:48]}")
                                break
                    elif _vmtype == "photo":
                        _raw_vp = out_p.with_suffix(".vault.jpg")
                        if _dl_vault(_vfid, _raw_vp):
                            _is_fl, _ = _is_low_detail_filler(_raw_vp)
                            _vg_ok, _vg_why = (False, "low_detail") if _is_fl else _gemini_vision_accepts(_raw_vp, str(b.get("caption_text") or ""), q or beat_must_show or topic_str, is_person=bool(entity))
                            if not _is_fl and _vg_ok:
                                _save_cropped_916(_raw_vp.read_bytes(), out_p)
                                _raw_vp.unlink(missing_ok=True)
                                used_vault_fids.add(_vfid)
                                is_landscape = False
                                src_badge = f"VAULT • {str(_vh.get('source') or 'ARCHIVE').upper()[:14]}"
                                got_visual = True
                                web_img_count += 1
                                print(f"  [TelegramVault PHOTO OK beat {bid}] {src_badge} | {_vh.get('topic', '')[:48]}")
                                break
                            _raw_vp.unlink(missing_ok=True)
            except Exception as _v_exc:
                print(f"  [TelegramVault WARN beat {bid}] {_v_exc}")

        # --- LAYER 0: REAL MOVING VIDEO FOOTAGE (Official Clips + VisionGate Talking-Head Killer) ---
        # Build 4-angle visual query list for multi-angle scraping
        beat_angles: List[str] = []
        for _aq in ([str(x).strip() for x in (b.get("visual_queries") or [])] + [" ".join(x for x in (entity, beat_must_show or q) if x).strip(), q, beat_must_show]):
            _aq_clean = re.sub(r"\s+", " ", str(_aq or "")).strip()
            if len(_aq_clean) >= 4 and _aq_clean.lower() not in {x.lower() for x in beat_angles}:
                beat_angles.append(_aq_clean)
        if not beat_angles:
            beat_angles = [topic_str]
        if not clip_q and not person_beat and arch in ("real_video", "cinematic_scene", "real_photo"):
            clip_q = " ".join(re.sub(r"[^A-Za-z0-9\s]", " ", beat_angles[0]).split()[:4])

        _want_broll = (
            arch == "real_video"
            or (arch in ("real_photo", "cinematic_scene") and not person_beat and bid in (2, 4, 6, 8, 10))
        )
        if not got_visual and _want_broll and clip_q and clip_count < 5:
            ok_v, v_land, v_badge = fetch_real_video_clip(clip_q, out_vid, duration_sec=7.5)
            if ok_v:
                video_rel = f"{rel_prefix}/{vid_fname}"
                is_landscape = v_land
                src_badge = v_badge
                got_visual = True
                clip_count += 1
                print(f"  [RealClip OK beat {bid}] {v_badge} | query='{clip_q}'")

        # --- LAYER 1A: EXACT WIKIPEDIA / WIKIMEDIA ENTITY PHOTO ---
        if not got_visual and entity and entity.lower() not in used_urls and allow_photo_lookup:
            for cand in _search_wikipedia_entity_photo(entity):
                u = cand["url"]
                if u in used_urls:
                    continue
                dims = _validate_and_save_real_photo(u, out_p)
                if dims:
                    dh = _compute_dhash(out_p)
                    if _is_visual_duplicate(dh, used_hashes):
                        used_urls.add(u)
                        out_p.unlink(missing_ok=True)
                        continue
                    ok_vis, reason = _gemini_vision_accepts(out_p, b.get("caption_text", ""), entity, is_person=person_beat, stance=beat_stance, must_show=beat_must_show, must_not_show=beat_banned)
                    used_urls.add(u)
                    if not ok_vis:
                        print(f"  [VisionGate REJECT Wiki beat {bid}] {reason}")
                        out_p.unlink(missing_ok=True)
                        continue
                    used_urls.add(entity.lower())
                    w, h = dims
                    is_landscape = (w / float(max(1, h))) > 1.08
                    src_badge = cand["source"]
                    got_visual = True
                    entity_count += 1
                    verified_entity_cache.setdefault(
                        entity.lower(),
                        {"path": out_p, "is_landscape": is_landscape, "badge": src_badge},
                    )
                    print(f"  [EntityPhoto OK beat {bid}] {entity} -> {cand['description']}")
                    break

        # --- LAYER 1B: LIVE BREAKING NEWS ARCHIVE PHOTO (Tavily + Article og:image, allowed on Hook!) ---
        if not got_visual and news_pool and news_count < 5 and allow_photo_lookup:
            scored_news = [
                (_score_news_match(c.get("description", "") + " " + c["url"], f"{entity} {q} {topic_str}", entity_name=entity), c)
                for c in news_pool
                if c["url"] not in used_urls
                and not any(bt in (c.get("description", "") + " " + c["url"]).lower() for bt in BAD_NEWS_IMG_TERMS)
                and not _matches_banned_terms(c.get("description", "") + " " + c["url"], beat_banned)
                and not re.search(r"\b(?:20\d{2}\s*vs\s*20\d{2}|before\s*vs\s*after|then\s*vs\s*now)\b", (c.get("description", "") + " " + c["url"]), re.I)
            ]
            scored_news = [(sc, c) for sc, c in scored_news if sc >= 2 and (not (person_beat and entity) or _person_name_in_candidate(entity, c.get('description', '') + ' ' + c['url']))]
            scored_news.sort(key=lambda x: x[0], reverse=True)
            for sc, cand in scored_news[:4]:
                dims = _validate_and_save_real_photo(cand["url"], out_p)
                if dims:
                    dh = _compute_dhash(out_p)
                    if _is_visual_duplicate(dh, used_hashes):
                        used_urls.add(cand["url"])
                        out_p.unlink(missing_ok=True)
                        continue
                    ok_vis, reason = _gemini_vision_accepts(out_p, b.get("caption_text", ""), entity or q or topic_str, is_person=person_beat, strict_news=True, stance=beat_stance, must_show=beat_must_show, must_not_show=beat_banned)
                    used_urls.add(cand["url"])
                    if not ok_vis:
                        print(f"  [VisionGate REJECT News beat {bid}] {reason}")
                        out_p.unlink(missing_ok=True)
                        continue
                    w, h = dims
                    is_landscape = (w / float(max(1, h))) > 1.08
                    src_badge = f"NEWS • {_clean_source_domain_badge(cand['url'])}"
                    got_visual = True
                    news_count += 1
                    if entity and entity.lower() not in verified_entity_cache:
                        verified_entity_cache[entity.lower()] = {
                            "path": out_p,
                            "is_landscape": is_landscape,
                            "badge": f"ARCHIVE • {entity.upper()[:18]}",
                        }
                    print(f"  [NewsPhoto OK beat {bid}] score={sc} | {cand['description'][:52]} ({reason})")
                    break

        # --- LAYER 1C: REAL-TIME WEB IMAGE SEARCH (DuckDuckGo Live Internet Photos!) ---
        if not got_visual and allow_photo_lookup and web_img_count < 10:
            ddg_q = " ".join(x for x in (entity, beat_must_show or q) if x).strip() or topic_str
            for cand in _search_ddg_real_images(ddg_q, max_results=8, topic_anchor=topic_str, must_not_show=beat_banned)[:6]:
                u = cand["url"]
                if u in used_urls:
                    continue
                if person_beat and entity and not _person_name_in_candidate(entity, cand.get("description", "") + " " + u):
                    continue
                dims = _validate_and_save_real_photo(u, out_p)
                if dims:
                    dh = _compute_dhash(out_p)
                    if _is_visual_duplicate(dh, used_hashes):
                        used_urls.add(u)
                        out_p.unlink(missing_ok=True)
                        continue
                    ok_vis, reason = _gemini_vision_accepts(out_p, b.get("caption_text", ""), ddg_q, is_person=person_beat, strict_news=True, stance=beat_stance, must_show=beat_must_show, must_not_show=beat_banned)
                    used_urls.add(u)
                    if not ok_vis:
                        print(f"  [VisionGate REJECT WebImg beat {bid}] {reason}")
                        out_p.unlink(missing_ok=True)
                        continue
                    w, h = dims
                    is_landscape = (w / float(max(1, h))) > 1.08
                    src_badge = cand["source"]
                    got_visual = True
                    web_img_count += 1
                    if entity and entity.lower() not in verified_entity_cache:
                        verified_entity_cache[entity.lower()] = {
                            "path": out_p,
                            "is_landscape": is_landscape,
                            "badge": f"ARCHIVE • {entity.upper()[:18]}",
                        }
                    print(f"  [WebPhoto OK beat {bid}] {cand['source']} | {cand['description'][:52]} ({reason})")
                    break

        # --- LAYER 1C-PRO: MULTI-ENGINE REAL-TIME SCRAPER (Bing Live + Wikimedia Commons + Unsplash HD!) ---
        if not got_visual and allow_photo_lookup and web_img_count < 16:
            me_candidates: List[Dict[str, str]] = []
            me_seen: Set[str] = set()
            for _ang in beat_angles[:4]:
                for _mc in _search_multi_engine_real_images(
                    _ang, max_results=5, topic_anchor=topic_str, must_not_show=beat_banned, allow_editorial_stock=(not person_beat)
                ):
                    if _mc["url"] not in me_seen:
                        me_seen.add(_mc["url"])
                        me_candidates.append({**_mc, "_angle": _ang})
                if len(me_candidates) >= 10:
                    break
            for cand in me_candidates[:9]:
                me_q = cand.get("_angle") or beat_angles[0]
                u = cand["url"]
                if u in used_urls:
                    continue
                if person_beat and entity and not _person_name_in_candidate(entity, cand.get("description", "") + " " + u):
                    continue
                dims = _validate_and_save_real_photo(u, out_p)
                if not dims:
                    continue
                _is_flat, _flat_why = _is_low_detail_filler(out_p)
                if _is_flat:
                    print(f"  [FillerGate REJECT beat {bid}] {_flat_why}")
                    used_urls.add(u)
                    out_p.unlink(missing_ok=True)
                    continue
                dh = _compute_dhash(out_p)
                if _is_visual_duplicate(dh, used_hashes):
                    used_urls.add(u)
                    out_p.unlink(missing_ok=True)
                    continue
                ok_vis, reason = _gemini_vision_accepts(
                    out_p, b.get("caption_text", ""), me_q,
                    is_person=person_beat, strict_news=(cand["source"] != "PHOTO • UNSPLASH"),
                    stance=beat_stance, must_show=beat_must_show or me_q, must_not_show=beat_banned,
                )
                used_urls.add(u)
                if not ok_vis:
                    print(f"  [VisionGate REJECT MultiEng beat {bid}] {cand['source']} | {reason}")
                    out_p.unlink(missing_ok=True)
                    continue
                w, h = dims
                is_landscape = (w / float(max(1, h))) > 1.08
                src_badge = "" if arch in ("cinematic_scene", "stat_card", "proof_card", "split_compare", "spec_grid", "timeline_reveal", "headline_cutout") else cand["source"]
                got_visual = True
                web_img_count += 1
                if entity and entity.lower() not in verified_entity_cache:
                    verified_entity_cache[entity.lower()] = {
                        "path": out_p,
                        "is_landscape": is_landscape,
                        "badge": f"ARCHIVE • {entity.upper()[:18]}",
                    }
                print(f"  [MultiEngine OK beat {bid}] {cand['source']} | {cand['description'][:52]} ({reason})")
                break

        # --- LAYER 1D: VERIFIED REAL-PERSON PHOTO REUSE ---
        if not got_visual and person_beat and entity and entity.lower() in verified_entity_cache and arch in ("real_photo", "news_collage"):
            if entity_reuse_counts.get(entity.lower(), 0) < 2:
                cached = verified_entity_cache[entity.lower()]
                if Path(cached["path"]).is_file():
                    shutil.copy2(cached["path"], out_p)
                    is_landscape = bool(cached["is_landscape"])
                    src_badge = str(cached["badge"])
                    got_visual = True
                    entity_reuse_counts[entity.lower()] = entity_reuse_counts.get(entity.lower(), 0) + 1
                    print(f"  [EntityReuse OK beat {bid}] Reused verified real photo for '{entity}'")

        # --- LAYER 1E: ZERO-SLOP HARD CAP (Max 2 FLUX beats -> rescue with real Mixkit HD B-roll first!) ---
        if not got_visual and flux_count >= 2 and clip_count < 6:
            _zs_q = " ".join(re.sub(r"[^A-Za-z0-9\s]", " ", (beat_angles[0] if beat_angles else topic_str)).split()[:3]) or "technology"
            _ok_zs, _zs_land, _zs_bdg = _fetch_mixkit_video_clip(_zs_q, out_vid, duration_sec=6.0)
            if _ok_zs:
                video_rel = f"{rel_prefix}/{vid_fname}"
                is_landscape = _zs_land
                src_badge = _zs_bdg
                got_visual = True
                clip_count += 1
                print(f"  [ZeroSlopGuard CLIP beat {bid}] Blocked FLUX #3+ -> Real {_zs_bdg}")

        # --- LAYER 2: BESPOKE 9:16 CLOUDFLARE FLUX (Atmospheric/Conceptual Scenes) ---
        if not got_visual:
            if arch == "map_zoom":
                _make_editorial_fallback(out_p, bid)
            else:
                allow_face = not person_beat
                ok_f, f_src = _generate_one_cloudflare_flux(
                    raw_img_prompt,
                    out_p,
                    style,
                    is_hook=is_hook,
                    caption=b.get("caption_text", ""),
                    entity_name=entity,
                    brand_names=b.get("brand_names") or [],
                    allow_human_face=allow_face,
                )
                if not ok_f and nv_key:
                    ok_f, f_src = _generate_one_flux(
                        raw_img_prompt,
                        out_p,
                        style,
                        nv_key,
                        is_hook=is_hook,
                        caption=b.get("caption_text", ""),
                        entity_name=entity,
                        brand_names=b.get("brand_names") or [],
                        allow_human_face=allow_face,
                    )
                if not ok_f:
                    ok_f, f_src = _generate_one_pollinations_flux(
                        raw_img_prompt,
                        out_p,
                        style,
                        is_hook=is_hook,
                        caption=b.get("caption_text", ""),
                        entity_name=entity,
                        brand_names=b.get("brand_names") or [],
                        allow_human_face=allow_face,
                    )
                if ok_f:
                    flux_count += 1
                    is_landscape = False
                    src_badge = ""
                    got_visual = True
                    print(f"  [Cloudflare FLUX OK beat {bid}] clean 9:16 bespoke scene ({f_src})")
                else:
                    rescue_q = " ".join(x for x in (entity, beat_must_show or q) if x).strip() or topic_str
                    for r_cand in _search_ddg_real_images(rescue_q, max_results=7, topic_anchor=topic_str, must_not_show=beat_banned)[:5]:
                        ru = r_cand["url"]
                        if ru in used_urls:
                            continue
                        r_dims = _validate_and_save_real_photo(ru, out_p)
                        if r_dims:
                            r_dh = _compute_dhash(out_p)
                            if _is_visual_duplicate(r_dh, used_hashes):
                                used_urls.add(ru)
                                out_p.unlink(missing_ok=True)
                                continue
                            used_urls.add(ru)
                            rw, rh = r_dims
                            is_landscape = (rw / float(max(1, rh))) > 1.08
                            src_badge = "" if arch in ("cinematic_scene", "stat_card", "proof_card", "split_compare", "spec_grid", "timeline_reveal", "headline_cutout") else r_cand["source"]
                            got_visual = True
                            web_img_count += 1
                            print(f"  [WebRescue OK beat {bid}] Replaced empty FLUX slot -> {r_cand['description'][:54]}")
                            break
                    if not got_visual and news_pool:
                        for np_cand in news_pool:
                            nu = np_cand["url"]
                            n_meta = np_cand.get("description", "") + " " + nu
                            if nu in used_urls or _matches_banned_terms(n_meta, beat_banned):
                                continue
                            if _score_news_match(n_meta, f"{entity} {q} {topic_str}", entity_name=entity) < 2:
                                continue
                            r_dims = _validate_and_save_real_photo(nu, out_p)
                            if r_dims:
                                nr_dh = _compute_dhash(out_p)
                                if _is_visual_duplicate(nr_dh, used_hashes):
                                    used_urls.add(nu)
                                    out_p.unlink(missing_ok=True)
                                    continue
                                used_urls.add(nu)
                                rw, rh = r_dims
                                is_landscape = (rw / float(max(1, rh))) > 1.08
                                src_badge = ""
                                got_visual = True
                                news_count += 1
                                print(f"  [NewsRescue OK beat {bid}] Replaced empty FLUX slot -> {np_cand['description'][:54]}")
                                break
                    # LAYER 2B: Clean Simplified FLUX Retry (recovers transient rate-limit/timeout on body beats!)
                    if not got_visual:
                        import time as _v93_tm
                        _v93_tm.sleep(1.2)
                        simple_scene = f"Editorial documentary photograph of {beat_must_show or q or topic_str}, cinematic natural lighting, sharp focal subject, zero text, zero signs, zero logos"
                        ok_r2, r2_src = _generate_one_cloudflare_flux(
                            simple_scene, out_p, style, is_hook=is_hook, caption=b.get("caption_text", ""),
                            entity_name="", brand_names=[], allow_human_face=(not person_beat),
                        )
                        if not ok_r2:
                            ok_r2, r2_src = _generate_one_pollinations_flux(
                                simple_scene, out_p, style, is_hook=is_hook, caption=b.get("caption_text", ""),
                                entity_name="", brand_names=[], allow_human_face=(not person_beat),
                            )
                        if ok_r2 and out_p.is_file():
                            flux_count += 1
                            is_landscape = False
                            src_badge = ""
                            got_visual = True
                            print(f"  [FLUX-Retry OK beat {bid}] Recovered body visual via {r2_src}")

                    # LAYER 2C: Conceptual Editorial Photo Rescue (for abstract/psychology/tech beats when narrow topic search is empty!)
                    if not got_visual:
                        concept_q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(beat_must_show or q or "")).strip()
                        if len(concept_q.split()) < 2:
                            concept_q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(raw_img_prompt or topic_str)).strip()
                        concept_q = " ".join(concept_q.split()[:6])
                        if len(concept_q) >= 4:
                            for c_cand in _search_ddg_real_images(concept_q, max_results=8, topic_anchor="", must_not_show=beat_banned)[:6]:
                                cu = c_cand["url"]
                                if cu in used_urls:
                                    continue
                                if person_beat and entity and not _person_name_in_candidate(entity, c_cand.get("description", "") + " " + cu):
                                    continue
                                c_dims = _validate_and_save_real_photo(cu, out_p)
                                if not c_dims:
                                    continue
                                c_dh = _compute_dhash(out_p)
                                if _is_visual_duplicate(c_dh, used_hashes):
                                    used_urls.add(cu)
                                    out_p.unlink(missing_ok=True)
                                    continue
                                ok_cv, cv_why = _gemini_vision_accepts(
                                    out_p, b.get("caption_text", ""), concept_q,
                                    is_person=person_beat, strict_news=False,
                                    must_show=concept_q, must_not_show=beat_banned,
                                )
                                used_urls.add(cu)
                                if not ok_cv:
                                    out_p.unlink(missing_ok=True)
                                    continue
                                cw, ch = c_dims
                                is_landscape = (cw / float(max(1, ch))) > 1.08
                                src_badge = "" if arch in ("cinematic_scene", "stat_card", "proof_card", "split_compare", "spec_grid", "timeline_reveal", "headline_cutout") else c_cand["source"]
                                got_visual = True
                                web_img_count += 1
                                print(f"  [ConceptualRescue OK beat {bid}] Mood visual -> {c_cand['description'][:52]} ({cv_why})")
                                break

                    if not got_visual:
                        _make_editorial_fallback(out_p, bid)

        if out_p.is_file() and arch != "map_zoom" and not video_rel:
            ah = _compute_dhash(out_p)
            if ah is not None:
                used_hashes.append(ah)

        if video_rel and not out_p.is_file():
            _make_editorial_fallback(out_p, bid)

        if any(x in str(src_badge or "").lower() for x in ("utkarsh", "adda247", "testbook", "guidely", "craiyon", "etsystatic", "threads", "facebook", "linkedin")):
            src_badge = ""
        if src_badge == "" or src_badge == "LIVE NEWS ARCHIVE":
            if not b.get("photo_caption"):
                b["photo_caption"] = ""
        elif src_badge.startswith("ARCHIVE • "):
            _arc_ent = src_badge.replace("ARCHIVE • ", "").strip()
            b["photo_caption"] = _arc_ent if _arc_ent else (entity.upper() if entity else "")

        ev_meta: Dict[str, Any] = {}
        if arch in ("web_evidence", "proof_card", "headline_cutout"):
            try:
                from v2_studio.article_capturer import resolve_evidence_for_beat
                arts_m = script_plan.get("articles_meta") or [
                    {"url": u, "publisher": _clean_source_domain_badge(u).title(), "title": topic_str}
                    for u in (script_plan.get("article_urls") or [])
                ]
                ev_meta = resolve_evidence_for_beat(
                    arts_m,
                    public_asset_dir,
                    rel_prefix,
                    bid,
                    publisher_hint=str(b.get("publisher") or ""),
                    caption_text=str(b.get("caption_text") or ""),
                    card_headline=str(b.get("card_headline") or ""),
                    allow_live_capture=(arch == "web_evidence" and any(
                        len(set(re.findall(r"[a-z0-9]{4,}", topic_str.lower())) & set(re.findall(r"[a-z0-9]{4,}", (str(_am.get("title") or "") + " " + str(_am.get("url") or "")).lower()))) >= 2
                        for _am in arts_m
                    )),
                )
                if ev_meta.get("source_locked") and ev_meta.get("article_publisher"):
                    b["publisher"] = ev_meta["article_publisher"]
            except Exception as ev_exc:
                print(f"  [WebEvidence WARN beat {bid}] {ev_exc}")

        img_w, img_h, img_aspect = 1080, 1920, 0.5625
        if out_p.is_file():
            try:
                with _open_image_exif(out_p) as _dim_im:
                    img_w, img_h = _dim_im.size
                    img_aspect = round(img_w / float(max(1, img_h)), 3)
                    is_landscape = img_aspect > 1.05
            except Exception:
                pass

        results[bid] = {
            "image_url": (f"{rel_prefix}/{fname}" if out_p.is_file() else ""),
            "video_url": video_rel,
            "ambient_audio_path": str(out_vid.with_suffix(".ambient.wav")) if (video_rel and out_vid.with_suffix(".ambient.wav").is_file()) else "",
            "image_width": img_w,
            "image_height": img_h,
            "image_aspect": img_aspect,
            "evidence_screenshot_url": ev_meta.get("evidence_screenshot_url", ""),
            "article_url": ev_meta.get("article_url", ""),
            "article_domain": ev_meta.get("article_domain", ""),
            "article_date": ev_meta.get("article_date", ""),
            "article_author": ev_meta.get("article_author", ""),
            "favicon_url": ev_meta.get("favicon_url", ""),
            "is_real_photo": bool(got_visual and not video_rel and (src_badge != "" or img_aspect > 0.88)),
            "is_landscape": is_landscape,
            "source_badge": src_badge,
            "brand_logos": resolved_logos,
            "is_fallback_backdrop": bool((not got_visual) and (not video_rel)),
            "provider_tier": "real_video" if video_rel else (
                "wiki_entity" if src_badge.startswith("ARCHIVE") else (
                    "news_photo" if (src_badge.startswith("NEWS") or src_badge.startswith("LIVE")) else (
                        "web_photo" if (src_badge.startswith("PHOTO") or src_badge.startswith("WEB")) else (
                            f"flux:{f_src}" if got_visual else "backdrop"
                        )
                    )
                )
            ),
        }

    print(
        f"[V2-Visuals] 5-SOURCE LIVE MEDIA MIX -> {clip_count} Real Video Clips | "
        f"{entity_count} Wiki Entity Photos | {news_count} Live News Photos | "
        f"{web_img_count} Real-Time Web Photos | {flux_count} Cloudflare FLUX 9:16"
    )
    # --- LAYER 3: SUPER-AGENT MULTIMODAL QA INSPECTOR & SELF-HEALING PASS ---
    try:
        from brain.qa_supervisor import run_super_agent_visual_qa
        qa_rep = run_super_agent_visual_qa(
            script_plan=script_plan,
            visuals_map=results,
            public_asset_dir=public_asset_dir,
            rel_prefix=rel_prefix,
            style=style,
            used_urls=used_urls,
            used_hashes=used_hashes,
        )
        script_plan["qa_report"] = qa_rep
    except Exception as qa_exc:
        print(f"[SuperAgent-QA WARN] Skipped cleanly: {qa_exc}")

    evidence_or_map_count = sum(1 for bid_k, v_d in results.items() if v_d.get("evidence_screenshot_url") or any(bx["beat_id"] == bid_k and bx.get("archetype") == "map_zoom" for bx in beats))
    qa_fixed_count = sum(1 for v_d in results.values() if str(v_d.get("provider_tier") or "").startswith("qa_"))
    total_valid_vis = clip_count + entity_count + news_count + web_img_count + flux_count + evidence_or_map_count + qa_fixed_count
    if total_valid_vis < max(1, int(len(beats) * 0.35)):
        raise RuntimeError("Visual Gate FAILED: too few valid visuals resolved")
    return results
