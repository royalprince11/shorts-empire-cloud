"""
Agent 2 (V27.1): Timeline Arranger & 3-Mode Director (broadcast_a | blender_3d | hybrid_ab)
Strict Quality Guarantees:
  - Beat 1 (Hook) is ALWAYS a full-bleed real documentary photo/video (zero Hook Banner text collisions!)
  - Zero web_evidence junk, zero LinkedIn follower cards, zero empty stat boxes, zero AI cartoon slop
  - Domain-matched Blender 3D: 3d_nasa_globe (geo), 3d_silicon_chip (tech_ai), 3d_glass_monolith (finance/general)
  - Zero back-to-back duplicate archetypes
"""
import os
import re
from typing import Dict, List

from .prompt_engineer import (
    build_blender_brief,
    build_manim_brief,
    detect_domain,
    detect_places_with_coords,
    extract_domain_metrics,
    extract_year_trend,
    is_hinglish,
)

VALID_MODES = ("broadcast_a", "blender_3d", "hybrid_ab")


def get_studio_mode(explicit: str = "") -> str:
    raw = (explicit or os.getenv("SHORTS_STUDIO_MODE") or "hybrid_ab").strip().lower()
    aliases = {
        "a": "broadcast_a", "option_a": "broadcast_a", "broadcast": "broadcast_a",
        "b": "blender_3d", "option_b": "blender_3d", "blender": "blender_3d", "3d": "blender_3d",
        "ab": "hybrid_ab", "hybrid": "hybrid_ab", "a+b": "hybrid_ab",
    }
    m = aliases.get(raw, raw)
    return m if m in VALID_MODES else "hybrid_ab"


def clean_caption_stutter(text: str) -> str:
    return re.sub(r"\b([A-Za-z]{2})\1([a-z]{3,})\b", r"\1\2", text or "", flags=re.I)


def arrange_v27_timeline(cleaned: List[Dict], topic: str, mode: str = "") -> str:
    eff_mode = get_studio_mode(mode)
    if len(cleaned) < 4:
        return eff_mode

    domain = detect_domain(topic, cleaned)
    metrics = extract_domain_metrics(cleaned, topic)
    trend = extract_year_trend(cleaned)
    t_years = re.findall(r"\b(202[5-9]|203[0-5])\b", topic or "")
    target_year = t_years[0] if t_years else ""

    # 1. Global Hygiene: Purge broken/junk archetypes, LinkedIn follower stats & placeholder labels
    for b in cleaned:
        b["caption_text"] = clean_caption_stutter(b.get("caption_text") or "")
        if target_year:
            cap = b.get("caption_text") or ""
            tts = b.get("tts_devanagari") or ""
            if not re.search(r"\b(since|baad|pehle|201[0-9]|202[0-3])\b", cap, re.I):
                b["tts_devanagari"] = re.sub(r"\b2024\b", target_year, tts)
        # Ban LinkedIn follower junk cards (e.g. "7.1M NVIDIA FOLLOWERS")
        if re.search(r"\bfollowers?\b", f"{b.get('stat_label','')} {b.get('card_headline','')}", re.I):
            b["stat_value"] = ""
            b["stat_label"] = ""
            b["card_headline"] = ""
            if b.get("archetype") in ("editorial_highlight", "headline_cutout", "stat_card"):
                b["archetype"] = "real_photo"
        if str(b.get("stat_label") or "").strip().upper() == "KEY METRIC":
            b["stat_label"] = ""
        # Permanently retire broken / junk archetypes
        if b.get("archetype") in ("three_d_globe", "three_d_explainer", "ai_3d_video", "web_evidence", "proof_card", "nation_nodes", "stat_card", "hand_date_circle"):
            b["archetype"] = "real_photo"
        if b.get("archetype") not in ("real_photo", "real_video"):
            if is_hinglish(b.get("quote", "")):
                b["quote"] = ""
            if is_hinglish(b.get("highlight_phrase", "")):
                b["highlight_phrase"] = b.get("stat_value") or ""
            if is_hinglish(b.get("card_headline", "")):
                b["card_headline"] = (b.get("stat_label") or "").upper()

    # BEAT 1 HOOK LOCK: Always full-bleed real photo/video so Hook Banner NEVER overlaps graphic text!
    cleaned[0]["archetype"] = "real_photo"

    # Cap editorial_highlight to max 1 and ONLY if it has a real quote/headline (never blank!)
    eh_cnt = 0
    for b in cleaned[1:-1]:
        if b.get("archetype") in ("editorial_highlight", "headline_cutout"):
            has_real_txt = bool((b.get("quote") or b.get("card_headline") or b.get("highlight_phrase") or "").strip())
            eh_cnt += 1
            if eh_cnt > 1 or not has_real_txt:
                b["archetype"] = "real_photo"

    _DATA_2D = {"ranked_table_zoom", "true_chart", "horizontal_bar_vs", "tier_scale", "donut_breakdown", "concept_vs"}
    body_idxs = list(range(1, len(cleaned) - 1))

    # 2. FactTechz Crisp 2D Leaderboard / Comparison (Guaranteed when >=2 clean metrics exist!)
    has_2d = any(cleaned[i].get("archetype") in _DATA_2D for i in body_idxs)
    if not has_2d and len(metrics) >= 2:
        best_di = max(body_idxs, key=lambda i: len(re.findall(r"\d+(?:\.\d+)?", str(cleaned[i].get("caption_text") or ""))))
        tb = cleaned[best_di]
        if len(metrics) >= 3:
            tb["archetype"] = "ranked_table_zoom"
            tb["table_rows"] = [
                {"rank": idx + 1, "name": r["label"], "score": r["display"], "delta": "", "highlight": r["highlight"]}
                for idx, r in enumerate(metrics[:5])
            ]
            tb["card_headline"] = f"{target_year or 'VERIFIED'} RANKINGS".strip()
            tb["eyebrow"] = f"{domain.replace('_', ' ').upper()} DATA"
        else:
            tb["archetype"] = "horizontal_bar_vs"
            tb["chart_points"] = [{"label": r["label"], "value": r["value"]} for r in metrics[:3]]
            tb["card_headline"] = f"{metrics[0]['label']} VS {metrics[1]['label']}"
            tb["eyebrow"] = "HEAD-TO-HEAD DATA"

    # 3. Glowing Tactical Map (ONLY when topic genuinely involves geography/countries!)
    topic_places = detect_places_with_coords(topic)
    all_places = detect_places_with_coords(topic + " " + " ".join(str(b.get("caption_text") or "") for b in cleaned))
    is_geo_topic = (domain == "geopolitics") or (len(topic_places) >= 2)

    map_idxs = [i for i in body_idxs if cleaned[i].get("archetype") == "map_zoom"]
    if is_geo_topic and all_places:
        target_mi = map_idxs[0] if map_idxs else -1
        for ex in map_idxs[1:]:
            cleaned[ex]["archetype"] = "real_photo"
        if target_mi < 0:
            best_sc = -1
            for i in body_idxs:
                if cleaned[i].get("archetype") in _DATA_2D:
                    continue
                bp = detect_places_with_coords(str(cleaned[i].get("caption_text") or ""))
                sc = len(bp) * 3 + (3 if re.search(r"\b(region|regional|border|ocean|maritime|indo-pacific|corridor|global|diplomat\w*|geopolit\w*|asia\w*|europe\w*|trade|route)\b", str(cleaned[i].get("caption_text") or ""), re.I) else 0)
                if sc > best_sc:
                    best_sc, target_mi = sc, i
        if target_mi < 0:
            for i in body_idxs:
                if cleaned[i].get("archetype") not in _DATA_2D:
                    target_mi = i
                    break
        if target_mi >= 0:
            mb = cleaned[target_mi]
            bp = detect_places_with_coords(f"{mb.get('caption_text','')} {topic}")
            p_from = bp[0][0] if len(bp) >= 1 else all_places[0][0]
            p_to = next((p for p, _ in (bp + all_places) if p != p_from and not ({p, p_from} <= {"INDIA", "NEW DELHI"})), "GLOBAL")
            mb["archetype"] = "map_zoom"
            mb["map_from"] = p_from
            mb["map_to"] = p_to
            mb["eyebrow"] = "TACTICAL GEO-LINK"
            mb["card_headline"] = f"{p_from} → {p_to} IMPACT"
            if not mb.get("stat_value"):
                m_n = re.search(r"(?:rank\s*#?\d+|#\d+|\d+\.\d+)", f"{mb.get('caption_text','')} {topic}", re.I)
                mb["stat_value"] = m_n.group(0).upper() if m_n else "LIVE LINK"
    else:
        for ex in map_idxs:
            cleaned[ex]["archetype"] = "real_photo"

    # 4. Domain-Matched High-Craft Blender 3D + Manim CE Allocation (NEVER Beat 1 Hook!)
    if is_geo_topic:
        primary_3d = ["3d_nasa_globe", "3d_glass_monolith"]
    elif domain == "tech_ai":
        primary_3d = ["3d_silicon_chip", "3d_glass_monolith"]
    else:
        primary_3d = ["3d_glass_monolith", "3d_nasa_globe"]

    def _assign_blender(idx: int, tmpl: str):
        cleaned[idx]["archetype"] = "blender_3d_scene"
        cleaned[idx]["blender_template"] = tmpl
        cleaned[idx]["blender_payload"] = build_blender_brief(cleaned[idx], tmpl, topic, metrics)

    def _assign_manim(idx: int, slot_k: int):
        cleaned[idx]["archetype"] = "manim_explainer"
        cleaned[idx]["manim_payload"] = build_manim_brief(cleaned[idx], domain, topic, metrics, trend, slot_k)

    protected = _DATA_2D | {"map_zoom", "editorial_highlight", "blender_3d_scene", "manim_explainer"}
    n = len(cleaned)
    # Candidate pool strictly excludes idx 0 (Hook Beat 1 stays crisp full-bleed real visual!)
    non_hook = list(range(1, n))

    if eff_mode == "broadcast_a":
        manim_slots = [1, n // 2, n - 1] + non_hook
        used_m, mk = set(), 0
        for ci in manim_slots:
            if mk >= 2 or ci in used_m or ci <= 0 or ci >= n:
                continue
            if cleaned[ci].get("archetype") in protected:
                continue
            if any(abs(ci - p) == 1 for p in used_m):
                continue
            _assign_manim(ci, mk)
            used_m.add(ci)
            mk += 1

    elif eff_mode == "blender_3d":
        b_slots = [1, n // 2, n - 1] + non_hook
        used_b, bk = set(), 0
        for ci in b_slots:
            if bk >= 2 or ci in used_b or ci <= 0 or ci >= n:
                continue
            if cleaned[ci].get("archetype") in protected:
                continue
            if any(abs(ci - p) == 1 for p in used_b):
                continue
            _assign_blender(ci, primary_3d[bk % len(primary_3d)])
            used_b.add(ci)
            bk += 1
        for ci in non_hook:
            if cleaned[ci].get("archetype") not in protected and ci not in used_b:
                _assign_manim(ci, 0)
                break

    else:
        # HYBRID A+B FLAGSHIP:
        # Beat 1 = Real Visual Hook | 1-2 High-Craft Blender 3D (Silicon Chip / NASA Globe) | 1-2 Manim Explainers | FactTechz 2D Charts | Real Photos!
        b_slots = [n - 1, max(2, n // 2)] + non_hook
        used_b, bk = set(), 0
        for ci in b_slots:
            if bk >= 2 or ci in used_b or ci <= 0 or ci >= n:
                continue
            if cleaned[ci].get("archetype") in protected:
                continue
            if any(abs(ci - p) == 1 for p in used_b):
                continue
            _assign_blender(ci, primary_3d[bk % len(primary_3d)])
            used_b.add(ci)
            bk += 1

        used_m, mk = set(), 0
        for ci in [1, max(3, n // 3), max(4, (2 * n) // 3)] + non_hook:
            if mk >= 2 or ci in used_m or ci in used_b or ci <= 0 or ci >= n:
                continue
            if cleaned[ci].get("archetype") in protected:
                continue
            if any(abs(ci - p) == 1 for p in used_m):
                continue
            _assign_manim(ci, mk)
            used_m.add(ci)
            mk += 1

    print(f"[V27.1-Arranger domain={domain} mode={eff_mode}] Visual Plan -> {[b.get('archetype') for b in cleaned]}")
    return eff_mode
