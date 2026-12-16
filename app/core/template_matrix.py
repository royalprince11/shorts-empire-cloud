"""
10 x 10 = 100 Modular Template Matrix (`TEMPLATE_MATRIX`) & Anti-Repeat Look Director.

Combines 10 Structural Layouts x 10 Niche Design Themes into 100 unique,
high-contrast vertical studio templates (`<theme_id>__<layout_id>`), passing
structured `template_id` and `themeTokens` down into Remotion compositions.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# 10 STRUCTURAL LAYOUTS
# ---------------------------------------------------------------------------
STRUCTURAL_LAYOUTS: Dict[str, Dict[str, Any]] = {
    "full_bleed_doc": {
        "layout_id": "full_bleed_doc",
        "archetype": "full_bleed_broll",
        "fallback_archetype": "three_d_explainer",
        "layout_variants": ["cinematic_full", "split_reveal", "archival_plate"],
        "requires_media": True,
        "supports_video": True,
        "max_consecutive": 1,
    },
    "three_d_explainer": {
        "layout_id": "three_d_explainer",
        "archetype": "three_d_explainer",
        "fallback_archetype": "full_bleed_broll",
        "layout_variants": ["studio_stage", "floating_depth", "spotlight_orbit"],
        "requires_media": True,
        "supports_video": True,
        "max_consecutive": 1,
    },
    "split_versus": {
        "layout_id": "split_versus",
        "archetype": "comparison_split",
        "fallback_archetype": "full_bleed_broll",
        "layout_variants": ["versus_duel", "split_ledger", "contrast_panels"],
        "requires_media": False,
        "supports_video": False,
        "max_consecutive": 1,
    },
    "tilted_proof_card": {
        "layout_id": "tilted_proof_card",
        "archetype": "news_highlight_cutout",
        "fallback_archetype": "paper_collage",
        "layout_variants": ["tilted_3d_card", "press_tearout", "pinboard_note"],
        "requires_media": False,
        "supports_video": False,
        "max_consecutive": 1,
    },
    "tactical_geo_map": {
        "layout_id": "tactical_geo_map",
        "archetype": "tactical_map",
        "fallback_archetype": "geo_vector_map",
        "layout_variants": ["radar_hud", "corridor_trace", "satellite_focus"],
        "requires_media": True,
        "supports_video": True,
        "max_consecutive": 1,
    },
    "timeline_sequence": {
        "layout_id": "timeline_sequence",
        "archetype": "timeline_reveal",
        "fallback_archetype": "paper_collage",
        "layout_variants": ["vertical_spine", "milestone_steps", "chronicle_rail"],
        "requires_media": False,
        "supports_video": False,
        "max_consecutive": 1,
    },
    "stat_plaque_focus": {
        "layout_id": "stat_plaque_focus",
        "archetype": "rapid_stat_burst",
        "fallback_archetype": "stat_bar_chart",
        "layout_variants": ["red_plaque_stat", "hero_counter", "impact_metric"],
        "requires_media": False,
        "supports_video": False,
        "max_consecutive": 1,
    },
    "four_d_portrait_depth": {
        "layout_id": "four_d_portrait_depth",
        "archetype": "four_d_depth_scene",
        "fallback_archetype": "three_d_explainer",
        "layout_variants": ["parallax_cutout", "layered_profile", "rim_lit_portrait"],
        "requires_media": True,
        "supports_video": False,
        "max_consecutive": 1,
    },
    "before_after_reveal": {
        "layout_id": "before_after_reveal",
        "archetype": "animated_stat_comparison",
        "fallback_archetype": "comparison_split",
        "layout_variants": ["split_wipe", "delta_bar", "contrast_shift"],
        "requires_media": False,
        "supports_video": False,
        "max_consecutive": 1,
    },
    "rapid_broll_montage": {
        "layout_id": "rapid_broll_montage",
        "archetype": "media_cutaway",
        "fallback_archetype": "full_bleed_broll",
        "layout_variants": ["whip_montage", "evidence_plate", "inset_frame"],
        "requires_media": True,
        "supports_video": True,
        "max_consecutive": 1,
    },
}


# ---------------------------------------------------------------------------
# 10 NICHE DESIGN THEMES (DISTINCT VISUAL GRAMMAR & TOKENS)
# ---------------------------------------------------------------------------
NICHE_DESIGN_THEMES: Dict[str, Dict[str, Any]] = {
    "crime_noir": {
        "theme_id": "crime_noir",
        "visual_theme": "kinetic_mythbuster",
        "bg_color": "#07080D",
        "card_bg": "#0F111A",
        "primary_color": "#EF4444",
        "secondary_color": "#F8FAFC",
        "accent_color": "#F59E0B",
        "highlight_color": "#EF4444",
        "font_style": "headline_condensed",
        "transition": "cut",
        "caption_style": "noir_crimson_outline",
        "motion_curve": "snap_decel",
        "badge_style": "classified_stamp",
        "surface_mode": "scanline_noir",
        "pacing_profile": "rapid_action",
        "card_tilt_deg": -2.6,
        "border_radius": 8,
    },
    "tech_3d_studio": {
        "theme_id": "tech_3d_studio",
        "visual_theme": "cyber_explainer",
        "bg_color": "#040B18",
        "card_bg": "#0A192F",
        "primary_color": "#0EA5E9",
        "secondary_color": "#FACC15",
        "accent_color": "#38BDF8",
        "highlight_color": "#38BDF8",
        "font_style": "tech_geometric",
        "transition": "slide_wipe",
        "caption_style": "cyan_edge_stroke",
        "motion_curve": "elastic_spring",
        "badge_style": "spec_pill",
        "surface_mode": "grid_hud",
        "pacing_profile": "tech_precision",
        "card_tilt_deg": 0.0,
        "border_radius": 18,
    },
    "finance_editorial": {
        "theme_id": "finance_editorial",
        "visual_theme": "editorial_doc",
        "bg_color": "#0E1117",
        "card_bg": "#151B26",
        "primary_color": "#10B981",
        "secondary_color": "#FBBF24",
        "accent_color": "#34D399",
        "highlight_color": "#FBBF24",
        "font_style": "serif_editorial",
        "transition": "slide_wipe",
        "caption_style": "gold_ledger_outline",
        "motion_curve": "editorial_glide",
        "badge_style": "ticker_tape",
        "surface_mode": "paper_grain",
        "pacing_profile": "forensic_deep_dive",
        "card_tilt_deg": 0.8,
        "border_radius": 12,
    },
    "history_archival": {
        "theme_id": "history_archival",
        "visual_theme": "editorial_doc",
        "bg_color": "#16120E",
        "card_bg": "#211A14",
        "primary_color": "#D97706",
        "secondary_color": "#FDE68A",
        "accent_color": "#B45309",
        "highlight_color": "#F59E0B",
        "font_style": "serif_editorial",
        "transition": "crossfade",
        "caption_style": "parchment_ink_stroke",
        "motion_curve": "archival_drift",
        "badge_style": "wax_folio",
        "surface_mode": "paper_grain",
        "pacing_profile": "forensic_deep_dive",
        "card_tilt_deg": -1.4,
        "border_radius": 6,
    },
    "sports_stadium": {
        "theme_id": "sports_stadium",
        "visual_theme": "sports_broadcast",
        "bg_color": "#030B1A",
        "card_bg": "#0B1B36",
        "primary_color": "#F97316",
        "secondary_color": "#FACC15",
        "accent_color": "#38BDF8",
        "highlight_color": "#FACC15",
        "font_style": "headline_condensed",
        "transition": "flash_cut",
        "caption_style": "broadcast_slam_stroke",
        "motion_curve": "explosive_pop",
        "badge_style": "scoreboard_tag",
        "surface_mode": "clean_studio",
        "pacing_profile": "rapid_action",
        "card_tilt_deg": 0.0,
        "border_radius": 14,
    },
    "geopolitics_tactical": {
        "theme_id": "geopolitics_tactical",
        "visual_theme": "geo_cosmic_doc",
        "bg_color": "#060B18",
        "card_bg": "#0D1A30",
        "primary_color": "#FF4A2A",
        "secondary_color": "#F5B93C",
        "accent_color": "#38BDF8",
        "highlight_color": "#F5B93C",
        "font_style": "tech_geometric",
        "transition": "slide_wipe",
        "caption_style": "tactical_amber_stroke",
        "motion_curve": "vector_lock",
        "badge_style": "intel_brief",
        "surface_mode": "grid_hud",
        "pacing_profile": "investigative_mystery",
        "card_tilt_deg": -0.6,
        "border_radius": 10,
    },
    "science_lab": {
        "theme_id": "science_lab",
        "visual_theme": "cyber_explainer",
        "bg_color": "#041219",
        "card_bg": "#08202B",
        "primary_color": "#06B6D4",
        "secondary_color": "#A3E635",
        "accent_color": "#38BDF8",
        "highlight_color": "#A3E635",
        "font_style": "tech_geometric",
        "transition": "crossfade",
        "caption_style": "lab_clean_stroke",
        "motion_curve": "precision_ease",
        "badge_style": "telemetry_chip",
        "surface_mode": "grid_hud",
        "pacing_profile": "tech_precision",
        "card_tilt_deg": 0.0,
        "border_radius": 16,
    },
    "culture_viral": {
        "theme_id": "culture_viral",
        "visual_theme": "kinetic_mythbuster",
        "bg_color": "#110D10",
        "card_bg": "#1D141B",
        "primary_color": "#FB7185",
        "secondary_color": "#FDE047",
        "accent_color": "#38BDF8",
        "highlight_color": "#FDE047",
        "font_style": "headline_condensed",
        "transition": "cut",
        "caption_style": "viral_yellow_outline",
        "motion_curve": "bouncy_hook",
        "badge_style": "halftone_sticker",
        "surface_mode": "halftone_press",
        "pacing_profile": "storyteller_rhythm",
        "card_tilt_deg": -2.0,
        "border_radius": 18,
    },
    "biography_cinema": {
        "theme_id": "biography_cinema",
        "visual_theme": "case_study_essay",
        "bg_color": "#090D16",
        "card_bg": "#121928",
        "primary_color": "#E11D48",
        "secondary_color": "#F5B93C",
        "accent_color": "#94A3B8",
        "highlight_color": "#F5B93C",
        "font_style": "serif_editorial",
        "transition": "crossfade",
        "caption_style": "cinema_warm_outline",
        "motion_curve": "cinema_push",
        "badge_style": "chapter_plate",
        "surface_mode": "paper_grain",
        "pacing_profile": "storyteller_rhythm",
        "card_tilt_deg": 0.0,
        "border_radius": 14,
    },
    "breaking_dispatch": {
        "theme_id": "breaking_dispatch",
        "visual_theme": "kinetic_mythbuster",
        "bg_color": "#09090B",
        "card_bg": "#141418",
        "primary_color": "#DC2626",
        "secondary_color": "#FACC15",
        "accent_color": "#F8FAFC",
        "highlight_color": "#FACC15",
        "font_style": "headline_condensed",
        "transition": "cut",
        "caption_style": "breaking_high_contrast",
        "motion_curve": "snap_decel",
        "badge_style": "red_plaque",
        "surface_mode": "clean_studio",
        "pacing_profile": "rapid_action",
        "card_tilt_deg": -1.2,
        "border_radius": 10,
    },
}


def build_theme_tokens(theme_id: str) -> Dict[str, Any]:
    """Builds the structured `themeTokens` object consumed by Python & Remotion."""
    t = NICHE_DESIGN_THEMES.get(theme_id) or NICHE_DESIGN_THEMES["breaking_dispatch"]
    return {
        "themeId": t["theme_id"],
        "colors": {
            "bg": t["bg_color"],
            "cardBg": t["card_bg"],
            "primary": t["primary_color"],
            "secondary": t["secondary_color"],
            "accent": t["accent_color"],
            "highlight": t["highlight_color"],
        },
        "fontStyle": t["font_style"],
        "transition": t["transition"],
        "captionStyle": t["caption_style"],
        "motionCurve": t["motion_curve"],
        "badgeStyle": t["badge_style"],
        "surfaceMode": t["surface_mode"],
        "cardTiltDeg": t["card_tilt_deg"],
        "borderRadius": t["border_radius"],
    }


def _build_template_matrix() -> Dict[str, Dict[str, Any]]:
    matrix: Dict[str, Dict[str, Any]] = {}
    for theme_id, theme_cfg in NICHE_DESIGN_THEMES.items():
        tokens = build_theme_tokens(theme_id)
        for layout_id, layout_cfg in STRUCTURAL_LAYOUTS.items():
            template_id = f"{theme_id}__{layout_id}"
            matrix[template_id] = {
                "template_id": template_id,
                "theme_id": theme_id,
                "layout_id": layout_id,
                "archetype": layout_cfg["archetype"],
                "fallback_archetype": layout_cfg["fallback_archetype"],
                "layout_variant": layout_cfg["layout_variants"][0],
                "layout_variants": list(layout_cfg["layout_variants"]),
                "requires_media": layout_cfg["requires_media"],
                "supports_video": layout_cfg["supports_video"],
                "visual_theme": theme_cfg["visual_theme"],
                "pacing_profile": theme_cfg["pacing_profile"],
                "theme_tokens": tokens,
            }
    return matrix


# 10 x 10 = 100 Modular Template Matrix
TEMPLATE_MATRIX: Dict[str, Dict[str, Any]] = _build_template_matrix()

# Legacy alias map so existing code querying TEMPLATE_SKINS or CATEGORY_SKIN_POOLS works seamlessly
TEMPLATE_SKINS: Dict[str, Dict[str, Any]] = dict(NICHE_DESIGN_THEMES)
TEMPLATE_SKINS.update({
    "editorial_noir": NICHE_DESIGN_THEMES["history_archival"],
    "cyber_hud": NICHE_DESIGN_THEMES["tech_3d_studio"],
    "paper_dossier": NICHE_DESIGN_THEMES["crime_noir"],
    "broadcast_stadium": NICHE_DESIGN_THEMES["sports_stadium"],
    "crimson_shock": NICHE_DESIGN_THEMES["breaking_dispatch"],
    "emerald_growth": NICHE_DESIGN_THEMES["finance_editorial"],
    "amber_history": NICHE_DESIGN_THEMES["history_archival"],
    "cobalt_clean": NICHE_DESIGN_THEMES["biography_cinema"],
})

CATEGORY_SKIN_POOLS: Dict[str, List[str]] = {
    "crime": ["crime_noir", "breaking_dispatch"],
    "tech": ["tech_3d_studio", "science_lab"],
    "finance": ["finance_editorial", "breaking_dispatch"],
    "history": ["history_archival", "biography_cinema"],
    "sports": ["sports_stadium", "breaking_dispatch"],
    "geopolitics": ["geopolitics_tactical", "breaking_dispatch"],
    "science": ["science_lab", "tech_3d_studio"],
    "culture": ["culture_viral", "biography_cinema"],
    "biography": ["biography_cinema", "culture_viral"],
    "news": ["breaking_dispatch", "geopolitics_tactical"],
}

LAYOUT_VARIANTS: Dict[str, List[str]] = {
    cfg["archetype"]: list(cfg["layout_variants"]) for cfg in STRUCTURAL_LAYOUTS.values()
}
LAYOUT_VARIANTS.update({
    "full_bleed_broll": ["cinematic_full", "split_reveal", "archival_plate", "duotone_focus"],
    "paper_collage": ["dark_polaroid", "tilted_note", "classified_torn", "dossier_pin"],
    "three_d_explainer": ["studio_stage", "floating_depth", "spotlight_orbit"],
    "comparison_split": ["versus_duel", "split_ledger", "contrast_panels"],
    "timeline_reveal": ["vertical_spine", "milestone_steps", "chronicle_rail"],
    "media_cutaway": ["whip_montage", "evidence_plate", "inset_frame"],
})

PACING_PROFILES: Dict[str, Dict[str, Any]] = {
    "rapid_action": {
        "hook_max_sec": 3.0,
        "beat_min_sec": 2.4,
        "beat_max_sec": 3.6,
        "cta_max_sec": 3.5,
        "preferred_transitions": ["cut", "flash_cut", "slide_wipe"],
    },
    "investigative_mystery": {
        "hook_max_sec": 3.2,
        "beat_min_sec": 2.6,
        "beat_max_sec": 3.8,
        "cta_max_sec": 3.6,
        "preferred_transitions": ["slide_wipe", "crossfade", "cut"],
    },
    "forensic_deep_dive": {
        "hook_max_sec": 3.4,
        "beat_min_sec": 2.6,
        "beat_max_sec": 4.0,
        "cta_max_sec": 3.8,
        "preferred_transitions": ["crossfade", "slide_wipe", "cut"],
    },
    "tech_precision": {
        "hook_max_sec": 3.0,
        "beat_min_sec": 2.5,
        "beat_max_sec": 3.8,
        "cta_max_sec": 3.5,
        "preferred_transitions": ["slide_wipe", "cut", "flash_cut"],
    },
    "storyteller_rhythm": {
        "hook_max_sec": 3.2,
        "beat_min_sec": 2.5,
        "beat_max_sec": 3.9,
        "cta_max_sec": 3.6,
        "preferred_transitions": ["crossfade", "cut", "slide_wipe"],
    },
    "shock_reveal": {
        "hook_max_sec": 2.8,
        "beat_min_sec": 2.3,
        "beat_max_sec": 3.5,
        "cta_max_sec": 3.4,
        "preferred_transitions": ["cut", "flash_cut", "slide_wipe"],
    },
}


def detect_story_category(topic: str, niche: str = "") -> str:
    blob = f"{topic or ''} {niche or ''}".lower()
    rules = [
        ("crime", r"\b(?:scam|fraud|murder|crime|heist|dark web|hacker|breach|arrest|police|cbi|enforcement|smuggl|conspiracy|case|investigation)\b"),
        ("sports", r"\b(?:cricket|ipl|bcci|icc|match|stadium|century|wicket|runs|world cup|football|soccer|olympics|tennis|athlete|kohli|rohit|dhoni|villiers)\b"),
        ("finance", r"\b(?:stock|market|billion|million|crore|bank|rbi|sebi|ipo|economy|gdp|inflation|revenue|profit|startup|valuation|rupee|dollar|tariff|trade)\b"),
        ("geopolitics", r"\b(?:border|missile|treaty|war|military|diplomacy|nato|pentagon|un|sanction|election|parliament|strait|corridor|foreign)\b"),
        ("history", r"\b(?:ancient|empire|dynasty|century|mughal|british|war|independence|history|historical|king|emperor|civilization|19\d\d|18\d\d)\b"),
        ("science", r"\b(?:quantum|space|nasa|isro|physics|biology|brain|dopamine|neuron|medicine|vaccine|dna|chemistry|cosmos|galaxy|climate)\b"),
        ("tech", r"\b(?:ai|gpu|cpu|npu|chip|semiconductor|silicon|nvidia|apple|google|openai|robot|software|code|algorithm|smartphone|data center|cyber)\b"),
        ("biography", r"\b(?:founder|ceo|story|life|journey|rise and fall|struggle|biography|inventor|legend)\b"),
        ("culture", r"\b(?:psychology|habit|mindset|movie|cinema|bollywood|viral|social media|trend|music|festival)\b"),
    ]
    for cat, pat in rules:
        if re.search(pat, blob, re.I):
            return cat
    return "news"


def _recent_db_skins(limit: int = 3) -> List[str]:
    try:
        from app.database import get_db
        with get_db() as conn:
            rows = conn.execute(
                "SELECT render_engine, topic FROM pipeline_tasks ORDER BY rowid DESC LIMIT ?",
                (limit,),
            ).fetchall()
        out = []
        for r in rows:
            raw = str(r["render_engine"] or "")
            if "::skin=" in raw:
                out.append(raw.split("::skin=", 1)[1].split("::", 1)[0])
        return out
    except Exception:
        return []


def select_template_for_video(
    topic: str,
    niche: str = "",
    mood: str = "investigative_tension",
    visual_style: Optional[str] = None,
    recent_skins: Optional[List[str]] = None,
    preferred_layout: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Selects the primary theme + structural layout entry from `TEMPLATE_MATRIX` (`<theme_id>__<layout_id>`)
    with zero-crash anti-repeat rotation and full `themeTokens`.
    """
    cat = detect_story_category(topic, niche)
    pool = CATEGORY_SKIN_POOLS.get(cat, CATEGORY_SKIN_POOLS["news"])
    recent = list(recent_skins) if recent_skins is not None else _recent_db_skins(limit=3)

    # First pick category-specific theme deterministically unless recently used
    theme_id = pool[0]
    if recent and theme_id == recent[0] and len(pool) > 1:
        theme_id = pool[1]

    if preferred_layout and preferred_layout in STRUCTURAL_LAYOUTS:
        layout_id = preferred_layout
    elif (visual_style or "").lower() == "three_d_explainer":
        layout_id = "three_d_explainer"
    elif cat == "geopolitics":
        layout_id = "tactical_geo_map"
    elif cat == "crime":
        layout_id = "tilted_proof_card"
    else:
        layout_id = "full_bleed_doc"

    template_id = f"{theme_id}__{layout_id}"
    entry = TEMPLATE_MATRIX[template_id]
    theme_cfg = NICHE_DESIGN_THEMES[theme_id]
    seed_h = int(hashlib.sha1(f"{topic}|{niche}|{cat}".encode("utf-8", "ignore")).hexdigest()[:8], 16)

    return {
        "category": cat,
        "theme_id": theme_id,
        "skin_id": theme_id,
        "layout_id": layout_id,
        "template_id": template_id,
        "visual_theme": theme_cfg["visual_theme"],
        "bg_color": theme_cfg["bg_color"],
        "card_bg": theme_cfg["card_bg"],
        "primaryColor": theme_cfg["primary_color"],
        "secondaryColor": theme_cfg["secondary_color"],
        "accentColor": theme_cfg["accent_color"],
        "highlight_color": theme_cfg["highlight_color"],
        "font_style": theme_cfg["font_style"],
        "transition": theme_cfg["transition"],
        "caption_style": theme_cfg["caption_style"],
        "motion_curve": theme_cfg["motion_curve"],
        "badge_style": theme_cfg["badge_style"],
        "surface_mode": theme_cfg["surface_mode"],
        "pacing_profile": theme_cfg["pacing_profile"],
        "theme_tokens": dict(entry["theme_tokens"]),
        "seed": seed_h,
    }


class TemplateDirector:
    """Backward-compatible façade exposing `TEMPLATE_MATRIX` selection and layout alternation."""

    @classmethod
    def direct_story_cat(cls, topic: str, niche: str = "") -> str:
        return detect_story_category(topic, niche)

    @classmethod
    def direct_video_look(
        cls,
        topic: str,
        niche: str = "",
        mood: str = "investigative_tension",
        visual_style: Optional[str] = None,
        recent_skins: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        return select_template_for_video(
            topic=topic,
            niche=niche,
            mood=mood,
            visual_style=visual_style,
            recent_skins=recent_skins,
        )

    @classmethod
    def pick_layout_variant(cls, arch: str, pos: int, look: Optional[Dict[str, Any]] = None) -> str:
        pool = LAYOUT_VARIANTS.get(arch)
        if not pool:
            return "default"
        seed = int((look or {}).get("seed", 0))
        return pool[(pos + seed) % len(pool)]

    @classmethod
    def get_matrix_entry(cls, theme_id: str, layout_id: str) -> Dict[str, Any]:
        key = f"{theme_id}__{layout_id}"
        return TEMPLATE_MATRIX.get(key) or TEMPLATE_MATRIX[f"breaking_dispatch__full_bleed_doc"]

    @classmethod
    def choose_non_photo_archetype(
        cls,
        shot: Dict[str, Any],
        counts: Dict[str, int],
        is_edge: bool,
        is_cta: bool,
        prev_arch: Optional[str],
        geo_loc: Optional[str],
        is_sports_or_ent: bool,
        stat_val: Optional[str],
        look: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Selects a visual-rich non-photo archetype without repeating the previous shot's archetype."""
        has_quote = len(str(shot.get("evidence_quote") or "").strip()) >= 16
        has_comp = bool(shot.get("comparison"))
        has_stat = bool(stat_val or shot.get("stat_value"))

        if geo_loc and prev_arch not in ("tactical_map", "geo_vector_map"):
            return "tactical_map"
        if has_comp and prev_arch != "comparison_split" and not is_edge:
            return "comparison_split"
        if has_quote and prev_arch not in ("news_highlight_cutout", "headline_cutout") and not is_edge:
            return "news_highlight_cutout"
        if has_stat and prev_arch not in ("rapid_stat_burst", "stat_bar_chart") and not is_edge:
            return "rapid_stat_burst" if counts.get("rapid_stat_burst", 0) <= counts.get("stat_bar_chart", 0) else "stat_bar_chart"
        if is_cta:
            return "full_bleed_broll" if prev_arch != "full_bleed_broll" else "three_d_explainer"
        if prev_arch == "three_d_explainer":
            return "full_bleed_broll"
        return "three_d_explainer"
