"""Smart 153-Effect Auto-Selector (48 SkilledCut + 105 Global Trending)."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

REGISTRY_PATH = Path(__file__).resolve().parent.parent / "assets" / "effects_registry.json"

ROLE_DEFAULTS = {
    "hook": ["tr_crash_zoom_impact", "sk_lean_in", "tr_speed_ramp_pulse", "tr_hormozi_karaoke_pop", "sk_backdrop_word"],
    "setup": ["tr_newspaper_highlighter", "sk_split_headline", "tr_macos_window_reveal", "tr_google_search_bar_type", "sk_headline_box"],
    "twist": ["tr_redacted_classified", "tr_dolly_zoom_vertigo", "tr_3d_parallax_depth", "tr_whip_pan_blur", "sk_moody_grade"],
    "proof": ["tr_kpi_odometer_counter", "sk_growth_graph", "tr_animated_bar_race", "tr_polaroid_evidence_drop", "tr_verified_badge_stamp"],
    "cta": ["sk_comment_box", "tr_youtube_sub_bell_bar", "tr_ios_notification_stack", "tr_quote_call_out_card"],
}


@lru_cache(maxsize=1)
def load_effects_registry() -> Dict[str, Any]:
    if not REGISTRY_PATH.exists():
        return {"total_effects": 0, "effects": []}
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def list_all_effects(pack: Optional[str] = None, category: Optional[str] = None) -> List[Dict[str, Any]]:
    effects = load_effects_registry().get("effects", [])
    if pack:
        effects = [e for e in effects if e.get("pack") == pack]
    if category:
        effects = [e for e in effects if e.get("category") == category]
    return effects


def get_effect_by_id(effect_id: str) -> Optional[Dict[str, Any]]:
    for e in load_effects_registry().get("effects", []):
        if e.get("id") == effect_id:
            return e
    return None


def pick_effect_for_beat(
    text: str,
    role: str = "setup",
    recent_ids: Sequence[str] = (),
    prefer_pack: Optional[str] = None,
) -> Dict[str, Any]:
    """Scores all 153 effects against beat text + role, avoiding recent repeats."""
    effects = list_all_effects(pack=prefer_pack) or list_all_effects()
    if not effects:
        return {"id": "sk_headline_box", "name": "Headline box", "engine": "KineticTypeEngine"}

    hay = (text or "").lower()
    tokens = set(re.findall(r"[a-z0-9]+", hay))
    recent_set = set(recent_ids[-4:])

    scored: List[tuple[float, Dict[str, Any]]] = []
    _BANNED_AUTO_EFFECTS = {
        "sk_tier_list", "sk_shortcut_rain", "sk_glass_widgets", "sk_orbit",
        "sk_pause_and_point", "sk_pile_up", "sk_fan_build", "sk_phone_fan",
        "sk_lineup", "tr_floating_emoji_burst", "tr_map_flight_arc",
        "tr_dm_inbox_flood", "tr_live_stream_chat_scroll", "tr_matrix_code_rain",
        "tr_thermal_infrared_cam", "tr_night_vision_green", "sk_uninstall_glitch",
        # V10: Remove cheesy floating boxes & harsh B&W/sepia filters from random auto-picks
        "sk_pastel_word", "sk_countdown_flip", "sk_select_and_resize", "sk_the_bill",
        "tr_noir_high_contrast_bw", "tr_sepia_archive_grade", "tr_calendar_date_flip",
        "tr_timeline_horizontal_scrub", "tr_cursor_click_ripple", "tr_curved_badge_text",
        "sk_before_after_swipe", "tr_before_after_wipe", "sk_red_collage", "sk_cover_star",
        "tr_sticky_note_pop", "sk_checklist", "tr_bullet_list_stagger", "sk_spotlight",
        "tr_target_lock_zoom", "tr_target_reticle", "tr_sniper_scope", "tr_breaking_news_ticker",
    }
    _clean_metric_txt = re.sub(r"\b(?:19|20)\d{2}\b", "", text or "")
    _is_metric_stat = bool(re.search(
        r"(?:\d+(?:\.\d+)?\s*(?:%|x|cr|crore|lakh|k|m|b|t)\b|[₹$€]\s*\d)",
        _clean_metric_txt, re.I
    ))
    for eff in effects:
        eid = eff["id"]
        if eid in _BANNED_AUTO_EFFECTS:
            continue
        if eff.get("engine") == "DataHudEngine" and not _is_metric_stat:
            continue
        score = 0.0
        for kw in eff.get("triggers", []):
            if " " in kw:
                if kw in hay:
                    score += 3.0
            elif kw in tokens or (len(kw) >= 4 and kw in hay):
                score += 2.0
        if eid in ROLE_DEFAULTS.get(role, []):
            score += 1.5
        if eff.get("pack") == "skilledcut":
            score += 0.35
        if eid in recent_set:
            score -= 10.0
        scored.append((score, eff))

    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]
