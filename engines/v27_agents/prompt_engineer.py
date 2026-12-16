"""
Agent 1 (V27.1): Domain-Agnostic Prompt Engineer (Zero Regex Garbage + LLM Beat-Specific Manim Briefs)
"""
import json
import os
import re
from typing import Dict, List, Tuple

GLOBAL_GEO_DB: List[Tuple[str, str, Tuple[float, float]]] = [
    ("new delhi", "NEW DELHI", (28.61, 77.21)), ("delhi", "NEW DELHI", (28.61, 77.21)),
    ("mumbai", "MUMBAI", (19.08, 72.88)), ("bengaluru", "BENGALURU", (12.97, 77.59)),
    ("hyderabad", "HYDERABAD", (17.38, 78.48)), ("india", "INDIA", (21.50, 78.96)),
    ("bharat", "INDIA", (21.50, 78.96)), ("tokyo", "TOKYO", (35.69, 139.69)),
    ("japan", "JAPAN", (36.20, 138.25)), ("beijing", "BEIJING", (39.90, 116.40)),
    ("shanghai", "SHANGHAI", (31.23, 121.47)), ("china", "CHINA", (35.86, 104.20)),
    ("taiwan", "TAIWAN", (23.70, 121.00)), ("islamabad", "ISLAMABAD", (33.68, 73.05)),
    ("pakistan", "PAKISTAN", (30.37, 69.35)), ("singapore", "SINGAPORE", (1.35, 103.82)),
    ("indo-pacific", "INDO-PACIFIC", (14.00, 115.00)), ("south korea", "SOUTH KOREA", (35.91, 127.77)),
    ("seoul", "SEOUL", (37.57, 126.98)), ("washington", "WASHINGTON", (38.90, -77.03)),
    ("silicon valley", "SILICON VALLEY", (37.38, -122.08)), ("new york", "NEW YORK", (40.71, -74.00)),
    ("united states", "USA", (37.10, -95.70)), ("america", "USA", (37.10, -95.70)),
    ("usa", "USA", (37.10, -95.70)), ("london", "LONDON", (51.51, -0.13)),
    ("uk", "UK", (54.00, -2.00)), ("europe", "EUROPE", (50.10, 10.20)),
    ("germany", "GERMANY", (51.16, 10.45)), ("france", "FRANCE", (46.23, 2.21)),
    ("paris", "PARIS", (48.86, 2.35)), ("moscow", "MOSCOW", (55.75, 37.62)),
    ("russia", "RUSSIA", (61.52, 105.32)), ("dubai", "DUBAI", (25.20, 55.27)),
    ("uae", "UAE", (23.42, 53.85)), ("saudi arabia", "SAUDI ARABIA", (23.88, 45.08)),
    ("israel", "ISRAEL", (31.05, 34.85)), ("iran", "IRAN", (32.43, 53.69)),
    ("australia", "AUSTRALIA", (-25.27, 133.77)), ("canada", "CANADA", (56.13, -106.35)),
    ("brazil", "BRAZIL", (-14.23, -51.92)), ("africa", "AFRICA", (1.50, 17.50)),
    ("asia", "ASIA", (28.00, 100.60)),
]

# Strict stopword blocklist: Hinglish pronouns, months, generic chart words, time words
_STOP_ENTS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over", "after",
    "before", "when", "what", "why", "how", "more", "most", "very", "mein", "aur",
    "hai", "hain", "par", "nahi", "kya", "gaya", "gayi", "rank", "score", "index",
    "power", "report", "year", "saal", "place", "percent", "billion", "million", "crore",
    "inka", "inke", "inki", "unke", "unka", "yeh", "woh", "jab", "tab", "lekin", "halanki",
    "abhi", "sirf", "bada", "badi", "sabse", "tak", "apne", "dono", "pichle", "aane", "wale",
    "january", "february", "march", "april", "may", "june", "july", "august", "september",
    "october", "november", "december", "week", "high", "low", "week high", "key metric",
    "revenue", "market", "share", "stock", "price", "growth", "segment", "center", "data",
    "followers", "company", "quarter", "quarterly", "record", "return", "today", "month",
}

_HINGLISH_WORDS = {
    "mein", "hai", "hain", "ki", "ka", "ke", "ko", "se", "par", "aur", "nahi",
    "kya", "gaya", "gayi", "diya", "sthan", "pichhe", "chhod", "aage", "bharat",
    "duniya", "sabse", "bada", "raha", "rahi", "hoga", "kiye", "liye", "pehle",
    "doosre", "teesre", "solahvein", "kshetra", "sanket", "ban", "ab", "sirf",
    "inka", "inke", "unke", "lekin", "halanki", "apne", "thoda", "niche", "chale",
}


def detect_domain(topic: str, beats: List[Dict]) -> str:
    blob = (topic + " " + " ".join(str(b.get("caption_text") or "") for b in beats[:4])).lower()
    if re.search(r"\b(ai|llm|gpu|chip|nvidia|amd|intel|broadcom|openai|apple|google|software|robot|quantum|semiconductor|algorithm|startup|tech|cyber)\b", blob):
        return "tech_ai"
    if re.search(r"\b(gdp|stock|market|ipo|rupee|dollar|rbi|fed|inflation|tax|bank|profit|revenue|bitcoin|crypto|economy|billion|trillion|invest|finance)\b", blob):
        return "finance_business"
    if re.search(r"\b(space|isro|nasa|mars|rocket|physics|dna|brain|body|health|climate|energy|nuclear|battery|science|planet|black hole)\b", blob):
        return "science_space"
    if re.search(r"\b(empire|ancient|king|war|century|history|dynasty|civilization|mughal|british|freedom|archaeology)\b", blob):
        return "history_culture"
    if re.search(r"\b(geopolitic|diplomacy|military|border|navy|indo-pacific|power index|nato|treaty|sanction|pakistan|china|russia|defense|missile)\b", blob):
        return "geopolitics"
    return "general"


def is_hinglish(text: str) -> bool:
    toks = re.findall(r"[a-z]+", (text or "").lower())
    return sum(1 for t in toks if t in _HINGLISH_WORDS) >= 2


def detect_places_with_coords(blob: str) -> List[Tuple[str, Tuple[float, float]]]:
    low = (blob or "").lower()
    hits = []
    for kw, label, ll in GLOBAL_GEO_DB:
        m = re.search(rf"\b{re.escape(kw)}\b", low)
        if m:
            hits.append((m.start(), label, ll))
    hits.sort(key=lambda x: x[0])
    out, seen = [], set()
    for _, lbl, ll in hits:
        if lbl not in seen:
            seen.add(lbl)
            out.append((lbl, ll))
    return out


def _is_valid_entity_label(raw: str) -> bool:
    low = (raw or "").strip().lower()
    if not low or len(low) < 2 or low in _STOP_ENTS:
        return False
    words = low.split()
    if any(w in _STOP_ENTS for w in words):
        return False
    return True


def extract_domain_metrics(cleaned: List[Dict], topic: str) -> List[Dict]:
    """
    Cleanly collect verified (Entity, Value, Display) rows:
      Priority 1: Audited LLM chart_points & table_rows already inside beats (100% accurate!)
      Priority 2: Strict named-entity regex (zero Hinglish pronouns, zero month names!)
    """
    found = {}
    # Priority 1: Structured audited data from beats themselves
    for b in cleaned:
        for row in (b.get("table_rows") or []):
            nm = str(row.get("name") or "").strip()
            sc = str(row.get("score") or "").strip()
            num_m = re.search(r"\d+(?:\.\d+)?", sc)
            if _is_valid_entity_label(nm) and num_m:
                found[nm.upper()[:12]] = (float(num_m.group(0)), sc.upper()[:10])
        for pt in (b.get("chart_points") or []):
            nm = str(pt.get("label") or "").strip()
            val = pt.get("value")
            unit = str(pt.get("unit") or "").strip()
            if _is_valid_entity_label(nm) and isinstance(val, (int, float)) and val > 0 and not re.match(r"^Q[1-4]$", nm, re.I):
                disp = f"{val:g}{unit}"
                found[nm.upper()[:12]] = (float(val), disp.upper()[:10])

    # Priority 2: Strict regex fallback only if <2 structured points exist
    if len(found) < 2:
        pat = re.compile(
            r"\b([A-Z][A-Za-z0-9\-]{1,14})\b"
            r"[^.?!;\n]{0,28}?"
            r"([\$₹]?\d{1,4}(?:\.\d+)?(?:\s*(?:%|B|T|M|x|bn|tn|cr))?)(?!\w)"
        )
        for b in cleaned:
            txt = str(b.get("caption_text") or "")
            for m in pat.finditer(txt):
                raw_ent = m.group(1).strip()
                if not _is_valid_entity_label(raw_ent):
                    continue
                low_ent = raw_ent.lower()
                ent = "INDIA" if low_ent == "bharat" else ("USA" if low_ent in ("america", "us") else raw_ent.upper()[:12])
                disp = m.group(2).strip().upper()
                num_m = re.search(r"\d+(?:\.\d+)?", disp)
                if not num_m:
                    continue
                val = float(num_m.group(0))
                if 1990 <= val <= 2035 and val.is_integer() and disp.isdigit():
                    continue
                if val <= 0 or val > 100000:
                    continue
                if ent not in found or (float(found[ent][0]).is_integer() and not val.is_integer()):
                    found[ent] = (val, disp)

    topic_up = (topic or "").upper()
    rows = [
        {"label": k, "value": v[0], "display": v[1], "highlight": (k in topic_up and idx == 0) or (k == "INDIA")}
        for idx, (k, v) in enumerate(sorted(found.items(), key=lambda kv: kv[1][0], reverse=True))
    ]
    if rows and not any(r["highlight"] for r in rows):
        rows[0]["highlight"] = True
    return rows


def extract_year_trend(cleaned: List[Dict]) -> List[Dict]:
    pts = {}
    pat = re.compile(r"\b(19\d\d|20\d\d)\b[^.?!;\n]{0,28}?\b([\$₹]?\d{1,4}(?:\.\d+)?%?)(?!\w)")
    for b in cleaned:
        for m in pat.finditer(str(b.get("caption_text") or "")):
            yr, raw_v = m.group(1), m.group(2)
            nm = re.search(r"\d+(?:\.\d+)?", raw_v)
            if nm:
                v = float(nm.group(0))
                if not (1900 <= v <= 2035 and v.is_integer()):
                    pts[yr] = (v, raw_v)
    return [{"label": y, "value": pts[y][0], "display": pts[y][1]} for y in sorted(pts.keys())]


def _llm_design_unique_steps(beat: Dict, topic: str, domain: str) -> Dict:
    """Fast 1-shot Gemini call to design 3 genuinely DISTINCT, non-repeating English steps for a Manim beat."""
    keys = [
        (os.getenv(k) or "").strip()
        for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_1", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3")
        if (os.getenv(k) or "").strip()
    ]
    if not keys:
        return {}
    try:
        import httpx
    except Exception:
        return {}

    prompt = (
        f"Topic: {topic}\n"
        f"Beat narration (Hinglish): {beat.get('caption_text', '')}\n"
        f"Beat stat: {beat.get('stat_value', '')} ({beat.get('stat_label', '')})\n\n"
        "Design a crisp Vox/FactTechz 3-step English visual breakdown card for THIS EXACT beat.\n"
        "RULES:\n"
        "- All 3 step texts MUST be completely DIFFERENT (zero repetition!).\n"
        "- Crisp English ONLY, MAX 24 characters per step.\n"
        "- NEVER use placeholders like 'KEY METRIC' or 'VERIFIED IMPACT'.\n"
        "Return ONLY valid JSON:\n"
        '{"eyebrow":"MAX 20 CHARS","headline":"MAX 24 CHARS","steps":[{"tag":"01 CAUSE","text":"..."},{"tag":"02 SHIFT","text":"..."},{"tag":"03 IMPACT","text":"..."}]}'
    )
    for key in keys[:2]:
        try:
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent?key={key}",
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.25, "maxOutputTokens": 260, "responseMimeType": "application/json"},
                },
                timeout=12,
            )
            if r.status_code == 200:
                raw = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                m = re.search(r"\{[\s\S]*\}", raw)
                data = json.loads(m.group(0) if m else raw)
                steps = data.get("steps") or []
                texts = [str(s.get("text") or "").strip().upper() for s in steps if isinstance(s, dict)]
                if len(texts) == 3 and len(set(texts)) == 3 and all(len(t) >= 4 for t in texts):
                    return data
        except Exception:
            continue
    return {}


def build_manim_brief(beat: Dict, domain: str, topic: str, metrics: List[Dict], trend: List[Dict], slot_idx: int) -> Dict:
    cap = str(beat.get("caption_text") or "")
    stat_v = str(beat.get("stat_value") or "").strip()
    stat_l = str(beat.get("stat_label") or "").strip()
    if stat_l.upper() in ("KEY METRIC", "VERIFIED DATA", ""):
        stat_l = ""

    # Decide best non-redundant Manim template for this beat
    if len(trend) >= 2 and re.search(r"\b(202[0-9]|growth|rise|jump|trend|shift|year|saal|badha)\b", cap, re.I):
        tmpl = "timeline_evolution"
    elif len(metrics) >= 2 and slot_idx == 0 and re.search(r"\b(vs|ahead|rank|score|compare|share|billion|percent|top|beat|rival)\b", cap, re.I):
        tmpl = "metric_compare"
    elif len(metrics) >= 2 and re.search(r"\b(vs|versus|rival|peeche|ahead|beat|compare)\b", cap, re.I):
        tmpl = "split_versus"
    else:
        tmpl = "concept_flow"

    # For concept_flow, ask Gemini for 3 unique beat-specific steps (NEVER repeat the same text 3 times!)
    llm_card = _llm_design_unique_steps(beat, topic, domain) if tmpl == "concept_flow" else {}

    eyebrow_map = {
        "tech_ai": "TECH BREAKDOWN",
        "finance_business": "MARKET MECHANICS",
        "science_space": "SCIENCE EXPLAINED",
        "history_culture": "HISTORICAL SHIFT",
        "geopolitics": "STRATEGIC SHIFT",
        "general": "VISUAL BREAKDOWN",
    }
    eyebrow = str(llm_card.get("eyebrow") or beat.get("eyebrow") or eyebrow_map.get(domain, "VISUAL BREAKDOWN")).upper()[:22]
    if eyebrow in ("VERIFIED DATA", "KEY METRIC"):
        eyebrow = eyebrow_map.get(domain, "VISUAL BREAKDOWN")

    hl = str(llm_card.get("headline") or stat_l or beat.get("card_headline") or "").strip()
    if not hl or is_hinglish(hl) or hl.upper() in ("KEY METRIC", "VERIFIED REPORT"):
        words = [w for w in re.findall(r"[A-Za-z0-9%$₹#.]+", topic) if w.lower() not in _STOP_ENTS]
        hl = " ".join(words[:4]).upper() or "KEY MECHANISM"

    steps = llm_card.get("steps") or []
    if len(steps) < 3:
        ent = str(beat.get("entity_name") or (metrics[0]["label"] if metrics else "CORE DRIVER")).upper()[:22]
        s2 = (stat_l if stat_l and stat_l.upper() != ent else f"{domain.replace('_', ' ').upper()} MOMENTUM")[:24]
        s3 = (f"{stat_v} {beat.get('kinetic_callout') or ''}".strip() if stat_v else (beat.get("kinetic_callout") or "MARKET DOMINANCE")).upper()[:24]
        if s3 == s2:
            s3 = "LONG-TERM ADVANTAGE"
        steps = [
            {"tag": "01 DRIVER", "text": ent},
            {"tag": "02 SIGNAL", "text": s2.upper()},
            {"tag": "03 OUTCOME", "text": s3},
        ]

    return {
        "template": tmpl,
        "domain": domain,
        "eyebrow": eyebrow,
        "headline": hl.upper()[:26],
        "accent": "#FACC15",
        "secondary": "#38BDF8",
        "items": trend[:4] if tmpl == "timeline_evolution" else metrics[:4],
        "steps": steps[:3],
        "left_title": metrics[1]["label"] if len(metrics) >= 2 else "CHALLENGER",
        "left_val": metrics[1]["display"] if len(metrics) >= 2 else "TRAILING",
        "right_title": metrics[0]["label"] if len(metrics) >= 1 else "LEADER",
        "right_val": metrics[0]["display"] if len(metrics) >= 1 else (stat_v or "AHEAD"),
        "use_llm_manim": False,
    }


def build_blender_brief(beat: Dict, tmpl: str, topic: str, metrics: List[Dict]) -> Dict:
    places = detect_places_with_coords(f"{beat.get('caption_text','')} {topic}")
    p1, ll1 = places[0] if len(places) >= 1 else ("NEW DELHI", (28.61, 77.21))
    p2, ll2 = next(((p, ll) for p, ll in places[1:] if p != p1), ("INDO-PACIFIC", (14.0, 115.0)))
    return {
        "template": tmpl,
        "origin_ll": [ll1[0], ll1[1]],
        "dest_ll": [ll2[0], ll2[1]],
    }
