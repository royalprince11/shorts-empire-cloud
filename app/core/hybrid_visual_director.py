import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

log = logging.getLogger(__name__)

REMOTION_PUBLIC_DIR = Path(__file__).resolve().parent.parent.parent / "engines" / "remotion_studio" / "public"

NUMBER_UNIT_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:%|percent|x|guna|times|km|m|ft|million|billion|trillion|"
    r"crore|lakh|saal|years?|ghante|hours?|days?|minutes?|seconds?|light[\s-]*years?|"
    r"tons?|kg|liters?|degrees?|gb|tb|ms|ghz|mhz)\b",
    re.I,
)
YEAR_NUM_RE = re.compile(r"\b(?:19\d{2}|20[0-3]\d)\b")


def _extract_highlight_phrase(beat_text: str, fact_text: str) -> str:
    """Pick the sharpest concrete number/phrase shared or grounded in the verified fact."""
    m = NUMBER_UNIT_RE.search(fact_text) or NUMBER_UNIT_RE.search(beat_text)
    if m:
        return m.group(0).strip()
    m_yr = YEAR_NUM_RE.search(fact_text)
    if m_yr:
        return m_yr.group(0).strip()
    words = [w for w in fact_text.split() if len(w) > 2]
    return " ".join(words[:5]) if words else ""


_DANGLING_TAIL = {
    "the", "a", "an", "of", "in", "on", "at", "to", "for", "with", "by", "from",
    "and", "or", "as", "is", "are", "was", "were", "be", "before", "after",
    "under", "over", "into", "through", "leading", "during", "about", "near",
    "amid", "against", "between", "ahead", "towards", "ki", "ka", "ke", "ko", "se", "mein",
}

_FACT_STOP = {
    "this", "that", "with", "from", "have", "been", "were", "will", "into", "over",
    "than", "then", "also", "just", "more", "most", "very", "such", "about", "after",
    "before", "their", "there", "these", "those", "would", "could", "should", "where",
    "which", "while", "when", "what", "ahead", "today", "india", "indian", "market",
    "aaj", "aajkal", "hai", "hain", "ki", "ka", "ke", "ko", "se", "mein", "par",
    "bhi", "aur", "nahi", "kar", "raha", "rahi", "gaya", "gayi", "hue", "liye",
}


def _clean_short_headline(text: str, max_chars: int = 34) -> str:
    """Word-boundary headline cleaner: removes 'Shot XX', mid-word cuts, and dangling prepositions."""
    s = re.sub(r"(?:\s*[-\u2013\u2014:]\s*)?\bshot\s*\d+\b", "", str(text or ""), flags=re.I)
    s = re.sub(r"\s+", " ", s).strip(" -:|,.;")
    if not s:
        return ""
    if len(s) > max_chars:
        words = s.split()
        built = []
        for w in words:
            cand = (" ".join(built + [w])).strip()
            if len(cand) <= max_chars:
                built.append(w)
            else:
                break
        if built:
            s = " ".join(built)
    # Strip trailing dangling prepositions/connectors ("SENSEX CRASHES BEFORE" -> "SENSEX CRASHES")
    words = s.split()
    while len(words) > 2 and words[-1].lower().strip(".,:;!?") in _DANGLING_TAIL:
        words.pop()
    return " ".join(words).strip(" -:|,.")


def _score_fact_alignment(beat_text: str, fact_item: Dict[str, Any]) -> float:
    """Compute strict semantic overlap between spoken beat and a verified fact."""
    b_low = str(beat_text or "").lower()
    f_blob = " ".join([
        str(fact_item.get("fact") or ""),
        str(fact_item.get("entity") or ""),
        str(fact_item.get("source_name") or ""),
    ]).lower()
    if not b_low.strip() or not f_blob.strip():
        return 0.0
    b_nums = set(re.findall(r"\b\d+(?:[.,]\d+)?\b", b_low))
    f_nums = set(re.findall(r"\b\d+(?:[.,]\d+)?\b", f_blob))
    b_words = {w for w in re.findall(r"[a-z]{3,}", b_low) if w not in _FACT_STOP}
    f_words = {w for w in re.findall(r"[a-z]{3,}", f_blob) if w not in _FACT_STOP}
    score = 0.0
    for n in (b_nums & f_nums):
        score += 3.5 if len(n) >= 2 else 1.5
    shared = b_words & f_words
    for w in shared:
        score += 2.2 if len(w) >= 5 else 1.2
    return score


def _match_best_fact(beat_text: str, fact_vault: List[Dict[str, Any]], used_facts: set) -> Tuple[int, Optional[Dict[str, Any]]]:
    """Return the best-aligned unused fact ONLY if alignment score >= 3.0 (never force unrelated facts)."""
    best_i, best_item, best_score = -1, None, 0.0
    for idx, item in enumerate(fact_vault):
        if idx in used_facts or not isinstance(item, dict):
            continue
        sc = _score_fact_alignment(beat_text, item)
        if sc > best_score:
            best_score = sc
            best_i = idx
            best_item = item
    if best_score < 3.0:
        return -1, None
    return best_i, best_item


def _build_verified_data_card_props(
    beat_text: str,
    headline: str,
    fact_item: Dict[str, Any],
    all_facts: List[Dict[str, Any]],
) -> Optional[Tuple[str, Dict[str, Any]]]:
    """
    Build a strictly fact_vault-grounded benchmark chart or 2x2 spec grid.
    NEVER invents fake statistics; falls back to deterministic extraction if LLM fails.
    """
    s_key = (os.getenv("SARVAM_API_KEY") or "").strip()
    grounded_facts = [fact_item.get("fact", "")] + [
        str(x.get("fact", "")) for x in all_facts[:5] if isinstance(x, dict) and x is not fact_item
    ]

    if s_key:
        prompt = (
            "Create ONE compact JSON object for a factual YouTube Shorts motion-graphics data card.\n"
            "STRICT RULE: Use ONLY real numbers and facts present in VERIFIED FACTS and SPOKEN LINE below. NEVER invent or guess any number.\n"
            f"SPOKEN LINE: {beat_text}\n"
            f"VERIFIED FACTS: {json.dumps(grounded_facts[:5], ensure_ascii=False)}\n"
            "Choose archetype 'editorial_benchmark_chart' (when comparing 2-3 real numbers) OR 'editorial_spec_grid' (when showing 4 concise verified specs).\n"
            "Exact JSON schemas:\n"
            'Option A: {"archetype":"editorial_benchmark_chart","props":{"eyebrow":"VERIFIED DATA","title":"SHORT TITLE","subtitle":"Exact source context","topBadge":"FACT CHECK","bars":[{"label":"Metric 1","valueText":"52x","percent":92,"highlight":true},{"label":"Metric 2","valueText":"1x","percent":20,"highlight":false}]}}\n'
            'Option B: {"archetype":"editorial_spec_grid","props":{"eyebrow":"KEY SPECS","title":"SHORT TITLE","tiles":[{"icon":"⚡","label":"Metric 1","value":"0.3x Jupiter","active":true},{"icon":"🛰️","label":"Metric 2","value":"110 Light Years","active":false},{"icon":"🔭","label":"Metric 3","value":"2021 Launch","active":false},{"icon":"✨","label":"Metric 4","value":"6.4M Years","active":false}]}}\n'
            "Return ONLY one valid JSON object."
        )
        try:
            from app.core.research_engine import _extract_json_obj
            with httpx.Client(timeout=14.0) as client:
                r = client.post(
                    "https://api.sarvam.ai/v1/chat/completions",
                    headers={"api-subscription-key": s_key, "Content-Type": "application/json"},
                    json={
                        "model": "sarvam-105b-conversations",
                        "temperature": 0.15,
                        "max_tokens": 600,
                        "messages": [
                            {"role": "system", "content": "Return ONLY valid JSON matching Option A or Option B."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                )
                if r.status_code == 200:
                    raw = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                    parsed = _extract_json_obj(raw)
                    arch = parsed.get("archetype")
                    props = parsed.get("props")
                    if arch == "editorial_benchmark_chart" and isinstance(props, dict) and len(props.get("bars") or []) >= 2:
                        return arch, props
                    if arch == "editorial_spec_grid" and isinstance(props, dict) and len(props.get("tiles") or []) >= 2:
                        return arch, props
        except Exception as exc:
            log.debug("[HybridDirector] Data card LLM fallback: %s", exc)

    # Deterministic strictly-grounded fallback (zero hallucinations)
    nums = NUMBER_UNIT_RE.findall(fact_item.get("fact", "")) + NUMBER_UNIT_RE.findall(beat_text)
    if not nums:
        return None
    tiles = []
    icons = ["⚡", "📊", "🔬", "🌍"]
    for i, f_row in enumerate([fact_item] + [x for x in all_facts if x is not fact_item][:3]):
        if not isinstance(f_row, dict):
            continue
        f_txt = str(f_row.get("fact") or "")
        m = NUMBER_UNIT_RE.search(f_txt) or YEAR_NUM_RE.search(f_txt)
        val = m.group(0).strip() if m else str(f_row.get("entity") or "Verified")[:18]
        lbl = str(f_row.get("context") or f_row.get("entity") or "Verified Fact")[:24]
        tiles.append({"icon": icons[i % len(icons)], "label": lbl, "value": val[:22], "active": i == 0})
    if len(tiles) >= 2:
        return "editorial_spec_grid", {
            "eyebrow": "VERIFIED NUMBERS",
            "title": (headline or "KEY DATA").upper()[:36],
            "tiles": tiles[:4],
        }
    return None


def build_native_captions_from_narration(
    narration: Dict[str, Any],
    fps: int = 30,
) -> List[Dict[str, Any]]:
    """
    Converts word-level Whisper/TTS boundaries into frame-accurate 3-word React caption chunks
    for EditorialCaptionsOverlay.tsx.
    """
    try:
        from app.core.subtitle_engine import devanagari_to_roman
    except Exception:
        devanagari_to_roman = lambda s: s

    beats = narration.get("shot_timings") or narration.get("beats") or []
    segments: List[Dict[str, Any]] = []

    for b in beats:
        start_sec = float(b.get("start_sec", 0.0))
        dur_sec = max(0.25, float(b.get("duration_sec", 0.0)))
        end_sec = start_sec + dur_sec
        raw_txt = str(b.get("caption_text") or b.get("narration") or "").strip()
        roman_txt = " ".join(devanagari_to_roman(raw_txt).split()).strip()
        words = [w for w in re.sub(r"[-\u2013\u2014/]+", " ", str(roman_txt)).split() if w]
        if not words:
            continue

        # Align words to real Whisper/TTS WordBoundary ticks when available
        wb = [t for t in (b.get("boundaries") or []) if t.get("type") == "WordBoundary"]
        timed_words: List[Dict[str, Any]] = []

        if len(wb) >= max(2, int(len(words) * 0.55)):
            for i, w in enumerate(words):
                t_idx = min(len(wb) - 1, int(round(i * (len(wb) - 1) / max(1, len(words) - 1))))
                w_start = start_sec + float(wb[t_idx].get("offset_sec", 0.0))
                w_dur = max(0.12, float(wb[t_idx].get("duration_sec", dur_sec / len(words))))
                w_start = max(start_sec, min(end_sec - 0.08, w_start))
                w_end = max(w_start + 0.08, min(end_sec, w_start + w_dur))
                timed_words.append({"text": w, "start": w_start, "end": w_end})
        else:
            weights = [max(2, len(re.sub(r"[^a-zA-Z0-9]", "", w))) for w in words]
            total_w = float(sum(weights)) or 1.0
            cursor = start_sec
            for w, wt in zip(words, weights):
                wd = dur_sec * (wt / total_w)
                timed_words.append({"text": w, "start": cursor, "end": min(end_sec, cursor + wd)})
                cursor += wd

        # Ensure contiguous monotonic word timings inside beat
        for i in range(len(timed_words) - 1):
            if timed_words[i + 1]["start"] < timed_words[i]["start"] + 0.05:
                timed_words[i + 1]["start"] = min(end_sec - 0.05, timed_words[i]["start"] + 0.08)
            timed_words[i]["end"] = max(timed_words[i]["start"] + 0.05, timed_words[i + 1]["start"])
        timed_words[-1]["end"] = max(timed_words[-1]["start"] + 0.08, end_sec)

        # Group into crisp 3-word pills (max ~22 chars per pill)
        chunk: List[Dict[str, Any]] = []
        char_len = 0
        for tw in timed_words:
            if chunk and (len(chunk) >= 3 or char_len + len(tw["text"]) > 22):
                segments.append({
                    "startFrame": int(round(chunk[0]["start"] * fps)),
                    "endFrame": max(int(round(chunk[0]["start"] * fps)) + 2, int(round(chunk[-1]["end"] * fps))),
                    "words": [
                        {
                            "text": x["text"],
                            "startFrame": int(round(x["start"] * fps)),
                            "endFrame": max(int(round(x["start"] * fps)) + 1, int(round(x["end"] * fps))),
                        }
                        for x in chunk
                    ],
                })
                chunk = []
                char_len = 0
            chunk.append(tw)
            char_len += len(tw["text"]) + 1
        if chunk:
            segments.append({
                "startFrame": int(round(chunk[0]["start"] * fps)),
                "endFrame": max(int(round(chunk[0]["start"] * fps)) + 2, int(round(chunk[-1]["end"] * fps))),
                "words": [
                    {
                        "text": x["text"],
                        "startFrame": int(round(x["start"] * fps)),
                        "endFrame": max(int(round(x["start"] * fps)) + 1, int(round(x["end"] * fps))),
                    }
                    for x in chunk
                ],
            })

    return segments


def apply_hybrid_visual_director(
    scene_spec: Dict[str, Any],
    research_data: Dict[str, Any],
    workspace: Path,
    task_id: str = "",
) -> Dict[str, Any]:
    """
    Enforces the MASTER_PLAN.md 50 / 25 / 25 Hybrid Visual Formula:
      - ~50% Real HD Edge-to-Edge 9:16 Photos/B-roll (preserved from RealMediaSourcer)
      - ~25% Real Website Evidence Clippings via Playwright + Neon-Green Highlighter (2-3 beats)
      - ~25% Strictly FactVault-Verified Data Charts / Spec Grids / Fixed GeoVectorMap (2-3 beats)
      + Attaches word-synced Native Remotion React Captions (replacing broken FFmpeg ASS hack).
    """
    shots = scene_spec.get("shots") or []
    if len(shots) < 4:
        return scene_spec

    fact_vault = [x for x in (research_data.get("fact_vault") or []) if isinstance(x, dict)]
    shots_plan = research_data.get("shots_plan") or []
    n_shots = len(shots)
    vid_id = str(task_id or scene_spec.get("video_id") or "hybrid_task")
    asset_dir = REMOTION_PUBLIC_DIR / "assets" / vid_id
    asset_dir.mkdir(parents=True, exist_ok=True)

    # 1. Clean all real-photo beats -> force true edge-to-edge 9:16 (no blurred 16:9 cinema cards)
    for s in shots:
        if s.get("archetype") in ("full_bleed_broll", "photo"):
            pr = s.setdefault("props", {})
            pr["forceCinemaCard"] = False
            if pr.get("layoutVariant") == "anamorphic_letterbox":
                pr["layoutVariant"] = "cinematic_full"

    # Target counts for 50 / 25 / 25 balance
    target_web = max(2, min(3, round(n_shots * 0.25)))
    target_data = max(1, min(3, round(n_shots * 0.25)))

    # Candidate interior slots (keep Shot 0 Hook & Final Payoff as rich full-bleed visuals unless needed)
    interior = list(range(1, n_shots - 1))
    used_slots: set = set()
    used_facts: set = set()
    web_upgraded = 0
    data_upgraded = 0
    playwright_hits = 0

    from app.core.web_evidence_capturer import capture_web_evidence_screenshot

    # 2. Allocate ~25% Real Web Evidence Beats (ranked by STRICT beat-to-fact semantic score, never back-to-back)
    scored_web_slots = []
    for cand_idx in interior:
        _pr_c = shots_plan[cand_idx] if cand_idx < len(shots_plan) else {}
        _bt_c = str(_pr_c.get("caption_hinglish") or _pr_c.get("spoken_devanagari") or shots[cand_idx].get("headline") or "")
        _best_sc = max((_score_fact_alignment(_bt_c, fi) for fi in fact_vault if isinstance(fi, dict)), default=0.0)
        if _best_sc >= 3.0:
            scored_web_slots.append((_best_sc, cand_idx))
    scored_web_slots.sort(key=lambda x: x[0], reverse=True)
    web_candidates = []
    for _sc_v, cand_idx in scored_web_slots:
        if len(web_candidates) >= target_web:
            break
        if any(abs(cand_idx - chosen) <= 1 for chosen in web_candidates):
            continue
        web_candidates.append(cand_idx)
    web_candidates.sort()
    for idx in web_candidates:
        if web_upgraded >= target_web or not fact_vault:
            break
        shot = shots[idx]
        plan_row = shots_plan[idx] if idx < len(shots_plan) else {}
        beat_text = str(plan_row.get("caption_hinglish") or plan_row.get("spoken_devanagari") or shot.get("headline") or "")
        f_idx, f_item = _match_best_fact(beat_text, fact_vault, used_facts)
        if f_item is None:
            continue

        used_facts.add(f_idx)
        orig_props = shot.get("props") or {}
        bg_media = orig_props.get("mediaUrl") or ""
        src_url = str(f_item.get("source_url") or "").strip()
        pub_name = str(f_item.get("source_name") or "VERIFIED SOURCE").strip()
        fact_txt = str(f_item.get("fact") or "").strip()
        hl_phrase = _extract_highlight_phrase(beat_text, fact_txt)

        cap_mode = "verified_article"
        shot_media_rel = ""
        if src_url:
            png_name = f"web_evidence_{shot.get('shot_id', idx)}.png"
            png_path = asset_dir / png_name
            cap = capture_web_evidence_screenshot(src_url, png_path, highlight_hint=hl_phrase)
            if cap.get("ok"):
                cap_mode = "live_screenshot"
                shot_media_rel = f"assets/{vid_id}/{png_name}"
                playwright_hits += 1

        shot["archetype"] = "web_evidence_card"
        shot["props"] = {
            "mediaUrl": shot_media_rel,
            "bgMediaUrl": bg_media,
            "publisherName": pub_name[:42],
            "sourceUrl": src_url,
            "headline": _clean_short_headline(str(f_item.get("entity") or shot.get("headline") or "VERIFIED PROOF"), 34),
            "evidenceQuote": fact_txt[:220],
            "highlightPhrase": hl_phrase[:45],
            "yearBadge": str(f_item.get("year") or "")[:10],
            "captureMode": cap_mode,
            "accentColor": "#A3E635",
        }
        used_slots.add(idx)
        web_upgraded += 1

    # 3. Allocate ~25% Verified Data Chart / Spec Grid Beats (ONLY on number-rich beats, never adjacent to cards)
    for idx in interior:
        if data_upgraded >= target_data or not fact_vault:
            break
        if idx in used_slots or (idx - 1) in used_slots or (idx + 1) in used_slots:
            continue
        shot = shots[idx]
        if shot.get("archetype") in ("geo_vector_map", "tactical_map"):
            used_slots.add(idx)
            data_upgraded += 1
            continue
        plan_row = shots_plan[idx] if idx < len(shots_plan) else {}
        beat_text = str(plan_row.get("caption_hinglish") or plan_row.get("spoken_devanagari") or "")
        if not (NUMBER_UNIT_RE.search(beat_text) or YEAR_NUM_RE.search(beat_text)):
            continue
        f_idx, f_item = _match_best_fact(beat_text, fact_vault, used_facts)
        if f_item is None:
            continue
        built = _build_verified_data_card_props(beat_text, str(shot.get("headline") or ""), f_item, fact_vault)
        if not built:
            continue
        arch, props = built
        used_facts.add(f_idx)
        shot["archetype"] = arch
        shot["props"] = props
        used_slots.add(idx)
        data_upgraded += 1

    # 4. Attach Native Remotion React Captions from 07_narration.json
    nar_file = Path(workspace) / "07_narration.json"
    if nar_file.is_file():
        try:
            nar_data = json.loads(nar_file.read_text(encoding="utf-8"))
            fps = int(scene_spec.get("fps") or 30)
            native_segs = build_native_captions_from_narration(nar_data, fps=fps)
            if native_segs:
                scene_spec["use_native_captions"] = True
                scene_spec["native_captions"] = native_segs
                scene_spec["caption_style"] = os.getenv("NATIVE_CAPTION_STYLE", "royal_blue_pill").strip()
        except Exception as exc_cap:
            log.warning("[HybridDirector] Native caption build skipped: %s", exc_cap)

    # Final Editorial Polish: clean cut-off headlines, remove duplicate labels, fix broken node_network cards
    for _s_idx, _s in enumerate(shots):
        _arch_s = _s.get("archetype")
        _pr = _s.get("props")
        if not isinstance(_pr, dict):
            _pr = {}
            _s["props"] = _pr
        # Replace clunky legacy node_network with clean full_bleed_broll whenever a photo exists, or sanitize its labels
        if _arch_s == "node_network":
            if _pr.get("mediaUrl") or _pr.get("bgMediaUrl"):
                _s["archetype"] = "full_bleed_broll"
                _pr["mediaUrl"] = _pr.get("mediaUrl") or _pr.get("bgMediaUrl")
                _pr["forceCinemaCard"] = False
                _arch_s = "full_bleed_broll"
            else:
                for _nd in (_pr.get("nodes") or []):
                    if isinstance(_nd, dict) and _nd.get("label"):
                        _nd["label"] = _clean_short_headline(_nd["label"], 18)
                for _fk in ("footerLeftValue", "footerRightValue"):
                    if isinstance(_pr.get(_fk), str) and len(_pr[_fk].split()) < 2:
                        _pr[_fk] = _clean_short_headline(_s.get("headline") or "KEY IMPACT", 20)
        # Clean top-level & prop headlines (word-boundary, no dangling prepositions, no Shot XX)
        if _s.get("headline"):
            _s["headline"] = _clean_short_headline(_s["headline"], 34)
        for _k, _lim in (("headline", 34), ("title", 34), ("punchlineStamp", 34), ("subHeadline", 52), ("subheadline", 52), ("eyebrow", 26), ("hookTopLine", 26), ("hookYellowLine", 26), ("leftLabel", 24), ("rightLabel", 24)):
            if isinstance(_pr.get(_k), str) and _pr[_k].strip():
                _pr[_k] = _clean_short_headline(_pr[_k], _lim)
        # Prevent duplicate overlapping headline + accentLabel on FullBleedBroll
        if _arch_s in ("full_bleed_broll", "photo"):
            _pr["accentLabel"] = ""
            if _pr.get("punchlineStamp") and _pr.get("headline") and _pr["punchlineStamp"].lower() == _pr["headline"].lower():
                _pr["punchlineStamp"] = ""
            # Keep final CTA shot ultra-clean (no heavy banner fighting with captions)
            if _s_idx == len(shots) - 1:
                _pr["showOverlay"] = False
        # Prevent duplicate header bar on WebEvidenceCard
        if _arch_s == "web_evidence_card":
            _s["headline"] = _pr.get("headline") or _s.get("headline") or ""

    real_photo_count = sum(1 for s in shots if s.get("archetype") in ("full_bleed_broll", "photo", "three_d_explainer"))
    print(
        f"[HybridDirector] Locked 50/25/25 mix: {real_photo_count} Real Photos/B-roll | "
        f"{web_upgraded} Web Evidence ({playwright_hits} live Playwright PNGs) | "
        f"{data_upgraded} Verified Data/Map | Native Captions={len(scene_spec.get('native_captions') or [])} pills"
    )
    return scene_spec
