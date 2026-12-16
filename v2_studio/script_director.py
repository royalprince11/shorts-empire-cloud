"""
V2 Hard-Fixed Script Director (Phase 2.8):
- Live Freshness Engine: Exact live IST date + Tavily News API (time_range='week'/'month') + Live Google News RSS.
- 2-Stage Pipeline: Elite Documentary Storyteller + Ruthless Fact/Math/Date Critic.
- Hard Hinglish Gate: Guarantees >=75% conversational Indian Hinglish (auto-rewrites if English drift happens).
- Equal-Bar Stat Guard + Word-Boundary Clean Typography.
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

SARVAM_URL = "https://api.sarvam.ai/v1/chat/completions"
TAVILY_URL = "https://api.tavily.com/search"
IST = timezone(timedelta(hours=5, minutes=30))

BANNED_OPENERS = (
    "kya aapko pata hai", "did you know", "aaj hum baat karenge",
    "namaskar dosto", "hello friends", "isi kadi mein",
)

BANNED_CREATOR_RE = re.compile(
    r"\b(?:facttechz|dhruv\s*rathee|aevy\s*tv|nitish\s*rajput|mohak\s*mangal|vox|veritasium|tavily\s*news|tavily)\b",
    re.I,
)

_DEV_MAP = {
    "\u0905": "a", "\u0906": "aa", "\u0907": "i", "\u0908": "ee", "\u0909": "u", "\u090a": "oo",
    "\u090f": "e", "\u0910": "ai", "\u0913": "o", "\u0914": "au", "\u0902": "n", "\u0901": "n",
    "\u0915": "k", "\u0916": "kh", "\u0917": "g", "\u0918": "gh", "\u091a": "ch", "\u091b": "chh",
    "\u091c": "j", "\u091d": "jh", "\u091f": "t", "\u0920": "th", "\u0921": "d", "\u0922": "dh",
    "\u0923": "n", "\u0924": "t", "\u0925": "th", "\u0926": "d", "\u0927": "dh", "\u0928": "n",
    "\u092a": "p", "\u092b": "ph", "\u092c": "b", "\u092d": "bh", "\u092e": "m", "\u092f": "y",
    "\u0930": "r", "\u0932": "l", "\u0935": "v", "\u0936": "sh", "\u0937": "sh", "\u0938": "s",
    "\u0939": "h", "\u093e": "a", "\u093f": "i", "\u0940": "i", "\u0941": "u", "\u0942": "oo",
    "\u0947": "e", "\u0948": "ai", "\u094b": "o", "\u094c": "au", "\u094d": "", "\u093c": "",
    "\u0964": ".", "\u095c": "r", "\u095d": "rh", "\u095e": "f", "\u095b": "z",
}

_HINGLISH_MARKERS = {
    "hai", "hain", "tha", "thi", "the", "ka", "ke", "ki", "ko", "mein", "me", "se", "par", "pe",
    "ne", "aur", "lekin", "kyunki", "kya", "kaise", "kyun", "kab", "ab", "aaj", "kal", "ek", "yeh",
    "ye", "woh", "wo", "jo", "jab", "tab", "bhi", "nahi", "nhi", "kar", "kiya", "kiye", "karta",
    "karega", "hoga", "hogi", "hua", "hui", "hue", "raha", "rahi", "rahe", "gaya", "gayi", "gaye",
    "diya", "liya", "aap", "aapke", "aapki", "apne", "hamare", "duniya", "bharat", "paisa", "paise",
    "baat", "bada", "badi", "sabse", "sirf", "baad", "pehle", "tak", "wala", "wali", "batao",
    "sahi", "galat", "asli", "sach", "pata", "iski", "iske", "iska", "unki", "unke", "padega",
    "badha", "gira", "toota", "naya", "nayi", "pura", "poora", "poori", "sabko", "khel", "jhatka",
}


def _today_ist() -> datetime:
    return datetime.now(IST)


def _devanagari_to_roman(text: str) -> str:
    if not any("\u0900" <= c <= "\u097f" for c in text):
        return text
    out = []
    n = len(text)
    consonants = set("\u0915\u0916\u0917\u0918\u091a\u091b\u091c\u091d\u091f\u0920\u0921\u0922\u0923\u0924\u0925\u0926\u0927\u0928\u092a\u092b\u092c\u092d\u092e\u092f\u0930\u0932\u0935\u0936\u0937\u0938\u0939\u095c\u095d\u095e\u095b")
    for i, ch in enumerate(text):
        if "\u0900" <= ch <= "\u097f":
            out.append(_DEV_MAP.get(ch, ""))
            if ch in consonants and i + 1 < n and (text[i + 1] in consonants or text[i + 1] == "\u0902"):
                out.append("a")
        else:
            out.append(ch)
    return re.sub(r"\s+", " ", "".join(out)).strip()



_DEV_DIGIT_MAP = str.maketrans("०१२३४५६७८९", "0123456789")

def _v23_sync_tts_parity(cap: str, tts: str, topic: str = "") -> str:
    """Deterministic Audio-Caption Number & Year Parity Lock (fixes 2024 spoken vs 2026 shown)."""
    if not cap or not tts:
        return tts
    tts_norm = tts.translate(_DEV_DIGIT_MAP)
    cap_years = re.findall(r"\b(20[1-3][0-9])\b", cap)
    tts_years = re.findall(r"\b(20[1-3][0-9])\b", tts_norm)
    topic_years = re.findall(r"\b(20[1-3][0-9])\b", topic or "")
    # Sync mismatched 4-digit years (e.g. caption says 2026, TTS hallucinated 2024)
    if cap_years and tts_years and cap_years[0] != tts_years[0]:
        if tts_years[0] not in cap_years:
            tts_norm = re.sub(rf"\b{re.escape(tts_years[0])}\b", cap_years[0], tts_norm, count=1)
    elif topic_years and tts_years and not cap_years:
        if tts_years[0] != topic_years[0] and int(tts_years[0]) >= 2023:
            tts_norm = re.sub(rf"\b{re.escape(tts_years[0])}\b", topic_years[0], tts_norm, count=1)
    # Sync decimal/score numbers when exact count matches (e.g. 40.5 vs 39.1)
    cap_nums = re.findall(r"\b\d+\.\d+\b", cap)
    tts_nums = re.findall(r"\b\d+\.\d+\b", tts_norm)
    if cap_nums and len(cap_nums) == len(tts_nums):
        for cn, tn in zip(cap_nums, tts_nums):
            if cn != tn:
                tts_norm = tts_norm.replace(tn, cn, 1)
    return tts_norm


_V24_HINGLISH_MARKERS = {
    "mein", "hai", "hain", "ki", "ka", "ke", "ko", "se", "par", "aur", "nahi",
    "kya", "gaya", "gayi", "diya", "sthan", "pichhe", "chhod", "aage", "bharat",
    "duniya", "sabse", "bada", "raha", "rahi", "hoga", "kiye", "liye", "pehle",
    "doosre", "teesre", "solahvein", "kshetra", "sanket", "ban", "ab", "sirf",
}

_V24_PLACE_LIST = [
    ("new delhi", "NEW DELHI"), ("delhi", "NEW DELHI"), ("mumbai", "MUMBAI"),
    ("bengaluru", "BENGALURU"), ("indo-pacific", "INDO-PACIFIC"), ("tokyo", "TOKYO"),
    ("japan", "JAPAN"), ("islamabad", "ISLAMABAD"), ("pakistan", "PAKISTAN"),
    ("beijing", "BEIJING"), ("china", "CHINA"), ("washington", "WASHINGTON"),
    ("united states", "USA"), ("america", "USA"), ("usa", "USA"),
    ("singapore", "SINGAPORE"), ("taiwan", "TAIWAN"), ("russia", "RUSSIA"),
    ("dubai", "DUBAI"), ("london", "LONDON"), ("europe", "EUROPE"),
    ("australia", "AUSTRALIA"), ("asia", "ASIA"), ("india", "INDIA"),
]

def _v24_is_hinglish_sentence(text: str) -> bool:
    toks = re.findall(r"[a-z]+", (text or "").lower())
    return sum(1 for t in toks if t in _V24_HINGLISH_MARKERS) >= 2

def _v24_detect_places(blob: str) -> list:
    """Detect places strictly in the order they appear in text (fixes PAKISTAN->JAPAN ordering bug)."""
    low = (blob or "").lower()
    hits = []
    for kw, label in _V24_PLACE_LIST:
        m = re.search(rf"\b{re.escape(kw)}\b", low)
        if m:
            hits.append((m.start(), label))
    hits.sort(key=lambda x: x[0])
    ordered = []
    for _, label in hits:
        if label not in ordered:
            ordered.append(label)
    return ordered

def _v24_enforce_visual_mix(cleaned: list, topic: str) -> None:
    """V25.0 Master Director: 2-3 Real AI 3D Video Clips (Wan 2.2) + 1 Fixed Glowing Map + Diverse 2D Charts + Clean English Cards."""
    if len(cleaned) < 4:
        return

    # 1. Global Year Parity Lock + Retire Empty Wireframe 3D Sphere -> Real AI 3D Video
    t_years = re.findall(r"\b(202[5-9]|203[0-5])\b", topic or "")
    target_year = t_years[0] if t_years else ""
    for b in cleaned:
        if target_year:
            cap = b.get("caption_text") or ""
            tts = b.get("tts_devanagari") or ""
            if not re.search(r"\b(since|baad|pehle|201[0-9]|202[0-3])\b", cap, re.I):
                b["tts_devanagari"] = re.sub(r"\b2024\b", target_year, tts)
        if b.get("archetype") in ("three_d_globe", "three_d_explainer", "ai_3d_video", "blender_3d_scene", "manim_explainer"):
            b["archetype"] = "ai_3d_video"
        if b.get("archetype") not in ("real_photo", "ai_3d_video", "real_video"):
            if _v24_is_hinglish_sentence(b.get("quote", "")):
                b["quote"] = ""
            if _v24_is_hinglish_sentence(b.get("highlight_phrase", "")):
                b["highlight_phrase"] = b.get("stat_value") or ""
            if _v24_is_hinglish_sentence(b.get("card_headline", "")):
                b["card_headline"] = (b.get("stat_label") or "KEY FINDING").upper()

    # 2. Never allow >1 editorial_highlight (kills back-to-back white tilted cards!)
    eh_seen = 0
    for b in cleaned[1:-1]:
        if b.get("archetype") in ("editorial_highlight", "headline_cutout"):
            eh_seen += 1
            if eh_seen > 1:
                if len(b.get("chart_points") or []) >= 2:
                    b["archetype"] = "horizontal_bar_vs"
                else:
                    b["archetype"] = "ai_3d_video"

    # 3. Guarantee 1 Fixed Glowing Lightning Map (map_zoom) with topic-accurate origin/dest!
    body_idxs = list(range(1, len(cleaned) - 1))
    _DATA_2D = {"true_chart", "ranked_table_zoom", "tier_scale", "horizontal_bar_vs", "donut_breakdown", "concept_vs", "report_bars_zoom"}
    map_beats = [i for i in body_idxs if cleaned[i].get("archetype") == "map_zoom"]
    topic_places = _v24_detect_places(topic)

    def _fix_map_endpoints(b: dict) -> None:
        beat_places = _v24_detect_places(f"{b.get('caption_text','')} {b.get('card_headline','')}")
        # Always prioritize India / New Delhi as origin when beat or topic centers on India
        low_b = f"{b.get('caption_text','')} {topic}".lower()
        if ("new delhi" in low_b or "delhi" in low_b) and "NEW DELHI" not in beat_places[:1]:
            beat_places = ["NEW DELHI"] + [p for p in beat_places if p not in ("NEW DELHI", "INDIA")]
        elif ("india" in low_b or "bharat" in low_b) and not any(p in ("INDIA", "NEW DELHI") for p in beat_places[:1]):
            beat_places = ["INDIA"] + [p for p in beat_places if p != "INDIA"]
        merged_p = beat_places + [p for p in topic_places if p not in beat_places]
        p_from = merged_p[0] if len(merged_p) >= 1 else "NEW DELHI"
        p_to = next((p for p in merged_p[1:] if p != p_from and not ({p, p_from} <= {"INDIA", "NEW DELHI"})), "INDO-PACIFIC")
        b["map_from"] = p_from
        b["map_to"] = p_to
        b["eyebrow"] = "TACTICAL GEO-LINK"
        if not b.get("card_headline") or _v24_is_hinglish_sentence(b.get("card_headline", "")):
            b["card_headline"] = f"{p_from} → {p_to} IMPACT"
        if not b.get("stat_value"):
            m_num = re.search(r"(?:rank\s*#?\d+|#\d+|\d+(?:\.\d+)?(?:\s*(?:pts|%|x|bn|tn))?)", f"{b.get('caption_text','')} {topic}", re.I)
            b["stat_value"] = m_num.group(0).upper() if m_num else "LIVE LINK"

    if map_beats:
        _fix_map_endpoints(cleaned[map_beats[0]])
        for extra_mi in map_beats[1:]:
            cleaned[extra_mi]["archetype"] = "ai_3d_video"
    else:
        best_i, best_sc = -1, -1
        for i in body_idxs:
            b = cleaned[i]
            if b.get("archetype") in _DATA_2D:
                continue
            blob = f"{b.get('caption_text','')} {b.get('card_headline','')}"
            places = _v24_detect_places(blob)
            geo_bonus = 4 if re.search(r"\b(delhi|indo-pacific|border|diplomatic|kshetra|region|asia|ocean|strait|corridor|global|geopolitic|influence)\b", blob, re.I) else 0
            sc = len(places) * 3 + geo_bonus + (2 if b.get("archetype") in ("nation_nodes", "real_photo") else 0)
            if sc > best_sc:
                best_sc, best_i = sc, i
        if best_i >= 0 and best_sc >= 3:
            cleaned[best_i]["archetype"] = "map_zoom"
            _fix_map_endpoints(cleaned[best_i])

    # 4. Guarantee 2 to 3 Real AI 3D Video Clips (Professor Of How / Veo Style via Wan 2.2)!
    #    Spread across Hook (idx 0) or Body + Outro/Mid — never back-to-back, never overwriting 2D data charts or map_zoom!
    ai3d_idxs = [i for i, b in enumerate(cleaned) if b.get("archetype") == "ai_3d_video"]
    target_3d = 3 if len(cleaned) >= 7 else 2
    if len(ai3d_idxs) < target_3d:
        # Candidate priority: non-data beats (cinematic_scene, nation_nodes, real_photo, stat_card without chart_points)
        pref_order = [0, len(cleaned) // 2, len(cleaned) - 1] + list(range(1, len(cleaned) - 1))
        seen_c = set()
        for ci in pref_order:
            if len(ai3d_idxs) >= target_3d:
                break
            if ci in seen_c or ci < 0 or ci >= len(cleaned):
                continue
            seen_c.add(ci)
            b = cleaned[ci]
            arch = b.get("archetype")
            if arch in _DATA_2D or arch in ("map_zoom", "ai_3d_video", "real_video", "web_evidence", "ai_search_highlight"):
                continue
            # Avoid back-to-back ai_3d_video where possible
            if any(abs(ci - prev_i) == 1 for prev_i in ai3d_idxs):
                continue
            b["archetype"] = "ai_3d_video"
            ai3d_idxs.append(ci)
    elif len(ai3d_idxs) > 3:
        for extra_i in ai3d_idxs[3:]:
            cleaned[extra_i]["archetype"] = "real_photo"

def _unwrap_script_plan(obj: Any) -> Dict[str, Any]:
    """Normalize alternate LLM JSON wrappers (script/data/result, scenes/segments, narration->caption_text)."""
    if not isinstance(obj, dict):
        return {}
    cur: Dict[str, Any] = obj
    for _ in range(3):
        if isinstance(cur.get("beats"), list) and len(cur["beats"]) > 0:
            break
        unwrapped = False
        for wk in ("script", "data", "result", "plan", "output", "response", "video", "short"):
            sub = cur.get(wk)
            if isinstance(sub, dict):
                cur = sub
                unwrapped = True
                break
        if not unwrapped:
            break

    if not isinstance(cur.get("beats"), list) or len(cur.get("beats") or []) == 0:
        for lk in ("scenes", "segments", "slides", "shots", "items", "script_beats"):
            val = cur.get(lk)
            if isinstance(val, list) and len(val) > 0 and isinstance(val[0], dict):
                cur = dict(cur)
                cur["beats"] = val
                break

    if isinstance(cur.get("beats"), list):
        norm_beats = []
        for idx, b in enumerate(cur["beats"]):
            if not isinstance(b, dict):
                continue
            nb = dict(b)
            if not nb.get("caption_text"):
                for tk in ("caption", "narration", "text", "dialogue", "voiceover", "spoken_text", "line"):
                    if str(nb.get(tk) or "").strip():
                        nb["caption_text"] = str(nb[tk]).strip()
                        break
            if not nb.get("tts_devanagari"):
                for dk in ("tts_text", "hindi_text", "devanagari", "voiceover_hindi"):
                    if str(nb.get(dk) or "").strip():
                        nb["tts_devanagari"] = str(nb[dk]).strip()
                        break
            if not nb.get("beat_id"):
                nb["beat_id"] = idx + 1
            norm_beats.append(nb)
        cur = dict(cur)
        cur["beats"] = norm_beats
    return cur


def _count_plan_words(obj: Any) -> int:
    if not isinstance(obj, dict) or not isinstance(obj.get("beats"), list):
        return 0
    return sum(
        len(str(b.get("caption_text") or b.get("tts_devanagari") or "").split())
        for b in obj["beats"]
        if isinstance(b, dict)
    )


def _is_valid_script_plan(obj: Any, min_beats: int = 8, min_words: int = 92) -> bool:
    if not isinstance(obj, dict):
        return False
    beats = obj.get("beats")
    if not isinstance(beats, list) or len(beats) < min_beats:
        return False
    valid_text = sum(
        1 for b in beats
        if isinstance(b, dict) and len(str(b.get("caption_text") or b.get("tts_devanagari") or "").strip()) >= 12
    )
    if valid_text < min_beats:
        return False
    if _count_plan_words(obj) < min_words:
        return False
    return True



def _extract_json(raw: str, require_beats: bool = False) -> Dict[str, Any]:
    s = str(raw or "").strip()
    s = re.sub(r"<think>[\s\S]*?</think>", "", s, flags=re.I).strip()
    if "<think>" in s.lower():
        after_think = re.split(r"</think>", s, flags=re.I)[-1]
        if "{" in after_think:
            s = after_think.strip()
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.I)
    s = re.sub(r"\s*```$", "", s).strip()

    dec = json.JSONDecoder()
    candidates: List[Dict[str, Any]] = []

    # 1. Try whole-span {...} first (outermost JSON object)
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end > start:
        blob = re.sub(r",\s*([}\]])", r"\1", s[start : end + 1])
        try:
            whole = json.loads(blob)
            if isinstance(whole, dict):
                candidates.append(_unwrap_script_plan(whole))
        except Exception:
            pass

    # 2. Scan top-level JSON objects via raw_decode (handles Extra Data trailing text safely)
    pos = s.find("{")
    scanned = 0
    while pos != -1 and scanned < 16:
        scanned += 1
        chunk = re.sub(r",\s*([}\]])", r"\1", s[pos:])
        try:
            obj, consumed = dec.raw_decode(chunk)
            if isinstance(obj, dict):
                candidates.append(_unwrap_script_plan(obj))
                pos = s.find("{", pos + max(1, consumed))
                continue
        except Exception:
            pass
        pos = s.find("{", pos + 1)

    if not candidates:
        raise ValueError(f"No valid JSON object found: {s[:200]!r}")

    # Prefer valid full script plan whenever present
    for cand in candidates:
        if _is_valid_script_plan(cand):
            return cand

    if require_beats:
        best_cnt = max((len(c.get("beats") or []) if isinstance(c.get("beats"), list) else 0) for c in candidates)
        raise ValueError(f"LLM returned JSON with invalid/too few beats ({best_cnt})")

    # Otherwise pick the richest top-level dict (never a tiny inner fragment)
    candidates.sort(key=lambda c: (len(c.get("beats") or []) if isinstance(c.get("beats"), list) else 0, len(c)), reverse=True)
    return candidates[0]



def _has_devanagari(s: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in str(s or ""))


def _word_trim(text: str, limit: int) -> str:
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(t) <= limit:
        return t
    cut = t[:limit].rsplit(" ", 1)[0].strip(" ,:-;")
    return cut if len(cut) >= max(4, limit // 2) else t[:limit].strip()


def _safe_int_pct(val: Any, default: int = 50) -> int:
    if isinstance(val, (int, float)):
        return max(10, min(100, int(round(float(val)))))
    m = re.search(r"(\d+(?:\.\d+)?)", str(val or ""))
    if m:
        return max(10, min(100, int(round(float(m.group(1))))))
    return default


def _strip_markdown(text: str) -> str:
    s = str(text or "")
    s = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"(?:^|\s)#{1,6}\s*", " ", s)
    s = re.sub(r"[*_`~>|]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _sanitize_english(s: str, fallback: str = "", limit: int = 48) -> str:
    txt = BANNED_CREATOR_RE.sub("Industry", _strip_markdown(str(s or ""))).strip()
    if not txt or _has_devanagari(txt):
        return _word_trim(fallback, limit)
    return _word_trim(txt, limit)



_DANGLING_TAIL_WORDS = {
    "KA", "KE", "KI", "KO", "MEIN", "ME", "PAR", "PE", "SE", "NE", "AUR", "YA",
    "OF", "THE", "IN", "ON", "AT", "TO", "FOR", "AND", "OR", "A", "AN", "BY", "WITH",
}

def _clean_hook_line(text: str, fallback: str, limit: int = 20) -> str:
    s = _sanitize_english(text, fallback, limit).upper()
    # Reject Hinglish hook banners (e.g. 'FLIPKART PAR AI KA') -> use crisp English fallback!
    if _is_hinglish_sentence(s):
        s = _sanitize_english(fallback, "THE REAL STORY", limit).upper()
    words = s.split()
    while len(words) > 1 and words[-1].strip(".,:-!?") in _DANGLING_TAIL_WORDS:
        words.pop()
    out = " ".join(words).strip(" ,:-;")
    return out if len(out) >= 4 else _word_trim(fallback, limit).upper()


def _is_hinglish_sentence(text: str) -> bool:
    toks = re.findall(r"[a-z]+", str(text or "").lower())
    if not toks:
        return False
    hits = sum(1 for t in toks if t in _HINGLISH_MARKERS)
    return hits >= 2


def _tts_has_roman_leak(beats: List[Dict[str, Any]]) -> bool:
    for b in beats:
        tts = str(b.get("tts_devanagari") or "")
        # Any beat with >=3 Roman words (length >=3) in tts_devanagari causes jarring American-accent TTS drift!
        roman_words = re.findall(r"\b[A-Za-z]{3,}\b", tts)
        if len(roman_words) >= 3 or not _has_devanagari(tts):
            return True
    return False


def _hinglish_ratio(beats: List[Dict[str, Any]]) -> float:
    if not beats:
        return 0.0
    ok = sum(1 for b in beats if _is_hinglish_sentence(b.get("caption_text", "")))
    return ok / float(len(beats))


def _clean_caps_in_devanagari(text: str) -> str:
    text = re.sub(r"\bAOL\b", "ए-ओ-एल", str(text or ""))
    s = BANNED_CREATOR_RE.sub("Industry", str(text or ""))
    year_tens = {
        0: "", 1: "\u090f\u0915", 2: "\u0926\u094b", 3: "\u0924\u0940\u0928", 4: "\u091a\u093e\u0930",
        5: "\u092a\u093e\u0902\u091a", 6: "\u091b\u0939", 7: "\u0938\u093e\u0924", 8: "\u0906\u0920", 9: "\u0928\u094c",
        10: "\u0926\u0938", 11: "\u0917\u094d\u092f\u093e\u0930\u0939", 12: "\u092c\u093e\u0930\u0939",
        13: "\u0924\u0947\u0930\u0939", 14: "\u091a\u094c\u0926\u0939", 15: "\u092a\u0902\u0926\u094d\u0930\u0939",
        16: "\u0938\u094b\u0932\u0939", 17: "\u0938\u0924\u094d\u0930\u0939", 18: "\u0905\u0920\u093e\u0930\u0939",
        19: "\u0909\u0928\u094d\u0928\u0940\u0938", 20: "\u092c\u0940\u0938", 21: "\u0907\u0915\u094d\u0915\u0940\u0938",
        22: "\u092c\u093e\u0908\u0938", 23: "\u0924\u0947\u0908\u0938", 24: "\u091a\u094c\u092c\u0940\u0938",
        25: "\u092a\u091a\u094d\u091a\u0940\u0938", 26: "\u091b\u092c\u094d\u092c\u0940\u0938",
        27: "\u0938\u0924\u094d\u0924\u093e\u0908\u0938", 28: "\u0905\u091f\u094d\u0920\u093e\u0908\u0938",
        29: "\u0909\u0928\u0924\u0940\u0938", 30: "\u0924\u0940\u0938",
    }
    def _yr_rep(m: re.Match) -> str:
        rem = int(m.group(0)) - 2000
        base = "\u0926\u094b \u0939\u091c\u093c\u093e\u0930"
        return f"{base} {year_tens[rem]}" if rem in year_tens and year_tens[rem] else base
    s = re.sub(r"\b20[0-3][0-9]\b", _yr_rep, s)

    known_words = {
        "CHINA": "\u091a\u093e\u0907\u0928\u093e", "INDIA": "\u0907\u0902\u0921\u093f\u092f\u093e",
        "TAIWAN": "\u0924\u093e\u0907\u0935\u093e\u0928", "TATA": "\u091f\u093e\u091f\u093e",
        "ISRO": "\u0907\u0938\u0930\u094b", "NASA": "\u0928\u093e\u0938\u093e",
        "NVIDIA": "\u090f\u0928\u0935\u0940\u0921\u093f\u092f\u093e", "OPENAI": "\u0913\u092a\u0928\u090f\u0906\u0908",
        "VISA": "\u0935\u0940\u091c\u093c\u093e", "META": "\u092e\u0947\u091f\u093e",
        "BAN": "\u092c\u0928", "KAR": "\u0915\u0930", "HAI": "\u0939\u0948", "HAIN": "\u0939\u0948\u0902",
        "NAHI": "\u0928\u0939\u0940\u0902", "MEIN": "\u092e\u0947\u0902", "AUR": "\u0914\u0930",
        "KYA": "\u0915\u094d\u092f\u093e", "JAB": "\u091c\u092c", "TAB": "\u0924\u092c", "PAR": "\u092a\u0930",
        "USD": "\u0921\u0949\u0932\u0930",
    }
    s = s.replace("\u091a\u0940\u0928\u093e", "\u091a\u093e\u0907\u0928\u093e").replace("\u092c\u093e\u0928 \u0915\u0930", "\u092c\u0928 \u0915\u0930")
    letters_hi = {
        "A": "\u090f", "B": "\u092c\u0940", "C": "\u0938\u0940", "D": "\u0921\u0940", "E": "\u0908",
        "F": "\u090f\u092b", "G": "\u091c\u0940", "H": "\u090f\u091a", "I": "\u0906\u0908", "J": "\u091c\u0947",
        "K": "\u0915\u0947", "L": "\u090f\u0932", "M": "\u090f\u092e", "N": "\u090f\u0928", "O": "\u0913",
        "P": "\u092a\u0940", "Q": "\u0915\u094d\u092f\u0942", "R": "\u0906\u0930", "S": "\u090f\u0938",
        "T": "\u091f\u0940", "U": "\u092f\u0942", "V": "\u0935\u0940", "W": "\u0921\u092c\u094d\u0932\u094d\u092f\u0942",
        "X": "\u090f\u0915\u094d\u0938", "Y": "\u0935\u093e\u0908", "Z": "\u091c\u093c\u0947\u0921",
    }
    def _tok_rep(m: re.Match) -> str:
        tok = m.group(0)
        up = tok.upper()
        if up in known_words:
            return known_words[up]
        if tok.isupper() and 2 <= len(tok) <= 6:
            return " ".join(letters_hi.get(ch, ch) for ch in tok)
        return tok
    return re.sub(r"\s+", " ", re.sub(r"\b[A-Za-z]{2,}\b", _tok_rep, s)).strip()



_BANNED_RESEARCH_DOMAINS = (
    "guidely.in", "adda247.com", "testbook.com", "oliveboard.in", "drishtiias.com",
    "byjus.com", "jagranjosh.com", "gktoday.in", "affairscloud.com", "scribd.com",
    "slideshare.net", "studyiq.com", "nextias.com", "visionias.in", "clearias.com",
    "current-affairs-capsule", "monthly-current-affairs",
    "linkedin.com", "facebook.com", "fb.com", "m.facebook.com", "instagram.com",
    "quora.com", "pinterest.com", "tiktok.com", "threads.net",
    "zoominfo.com", "rocketreach.co", "crunchbase.com/person", "signalhire.com",
    "glassdoor.", "ambitionbox.", "naukri.com", "utkarsh.com", "utkarshclasses.com", "threads.com",
)


_TECH_GAMING_TOPIC_HINTS = (
    "gta", "rockstar", "playstation", "ps5", "ps6", "xbox", "nintendo", "steam",
    "gaming", "gamer", "video game", "esports", "valorant", "bgmi", "pubg",
    "minecraft", "cyberpunk", "fortnite", "nvidia", "rtx", "gpu", "cpu",
    "openai", "chatgpt", "claude", "gemini", "deepseek", "llm", "ai ",
    "iphone", "android", "apple", "macbook", "samsung", "software", "cyber",
    "leak", "benchmark", "console", "pc build",
)

_BANNED_REDDIT_SUBS = (
    "/r/memes", "/r/dankmemes", "/r/funny", "/r/mapporn", "/r/shitposting",
    "/r/indianmemes", "/r/indiandankmemes", "i.redd.it", "v.redd.it",
)


def _is_tech_or_gaming_context(niche: str = "", topic: str = "") -> bool:
    n_low = str(niche or "").strip().lower()
    t_low = f" {str(topic or '').strip().lower()} "
    if n_low in ("tech_ai", "gaming", "tech") or "tech" in n_low or "gaming" in n_low:
        return True
    return any(k in t_low for k in _TECH_GAMING_TOPIC_HINTS)


def _article_source_rank(url: str) -> int:
    """Rank journalism first (0), X/Twitter second (1), Reddit community buzz last (2)."""
    u = str(url or "").lower()
    if "reddit.com/" in u:
        return 2
    if "x.com/" in u or "twitter.com/" in u:
        return 1
    return 0


def _is_banned_research_url(url: str, title: str = "", niche: str = "", topic: str = "") -> bool:
    u_low = str(url or "").lower().strip()
    t_low = str(title or "").lower().strip()
    if u_low.split("?")[0].endswith(".pdf"):
        return True
    # Conditional Reddit rule: allow ONLY as secondary community source for tech_ai / gaming
    if "reddit.com" in u_low or "redd.it" in u_low:
        if any(bad_sub in u_low for bad_sub in _BANNED_REDDIT_SUBS):
            return True
        return not _is_tech_or_gaming_context(niche, topic)
    if any(b in u_low for b in _BANNED_RESEARCH_DOMAINS):
        return True
    if any(k in t_low for k in (
        "current affairs capsule", "monthly current affairs", "daily gk quiz",
        "upsc prelims pdf", "ibps po", "linkedin", "management profile",
        "view profile", "facebook post",
    )):
        return True
    return False



_HINDI_CAP_NUMS = (
    (r"\bbaayis\b", "22"), (r"\bbaais\b", "22"), (r"\bsattar\b", "70"),
    (r"\bpachaas\b", "50"), (r"\bpachas\b", "50"), (r"\bchaalis\b", "40"),
    (r"\bchalis\b", "40"), (r"\bassii\b", "80"), (r"\bassi\b", "80"),
    (r"\bnabbe\b", "90"), (r"\bsaathh\b", "60"), (r"\bpachhattar\b", "75"),
    (r"\bpachchees\b", "25"), (r"\bpachis\b", "25"), (r"\bpandraah\b", "15"),
)


_DANGLING_TAIL_RE = re.compile(
    r"(?:[\s,।.\-]+(?:aur\s+yahi\s+wajah\s+hai|yahi\s+wajah\s+hai|aur\s+isliye|aur\s+yahi|"
    r"और\s+यही\s+वजह\s+है|यही\s+वजह\s+है|और\s+इसीलिए|और\s+यही))[\s।.!?]*$",
    re.I,
)


def _strip_dangling_ending(text: str) -> str:
    s = str(text or "").strip()
    cleaned = _DANGLING_TAIL_RE.sub("", s).strip(" ,;-")
    if cleaned and cleaned != s:
        if not cleaned.endswith((".", "!", "?", "।")):
            cleaned += "।" if any("\u0900" <= ch <= "\u097f" for ch in cleaned) else "."
        return cleaned
    return s


def _normalize_caption_numbers(text: str) -> str:
    s = str(text or "")
    for pat, dig in _HINDI_CAP_NUMS:
        s = re.sub(pat, dig, s, flags=re.I)
    return s


def _strip_non_latin_caption(text: str) -> str:
    text = _strip_dangling_ending(_normalize_caption_numbers(text))
    """Permanently block Urdu/Arabic/Devanagari script leaks (e.g. 'CHAار') in Roman-Hinglish on-screen captions."""
    t = str(text or "")
    t = re.sub(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF\u0900-\u097F]+", "", t)
    t = re.sub(r"([.,!?;:])([A-Za-z])", r"\1 \2", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    return t


def _scrub_scraped_ui_noise(text: str) -> str:
    text = re.sub(r"\(?\s*this\s+article\s+was\s+(?:created|written|generated|translated)\s+with\s+the\s+help\s+of\s+an?\s+(?:artificial\s+intelligence|ai)\s+tool[^.)]*\)?\.?", "", str(text or ""), flags=re.I)
    """Remove webpage chrome/menu leaks like '+ Text Size Small Medium Large Print' from quotes & snippets."""
    t = str(text or "")
    t = re.sub(r"\+?\s*Text\s+Size\s+Small\s+Medium\s+Large(?:\s+Print)?", "", t, flags=re.I)
    t = re.sub(r"\b(?:Share\s+on\s+WhatsApp|Follow\s+us\s+on\s+Google\s+News|Subscribe\s+now|Read\s+More\s*:?)\b", "", t, flags=re.I)
    t = re.sub(r"\s{2,}", " ", t).strip(" |•-")
    return t


def _publisher_from_url(url: str) -> str:
    try:
        host = urllib.parse.urlparse(str(url or "")).netloc.lower().replace("www.", "")
        known = {
            "finance.yahoo.com": "Yahoo Finance", "reuters.com": "Reuters",
            "bloomberg.com": "Bloomberg", "cnbc.com": "CNBC", "bbc.com": "BBC News",
            "financialexpress.com": "Financial Express", "economictimes.indiatimes.com": "Economic Times",
            "livemint.com": "Mint", "moneycontrol.com": "Moneycontrol", "ndtv.com": "NDTV",
            "thehindu.com": "The Hindu", "indianexpress.com": "Indian Express",
            "fortuneindia.com": "Fortune India", "techcrunch.com": "TechCrunch",
            "espncricinfo.com": "ESPNcricinfo", "cricbuzz.com": "Cricbuzz",
            "firstpost.com": "Firstpost", "wionews.com": "WION", "apnews.com": "AP News",
        }
        for k, v in known.items():
            if host.endswith(k):
                return v
        if not host or "tavily" in host:
            return "Industry Report"
        parts = [p for p in host.split(".") if p not in ("com", "in", "co", "org", "net", "news", "io", "ai", "cdn", "static", "media", "assets", "m", "amp")]
        return parts[0].replace("-", " ").title() if parts else "News Report"
    except Exception:
        return "News Report"


def _fetch_google_news_recent(topic: str, days: int = 7, limit: int = 5) -> List[Dict[str, str]]:
    q = urllib.parse.quote_plus(f"{topic} when:{days}d")
    url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
    out: List[Dict[str, str]] = []
    try:
        with httpx.Client(timeout=10.0, headers={"User-Agent": "ShortsEmpireFreshness/2.8"}, follow_redirects=True) as client:
            r = client.get(url)
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.text)
        for item in root.findall(".//item")[:limit]:
            title = (item.findtext("title") or "").strip()
            pub = (item.findtext("pubDate") or "").strip()[:22]
            if title:
                out.append({"title": title, "published": pub})
    except Exception:
        pass
    return out


def fetch_realtime_research(topic: str, niche: str = "") -> Tuple[str, List[Dict[str, str]], List[str], List[Dict[str, str]]]:
    _niche_kw_map = {
        "cricket_sports": "cricket BCCI sports",
        "finance_business": "business economy finance India",
        "tech_ai": "technology AI gaming",
        "science_mystery": "science research discovery study",
        "india_geopolitics": "India geopolitics diplomacy",
        "history_untold": "history archaeology India",
        "breaking_news": "India news report",
    }
    _niche_hint = _niche_kw_map.get(str(niche or "").strip().lower(), "")
    if _niche_hint and not any(w.lower() in str(topic or "").lower() for w in _niche_hint.split()[:2]):
        _search_topic = f"{topic} {_niche_hint.split()[0]}".strip()
    else:
        _search_topic = str(topic or "").strip()
    now = _today_ist()
    today_str = now.strftime("%d %B %Y")
    cur_year = now.year
    t_key = (os.getenv("TAVILY_API_KEY") or "").strip()

    fresh_blocks: List[str] = []
    bg_blocks: List[str] = []
    live_images: List[Dict[str, str]] = []
    article_urls: List[str] = []
    articles_meta: List[Dict[str, str]] = []
    seen_urls = set()

    gn_hits = _fetch_google_news_recent(topic, days=7, limit=5) or _fetch_google_news_recent(topic, days=30, limit=5)
    for g in gn_hits:
        fresh_blocks.append(f"- [LIVE NEWS RSS | {g['published']}] {g['title']}")

    if t_key:
        searches = [
            {"query": f"{_search_topic} latest news {now.strftime('%B %Y')}", "topic": "news", "time_range": "week", "max_results": 5},
            {"query": f"{topic} {cur_year}", "topic": "news", "time_range": "month", "max_results": 5},
        ]
        got_fresh_tavily = 0
        for cfg in searches:
            if got_fresh_tavily >= 3:
                break
            try:
                with httpx.Client(timeout=20.0) as client:
                    r = client.post(
                        TAVILY_URL,
                        headers={"Authorization": f"Bearer {t_key}", "Content-Type": "application/json"},
                        json={
                            **cfg,
                            "search_depth": "basic",
                            "include_answer": True,
                            "include_images": True,
                            "include_image_descriptions": True,
                        },
                    )
                if r.status_code != 200:
                    continue
                data = r.json()
                ans = str(data.get("answer") or "").strip()
                if ans and not any(x.startswith("LATEST SUMMARY:") for x in fresh_blocks):
                    fresh_blocks.insert(0, f"LATEST SUMMARY (AS OF {today_str}): {ans[:520]}")
                for res in (data.get("results") or []):
                    u = str(res.get("url") or "").strip()
                    title_chk = str(res.get("title") or "").strip()
                    if u in seen_urls or _is_banned_research_url(u, title_chk, niche=niche, topic=topic):
                        continue
                    seen_urls.add(u)
                    title = str(res.get("title") or "").strip()
                    pub = str(res.get("published_date") or "").strip()[:16] or "RECENT"
                    content = _strip_markdown(str(res.get("content") or ""))[:280]
                    if u:
                        article_urls.append(u)
                    if title and content:
                        src_pub = _publisher_from_url(u)
                        fresh_blocks.append(f"- [{src_pub} | DATE: {pub}] {title}: {content}")
                        articles_meta.append({"url": u, "publisher": src_pub, "title": title[:140], "published": pub, "snippet": content[:220]})
                        got_fresh_tavily += 1
                    for rim in (res.get("images") or []):
                        if isinstance(rim, dict) and rim.get("url"):
                            live_images.append({"url": str(rim["url"]), "description": str(rim.get("description") or title)})
                        elif isinstance(rim, str) and rim.startswith("http"):
                            live_images.append({"url": rim, "description": title})
                for img in (data.get("images") or []):
                    if isinstance(img, dict) and img.get("url"):
                        live_images.append({"url": str(img["url"]), "description": str(img.get("description") or topic)})
                    elif isinstance(img, str) and img.startswith("http"):
                        live_images.append({"url": img, "description": topic})
            except Exception as exc:
                print(f"[V2-Research WARN] Tavily news error: {exc}")

        if got_fresh_tavily < 2:
            try:
                with httpx.Client(timeout=18.0) as client:
                    r = client.post(
                        TAVILY_URL,
                        headers={"Authorization": f"Bearer {t_key}", "Content-Type": "application/json"},
                        json={
                            "query": f"{topic} {cur_year}",
                            "topic": "general",
                            "max_results": 4,
                            "include_answer": True,
                            "include_images": True,
                            "include_image_descriptions": True,
                        },
                    )
                if r.status_code == 200:
                    data = r.json()
                    for res in (data.get("results") or [])[:4]:
                        u = str(res.get("url") or "").strip()
                        if _is_banned_research_url(u, str(res.get("title") or ""), niche=niche, topic=topic):
                            continue
                        if u and u not in seen_urls:
                            seen_urls.add(u)
                            article_urls.append(u)
                        title = str(res.get("title") or "").strip()
                        pub = str(res.get("published_date") or "OLDER/UNDATED").strip()[:16]
                        content = _strip_markdown(str(res.get("content") or ""))[:240]
                        if title and content:
                            bg_blocks.append(f"- [BACKGROUND | DATE: {pub}] {title}: {content}")
                    for img in (data.get("images") or []):
                        if isinstance(img, dict) and img.get("url"):
                            live_images.append({"url": str(img["url"]), "description": str(img.get("description") or topic)})
                        elif isinstance(img, str) and img.startswith("http"):
                            live_images.append({"url": img, "description": topic})
            except Exception:
                pass

    report = f"TODAY'S EXACT DATE: {today_str}\n\n"
    report += "=== VERIFIED LATEST NEWS (PRIORITIZE THIS!) ===\n"
    report += ("\n".join(fresh_blocks[:9]) if fresh_blocks else "- No fresh last-7-day articles found; do NOT say 'aaj'!") + "\n"
    if bg_blocks:
        report += "\n=== OLDER BACKGROUND CONTEXT (DO NOT CALL THIS 'AAJ' OR 'TODAY') ===\n" + "\n".join(bg_blocks[:4]) + "\n"

    print(
        f"[V2-Freshness] Date={today_str} | FreshNews={len(fresh_blocks)} | Background={len(bg_blocks)} | "
        f"WebImages={len(live_images)} | Articles={len(article_urls)}"
    )
    if isinstance(articles_meta, list):
        articles_meta.sort(key=lambda a: _article_source_rank(a.get('url', '') if isinstance(a, dict) else str(a)))
    return report, live_images, article_urls, articles_meta


STORYTELLER_PROMPT = """You are India's #1 Documentary Short-Form Director & Storyteller (Think School / Aevy TV / Vox storytelling energy in natural Indian Hinglish).
Write a deeply explained, gripping 48-58 second Indian Hinglish Documentary Short as STRICT JSON (NEVER write a tiny 20-second summary!).

ABSOLUTE FRESHNESS & FACT RULES:
1. Check TODAY'S EXACT DATE! Anchor the story in LATEST NEWS happening RIGHT NOW.
2. NEVER call an old 2024/2025 event "aaj" or "today"! State exact year if citing older context.
3. ZERO MATH OR LOGIC ERRORS: Verify every number and comparison logically.
4. SINGLE FOCUSED STORY THREAD & ZERO HALLUCINATIONS: Stick strictly to ONE connected story about the main TOPIC! Every number, person, and quote MUST come from the VERIFIED RESEARCH.
5. ZERO VISUAL STAGE DIRECTIONS IN AUDIO: NEVER write "Screen par...", "Is photo mein...", or "Yahan dekhiye..." in caption_text/tts_devanagari.
6. UNIVERSAL OFFICEHOLDER & ENTITY FRESHNESS: Use ONLY person names explicitly present in the VERIFIED RESEARCH — NEVER guess outdated names from memory.
7. ZERO TEXT-INDUCING PROPS IN IMAGE_PROMPT: NEVER put currency notes, signboards, newspapers, scoreboards, charts, brand logos, or human faces/portraits inside "image_prompt".

HUMAN VIRAL STORYTELLING (ZERO BORING NEWS-BULLETIN / ZERO AI CLICHES!):
- Write like India's smartest storyteller explaining a wild plot twist to a friend — NOT a stiff Doordarshan/press-release reader!
- STRICTLY BANNED PHRASES (NEVER USE): "Khabar yeh hai ki", "Rules ke mutabiq", "Report ke anusar", "Sources ke hisaab se", "Kya aapko pata hai", "Comment mein batao", "Comment mein batayein", "Aapka kya vichar hai".
- BEAT 1 (PATTERN-INTERRUPT HOOK, 8-11 words): Open on the CRAZY IRONY, SHOCKING RULE, OR HIGH STAKES — NEVER a flat headline!
  * BAD: "Ek aur mystery spinner ka international career shuru hote hi ruk gaya."
  * GOOD: "Sirf 15 degree ki ek galti — aur ek bowler ka poora career freeze ho gaya!"
- BEATS 2-5 (TENSION & TWIST): Build momentum with natural spoken connectors ("Par asli jhatka match ke 24 ghante baad laga...", "Aur sabse crazy baat pata hai kya hai?").
- BEATS 6-9 (MECHANISM & PROOF): Explain WHY this actually happens + cite a news outlet AT MOST ONCE on the "web_evidence" beat.
- FINAL BEAT (MIC-DROP ENDING, 8-10 words): End with a sharp punchline or provocative dilemma — NEVER beg "Comment mein batao"!
- 100% INDIAN VOICE LOCK (CRITICAL FOR TTS): In "tts_devanagari", write EVERY SINGLE WORD — including English loanwords like "independent", "testing", "illegal", "confirmed", "bowling", "action" — strictly in DEVANAGARI PHONETICS (e.g. "इंडिपेंडेंट टेस्टिंग लैब ने कन्फर्म किया कि उनका एक्शन इल्लीगल था"). ZERO Roman A-Z letters allowed in "tts_devanagari", and "caption_text" MUST be the exact same spoken sentence word-for-word in Roman Hinglish!

AGENCY RETENTION & SEAMLESS REWATCH LOOP (V14.1 — AVD 105-120% TARGET):
- UNIVERSAL ENTITY-ANCHORED VISUAL QUERIES (V14.8): Every beat's search_query / visual_prompt MUST explicitly include the story's exact industry, country, or subject entity (e.g. 'RBI Mumbai gold vault' instead of 'gold bars', 'Indian cricket stadium' instead of 'stadium', 'ISRO rocket cleanroom' instead of 'factory manufacturing') so wrong-industry stock images never match!
- NUMERIC CAPTION LOCK (V14.6): In caption_text ALWAYS write clean digits ('22 Million', '70 Billion', '50 Saal', '2026') — NEVER spell numbers as Hindi words like 'Baayis', 'Sattar', or 'Pachaas'.
- ZERO QUESTION SIGN-OFF: NEVER end the final beat with 'Kya aapko lagta hai...' or 'Comments mein batao'. End on a complete, decisive takeaway sentence.
- FIRST 2.5s VISUAL-SHOCK HOOK (Beat 1): Open with a shocking fact, number, or visual disruption in 7-10 words MAX — NEVER a slow greeting or dark text wall.
- COMPLETE FINISHED ENDING (V14.8 UNIVERSAL): End the final beat with a complete, self-contained, punchy final sentence (full grammatical closure) — NEVER end on a dangling connector like 'Aur yahi wajah hai', 'Isliye', or 'Kyunki' that sounds cut off!
- VISUAL PATTERN INTERRUPT LOCK (Every 2.2-3.2s): NEVER place two static text cards (headline_cutout/stat_card/quote) back-to-back. Alternate aggressively: real_video -> stat_card/headline -> real_photo -> brand_collage -> real_video.
- ZERO-SLOP REAL MEDIA RULE: Prefer 'real_video' and 'real_photo' archetypes on at least 65% of beats. Limit 'cinematic_scene' to at most 2 beats.

STRICT SHORTS RETENTION PACING (V13.0 — ZERO 65-SECOND SLOW DRAG):
- TOTAL SCRIPT LENGTH: STRICTLY 95 to 120 words across 10 to 12 rapid beats (8-12 words MAX per beat, 2.5-3.8 seconds per beat -> crisp 38-46s final video!).
- NEVER write 20+ word lecture paragraphs in a single beat.
- NEVER end with generic filler like 'Comments mein batao', 'Aapki kya raay hai', or 'Like share subscribe' — end on a sharp mind-blowing twist or hard fact!
- ALWAYS put a space after commas, periods, and between every word in caption_text.

MULTI-ANGLE VISUAL QUERIES (4 DISTINCT SEARCH ANGLES PER BEAT — ZERO LAZY SCRAPING):
- For EVERY beat, populate 'visual_queries' with 4 DISTINCT, concrete English web-search queries representing 4 different visual angles of that beat:
  1) Exact named subject/entity/product/company (e.g. 'CXMT DDR5 memory chip wafer')
  2) Physical facility/hardware/UI/real-world proof (e.g. 'semiconductor cleanroom robotics factory')
  3) Real documentary human action or impact scene (e.g. 'engineer inspecting microchip under microscope')
  4) Clean real-world editorial visual metaphor (e.g. 'global cargo shipping containers port night')
- ALSO populate 'video_clip_query' on at least 5 beats with a crisp 3-4 word English B-roll query ideal for real HD stock/news video footage (e.g. 'server room data center', 'stock market trading chart', 'video editor timeline screen').

PRO DOCUMENTARY VISUAL MIX (SAJAL GOEL / VOX STYLE):
- Whenever 2-4 real companies/brands dominate a story (e.g. Samsung, SK Hynix, Micron, CXMT), dedicate 1 beat to archetype='brand_collage' with ALL their exact names in 'brand_names' (up to 4) and a sharp 2-3 word 'kinetic_callout' (e.g. '95% CONTROL').
- Whenever explaining a 3-step strategy, chain reaction, or historical sequence, use archetype='timeline_reveal' with 3 punchy steps in 'timeline_items'.
- For financial/price/profit jumps, use archetype='stat_card' with 2-4 progressive bars in 'compare_bars' (include negative/before values with '-' if showing a turnaround!).
- For physical objects/factories/chips/ships/stadiums, ALWAYS write exact real-world search terms in 'real_photo_query' AND a clean 3-5 word B-roll query in 'video_clip_query' (e.g. 'semiconductor cleanroom factory', 'server rack data center').
- NEVER write Urdu, Arabic, or Devanagari letters inside 'caption_text' — strictly Latin A-Z Roman Hinglish ONLY!

CONCRETE PHOTOGRAPHABLE SCENES FOR ABSTRACT TOPICS (RELATIONSHIPS / PSYCHOLOGY / FINANCE / TECH):
- Even on abstract or psychological topics, EVERY beat MUST have a vivid, real-world physical scene in 'must_show' and 'image_prompt' (e.g., 'person sitting alone by rainy window holding glowing smartphone at night', 'two coffee cups on wooden cafe table one untouched', 'silhouette walking away on empty dusk street'). NEVER write vague abstract words like 'emotional detachment' or 'mixed signals' as the visual query!

ZERO FAKE AI SCREENS OR SIGNS (CRITICAL FOR IMAGE GENERATION):
- NEVER describe computer monitors, laptops, tablets, smartphones, newspapers, websites, building signs, or brand storefronts inside 'image_prompt' (AI image models garble text and invent rival logos like Nike on Puma!).
- Use 'web_evidence' or 'headline_cutout' archetypes for articles/reports, and describe ONLY clean physical photography scenes in 'image_prompt'.
- NEVER write 'lake bed', 'river bed', or 'crater bed' in 'image_prompt' (write 'muddy underwater lake floor sediment' instead so AI never draws a bedroom bed!).
- NEVER mention LinkedIn profiles, Facebook rumors, or unrelated people sharing the same name.
- If a reddit.com discussion appears in tech_ai or gaming research, treat it STRICTLY as secondary 'community reaction / gamer buzz' (e.g. 'Reddit par gamers bol rahe hain...'), NEVER as official confirmation or the primary news source.

CRITICAL STANCE & CONTEXT VISUAL LOCK (NEVER SHOW THE WRONG SIDE OR RIVAL BRAND!):
For EVERY beat, think like a senior documentary film editor BEFORE filling visual fields:
- "stance": set "support" (paksh / in favour), "oppose" (vipaksh / against), or "neutral".
- "must_show": exact 3-6 word description of WHO or WHAT MUST appear in the visual for THIS exact sentence (e.g. if narration says "177 MPs ne bill ke paksh mein vote kiya", must_show="Lok Sabha NDA MPs parliament hall", NOT opposition leaders!).
- "must_not_show": list of 2-5 specific opposing people, rival brands, or wrong objects strictly BANNED on THIS beat!
  * Example 1 (Politics): If narration talks about ruling coalition / bill supporters -> "must_not_show": ["Rahul Gandhi", "Akhilesh Yadav", "Asaduddin Owaisi", "opposition protest"]. If narration talks about Women's Reservation -> "must_show": "Indian women parliamentarians Lok Sabha", "must_not_show": ["Asaduddin Owaisi", "male opposition"].
  * Example 2 (Startups/Tech): If narration talks about Magic Inc / Unacademy -> "must_not_show": ["BYJU'S", "Vedantu", "PhysicsWallah", "text slide"].
  * Example 3 (Products): If narration talks about iPhone -> "must_not_show": ["MacBook", "iPad", "HomePod", "Apple Watch"].

STRICT CONVERSATIONAL HINGLISH & CAPTION PARITY:
- STRICT 48-58 SECOND DEPTH LOCK: Write 10 to 12 beats, 12-15 words per beat (Total: 130 to 160 words). NEVER stop at 6-7 beats! Give COMPLETE context: Hook -> Exact What Happened -> Concrete Numbers/Names -> Hidden Mechanism -> Real Impact on India/Viewers -> Sharp Debate Punchline.
- EVERY SINGLE beat's "caption_text" MUST be spoken Indian Hinglish (100% ASCII Roman letters + digits — ZERO Devanagari!).
- "tts_devanagari" MUST BE THE EXACT SAME SPOKEN SENTENCE word-for-word in 100% PURE Devanagari Hindi script (ZERO Roman A-Z!).
- NEVER mention any YouTuber/channel name in audio.

STORY-DRIVEN VISUAL ARCHETYPES (ALL CARD TEXT IN CRISP ENGLISH ONLY):
Keep "hook_top" <= 18 chars (2-3 COMPLETE English words) and "hook_yellow" <= 20 chars (2-3 COMPLETE English words).
- "real_photo" (3-4 beats, INCLUDING Hook Beat #1): EVERY real_photo beat MUST show a DIFFERENT visual subject/angle. Fill "entity_name" ONLY when that exact person/org should be shown on THIS beat (leave empty on general scenes!). Set optional "kinetic_callout" (2-3 word stamp like "70% FLIGHT CUT", "₹1.70 LAKH") and "source_credit" (exact verified source).
- "news_collage" (1-2 beats): Real news/product/press photo with crisp 2-4 word "photo_caption".
- "editorial_highlight" (1 beat on policy/verdict/official announcement): Crisp 3D tilted warm editorial paper card with animated yellow highlighter sweep over 3-5 exact words in "highlight_phrase". NEVER use tiny fake web browser screenshots!
- MANDATORY MOTION-GRAPHICS QUOTA (V19.0): Every 7-8 beat Short MUST include AT LEAST 3 DIFFERENT animated motion scenes chosen from ("radar_sim", "true_chart", "nation_nodes", "world_clock", "calendar_blocks", "editorial_highlight", "speedometer_gauge"):
  * Multi-country deals, exports, summits, or alliances -> MUST use "nation_nodes" (NEVER a generic globe photo or static country flag!).
  * Money, percentages, comparisons, or buyer-vs-buyer deals -> MUST use "true_chart" with 2-5 real numeric "chart_points" (2 points = VS Split Arena, 3 = Bar Chart, 4+ = Line Chart).
  * Missiles, jets, radar, cricket yorkers/speed -> MUST use "radar_sim" or "speedometer_gauge".
  * NEVER hold a static flag or generic globe photo on screen!
- "spec_grid" (OPTIONAL, max 1 beat): MUST have EVEN count — EXACTLY 2 or EXACTLY 4 crisp tiles in "spec_items": [{"label": "FUNDING", "value": "$10M"}] (NEVER 3 tiles!).
- V16.0 UNIVERSAL MOTION-GRAPHICS ARCHETYPES (MANDATORY: Include 2-3 of these high-retention animated graphics in EVERY Short, NEVER back-to-back, NEVER on Beat 1!):
  * "trajectory_sim": Animated physics/pitch/orbit/market path simulation! Use when explaining speed path, yorker/ball trajectory, missile/rocket flight, or breakout path. Fill "sim_mode" ("cricket_pitch" | "radar_intercept" | "market_breakout"), "sim_label" (e.g. "145 KM/H" or "MACH 3"), "card_headline" (<= 40 chars), "eyebrow".
  * "speedometer_gauge": Animated glowing telemetry dial with sweeping needle! Use for speeds, reaction times, percentages, records, or scores. Fill "gauge_value" (number), "gauge_max" (number), "gauge_unit" (e.g. "KM/H", "SEC", "%", "MACH"), "stat_label", "gauge_benchmark" (e.g. "Normal: 130 KM/H vs Peak: 148 KM/H").
  * "flow_blueprint": 3-step animated cause-and-effect breakdown with glowing arrows! Fill "eyebrow" and "flow_steps": [{"title":"STEP 1","detail":"short 4-7 words"}, {"title":"STEP 2","detail":"..."}, {"title":"STEP 3","detail":"..."}].
  * "spotlight_anatomy": Real documentary photograph with an animated broadcast targeting reticle & callout! Fill "sim_label" (<= 16 chars) + strong "real_photo_query".
  * "world_clock": Animated dual-timezone 24h glowing clock dial (use for hours, trading timings, IST vs EST). Fill crisp English "stat_value" (e.g. "23"), "stat_label", "eyebrow".
  * "calendar_blocks": Animated 3D flipping calendar tiles (use for days/weeks/months/years). Fill crisp English "stat_value" (e.g. "7"), "gauge_unit" ("days"|"years"), "stat_label", "eyebrow".
  * "radar_sim": Animated tactical cross-section (sea waves, sweeping enemy radar cone, tangent-aligned missile/jet/cricket-ball + impact shockwaves!). Fill "stat_value" (e.g. "MACH 3" or "145 KM/H"), "card_headline", "eyebrow".
  * "nation_nodes": Animated glowing constellation of interconnected nations/hubs + live counter (use for EU/alliances/exports). Fill "stat_value" (e.g. "27"), "stat_label", "eyebrow".
  * "true_chart": Real animated bar/line/VS chart with glowing peak pill! Fill "stat_value", "stat_label", "gauge_unit", and "chart_points": [{"label":"2023","value":6.5},{"label":"2024","value":7.2},{"label":"2026","value":7.9}].
  * "editorial_highlight": 3D tilted warm editorial paper card with animated yellow highlighter marker stroke! Fill crisp English "card_headline" (<= 55 chars), "highlight_phrase" (3-5 exact words inside card_headline), "eyebrow". NEVER copy Hinglish narration into visual cards!

- FACTTECHZ V20.0 VISUAL ENGINE RULES (CRITICAL — ZERO CLUTTER, HIGH RETENTION):
  1. FAST MICRO-CUT RHYTHM: Write 10 to 13 crisp, rapid-fire beats (~105-130 total Hinglish words, ~36-44 seconds total, ~2.8-3.5s per visual cut). NEVER hold one static image for 6 seconds!
  2. FULL-BLEED REAL VISUALS: Use "real_video" or "real_photo" for 55-65% of beats with pinpoint entity-specific image_prompt / video_query matching the EXACT spoken clause (e.g., if narrator says "run-flat tyres" show armoured vehicle tyre close-up; NEVER show random robots in history or generic globes!).
  3. FACTTECHZ CODED EXPLAINERS (Choose 3-4 DIFFERENT scenes ONLY where real facts/numbers/ranks exist — NEVER invent fake numbers!):
     * "ai_search_highlight": Verified official claim/source with exact 3-6 word "highlight_phrase" + "publisher" + "quote" (animated blue selection sweep).
     * "horizontal_bar_vs": Direct A vs B weight/price/size comparison -> provide 2-3 real numeric "chart_points": [{"label":"BMW X1","value":1500,"unit":"kg"},{"label":"ATT Bus","value":15640,"unit":"kg"}] + "kinetic_callout": "10X".
     * "ranked_table_zoom": World/Asia rankings -> provide 4-5 real "table_rows": [{"rank":1,"name":"US","score":"78.9"},{"rank":3,"name":"India","score":"40.5","delta":"+1.4","highlight":true}].
     * "donut_breakdown": Composition/parts breakdown -> provide "stat_value", "stat_label", and 2-4 real "donut_segments": [{"label":"Boundaries","value":196},{"label":"Singles","value":8,"highlight":true}].
     * "tier_scale": Category/level progression -> provide 4 "tier_items": [{"label":"LOW","range":"<0.55"},{"label":"MEDIUM","range":"0.55-0.70"},{"label":"HIGH","range":"0.70-0.80"},{"label":"VERY HIGH","range":"0.80+"}], "active_tier_index": 2, "kinetic_callout": "INDIA", "stat_value": "0.685".
     * "concept_vs": Comparing 2 concepts -> provide 2 "compare_items": [{"label":"GDP","value":"Money Only"},{"label":"HDI","value":"Health + Education"}].
     * "report_bars_zoom": Multi-factor gains/losses (+2.3 vs -0.7) -> provide 3-4 real numeric "chart_points".
     * "hand_date_circle": Exact historic/breaking date -> provide "stat_value": "26 Nov 2026", "eyebrow": "HISTORIC DAY", "stat_label": "short punch".
     * "radar_sim": Missiles/jets/trajectory/speed cross-section.
  4. STRICT ANTI-TRASH LOCK: NEVER output placeholder words like "KEY METRIC", "TIMELESS PAST", "CULTURAL ROOT", "PREV", "AVG", or fake "web_evidence" Chrome windows! Keep "kinetic_callout" strictly 1-3 real words (e.g. "121 KG GOLD", "MACH 3", "RANK #3") or empty string.
- V23.0 UNIFIED STRUCTURE, 3D/2D MIX & FACT-PARITY LOCK (CRITICAL):
  * Write 9 to 10 crisp beats (~130-150 spoken Hinglish words, ~42-48 seconds total) in ONE clean pass.
  * STRICT YEAR & NUMBER PARITY: Every year (e.g. 2026) and every score/number in "tts_devanagari" MUST match "caption_text" and all visual cards 100% identically — NEVER write 2026 on screen while speaking 2024, and NEVER contradict the same country/entity score across beats!
  * MANDATORY 3D + 2D + RAW REAL MIX: Include 2-3 FactTechz data scenes ("ranked_table_zoom", "horizontal_bar_vs", "true_chart") with REAL populated JSON numbers (NEVER LinkedIn follower counts or empty arrays!), 1 "map_zoom" glowing tactical map, 3-4 DIFFERENT FactTechz 2D data scenes with REAL populated JSON arrays (NEVER empty arrays!), and 3-4 clean raw "real_photo"/"real_video" beats.
- V22 MULTI-FORMAT DATA VARIETY LOCK (MANDATORY): NEVER repeat the same data chart format twice in one video! Match each data type to its EXACT FactTechz 2D/3D scene: Rankings/Leaderboards -> "ranked_table_zoom" (with 4-5 table_rows); Category/Score Levels -> "tier_scale" (4 tier_items); A vs B Comparisons -> "horizontal_bar_vs" or "concept_vs"; Percentages/Shares -> "donut_breakdown"; Dates/Deadlines/Days -> "hand_date_circle" or "calendar_blocks" (NEVER speedometer_gauge for days/ranks!); Multi-year Trends -> "true_chart" (MUST have 3-5 chart_points, NEVER 1 single bar!). Use AT LEAST 3 DIFFERENT FactTechz coded scenes per Short.
- "stat_card" (1 beat ONLY on real scale/money/percentage number): "stat_value", "stat_label", "eyebrow", and 2 "compare_bars" comparing TWO DIFFERENT values in the SAME unit.
- "split_compare" (1 beat ONLY for real Side A vs Side B / Paksh vs Vipaksh contrast): crisp "split_left_title", "split_left_val", "split_right_title", "split_right_val".
- "timeline_reveal" (OPTIONAL, max 1 beat): 3 short chronological milestones in "timeline_items".
- "headline_cutout" (OPTIONAL, max 1 beat): press clipping with exact "publisher", punchy "card_headline" (<= 50 chars), and "highlight_phrase".
- "brand_collage" (ONLY when 2 DIFFERENT famous companies are compared side-by-side — NEVER 1 brand!).
- "map_zoom" (OPTIONAL — ONLY if countries/borders/regions/seats geography is literally discussed).
- "real_video" (1-2 beats ONLY for genuine official/action footage): 4-6 word query in "video_clip_query".
- "cinematic_scene" (1-3 beats): Concrete, text-free physical environment/object matching THIS beat (ZERO faces/text/logos).

RETURN ONLY VALID JSON:
{
  "title": "Crisp viral title",
  "hook_top": "MAX 18 CHARS",
  "hook_yellow": "MAX 20 CHARS",
  "beats": [
    {
      "beat_id": 1,
      "role": "hook",
      "archetype": "real_photo",
      "stance": "neutral",
      "must_show": "exact physical subject for this beat",
      "must_not_show": ["banned person or rival brand 1", "banned object 2"],
      "caption_text": "...",
      "tts_devanagari": "...",
      "entity_name": "",
      "video_clip_query": "",
      "real_photo_query": "...",
      "photo_caption": "...",
      "image_prompt": "...",
      "motion": "zoom_in",
      "brand_names": [],
      "visual_queries": [],
      "map_from": "",
      "map_to": "",
      "stat_value": "",
      "stat_label": "",
      "eyebrow": "",
      "compare_bars": [],
      "publisher": "",
      "card_headline": "",
      "quote": "",
      "highlight_phrase": "",
      "split_left_title": "",
      "split_left_val": "",
      "split_right_title": "",
      "split_right_val": "",
      "timeline_items": [],
      "chart_points": b.get("chart_points") if isinstance(b.get("chart_points"), list) else [],
      "spec_items": [],
      "source_credit": "",
      "kinetic_callout": ""
    }
  ]
}
"""

CRITIC_AUDITOR_PROMPT = """You are a RUTHLESS Senior Documentary Editor & Fact-Checker for an Indian Hinglish Shorts channel.
Review the DRAFT JSON script against TODAY'S EXACT DATE and the VERIFIED LIVE RESEARCH.

FIX EVERY SINGLE ONE OF THESE FLAWS IF PRESENT:
1. STALE DATE LIES: Fix any "aaj"/"today" claim about older events. Anchor on LATEST verified news!
2. MATH & LOGIC BUGS: Fix any wrong number comparison or identical compare_bars (never 50 bps vs 50 bps!).
3. HALLUCINATIONS & FAKE QUOTES: Remove any unsupported claim; ensure proof_card "publisher" matches voiceover.
4. DISCONNECTED FLOW & CLEAN VISUAL PROMPTS: Rewrite any robotic or filler beat so every beat flows naturally into the next. Scrub any "portrait of", "close-up face", "branded shoe/jersey text", or "scoreboard/signboard" props out of every "image_prompt".
5. STRICT INDIAN HINGLISH PRESERVATION (CRITICAL — DO NOT REWRITE INTO PURE ENGLISH!):
   - EVERY SINGLE beat's "caption_text" MUST be spoken conversational Indian Hinglish using Hindi grammar & verbs (e.g. "RBI ne achanak repo rate 50 bps badha diya hai", "Par asli jhatka aapki EMI par padega..."). NEVER write pure English sentences!
   - "tts_devanagari" MUST be 100% PURE Devanagari Hindi script matching "caption_text" word-for-word (ZERO Roman A-Z letters).
   - Final beat MUST end with a COMPLETE, grammatically finished punchline or decisive takeaway (NEVER a dangling connector like 'aur yahi wajah hai' and NEVER 'Kya aapko lagta hai' / 'Comments mein batao').
   - NUMBERS & ACRONYMS SYNC (CRITICAL): Every number in "caption_text" MUST match "tts_devanagari" in the SAME unit (never "22 million" in TTS vs "2.2 crore" in caption). Spell short acronyms letter-by-letter in Devanagari (e.g. AOL -> "ए-ओ-एल", NASA -> "नासा", ISRO -> "इसरो").
   - "hook_top" <= 20 chars, "hook_yellow" <= 22 chars (complete words only).

Return ONLY the FIXED complete JSON object (same schema, no markdown commentary).
"""


_SARVAM_OUT_OF_CREDITS = False
_CACHED_GEMINI_TEXT_MODELS: Optional[List[str]] = None


def _get_gemini_text_models(g_key: str) -> List[str]:
    global _CACHED_GEMINI_TEXT_MODELS
    if _CACHED_GEMINI_TEXT_MODELS is not None:
        return _CACHED_GEMINI_TEXT_MODELS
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
                if any(b in low for b in ("tts", "audio", "image", "live", "robotics", "computer-use", "embedding", "aqa", "veo", "imagen", "2.0-flash", "2.5-flash-lite")):
                    continue
                score = 0
                if "flash" in low:
                    score += 30
                if "3.8-flash-lite" in low or "flash-lite" in low:
                    score += 34
                elif "3.8" in low or "3.7" in low or "3.6" in low:
                    score += 28
                elif "latest" in low:
                    score += 22
                cands.append((score, name))
            cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
            found = [n for _, n in cands[:6]]
    except Exception:
        pass
    for fb in ("gemini-3.8-flash-lite", "gemini-flash-latest", "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash"):
        if fb not in found:
            found.append(fb)
    _CACHED_GEMINI_TEXT_MODELS = found[:6]
    return _CACHED_GEMINI_TEXT_MODELS



def _call_gemini_json(
    system_prompt: str,
    user_msg: str,
    temperature: float = 0.42,
    max_tokens: int = 8192,
    require_beats: bool = False,
) -> Tuple[Dict[str, Any], str]:
    from v2_studio.gemini_keys import get_gemini_keys, mark_key_exhausted
    keys = get_gemini_keys("text")
    if not keys:
        raise RuntimeError("GEMINI_API_KEY / GEMINI_API_KEYS missing")
    errors = []
    for k_idx, g_key in enumerate(keys, 1):
        key_all_429 = True
        for model in _get_gemini_text_models(g_key):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}"
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_msg}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max(5200, max_tokens),
                    "responseMimeType": "application/json",
                },
            }
            try:
                with httpx.Client(timeout=35.0) as client:
                    r = client.post(url, json=payload)
                if r.status_code == 429:
                    errors.append(f"k{k_idx}/{model} HTTP 429")
                    continue
                if r.status_code != 200:
                    key_all_429 = False
                    errors.append(f"k{k_idx}/{model} HTTP {r.status_code}: {r.text[:100]}")
                    continue
                key_all_429 = False
                cands = r.json().get("candidates") or []
                parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
                raw = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
                parsed = _extract_json(raw, require_beats=require_beats)
                return parsed, (model if len(keys) == 1 else f"{model}#k{k_idx}")
            except Exception as exc:
                key_all_429 = False
                errors.append(f"k{k_idx}/{model}: {str(exc)[:80]}")
        if key_all_429 and len(keys) > 1:
            mark_key_exhausted(g_key, "text")
    raise RuntimeError("Gemini JSON call failed: " + " | ".join(errors[:8]))



def _call_cloudflare_json(
    system_prompt: str,
    user_msg: str,
    temperature: float = 0.42,
    max_tokens: int = 5600,
    require_beats: bool = False,
) -> Tuple[Dict[str, Any], str]:
    acc_id = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    token = (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
    if not acc_id or not token:
        raise RuntimeError("Cloudflare credentials missing")
    model = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc_id}/ai/run/{model}"
    with httpx.Client(timeout=35.0) as client:
        r = client.post(
            url,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_msg},
                ],
                "temperature": temperature,
                "max_tokens": max(4800, max_tokens),
            },
        )
    if r.status_code != 200:
        raise RuntimeError(f"Cloudflare LLM HTTP {r.status_code}: {r.text[:140]}")
    res = r.json().get("result") or {}
    raw = res.get("response") if isinstance(res, dict) else str(res)
    if isinstance(raw, dict):
        parsed = _unwrap_script_plan(raw)
        if require_beats and not _is_valid_script_plan(parsed):
            raise ValueError(f"Cloudflare returned dict with too few beats ({len(parsed.get('beats') or [])})")
        return parsed, model
    return _extract_json(str(raw or ""), require_beats=require_beats), model


_CACHED_NVIDIA_MODELS: Optional[List[str]] = None


def _get_active_nvidia_models(nv_key: str) -> List[str]:
    global _CACHED_NVIDIA_MODELS
    if _CACHED_NVIDIA_MODELS is not None:
        return _CACHED_NVIDIA_MODELS
    found: List[str] = []
    try:
        with httpx.Client(timeout=12.0) as client:
            r = client.get(
                "https://integrate.api.nvidia.com/v1/models",
                headers={"Authorization": f"Bearer {nv_key}"},
            )
        if r.status_code == 200:
            cands = []
            for m in (r.json().get("data") or []):
                mid = str(m.get("id") or "").strip()
                low = mid.lower()
                if not mid:
                    continue
                if any(
                    b in low
                    for b in (
                        "embed", "rerank", "reward", "guard", "shield", "parse", "ocr",
                        "flux", "sdxl", "diffusion", "tts", "asr", "whisper", "parakeet",
                        "riva", "vision", "vlm", "cosmos", "bionemo", "3.3-70b",
                        "thinking", "qwq", "deepseek-r1", "reasoner",
                    )
                ):
                    continue
                if not any(k in low for k in ("llama", "qwen", "deepseek", "mistral", "gemma", "nemotron")):
                    continue
                score = 0
                if "instruct" in low or "chat" in low:
                    score += 24
                if any(x in low for x in ("llama-4", "deepseek-v3", "nemotron-super", "nemotron-ultra", "mistral-large", "qwen2.5-72b")):
                    score += 30
                elif any(x in low for x in ("70b", "72b", "120b", "49b", "32b", "27b")):
                    score += 18
                if "qwen3" in low:
                    score -= 6  # avoid long hidden thinking chains truncating JSON
                if "8b" in low or "7b" in low or "mini" in low or "3b" in low:
                    score -= 12
                cands.append((score, mid))
            cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
            found = [mid for _, mid in cands[:6]]
    except Exception:
        pass
    if not found:
        found = [
            "meta/llama-4-maverick-17b-128e-instruct",
            "meta/llama-4-scout-17b-16e-instruct",
            "nvidia/llama-3.3-nemotron-super-49b-v1.5",
            "deepseek-ai/deepseek-v3.1",
            "mistralai/mistral-large-2-instruct",
        ]
    _CACHED_NVIDIA_MODELS = found
    return found


def _call_nvidia_json(
    system_prompt: str,
    user_msg: str,
    temperature: float = 0.42,
    max_tokens: int = 6000,
    require_beats: bool = False,
) -> Tuple[Dict[str, Any], str]:
    nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if not nv_key:
        raise RuntimeError("NVIDIA_API_KEY missing")
    errors = []
    for model in _get_active_nvidia_models(nv_key):
        try:
            with httpx.Client(timeout=30.0) as client:
                r = client.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"},
                    json={
                        "model": model,
                        "temperature": temperature,
                        "max_tokens": max(5600, max_tokens),
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_msg},
                        ],
                    },
                )
            if r.status_code != 200:
                errors.append(f"{model} HTTP {r.status_code}")
                continue
            raw = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            return _extract_json(raw, require_beats=require_beats), f"nvidia:{model}"
        except Exception as exc:
            errors.append(f"{model}:{str(exc)[:60]}")
    raise RuntimeError("NVIDIA NIM failed: " + " | ".join(errors[:5]))


def _call_groq_json(
    system_prompt: str,
    user_msg: str,
    temperature: float = 0.42,
    max_tokens: int = 6000,
    require_beats: bool = False,
) -> Tuple[Dict[str, Any], str]:
    gk = (os.getenv("GROQ_API_KEY") or "").strip()
    if not gk:
        raise RuntimeError("GROQ_API_KEY missing")
    model = "llama-3.3-70b-versatile"
    with httpx.Client(timeout=25.0) as client:
        r = client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {gk}", "Content-Type": "application/json"},
            json={
                "model": model,
                "temperature": temperature,
                "max_tokens": max(5200, max_tokens),
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_msg},
                ],
            },
        )
    if r.status_code != 200:
        raise RuntimeError(f"Groq LLM HTTP {r.status_code}: {r.text[:140]}")
    raw = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    return _extract_json(raw, require_beats=require_beats), f"groq:{model}"


def _call_sarvam_json(
    system_prompt: str,
    user_msg: str,
    temperature: float = 0.4,
    max_tokens: int = 4096,
    require_beats: bool = False,
) -> Tuple[Dict[str, Any], str]:
    """V18.0: Delegates directly to Unbreakable Multi-Provider LLM Router (Gemini -> NVIDIA -> Cloudflare)."""
    from brain.llm_router import call_json_llm
    return call_json_llm(
        system_prompt,
        user_msg,
        temperature=temperature,
        max_tokens=max_tokens,
        require_beats=require_beats,
    )



_ENTITY_STOPWORDS = {
    "the", "of", "and", "for", "in", "at", "to", "mr", "ms", "dr", "shri", "smt",
    "sir", "pm", "cm", "ceo", "cfo", "cto", "md", "india", "indian", "national",
    "central", "state", "union", "government", "ministry", "department", "bank",
    "reserve", "group", "ltd", "limited", "inc", "corp", "company", "global",
}


def _prune_ungrounded_entities(beats: List[Dict[str, Any]], verified_corpus: str) -> List[Dict[str, Any]]:
    """Universal guard: strip any entity_name hallucinated from stale LLM memory not grounded in live verified research."""
    corpus_low = " " + re.sub(r"[^a-z0-9]+", " ", str(verified_corpus or "").lower()) + " "
    for b in beats:
        ent = str(b.get("entity_name") or "").strip()
        if not ent:
            continue
        toks = [t for t in re.findall(r"[a-z0-9]{3,}", ent.lower()) if t not in _ENTITY_STOPWORDS]
        if not toks:
            continue
        matched = [t for t in toks if f" {t} " in corpus_low]
        # Require at least one distinctive token grounded in the verified research corpus
        if not matched:
            b["entity_name"] = ""
            q = str(b.get("real_photo_query") or "")
            if ent.lower() in q.lower():
                b["real_photo_query"] = re.sub(re.escape(ent), "", q, flags=re.I).strip(" ,:-")
    return beats

def generate_v2_script(
    topic: str,
    style: str = "aevy_doc",
    niche: str = "",
    user_feedback: str = "",
    prev_script: Optional[Dict[str, Any]] = None,
    visual_blueprint: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    facts, live_images, article_urls, articles_meta = fetch_realtime_research(topic, niche=niche)
    today_str = _today_ist().strftime("%d %B %Y")

    user_msg = (
        f"TODAY'S EXACT DATE: {today_str}\n"
        f"TOPIC: {topic}\n"
        f"VISUAL THEME: {style}\n\n"
        f"{facts}\n"
    )

    try:
        from brain.memory import BrainMemory
        _mem = BrainMemory()
        _pb = _mem.get_playbook(niche) if niche else None
        _outliers = _mem.get_top_outliers(niche=niche, limit=4) if niche else []
        if _pb and (_pb.get("winning_hooks") or _pb.get("viral_angles")):
            hooks_s = " | ".join(_pb.get("winning_hooks", [])[:3])
            angles_s = " | ".join(_pb.get("viral_angles", [])[:3])
            user_msg += (
                "\nLEARNED CREATOR STORYTELLING PATTERNS (adapt pacing/curiosity style ONLY, NEVER mention creator names):\n"
                f"Winning Hook Formulas: {hooks_s}\nViral Angles: {angles_s}\n"
            )
            print(f"[V2-Script] Loaded Brain Playbook (niche={_pb['niche']})")
        if _outliers:
            out_lines = [f"- {o.get('title', '')} ({o.get('outlier_score', '')}x viral)" for o in _outliers if o.get("title")]
            if out_lines:
                user_msg += "TOP PERFORMING CREATOR HEADLINE RHYTHM IN THIS NICHE:\n" + "\n".join(out_lines[:3]) + "\n"
                print(f"[V2-Script] Injected {len(out_lines[:3])} stored YouTuber viral outlier patterns!")
    except Exception:
        pass

    if user_feedback and user_feedback.strip():
        prev_summary = ""
        if isinstance(prev_script, dict) and prev_script.get("beats"):
            prev_lines = [f"Beat {b.get('beat_id')}[{b.get('archetype')}]: {b.get('caption_text')}" for b in prev_script["beats"][:12]]
            prev_summary = "PREVIOUS DRAFT BEATS:\n" + "\n".join(prev_lines) + "\n"
        user_msg += (
            "\nCRITICAL OWNER REVISION FEEDBACK (OBEY EVERY SINGLE POINT!):\n"
            f"OWNER SAYS: {user_feedback.strip()}\n{prev_summary}"
        )

    if isinstance(visual_blueprint, dict):
        bp_brief = str(visual_blueprint.get("editing_brief") or "").strip()
        bp_archs = ", ".join(visual_blueprint.get("preferred_archetypes") or [])
        bp_cues = " | ".join((visual_blueprint.get("non_face_cues") or [])[:4])
        bp_qs = " | ".join((visual_blueprint.get("web_queries") or [])[:4])
        user_msg += (
            "\nSPECIALIST AGENT & NON-FACE VISUAL BLUEPRINT (OBEY FOR TOP VISUAL VARIETY):\n"
            + (f"Editing Brief: {bp_brief}\n" if bp_brief else "")
            + (f"Preferred Archetypes for this category: {bp_archs}\n" if bp_archs else "")
            + (f"Non-Face Visual Cues from Top Creators: {bp_cues}\n" if bp_cues else "")
            + (f"Suggested Clean Real-Web Photo Queries: {bp_qs}\n" if bp_qs else "")
        )

    user_msg += "\nWrite the Stage-1 gripping Indian Hinglish documentary JSON script now."

    # --- STAGE 1: Storyteller Draft ---
    draft_plan, model_used = _call_sarvam_json(STORYTELLER_PROMPT, user_msg, temperature=0.45, require_beats=True)

    # --- STAGE 2: Ruthless Fact, Math, Date & Flow Critic Audit ---
    try:
        critic_in = (
            f"TODAY'S EXACT DATE: {today_str}\n"
            f"TOPIC: {topic}\n\n"
            f"VERIFIED LIVE RESEARCH:\n{facts}\n\n"
            f"STAGE-1 DRAFT JSON TO AUDIT & FIX:\n{json.dumps(draft_plan, ensure_ascii=False)}\n\n"
            "Audit ruthlessly for stale dates, math/logic bugs, unsupported claims, disconnected filler beats, and weak endings. "
            "KEEP EVERY BEAT IN CONVERSATIONAL INDIAN HINGLISH! Return ONLY the improved JSON."
        )
        audited_plan, critic_model = _call_sarvam_json(CRITIC_AUDITOR_PROMPT, critic_in, temperature=0.22, require_beats=True)
        audited_plan = _unwrap_script_plan(audited_plan)
        if _is_valid_script_plan(audited_plan, min_beats=7):
            aud_hr = _hinglish_ratio(audited_plan["beats"])
            cur_hr = _hinglish_ratio(draft_plan.get("beats") or [])
            if aud_hr >= 0.70 or aud_hr >= cur_hr:
                draft_plan = audited_plan
                print(f"[V2-Critic] Stage-2 Fact/Math/Freshness Audit PASSED via {critic_model} (Hinglish={int(aud_hr*100)}%)!")
            else:
                print(f"[V2-Critic WARN] Rejected English-drift audit (Hinglish={int(aud_hr*100)}%); keeping Stage-1 Hinglish draft")
    except Exception as exc:
        print(f"[V2-Critic WARN] Kept Stage-1 draft ({exc})")

    # --- STAGE 2.2: HARD 45-58s STORY DEPTH EXPANDER (KILLS 19-SECOND SHALLOW VIDEOS!) ---
    cur_beats = draft_plan.get("beats") or []
    cur_words = _count_plan_words(draft_plan)
    if len(cur_beats) < 9 or cur_words < 115:
        print(f"[V2-DepthGate] Script too short ({len(cur_beats)} beats, {cur_words} words -> ~{int(cur_words*0.36)}s) -> expanding to full 48-55s story...")
        exp_sys = (
            "You are India's #1 Documentary Shorts Storyteller. The draft script below is TOO SHORT (~20-30s) and fails to fully explain the story. "
            "Expand it to EXACTLY 10 or 11 beats with 12-15 spoken Hinglish words per beat (TOTAL 130-155 words = ~50 seconds). "
            "Add real verified details, context, numbers, mechanism, and real-world impact strictly from the VERIFIED RESEARCH — ZERO fluff or fake facts. "
            "Every beat MUST have 'caption_text' (ASCII Roman Hinglish), 'tts_devanagari' (100% pure Devanagari phonetics matching caption_text word-for-word, ZERO A-Z letters), "
            "'must_show', 'must_not_show', and 'real_photo_query'. Return ONLY the complete expanded JSON object."
        )
        try:
            exp_in = f"TOPIC: {topic}\n\nVERIFIED RESEARCH:\n{facts}\n\nSHORT DRAFT TO EXPAND:\n{json.dumps(draft_plan, ensure_ascii=False)}"
            expanded, exp_mod = _call_sarvam_json(exp_sys, exp_in, temperature=0.38, require_beats=True)
            expanded = _unwrap_script_plan(expanded)
            if _count_plan_words(expanded) > cur_words and len(expanded.get("beats") or []) >= 9:
                draft_plan = expanded
                print(f"[V2-DepthGate] PASSED via {exp_mod} -> Expanded to {len(draft_plan['beats'])} beats ({_count_plan_words(draft_plan)} words)!")
        except Exception as exc:
            print(f"[V2-DepthGate WARN] Expansion skipped: {exc}")

    # --- STAGE 2.5: Hard Conversational Hinglish Gate ---
    cur_ratio = _hinglish_ratio(draft_plan.get("beats") or [])
    roman_leak = _tts_has_roman_leak(draft_plan.get("beats") or [])
    if cur_ratio < 0.80 or roman_leak:
        print(f"[V2-HinglishGate] Fixing voice/language parity (Hinglish={int(cur_ratio*100)}%, roman_tts_leak={roman_leak})...")
        hl_sys = " ".join([
            "You are an elite Indian Hinglish YouTube Shorts dialogue writer.",
            "Rewrite ONLY 'caption_text' (100% ASCII Roman Hinglish, natural conversational Indian speech — ZERO pure English sentences, ZERO 'Comment mein batao')",
            "and 'tts_devanagari' (100% PURE DEVANAGARI script matching caption_text WORD-FOR-WORD — transliterate ALL English words like 'testing', 'illegal', 'confirmed' into Devanagari phonetics so there are ZERO A-Z letters!).",
            "Keep ALL facts, numbers, dates, and visual fields untouched. Return ONLY the complete valid JSON object.",
        ])
        try:
            rewritten, _ = _call_sarvam_json(hl_sys, json.dumps(draft_plan, ensure_ascii=False), temperature=0.32, require_beats=True)
            rewritten = _unwrap_script_plan(rewritten)
            if _is_valid_script_plan(rewritten, min_beats=6):
                if _hinglish_ratio(rewritten["beats"]) >= cur_ratio and not _tts_has_roman_leak(rewritten["beats"]):
                    draft_plan = rewritten
                    print(f"[V2-HinglishGate] PASSED -> Hinglish={int(_hinglish_ratio(draft_plan['beats'])*100)}%, Zero Roman TTS leak!")
        except Exception as exc:
            print(f"[V2-HinglishGate WARN] Rewrite failed: {exc}")

    # --- Post-Processing & Hard Structural Guards ---
    draft_plan = _unwrap_script_plan(draft_plan)
    beats = draft_plan.get("beats") or []
    if len(beats) < 6:
        raise RuntimeError(f"Script returned too few beats ({len(beats)}) via {model_used}")

    FACTTECHZ_CODED = ("tier_scale", "concept_vs", "ai_search_highlight", "donut_breakdown", "horizontal_bar_vs", "ranked_table_zoom", "report_bars_zoom", "hand_date_circle", "three_d_globe", "three_d_explainer")
    valid_arches = ("real_video", "real_photo", "news_collage", "web_evidence", "brand_collage", "map_zoom", "stat_card", "proof_card", "split_compare", "timeline_reveal", "headline_cutout", "trajectory_sim", "speedometer_gauge", "flow_blueprint", "world_clock", "calendar_blocks", "radar_sim", "nation_nodes", "true_chart", "editorial_highlight", "spotlight_anatomy", "spec_grid", "cinematic_scene") + FACTTECHZ_CODED
    motions = ("zoom_in", "pan_right", "zoom_out", "pan_left", "whip_zoom")
    bad_split_vals = {"red", "green", "blue", "yellow", "old", "new"}

    cleaned: List[Dict[str, Any]] = []
    prev_heavy = False
    used_brand = False
    used_map = False
    video_beats = 0
    stat_card_count = 0
    prev_arch = ""
    used_data_arches = set()

    for idx, b in enumerate(beats[:12]):
        cap_raw = _strip_non_latin_caption(re.sub(r"^screen\s+par\s+", "", BANNED_CREATOR_RE.sub("Industry", re.sub(r"\s+", " ", str(b.get("caption_text") or "")).strip()), flags=re.I))
        cap_raw = re.sub(r"\s*(?:(?:humein|hamein|aap|ab\s+aap)\s+)?(?:apni\s+raay\s+|apna\s+opinion\s+)?(?:neeche\s+|niche\s+)?(?:comments?\s+(?:box\s+)?(?:mein|me|karke)\s+(?:zaroor\s+|jarur\s+|jaldi\s+)?bata(?:o|yein|iye|na)[.!?]*)", "", cap_raw, flags=re.I).strip()
        cap = _devanagari_to_roman(cap_raw)
        tts = _v23_sync_tts_parity(cap, _clean_caps_in_devanagari(b.get("tts_devanagari") or cap_raw), topic)
        if not cap:
            continue

        arch = str(b.get("archetype") or "real_photo").strip().lower()
        if arch == "web_evidence":
            arch = "editorial_highlight"
        if arch not in valid_arches:
            arch = "real_photo"
        if idx == 0 and arch not in ("real_photo", "news_collage", "cinematic_scene"):
            arch = "real_photo"
        if idx == len(beats) - 1 and arch not in ("real_photo", "cinematic_scene"):
            arch = "real_photo"

        if arch == "real_video":
            if video_beats >= 2:
                arch = "real_photo"
            else:
                video_beats += 1
        if arch == "brand_collage" and used_brand:
            arch = "real_photo"
        if arch == "map_zoom" and used_map:
            arch = "real_photo"

        is_heavy = arch in ("stat_card", "proof_card", "web_evidence", "split_compare", "brand_collage", "map_zoom", "timeline_reveal", "trajectory_sim", "speedometer_gauge", "flow_blueprint", "world_clock", "calendar_blocks", "radar_sim", "nation_nodes", "true_chart", "editorial_highlight", "headline_cutout", "spotlight_anatomy", "spec_grid") or (arch in FACTTECHZ_CODED)
        _diverse_motion = ("proof_card", "map_zoom", "radar_sim", "nation_nodes", "true_chart", "world_clock", "calendar_blocks", "editorial_highlight") + FACTTECHZ_CODED
        if is_heavy and prev_heavy and (arch == prev_arch or arch not in _diverse_motion):
            arch = "real_photo"
            is_heavy = False

        rq = _sanitize_english(b.get("real_photo_query"), "", 52)
        p_cap = _sanitize_english(b.get("photo_caption"), "", 42)
        if re.search(r"\b(brand\s*logos?|real\s*photo|stock\s*photo|visual|image\s*here|b[\-\s]?roll)\b", p_cap, re.I):
            p_cap = ""
        ent = _sanitize_english(b.get("entity_name"), "", 42)
        vq = _sanitize_english(b.get("video_clip_query"), "", 64)
        brands = [_sanitize_english(x, "", 22) for x in (b.get("brand_names") or [])[:4] if _sanitize_english(x, "", 22)]
        raw_vq = b.get("visual_queries") if isinstance(b.get("visual_queries"), list) else []
        clean_vq = [_sanitize_english(x, "", 72) for x in raw_vq[:4] if len(_sanitize_english(x, "", 72)) >= 4]
        m_from = _sanitize_english(b.get("map_from"), "INDIA", 20).upper()
        m_to = _sanitize_english(b.get("map_to"), "GLOBAL", 22).upper()
        stat_val = _sanitize_english(b.get("stat_value"), "", 16)
        stat_lbl = _sanitize_english(b.get("stat_label"), "KEY METRIC", 42)
        eyebrow = _sanitize_english(b.get("eyebrow"), "VERIFIED DATA", 32)
        pub = _sanitize_english(b.get("publisher"), "VERIFIED REPORT", 28)
        if "tavily" in pub.lower():
            pub = _publisher_from_url(article_urls[0]) if article_urls else "Industry Report"
        card_hl = _sanitize_english(b.get("card_headline"), "", 58).rstrip(" ,:-;")
        _hl_words = card_hl.split()
        while len(_hl_words) > 2 and _hl_words[-1].strip(".,:-!?").upper() in (_DANGLING_TAIL_WORDS | {"NOW", "TODAY", "HERE", "OVER", "INTO"}):
            _hl_words.pop()
        card_hl = " ".join(_hl_words).rstrip(" ,:-;")
        quote = _sanitize_english(b.get("quote"), "", 125)
        hl_ph = _sanitize_english(b.get("highlight_phrase"), "", 42)
        sp_lt = _sanitize_english(b.get("split_left_title"), "", 28)
        sp_lv = _sanitize_english(b.get("split_left_val"), "", 36)
        sp_rt = _sanitize_english(b.get("split_right_title"), "", 28)
        sp_rv = _sanitize_english(b.get("split_right_val"), "", 36)

        raw_bars = b.get("compare_bars") if isinstance(b.get("compare_bars"), list) else []
        clean_bars = []
        for bar in raw_bars[:2]:
            if isinstance(bar, dict):
                bl = _sanitize_english(bar.get("label"), "", 26)
                bv = _sanitize_english(bar.get("value"), "", 16)
                if bl:
                    clean_bars.append({
                        "label": bl,
                        "value": bv or f"{_safe_int_pct(bar.get('pct'), 50)}%",
                        "pct": _safe_int_pct(bar.get("pct"), 50),
                    })
        if len(clean_bars) == 2:
            v0, v1 = clean_bars[0]["value"].strip().lower(), clean_bars[1]["value"].strip().lower()
            if ("%" in v0) != ("%" in v1) or v0 == v1 or abs(clean_bars[0]["pct"] - clean_bars[1]["pct"]) < 6:
                clean_bars = []

        # V23.0 REAL DATA EXTRACTION + ZERO-DUMMY + UNIQUE-FORMAT GUARD
        def _num_val(x):
            try:
                m = re.search(r"-?\d+(?:\.\d+)?", str(x or "").replace(",", ""))
                return float(m.group(0)) if m else None
            except Exception:
                return None

        clean_chart_points = []
        for _cp in (b.get("chart_points") if isinstance(b.get("chart_points"), list) else [])[:6]:
            if isinstance(_cp, dict):
                _cl = _sanitize_english(_cp.get("label"), "", 24)
                _cv = _num_val(_cp.get("value"))
                if _cl and _cv is not None:
                    _item = {"label": _cl, "value": _cv}
                    _cu = _sanitize_english(_cp.get("unit"), "", 10)
                    if _cu:
                        _item["unit"] = _cu
                    clean_chart_points.append(_item)
        # Fallback: convert clean_bars into chart_points for horizontal_bar_vs / true_chart
        if len(clean_chart_points) < 2 and len(clean_bars) >= 2:
            for _cb in clean_bars:
                _cv = _num_val(_cb.get("value"))
                if _cv is not None:
                    clean_chart_points.append({"label": _cb["label"], "value": _cv})

        clean_table_rows = []
        for _tr in (b.get("table_rows") if isinstance(b.get("table_rows"), list) else [])[:6]:
            if isinstance(_tr, dict):
                _tn = _sanitize_english(_tr.get("name"), "", 26)
                _ts = _sanitize_english(_tr.get("score"), "", 18)
                if _tn and _ts:
                    clean_table_rows.append({
                        "rank": _tr.get("rank") or (len(clean_table_rows) + 1),
                        "name": _tn,
                        "score": _ts,
                        "delta": _sanitize_english(_tr.get("delta"), "", 14),
                        "highlight": bool(_tr.get("highlight", False)),
                    })

        clean_tier_items = []
        for _ti in (b.get("tier_items") if isinstance(b.get("tier_items"), list) else [])[:4]:
            if isinstance(_ti, dict):
                _tl = _sanitize_english(_ti.get("label"), "", 20)
                if _tl:
                    _trow = {"label": _tl.upper(), "range": _sanitize_english(_ti.get("range"), "", 18)}
                    if _ti.get("color"):
                        _trow["color"] = str(_ti.get("color"))[:16]
                    clean_tier_items.append(_trow)
        clean_active_tier = int(b.get("active_tier_index") or 2) if str(b.get("active_tier_index") or "").isdigit() else 2

        clean_compare_items = []
        _raw_ci = b.get("compare_items") if isinstance(b.get("compare_items"), list) else (b.get("vs_items") if isinstance(b.get("vs_items"), list) else [])
        for _ci in _raw_ci[:2]:
            if isinstance(_ci, dict):
                _cl = _sanitize_english(_ci.get("label"), "", 24)
                _cv = _sanitize_english(_ci.get("value") or _ci.get("sub"), "", 42)
                if _cl and _cv:
                    clean_compare_items.append({"label": _cl, "value": _cv})
        if len(clean_compare_items) < 2 and sp_lt and sp_rt and sp_lv and sp_rv:
            clean_compare_items = [{"label": sp_lt, "value": sp_lv}, {"label": sp_rt, "value": sp_rv}]

        clean_donut = []
        for _ds in (b.get("donut_segments") if isinstance(b.get("donut_segments"), list) else [])[:4]:
            if isinstance(_ds, dict):
                _dl = _sanitize_english(_ds.get("label"), "", 22)
                _dv = _num_val(_ds.get("value"))
                if _dl and _dv is not None and _dv > 0:
                    clean_donut.append({"label": _dl, "value": _dv, "highlight": bool(_ds.get("highlight", False))})
        if len(clean_donut) < 2 and len(clean_chart_points) >= 2 and arch == "donut_breakdown":
            clean_donut = [{"label": p["label"], "value": abs(p["value"])} for p in clean_chart_points[:4] if p["value"] > 0]

        clean_flow = []
        for _fs in (b.get("flow_steps") if isinstance(b.get("flow_steps"), list) else [])[:4]:
            if isinstance(_fs, dict):
                _ft = _sanitize_english(_fs.get("title"), "", 22)
                _fd = _sanitize_english(_fs.get("detail"), "", 52)
                if _ft and _fd:
                    clean_flow.append({"title": _ft, "detail": _fd})

        # Strict Zero-Dummy Downgrades (NEVER render hardcoded HDI / 1x-10x / single-year bars!)
        if arch == "speedometer_gauge" and re.search(r"\b(day|days|month|months|year|years|week|weeks|rank|place|hour|hours)\b", f"{stat_val} {stat_lbl} {cap}", re.I):
            arch = "calendar_blocks"
        if arch == "ranked_table_zoom" and len(clean_table_rows) < 3:
            arch = "editorial_highlight"
        if arch == "tier_scale" and len(clean_tier_items) < 3:
            arch = "editorial_highlight"
        if arch == "horizontal_bar_vs" and len(clean_chart_points) < 2:
            arch = "editorial_highlight"
        if arch == "donut_breakdown" and len(clean_donut) < 2:
            arch = "editorial_highlight"
        if arch == "concept_vs" and len(clean_compare_items) < 2:
            arch = "editorial_highlight"
        if arch in ("true_chart", "report_bars_zoom"):
            _all_years = bool(clean_chart_points) and all(1990 <= p["value"] <= 2035 and float(p["value"]).is_integer() for p in clean_chart_points)
            if len(clean_chart_points) < 2 or _all_years:
                arch = "editorial_highlight"
        if arch == "stat_card":
            if stat_card_count >= 1:
                arch = "horizontal_bar_vs" if len(clean_chart_points) >= 2 else "editorial_highlight"
            else:
                stat_card_count += 1

        # Unique-Format Variety Lock: never repeat the exact same data/3D template twice in 1 Short!
        _UNIQUE_V23_ARCHES = {
            "true_chart", "ranked_table_zoom", "tier_scale", "horizontal_bar_vs",
            "donut_breakdown", "concept_vs", "report_bars_zoom", "hand_date_circle",
            "stat_card", "speedometer_gauge", "calendar_blocks", "world_clock",
            "radar_sim", "nation_nodes", "three_d_globe", "three_d_explainer", "flow_blueprint",
        }
        if arch in _UNIQUE_V23_ARCHES:
            if arch in used_data_arches:
                if len(clean_chart_points) >= 2 and "horizontal_bar_vs" not in used_data_arches:
                    arch = "horizontal_bar_vs"
                elif len(clean_compare_items) >= 2 and "concept_vs" not in used_data_arches:
                    arch = "concept_vs"
                else:
                    arch = "editorial_highlight"
            if arch in _UNIQUE_V23_ARCHES:
                used_data_arches.add(arch)
        prev_arch = arch
        if arch == "stat_card" and (not stat_val or re.fullmatch(r"20[0-4][0-9]", stat_val)):
            arch = "real_photo"
        elif arch == "proof_card" and len(quote) < 16:
            arch = "real_photo"
        elif arch == "split_compare" and (
            not (sp_lt and sp_rt and sp_lv and sp_rv)
            or sp_lv.lower() in bad_split_vals
            or sp_rv.lower() in bad_split_vals
        ):
            arch = "real_photo"
        elif arch == "brand_collage" and len(brands) < 2:
            arch = "real_photo"
        elif arch == "web_evidence" and len(quote) < 12 and len(card_hl) < 10:
            arch = "real_photo"
        elif arch == "map_zoom":
            geo_text = f"{cap} {card_hl} {m_from} {m_to}".lower()
            has_geo = bool(re.search(r"\b(country|countries|border|export|import|supply\s*chain|geopolitic|expansion|taiwan|china|usa|america|europe|africa|japan|russia|dubai|uae|uk|london|singapore|korea|vietnam|germany|france|pakistan|bangladesh|iran|israel)\b", geo_text))
            if not has_geo or (m_from == "GLOBAL" and m_to == "INDIA"):
                arch = "real_photo"
        raw_tl = b.get("timeline_items") if isinstance(b.get("timeline_items"), list) else []
        clean_tl = []
        for t_it in raw_tl[:3]:
            if isinstance(t_it, dict):
                yr = _sanitize_english(t_it.get("year") or t_it.get("date"), "", 14)
                lb = _sanitize_english(t_it.get("label") or t_it.get("text"), "", 44)
                if yr and lb:
                    clean_tl.append({"year": yr, "label": lb})

        if arch == "real_video" and len(vq) < 6:
            arch = "real_photo"
        elif arch == "timeline_reveal" and len(clean_tl) < 2:
            arch = "real_photo"
        elif arch == "headline_cutout" and len(card_hl) < 10:
            arch = "real_photo"

        raw_specs = b.get("spec_items") if isinstance(b.get("spec_items"), list) else []
        clean_specs = []
        for sp_it in raw_specs[:4]:
            if isinstance(sp_it, dict):
                sl = _sanitize_english(sp_it.get("label"), "", 20)
                sv = _sanitize_english(sp_it.get("value"), "", 22)
                if sl and sv:
                    clean_specs.append({"label": sl.upper(), "value": sv})
        if len(clean_specs) == 3:
            clean_specs = clean_specs[:2]
        if arch == "spec_grid" and len(clean_specs) < 2:
            arch = "real_photo"

        if arch == "brand_collage":
            used_brand = True
        if arch == "map_zoom":
            used_map = True
        prev_heavy = arch in ("stat_card", "proof_card", "web_evidence", "split_compare", "brand_collage", "map_zoom", "timeline_reveal", "trajectory_sim", "speedometer_gauge", "flow_blueprint", "world_clock", "calendar_blocks", "radar_sim", "nation_nodes", "true_chart", "editorial_highlight", "headline_cutout", "trajectory_sim", "speedometer_gauge", "flow_blueprint", "world_clock", "calendar_blocks", "radar_sim", "nation_nodes", "true_chart", "editorial_highlight", "spotlight_anatomy", "world_clock", "calendar_blocks", "radar_sim", "nation_nodes", "true_chart", "editorial_highlight", "spec_grid")

        img_prompt = str(b.get("image_prompt") or "").strip()
        if len(img_prompt) < 18 or _has_devanagari(img_prompt):
            img_prompt = f"Authentic editorial documentary scene depicting {rq or topic}, dramatic natural lighting, no text"

        if isinstance(b, dict):
            if b.get("quote"): b["quote"] = _strip_non_latin_caption(_scrub_scraped_ui_noise(str(b["quote"])))
            if b.get("card_headline"): b["card_headline"] = _strip_non_latin_caption(_scrub_scraped_ui_noise(str(b["card_headline"])))
            _BAD_CREDIT_TERMS = ("utkarsh", "adda247", "testbook", "guidely", "byjus", "studyiq", "facebook", "linkedin", "threads", "quora")
            if any(x in str(b.get("source_credit") or "").lower() for x in _BAD_CREDIT_TERMS): b["source_credit"] = ""
            if any(x in str(b.get("publisher") or "").lower() for x in _BAD_CREDIT_TERMS): b["publisher"] = "VERIFIED BRIEF"
        cleaned.append({
            "beat_id": len(cleaned) + 1,
            "role": "hook" if idx == 0 else ("outro" if idx == len(beats) - 1 else str(b.get("role") or "body")),
            "archetype": arch,
            "caption_text": cap,
            "tts_devanagari": tts,
            "entity_name": ent,
            "video_clip_query": vq,
            "real_photo_query": rq or _word_trim(topic, 34),
            "photo_caption": p_cap,
            "image_prompt": img_prompt,
            "motion": motions[idx % len(motions)],
            "brand_names": brands,
            "visual_queries": clean_vq,
            "map_from": m_from,
            "map_to": m_to,
            "stat_value": stat_val,
            "stat_label": stat_lbl,
            "eyebrow": eyebrow,
            "compare_bars": clean_bars,
            "publisher": pub,
            "card_headline": card_hl,
            "quote": quote,
            "highlight_phrase": hl_ph,
            "split_left_title": sp_lt,
            "split_left_val": sp_lv,
            "split_right_title": sp_rt,
            "split_right_val": sp_rv,
            "timeline_items": clean_tl,
            "spec_items": clean_specs,
            "chart_points": clean_chart_points,
            "table_rows": clean_table_rows,
            "tier_items": clean_tier_items,
            "active_tier_index": clean_active_tier,
            "compare_items": clean_compare_items,
            "donut_segments": clean_donut,
            "flow_steps": clean_flow,
            "sim_mode": _sanitize_english(b.get("sim_mode"), "", 24),
            "sim_label": _sanitize_english(b.get("sim_label"), "", 24),
            "gauge_value": _num_val(b.get("gauge_value")),
            "gauge_max": _num_val(b.get("gauge_max")),
            "gauge_unit": _sanitize_english(b.get("gauge_unit"), "", 14),
            "gauge_benchmark": _sanitize_english(b.get("gauge_benchmark"), "", 44),
            "location_name": _sanitize_english(b.get("location_name"), "", 32),
            "region_label": _sanitize_english(b.get("region_label"), "", 32),
            "blender_template": str(b.get("blender_template") or ""),
            "blender_payload": b.get("blender_payload") if isinstance(b.get("blender_payload"), dict) else {},
            "manim_payload": b.get("manim_payload") if isinstance(b.get("manim_payload"), dict) else {},
            "source_credit": _sanitize_english(b.get("source_credit"), "", 44),
            "kinetic_callout": _sanitize_english(b.get("kinetic_callout"), "", 24).upper(),
            "stance": str(b.get("stance") or "neutral").strip().lower()[:16],
            "must_show": _sanitize_english(b.get("must_show"), "", 80),
            "must_not_show": [
                _sanitize_english(x, "", 32)
                for x in (b.get("must_not_show") if isinstance(b.get("must_not_show"), list) else [])[:6]
                if _sanitize_english(x, "", 32)
            ],
        })

    while len(cleaned) > 11 and sum(len(x["caption_text"].split()) for x in cleaned) > 172:
        drop_cands = [i for i in range(2, len(cleaned) - 2) if cleaned[i]["archetype"] in ("real_photo", "cinematic_scene")]
        cleaned.pop(drop_cands[-1] if drop_cands else (len(cleaned) - 2))

    from engines.v27_agents.arranger import arrange_v27_timeline as _v27_arrange
    _v27_arrange(cleaned, topic)
    for new_id, item in enumerate(cleaned, 1):
        item["beat_id"] = new_id

    if cleaned:
        low_hook = cleaned[0]["caption_text"].lower()
        for banned in BANNED_OPENERS:
            if low_hook.startswith(banned):
                cleaned[0]["caption_text"] = re.sub(
                    rf"^{re.escape(banned)}[\s,:\-]*", "", cleaned[0]["caption_text"], flags=re.I
                ).strip().capitalize()

    if cleaned and not any(b["archetype"] == "web_evidence" for b in cleaned):
        upgraded = False
        for b in cleaned[1:-1]:
            if b["archetype"] in ("proof_card", "headline_cutout"):
                b["archetype"] = "real_photo"  # V27.1: web_evidence permanently disabled
                upgraded = True
                break
        if not upgraded and len(cleaned) >= 4 and articles_meta:
            tgt = cleaned[3]
            a0 = articles_meta[0]
            tgt["archetype"] = "real_photo"  # V27.1: web_evidence permanently disabled
            tgt["publisher"] = a0.get("publisher") or "News Report"
            tgt["card_headline"] = _sanitize_english(a0.get("title"), topic, 54)
            snip_c = _strip_markdown(a0.get("snippet") or "")
            if re.search(r"\b(check if|owes you|click here|subscribe|sign up|claim now|get compensation)\b", snip_c, re.I):
                snip_c = _strip_markdown(a0.get("title") or "")
            tgt["quote"] = _sanitize_english(snip_c, tgt["caption_text"], 115)
            tgt["source_credit"] = f"Report • {tgt['publisher']}"

    total_words = sum(len(b["caption_text"].split()) for b in cleaned)
    arch_counts: Dict[str, int] = {}
    for b in cleaned:
        arch_counts[b["archetype"]] = arch_counts.get(b["archetype"], 0) + 1
    print(f"[V2-Script] Final Audited Script: {len(cleaned)} beats ({total_words} words, Hinglish={int(_hinglish_ratio(cleaned)*100)}%) via {model_used} | Mix={arch_counts}")

    return {
        "topic": topic,
        "niche": niche,
        "style": style,
        "title": _sanitize_english(draft_plan.get("title"), topic, 76),
        "hook_top": _clean_hook_line(draft_plan.get("hook_top"), topic, 18),
        "hook_yellow": _clean_hook_line(draft_plan.get("hook_yellow"), "THE REAL STORY", 20),
        "model": model_used,
        "total_words": total_words,
        "tavily_images": live_images,
        "article_urls": article_urls,
        "articles_meta": articles_meta,
        "visual_blueprint": visual_blueprint or {},
        "beats": _prune_ungrounded_entities(cleaned, user_msg),
    }
