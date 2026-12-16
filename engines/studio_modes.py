"""
V26.0 Clean 3-Section Studio Mode Director:
  - broadcast_a : Option A (Deterministic 2D Charts + Glowing Map + Strict Photoreal Wan 2.2 + Real Photos)
  - blender_3d  : Option B (Real Headless Blender 3D Studio Templates + Glowing Map + Clean 2D Data)
  - hybrid_ab   : Option A + B Master Flagship (Best of Blender 3D + 2D Data Charts + Glowing Map + Photoreal B-Roll)
"""
import os
import re
from typing import Dict, List

VALID_STUDIO_MODES = ("broadcast_a", "blender_3d", "hybrid_ab")

_PLACE_LIST = [
    ("new delhi", "NEW DELHI"), ("delhi", "NEW DELHI"), ("mumbai", "MUMBAI"),
    ("bengaluru", "BENGALURU"), ("indo-pacific", "INDO-PACIFIC"), ("tokyo", "TOKYO"),
    ("japan", "JAPAN"), ("islamabad", "ISLAMABAD"), ("pakistan", "PAKISTAN"),
    ("beijing", "BEIJING"), ("china", "CHINA"), ("washington", "WASHINGTON"),
    ("united states", "USA"), ("america", "USA"), ("usa", "USA"),
    ("singapore", "SINGAPORE"), ("taiwan", "TAIWAN"), ("russia", "RUSSIA"),
    ("dubai", "DUBAI"), ("london", "LONDON"), ("europe", "EUROPE"),
    ("australia", "AUSTRALIA"), ("asia", "ASIA"), ("india", "INDIA"),
]

_ENTITY_NUM_PAT = re.compile(
    r"\b(India|Bharat|Japan|Pakistan|China|USA|United States|America|Russia|Singapore|Australia|South Korea|UK|Germany|France)\b"
    r"[^.?!;\n]{0,42}?"
    r"\b(\d{1,3}(?:\.\d+)?)\b",
    re.I,
)

_HINGLISH_SET = {
    "mein", "hai", "hain", "ki", "ka", "ke", "ko", "se", "par", "aur", "nahi",
    "kya", "gaya", "gayi", "diya", "sthan", "pichhe", "chhod", "aage", "bharat",
    "duniya", "sabse", "bada", "raha", "rahi", "hoga", "kiye", "liye", "pehle",
    "doosre", "teesre", "solahvein", "kshetra", "sanket", "ban", "ab", "sirf",
}


def get_active_studio_mode(explicit: str = "") -> str:
    raw = (explicit or os.getenv("SHORTS_STUDIO_MODE") or "hybrid_ab").strip().lower()
    aliases = {
        "a": "broadcast_a", "option_a": "broadcast_a", "broadcast": "broadcast_a",
        "b": "blender_3d", "option_b": "blender_3d", "blender": "blender_3d", "3d": "blender_3d",
        "ab": "hybrid_ab", "hybrid": "hybrid_ab", "a+b": "hybrid_ab",
    }
    m = aliases.get(raw, raw)
    return m if m in VALID_STUDIO_MODES else "hybrid_ab"


def _is_hinglish(text: str) -> bool:
    toks = re.findall(r"[a-z]+", (text or "").lower())
    return sum(1 for t in toks if t in _HINGLISH_SET) >= 2


def _clean_stutter(text: str) -> str:
    return re.sub(r"\b([A-Za-z]{2})\1([a-z]{3,})\b", r"\1\2", text or "")


def _detect_places_ordered(blob: str) -> List[str]:
    low = (blob or "").lower()
    hits = []
    for kw, label in _PLACE_LIST:
        m = re.search(rf"\b{re.escape(kw)}\b", low)
        if m:
            hits.append((m.start(), label))
    hits.sort(key=lambda x: x[0])
    out = []
    for _, lbl in hits:
        if lbl not in out:
            out.append(lbl)
    return out


def _extract_verified_entity_scores(cleaned: List[Dict]) -> List[Dict]:
    seen = {}
    for b in cleaned:
        txt = f"{b.get('caption_text', '')} {b.get('card_headline', '')} {b.get('stat_label', '')} {b.get('stat_value', '')}"
        for m in _ENTITY_NUM_PAT.finditer(txt):
            ent = m.group(1).strip().upper()
            if ent == "BHARAT":
                ent = "INDIA"
            elif ent in ("UNITED STATES", "AMERICA"):
                ent = "USA"
            try:
                val = float(m.group(2))
            except Exception:
                continue
            if 1990 <= val <= 2035 and val.is_integer():
                continue
            if val <= 0 or val > 10000:
                continue
            if ent not in seen or (float(seen[ent]).is_integer() and not val.is_integer()):
                seen[ent] = val
    rows = [{"label": k, "value": v, "display": f"{v:g}", "highlight": (k == "INDIA")} for k, v in seen.items()]
    rows.sort(key=lambda r: r["value"], reverse=True)
    return rows


def _extract_year_trend_points(cleaned: List[Dict]) -> List[Dict]:
    pts = {}
    pat = re.compile(r"\b(202[0-9])\b[^.?!;\n]{0,30}?\b(\d{1,3}\.\d+)\b")
    for b in cleaned:
        for m in pat.finditer(str(b.get("caption_text") or "")):
            pts[m.group(1)] = float(m.group(2))
    return [{"label": y, "value": pts[y], "display": f"{pts[y]:g}"} for y in sorted(pts.keys())]


def apply_studio_mode_plan(cleaned: List[Dict], topic: str, mode: str = "") -> str:
    eff_mode = get_active_studio_mode(mode)
    if len(cleaned) < 4:
        return eff_mode

    t_years = re.findall(r"\b(202[5-9]|203[0-5])\b", topic or "")
    target_year = t_years[0] if t_years else ""

    for b in cleaned:
        b["caption_text"] = _clean_stutter(b.get("caption_text") or "")
        if target_year:
            cap = b.get("caption_text") or ""
            tts = b.get("tts_devanagari") or ""
            if not re.search(r"\b(since|baad|pehle|201[0-9]|202[0-3])\b", cap, re.I):
                b["tts_devanagari"] = re.sub(r"\b2024\b", target_year, tts)
        if b.get("archetype") in ("three_d_globe", "three_d_explainer"):
            b["archetype"] = "blender_3d_scene" if eff_mode in ("blender_3d", "hybrid_ab") else "real_photo"
        if b.get("archetype") in ("web_evidence", "proof_card"):
            b["archetype"] = "editorial_highlight"
        if b.get("archetype") not in ("real_photo", "ai_3d_video", "real_video", "blender_3d_scene"):
            if _is_hinglish(b.get("quote", "")):
                b["quote"] = ""
            if _is_hinglish(b.get("highlight_phrase", "")):
                b["highlight_phrase"] = b.get("stat_value") or ""
            if _is_hinglish(b.get("card_headline", "")):
                b["card_headline"] = (b.get("stat_label") or "KEY VERIFIED FACT").upper()

    eh_cnt = 0
    for b in cleaned[1:-1]:
        if b.get("archetype") in ("editorial_highlight", "headline_cutout"):
            eh_cnt += 1
            if eh_cnt > 1:
                b["archetype"] = "real_photo"

    entity_scores = _extract_verified_entity_scores(cleaned)
    year_trend = _extract_year_trend_points(cleaned)
    _DATA_2D = {"ranked_table_zoom", "true_chart", "horizontal_bar_vs", "tier_scale", "donut_breakdown", "concept_vs"}

    has_2d_data = any(b.get("archetype") in _DATA_2D for b in cleaned[1:-1])
    if not has_2d_data and len(entity_scores) >= 2:
        best_di = max(range(1, len(cleaned) - 1), key=lambda i: len(re.findall(r"\d+(?:\.\d+)?", str(cleaned[i].get("caption_text") or ""))))
        tb = cleaned[best_di]
        if len(entity_scores) >= 3:
            tb["archetype"] = "ranked_table_zoom"
            tb["table_rows"] = [
                {"rank": idx + 1, "name": r["label"], "score": r["display"], "delta": "", "highlight": r["highlight"]}
                for idx, r in enumerate(entity_scores[:5])
            ]
            tb["card_headline"] = (tb.get("stat_label") or "VERIFIED RANKINGS").upper()[:36]
            tb["eyebrow"] = f"{target_year or 'LIVE'} INDEX DATA"
        else:
            tb["archetype"] = "horizontal_bar_vs"
            tb["chart_points"] = [{"label": r["label"], "value": r["value"]} for r in entity_scores[:3]]
            tb["card_headline"] = f"{entity_scores[0]['label']} VS {entity_scores[1]['label']}"
            tb["eyebrow"] = "HEAD-TO-HEAD SCORE"

    if sum(1 for b in cleaned[1:-1] if b.get("archetype") in _DATA_2D) < 2 and len(entity_scores) >= 2:
        for i in range(2, len(cleaned) - 1):
            if cleaned[i].get("archetype") in ("real_photo", "cinematic_scene", "stat_card"):
                if len(year_trend) >= 2:
                    cleaned[i]["archetype"] = "true_chart"
                    cleaned[i]["chart_points"] = [{"label": p["label"], "value": p["value"]} for p in year_trend]
                    cleaned[i]["card_headline"] = "TRAJECTORY SHIFT"
                else:
                    cleaned[i]["archetype"] = "horizontal_bar_vs"
                    cleaned[i]["chart_points"] = [{"label": r["label"], "value": r["value"]} for r in entity_scores[:3]]
                    cleaned[i]["card_headline"] = "POWER SCORE GAP"
                cleaned[i]["eyebrow"] = "DATA COMPARISON"
                break

    body_idxs = list(range(1, len(cleaned) - 1))
    topic_places = _detect_places_ordered(topic)

    def _lock_map(b: Dict):
        bp = _detect_places_ordered(f"{b.get('caption_text','')} {b.get('card_headline','')}")
        low_b = f"{b.get('caption_text','')} {topic}".lower()
        if ("new delhi" in low_b or "delhi" in low_b) and "NEW DELHI" not in bp[:1]:
            bp = ["NEW DELHI"] + [p for p in bp if p not in ("NEW DELHI", "INDIA")]
        elif ("india" in low_b or "bharat" in low_b) and not any(p in ("INDIA", "NEW DELHI") for p in bp[:1]):
            bp = ["INDIA"] + [p for p in bp if p != "INDIA"]
        merged = bp + [p for p in topic_places if p not in bp]
        p_from = merged[0] if merged else "NEW DELHI"
        p_to = next((p for p in merged[1:] if p != p_from and not ({p, p_from} <= {"INDIA", "NEW DELHI"})), "INDO-PACIFIC")
        b["archetype"] = "map_zoom"
        b["map_from"] = p_from
        b["map_to"] = p_to
        b["eyebrow"] = "TACTICAL GEO-LINK"
        b["card_headline"] = f"{p_from} → {p_to} IMPACT"
        if not b.get("stat_value"):
            m_num = re.search(r"(?:rank\s*#?\d+|#\d+|\d+\.\d+)", f"{b.get('caption_text','')} {topic}", re.I)
            b["stat_value"] = m_num.group(0).upper() if m_num else "LIVE LINK"

    map_idxs = [i for i in body_idxs if cleaned[i].get("archetype") == "map_zoom"]
    if map_idxs:
        _lock_map(cleaned[map_idxs[0]])
        for ex in map_idxs[1:]:
            cleaned[ex]["archetype"] = "real_photo"
    else:
        best_mi, best_sc = -1, -1
        for i in body_idxs:
            if cleaned[i].get("archetype") in _DATA_2D:
                continue
            blob = f"{cleaned[i].get('caption_text','')} {cleaned[i].get('card_headline','')}"
            sc = len(_detect_places_ordered(blob)) * 3 + (4 if re.search(r"\b(delhi|indo-pacific|region|asia|global|diplomatic|border|ocean|corridor)\b", blob, re.I) else 0)
            if sc > best_sc:
                best_sc, best_mi = sc, i
        if best_mi >= 0 and best_sc >= 3:
            _lock_map(cleaned[best_mi])

    def _assign_blender_payload(b: Dict, tmpl: str):
        b["archetype"] = "blender_3d_scene"
        b["blender_template"] = tmpl
        places = _detect_places_ordered(f"{b.get('caption_text','')} {topic}")
        p1 = places[0] if len(places) >= 1 else "NEW DELHI"
        p2 = places[1] if len(places) >= 2 else "INDO-PACIFIC"
        hl = (b.get("card_headline") or b.get("stat_label") or topic[:22]).upper()[:22]
        if _is_hinglish(hl):
            hl = f"{p1} POWER SHIFT"
        m_num = re.search(r"(?:rank\s*#?\d+|#\d+|\d+\.\d+%?)", f"{b.get('stat_value','')} {b.get('caption_text','')}", re.I)
        metric = (b.get("stat_value") or (m_num.group(0).upper() if m_num else "3D BRIEF"))[:14]
        items = entity_scores[:4] if len(entity_scores) >= 2 else [
            {"label": p1[:8], "value": 85, "display": metric, "highlight": True},
            {"label": p2[:8], "value": 68, "display": "RIVAL"},
            {"label": "REGION", "value": 52, "display": "AVG"},
        ]
        if tmpl == "3d_bar_monolith" and len(year_trend) >= 2:
            items = year_trend[:4]
        b["blender_payload"] = {
            "template": tmpl,
            "headline": hl,
            "subtitle": f"{p1} - {p2}",
            "metric": metric,
            "items": items,
        }

    for b in cleaned:
        if b.get("archetype") in ("ai_3d_video", "blender_3d_scene"):
            b["archetype"] = "real_photo"

    if eff_mode == "broadcast_a":
        picked = []
        for ci in (0, len(cleaned) - 1, len(cleaned) // 2):
            if len(picked) >= 2 or ci < 0 or ci >= len(cleaned):
                continue
            if cleaned[ci].get("archetype") not in _DATA_2D and cleaned[ci].get("archetype") != "map_zoom":
                cleaned[ci]["archetype"] = "ai_3d_video"
                picked.append(ci)

    elif eff_mode == "blender_3d":
        tmpls = ["3d_podium_rank", "3d_relief_globe", "3d_bar_monolith", "3d_cutaway_stage"]
        order = [0, len(cleaned) // 3, (2 * len(cleaned)) // 3, len(cleaned) - 1] + body_idxs
        used_i, t_idx = set(), 0
        for ci in order:
            if t_idx >= 4 or ci in used_i or ci < 0 or ci >= len(cleaned):
                continue
            if cleaned[ci].get("archetype") in _DATA_2D or cleaned[ci].get("archetype") == "map_zoom":
                continue
            if any(abs(ci - p) == 1 for p in used_i) and t_idx < 3:
                continue
            _assign_blender_payload(cleaned[ci], tmpls[t_idx % len(tmpls)])
            used_i.add(ci)
            t_idx += 1

    else:
        tmpls = ["3d_podium_rank", "3d_relief_globe", "3d_cutaway_stage"]
        b_order = [0, len(cleaned) // 2, len(cleaned) - 1] + body_idxs
        b_used, t_idx = set(), 0
        for ci in b_order:
            if t_idx >= 3 or ci in b_used or ci < 0 or ci >= len(cleaned):
                continue
            if cleaned[ci].get("archetype") in _DATA_2D or cleaned[ci].get("archetype") == "map_zoom":
                continue
            if any(abs(ci - p) == 1 for p in b_used):
                continue
            _assign_blender_payload(cleaned[ci], tmpls[t_idx % len(tmpls)])
            b_used.add(ci)
            t_idx += 1

        for ci in body_idxs:
            if cleaned[ci].get("archetype") == "real_photo" and ci not in b_used:
                cleaned[ci]["archetype"] = "ai_3d_video"
                break

    print(f"[V26-StudioMode:{eff_mode}] Locked visual plan -> {[b.get('archetype') for b in cleaned]}")
    return eff_mode
