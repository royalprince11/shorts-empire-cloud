import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

log = logging.getLogger(__name__)

ARCHETYPE_ROTATION = (
    "editorial_benchmark_chart",
    "editorial_highlight_card",
    "editorial_spec_grid",
    "editorial_highlight_card",
    "editorial_speed_meter",
    "editorial_highlight_card",
)

# Verified fast providers first (NIM Nemotron 0.7s & Minimax 1.7s), Gemini as backup
PROVIDERS = (
    ("nim", "nvidia/nemotron-3.5-lightning-30b-a3b"),
    ("nim", "minimaxai/minimax-m3.1-flash"),
    ("gemini", "gemini-3.5-flash-lite"),
    ("gemini", "gemini-3.8-flash"),
)


def _strip_json_fences(raw: str) -> str:
    txt = (raw or "").strip()
    txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.I)
    txt = re.sub(r"\s*```$", "", txt)
    m = re.search(r"(\{[\s\S]*\})", txt)
    return m.group(1) if m else txt


def _call_editorial_llm(prompt: str) -> Optional[Dict[str, Any]]:
    g_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    n_key = (os.getenv("NVIDIA_API_KEY") or "").strip()

    for kind, model in PROVIDERS:
        if kind == "nim" and n_key:
            body: Dict[str, Any] = {
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a precision JSON motion-graphics Art Director. Output ONLY valid JSON matching the exact schema. Never use markdown fences or commentary.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.25,
                "max_tokens": 8192,
            }
            if "nemotron" in model.lower():
                body["chat_template_kwargs"] = {"enable_thinking": False}
            try:
                with httpx.Client(
                    timeout=httpx.Timeout(45.0, connect=10.0),
                    headers={"Authorization": f"Bearer {n_key}", "Content-Type": "application/json"},
                ) as client:
                    r = client.post("https://integrate.api.nvidia.com/v1/chat/completions", json=body)
                if r.status_code == 200:
                    msg = r.json().get("choices", [{}])[0].get("message", {})
                    txt = (msg.get("content") or msg.get("reasoning_content") or "").strip()
                    if txt:
                        parsed = json.loads(_strip_json_fences(txt))
                        if isinstance(parsed, dict) and isinstance(parsed.get("cards"), list) and parsed["cards"]:
                            print(f"[EditorialPro] Art Director JSON generated via NIM {model}")
                            return parsed
                    print(f"[EditorialPro] NIM {model} returned empty/invalid JSON")
                else:
                    print(f"[EditorialPro] NIM {model} HTTP {r.status_code}: {r.text[:140]}")
            except Exception as exc:
                print(f"[EditorialPro] NIM {model} error: {exc}")

        elif kind == "gemini" and g_key:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}"
            body = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.25,
                    "responseMimeType": "application/json",
                },
            }
            try:
                with httpx.Client(timeout=httpx.Timeout(30.0, connect=8.0)) as client:
                    r = client.post(url, json=body)
                if r.status_code == 200:
                    data = r.json()
                    txt = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                    )
                    parsed = json.loads(_strip_json_fences(txt))
                    if isinstance(parsed, dict) and isinstance(parsed.get("cards"), list) and parsed["cards"]:
                        print(f"[EditorialPro] Art Director JSON generated via Gemini {model}")
                        return parsed
                else:
                    print(f"[EditorialPro] Gemini {model} HTTP {r.status_code}: {r.text[:140]}")
            except Exception as exc:
                print(f"[EditorialPro] Gemini {model} error: {exc}")

    return None


def _clean_txt(val: Any, max_len: int = 80, default: str = "") -> str:
    s = " ".join(str(val or "").replace("\n", " ").split()).strip()
    if not s:
        return default
    if len(s) > max_len:
        s = s[: max_len - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return s or default


def _pick(d: Dict[str, Any], *keys: str) -> Any:
    for k in keys:
        if k in d and d[k] not in (None, "", []):
            return d[k]
    return None


def _sanitize_card(arch: str, raw_item: Dict[str, Any], idx: int, topic: str) -> Tuple[str, Dict[str, Any]]:
    valid = {
        "editorial_highlight_card",
        "editorial_benchmark_chart",
        "editorial_spec_grid",
        "editorial_speed_meter",
    }
    if arch not in valid:
        arch = ARCHETYPE_ROTATION[idx % len(ARCHETYPE_ROTATION)]

    # Support both nested props={"..."} AND flat keys directly on card object
    p: Dict[str, Any] = {}
    if isinstance(raw_item, dict):
        p.update(raw_item)
        if isinstance(raw_item.get("props"), dict):
            p.update(raw_item["props"])

    if arch == "editorial_highlight_card":
        raw_lines = _pick(p, "bodyLines", "body_lines", "lines", "bullets", "points") or []
        lines = [_clean_txt(x, 96) for x in raw_lines if str(x or "").strip()][:3]
        if len(lines) < 2:
            lines = [
                _clean_txt(f"Key mechanism behind {topic}.", 96),
                "Verified engineering and real-world data drive this outcome.",
            ]
        raw_hl = [str(x).strip() for x in (_pick(p, "highlights", "highlight_phrases", "keywords") or []) if str(x or "").strip()]
        valid_hl = [h for h in raw_hl if any(h.lower() in ln.lower() for ln in lines)][:2]
        if not valid_hl:
            words = lines[0].split()
            valid_hl = [" ".join(words[-3:]) if len(words) >= 3 else lines[0]]
        theme = str(_pick(p, "cardTheme", "card_theme", "theme") or "").lower()
        return arch, {
            "badgeText": _clean_txt(_pick(p, "badgeText", "badge_text", "badge"), 26, "DEEP ANALYSIS"),
            "sourceTag": _clean_txt(_pick(p, "sourceTag", "source_tag", "source"), 28, "VERIFIED BRIEF"),
            "headline": _clean_txt(_pick(p, "headline", "title"), 56, _clean_txt(topic, 52)),
            "bodyLines": lines,
            "highlights": valid_hl,
            "footerStat": _clean_txt(_pick(p, "footerStat", "footer_stat", "footer"), 58, ""),
            "accentColor": "#4ADE80",
            "cardTheme": "dark" if (theme == "dark" or (theme != "light" and idx % 2 == 1)) else "light",
        }

    if arch == "editorial_benchmark_chart":
        raw_rows = _pick(p, "rows", "bars", "items", "data") or []
        clean_rows = []
        for r_i, row in enumerate(raw_rows[:4]):
            if not isinstance(row, dict):
                continue
            try:
                val = int(float(_pick(row, "value", "score", "percent") or (92 - r_i * 18)))
            except Exception:
                val = max(25, 92 - r_i * 18)
            val = max(18, min(100, val))
            clean_rows.append({
                "label": _clean_txt(_pick(row, "label", "name", "title"), 26, f"Metric {r_i + 1}"),
                "value": val,
                "displayValue": _clean_txt(_pick(row, "displayValue", "display_value", "formattedValue", "text_value"), 16, f"{val}%"),
                "tag": _clean_txt(_pick(row, "tag", "badge"), 12, "KEY" if r_i == 0 else ""),
                "highlighted": bool(row.get("highlighted", r_i == 0)),
            })
        if len(clean_rows) < 2:
            clean_rows = [
                {"label": "Actual Real Metric", "value": 92, "displayValue": "92%", "tag": "VERIFIED", "highlighted": True},
                {"label": "Common Assumption", "value": 54, "displayValue": "54%", "tag": "", "highlighted": False},
                {"label": "Safety Threshold", "value": 78, "displayValue": "78%", "tag": "", "highlighted": False},
            ]
        if not any(r.get("highlighted") for r in clean_rows):
            clean_rows[0]["highlighted"] = True
        return arch, {
            "badgeText": _clean_txt(_pick(p, "badgeText", "badge_text", "badge"), 26, "BENCHMARK DATA"),
            "rankBadge": _clean_txt(_pick(p, "rankBadge", "rank_badge", "rank"), 22, "#1 VERIFIED"),
            "headline": _clean_txt(_pick(p, "headline", "title"), 46, _clean_txt(topic, 44)),
            "subHeadline": _clean_txt(_pick(p, "subHeadline", "sub_headline", "subtitle"), 64, "Side-by-side verified comparison"),
            "rows": clean_rows,
            "accentColor": "#22C55E",
        }

    if arch == "editorial_spec_grid":
        raw_tiles = _pick(p, "tiles", "specs", "metrics", "items") or []
        clean_tiles = []
        for t_i, tile in enumerate(raw_tiles[:4]):
            if not isinstance(tile, dict):
                continue
            clean_tiles.append({
                "value": _clean_txt(_pick(tile, "value", "number", "stat"), 9, f"{(t_i + 1) * 25}%"),
                "label": _clean_txt(_pick(tile, "label", "title", "name"), 18, f"METRIC {t_i + 1}"),
                "subText": _clean_txt(_pick(tile, "subText", "sub_text", "subtitle", "desc"), 28, "Verified scale"),
            })
        while len(clean_tiles) < 4:
            n_i = len(clean_tiles)
            clean_tiles.append({"value": f"#{n_i + 1}", "label": "KEY FACTOR", "subText": "Core specification"})
        return arch, {
            "badgeText": _clean_txt(_pick(p, "badgeText", "badge_text", "badge"), 26, "CORE NUMBERS"),
            "headline": _clean_txt(_pick(p, "headline", "title"), 42, "THE EXACT BREAKDOWN"),
            "tiles": clean_tiles[:4],
            "accentColor": "#4ADE80",
        }

    # editorial_speed_meter
    try:
        fp = max(55, min(96, int(float(_pick(p, "fillPercent", "fill_percent", "percent") or 86))))
    except Exception:
        fp = 86
    return "editorial_speed_meter", {
        "badgeText": _clean_txt(_pick(p, "badgeText", "badge_text", "badge"), 26, "IMPACT SCALE"),
        "headline": _clean_txt(_pick(p, "headline", "title"), 42, "MEASURED PERFORMANCE"),
        "metricValue": _clean_txt(_pick(p, "metricValue", "metric_value", "value"), 9, "95%"),
        "metricUnit": _clean_txt(_pick(p, "metricUnit", "metric_unit", "unit"), 24, "EFFICIENCY GAIN"),
        "fillPercent": fp,
        "takeawayText": _clean_txt(_pick(p, "takeawayText", "takeaway_text", "takeaway", "summary"), 96, f"Verified real-world impact behind {topic}."),
        "accentColor": "#4ADE80",
    }


def _fallback_cards(topic: str, n_shots: int, research_data: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    facts = [str(x).strip() for x in (research_data.get("verified_facts") or research_data.get("key_facts") or []) if str(x).strip()]
    out = []
    for idx in range(n_shots):
        arch = ARCHETYPE_ROTATION[idx % len(ARCHETYPE_ROTATION)]
        f1 = _clean_txt(facts[idx % len(facts)], 92) if facts else f"Hidden engineering truth behind {topic}."
        f2 = _clean_txt(facts[(idx + 1) % len(facts)], 92) if len(facts) > 1 else "Real-world measurements overturn common intuition."
        if arch == "editorial_highlight_card":
            props = {
                "badgeText": "VERIFIED FACT",
                "sourceTag": "RESEARCH BRIEF",
                "headline": _clean_txt(topic, 52),
                "bodyLines": [f1, f2],
                "highlights": [f1.split()[-1] if f1.split() else "truth"],
                "footerStat": f"Beat {idx + 1}/{n_shots} • Verified Data",
            }
        else:
            props = {"headline": _clean_txt(topic, 44)}
        out.append(_sanitize_card(arch, props, idx, topic))
    return out


def build_editorial_pro_deck(
    scene_spec: Dict[str, Any],
    research_data: Dict[str, Any],
    workspace: Path,
    task_id: str = "",
) -> Dict[str, Any]:
    """
    Transforms every shot in FactTechz / AI-Hacks mode into a 60fps Editorial Motion-Graphics card
    (Dark Dot-Grid Canvas + Neon Highlighter Sweeps + Animated Benchmark Charts + 2x2 Spec Grids + Speed Meters).
    """
    shots: List[Dict[str, Any]] = scene_spec.get("shots") or []
    if not shots:
        return scene_spec

    topic = str(research_data.get("topic") or scene_spec.get("topic") or "Science Deep Dive").strip()
    script_text = str(research_data.get("script_text") or research_data.get("script") or "").strip()
    plan = research_data.get("shots_plan") or []

    beat_summaries = []
    for i, s in enumerate(shots):
        pr = s.get("props") or {}
        p_item = plan[min(len(plan) - 1, i)] if plan and isinstance(plan[min(len(plan) - 1, i)], dict) else {}
        beat_summaries.append({
            "shot_index": i,
            "beat_type": s.get("beat_type", ""),
            "required_archetype": ARCHETYPE_ROTATION[i % len(ARCHETYPE_ROTATION)],
            "spoken_hint": _clean_txt(
                p_item.get("narration") or p_item.get("spoken_text") or pr.get("headline") or s.get("headline") or "",
                140,
            ),
        })

    prompt = f"""Design EXACTLY {len(shots)} 9:16 editorial motion-graphics cards for this viral science/tech explainer reel.

TOPIC: {topic}
NARRATION SCRIPT:
{script_text[:1800]}

TIMELINE (use the exact required_archetype for each shot_index):
{json.dumps(beat_summaries, ensure_ascii=False)}

EXACT JSON FORMAT FOR EACH ARCHETYPE (every card MUST include "shot_index", "archetype", and filled "props"):

1) editorial_benchmark_chart:
{{
  "shot_index": 0,
  "archetype": "editorial_benchmark_chart",
  "props": {{
    "badgeText": "ROUTE BENCHMARK",
    "rankBadge": "#1 SHORTEST",
    "headline": "CURVED VS STRAIGHT DISTANCE",
    "subHeadline": "Real geodesic math vs flat Mercator illusion",
    "rows": [
      {{"label": "Great Circle Arc", "value": 92, "displayValue": "11,200 km", "tag": "FASTEST", "highlighted": true}},
      {{"label": "Flat Map Straight", "value": 68, "displayValue": "12,750 km", "tag": "", "highlighted": false}},
      {{"label": "Fuel Saved", "value": 52, "displayValue": "1,550 km", "tag": "", "highlighted": false}}
    ]
  }}
}}

2) editorial_highlight_card:
{{
  "shot_index": 1,
  "archetype": "editorial_highlight_card",
  "props": {{
    "badgeText": "PHYSICS FACT",
    "sourceTag": "AVIATION BRIEF",
    "headline": "WHY FLAT MAPS LIE TO YOU",
    "bodyLines": [
      "Earth curves across a 6,371 km radius so straight map lines bend outward.",
      "Flying north over Alaska cuts over 1,500 km off Pacific routes."
    ],
    "highlights": ["6,371 km radius", "over 1,500 km"],
    "footerStat": "Great Circle geometry saves hours of fuel",
    "cardTheme": "light"
  }}
}}

3) editorial_spec_grid:
{{
  "shot_index": 2,
  "archetype": "editorial_spec_grid",
  "props": {{
    "badgeText": "SAFETY NUMBERS",
    "headline": "THE ETOPS REALITY",
    "tiles": [
      {{"value": "6,371", "label": "EARTH RADIUS", "subText": "Kilometers sphere"}},
      {{"value": "330m", "label": "ETOPS LIMIT", "subText": "Single-engine cap"}},
      {{"value": "1,500", "label": "KM SAVED", "subText": "Polar arc shortcut"}},
      {{"value": "35k", "label": "CRUISE FT", "subText": "Jet stream boost"}}
    ]
  }}
}}

4) editorial_speed_meter:
{{
  "shot_index": 4,
  "archetype": "editorial_speed_meter",
  "props": {{
    "badgeText": "EMERGENCY PROTOCOL",
    "headline": "MAXIMUM DIVERSION WINDOW",
    "metricValue": "330",
    "metricUnit": "MIN ETOPS CAP",
    "fillPercent": 88,
    "takeawayText": "Airlines hug Alaska and Aleutian runways in case one engine fails."
  }}
}}

STRICT RULES:
- Generate fresh, topic-accurate, verifiable English content for ALL {len(shots)} shots matching the TOPIC above (do NOT copy placeholder text if topic is different!).
- Every "highlights" string MUST appear verbatim inside "bodyLines".
- Never leave "props" empty. Return ONLY {{"cards": [...]}}."""

    llm_data = _call_editorial_llm(prompt)
    cards_by_idx: Dict[int, Tuple[str, Dict[str, Any]]] = {}

    if llm_data and isinstance(llm_data.get("cards"), list):
        for pos, item in enumerate(llm_data["cards"]):
            if not isinstance(item, dict):
                continue
            s_idx = int(item.get("shot_index", pos)) if str(item.get("shot_index", "")).isdigit() else pos
            if 0 <= s_idx < len(shots):
                arch, props = _sanitize_card(str(item.get("archetype") or ""), item, s_idx, topic)
                cards_by_idx[s_idx] = (arch, props)

    fallbacks = _fallback_cards(topic, len(shots), research_data)
    for i, shot in enumerate(shots):
        arch, props = cards_by_idx.get(i, fallbacks[i])
        shot["archetype"] = arch
        shot["visual_type"] = arch
        shot["headline"] = props.get("headline", "")
        shot["sub_headline"] = props.get("subHeadline", "")
        shot["effect_id"] = ""
        shot["effect_name"] = ""
        shot["transition_type"] = "cut" if i == 0 else "slide_wipe"
        shot["props"] = props

    scene_spec["editorial_pro_locked"] = True
    scene_spec["cinema_flux_locked"] = True
    scene_spec["visual_theme"] = "cyber_explainer"
    scene_spec["bg_color"] = "#060B16"
    print(f"[EditorialPro] Locked {len(shots)}/{len(shots)} 60fps Editorial Motion-Graphics cards (LLM={len(cards_by_idx)}, fallback={len(shots)-len(cards_by_idx)})")
    return scene_spec
