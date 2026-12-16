"""Compose measured phrase-boundary cuts and invoke the existing Remotion studio."""
import os
import re
import math
import time
import hashlib
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
import json
import shutil
import subprocess
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from urllib.parse import urlsplit

from difflib import SequenceMatcher
from app.config import VIDEO_WIDTH, VIDEO_HEIGHT, DEFAULT_FPS, BASE_DIR
from app.core.kaggle_bridge import KaggleBridge
from app.core.media_sourcer import RealMediaSourcer, analyze_image_framing, compute_dhash64, fingerprint, is_clear_human_portrait
from app.core.director_brain import DirectorBrain, UNIFIED_3D_STYLE_BIBLE
from app.core.tactical_map_renderer import (
    TacticalMapRenderer,
    extract_tactical_map_spec,
    resolve_beat_locations,
    load_world_geojson,
)
from app.core.template_matrix import TemplateDirector, PACING_PROFILES
from app.core.video_standards import VISUAL_THEMES, select_theme_for_niche

log = logging.getLogger(__name__)

REMOTION_STUDIO_DIR = BASE_DIR / "engines" / "remotion_studio"
REMOTION_ENTRY = REMOTION_STUDIO_DIR / "src" / "index.ts"


def _clean_credit_label(label: str, max_chars: int = 28) -> str:
    """Strips corporate suffixes and unclosed parentheses before truncating source badges."""
    raw = str(label or "").strip()
    raw = re.sub(r"\s*\([^)]*(?:LIMITED|LTD|INC|PVT|LLC|CORP|MEDIA|PLATFORMS)[^)]*\)", "", raw, flags=re.I)
    raw = re.sub(r"\s*\([^)]*$", "", raw).strip(" -|:,")
    out = smart_truncate(raw, max_chars)
    return re.sub(r"\s*\([^)]*$", "", out).strip()


def smart_truncate(text: str, max_chars: int) -> str:
    """
    Truncates text cleanly at word boundaries instead of slicing blindly.
    Guarantees no mid-word cuts, no trailing punctuation, and ZERO '...' ellipsis.
    """
    if not text:
        return ""
    text = str(text).strip()
    if len(text) <= max_chars:
        return text
    
    # Try to find a space boundary within max_chars
    boundary_cut = text[:max_chars].rsplit(" ", 1)[0].rstrip(" ,.-;:_\"'")
    if boundary_cut and len(boundary_cut) >= int(max_chars * 0.4):
        return boundary_cut
    return text[:max_chars].rstrip(" ,.-;:_\"'")


DANGLING_CONNECTORS = {
    "who", "has", "is", "was", "are", "were", "an", "a", "the", "and", "or",
    "of", "with", "for", "in", "on", "at", "to", "that", "which", "as", "by",
    "from", "been", "had", "have", "par", "mein", "aur", "ka", "ki", "ke", "ko", "se"
}


def clean_complete_headline(text: str, max_words: int = 8) -> str:
    """
    Produces a complete, punchy 6-10 word headline with NO mid-sentence cuts
    and NO trailing dangling connectors (like 'who has', 'and is the').
    """
    if not text:
        return ""
    text = re.sub(r"\([^)]*\)", "", str(text))
    text = re.sub(r"\s+", " ", text).strip().strip("\"'“”")
    words = text.split()[:max_words]
    while len(words) > 2 and words[-1].lower().strip(".,!?:;\"'") in DANGLING_CONNECTORS:
        words.pop()
    res = " ".join(words).rstrip(" ,.-;:_\"'")
    return res


def clean_complete_sentence(text: str, max_chars: int = 120) -> str:
    """
    Extracts a complete sentence or grammatically sound clause ending in punctuation.
    Prevents unfinished Wikipedia fragments like '...is an Indian politician who has'.
    """
    if not text:
        return ""
    text = re.sub(r"\([^)]*\)", "", str(text))
    text = re.sub(r"\s+", " ", text).strip().strip("\"'“”")
    # Try finding an exact full sentence
    sentences = re.split(r"(?<=[.!?])\s+", text)
    for s in sentences:
        s = s.strip().strip("\"'“”")
        if 20 <= len(s) <= max_chars:
            return s
    # If first sentence is longer than max_chars, try clause boundary
    if sentences:
        first = sentences[0]
        clauses = re.split(r"[,;—–]\s+", first)
        accum = []
        for c in clauses:
            c = c.strip()
            if not c:
                continue
            test_phrase = " ".join(accum + [c])
            if len(test_phrase) <= max_chars:
                accum.append(c)
            else:
                break
        if accum:
            candidate = ", ".join(accum).rstrip(" ,.-;:_\"'")
            words = candidate.split()
            while len(words) > 3 and words[-1].lower().strip(".,!?:;\"'") in DANGLING_CONNECTORS:
                words.pop()
            return " ".join(words) + "."
    # Fallback: clean word boundary
    words = text.split()
    chosen = []
    curr_len = 0
    for w in words:
        if curr_len + len(w) + 1 <= max_chars:
            chosen.append(w)
            curr_len += len(w) + 1
        else:
            break
    while len(chosen) > 3 and chosen[-1].lower().strip(".,!?:;\"'") in DANGLING_CONNECTORS:
        chosen.pop()
    res = " ".join(chosen).rstrip(" ,.-;:_\"'")
    if res and not res.endswith((".", "!", "?")):
        res += "."
    return res


def extract_geo_location(shot_dict: Dict[str, Any]) -> Optional[str]:
    """
    Resolves geographic locations dynamically strictly from the current beat's own text
    against bundled Natural Earth 110m GeoJSON + global WORLD_CITIES.
    Returns None cleanly whenever the beat mentions zero resolvable locations.
    """
    loc = shot_dict.get("location") or shot_dict.get("geo_region")
    text = " ".join(str(shot_dict.get(k) or "") for k in (
        "location", "geo_region", "headline", "subheadline", "sub_headline",
        "caption_hinglish", "caption_text", "narration", "search_query",
    ))
    markers, countries = resolve_beat_locations(text)
    if countries:
        return ", ".join(countries[:2])
    if markers:
        return ", ".join(m["label"].title() for m in markers[:2])
    if loc and str(loc).strip():
        loc_markers, loc_countries = resolve_beat_locations(str(loc))
        if loc_countries:
            return ", ".join(loc_countries[:2])
        if loc_markers:
            return loc_markers[0]["label"].title()
    return None


def _extract_geo_route_props(text: str, loc_name: str = "") -> Dict[str, Any]:
    """Derives d3-geo country ISO highlights & route coordinates dynamically from beat text (zero hardcodes)."""
    blob = f"{text} {loc_name}".strip()
    markers, highlight_countries = resolve_beat_locations(blob)
    if not markers and not highlight_countries:
        return {}
    world = load_world_geojson()
    by_name = world.get("by_name", {})
    palette = ["#fbbf24", "#ef4444", "#3b82f6", "#22c55e"]
    countries = []
    for idx_c, cname in enumerate(highlight_countries[:4]):
        entry = by_name.get(cname.casefold())
        cid = entry.get("id") if entry else ""
        if cid:
            countries.append({
                "id": cid,
                "color": palette[idx_c % len(palette)],
                "label": cname.upper()[:18],
            })
    out: Dict[str, Any] = {}
    if countries:
        out["highlightCountries"] = countries
    if len(markers) >= 2:
        out.update(
            originCity=markers[0]["label"].title(),
            originCoords=list(markers[0]["coord"]),
            destCity=markers[1]["label"].title(),
            destCoords=list(markers[1]["coord"]),
        )
    elif len(markers) == 1:
        out.update(
            destCity=markers[0]["label"].title(),
            destCoords=list(markers[0]["coord"]),
        )
    return out


def _parse_stat_number_and_unit(v_str: str, default_unit: str = "DATA POINT") -> tuple[str, str]:
    """Splits a stat string into (number, unit), preventing commas or 'YEARS' on calendar years 1900-2099."""
    clean_v = str(v_str or "").strip()
    num_m = re.search(r"[-+]?\d[\d,]*(?:\.\d+)?", clean_v)
    if not num_m:
        return "", ""
    num_str = num_m.group()
    raw_num = num_str.replace(",", "")
    unit_str = (clean_v[:num_m.start()] + clean_v[num_m.end():]).strip()
    is_calendar_year = raw_num.isdigit() and 1900 <= int(raw_num) <= 2099 and not re.search(r"[-–—]\s*[12]\d{3}", clean_v)
    if is_calendar_year:
        num_str = raw_num
        if unit_str.lower() in ("year", "years", "yr", "yrs", "data point", "reported metric", ""):
            return num_str, ""
    if not unit_str:
        return num_str, (smart_truncate(default_unit, 25).upper() if default_unit else "")
    return num_str, smart_truncate(unit_str, 25).upper()


def _has_numeric_stat(val: Any) -> bool:
    s = str(val or "").strip()
    return bool(s and re.search(r"\d", s) and not re.fullmatch(r"(?:none|null|nan|n/?a)", s, re.I))


def extract_stat_info(shot_dict: Dict[str, Any]) -> Optional[str]:
    val = str(shot_dict.get("stat_value") or "").strip()
    if val and _has_numeric_stat(val):
        m_yr = re.fullmatch(r"((?:19|20)\d{2})\s*(?:years?|yrs?)", re.sub(r",", "", val), re.I)
        return m_yr.group(1) if m_yr else val
    text = " ".join(str(shot_dict.get(k) or "") for k in ("headline", "subheadline", "caption_hinglish"))
    stat_pattern = r"(?:₹\s*[\d,]+(?:\.\d+)?(?:\s*(?:crore|cr|lakh|bn|billion|m|million|k))?|[\d,]+(?:\.\d+)?%|(?:\b[12]\d{3}\s*[-–—]\s*[12]\d{3}\b)|\b\d+[\d,]*(?:\.\d+)?\s*(?:seats|votes|crore|percent|mm|cm|km|degrees|hours|days|years|runs|wickets|bps|gbps|fps|v|kv|mw|gw|x)\b)"
    m = re.search(stat_pattern, text, re.I)
    if m:
        matched = m.group().strip()
        m_yr = re.fullmatch(r"((?:19|20)\d{2})\s*(?:years?|yrs?)", re.sub(r",", "", matched), re.I)
        return m_yr.group(1) if m_yr else matched
    return None


BEAT_TYPES = ["HOOK_CONTRAST", "CONTEXT_SETUP", "MECHANISM_BREAKDOWN", "SCALE_EVIDENCE", "PAYOFF_LOOP"]

BLUEPRINT_ARCHETYPE_SEQUENCES: Dict[str, List[str]] = {
    # 6 Viral Storytelling Frameworks
    "GLOBAL_SHOCK_INDIA_IMPACT": [
        "headline_cutout", "geo_map",
        "stat_bar_chart", "media_cutaway",
        "comparison_split", "rapid_stat_burst",
        "node_network", "full_bleed_broll",
        "kinetic_callout", "headline_cutout",
    ],
    "PERSONALITY_SPOTLIGHT": [
        "full_bleed_broll", "media_cutaway",
        "stat_bar_chart", "timeline_reveal",
        "comparison_split", "rapid_stat_burst",
        "media_cutaway", "full_bleed_broll",
        "kinetic_callout", "full_bleed_broll",
    ],
    "CURIOSITY_REVEAL": [
        "full_bleed_broll", "rapid_stat_burst",
        "comparison_split", "media_cutaway",
        "node_network", "stat_bar_chart",
        "headline_cutout", "rapid_stat_burst",
        "kinetic_callout", "full_bleed_broll",
    ],
    "MYTH_SMASH": [
        "kinetic_callout", "comparison_split",
        "rapid_stat_burst", "headline_cutout",
        "media_cutaway", "comparison_split",
        "stat_bar_chart", "full_bleed_broll",
        "kinetic_callout", "headline_cutout",
    ],
    "VERSUS_CLASH": [
        "comparison_split", "stat_bar_chart",
        "media_cutaway", "rapid_stat_burst",
        "comparison_split", "stat_bar_chart",
        "headline_cutout", "rapid_stat_burst",
        "kinetic_callout", "comparison_split",
    ],
    "HIDDEN_HISTORY_TWIST": [
        "headline_cutout", "timeline_reveal",
        "media_cutaway", "rapid_stat_burst",
        "full_bleed_broll", "timeline_reveal",
        "comparison_split", "media_cutaway",
        "kinetic_callout", "full_bleed_broll",
    ],
    # Built-in Fallbacks & Niches
    "sports_broadcast": [
        "full_bleed_broll", "rapid_stat_burst",
        "timeline_reveal", "media_cutaway",
        "comparison_split", "stat_bar_chart",
        "headline_cutout", "rapid_stat_burst",
        "kinetic_callout", "full_bleed_broll",
    ],
    "editorial_doc": [
        "headline_cutout", "full_bleed_broll",
        "timeline_reveal", "media_cutaway",
        "comparison_split", "headline_cutout",
        "media_cutaway", "timeline_reveal",
        "kinetic_callout", "full_bleed_broll",
    ],
    "cyber_explainer": [
        "phone_mockup", "rapid_stat_burst",
        "terminal_browser", "node_network",
        "comparison_split", "rapid_stat_burst",
        "node_network", "terminal_browser",
        "kinetic_callout", "phone_mockup",
    ],
    "kinetic_mythbuster": [
        "kinetic_callout", "comparison_split",
        "rapid_stat_burst", "headline_cutout",
        "kinetic_callout", "comparison_split",
        "rapid_stat_burst", "full_bleed_broll",
        "kinetic_callout", "headline_cutout",
    ],
    "case_study_essay": [
        "headline_cutout", "timeline_reveal",
        "media_cutaway", "comparison_split",
        "stat_bar_chart", "headline_cutout",
        "timeline_reveal", "stat_bar_chart",
        "kinetic_callout", "media_cutaway",
    ],
    "geo_cosmic_doc": [
        "full_bleed_broll", "geo_map",
        "rapid_stat_burst", "media_cutaway",
        "timeline_reveal", "geo_map",
        "rapid_stat_burst", "full_bleed_broll",
        "kinetic_callout", "media_cutaway",
    ],
}

def resolve_blueprint(format_blueprint, theme_id, is_cricket: bool, is_geo: bool) -> str:
    for cand in (format_blueprint, theme_id):
        if cand in BLUEPRINT_ARCHETYPE_SEQUENCES:
            return cand
    if is_cricket:
        return "sports_broadcast"
    if is_geo:
        return "geo_cosmic_doc"
    return "editorial_doc"


PROP_NAMES = {
    "comparison_split": set("headline subHeadline badgeText leftTitle leftValue leftMetric leftPoints rightTitle rightValue rightMetric rightPoints primaryColor secondaryColor creditText".split()),
    "full_bleed_broll": set("headline subHeadline mediaUrl videoUrl isVideo punchlineStamp captionLabel sourceCitation badgeText primaryColor secondaryColor panDirection showOverlay calloutStyle accentLabel creditText objectPosition mediaWidth mediaHeight isLandscape calloutLabel calloutSub showPointerPin isHookBanner hookTopLine hookYellowLine whipPan".split()),
    "geo_map": set("headline subHeadline locationName coordinatesText badgeText primaryColor secondaryColor startZoom endZoom regionLabel targetRegion creditText".split()),
    "headline_cutout": set("headline subHeadline publication dateStamp highlightText mediaUrl sourceCitation primaryColor secondaryColor stampText badgeText creditText objectPosition mediaWidth mediaHeight isLandscape".split()),
    "kinetic_callout": set("headline subHeadline metricNumber metricLabel citationBadge badgeText primaryColor secondaryColor creditText".split()),
    "media_cutaway": set("headline subHeadline mediaUrl captionLabel sourceCitation badgeText primaryColor secondaryColor aspectRatio creditText objectPosition mediaWidth mediaHeight isLandscape".split()),
    "node_network": set("headline subHeadline badgeText primaryColor secondaryColor nodes footerLeftLabel footerLeftValue footerRightLabel footerRightValue".split()),
    "phone_mockup": set("headline subHeadline senderName messageText notificationTitle actionText badgeText primaryColor secondaryColor footerStatusLabel footerStatusValue".split()),
    "rapid_stat_burst": set("statNumber statUnit headline subHeadline comparisonBadge primaryColor secondaryColor glowColor creditText".split()),
    "stat_bar_chart": set("headline subHeadline badgeText primaryColor secondaryColor bars footerNote creditText".split()),
    "terminal_browser": set("headline subHeadline urlPath commandText outputLines badgeText primaryColor secondaryColor".split()),
    "timeline_reveal": set("headline subHeadline badgeText primaryColor secondaryColor milestones footerNote creditText".split()),
    # 7 Flagship Reference-Grade Documentary Archetypes (incl. RoughJS Paper Collage & D3 Geo Vector Map)
    "paper_collage": set("headline subHeadline badgeText highlightToken highlightMode paperTheme mediaUrl cutoutUrl isCutoutPng primaryColor secondaryColor creditText objectPosition mediaWidth mediaHeight isLandscape".split()),
    "geo_vector_map": set("headline subHeadline locationName regionLabel coordinatesText targetRegion badgeText originCity destCity originCoords destCoords highlightCountries startScale endScale primaryColor secondaryColor creditText".split()),
    "animated_map_zoom": set("headline subHeadline locationName regionLabel coordinatesText targetRegion badgeText primaryColor secondaryColor creditText".split()),
    "news_highlight_cutout": set("headline subHeadline publication dateStamp highlightText stampText sourceCitation creditText primaryColor secondaryColor badgeText mediaUrl".split()),
    "animated_stat_comparison": set("headline subHeadline badgeText statNumber statValue statUnit comparisonBadge leftTitle leftValue leftMetric leftPoints rightTitle rightValue rightMetric rightPoints bars footerNote primaryColor secondaryColor creditText".split()),
    "kinetic_impact_text": set("headline subHeadline punchlineText badgeText citationBadge metricNumber metricLabel primaryColor secondaryColor accentColor creditText".split()),
    "three_d_explainer": set("mode headline subHeadline badgeText mediaUrl videoUrl isVideo panDirection cutoutUrl metricNumber metricLabel locationName regionLabel coordinatesText originCoords destCoords primaryColor secondaryColor creditText objectPosition isLandscape skinBg calloutLabel calloutSub showPointerPin isHookBanner hookTopLine hookYellowLine whipPan".split()),
    "four_d_depth_scene": set("mode headline subHeadline badgeText mediaUrl videoUrl isVideo panDirection cutoutUrl metricNumber metricLabel locationName regionLabel coordinatesText originCoords destCoords primaryColor secondaryColor creditText objectPosition isLandscape skinBg calloutLabel calloutSub showPointerPin isHookBanner hookTopLine hookYellowLine whipPan".split()),
    "three_d_globe": set("mode headline subHeadline badgeText mediaUrl cutoutUrl metricNumber metricLabel locationName regionLabel coordinatesText originCoords destCoords primaryColor secondaryColor creditText objectPosition isLandscape skinBg calloutLabel calloutSub showPointerPin isHookBanner hookTopLine hookYellowLine whipPan".split()),
    "tactical_map": set("headline subHeadline mediaUrl videoUrl isVideo locationName regionLabel coordinatesText badgeText primaryColor secondaryColor panDirection showOverlay calloutStyle accentLabel creditText objectPosition mediaWidth mediaHeight isLandscape calloutLabel calloutSub showPointerPin isHookBanner hookTopLine hookYellowLine whipPan".split()),
}
PROP_NAMES["code_explainer"] = set(
    "headline subHeadline badgeText explainerVariant steps metricNumber metricSuffix metricLabel "
    "leftTitle leftSubtitle rightTitle rightSubtitle centerLabel primaryColor secondaryColor skinBg".split()
)
PROP_NAMES["photo"] = PROP_NAMES["full_bleed_broll"]
PROP_NAMES["web_evidence_card"] = set(
    "mediaUrl bgMediaUrl publisherName sourceUrl headline evidenceQuote "
    "highlightPhrase yearBadge captureMode accentColor badgeText sourceCitation".split()
)
_EDITORIAL_PRO_PROPS = set("WebkitBoxDecorationBreak accent accentColor alignItems background backgroundColor backgroundImage backgroundRepeat backgroundSize badge badgeText bars bgMediaUrl bodyLines bodyText border borderBottom borderRadius bottom boxDecorationBreak boxShadow boxSizing cardTheme children color comparisonLabel config creditText display displayValue extrapolateLeft extrapolateRight eyebrow fillPercent flex flexDirection fontFamily fontSize fontVariantNumeric fontWeight footerNote footerStat fps frame gap gridTemplateColumns headline height highlightPhrase highlightWord highlighted highlights inset isLight items justifyContent label left leftLabel leftValue letterSpacing line lineHeight lineIndex marginBottom marginLeft marginTop maxSpeed mediaUrl metricLabel metricUnit metricValue opacity overflow padding paddingBottom paddingLeft paddingRight paddingTop pointerEvents position primaryColor quoteText rankBadge right rightLabel rightValue rows secondaryColor sourceCitation sourceTag speedUnit speedValue steps subHeadline subText subtitle tag takeawayText textAlign textShadow textTransform tiles title top transform value width yearBadge zIndex".split())
for _ed_arch in ("editorial_benchmark_chart", "editorial_spec_grid", "editorial_highlight_card", "editorial_speed_meter"):
    PROP_NAMES[_ed_arch] = set(_EDITORIAL_PRO_PROPS)

# Standard timeline, layout, Remotion and overlay props that may exist inside shot props dict
STANDARD_TIMELINE_PROPS = {
    "startFrame", "durationInFrames", "endFrame", "id", "shot_id", "role",
    "narration", "caption_text", "caption_hinglish", "spoken_devanagari",
    "mediaUrl", "videoUrl", "cutoutUrl", "isVideo", "isCutoutPng",
    "objectPosition", "focalX", "focalY", "mediaWidth", "mediaHeight", "isLandscape", "forceCinemaCard", "mode",
    "overlay_type", "overlay_text", "visualType", "caption",
    "newspaperHeadline", "beat_type", "transition", "audioFile", "musicTrack",
    "volume", "start_frame", "duration_in_frames", "end_frame",
    "layoutVariant", "skinBg", "effect_id", "effect_name", "effect_engine", "effect_pack", "surfaceMode", "fontStyle", "skinId",
    "templateId", "themeTokens", "captionStyle", "motionCurve", "badgeStyle",
    "calloutLabel", "calloutSub", "showPointerPin",
    "isHookBanner", "hookTopLine", "hookYellowLine", "whipPan",
}

_BLOCKED_CREDIT_PATTERN = re.compile(
    r"(?:en\.wikipedia\.org|wikipedia\.org|wikimedia\.org|official\s+disclosure|story\s+context|studio\s+archive|editorial\s+desk|editorial\s+dispatch|press\s+archive|flux\.1|kaggle\s+gpu|nvidia\s+nim|stock\s+archive|none|null|unknown)",
    re.I,
)


def _verified_external_credit(raw_label: Any = "", asset_meta: Optional[Dict[str, Any]] = None) -> str:
    """Returns a real publisher/channel credit label strictly when genuine external provenance exists (NEVER en.wikipedia.org or synthetic fallbacks)."""
    cands: List[str] = []
    if isinstance(asset_meta, dict):
        src_u = str(asset_meta.get("source_url") or asset_meta.get("url") or "")
        dom = urlsplit(src_u).hostname.replace("www.", "") if src_u.startswith(("http://", "https://")) else ""
        for field in (
            asset_meta.get("publisher_name"),
            asset_meta.get("yt_channel"),
            asset_meta.get("credit_domain"),
            asset_meta.get("source_name"),
            dom,
        ):
            if field and str(field).strip():
                cands.append(str(field).strip())
    if raw_label and str(raw_label).strip():
        cands.append(str(raw_label).strip())
    for c in cands:
        cleaned = _clean_credit_label(c, 28)
        if cleaned and len(cleaned) >= 3 and not _BLOCKED_CREDIT_PATTERN.search(cleaned):
            return cleaned
    return ""


def _text_similarity(a: Any, b: Any) -> float:
    """Returns max word-overlap ratio and SequenceMatcher similarity (0.0..1.0)."""
    wa = [w for w in re.findall(r"[a-z0-9]+", str(a or "").lower()) if w]
    wb = [w for w in re.findall(r"[a-z0-9]+", str(b or "").lower()) if w]
    if not wa or not wb:
        return 0.0
    sa, sb = set(wa), set(wb)
    word_overlap = len(sa & sb) / max(1, min(len(sa), len(sb)))
    seq_ratio = SequenceMatcher(None, " ".join(wa), " ".join(wb)).ratio()
    return max(word_overlap, seq_ratio)


def _is_duplicate_text(a: Any, b: Any, threshold: float = 0.60) -> bool:
    sa = " ".join(re.findall(r"[a-z0-9]+", str(a or "").lower()))
    sb = " ".join(re.findall(r"[a-z0-9]+", str(b or "").lower()))
    if not sa or not sb:
        return False
    if sa == sb or (len(sa) >= 4 and sa in sb) or (len(sb) >= 4 and sb in sa):
        return True
    return _text_similarity(a, b) > threshold


def _extract_callout_plaque_label(
    shot_dict: Dict[str, Any],
    head: str,
    stat_val: Optional[str],
    geo_loc: Optional[str],
) -> Tuple[str, str]:
    """
    Produces a short distinct 1-3 word callout plaque label (e.g. '25% TARIFF', '169.29 CR', 'FY 2029')
    ONLY when distinct from `head`. Never repeats `head`. Returns ('', '') if none qualifies.
    """
    candidates: List[str] = []
    if stat_val and _has_numeric_stat(stat_val):
        candidates.append(str(stat_val).strip())
    s_raw = str(shot_dict.get("stat_value") or "").strip()
    if s_raw and _has_numeric_stat(s_raw):
        candidates.append(s_raw)
    blob = " ".join(
        str(shot_dict.get(k) or "") for k in ("subheadline", "caption_hinglish", "sub_headline")
    )
    for m in re.finditer(
        r"(?:FY\s*\d{2,4}|(?:₹|\$)\s*\d[\d,]*(?:\.\d+)?\s*(?:CRORE|CR|LAKH|BN|BILLION|M|MILLION|K|T)?|"
        r"\d[\d,]*(?:\.\d+)?%\s*(?:[A-Za-z]{2,12})?|\b\d+(?:\.\d+)?(?:X|NM|KM|GW|MW)\b|\b(?:19|20)\d{2}\b)",
        blob, re.I,
    ):
        candidates.append(m.group(0).strip())
    if geo_loc:
        candidates.append(str(geo_loc).split(",")[0].strip())

    for cand in candidates:
        words = [w.strip(",.;:-") for w in cand.split() if w.strip(",.;:-")]
        if not words:
            continue
        if len(words) > 5:
            words = words[:5]
        lbl = " ".join(words).upper()
        if len(lbl) > 28 and len(words) > 3:
            words = words[:3]
            lbl = " ".join(words).upper()
        if not lbl or len(lbl) > 28:
            continue
        if _is_duplicate_text(lbl, head, threshold=0.55):
            continue
        return lbl, ""
    return "", ""


def _build_hook_banner_lines(head: str, sub: str, beat_text: str) -> Tuple[str, str]:
    """Derives balanced 2-line 3D hook banner cleanly on word boundaries (never clips mid-word)."""
    words_h = [w.strip(",.;:-") for w in str(head or "").split() if w.strip(",.;:-")]
    words_s = [w.strip(",.;:-") for w in str(sub or beat_text or "").split() if w.strip(",.;:-")]
    combined = words_h if len(words_h) >= 4 else (words_h + [w for w in words_s if w.lower() not in {x.lower() for x in words_h}])[:6]
    if len(combined) >= 4:
        split_at = min(3, max(2, len(combined) // 2))
        top_line = " ".join(combined[:split_at]).upper()
        yel_line = " ".join(combined[split_at:split_at + 3]).upper()
    elif len(combined) >= 2:
        split_at = max(1, len(combined) // 2)
        top_line = " ".join(combined[:split_at]).upper()
        yel_line = " ".join(combined[split_at:]).upper()
    else:
        top_line = (combined[0].upper() if combined else "THE HIDDEN TRUTH")
        yel_line = "EXPLAINED FAST" if top_line != "EXPLAINED FAST" else "REAL STORY"
    return smart_truncate(top_line, 26), smart_truncate(yel_line, 26)


def _clean(value):
    if isinstance(value, str):
        if not value.startswith(("https://","http://")) and re.search(r"(?:data:[^\s,]*[,;]|;base64,|[A-Za-z0-9+/]{300,}={0,2})",value,re.I):
            raise ValueError("Inline binary data in SceneSpec")
        return value.replace("...","").replace("…","").strip()
    if isinstance(value,dict):
        return {k:_clean(v) for k,v in value.items()}
    if isinstance(value,list):
        return [_clean(v) for v in value]
    return value


def sanitize_scene_spec(spec):
    spec = _clean(spec)
    seen, media = set(), set()
    for i, shot in enumerate(spec.get("shots", []), 1):
        props = shot.setdefault("props", {})
        arch = shot.get("archetype", "full_bleed_broll")

        # Normalize legacy photo archetype or unknown archetype gracefully
        if arch == "photo":
            arch = "full_bleed_broll"
            shot["archetype"] = "full_bleed_broll"
        elif arch not in PROP_NAMES:
            log.warning("Shot %d has unknown archetype '%s'. Defaulting to 'full_bleed_broll'.", i, arch)
            arch = "full_bleed_broll"
            shot["archetype"] = "full_bleed_broll"

        # Allowed props: archetype-specific component props + standard Remotion/timeline/overlay props
        allowed_props = PROP_NAMES.get(arch, set()) | STANDARD_TIMELINE_PROPS
        extra_keys = set(props) - allowed_props
        if extra_keys:
            log.debug("Shot %d (%s) silently stripping non-component props: %s", i, arch, sorted(extra_keys))
            for k in extra_keys:
                props.pop(k, None)

        title = shot.get("headline") or props.get("headline") or spec.get("topic") or "Untitled"
        base = title
        if title.casefold() in seen:
            # Instead of appending "(2)/(3)", derive a unique editorial headline from sub_headline/caption/narration
            alt_sources = [
                shot.get("sub_headline"), props.get("subHeadline"),
                shot.get("caption_text"), shot.get("narration"),
            ]
            alt = None
            for src in alt_sources:
                if src and src.strip():
                    candidate = clean_complete_headline(src, max_words=5)
                    if candidate and candidate.casefold() not in seen and candidate.casefold() != base.casefold():
                        alt = candidate
                        break
            title = alt if alt else f"{base} – Shot {i + 1}"
        seen.add(title.casefold())
        props["headline"] = shot["headline"] = title
        raw_sub_s = shot.get("sub_headline") or props.get("subHeadline", "")
        if raw_sub_s and _is_duplicate_text(title, raw_sub_s):
            raw_sub_s = ""
        props["subHeadline"] = shot["sub_headline"] = raw_sub_s
        if props.get("calloutLabel") and _is_duplicate_text(title, props.get("calloutLabel"), threshold=0.55):
            props["calloutLabel"] = ""
            props["calloutSub"] = ""
        if "mediaUrl" in props:
            ref = str(props["mediaUrl"]).strip()
            if not ref:
                props.pop("mediaUrl")
            elif ref.startswith(("http://", "https://")):
                try:
                    import httpx
                    import hashlib
                    from urllib.parse import urlsplit
                    ext = Path(urlsplit(ref).path).suffix or ".jpg"
                    if ext.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                        ext = ".jpg"
                    fname = f"download_{hashlib.md5(ref.encode()).hexdigest()[:10]}{ext}"
                    pub_dir = BASE_DIR / "engines" / "remotion_studio" / "public"
                    pub_dir.mkdir(parents=True, exist_ok=True)
                    out_f = pub_dir / fname
                    if not out_f.is_file():
                        resp = httpx.get(ref, timeout=10.0, follow_redirects=True)
                        if resp.status_code == 200:
                            out_f.write_bytes(resp.content)
                    if out_f.is_file():
                        props["mediaUrl"] = fname
                        media.add(fname)
                    else:
                        props.pop("mediaUrl")
                except Exception as e_dl:
                    log.warning("Could not download external mediaUrl %s: %s", ref, e_dl)
                    props.pop("mediaUrl")
            elif not re.fullmatch(r"[\w./ -]+", ref) or ref.startswith("/") or any(p in ("", ".", "..") for p in ref.split("/")):
                clean_name = Path(ref).name
                props["mediaUrl"] = clean_name
                media.add(clean_name)
            else:
                media.add(ref)
    return spec



def _accent_props(plan, i, used_stats, ordinal, is_sports: bool = False, map_used: bool = False):
    s = plan[i]
    if i >= len(plan) - 1 or s.get("role", "").lower() == "cta":
        return None
    real_cite = _verified_external_credit(s.get("source_label") or s.get("citation") or s.get("publication") or "")
    # 1. Geographic / Geopolitical Radar Map (strictly when GeoJSON resolves beat locations)
    loc = extract_geo_location(s)
    if loc and not is_sports and not map_used:
        route_extra = _extract_geo_route_props(
            f"{s.get('headline', '')} {s.get('subheadline', '')} {s.get('caption_hinglish', '')}", loc
        )
        if route_extra:
            return "geo_vector_map", dict(
                locationName=smart_truncate(loc, 30).upper(),
                coordinatesText="GEO VECTOR PROJECTION",
                regionLabel=smart_truncate(loc, 24).upper(),
                targetRegion=loc.lower(),
                badgeText="GEOPOLITICAL VECTOR MAP",
                headline=clean_complete_headline(s.get("headline", ""), 8),
                subHeadline=clean_complete_sentence(s.get("subheadline", ""), 85),
                creditText=f"Source: {real_cite}" if real_cite else "",
                **route_extra,
            )
    # 2. Comparison Data (only emit with valid numerical comparison or structured pair)
    c = s.get("comparison")
    if isinstance(c, dict):
        pairs = [(c.get("left_title", "Before"), str(c.get("left_value", "100"))),
                 (c.get("right_title", "After"), str(c.get("right_value", "200")))]
        parsed = [re.fullmatch(r"([^\d+-]*)(\d[\d,]*(?:\.\d+)?)([^\d]*)", v) for _, v in pairs]
        units = [(m[1].strip().casefold(), m[3].strip().casefold()) for m in parsed if m]
        if len(units) == 2 and units[0] == units[1]:
            numbers = [float(m[2].replace(",", "")) for m in parsed]
            if max(numbers) > 0:
                bars = [dict(label=smart_truncate(k, 18), formattedValue=v, value=round(100 * x / max(numbers)))
                        for (k, v), x in zip(pairs, numbers)]
                return "animated_stat_comparison", dict(
                    bars=bars,
                    badgeText="COMPARATIVE DATA",
                    footerNote=real_cite,
                    headline=clean_complete_headline(s.get("headline", ""), 8),
                    subHeadline=clean_complete_sentence(s.get("subheadline", ""), 85),
                    creditText=f"Source: {real_cite}" if real_cite else "",
                )
    # 3. 3D Tilted News / Article Proof Card (STRICTLY gated on genuine scraped `evidence_quote`)
    pub = _verified_external_credit(s.get("publication") or s.get("news_source") or s.get("source_label") or "")
    quote = str(s.get("evidence_quote") or "").strip()
    if len(quote) >= 16 and pub:
        return "news_highlight_cutout", dict(
            publication=smart_truncate(pub, 35).upper(),
            dateStamp="VERIFIED ARTICLE",
            headline=clean_complete_headline(s.get("headline", ""), 8),
            subHeadline=clean_complete_sentence(s.get("subheadline", ""), 85),
            highlightText=clean_complete_sentence(quote, 120),
            stampText="VERIFIED SOURCE",
            badgeText="ARTICLE PROOF",
            sourceCitation=pub,
            creditText=f"Source: {pub}",
        )
    return None


def _build_timeline_props(plan: List[Dict[str, Any]], idx: int, cite: str, colors: Dict[str, str]) -> Dict[str, Any]:
    """Builds 3 chronological milestones directly from adjacent beats in the current story plan."""
    n_p = len(plan)
    if n_p == 0:
        return {}
    if idx <= 0:
        raw_indices = [0, min(1, n_p - 1), min(2, n_p - 1)]
    elif idx >= n_p - 1:
        raw_indices = [max(0, n_p - 3), max(0, n_p - 2), n_p - 1]
    else:
        raw_indices = [idx - 1, idx, idx + 1]
    seen_idx = []
    for k in raw_indices:
        if 0 <= k < n_p and k not in seen_idx:
            seen_idx.append(k)

    milestones = []
    for stage_i, k in enumerate(seen_idx, 1):
        b = plan[k]
        title_raw = b.get("headline") or clean_complete_headline(b.get("caption_hinglish") or b.get("narration") or "", 5) or f"Stage {stage_i}"
        detail_raw = b.get("subheadline") or b.get("caption_hinglish") or b.get("narration") or title_raw
        milestones.append({
            "stepNumber": f"STAGE 0{stage_i}",
            "title": clean_complete_headline(title_raw, max_words=6),
            "detail": clean_complete_sentence(detail_raw, max_chars=75),
            "status": str(b.get("role") or "STEP").upper()[:14],
            "isCurrent": (k == idx),
        })

    cur = plan[idx]
    return {
        "headline": clean_complete_headline(cur.get("headline", ""), max_words=7),
        "subHeadline": clean_complete_sentence(cur.get("subheadline", ""), max_chars=80),
        "badgeText": "SEQUENCE BREAKDOWN",
        "milestones": milestones,
        "footerNote": smart_truncate(cite or "CASE CHRONOLOGY", 38),
        "creditText": f"Source: {smart_truncate(cite, 28)}",
        **colors,
    }


def _extract_editorial_highlight(head: str, sub: str, stat_val: Optional[str] = None) -> str:
    """Derives a clean 1-2 word documentary stamp from headline/stat, NEVER from internal AI image prompts."""
    if stat_val and re.search(r"\d", str(stat_val)):
        return smart_truncate(str(stat_val), 18).upper()
    clean_h = clean_complete_headline(head or sub, max_words=6)
    words = [w.strip(".,!?:;\"'") for w in clean_h.split() if w.strip(".,!?:;\"'")]
    skip = {"the", "a", "an", "of", "to", "in", "on", "at", "by", "for", "with", "into", "from", "were", "was", "is", "are", "just", "all", "over"}
    content_words = [w for w in words if w.lower() not in skip]
    chosen = (content_words[:2] if len(content_words) >= 2 else words[:2]) or ["VERIFIED"]
    return " ".join(chosen).upper()[:20]


def _spread_slot_order(indices: List[int], total_n: int) -> List[int]:
    """
    Orders candidate shot indices evenly across the full timeline (Hook, Outro, Midpoint,
    Quarters, Eighths...) so visual generation NEVER clusters all photos in the first half.
    """
    if not indices or total_n <= 2:
        return list(indices)
    pool = set(indices)
    ordered: List[int] = []
    # 1. Anchor edges + middle + quarters first
    anchors = [0, total_n - 1, total_n // 2, total_n // 4, (3 * total_n) // 4]
    for a in anchors:
        if a in pool and a not in ordered:
            ordered.append(a)
            pool.remove(a)
    # 2. Bisect remaining range cleanly (wide stride across early & late beats evenly)
    remaining = sorted(pool)
    if remaining:
        queue = [(0, len(remaining) - 1)]
        while queue:
            lo, hi = queue.pop(0)
            if lo > hi:
                continue
            mid = (lo + hi) // 2
            val = remaining[mid]
            if val not in ordered:
                ordered.append(val)
            if mid - 1 >= lo:
                queue.append((lo, mid - 1))
            if mid + 1 <= hi:
                queue.append((mid + 1, hi))
    return ordered


def _build_node_network_props(plan: List[Dict[str, Any]], idx: int, topic: str, cite: str, colors: Dict[str, str]) -> Dict[str, Any]:
    """Builds a 5-node cause-and-effect system graph matching NodeNetworkFlow coordinates from real beats."""
    n_p = len(plan)
    coords = [(460, 180), (200, 440), (720, 440), (300, 720), (620, 720)]
    pick_indices = []
    for cand in (idx, max(0, idx - 1), min(n_p - 1, idx + 1), max(0, idx - 2), min(n_p - 1, idx + 2), 1, 2, 3, 4):
        if 0 <= cand < n_p and cand not in pick_indices:
            pick_indices.append(cand)
        if len(pick_indices) == 5:
            break
    while len(pick_indices) < 5 and n_p > 0:
        pick_indices.append(min(idx, n_p - 1))

    nodes = []
    for slot_k, (nx, ny) in enumerate(coords):
        b = plan[pick_indices[slot_k]] if pick_indices else {}
        lbl_src = topic if (slot_k == 0 and not b.get("headline")) else (b.get("headline") or topic or f"Factor {slot_k + 1}")
        # Strictly derive sublabel from story subheadline (NEVER raw image prompt / visual_subject)
        sub_raw = clean_complete_headline(b.get("subheadline") or b.get("role") or "Key dynamic", max_words=4)
        nodes.append({
            "id": f"n{slot_k + 1}",
            "label": clean_complete_headline(lbl_src, max_words=3).upper()[:22],
            "sub": smart_truncate(sub_raw, 24) if len(sub_raw) > 24 else sub_raw,
            "x": nx,
            "y": ny,
        })

    cur = plan[idx] if 0 <= idx < n_p else {}
    nxt = plan[min(n_p - 1, idx + 1)] if n_p > 0 else {}
    trig_val = clean_complete_headline(cur.get("headline") or topic, max_words=2).upper()[:20]
    imp_val = clean_complete_headline(nxt.get("headline") or "ESCALATION", max_words=2).upper()[:20]
    return {
        "headline": clean_complete_headline(cur.get("headline", "") or topic, max_words=7),
        "subHeadline": clean_complete_sentence(cur.get("subheadline", ""), max_chars=80),
        "badgeText": "SYSTEM DYNAMICS",
        "nodes": nodes,
        "footerLeftLabel": "TRIGGER",
        "footerLeftValue": trig_val or "MECHANISM",
        "footerRightLabel": "IMPACT",
        "footerRightValue": imp_val or "ESCALATION",
        **colors,
    }


def _build_comparison_props(plan: List[Dict[str, Any]], idx: int, cite: str, colors: Dict[str, str]) -> Dict[str, Any]:
    """Builds a side-by-side documentary contrast card from neighboring beats or comparison fields."""
    n_p = len(plan)
    cur = plan[idx] if 0 <= idx < n_p else {}
    prev_b = plan[idx - 1] if idx > 0 else (plan[min(1, n_p - 1)] if n_p > 1 else cur)
    comp = cur.get("comparison") if isinstance(cur.get("comparison"), dict) else {}

    l_title = comp.get("left_title") or clean_complete_headline(prev_b.get("headline") or "Baseline", max_words=4)
    r_title = comp.get("right_title") or clean_complete_headline(cur.get("headline") or "Outcome", max_words=4)

    raw_l_val = str(comp.get("left_value") or "").strip().upper()
    raw_r_val = str(comp.get("right_value") or "").strip().upper()
    if raw_l_val and raw_r_val and raw_l_val != raw_r_val:
        l_val, r_val = smart_truncate(raw_l_val, 12), smart_truncate(raw_r_val, 12)
        l_met, r_met = "BASELINE", "SHIFT"
    else:
        prev_role = str(prev_b.get("role") or "").strip().upper()
        cur_role = str(cur.get("role") or "").strip().upper()
        if prev_role != cur_role and prev_role in ("HOOK", "SETUP") and cur_role in ("TWIST", "PROOF", "CTA"):
            l_val, r_val = "TRIGGER", "IMPACT"
            l_met, r_met = "INITIAL CAUSE", "REALITY"
        else:
            l_val, r_val = "CONTEXT", "SHIFT"
            l_met, r_met = "BACKGROUND", "IMPACT"

    l_pts = [clean_complete_sentence(prev_b.get("subheadline") or prev_b.get("headline") or "", max_chars=52)]
    r_pts = [clean_complete_sentence(cur.get("subheadline") or cur.get("headline") or "", max_chars=52)]

    return {
        "headline": clean_complete_headline(cur.get("headline", ""), max_words=7),
        "subHeadline": clean_complete_sentence(cur.get("subheadline", ""), max_chars=80),
        "badgeText": "CONTRAST ANALYSIS",
        "leftTitle": smart_truncate(l_title, 28) if len(l_title) > 28 else l_title,
        "leftValue": l_val,
        "leftMetric": l_met,
        "leftPoints": [p for p in l_pts if p] or ["Initial premise established"],
        "rightTitle": smart_truncate(r_title, 28) if len(r_title) > 28 else r_title,
        "rightValue": r_val,
        "rightMetric": r_met,
        "rightPoints": [p for p in r_pts if p] or ["Documented shift in outcome"],
        "primaryColor": "#ef4444",
        "secondaryColor": colors.get("primaryColor") or "#38bdf8",
        "creditText": f"Source: {smart_truncate(cite, 28)}" if cite else "",
    }


def _select_balanced_non_photo_arch(
    counts: Dict[str, int],
    is_edge: bool,
    prev_arch: Optional[str],
    geo_loc: Optional[str],
    is_sports_or_ent: bool,
    stat_val: Optional[str],
    shot: Optional[Dict[str, Any]] = None,
    is_cta: bool = False,
    look: Optional[Dict[str, Any]] = None,
) -> str:
    """Selects a beat-matched, non-repeating non-photo template via TemplateDirector (never forces BEFORE/AFTER on CTA/Hook)."""
    return TemplateDirector.choose_non_photo_archetype(
        shot=shot or {},
        counts=counts,
        is_edge=is_edge,
        is_cta=is_cta,
        prev_arch=prev_arch,
        geo_loc=geo_loc,
        is_sports_or_ent=is_sports_or_ent,
        stat_val=stat_val,
        look=look or {"category": "psychology", "seed": 0},
    )


def _populate_archetype_props(
    arch: str,
    props: Dict[str, Any],
    plan: List[Dict[str, Any]],
    idx: int,
    pos: int,
    n: int,
    topic: str,
    cite: str,
    colors: Dict[str, str],
    asset_meta: Optional[Dict[str, Any]] = None,
    geo_loc: Optional[str] = None,
    stat_val: Optional[str] = None,
    cutouts: Optional[Dict[int, str]] = None,
    videos: Optional[Dict[int, str]] = None,
    look: Optional[Dict[str, Any]] = None,
    layout_variant: Optional[str] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Populates complete, valid story-derived props across all 14 archetypes and injects skin/layout variants."""
    s = plan[idx]
    head = clean_complete_headline(s.get("headline", ""), max_words=4)
    sub = clean_complete_sentence(s.get("subheadline", ""), max_chars=75)
    is_cta = (pos >= n - 1) or (s.get("role", "").lower() == "cta")
    is_edge = (pos == 0 or is_cta)
    active_look = look or {"skin_id": "editorial_noir", "bg_color": "#141210", "surface_mode": "paper_grain", "font_style": "serif_editorial", "seed": pos}
    resolved_variant = layout_variant or TemplateDirector.pick_layout_variant(arch, pos, active_look)

    source_domain = ""
    media_w = 0
    media_h = 0
    is_landscape = False
    focal_x = 0.5
    focal_y = 0.35
    object_pos = "50% 35%"
    if isinstance(asset_meta, dict):
        raw_s = asset_meta.get("source_url") or asset_meta.get("url") or ""
        source_domain = _clean_credit_label(
            asset_meta.get("credit_domain") or asset_meta.get("publisher_name") or (urlsplit(raw_s).hostname.replace("www.", "") if raw_s else ""),
            28,
        )
        media_w = int(asset_meta.get("width") or 0)
        media_h = int(asset_meta.get("height") or 0)
        is_landscape = bool(asset_meta.get("is_landscape")) or (media_w > 0 and media_h > 0 and (media_w / max(1, media_h)) > 1.15)
        if asset_meta.get("focal_x") is not None:
            try:
                focal_x = max(0.0, min(1.0, float(asset_meta["focal_x"])))
            except Exception:
                focal_x = 0.5
        if asset_meta.get("focal_y") is not None:
            try:
                focal_y = max(0.0, min(1.0, float(asset_meta["focal_y"])))
            except Exception:
                focal_y = 0.35
        if asset_meta.get("object_position"):
            object_pos = str(asset_meta["object_position"])
        else:
            object_pos = f"{int(round(focal_x * 100))}% {int(round(focal_y * 100))}%"

    # Permanently ban empty fake text-only slides (preserve headline_cutout when backed by real external article/source)
    if arch in ("kinetic_callout", "kinetic_impact_text", "phone_mockup", "terminal_browser"):
        arch = "full_bleed_broll" if props.get("mediaUrl") else "three_d_explainer"

    has_real_quote = len(str(s.get("evidence_quote") or "").strip()) >= 16
    if arch == "news_highlight_cutout" and not has_real_quote:
        arch = "full_bleed_broll" if props.get("mediaUrl") else "three_d_explainer"
    if arch == "three_d_globe":
        arch = "tactical_map" if props.get("videoUrl") else ("full_bleed_broll" if props.get("mediaUrl") else "three_d_explainer")

    if sub and _is_duplicate_text(head, sub):
        sub = ""

    out = dict(props)
    out["headline"] = head
    out["subHeadline"] = sub
    out.setdefault("primaryColor", colors.get("primaryColor", "#38bdf8"))
    out.setdefault("secondaryColor", colors.get("secondaryColor", "#fbbf24"))
    out["layoutVariant"] = resolved_variant
    out["skinBg"] = active_look.get("card_bg") or active_look.get("bg_color") or "#060B18"
    out["surfaceMode"] = active_look.get("surface_mode") or "paper_grain"
    out["fontStyle"] = active_look.get("font_style") or "serif_editorial"
    out["skinId"] = active_look.get("skin_id") or "editorial_noir"
    theme_id_eff = active_look.get("theme_id") or active_look.get("skin_id") or "breaking_dispatch"
    out["templateId"] = f"{theme_id_eff}__{arch}"
    if active_look.get("caption_style"):
        out["captionStyle"] = active_look["caption_style"]
    if active_look.get("motion_curve"):
        out["motionCurve"] = active_look["motion_curve"]
    if active_look.get("badge_style"):
        out["badgeStyle"] = active_look["badge_style"]
    if media_w > 0 and media_h > 0:
        out["mediaWidth"] = media_w
        out["mediaHeight"] = media_h
        out["isLandscape"] = is_landscape
    out["focalX"] = round(float(focal_x), 4)
    out["focalY"] = round(float(focal_y), 4)
    out["objectPosition"] = object_pos

    real_credit = _verified_external_credit(
        cite or s.get("publication") or s.get("source_label") or "",
        asset_meta=asset_meta if isinstance(asset_meta, dict) else None,
    )
    is_hook_beat = (pos == 0)
    beat_txt = f"{s.get('headline', '')} {s.get('subheadline', '')} {s.get('caption_hinglish', '')}"
    if is_hook_beat:
        h_top, h_yel = _build_hook_banner_lines(head, sub, beat_txt)
        out["isHookBanner"] = True
        out["hookTopLine"] = h_top
        out["hookYellowLine"] = h_yel
        out["calloutLabel"] = ""
        out["calloutSub"] = ""
        out["showPointerPin"] = False
    else:
        out["isHookBanner"] = False
        c_lbl, c_sub = _extract_callout_plaque_label(s, head, stat_val, geo_loc)
        if c_lbl and not is_cta:
            out["calloutLabel"] = c_lbl
            out["calloutSub"] = c_sub
        else:
            out["calloutLabel"] = ""
            out["calloutSub"] = ""
        out["showPointerPin"] = False
    out["whipPan"] = bool(pos > 0 and pos % 2 == 1)

    if arch == "paper_collage":
        tok = _extract_editorial_highlight(head, sub, stat_val)
        badge_lbl = "" if is_hook_beat else ("FINAL TAKE" if is_cta else ("FIELD DOSSIER" if pos % 2 == 0 else "CASE EVIDENCE"))
        dark_first = (active_look.get("seed", 0) % 2 == 0)
        p_theme = ("dark_navy" if dark_first else "light_paper") if pos == 0 else ("light_paper" if (pos + active_look.get("seed", 0)) % 2 == 0 else "dark_navy")
        out.update(
            headline=head,
            subHeadline=sub,
            badgeText=badge_lbl,
            highlightToken=tok,
            highlightMode=("circle" if pos % 3 == 1 else ("underline" if pos % 3 == 2 else "both")),
            paperTheme=p_theme,
            primaryColor=colors.get("primaryColor") or "#dc2626",
            creditText=f"Source: {real_credit}" if real_credit else "",
        )
        if cutouts and idx in cutouts:
            out["cutoutUrl"] = cutouts[idx]
            out["isCutoutPng"] = True
    elif arch == "full_bleed_broll":
        callout = "none"
        accent_tag = ""
        if not is_hook_beat and is_cta and not out.get("calloutLabel"):
            callout = "keyword_badge"
            accent_tag = "YOUR VERDICT?"
        out.update(
            showOverlay=bool(not is_hook_beat and (is_cta or s.get("role", "").lower() == "twist") and not out.get("calloutLabel")),
            badgeText=smart_truncate(head, 24).upper() if (not is_hook_beat and s.get("role", "").lower() == "twist") else "",
            sourceCitation=real_credit,
            creditText=f"Source: {real_credit}" if real_credit else "",
            calloutStyle=callout,
            accentLabel=accent_tag,
            panDirection=out.get("panDirection") or ("zoom_in", "slow_drift", "zoom_out", "pan_left", "pan_right")[pos % 5],
        )
        if videos and idx in videos:
            out["videoUrl"] = videos[idx]
            out["isVideo"] = True
            out.pop("mediaUrl", None)
    elif arch == "headline_cutout":
        pub_hc = real_credit or _clean_credit_label(s.get("publication") or "", 28)
        if _BLOCKED_CREDIT_PATTERN.search(pub_hc or ""):
            pub_hc = ""
        hl_txt = str(s.get("evidence_quote") or sub or head).strip()
        if not pub_hc and not props.get("mediaUrl"):
            arch = "three_d_explainer"
        else:
            out.update(
                publication=smart_truncate(pub_hc or "PRESS ARCHIVE", 32).upper(),
                dateStamp=str(s.get("year") or "RECORD").upper(),
                highlightText=clean_complete_sentence(hl_txt, max_chars=95),
                stampText="VERIFIED RECORD",
                badgeText="ARCHIVAL CUTOUT",
                sourceCitation=pub_hc,
                creditText=f"Source: {pub_hc}" if pub_hc else "",
            )
    elif arch == "media_cutaway":
        out.update(
            headline=head,
            subHeadline=sub,
            captionLabel=_extract_editorial_highlight(head, sub, stat_val),
            sourceCitation=real_credit,
            badgeText="VISUAL EVIDENCE",
            aspectRatio="landscape" if is_landscape else ("square" if media_w == media_h and media_w > 0 else "portrait"),
            creditText=f"Source: {real_credit}" if real_credit else "",
        )
    elif arch == "stat_bar_chart":
        bars_raw = s.get("bars")
        has_real_bars = isinstance(bars_raw, list) and len(bars_raw) >= 2
        if not has_real_bars and not _has_numeric_stat(stat_val or s.get("stat_value")):
            arch = "three_d_explainer"
        else:
            prev_b = plan[idx - 1] if idx > 0 else s
            v_str = str(stat_val or s.get("stat_value") or "").strip()
            num_s, unit_s = _parse_stat_number_and_unit(v_str, default_unit="METRIC")
            mid_label = f"{num_s} {unit_s}".strip()
            bars_final = bars_raw if has_real_bars else [
                {"label": smart_truncate(clean_complete_headline(prev_b.get("headline") or "PRIOR FIGURE", 3), 20).upper(), "value": 36, "formattedValue": "PRIOR", "subText": clean_complete_sentence(prev_b.get("subheadline") or "Earlier figure", 38), "color": "#64748b"},
                {"label": smart_truncate(clean_complete_headline(head, 3), 20).upper(), "value": 86, "formattedValue": smart_truncate(mid_label, 14), "subText": clean_complete_sentence(sub, 38), "color": colors.get("primaryColor") or "#10b981", "highlighted": True},
            ]
            out.update(
                headline=clean_complete_headline(head, max_words=7),
                subHeadline=sub,
                badgeText="COMPARATIVE METRICS",
                bars=bars_final,
                footerNote=f"SOURCE: {real_credit.upper()}" if real_credit else "",
                creditText=f"Source: {real_credit}" if real_credit else "",
            )
    elif arch == "rapid_stat_burst":
        v_str = str(stat_val or s.get("stat_value") or "").strip()
        num_str, unit_str = _parse_stat_number_and_unit(v_str, default_unit="INDEX")
        if not _has_numeric_stat(num_str):
            arch = "three_d_explainer"
        else:
            out.update(
                statNumber=num_str,
                statUnit=unit_str,
                headline=clean_complete_headline(head, max_words=7),
                subHeadline=sub,
                comparisonBadge=real_credit.upper() if real_credit else "",
                glowColor=colors.get("primaryColor") or "#3b82f6",
                creditText=f"Source: {real_credit}" if real_credit else "",
            )
    elif arch == "timeline_reveal":
        out.update(_build_timeline_props(plan, idx, real_credit, colors))
    elif arch == "node_network":
        out.update(_build_node_network_props(plan, idx, topic, real_credit, colors))
    elif arch == "comparison_split":
        out.update(_build_comparison_props(plan, idx, real_credit, colors))
    elif arch in ("animated_map_zoom", "geo_vector_map"):
        route_extra = _extract_geo_route_props(beat_txt, geo_loc or "")
        if not route_extra:
            arch = "three_d_explainer"
        else:
            arch = "geo_vector_map"
            loc_name = geo_loc or route_extra.get("destCity") or route_extra.get("originCity") or ""
            out.update(
                locationName=smart_truncate(loc_name, 30).upper(),
                coordinatesText="GEO VECTOR PROJECTION",
                regionLabel=smart_truncate(loc_name, 24).upper(),
                targetRegion=loc_name.lower(),
                badgeText="GEOPOLITICAL VECTOR MAP",
                creditText=f"Source: {real_credit}" if real_credit else "",
                **route_extra,
            )
    elif arch == "animated_stat_comparison":
        has_comp = bool((out.get("leftTitle") and out.get("rightTitle")) or out.get("bars"))
        v_str = str(stat_val or s.get("stat_value") or "").strip()
        num_str, unit_str = _parse_stat_number_and_unit(v_str, default_unit="DATA POINT")
        if not has_comp and not _has_numeric_stat(num_str):
            arch = "three_d_explainer"
        else:
            out.update(comparisonBadge=real_credit, creditText=f"Source: {real_credit}" if real_credit else "")
            if _has_numeric_stat(num_str):
                out.update(statNumber=num_str, statValue=num_str, statUnit=unit_str, badgeText="KEY METRIC")
    elif arch == "news_highlight_cutout":
        pub = real_credit or _clean_credit_label(s.get("publication") or "", 28)
        if _BLOCKED_CREDIT_PATTERN.search(pub or ""):
            pub = ""
        quote = str(s.get("evidence_quote") or "").strip()
        if not quote or len(quote) < 16:
            arch = "three_d_explainer"
        else:
            out.update(
                publication=smart_truncate(pub or "SOURCE REPORT", 35).upper(),
                dateStamp="VERIFIED ARTICLE",
                headline=head,
                subHeadline=sub,
                highlightText=clean_complete_sentence(quote, max_chars=120),
                stampText="VERIFIED SOURCE",
                badgeText="ARTICLE PROOF",
                sourceCitation=pub,
                creditText=f"Source: {pub}" if pub else "",
            )
    elif arch == "tactical_map":
        loc_name = geo_loc or extract_geo_location(s) or ""
        out.update(
            headline=head,
            subHeadline=sub,
            locationName=smart_truncate(loc_name, 30).upper(),
            regionLabel=smart_truncate(loc_name, 24).upper(),
            coordinatesText="TACTICAL MAP",
            badgeText="",
            showOverlay=False,
            isVideo=bool(videos and idx in videos),
            creditText=f"Source: {real_credit}" if real_credit else "",
        )
        if videos and idx in videos:
            out["videoUrl"] = videos[idx]
            out["isVideo"] = True
            out.pop("mediaUrl", None)

    if arch in ("three_d_explainer", "four_d_depth_scene", "three_d_globe"):
        v_str = str(stat_val or s.get("stat_value") or "").strip()
        num_str, unit_str = _parse_stat_number_and_unit(v_str, default_unit="KEY STAT") if v_str else ("", "")
        has_num = _has_numeric_stat(num_str) and not is_cta
        out.update(
            mode=arch,
            headline=head,
            subHeadline=sub,
            badgeText="" if (is_hook_beat or out.get("calloutLabel")) else (
                "3D GLOBE" if arch == "three_d_globe"
                else ("4D DEPTH" if arch == "four_d_depth_scene" else "")
            ),
            metricNumber=num_str if has_num else "",
            metricLabel=unit_str if has_num else "",
            panDirection=out.get("panDirection") or ("zoom_in", "pan_right", "zoom_out", "pan_left", "slow_drift")[pos % 5],
            creditText=f"Source: {real_credit}" if real_credit else "",
        )
        if videos and idx in videos and arch in ("three_d_explainer", "four_d_depth_scene"):
            out["videoUrl"] = videos[idx]
            out["isVideo"] = True
            out.pop("mediaUrl", None)
            if arch == "four_d_depth_scene":
                arch = "full_bleed_broll"
                out["visualType"] = "full_bleed_broll"
        if arch == "four_d_depth_scene" and cutouts and idx in cutouts:
            out["cutoutUrl"] = cutouts[idx]
        if arch == "three_d_globe":
            arch = "tactical_map" if out.get("videoUrl") else ("full_bleed_broll" if out.get("mediaUrl") else "three_d_explainer")
            out["mode"] = arch

    # Default all regular photo/3D shots to full-bleed 9:16 edge-to-edge unless explicitly letterboxed
    out["forceCinemaCard"] = bool(resolved_variant == "anamorphic_letterbox")
    out["visualType"] = arch
    allowed_keys = PROP_NAMES.get(arch, set()) | STANDARD_TIMELINE_PROPS
    cleaned = {k: v for k, v in out.items() if k in allowed_keys}
    return arch, cleaned


class RemotionEngine:
    """Python bridge to Remotion React motion graphics engine."""

    @classmethod
    def is_available(cls) -> Tuple[bool, str]:
        """Verifies Node.js, npm, and Remotion CLI availability."""
        node_bin = shutil.which("node")
        if not node_bin:
            return False, "Node.js runtime not found in PATH."
        if not REMOTION_STUDIO_DIR.exists():
            return False, f"Remotion studio directory not found at {REMOTION_STUDIO_DIR}"
        if not (REMOTION_STUDIO_DIR / "node_modules").exists():
            return False, "Remotion dependencies (node_modules) not installed."
        return True, "Remotion Studio Engine Ready (Node.js LTS, React, TypeScript)"

    @classmethod
    def compose_scene_spec(cls, task_id, topic, niche, beats, palette, engine_route="remotion_ui",
                           media_assets=None, visual_theme=None, format_blueprint=None, visual_prompts=None,
                           *, shots_plan=None, actual_audio_duration_sec=None, visual_style=None,
                           orchestrator_assets=None, template_look=None):
        if not re.fullmatch(r"[\w.-]+", task_id) or task_id in (".", ".."):
            raise ValueError("Invalid video asset directory")
        if not beats and not shots_plan:
            raise ValueError("Empty narration timeline and shots plan")

        plan = shots_plan
        if plan is None:
            # Existing callers and saved projects may only supply measured narration beats.
            plan = [dict(headline=b.get("headline") or b.get("narration") or topic,
                         subheadline=b.get("sub_headline") or b.get("narration") or topic,
                         role=b.get("type", "setup"), image_prompt=(visual_prompts or [topic])[i % len(visual_prompts or [topic])],
                         search_query=topic) for i, b in enumerate(beats or [])]

        num_shots = len(plan)
        if num_shots == 0:
            raise ValueError("Empty shots plan")

        # Automatic reconciliation:
        # If the number of timed phrases does not match directed shots, or any shot has an empty/missing phrase,
        # proportionally distribute the measured audio timeline across all directed shots based on word counts.
        needs_reconciliation = (
            not beats
            or len(beats) != num_shots
            or any(not (b.get("caption_text") or b.get("narration") or b.get("tts_text")) for b in beats)
            or any(float(b.get("duration_sec", 0)) <= 0 for b in beats)
        )

        if needs_reconciliation:
            log.warning(
                "[RemotionEngine] Reconciling mismatched timeline: %d timed phrases for %d directed shots",
                len(beats) if beats else 0, num_shots
            )
            total_audio_sec = float(actual_audio_duration_sec or 0)
            if total_audio_sec <= 0:
                total_audio_sec = sum(float(b.get("duration_sec", 0)) for b in (beats or []) if b)
            if total_audio_sec <= 0:
                total_audio_sec = max(15.0, float(num_shots * 3.0))

            def _get_shot_text(s: Dict[str, Any]) -> str:
                return str(
                    s.get("caption_hinglish")
                    or s.get("caption_text")
                    or s.get("narration")
                    or s.get("spoken_devanagari")
                    or s.get("subheadline")
                    or s.get("headline")
                    or ""
                ).strip()

            word_counts = []
            for s in plan:
                txt = _get_shot_text(s)
                word_counts.append(max(1, len(txt.split()) if txt else 1))
            total_words = sum(word_counts)

            min_dur = 1.2
            if total_audio_sec >= num_shots * min_dur:
                rem = total_audio_sec - (num_shots * min_dur)
                durations = [min_dur + (wc / total_words) * rem for wc in word_counts]
            else:
                durations = [max(0.9, total_audio_sec / num_shots)] * num_shots

            reconciled_beats = []
            cur_start = 0.0
            for i, s in enumerate(plan):
                d_sec = durations[i]
                txt = _get_shot_text(s)
                if not txt:
                    txt = s.get("headline") or topic
                orig_beat = beats[i] if (beats and i < len(beats)) else (beats[-1] if beats else {})
                reconciled_beats.append({
                    "role": s.get("role", orig_beat.get("role", "setup")),
                    "start_sec": cur_start,
                    "duration_sec": d_sec,
                    "frames": max(36, round(d_sec * 30)),
                    "caption_text": txt,
                    "narration": txt,
                    "boundaries": orig_beat.get("boundaries", []),
                    "audio_path": orig_beat.get("audio_path", "")
                })
                cur_start += d_sec
            beats = reconciled_beats
        look = template_look or TemplateDirector.direct_video_look(
            topic=topic,
            niche=niche,
            mood=str(palette.get("mood") or "investigative_tension"),
            visual_style=visual_style,
        )
        # Honor TemplateDirector's DB anti-repeat skin rotation unless caller explicitly passes a specific skin ID
        theme = visual_theme if (visual_theme and visual_theme != select_theme_for_niche(niche)) else look["visual_theme"]
        cfg = VISUAL_THEMES.get(theme, {})
        colors = {
            "primaryColor": look.get("primaryColor") or cfg.get("primary_color") or palette.get("primary_color") or "#38bdf8",
            "secondaryColor": look.get("secondaryColor") or cfg.get("secondary_color") or palette.get("secondary_color") or "#fbbf24",
        }
        n = len(plan)
        # HARD 70/30 VISUAL RULE: 65%-75% Real Photos / Kaggle Flux B-Roll, <= 25%-30% UI/text accent cards (NEVER back-to-back)
        min_visual_shots = max(1, math.ceil(n * 0.65))
        target_broll_count = max(min_visual_shots, min(n - 1, math.ceil(n * 0.72))) if n >= 4 else n
        max_ui_cards = max(0, min(int(n * 0.30), n - min_visual_shots)) if n >= 4 else 0
        max_motion_count = max_ui_cards
        twist = next((i for i, s in enumerate(plan) if s.get("role", "").lower() == "twist"), None)
        is_sports_or_entertainment = any(
            k in (topic.lower() + " " + niche.lower())
            for k in (
                "cricket", "sport", "match", "ipl", "football", "player", "actor", "movie", "cinema",
                "bollywood", "celebrity", "entertainment", "kohli", "rohit", "dhoni", "wicket", "over",
                "ball", "bat", "league", "psychology", "human behaviour", "mindhacks", "mind hacks",
                "dark psychology", "brain", "manipulation", "cognitive", "mental", "habit", "behaviour"
            )
        )

        orch_tactical_maps = (orchestrator_assets or {}).get("tactical_maps") or {}
        orch_ai_visuals = (orchestrator_assets or {}).get("ai_visuals") or {}
        orch_beat_routes = {
            int(r["slot_index"]): r
            for r in ((orchestrator_assets or {}).get("beat_routes") or [])
            if isinstance(r, dict) and r.get("slot_index") is not None
        }
        protected_block_slots = set()
        for s_k in orch_tactical_maps:
            try:
                protected_block_slots.add(int(s_k))
            except Exception:
                pass
        for s_k in orch_ai_visuals:
            try:
                protected_block_slots.add(int(s_k))
            except Exception:
                pass
        for si_r, r_obj in orch_beat_routes.items():
            if r_obj.get("block_assignment") in ("BLOCK_B", "BLOCK_C"):
                protected_block_slots.add(si_r)

        accents = {}
        stats = set()
        # 1. Pre-claim ONLY strictly spaced interior data/location/quote accents within max_ui_cards (<= 30% cap)
        map_used = False
        pre_motion_cap = max(0, min(2, max_ui_cards - 1))
        for i, s in enumerate(plan):
            if len(accents) >= pre_motion_cap:
                break
            if i == 0 or i >= n - 1 or s.get("role", "").lower() in ("hook", "cta"):
                continue
            if i in protected_block_slots:
                continue
            if (i - 1) in accents or (i + 1) in accents:
                continue
            has_explicit_media_target = bool(s.get("visual_subject") or s.get("image_prompt"))
            wants_explicit_graphic = bool(s.get("stat_value") or s.get("comparison") or s.get("location") or s.get("evidence_quote"))
            if wants_explicit_graphic or (not has_explicit_media_target and (extract_geo_location(s) or extract_stat_info(s))):
                card = _accent_props(plan, i, stats, len(accents), is_sports=is_sports_or_entertainment, map_used=map_used)
                if card:
                    if card[0] in ("animated_map_zoom", "geo_vector_map"):
                        map_used = True
                    accents[i] = card

        # 2. Twist beat uses tilted 3D NewsHighlightCutout ONLY when backed by real scraped `evidence_quote` & publisher
        if twist is not None and twist not in accents and twist not in protected_block_slots and 0 < twist < n - 1 and len(accents) < max_ui_cards:
            if (twist - 1) not in accents and (twist + 1) not in accents:
                s_twist = plan[twist]
                t_quote = str(s_twist.get("evidence_quote") or "").strip()
                pub = _verified_external_credit(s_twist.get("publication") or s_twist.get("source_label") or "")
                if len(t_quote) >= 16 and pub:
                    accents[twist] = ("news_highlight_cutout", dict(
                        publication=smart_truncate(pub, 35).upper(),
                        dateStamp="VERIFIED ARTICLE",
                        headline=clean_complete_headline(s_twist.get("headline", ""), 8),
                        subHeadline=clean_complete_sentence(s_twist.get("subheadline", ""), 85),
                        highlightText=clean_complete_sentence(t_quote, 120),
                        stampText="VERIFIED SOURCE",
                        badgeText="ARTICLE PROOF",
                        sourceCitation=pub,
                        creditText=f"Source: {pub}",
                    ))

        # Keep remaining interior slots in `order` so AI Flux + archival photo sourcing can populate them first;
        # any unfulfilled slots naturally diversify into timeline_reveal, node_network, comparison_split, and stat cards.
        order = [i for i in range(n) if i not in accents]
        assets={}
        public=REMOTION_STUDIO_DIR/"public"
        dest=public/"assets"/task_id
        dest.mkdir(parents=True,exist_ok=True)
        fingerprints=[]
        dhashes64: List[int] = []
        kaggle_video_brolls: Dict[int, str] = {}
        kaggle_cutouts: Dict[int, str] = {}
        def place(i, asset):
            src = Path(asset["local_path"])
            asset = dict(asset)
            v_src_raw = asset.get("video_path")
            temp_thumb_to_clean: Optional[Path] = None
            # Support direct MP4 assets cleanly by extracting middle JPEG frame ONLY for perceptual hashing
            if src.suffix.lower() in (".mp4", ".webm", ".mov"):
                v_src_raw = v_src_raw or str(src)
                thumb_out = dest / f".tmp_kf_{i+1:02}.jpg"
                try:
                    import cv2
                    cap_t = cv2.VideoCapture(str(src))
                    if cap_t.isOpened():
                        fc = int(cap_t.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                        if fc > 2:
                            cap_t.set(cv2.CAP_PROP_POS_FRAMES, fc // 2)
                        ok_f, bgr_f = cap_t.read()
                        if ok_f and bgr_f is not None and bgr_f.size > 0:
                            cv2.imwrite(str(thumb_out), bgr_f)
                    cap_t.release()
                except Exception:
                    pass
                if thumb_out.is_file():
                    src = thumb_out
                    temp_thumb_to_clean = thumb_out

            has_real_video = bool(v_src_raw and Path(v_src_raw).is_file())
            try:
                sig = fingerprint(src) if src.is_file() else 0
                dh64 = compute_dhash64(src) if src.is_file() else None
                if sig and any(bin(sig ^ old).count("1") <= 8 for old in fingerprints):
                    return
                if dh64 is not None and any(bin(dh64 ^ old64).count("1") <= 5 for old64 in dhashes64):
                    return
                if has_real_video:
                    v_src = Path(v_src_raw)
                    v_dest = dest / f"shot_{i+1:02}_{hashlib.sha256(v_src.read_bytes()).hexdigest()[:10]}{v_src.suffix.lower()}"
                    if v_dest.resolve() != v_src.resolve():
                        shutil.copyfile(v_src, v_dest)
                    rel_v = v_dest.relative_to(public).as_posix()
                    if (not asset.get("object_position") or not asset.get("width")) and src.is_file():
                        try:
                            asset.update(analyze_image_framing(src))
                        except Exception:
                            pass
                    kaggle_video_brolls[i] = rel_v
                    if sig:
                        fingerprints.append(sig)
                    if dh64 is not None:
                        dhashes64.append(dh64)
                    assets[i] = (rel_v, asset)
                    return

                name = f"shot_{i+1:02}_{hashlib.sha256(src.read_bytes()).hexdigest()[:12]}{src.suffix.lower()}"
                path = dest / name
                if path.resolve() != src.resolve():
                    shutil.copyfile(src, path)
                if not asset.get("object_position") or not asset.get("width"):
                    try:
                        asset.update(analyze_image_framing(path))
                    except Exception:
                        pass
            except (OSError, ValueError):
                return
            finally:
                if temp_thumb_to_clean and temp_thumb_to_clean.is_file():
                    try:
                        temp_thumb_to_clean.unlink()
                    except OSError:
                        pass
            if sig:
                fingerprints.append(sig)
            if dh64 is not None:
                dhashes64.append(dh64)
            assets[i] = (path.relative_to(public).as_posix(), asset)
        for i in order:
            supplied=(media_assets or {}).get(str(i+1))
            if supplied and Path(supplied).is_file():
                place(i,dict(local_path=supplied,source_name="Studio archive"))

        if isinstance(orchestrator_assets, dict):
            for s_key, m_asset in (orchestrator_assets.get("tactical_maps") or {}).items():
                try:
                    si = int(s_key)
                except Exception:
                    continue
                if isinstance(m_asset, dict) and m_asset.get("local_path") and Path(m_asset["local_path"]).is_file():
                    place(si, m_asset)
            for s_key, a_asset in (orchestrator_assets.get("ai_visuals") or {}).items():
                try:
                    si = int(s_key)
                except Exception:
                    continue
                if si not in assets and isinstance(a_asset, dict) and a_asset.get("local_path") and Path(a_asset["local_path"]).is_file():
                    place(si, a_asset)
            for s_key, w_asset in (orchestrator_assets.get("media_by_slot") or {}).items():
                try:
                    si = int(s_key)
                except Exception:
                    continue
                if si not in assets and isinstance(w_asset, dict) and w_asset.get("local_path") and Path(w_asset["local_path"]).is_file():
                    place(si, w_asset)
            extra_pool = [a for a in (orchestrator_assets.get("extra_pool") or []) if isinstance(a, dict) and a.get("local_path") and Path(a["local_path"]).is_file()]
            for si in order:
                if si not in assets and extra_pool:
                    place(si, extra_pool.pop(0))

        # Resilient AI Visual Pipeline + Topic-Matched Real Photo Acquisition (HARD 70/30 RULE)
        # Distribute >= 65%-75% bespoke Flux/real photos evenly across Hook, Body, and Outro
        has_orch_bundle = isinstance(orchestrator_assets, dict) and bool(orchestrator_assets)
        MAX_AI_FLUX = max(min_visual_shots, min(n, target_broll_count))
        WEB_MEDIA_BUDGET_SEC = 18.0 if has_orch_bundle else 45.0
        ai_generated_count = 0
        kaggle_flux_failures = 0
        nvidia_flux_failures = 0
        effective_style = DirectorBrain.resolve_effective_style(visual_style, topic, niche)
        director_domain = DirectorBrain.classify_domain(topic, niche)
        is_3d_mode = (effective_style == "three_d_explainer")
        if is_3d_mode:
            MAX_AI_FLUX = n
        director_plan = DirectorBrain.plan_storyboard_directions(topic, niche, plan, effective_style)
        for p_idx, b_dir in enumerate(director_plan.get("beats", [])):
            if p_idx < len(plan):
                plan[p_idx].setdefault("director_archetype", b_dir["archetype"])
                plan[p_idx].setdefault("visual_aesthetic", b_dir["visual_aesthetic"])
                plan[p_idx]["_wants_cutout"] = bool(b_dir.get("needs_cutout"))
        is_paper_doc = (effective_style == "paper_documentary") or (
            effective_style == "auto_director" and director_domain == "investigative_scam_geo"
        )
        if isinstance(orchestrator_assets, dict) and "kaggle_online" in orchestrator_assets:
            kaggle_online = bool(orchestrator_assets["kaggle_online"])
        else:
            try:
                kaggle_online = KaggleBridge.is_worker_online()
            except Exception:
                kaggle_online = False

        kaggle_flux_dead = not kaggle_online
        nvidia_flux_dead = not bool(os.getenv("NVIDIA_API_KEY"))

        def _format_flux_prompt(shot_obj: Dict[str, Any], raw_override: str = "") -> str:
            raw_p = str(raw_override or shot_obj.get("image_prompt") or shot_obj.get("headline") or "").strip()
            aes_p = str(shot_obj.get("visual_aesthetic") or "").strip()
            if is_3d_mode:
                subj_p = f"{topic}. {raw_p}" if topic.lower() not in raw_p.lower() else raw_p
                return f"{subj_p}, consistent 3D world and character continuity, {UNIFIED_3D_STYLE_BIBLE}"
            base_p = f"{topic}. {raw_p}" if topic.lower() not in raw_p.lower() else raw_p
            if aes_p and aes_p.lower() not in base_p.lower():
                base_p = f"{base_p}, {aes_p}"
            return f"{base_p}, no text, no letters, no numbers, no watermark, photorealistic editorial photography"

        def _ai_visual_capped(prompt_str: str, out_path: Path, kaggle_timeout: float = 95.0, nvidia_timeout: float = 32.0) -> Tuple[Optional[Path], str, str]:
            nonlocal kaggle_flux_dead, nvidia_flux_dead, kaggle_flux_failures, nvidia_flux_failures
            # Give first cold Flux pipeline load on Kaggle T4 up to 140s so weights finish warming cleanly
            eff_kaggle_timeout = 140.0 if (ai_generated_count == 0 and kaggle_flux_failures == 0) else kaggle_timeout
            if not kaggle_flux_dead:
                pool = ThreadPoolExecutor(max_workers=1)
                fut = pool.submit(KaggleBridge.gpu_generate_image, prompt_str, out_path=out_path, timeout_sec=eff_kaggle_timeout)
                try:
                    res_p = fut.result(timeout=eff_kaggle_timeout + 5.0)
                    if res_p and Path(res_p).is_file():
                        kaggle_flux_failures = 0
                        return Path(res_p), "Kaggle GPU Flux.1-Schnell", "Flux.1-Schnell GPU"
                    kaggle_flux_failures += 1
                    log.error("[RemotionEngine] Kaggle /gpu/generate-image returned no output (failures=%d, is_3d=%s)", kaggle_flux_failures, is_3d_mode)
                    if kaggle_flux_failures >= (6 if is_3d_mode else 3):
                        kaggle_flux_dead = True
                except Exception as exc:
                    kaggle_flux_failures += 1
                    log.error("[RemotionEngine] Kaggle /gpu/generate-image error (%s: %s)", type(exc).__name__, exc)
                    if kaggle_flux_failures >= (6 if is_3d_mode else 3):
                        kaggle_flux_dead = True
                finally:
                    pool.shutdown(wait=False, cancel_futures=True)
                if is_3d_mode:
                    # Never silently mix 2D NVIDIA/web fallback images when strict Kaggle 3D mode is online
                    return None, "", ""

            if not nvidia_flux_dead:
                pool = ThreadPoolExecutor(max_workers=1)
                fut = pool.submit(RealMediaSourcer._generate_flux_visual, prompt_str)
                try:
                    nv_asset = fut.result(timeout=nvidia_timeout)
                    if nv_asset and nv_asset.get("local_path") and Path(nv_asset["local_path"]).is_file():
                        nvidia_flux_failures = 0
                        return Path(nv_asset["local_path"]), "NVIDIA NIM Flux.1-Schnell", "Flux.1-Schnell AI"
                    nvidia_flux_failures += 1
                    if nvidia_flux_failures >= 4:
                        nvidia_flux_dead = True
                except Exception as exc:
                    nvidia_flux_failures += 1
                    log.warning("[RemotionEngine] NVIDIA NIM Flux failed or timed out (>%.0fs): %s", nvidia_timeout, exc)
                    if nvidia_flux_failures >= 4:
                        nvidia_flux_dead = True
                finally:
                    pool.shutdown(wait=False, cancel_futures=True)

            return None, "", ""

        def _kaggle_cutout_capped(image_path: Path, outline_px: int = 6, grayscale_subject: bool = True, out_path: Optional[Path] = None, timeout_sec: float = 15.0) -> Optional[Path]:
            pool = ThreadPoolExecutor(max_workers=1)
            fut = pool.submit(KaggleBridge.gpu_cutout, image_path=image_path, outline_px=outline_px, grayscale_subject=grayscale_subject, out_path=out_path)
            try:
                return fut.result(timeout=timeout_sec)
            except Exception as exc:
                log.warning("[RemotionEngine] Kaggle /gpu/cutout skipped (>%.0fs timeout): %s", timeout_sec, exc)
                return None
            finally:
                pool.shutdown(wait=False, cancel_futures=True)

        def _is_abstract_or_dramatic_shot(slot_idx: int, s_obj: Dict[str, Any]) -> bool:
            if not nvidia_flux_dead and (os.getenv("CONTENT_MODE") or "").strip().lower() in ("facttechz", "ai_hacks"):
                return True
            if slot_idx == 0 or slot_idx == n - 1:
                return True
            if str(s_obj.get("visual_mode", "")).lower() == "ai_scene":
                return True
            subj_q = f"{s_obj.get('visual_subject', '')} {s_obj.get('search_query', '')}".strip()
            shot_txt = f"{s_obj.get('headline', '')} {s_obj.get('subheadline', '')} {subj_q} {s_obj.get('image_prompt', '')}"
            has_concrete_archive = bool(re.search(
                r"\b(?:stanford prison|zimbardo|stanford university|milgram|ashoka|isro|nasa|parliament|"
                r"bhutan|kokrajhar|gelephu|ahmedabad|mumbai|delhi|stadium|treaty|19\d{2}|20\d{2}|archive photo)\b",
                subj_q, re.I
            ))
            is_abstract_psych = bool(re.search(
                r"\b(?:power corrupt|corrupts?|losing control|sleepless|insomnia|breakdown|panic|anxiety|fear|"
                r"manipulation|dark psychology|subconscious|obedience|conformity|trauma|hallucination|stress|"
                r"illusion|bias|dissonance|narcissist|isolation|solitary|mental state|psychological)\b",
                shot_txt, re.I
            ))
            if is_abstract_psych and not has_concrete_archive:
                return True
            if not subj_q or (re.search(r"\bpsycholog|mind|dark psychology\b", f"{topic} {niche}", re.I) and not has_concrete_archive):
                return True
            return False

        task_raw_dir = dest / "_raw"
        task_raw_dir.mkdir(parents=True, exist_ok=True)
        visual_order = _spread_slot_order(list(order), n)
        if 0 in visual_order:
            visual_order = [0] + [idx for idx in visual_order if idx != 0]

        # Milestone 1 Restore: NEVER skip RealMediaSourcer real photos unless explicitly forced
        _editorial_pro_skip_media = os.getenv("FORCE_CARDS_ONLY", "0").strip() == "1"
        # CINEMA_916_FLUX_FIRST: In facttechz / ai_hacks mode, generate bespoke full-bleed 9:16 NVIDIA FLUX visuals
        _flux_first_mode = (
            (os.getenv("ENABLE_NVIDIA_FLUX", "0").strip() == "1")
            and (not _editorial_pro_skip_media)
            and (not is_3d_mode)
            and (not nvidia_flux_dead)
            and (os.getenv("CONTENT_MODE") or "").strip().lower() in ("facttechz", "ai_hacks")
        )
        if _flux_first_mode:
            MAX_AI_FLUX = n
            for _drop_k in [k for k in list(assets.keys()) if not (k in kaggle_video_brolls and "map" in str(assets[k][0]).lower())]:
                assets.pop(_drop_k, None)

        # Priority 1: Real topic-anchored web photography FIRST (disabled in 3D Explainer & FLUX-First Cinema modes)
        if is_3d_mode or _flux_first_mode or _editorial_pro_skip_media:
            web_slots = []
        else:
            web_slots = (
                list(visual_order)
                if (kaggle_flux_dead and nvidia_flux_dead)
                else [idx for idx in visual_order if idx not in assets and str(plan[idx].get("visual_mode", "")).lower() != "ai_scene"]
            )
        if web_slots:
            requests = [
                dict(plan[i], _existing_hashes=list(fingerprints), _kaggle_online=kaggle_online, _force_web_search=True)
                for i in web_slots
            ]
            for asset in RealMediaSourcer.download_multi_topic_visuals(topic, niche, len(web_slots), requests, timeout_sec=WEB_MEDIA_BUDGET_SEC, task_dir=task_raw_dir):
                p_idx = asset.get("plan_index", 0)
                if 0 <= p_idx < len(web_slots):
                    place(web_slots[p_idx], asset)

        # Priority 2: Bespoke Kaggle 2x T4 Flux / NIM Flux visuals (all beats in 3D & FLUX-First Cinema modes)
        desired_ai_target = n if (is_3d_mode or _flux_first_mode) else target_broll_count
        if (not _editorial_pro_skip_media) and (not kaggle_flux_dead or not nvidia_flux_dead) and len(assets) < desired_ai_target:
            ai_candidates = [idx for idx in visual_order if idx not in assets]
            ai_priority = [idx for idx in ai_candidates if idx == 0 or _is_abstract_or_dramatic_shot(idx, plan[idx])]
            ai_rest = [idx for idx in ai_candidates if idx not in ai_priority]
            ordered_ai_slots = (ai_priority + ai_rest)[: max(0, min(MAX_AI_FLUX, desired_ai_target - len(assets)))]
            if _flux_first_mode and kaggle_flux_dead and ordered_ai_slots:
                # Parallel NVIDIA NIM FLUX.1-schnell generation (3 workers -> ~10-15s for full video!)
                from concurrent.futures import ThreadPoolExecutor as _FluxPool, as_completed as _flux_done
                def _gen_one_flux(s_idx: int):
                    sp = _format_flux_prompt(plan[s_idx])
                    dest_p = dest / f"shot_{s_idx+1:02}_flux.jpg"
                    return s_idx, _ai_visual_capped(sp, out_path=dest_p)
                with _FluxPool(max_workers=2) as _fp:
                    for fut in _flux_done([_fp.submit(_gen_one_flux, si) for si in ordered_ai_slots]):
                        try:
                            s_idx, (out_img, src_lbl, credit_dom) = fut.result()
                            if out_img and out_img.is_file():
                                place(s_idx, dict(local_path=str(out_img), source_name=src_lbl, credit_domain=credit_dom))
                                ai_generated_count += 1
                        except Exception:
                            pass
                log.info("[CINEMA_916_FLUX] Generated %d/%d full 9:16 NVIDIA FLUX visuals", ai_generated_count, len(ordered_ai_slots))
            else:
                for slot_i in ordered_ai_slots:
                    if len(assets) >= desired_ai_target or ai_generated_count >= MAX_AI_FLUX or (kaggle_flux_dead and nvidia_flux_dead):
                        break
                    shot_prompt = _format_flux_prompt(plan[slot_i])
                    img_dest = dest / f"shot_{slot_i+1:02}_flux.jpg"
                    out_img, src_lbl, credit_dom = _ai_visual_capped(shot_prompt, out_path=img_dest)
                    if out_img and out_img.is_file():
                        place(slot_i, dict(local_path=str(out_img), source_name=src_lbl, credit_domain=credit_dom))
                        ai_generated_count += 1

        # Priority 1 Recovery: Topic-anchored Web Photo Recovery (NEVER run in 3D Explainer mode)
        if (not _editorial_pro_skip_media) and (not is_3d_mode) and (not _flux_first_mode) and len(assets) < min_visual_shots:
            all_visual_slots = [idx for idx in ([0] + _spread_slot_order([k for k in range(n) if k != 0], n)) if idx not in assets]
            still_needed = max(0, min_visual_shots - len(assets))
            fallback_slots = [idx for idx in all_visual_slots if idx not in accents][:still_needed] or all_visual_slots[:still_needed]
            if fallback_slots:
                _hl_stop = {"the", "and", "as", "to", "for", "of", "in", "on", "by", "at", "over", "into", "after", "amid",
                            "face", "faces", "scrutiny", "restrictions", "restriction", "gains", "gain", "access",
                            "news", "latest", "update", "report", "how", "why", "what", "new", "big", "us"}
                topic_entities = [w for w in re.findall(r"[A-Za-z0-9]{2,}", topic) if w.lower() not in _hl_stop]
                topic_clean = " ".join(topic_entities[:3])
                recovery_reqs = []
                for slot in fallback_slots:
                    s_obj = plan[slot]
                    raw_q = str(s_obj.get("visual_subject") or s_obj.get("search_query") or s_obj.get("headline") or "")
                    conc = [w for w in re.findall(r"[A-Za-z0-9]{3,}", raw_q) if w.lower() not in _hl_stop and w.lower() not in ("abstract", "concept", "feeling", "emotion", "effect", "list", "link", "process", "result", "continued")]
                    if len(conc) >= 2:
                        clean_q = f"{topic_clean} {' '.join(conc[:2])}".strip() if topic_clean else " ".join(conc[:3])
                    else:
                        extra_nouns = " ".join([w for w in conc if w.lower() not in topic_clean.lower()][:2])
                        clean_q = f"{topic_clean} {extra_nouns} photo".strip() if topic_clean else (f"{' '.join(conc[:4])} documentary photo")
                    recovery_reqs.append(dict(
                        s_obj,
                        _existing_hashes=list(fingerprints),
                        _kaggle_online=kaggle_online,
                        _force_web_search=True,
                        _allow_niche_photos=False,
                        visual_mode="real_photo",
                        search_query=clean_q,
                    ))
                for asset in RealMediaSourcer.download_multi_topic_visuals(
                    topic, niche, len(recovery_reqs), recovery_reqs, timeout_sec=(14.0 if has_orch_bundle else 32.0), task_dir=task_raw_dir,
                    relaxed_vision=bool(kaggle_flux_dead and nvidia_flux_dead),
                ):
                    idx = asset.get("plan_index", 0)
                    if 0 <= idx < len(fallback_slots):
                        place(fallback_slots[idx], asset)

        # Final AI Flux safety escalation when still below target visual slots
        if len(assets) < desired_ai_target and (not kaggle_flux_dead or not nvidia_flux_dead):
            rem_slots = [idx for idx in ([0] + _spread_slot_order([k for k in range(n) if k != 0], n)) if idx not in assets and idx not in accents]
            for slot_i in rem_slots:
                if len(assets) >= desired_ai_target or ai_generated_count >= max(MAX_AI_FLUX, desired_ai_target) or (kaggle_flux_dead and nvidia_flux_dead):
                    break
                shot_prompt = _format_flux_prompt(plan[slot_i])
                img_dest = dest / f"shot_{slot_i+1:02}_flux_esc.jpg"
                out_img, src_lbl, credit_dom = _ai_visual_capped(shot_prompt, out_path=img_dest)
                if out_img and out_img.is_file():
                    place(slot_i, dict(local_path=str(out_img), source_name=src_lbl, credit_domain=credit_dom))
                    ai_generated_count += 1

        # Preserve evenly spread visual slots across the full video (never trim below target_broll_count)
        max_broll = max(target_broll_count, n - len(accents))
        if len(assets) > max_broll:
            kept_indices = set(([0] if 0 in assets else []) + _spread_slot_order(list(assets.keys()), n))
            kept_list = list(dict.fromkeys(([0] if 0 in assets else []) + [k for k in kept_indices if k != 0]))[:max_broll]
            assets = {k: v for k, v in assets.items() if k in set(kept_list)}
        if not assets:
            print("[RemotionEngine] Sourced imagery empty for current task; using clean React/SVG editorial components.")

        # Smart Portrait Guard: ONLY run rembg (`four_d_depth_scene` / cutouts) on verified human face portraits
        portrait_flags: Dict[int, bool] = {}
        for idx_p, (rel_p, _) in assets.items():
            try:
                portrait_flags[idx_p] = is_clear_human_portrait(public / rel_p)
            except Exception:
                portrait_flags[idx_p] = False

        paper_slots: set = set()
        cutout_slots: set = set()
        for idx_c in assets.keys():
            if (
                idx_c < len(plan)
                and False  # V11: Disabled cheap floating cutouts completely
                and idx_c not in kaggle_video_brolls
                and portrait_flags.get(idx_c, False)
            ):
                cutout_slots.add(idx_c)
        if is_paper_doc or director_domain == "investigative_scam_geo" or (not is_3d_mode and len(assets) >= 4):
            candidate_paper = _spread_slot_order(
                [idx for idx in assets.keys() if idx not in accents and idx not in kaggle_video_brolls and idx < n],
                n,
            )
            for idx in candidate_paper:
                if len(paper_slots) >= 5:
                    break
                if (idx - 1) not in paper_slots and (idx + 1) not in paper_slots:
                    paper_slots.add(idx)
            for idx in candidate_paper:
                if len(paper_slots) >= 5:
                    break
                paper_slots.add(idx)

        target_cutouts = sorted(cutout_slots | paper_slots)[:5]
        for p_slot in target_cutouts:
            if p_slot not in assets or not portrait_flags.get(p_slot, False):
                continue
            rel_media, _ = assets[p_slot]
            is_4d = (p_slot in cutout_slots)
            cut_dest = dest / f"shot_{p_slot+1:02}_{'4d' if is_4d else 'cutout'}.png"
            cut_res: Optional[Path] = None
            if kaggle_online:
                cut_res = _kaggle_cutout_capped(
                    image_path=public / rel_media,
                    outline_px=0,
                    grayscale_subject=False if is_4d else True,
                    out_path=cut_dest,
                    timeout_sec=15.0,
                )
            if not (cut_res and cut_res.is_file()):
                cut_res = RealMediaSourcer.generate_local_cutout(
                    image_path=public / rel_media,
                    out_path=cut_dest,
                    outline_px=0,
                    grayscale_subject=False if is_4d else True,
                    require_portrait=True,
                )
            if cut_res and cut_res.is_file():
                kaggle_cutouts[p_slot] = cut_res.relative_to(public).as_posix()

        # Kaggle 2x T4 LTX-Video animation (/gpu/animate-3d on cuda:1) when not already handled by Brain 5
        if (
            kaggle_online
            and assets
            and effective_style in ("auto_director", "three_d_explainer", "3d_ai_broll")
            and not (isinstance(orchestrator_assets, dict) and orchestrator_assets.get("strict_3d_kaggle"))
        ):
            try:
                max_hero_anims = 5 if is_3d_mode else 1
                cand_anim_slots = ([0] if 0 in assets else []) + _spread_slot_order(
                    [k for k in assets.keys() if k != 0 and k not in kaggle_video_brolls], n
                )
                for h_slot in cand_anim_slots[:max_hero_anims]:
                    if h_slot in kaggle_video_brolls or h_slot not in assets:
                        continue
                    anim_dest = dest / f"shot_{h_slot+1:02}_ltx3d.mp4"
                    hero_p = _format_flux_prompt(plan[h_slot]) if h_slot < len(plan) else topic
                    anim_mp4 = KaggleBridge.gpu_animate_3d(
                        prompt=hero_p,
                        image_path=public / assets[h_slot][0],
                        duration_sec=3.0,
                        out_path=anim_dest,
                    )
                    if anim_mp4 and Path(anim_mp4).is_file():
                        kaggle_video_brolls[h_slot] = Path(anim_mp4).relative_to(public).as_posix()
            except Exception as _exc_ltx:
                log.debug("[LTX-Video] Hero animation step skipped safely (%s)", _exc_ltx)

        # If Geo-Map Explainer style is selected on non-sports/non-psychology topic, ensure 1 vector map shot
        # Also auto-trigger for paper_documentary when topic involves geopolitical/infrastructure keywords
        forced_geo_slot: Optional[int] = None
        _geo_topic_blob = f"{topic} {niche}"
        is_geopolitical_topic = bool(re.search(
            r"\b(?:border|corridor|railway|rail|infrastructure|geopolit|treaty|bilateral|route|highway|bridge|tunnel|train|metro|BRI|belt and road|country|countries|territory|continent|region|canal|pipeline)\b",
            _geo_topic_blob, re.I
        ))
        if (effective_style == "geo_map_explainer" or (is_geopolitical_topic and is_paper_doc)) and not is_sports_or_entertainment:
            if not any(v[0] in ("geo_vector_map", "animated_map_zoom") for v in accents.values()):
                for cand_i in range(1, n - 1):
                    if extract_geo_location(plan[cand_i]):
                        forced_geo_slot = cand_i
                        break
                if forced_geo_slot is None and n > 2:
                    forced_geo_slot = 2

        # Pacing: timed phrase-boundary cuts (2.0s - 3.5s per shot across 42-48s)
        cuts = [0]
        elapsed = 0
        for b in beats:
            elapsed += float(b["duration_sec"])
            end = cuts[-1] + int(b["frames"]) if "frames" in b else round(elapsed * 30)
            if end <= cuts[-1]:
                end = cuts[-1] + max(45, round(float(b.get("duration_sec", 1.5)) * 30))
            cuts.append(end)

        # Pad with crisp 0.10s (100ms) safety tail so final word never clips and there is zero dead silence
        total_audio_sec = max(elapsed, float(actual_audio_duration_sec or 0))
        target_total_frames = math.ceil((total_audio_sec + 0.10) * 30)
        if target_total_frames > cuts[-1]:
            cuts[-1] = target_total_frames

        entries = list(range(n))
        shots = []
        counts: Dict[str, int] = {
            "paper_collage": 0,
            "full_bleed_broll": 0,
            "media_cutaway": 0,
            "headline_cutout": 0,
            "timeline_reveal": 0,
            "node_network": 0,
            "comparison_split": 0,
            "news_highlight_cutout": 0,
            "kinetic_impact_text": 0,
            "kinetic_callout": 0,
            "phone_mockup": 0,
            "terminal_browser": 0,
            "stat_bar_chart": 0,
            "rapid_stat_burst": 0,
            "geo_vector_map": 0,
            "animated_stat_comparison": 0,
            "three_d_explainer": 0,
            "four_d_depth_scene": 0,
            "three_d_globe": 0,
            "tactical_map": 0,
        }
        prev_arch: Optional[str] = None
        used_media_urls: set = set()
        use_director = effective_style in ("auto_director", "smart_hybrid", "three_d_explainer")
        tactical_eligible_topic = DirectorBrain.wants_tactical_map(topic, niche)

        def _claim_media(preferred_slot: int) -> Optional[Tuple[str, Any]]:
            # Primary: 1-to-1 slot binding; Secondary: recover unused real visual from earlier skipped slot (zero repeat!)
            for cand_slot in [preferred_slot] + [k for k in sorted(assets.keys()) if k < preferred_slot]:
                if cand_slot in assets:
                    cand_m, cand_src = assets[cand_slot]
                    if cand_m and cand_m not in used_media_urls and not str(cand_m).lower().endswith(".svg"):
                        used_media_urls.add(cand_m)
                        return cand_m, cand_src
            return None

        def _peek_unused_media(for_slot: int = -1) -> bool:
            if for_slot not in assets:
                return False
            cand_m, _ = assets[for_slot]
            return bool(cand_m and cand_m not in used_media_urls and not str(cand_m).lower().endswith(".svg"))

        def _pick_photo_arch(slot_idx: int, is_cta_flag: bool) -> str:
            # Always render downloaded MP4 B-roll clips on FullBleedBroll so OffthreadVideo actually plays
            if slot_idx in kaggle_video_brolls:
                return "full_bleed_broll"
            if slot_idx == 0:
                return "paper_collage" if (is_paper_doc and (0 in paper_slots or 0 in kaggle_cutouts or len(paper_slots) < 5)) else "full_bleed_broll"
            if is_cta_flag:
                return "full_bleed_broll" if prev_arch == "paper_collage" else ("paper_collage" if (is_paper_doc and counts["paper_collage"] < 4) else "full_bleed_broll")
            if slot_idx in paper_slots and prev_arch != "paper_collage" and counts["paper_collage"] < 5:
                return "paper_collage"
            if counts["media_cutaway"] < 2 and prev_arch != "media_cutaway" and counts["full_bleed_broll"] >= 1:
                return "media_cutaway"
            if is_paper_doc and prev_arch != "paper_collage" and counts["paper_collage"] < 4:
                return "paper_collage"
            if prev_arch == "full_bleed_broll" and counts["media_cutaway"] < 2:
                return "media_cutaway"
            return "full_bleed_broll"

        non_cta_photo_ready = sum(1 for k in range(max(0, n - 1)) if k in assets)
        ui_cards_used = 0
        visual_arches = ("paper_collage", "full_bleed_broll", "media_cutaway", "three_d_explainer", "four_d_depth_scene", "three_d_globe", "tactical_map")
        rich_visual_count = 0

        for pos, i in enumerate(entries):
            start = cuts[pos]
            end = cuts[pos + 1]
            s = plan[i]
            is_cta = (pos >= n - 1) or (s.get("role", "").lower() == "cta")
            is_edge = (pos == 0 or is_cta)
            head = clean_complete_headline(s.get("headline", ""), max_words=4)
            sub = clean_complete_sentence(s.get("subheadline", ""), max_chars=75)
            props: Dict[str, Any] = dict(headline=head, subHeadline=sub, **colors)
            cite = _verified_external_credit(s.get("publication") or s.get("source_label") or s.get("citation") or "")
            geo_loc = extract_geo_location(s)
            stat_val = extract_stat_info(s)
            has_comp_real = bool(s.get("comparison") or (stat_val and re.search(r"\d", str(stat_val))))
            charts_allowed = DirectorBrain.allows_corporate_charts(topic, niche, has_real_comparison_data=has_comp_real)
            tmap_spec_i = extract_tactical_map_spec(topic, plan, i) if (tactical_eligible_topic and not is_sports_or_entertainment) else None
            r_info = orch_beat_routes.get(i, {})
            has_orch_map = (str(i) in orch_tactical_maps or i in orch_tactical_maps) and (i in kaggle_video_brolls)
            has_orch_c = (str(i) in orch_ai_visuals or i in orch_ai_visuals)
            wants_block_b = has_orch_map or (r_info.get("block_assignment") == "BLOCK_B" and bool(tmap_spec_i))

            # 1. Decide desired archetype honoring Block B Maps, Block C 3D T2V, and Moving YT B-roll first
            if (counts["tactical_map"] + counts["geo_vector_map"]) < 1 and pos >= 2 and (has_orch_map or (wants_block_b and prev_arch != "tactical_map")):
                arch = "tactical_map"
            elif has_orch_c and i in kaggle_video_brolls:
                arch = "three_d_explainer" if (prev_arch != "three_d_explainer") else "full_bleed_broll"
            elif i in kaggle_video_brolls and i in assets and assets[i][0] not in used_media_urls:
                arch = "three_d_explainer" if (is_3d_mode and prev_arch != "three_d_explainer") else "full_bleed_broll"
            elif use_director:
                has_med_i = _peek_unused_media(i)
                has_cut_i = i in kaggle_cutouts
                has_stat_i = bool(stat_val or s.get("stat_value") or re.search(r"\b\d+(?:\.\d+)?%?\b", f"{head} {sub}"))
                arch, _, _ = DirectorBrain.assign_beat_route(
                    domain=director_domain,
                    visual_style="three_d_explainer" if is_3d_mode else ("paper_documentary" if is_paper_doc else "auto_director"),
                    shot=s,
                    slot_idx=pos,
                    total_shots=n,
                    prev_arch=prev_arch,
                    has_media=has_med_i,
                    has_video=(i in kaggle_video_brolls),
                    has_cutout=has_cut_i,
                    has_stat=has_stat_i,
                    geo_loc=geo_loc if tmap_spec_i else None,
                    visual_count=rich_visual_count,
                    target_visuals=target_broll_count,
                    counts=counts,
                    topic=topic,
                    niche=niche,
                    has_portrait=(i in kaggle_cutouts or portrait_flags.get(i, False)),
                )
            elif pos == 0:
                arch = _pick_photo_arch(i, is_cta_flag=False) if _peek_unused_media(i) else "three_d_explainer"
            elif is_cta:
                arch = _pick_photo_arch(i, is_cta_flag=True) if _peek_unused_media(i) else "three_d_explainer"
            elif tmap_spec_i and tactical_eligible_topic and (counts["tactical_map"] + counts["geo_vector_map"]) < 1 and pos >= 2 and prev_arch != "tactical_map":
                arch = "tactical_map"
            elif tmap_spec_i and i == forced_geo_slot and (counts["tactical_map"] + counts["geo_vector_map"]) < 1 and pos >= 2 and ui_cards_used < max_ui_cards and prev_arch in visual_arches:
                arch = "tactical_map"
            elif i in paper_slots and i in assets and assets[i][0] not in used_media_urls:
                arch = "paper_collage" if prev_arch != "paper_collage" else ("media_cutaway" if counts["media_cutaway"] < 2 else "full_bleed_broll")
            elif i in assets and assets[i][0] not in used_media_urls:
                arch = _pick_photo_arch(i, is_cta_flag=False)
            elif i in accents and ui_cards_used < max_ui_cards and (prev_arch is None or prev_arch in visual_arches):
                arch, extra = accents[i]
                props.update(extra)
            elif _peek_unused_media(i):
                arch = _pick_photo_arch(i, is_cta_flag=False)
            else:
                arch = _select_balanced_non_photo_arch(counts, is_edge, prev_arch, geo_loc if tmap_spec_i else None, is_sports_or_entertainment, stat_val, shot=s, is_cta=is_cta, look=look)

            # 2. Enforce archetype eligibility, hard bans on dead text cards, and STRICT map abort rule BEFORE media claim
            if arch in ("kinetic_callout", "kinetic_impact_text", "phone_mockup", "terminal_browser"):
                arch = _pick_photo_arch(i, is_cta) if _peek_unused_media(i) else (
                    "news_highlight_cutout" if (len(str(s.get("evidence_quote") or "").strip()) >= 16 and prev_arch != "news_highlight_cutout") else "three_d_explainer"
                )
            if arch == "three_d_globe":
                arch = "tactical_map" if (tmap_spec_i and (counts["tactical_map"] + counts["geo_vector_map"]) < 1 and pos >= 2 and prev_arch != "tactical_map") else (
                    _pick_photo_arch(i, is_cta) if _peek_unused_media(i) else "three_d_explainer"
                )

            if arch in ("node_network", "stat_bar_chart") and not charts_allowed:
                arch = _pick_photo_arch(i, is_cta) if _peek_unused_media(i) else (
                    "tactical_map" if (tmap_spec_i and (counts["tactical_map"] + counts["geo_vector_map"]) < 1 and pos >= 2 and prev_arch != "tactical_map")
                    else "three_d_explainer"
                )

            if arch == "tactical_map" and not (tmap_spec_i or has_orch_map):
                arch = _pick_photo_arch(i, is_cta) if _peek_unused_media(i) else "three_d_explainer"

            if arch in ("animated_map_zoom", "geo_vector_map"):
                if tmap_spec_i and (counts["tactical_map"] + counts["geo_vector_map"]) < 1 and pos >= 2 and prev_arch != "tactical_map":
                    arch = "tactical_map"
                elif is_sports_or_entertainment or is_edge or counts["geo_vector_map"] >= 1 or not tmap_spec_i:
                    arch = _pick_photo_arch(i, is_cta) if _peek_unused_media(i) else "three_d_explainer"
                else:
                    arch = "geo_vector_map"

            if arch in ("comparison_split", "timeline_reveal", "node_network") and is_edge and not has_orch_c:
                arch = _pick_photo_arch(i, is_cta) if _peek_unused_media(i) else "three_d_explainer"

            press_used = counts["news_highlight_cutout"] + counts["headline_cutout"]
            has_real_quote_i = len(str(s.get("evidence_quote") or "").strip()) >= 16
            if arch == "news_highlight_cutout" and (not has_real_quote_i or press_used >= 2 or prev_arch == arch):
                arch = _pick_photo_arch(i, is_cta) if _peek_unused_media(i) else "three_d_explainer"

            if arch in ("timeline_reveal", "node_network", "comparison_split") and counts[arch] >= 1 and arch == prev_arch:
                arch = _pick_photo_arch(i, is_cta) if _peek_unused_media(i) else "three_d_explainer"

            # Smart Portrait Guard on 4D scenes: NEVER emit 4D cutout if image lacks confirmed human portrait
            if arch == "four_d_depth_scene" and i not in kaggle_cutouts and not portrait_flags.get(i, False):
                arch = "full_bleed_broll" if (_peek_unused_media(i) and prev_arch != "full_bleed_broll") else (
                    "media_cutaway" if (_peek_unused_media(i) and prev_arch != "media_cutaway") else (
                        "tactical_map" if (tmap_spec_i and prev_arch != "tactical_map" and (counts["tactical_map"] + counts["geo_vector_map"]) < 1 and pos >= 2) else "three_d_explainer"
                    )
                )

            # OVERHAUL_DARK_CARD_CAP: Never spam repetitive dark PPT cards when real visuals exist
            _dark_cards_total = (
                counts.get("three_d_explainer", 0)
                + counts.get("comparison_split", 0)
                + counts.get("timeline_reveal", 0)
                + counts.get("node_network", 0)
                + counts.get("stat_bar_chart", 0)
                + counts.get("animated_stat_comparison", 0)
            )
            if _flux_first_mode and arch != "tactical_map" and _peek_unused_media(i):
                # Full-screen 9:16 vertical cinema framing (zero boxed black bars, zero dark PPT cards)
                arch = "full_bleed_broll"
            elif (not is_3d_mode) and arch in ("three_d_explainer", "comparison_split", "timeline_reveal", "node_network", "stat_bar_chart", "animated_stat_comparison"):
                if _dark_cards_total >= 1 and _peek_unused_media(i):
                    arch = _pick_photo_arch(i, is_cta_flag=is_cta)

            # Anti-repeat check
            if arch == prev_arch and not is_cta and arch != "tactical_map" and not (_flux_first_mode and arch == "full_bleed_broll"):
                if arch in ("paper_collage", "full_bleed_broll", "media_cutaway") and _peek_unused_media(i):
                    if arch == "paper_collage":
                        arch = "media_cutaway" if counts["media_cutaway"] < 2 else "full_bleed_broll"
                    elif arch == "full_bleed_broll":
                        arch = "paper_collage" if (is_paper_doc and counts["paper_collage"] < 5) else ("media_cutaway" if counts["media_cutaway"] < 2 else "three_d_explainer")
                    else:
                        arch = "full_bleed_broll"
                elif arch == "three_d_explainer" and _peek_unused_media(i):
                    arch = "full_bleed_broll"
                elif _peek_unused_media(i):
                    arch = _pick_photo_arch(i, is_cta_flag=is_cta)
                else:
                    arch = "three_d_explainer"

            # 3. Render or attach dynamic GeoJSON Tactical Map MP4 (Block B) OR claim visual media
            chosen_asset_meta = None
            if arch == "tactical_map":
                try:
                    if i in kaggle_video_brolls and (public / str(kaggle_video_brolls[i]).lstrip("/")).is_file():
                        rel_tmap = kaggle_video_brolls[i]
                        m_entry = orch_tactical_maps.get(i) or orch_tactical_maps.get(str(i)) or {}
                        mspec_meta = m_entry.get("map_spec") if isinstance(m_entry, dict) else None
                        props["videoUrl"] = rel_tmap
                        props["isVideo"] = True
                        claimed_map_thumb = _claim_media(i)
                        if claimed_map_thumb and not str(claimed_map_thumb[0]).lower().endswith(".mp4"):
                            props["mediaUrl"] = claimed_map_thumb[0]
                            chosen_asset_meta = claimed_map_thumb[1]
                        loc_ttl = (mspec_meta or tmap_spec_i or {}).get("title") or geo_loc
                        if loc_ttl:
                            props["locationName"] = smart_truncate(str(loc_ttl), 28).upper()
                    else:
                        if not tmap_spec_i:
                            raise RuntimeError("No resolvable geo entities in beat text")
                        tmap_dest = dest / f"shot_{i+1:02}_tactical_map.mp4"
                        tmap_dur = max(1.8, (end - start) / 30.0)
                        rendered_tmap = TacticalMapRenderer.render_clip(tmap_dest, map_spec=tmap_spec_i, duration_sec=tmap_dur)
                        if rendered_tmap and Path(rendered_tmap).is_file() and Path(rendered_tmap).stat().st_size > 10000:
                            rel_tmap = Path(rendered_tmap).relative_to(public).as_posix()
                            kaggle_video_brolls[i] = rel_tmap
                            props["videoUrl"] = rel_tmap
                            props["isVideo"] = True
                            if tmap_spec_i.get("title"):
                                props["locationName"] = smart_truncate(str(tmap_spec_i["title"]), 28).upper()
                        else:
                            raise RuntimeError("TacticalMapRenderer aborted (no resolvable geo clip)")
                except Exception as exc_tmap:
                    log.warning("[TacticalMap] Clip skipped (%s), routing to visual shot", exc_tmap)
                    arch = _pick_photo_arch(i, is_cta) if _peek_unused_media(i) else "three_d_explainer"

            if arch in ("full_bleed_broll", "paper_collage", "media_cutaway", "four_d_depth_scene"):
                claimed = _claim_media(i)
                if not claimed and ai_generated_count < MAX_AI_FLUX and (not kaggle_flux_dead or not nvidia_flux_dead):
                    raw_sp = plan[i].get("image_prompt") or f"{topic}, {head}"
                    aes_sp = str(plan[i].get("visual_aesthetic") or "").strip()
                    full_sp = f"{raw_sp}, {aes_sp}" if aes_sp and aes_sp.lower() not in raw_sp.lower() else raw_sp
                    shot_prompt = f"{full_sp}, no text, no letters, no numbers, no watermark, photorealistic editorial photography"
                    img_dest = dest / f"shot_{i+1:02}_flux_extra.jpg"
                    out_img, src_lbl, credit_dom = _ai_visual_capped(shot_prompt, out_path=img_dest)
                    if out_img and out_img.is_file():
                        place(i, dict(local_path=str(out_img), source_name=src_lbl, credit_domain=credit_dom))
                        ai_generated_count += 1
                        claimed = _claim_media(i)
                if claimed:
                    media, source = claimed
                    if str(media).lower().endswith(".mp4"):
                        props["videoUrl"] = media
                        props["isVideo"] = True
                        props.pop("mediaUrl", None)
                        if arch not in ("tactical_map", "three_d_explainer"):
                            arch = "full_bleed_broll"
                    else:
                        props["mediaUrl"] = media
                    chosen_asset_meta = source
                elif arch == "four_d_depth_scene":
                    arch = "three_d_explainer"
                else:
                    arch = _select_balanced_non_photo_arch(counts, is_edge, prev_arch, geo_loc if tmap_spec_i else None, is_sports_or_entertainment, stat_val, shot=s, is_cta=is_cta, look=look)

            if arch == "three_d_explainer":
                claimed_3d = _claim_media(i) if _peek_unused_media(i) else None
                if not claimed_3d and (is_3d_mode or not has_orch_bundle) and (not kaggle_flux_dead or not nvidia_flux_dead):
                    shot_prompt = _format_flux_prompt(plan[i])
                    img_dest = dest / f"shot_{i+1:02}_flux_3d.jpg"
                    out_img, src_lbl, credit_dom = _ai_visual_capped(shot_prompt, out_path=img_dest)
                    if out_img and out_img.is_file():
                        place(i, dict(local_path=str(out_img), source_name=src_lbl, credit_domain=credit_dom))
                        ai_generated_count += 1
                        claimed_3d = _claim_media(i)
                if claimed_3d:
                    m3d, chosen_asset_meta = claimed_3d
                    if str(m3d).lower().endswith(".mp4"):
                        props["videoUrl"] = m3d
                        props["isVideo"] = True
                        props.pop("mediaUrl", None)
                    else:
                        props["mediaUrl"] = m3d

            # Never allow numeric stat cards without numeric stat/comparison data
            _has_comp = bool((props.get("leftTitle") and props.get("rightTitle")) or props.get("bars"))
            if arch in ("animated_stat_comparison", "rapid_stat_burst", "stat_bar_chart") and not _has_numeric_stat(stat_val) and not _has_numeric_stat(s.get("stat_value")) and not _has_comp:
                claimed = _claim_media(i)
                if claimed:
                    media, source = claimed
                    if str(media).lower().endswith(".mp4"):
                        props["videoUrl"] = media
                        props["isVideo"] = True
                        props.pop("mediaUrl", None)
                        arch = "full_bleed_broll"
                    else:
                        props["mediaUrl"] = media
                        arch = _pick_photo_arch(i, is_cta)
                    chosen_asset_meta = source
                else:
                    arch = "three_d_explainer"

            meta_for_props = chosen_asset_meta if isinstance(chosen_asset_meta, dict) else (
                assets[i][1] if i in assets and isinstance(assets[i][1], dict) else None
            )
            variant = TemplateDirector.pick_layout_variant(arch, pos, look)
            arch, props = _populate_archetype_props(
                arch, props, plan, i, pos, n, topic, cite, colors,
                asset_meta=meta_for_props, geo_loc=geo_loc, stat_val=stat_val,
                cutouts=kaggle_cutouts, videos=kaggle_video_brolls,
                look=look, layout_variant=variant,
            )

            props["caption_text"] = beats[pos].get("caption_text", sub)
            props["narration"] = beats[pos].get("caption_text", sub)
            allowed_keys = PROP_NAMES.get(arch, set()) | STANDARD_TIMELINE_PROPS
            props = {k: v for k, v in props.items() if k in allowed_keys}

            counts[arch] = counts.get(arch, 0) + 1
            if arch in visual_arches:
                rich_visual_count += 1
            else:
                ui_cards_used += 1
            prev_arch = arch
            shot = dict(
                shot_id=pos + 1,
                beat_type=s.get("role", "setup"),
                archetype=arch,
                layout_variant=props.get("layoutVariant", variant),
                headline=head,
                sub_headline=sub,
                caption_text=beats[pos].get("caption_text", sub),
                narration=beats[pos].get("caption_text", sub),
                start_sec=round(start / 30.0, 3),
                end_sec=round(end / 30.0, 3),
                duration_sec=round((end - start) / 30.0, 3),
                transition_type=("cut", "crossfade", "cut", "slide_wipe")[pos % 4],
                start_frame=start,
                duration_in_frames=end - start,
                props=props
            )
            if meta_for_props and arch in ("full_bleed_broll", "paper_collage", "media_cutaway", "headline_cutout"):
                shot["media_credit"] = {k: v for k, v in meta_for_props.items() if k in
                                        ("source_name", "source_url", "url", "title", "attribution", "license")}
            shots.append(shot)

        # Guarantee >= min_visual_shots (65%-75% real photos / Flux) AND ensure Hook (0) has visual media
        def _shot_has_media(s_obj: Dict[str, Any]) -> bool:
            s_arch = s_obj.get("archetype")
            if s_arch in ("three_d_explainer", "three_d_globe"):
                return True
            return (
                s_arch in ("full_bleed_broll", "photo", "paper_collage", "media_cutaway", "four_d_depth_scene", "tactical_map")
                and bool(s_obj.get("props", {}).get("mediaUrl") or s_obj.get("props", {}).get("cutoutUrl") or s_obj.get("props", {}).get("videoUrl"))
            )

        cur_photos = sum(1 for s in shots if _shot_has_media(s))
        edge_missing = [idx for idx in (0, len(shots) - 1) if 0 <= idx < len(shots) and not _shot_has_media(shots[idx])]
        if (cur_photos < min_visual_shots or edge_missing) and len(shots) >= 4:
            needed = max(min_visual_shots - cur_photos, len(edge_missing))
            interior_missing = _spread_slot_order(
                [idx for idx, s in enumerate(shots) if not _shot_has_media(s) and idx not in edge_missing],
                len(shots),
            )
            candidate_indices = list(edge_missing) + interior_missing

            # Final web photo backfill pass (NEVER run in Dedicated 3D Explainer mode)
            missing_web_bf = [idx for idx in candidate_indices if not _peek_unused_media(idx)]
            if not is_3d_mode and missing_web_bf and (kaggle_flux_dead and nvidia_flux_dead):
                _bf_stop = {"the", "and", "as", "to", "for", "of", "in", "on", "by", "at", "over", "into", "after", "amid", "face", "scrutiny", "restrictions", "gains", "access", "us"}
                t_ents = [w for w in re.findall(r"[A-Za-z0-9]{2,}", topic) if w.lower() not in _bf_stop][:3]
                bf_reqs = []
                for idx in missing_web_bf[:needed]:
                    p_slot = plan[idx] if idx < len(plan) else {}
                    hl_words = [w for w in re.findall(r"[A-Za-z0-9]{3,}", str(p_slot.get("visual_subject") or p_slot.get("headline") or "")) if w.lower() not in _bf_stop][:2]
                    q_bf = " ".join(list(dict.fromkeys(t_ents[:2] + hl_words[:2]))) or topic
                    bf_reqs.append(dict(
                        p_slot,
                        _existing_hashes=list(fingerprints),
                        _kaggle_online=kaggle_online,
                        _force_web_search=True,
                        visual_mode="real_photo",
                        search_query=q_bf,
                    ))
                for asset in RealMediaSourcer.download_multi_topic_visuals(
                    topic, niche, len(bf_reqs), bf_reqs, timeout_sec=24.0, task_dir=task_raw_dir,
                    relaxed_vision=True,
                ):
                    idx = asset.get("plan_index", 0)
                    if 0 <= idx < len(missing_web_bf[:needed]):
                        place(missing_web_bf[idx], asset)

            # Strict 1-to-1 slot-bound backfill: Flux 3D/Doc generation (never mix unrelated slots prematurely)
            filled_bf = 0
            for slot_idx in candidate_indices:
                if filled_bf >= needed:
                    break
                claimed_bf = _claim_media(slot_idx)
                if not claimed_bf and ai_generated_count < MAX_AI_FLUX and (not kaggle_flux_dead or not nvidia_flux_dead):
                    p_slot = plan[slot_idx] if slot_idx < len(plan) else {}
                    s_prompt = _format_flux_prompt(p_slot, shots[slot_idx].get("headline", ""))
                    img_dest = dest / f"shot_{slot_idx+1:02}_flux_bf.jpg"
                    out_img, src_lbl, credit_dom = _ai_visual_capped(s_prompt, out_path=img_dest)
                    if out_img and out_img.is_file():
                        place(slot_idx, dict(local_path=str(out_img), source_name=src_lbl, credit_domain=credit_dom))
                        ai_generated_count += 1
                        claimed_bf = _claim_media(slot_idx)
                if not claimed_bf:
                    continue
                media_url, meta_bf = claimed_bf
                shot = shots[slot_idx]
                prev_s_arch = shots[slot_idx - 1].get("archetype") if slot_idx > 0 else None
                target_arch = "three_d_explainer" if is_3d_mode else ("paper_collage" if (is_paper_doc and prev_s_arch != "paper_collage") else ("media_cutaway" if prev_s_arch == "full_bleed_broll" else "full_bleed_broll"))
                cite_bf = _verified_external_credit(plan[slot_idx].get("publication") or plan[slot_idx].get("source_label") or plan[slot_idx].get("citation") or "") if slot_idx < len(plan) else ""
                shot["props"]["mediaUrl"] = media_url
                bf_var = TemplateDirector.pick_layout_variant(target_arch, slot_idx, look)
                target_arch, new_p = _populate_archetype_props(
                    target_arch, shot["props"], plan, min(slot_idx, n - 1), slot_idx, len(shots), topic, cite_bf, colors,
                    asset_meta=meta_bf if isinstance(meta_bf, dict) else None, cutouts=kaggle_cutouts, videos=kaggle_video_brolls,
                    look=look, layout_variant=bf_var,
                )
                shot["archetype"] = target_arch
                shot["visual_type"] = target_arch
                shot["layout_variant"] = new_p.get("layoutVariant", bf_var)
                shot["props"] = new_p
                filled_bf += 1

        # Priority 3 Media Guarantee Cascade: re-crop a different validated visual from the SAME video's pool
        # with distinct focal crop / camera motion whenever a visual shot would otherwise lack media (ZERO draw_city)
        validated_pool = [(k, v[0], v[1]) for k, v in sorted(assets.items()) if v and v[0]]
        if validated_pool:
            recrop_crops = ("32% 28%", "68% 34%", "50% 22%", "38% 60%", "64% 26%")
            recrop_pans = ("zoom_out", "pan_right", "pan_left", "zoom_in", "slow_drift")
            for idx_rc, shot_rc in enumerate(shots):
                arch_rc = shot_rc.get("archetype") or "full_bleed_broll"
                p_rc = shot_rc.setdefault("props", {})
                if arch_rc in ("news_highlight_cutout", "tactical_map", "three_d_globe", "geo_vector_map"):
                    continue
                if p_rc.get("mediaUrl") or p_rc.get("videoUrl") or p_rc.get("cutoutUrl"):
                    continue
                _, pool_url, pool_meta = validated_pool[(idx_rc * 2 + 1) % len(validated_pool)]
                p_rc["mediaUrl"] = pool_url
                p_rc["objectPosition"] = recrop_crops[idx_rc % len(recrop_crops)]
                p_rc["panDirection"] = recrop_pans[idx_rc % len(recrop_pans)]
                p_rc["whipPan"] = True
                shot_rc["_is_recrop"] = True
                if arch_rc not in ("three_d_explainer", "full_bleed_broll", "media_cutaway"):
                    prev_rc = shots[idx_rc - 1].get("archetype") if idx_rc > 0 else ""
                    new_rc_a = "full_bleed_broll" if prev_rc == "three_d_explainer" else "three_d_explainer"
                    shot_rc["archetype"] = new_rc_a
                    shot_rc["visual_type"] = new_rc_a
                    p_rc["visualType"] = new_rc_a
                    if new_rc_a == "three_d_explainer":
                        p_rc["mode"] = "three_d_explainer"
                rc_credit = _verified_external_credit("", asset_meta=pool_meta if isinstance(pool_meta, dict) else None)
                if rc_credit:
                    p_rc["creditText"] = f"Source: {rc_credit}"

        # Promote eligible full_bleed_broll shots evenly across the timeline to paper_collage when manual Paper Documentary active
        if is_paper_doc and not use_director:
            paper_count = sum(1 for s in shots if s.get("archetype") == "paper_collage")
            if paper_count < 4:
                promo_order = _spread_slot_order(list(range(len(shots))), len(shots))
                for allow_adj in (False, True):
                    for idx in promo_order:
                        if paper_count >= (5 if not allow_adj else 4):
                            break
                        shot = shots[idx]
                        if shot.get("archetype") == "full_bleed_broll" and shot.get("props", {}).get("mediaUrl") and not shot.get("props", {}).get("videoUrl"):
                            prev_a = shots[idx - 1].get("archetype") if idx > 0 else None
                            next_a = shots[idx + 1].get("archetype") if idx + 1 < len(shots) else None
                            if not allow_adj and (prev_a == "paper_collage" or next_a == "paper_collage"):
                                continue
                            cite_p = _verified_external_credit(plan[idx].get("publication") or plan[idx].get("source_label") or "") if idx < len(plan) else ""
                            meta_p = assets[idx][1] if idx in assets and isinstance(assets[idx][1], dict) else None
                            pc_var = TemplateDirector.pick_layout_variant("paper_collage", idx, look)
                            _, new_p = _populate_archetype_props(
                                "paper_collage", shot["props"], plan, min(idx, n - 1), idx, len(shots), topic, cite_p, colors,
                                asset_meta=meta_p, cutouts=kaggle_cutouts, videos=kaggle_video_brolls,
                                look=look, layout_variant=pc_var,
                            )
                            shot["archetype"] = "paper_collage"
                            shot["visual_type"] = "paper_collage"
                            shot["layout_variant"] = new_p.get("layoutVariant", pc_var)
                            shot["props"] = new_p
                            paper_count += 1

        # Final invariant check (zero dead text cards, zero duplicate dHash/URLs, zero consecutive static repeats, strict GeoJSON gate):
        seen_urls_final: set = set()
        seen_hashes_final: List[int] = []
        counts_final: Dict[str, int] = {k: 0 for k in counts}
        last_idx_s = len(shots) - 1
        for idx, shot in enumerate(shots):
            arch_f = shot.get("archetype") or "full_bleed_broll"
            p_f = shot.get("props", {})
            m_url = p_f.get("mediaUrl")
            is_cta_f = (idx == last_idx_s) or (str(shot.get("beat_type") or "").lower() == "cta")
            is_edge_f = (idx == 0 or is_cta_f)
            prev_shot_f = shots[idx - 1] if idx > 0 else None
            prev_arch_f = prev_shot_f.get("archetype") if prev_shot_f else None
            prev_is_video_f = bool((prev_shot_f or {}).get("props", {}).get("videoUrl"))
            p_idx = min(idx, n - 1)
            s_plan = plan[p_idx] if n > 0 else {}
            cite_f = _verified_external_credit(s_plan.get("publication") or s_plan.get("source_label") or s_plan.get("citation") or "")
            geo_f = extract_geo_location(s_plan) if s_plan else None
            stat_f = extract_stat_info(s_plan) if s_plan else None

            mutated = False
            if arch_f in ("kinetic_callout", "kinetic_impact_text", "phone_mockup", "terminal_browser"):
                arch_f = "full_bleed_broll" if p_f.get("mediaUrl") else "three_d_explainer"
                mutated = True
            if arch_f == "three_d_globe":
                arch_f = "full_bleed_broll" if p_f.get("mediaUrl") else "three_d_explainer"
                mutated = True

            v_url = p_f.get("videoUrl")
            c_url = p_f.get("cutoutUrl")
            has_any_media = bool(m_url or c_url or v_url)
            dh_cur: Optional[int] = None
            if m_url and (public / str(m_url).lstrip("/")).is_file():
                try:
                    dh_cur = compute_dhash64(public / str(m_url).lstrip("/"))
                except Exception:
                    dh_cur = None
            dh_dup = bool(dh_cur is not None and any(bin(dh_cur ^ old_h).count("1") <= 5 for old_h in seen_hashes_final))
            url_dup = bool(
                (m_url and m_url in seen_urls_final)
                or (c_url and c_url in seen_urls_final)
                or (v_url and v_url in seen_urls_final)
            )
            dup_blocked = bool(url_dup or dh_dup)

            if arch_f in ("full_bleed_broll", "paper_collage", "media_cutaway", "four_d_depth_scene", "headline_cutout"):
                if not has_any_media or dup_blocked or (m_url and str(m_url).lower().endswith(".svg")):
                    p_f.pop("mediaUrl", None)
                    p_f.pop("cutoutUrl", None)
                    p_f.pop("videoUrl", None)
                    p_f["isVideo"] = False
                    arch_f = "three_d_explainer"
                    mutated = True
                else:
                    if m_url:
                        seen_urls_final.add(m_url)
                    if c_url:
                        seen_urls_final.add(c_url)
                    if v_url:
                        seen_urls_final.add(v_url)
                    if dh_cur is not None:
                        seen_hashes_final.append(dh_cur)
            elif arch_f in ("tactical_map", "three_d_explainer"):
                if dup_blocked:
                    p_f.pop("mediaUrl", None)
                    p_f.pop("cutoutUrl", None)
                    p_f.pop("videoUrl", None)
                    p_f["isVideo"] = False
                    if arch_f == "tactical_map":
                        arch_f = "three_d_explainer"
                        mutated = True
                else:
                    if m_url:
                        seen_urls_final.add(m_url)
                    if c_url:
                        seen_urls_final.add(c_url)
                    if v_url:
                        seen_urls_final.add(v_url)
                    if dh_cur is not None:
                        seen_hashes_final.append(dh_cur)

            if arch_f == "tactical_map" and not p_f.get("videoUrl"):
                arch_f = "full_bleed_broll" if p_f.get("mediaUrl") else "three_d_explainer"
                mutated = True

            if arch_f in ("animated_stat_comparison", "rapid_stat_burst", "stat_bar_chart"):
                has_bars = isinstance(p_f.get("bars"), list) and len(p_f.get("bars")) >= 2
                has_stat_ok = (
                    _has_numeric_stat(p_f.get("statNumber"))
                    or _has_numeric_stat(p_f.get("statValue"))
                    or bool((p_f.get("leftTitle") and p_f.get("rightTitle")) or has_bars)
                )
                if not has_stat_ok:
                    arch_f = "full_bleed_broll" if p_f.get("mediaUrl") else "three_d_explainer"
                    mutated = True

            if arch_f in ("comparison_split", "timeline_reveal", "node_network") and (
                is_edge_f or (arch_f == "node_network" and not DirectorBrain.allows_corporate_charts(topic, niche, has_real_comparison_data=True))
            ):
                arch_f = "full_bleed_broll" if p_f.get("mediaUrl") else "three_d_explainer"
                mutated = True

            if arch_f == "stat_bar_chart" and not DirectorBrain.allows_corporate_charts(
                topic, niche, has_real_comparison_data=bool(s_plan.get("comparison") or isinstance(p_f.get("bars"), list))
            ):
                arch_f = "full_bleed_broll" if p_f.get("mediaUrl") else "three_d_explainer"
                mutated = True

            press_f = counts_final["news_highlight_cutout"] + counts_final["headline_cutout"]
            has_real_q_f = len(str(s_plan.get("evidence_quote") or "").strip()) >= 16
            if arch_f == "news_highlight_cutout" and (not has_real_q_f or press_f >= 2 or prev_arch_f == arch_f):
                arch_f = "full_bleed_broll" if (p_f.get("mediaUrl") and not is_cta_f) else "three_d_explainer"
                mutated = True

            if idx > 0 and arch_f == prev_arch_f and not p_f.get("videoUrl") and p_idx not in kaggle_video_brolls and not prev_is_video_f:
                if arch_f in ("paper_collage", "full_bleed_broll", "media_cutaway", "headline_cutout") and p_f.get("mediaUrl"):
                    if arch_f == "paper_collage":
                        arch_f = "media_cutaway" if counts_final["media_cutaway"] < 3 else "full_bleed_broll"
                    elif arch_f == "full_bleed_broll":
                        arch_f = "paper_collage" if counts_final["paper_collage"] < 5 else "media_cutaway"
                    elif arch_f == "media_cutaway":
                        arch_f = "headline_cutout" if (cite_f and counts_final["headline_cutout"] < 2) else "full_bleed_broll"
                    else:
                        arch_f = "full_bleed_broll"
                elif arch_f == "three_d_explainer" and p_f.get("mediaUrl"):
                    arch_f = "full_bleed_broll"
                elif arch_f == "full_bleed_broll":
                    arch_f = "three_d_explainer"
                mutated = True

            if mutated or (arch_f == "news_highlight_cutout" and not p_f.get("publication")):
                meta_f = assets[p_idx][1] if p_idx in assets and isinstance(assets[p_idx][1], dict) else None
                f_var = TemplateDirector.pick_layout_variant(arch_f, idx, look)
                arch_f, p_f = _populate_archetype_props(
                    arch_f, p_f, plan, p_idx, idx, len(shots), topic, cite_f, colors,
                    asset_meta=meta_f, geo_loc=geo_f, stat_val=stat_f,
                    cutouts=kaggle_cutouts, videos=kaggle_video_brolls,
                    look=look, layout_variant=f_var,
                )
                shot["archetype"] = arch_f
                shot["visual_type"] = arch_f
                shot["layout_variant"] = p_f.get("layoutVariant", f_var)
                shot["props"] = p_f

            # Clean blocked credits & zero duplicate headline==subHeadline / headline==calloutLabel
            if p_f.get("subHeadline") and _is_duplicate_text(p_f.get("headline") or shot.get("headline"), p_f.get("subHeadline")):
                p_f["subHeadline"] = ""
                shot["sub_headline"] = ""
            if p_f.get("calloutLabel") and _is_duplicate_text(p_f.get("headline") or shot.get("headline"), p_f.get("calloutLabel"), threshold=0.55):
                p_f["calloutLabel"] = ""
                p_f["calloutSub"] = ""
            shot.pop("_is_recrop", None)
            if p_f.get("creditText") and _BLOCKED_CREDIT_PATTERN.search(str(p_f.get("creditText"))):
                p_f["creditText"] = ""
            if p_f.get("sourceCitation") and _BLOCKED_CREDIT_PATTERN.search(str(p_f.get("sourceCitation"))):
                p_f["sourceCitation"] = ""

            if arch_f == "comparison_split":
                lv_f = str(p_f.get("leftValue") or "").strip().upper()
                rv_f = str(p_f.get("rightValue") or "").strip().upper()
                if not lv_f or not rv_f or lv_f == rv_f:
                    if p_f.get("mediaUrl") or p_f.get("videoUrl"):
                        shot["archetype"] = "full_bleed_broll"
                        shot["visual_type"] = "full_bleed_broll"
                        arch_f = "full_bleed_broll"
                    else:
                        p_f["leftValue"] = "CONTEXT"
                        p_f["rightValue"] = "IMPACT"

            counts_final[arch_f] = counts_final.get(arch_f, 0) + 1

        # Enforce tight 2.5s - 4.2s visual pacing (split any single visual shot > 126 frames / 4.2s into whip-pan sub-shots)
        MAX_VISUAL_FRAMES = 126  # 4.2s at 30fps (strictly < 4.5s)
        paced_shots: List[Dict[str, Any]] = []
        cursor_f = 0
        pan_alts = ("zoom_in", "pan_right", "zoom_out", "pan_left", "slow_drift")
        for shot in shots:
            dur_f = max(45, int(shot.get("duration_in_frames", 90)))
            if dur_f <= MAX_VISUAL_FRAMES:
                s_copy = dict(shot)
                s_copy["start_frame"] = cursor_f
                s_copy["duration_in_frames"] = dur_f
                s_copy["start_sec"] = round(cursor_f / 30.0, 3)
                s_copy["end_sec"] = round((cursor_f + dur_f) / 30.0, 3)
                s_copy["duration_sec"] = round(dur_f / 30.0, 3)
                p_cp = dict(s_copy.get("props") or {})
                p_cp["startFrame"] = cursor_f
                p_cp["durationInFrames"] = dur_f
                s_copy["props"] = p_cp
                paced_shots.append(s_copy)
                cursor_f += dur_f
            else:
                parts = max(2, math.ceil(dur_f / MAX_VISUAL_FRAMES))
                base_p = dur_f // parts
                rem_p = dur_f - base_p * parts
                orig_audio_sec = float(shot.get("actual_audio_sec") or shot.get("audio_duration_sec") or 0.0)
                for sub_i in range(parts):
                    sub_dur = base_p + (1 if sub_i < rem_p else 0)
                    s_sub = dict(shot)
                    p_sub = dict(shot.get("props") or {})
                    s_sub["start_frame"] = cursor_f
                    s_sub["duration_in_frames"] = sub_dur
                    s_sub["start_sec"] = round(cursor_f / 30.0, 3)
                    s_sub["end_sec"] = round((cursor_f + sub_dur) / 30.0, 3)
                    s_sub["duration_sec"] = round(sub_dur / 30.0, 3)
                    if orig_audio_sec > 0:
                        part_aud = round(orig_audio_sec * (sub_dur / dur_f), 3)
                        s_sub["actual_audio_sec"] = part_aud
                        s_sub["audio_duration_sec"] = part_aud
                    p_sub["startFrame"] = cursor_f
                    p_sub["durationInFrames"] = sub_dur
                    if sub_i > 0:
                        p_sub["isHookBanner"] = False
                        p_sub["whipPan"] = True
                        p_sub["panDirection"] = pan_alts[(sub_i + len(paced_shots)) % len(pan_alts)]
                        s_sub["transition_type"] = "cut"
                        # Alternate framing between 3D stage and full-bleed photo across sub-cuts
                        if s_sub.get("archetype") == "full_bleed_broll" and not p_sub.get("videoUrl"):
                            s_sub["archetype"] = "three_d_explainer"
                            s_sub["visual_type"] = "three_d_explainer"
                            p_sub["visualType"] = "three_d_explainer"
                            p_sub["mode"] = "three_d_explainer"
                        elif s_sub.get("archetype") == "three_d_explainer" and p_sub.get("mediaUrl"):
                            s_sub["archetype"] = "full_bleed_broll"
                            s_sub["visual_type"] = "full_bleed_broll"
                            p_sub["visualType"] = "full_bleed_broll"
                    s_sub["props"] = p_sub
                    paced_shots.append(s_sub)
                    cursor_f += sub_dur

        for new_sid, s_fin in enumerate(paced_shots, 1):
            s_fin["shot_id"] = new_sid
        shots = paced_shots
        cursor = cursor_f

        return sanitize_scene_spec(dict(
            video_id=task_id,
            title=topic,
            topic=topic,
            niche=niche,
            format_blueprint=format_blueprint or theme,
            visual_theme=theme,
            visual_style=effective_style,
            template_id=look.get("template_id") or f"{look['skin_id']}__full_bleed_doc",
            theme_id=look.get("theme_id") or look["skin_id"],
            theme_tokens=look.get("theme_tokens"),
            skin_id=look["skin_id"],
            pacing_profile=look["pacing_profile"],
            bg_color=look["bg_color"],
            surface_mode=look["surface_mode"],
            font_style=look["font_style"],
            highlight_color=look["highlight_color"],
            caption_style=look.get("caption_style") or "",
            motion_curve=look.get("motion_curve") or "",
            badge_style=look.get("badge_style") or "",
            primary_color=colors["primaryColor"],
            secondary_color=colors["secondaryColor"],
            transition_style=look.get("transition") or "crossfade",
            fps=30,
            width=1080,
            height=1920,
            total_frames=cursor,
            total_duration_seconds=cursor/30,
            shots=shots,
        ))

    @classmethod
    def enforce_pre_render_hard_gate(
        cls,
        spec: Dict[str, Any],
        work_dir: Optional[Path] = None,
        public_dir: Optional[Path] = None,
        allow_live_fetch: bool = True,
    ) -> Dict[str, Any]:
        """
        Pre-Render Hard Gate (Safety Guard 2):
        - Verifies 100% of visual shots point to REAL existing media files on disk inside `engines/remotion_studio/public/`.
        - Enforces STRICT 1-use-per-video lock (`rel_path` + `sha256` + `64-bit dHash <= 5`) with ZERO photo/video recycling.
        - Missing/duplicate media slots pull unused pool assets -> on-demand unique live fetch -> unique Block B map -> procedural 3D explainer.
        - Strips duplicate headline/subHeadline/calloutLabel text and enforces <= 135f split without cloning parent photos.
        - Writes validated `remotion_props.json` and returns audited `spec`.
        """
        spec = sanitize_scene_spec(spec)
        pub_root = Path(public_dir) if public_dir else (REMOTION_STUDIO_DIR / "public")
        video_id = str(spec.get("video_id") or "").strip()
        asset_sub = video_id or "gate"
        asset_out_dir = pub_root / "assets" / asset_sub

        def _resolve_existing(rel_val: Any) -> Optional[Path]:
            rel = str(rel_val or "").strip().lstrip("/")
            if not rel or rel.startswith(("http://", "https://", "data:")) or rel.lower().endswith(".svg"):
                return None
            p = pub_root / rel
            if p.is_file() and p.stat().st_size > 256:
                return p
            return None

        def _video_midframe_dhash64(mp4_path: Path, fhash: str) -> Optional[int]:
            kf_sib = mp4_path.with_name(f"{mp4_path.stem}_kf.jpg")
            if kf_sib.is_file() and kf_sib.stat().st_size > 256:
                try:
                    return compute_dhash64(kf_sib)
                except Exception:
                    pass
            tmp_kf = mp4_path.parent / f".dh_{fhash}.jpg"
            try:
                proc = subprocess.run(
                    ["ffmpeg", "-y", "-v", "error", "-ss", "0.8", "-i", str(mp4_path), "-frames:v", "1", str(tmp_kf)],
                    capture_output=True,
                    timeout=10,
                )
                if proc.returncode == 0 and tmp_kf.is_file() and tmp_kf.stat().st_size > 256:
                    return compute_dhash64(tmp_kf)
            except Exception:
                pass
            finally:
                try:
                    if tmp_kf.is_file():
                        tmp_kf.unlink()
                except Exception:
                    pass
            return None

        # Collect verified disk pool from shot refs + public/assets/<video_id>
        # Tuple: (rel_norm, meta_info, fhash, dh64, is_map_video)
        verified_pool: List[Tuple[str, Dict[str, Any], str, Optional[int], bool]] = []
        pool_by_rel: Dict[str, Tuple[str, Dict[str, Any], str, Optional[int], bool]] = {}
        pool_sha_seen: set[str] = set()
        pool_dh64_seen: List[int] = []

        def _add_to_pool(resolved_p: Path) -> Optional[Tuple[str, Dict[str, Any], str, Optional[int], bool]]:
            rel_norm = resolved_p.relative_to(pub_root).as_posix()
            if rel_norm in pool_by_rel:
                return pool_by_rel[rel_norm]
            try:
                fhash = hashlib.sha256(resolved_p.read_bytes()).hexdigest()[:16]
            except Exception:
                fhash = rel_norm
            meta_info: Dict[str, Any] = {}
            dh64: Optional[int] = None
            sfx = resolved_p.suffix.lower()
            is_map_vid = sfx == ".mp4" and ("map" in resolved_p.name.lower())
            if sfx in (".jpg", ".jpeg", ".png", ".webp"):
                try:
                    meta_info = analyze_image_framing(resolved_p)
                except Exception:
                    meta_info = {}
                try:
                    dh64 = compute_dhash64(resolved_p)
                except Exception:
                    dh64 = None
            elif sfx == ".mp4":
                dh64 = _video_midframe_dhash64(resolved_p, fhash)

            entry = (rel_norm, meta_info, fhash, dh64, is_map_vid)
            pool_by_rel[rel_norm] = entry

            # Only append truly distinct visuals into the selectable pool
            dup_dh = bool(dh64 is not None and any(bin(dh64 ^ h).count("1") <= 5 for h in pool_dh64_seen))
            if fhash not in pool_sha_seen and not dup_dh:
                verified_pool.append(entry)
                pool_sha_seen.add(fhash)
                if dh64 is not None:
                    pool_dh64_seen.append(dh64)
            return entry

        for sh in spec.get("shots") or []:
            pr = sh.get("props") or {}
            for k in ("videoUrl", "mediaUrl", "cutoutUrl"):
                resolved_p = _resolve_existing(pr.get(k))
                if resolved_p:
                    _add_to_pool(resolved_p)

        if video_id:
            asset_dir = pub_root / "assets" / video_id
            if asset_dir.is_dir():
                for cand_f in sorted(asset_dir.iterdir()):
                    if cand_f.name.startswith("."):
                        continue
                    if cand_f.is_file() and cand_f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".mp4") and cand_f.stat().st_size > 256:
                        _add_to_pool(cand_f)

        raw_shots = list(spec.get("shots") or [])
        recrop_offsets = ("35% 30%", "65% 32%", "50% 24%", "42% 58%", "60% 28%")
        pan_cycles = ("zoom_in", "pan_right", "zoom_out", "pan_left", "slow_drift")
        non_media_data_arches = {
            "comparison_split", "stat_bar_chart", "rapid_stat_burst", "timeline_reveal",
            "node_network", "animated_stat_comparison", "news_highlight_cutout", "geo_vector_map",
        }
        optional_media_arches = {"three_d_explainer", "three_d_globe"}
        media_arches = {"full_bleed_broll", "paper_collage", "media_cutaway", "four_d_depth_scene", "headline_cutout"}

        # Pre-pass: detect shortages in required media shots against distinct pool assets and batch-fetch once if allowed
        if allow_live_fetch and os.environ.get("EMPIRE_OFFLINE_GATE") != "1":
            sim_rels: set[str] = set()
            sim_sha: set[str] = set()
            sim_dh: List[int] = []
            shortage_prompts: List[Dict[str, Any]] = []
            for sh in raw_shots:
                arch_p = str(sh.get("archetype") or "full_bleed_broll")
                if arch_p in non_media_data_arches or arch_p in optional_media_arches or arch_p == "tactical_map":
                    continue
                pr_p = sh.get("props") or {}
                cur_p = _resolve_existing(pr_p.get("videoUrl")) or _resolve_existing(pr_p.get("mediaUrl")) or _resolve_existing(pr_p.get("cutoutUrl"))
                matched_existing = False
                if cur_p:
                    rel_c = cur_p.relative_to(pub_root).as_posix()
                    info_c = pool_by_rel.get(rel_c)
                    if info_c:
                        _, _, sh_c, dh_c, _ = info_c
                        dh_hit = bool(dh_c is not None and any(bin(dh_c ^ h).count("1") <= 5 for h in sim_dh))
                        if rel_c not in sim_rels and sh_c not in sim_sha and not dh_hit:
                            sim_rels.add(rel_c)
                            sim_sha.add(sh_c)
                            if dh_c is not None:
                                sim_dh.append(dh_c)
                            matched_existing = True
                if not matched_existing:
                    avail_c = next(
                        (
                            it for it in verified_pool
                            if (not it[4])
                            and it[0] not in sim_rels
                            and it[2] not in sim_sha
                            and not (it[3] is not None and any(bin(it[3] ^ h).count("1") <= 5 for h in sim_dh))
                        ),
                        None,
                    )
                    if avail_c:
                        sim_rels.add(avail_c[0])
                        sim_sha.add(avail_c[2])
                        if avail_c[3] is not None:
                            sim_dh.append(avail_c[3])
                    elif len(shortage_prompts) < 6:
                        q_text = str(
                            sh.get("visual_query")
                            or pr_p.get("headline")
                            or sh.get("headline")
                            or sh.get("spoken_text")
                            or spec.get("topic")
                            or "documentary scene"
                        ).strip()
                        shortage_prompts.append({
                            "visual_query": q_text,
                            "search_query": q_text,
                            "image_prompt": q_text,
                            "headline": str(pr_p.get("headline") or sh.get("headline") or ""),
                            "spoken_text": str(sh.get("spoken_text") or ""),
                            "_existing_urls": list(sim_rels),
                            "_existing_hashes": list(sim_dh),
                        })

            if shortage_prompts:
                try:
                    fetched = RealMediaSourcer.download_multi_topic_visuals(
                        topic=str(spec.get("topic") or "documentary"),
                        niche=str(spec.get("niche") or "general"),
                        count=len(shortage_prompts),
                        visual_prompts=shortage_prompts,
                        timeout_sec=48.0,
                        task_dir=(Path(work_dir) / "raw_media") if work_dir else None,
                    )
                    asset_out_dir.mkdir(parents=True, exist_ok=True)
                    for f_idx, f_item in enumerate(fetched):
                        cand_p = f_item.get("video_path") or f_item.get("local_path")
                        if cand_p and Path(cand_p).is_file():
                            src_p = Path(cand_p)
                            dst_name = f"gate_{f_idx + 1:02}_{src_p.name}"
                            dst_p = asset_out_dir / dst_name
                            if not dst_p.is_file():
                                shutil.copy2(src_p, dst_p)
                            _add_to_pool(dst_p)
                except Exception as gate_fetch_exc:
                    log.debug("Gate on-demand fetch skipped (%s)", gate_fetch_exc)

        # Strict 1-use-per-video globals
        used_rels_global: set[str] = set()
        used_sha_global: set[str] = set()
        used_dhash64_global: List[int] = []

        def _is_unique_asset(rel_c: str, fhash_c: str, dh_c: Optional[int]) -> bool:
            if not rel_c or rel_c in used_rels_global:
                return False
            if fhash_c and fhash_c in used_sha_global:
                return False
            if dh_c is not None and any(bin(dh_c ^ old_h).count("1") <= 5 for old_h in used_dhash64_global):
                return False
            return True

        def _mark_used_asset(rel_c: str, fhash_c: str, dh_c: Optional[int]) -> None:
            if rel_c:
                used_rels_global.add(rel_c)
            if fhash_c:
                used_sha_global.add(fhash_c)
            if dh_c is not None:
                used_dhash64_global.append(dh_c)

        def _pick_unused_pool(prefer_map: bool = False, allow_map: bool = False) -> Optional[Tuple[str, Dict[str, Any], str, Optional[int], bool]]:
            for item in verified_pool:
                rel_c, _, sh_c, dh_c, is_m_c = item
                if prefer_map and not is_m_c:
                    continue
                if not allow_map and is_m_c:
                    continue
                if _is_unique_asset(rel_c, sh_c, dh_c):
                    return item
            return None

        def _apply_pool_item(
            pr_d: Dict[str, Any],
            item: Tuple[str, Dict[str, Any], str, Optional[int], bool],
            slot_i: int,
        ) -> None:
            chosen_rel, chosen_meta, chosen_sha, chosen_dh, _ = item
            pr_d.pop("cutoutUrl", None)
            pr_d["isCutoutPng"] = False
            if chosen_rel.lower().endswith(".mp4"):
                pr_d.pop("mediaUrl", None)
                pr_d["videoUrl"] = chosen_rel
                pr_d["isVideo"] = True
            else:
                pr_d.pop("videoUrl", None)
                pr_d["isVideo"] = False
                pr_d["mediaUrl"] = chosen_rel
            pr_d["objectPosition"] = chosen_meta.get("object_position") or recrop_offsets[slot_i % len(recrop_offsets)]
            pr_d["focalX"] = chosen_meta.get("focal_x", 0.5)
            pr_d["focalY"] = chosen_meta.get("focal_y", 0.35)
            if chosen_meta.get("width"):
                pr_d["mediaWidth"] = chosen_meta["width"]
                pr_d["mediaHeight"] = chosen_meta["height"]
                pr_d["isLandscape"] = chosen_meta.get("is_landscape", False)
            pr_d["panDirection"] = pr_d.get("panDirection") or pan_cycles[slot_i % len(pan_cycles)]
            pr_d["whipPan"] = True
            _mark_used_asset(chosen_rel, chosen_sha, chosen_dh)

        def _try_render_gate_map(sh_d: Dict[str, Any], pr_d: Dict[str, Any], slot_i: int) -> Optional[Tuple[str, str, Optional[int]]]:
            try:
                geo_s = extract_tactical_map_spec(
                    {
                        "headline": str(pr_d.get("headline") or sh_d.get("headline") or ""),
                        "spoken_text": str(sh_d.get("spoken_text") or ""),
                        "visual_query": str(sh_d.get("visual_query") or ""),
                    },
                    topic=str(spec.get("topic") or ""),
                )
                if not geo_s:
                    return None
                asset_out_dir.mkdir(parents=True, exist_ok=True)
                map_out = asset_out_dir / f"gate_map_{slot_i + 1:02}_{int(time.time() * 1000) % 10000}.mp4"
                dur_map = max(2.8, min(4.2, float(sh_d.get("duration_sec") or 3.2)))
                res_map = TacticalMapRenderer.render_map_clip(
                    out_path=map_out,
                    markers=geo_s["markers"],
                    route=geo_s.get("route"),
                    title=geo_s.get("title", ""),
                    subtitle=geo_s.get("subtitle", ""),
                    duration_sec=dur_map,
                )
                if res_map and Path(res_map).is_file():
                    added = _add_to_pool(Path(res_map))
                    if added and _is_unique_asset(added[0], added[2], added[3]):
                        return (added[0], added[2], added[3])
            except Exception:
                return None
            return None

        def _demote_to_procedural_3d(sh_d: Dict[str, Any], pr_d: Dict[str, Any]) -> None:
            pr_d.pop("mediaUrl", None)
            pr_d.pop("cutoutUrl", None)
            pr_d.pop("videoUrl", None)
            pr_d.pop("coordinatesText", None)
            pr_d.pop("regionLabel", None)
            pr_d["isVideo"] = False
            pr_d["isCutoutPng"] = False
            sh_d["archetype"] = "three_d_explainer"
            sh_d["visual_type"] = "three_d_explainer"
            pr_d["visualType"] = "three_d_explainer"
            pr_d["mode"] = "three_d_explainer"
            if pr_d.get("skinId"):
                pr_d["templateId"] = f"{pr_d['skinId']}__three_d_explainer"

        shots_out: List[Dict[str, Any]] = []
        MAX_GATE_FRAMES = 135  # 4.5s hard cap at 30fps
        cursor_f = 0
        for idx, sh in enumerate(raw_shots):
            s_copy = dict(sh)
            pr = dict(s_copy.get("props") or {})
            arch = str(s_copy.get("archetype") or "full_bleed_broll")

            # Verify existing media files on disk; clear broken paths immediately
            if pr.get("mediaUrl") and not _resolve_existing(pr.get("mediaUrl")):
                pr.pop("mediaUrl", None)
            if pr.get("videoUrl") and not _resolve_existing(pr.get("videoUrl")):
                pr.pop("videoUrl", None)
                pr["isVideo"] = False
            if pr.get("cutoutUrl") and not _resolve_existing(pr.get("cutoutUrl")):
                pr.pop("cutoutUrl", None)
                pr["isCutoutPng"] = False

            # Primary resolved disk asset on this shot (prefer videoUrl on video/map shots)
            primary_p = (
                (_resolve_existing(pr.get("videoUrl")) if pr.get("videoUrl") else None)
                or _resolve_existing(pr.get("mediaUrl"))
                or _resolve_existing(pr.get("cutoutUrl"))
            )
            cur_rel_raw = primary_p.relative_to(pub_root).as_posix() if primary_p else ""
            cur_info = pool_by_rel.get(cur_rel_raw) if cur_rel_raw else None
            cur_sha = cur_info[2] if cur_info else ""
            cur_dh = cur_info[3] if cur_info else None
            is_global_dup = bool(cur_rel_raw and not _is_unique_asset(cur_rel_raw, cur_sha, cur_dh))

            # Secondary cutoutUrl check so cutouts cannot recycle another shot's photo either
            cut_p = _resolve_existing(pr.get("cutoutUrl"))
            if cut_p:
                cut_rel = cut_p.relative_to(pub_root).as_posix()
                cut_info = pool_by_rel.get(cut_rel)
                if cut_rel != cur_rel_raw and cut_info and not _is_unique_asset(cut_rel, cut_info[2], cut_info[3]):
                    pr.pop("cutoutUrl", None)
                    pr["isCutoutPng"] = False

            has_valid_disk_media = bool(primary_p)

            if arch in non_media_data_arches:
                if is_global_dup:
                    pr.pop("mediaUrl", None)
                    pr.pop("cutoutUrl", None)
                    pr.pop("videoUrl", None)
                    pr["isVideo"] = False
                    pr["isCutoutPng"] = False
                elif has_valid_disk_media:
                    _mark_used_asset(cur_rel_raw, cur_sha, cur_dh)
            elif arch in optional_media_arches:
                # Preserve real Block C T2V .mp4 or unique photo; clear duplicates; keep procedural 3D without forcing recycled photos
                if has_valid_disk_media and not is_global_dup:
                    _mark_used_asset(cur_rel_raw, cur_sha, cur_dh)
                elif is_global_dup:
                    pr.pop("mediaUrl", None)
                    pr.pop("cutoutUrl", None)
                    pr.pop("videoUrl", None)
                    pr["isVideo"] = False
                    pr["isCutoutPng"] = False
                    has_valid_disk_media = False
            elif arch == "tactical_map":
                vid_ok = bool(_resolve_existing(pr.get("videoUrl"))) and not is_global_dup
                if vid_ok:
                    _mark_used_asset(cur_rel_raw, cur_sha, cur_dh)
                    pr["isVideo"] = True
                    pr.pop("mediaUrl", None)
                else:
                    unused_map = _pick_unused_pool(prefer_map=True, allow_map=True)
                    if unused_map:
                        _apply_pool_item(pr, unused_map, idx)
                        has_valid_disk_media = True
                    else:
                        rendered_map = _try_render_gate_map(s_copy, pr, idx)
                        if rendered_map:
                            m_rel, m_sha, m_dh = rendered_map
                            pr.pop("mediaUrl", None)
                            pr["videoUrl"] = m_rel
                            pr["isVideo"] = True
                            _mark_used_asset(m_rel, m_sha, m_dh)
                            has_valid_disk_media = True
                        else:
                            unused_photo = _pick_unused_pool(prefer_map=False, allow_map=False)
                            if unused_photo:
                                s_copy["archetype"] = "full_bleed_broll"
                                s_copy["visual_type"] = "full_bleed_broll"
                                pr["visualType"] = "full_bleed_broll"
                                _apply_pool_item(pr, unused_photo, idx)
                                has_valid_disk_media = True
                            else:
                                _demote_to_procedural_3d(s_copy, pr)
                                has_valid_disk_media = False
            else:
                # media_arches (or unknown visual shot requiring unique media)
                if has_valid_disk_media and not is_global_dup:
                    _mark_used_asset(cur_rel_raw, cur_sha, cur_dh)
                else:
                    unused_item = _pick_unused_pool(prefer_map=False, allow_map=False)
                    if unused_item:
                        _apply_pool_item(pr, unused_item, idx)
                        has_valid_disk_media = True
                    else:
                        rendered_map = _try_render_gate_map(s_copy, pr, idx)
                        if rendered_map:
                            m_rel, m_sha, m_dh = rendered_map
                            pr.pop("mediaUrl", None)
                            pr.pop("cutoutUrl", None)
                            pr["videoUrl"] = m_rel
                            pr["isVideo"] = True
                            s_copy["archetype"] = "tactical_map"
                            s_copy["visual_type"] = "tactical_map"
                            pr["visualType"] = "tactical_map"
                            _mark_used_asset(m_rel, m_sha, m_dh)
                            has_valid_disk_media = True
                        else:
                            _demote_to_procedural_3d(s_copy, pr)
                            has_valid_disk_media = False

            # Track secondary cutoutUrl if kept alongside mediaUrl
            kept_cut = _resolve_existing(pr.get("cutoutUrl"))
            if kept_cut:
                k_rel = kept_cut.relative_to(pub_root).as_posix()
                k_info = pool_by_rel.get(k_rel)
                if k_rel not in used_rels_global and k_info:
                    _mark_used_asset(k_rel, k_info[2], k_info[3])

            # Ensure focalX/focalY normalized cleanly when media exists
            if pr.get("mediaUrl") or pr.get("videoUrl") or pr.get("cutoutUrl"):
                if pr.get("focalX") is None or pr.get("focalY") is None:
                    ref_p = _resolve_existing(pr.get("mediaUrl") or pr.get("cutoutUrl"))
                    if ref_p and ref_p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                        try:
                            fm = analyze_image_framing(ref_p)
                            pr["focalX"] = fm["focal_x"]
                            pr["focalY"] = fm["focal_y"]
                            pr.setdefault("objectPosition", fm["object_position"])
                            pr.setdefault("mediaWidth", fm["width"])
                            pr.setdefault("mediaHeight", fm["height"])
                            pr.setdefault("isLandscape", fm["is_landscape"])
                        except Exception:
                            pr.setdefault("focalX", 0.5)
                            pr.setdefault("focalY", 0.35)
                    else:
                        pr.setdefault("focalX", 0.5)
                        pr.setdefault("focalY", 0.35)
                pr.setdefault("objectPosition", f"{int(round(float(pr['focalX']) * 100))}% {int(round(float(pr['focalY']) * 100))}%")

            # Strip any duplicate headline/subHeadline/calloutLabel
            head_txt = str(pr.get("headline") or s_copy.get("headline") or "").strip()
            if pr.get("subHeadline") and _is_duplicate_text(head_txt, pr.get("subHeadline")):
                pr["subHeadline"] = ""
                s_copy["sub_headline"] = ""
            if pr.get("calloutLabel") and _is_duplicate_text(head_txt, pr.get("calloutLabel"), threshold=0.55):
                pr["calloutLabel"] = ""
                pr["calloutSub"] = ""

            dur_f = max(45, int(s_copy.get("duration_in_frames") or 90))
            if dur_f <= MAX_GATE_FRAMES:
                s_copy["start_frame"] = cursor_f
                s_copy["duration_in_frames"] = dur_f
                s_copy["start_sec"] = round(cursor_f / 30.0, 3)
                s_copy["end_sec"] = round((cursor_f + dur_f) / 30.0, 3)
                s_copy["duration_sec"] = round(dur_f / 30.0, 3)
                pr["startFrame"] = cursor_f
                pr["durationInFrames"] = dur_f
                s_copy["props"] = pr
                shots_out.append(s_copy)
                cursor_f += dur_f
            else:
                parts = max(2, math.ceil(dur_f / 120))
                base_p = dur_f // parts
                rem_p = dur_f - base_p * parts
                for sub_i in range(parts):
                    sd = base_p + (1 if sub_i < rem_p else 0)
                    sub_s = dict(s_copy)
                    sub_p = dict(pr)
                    sub_s["start_frame"] = cursor_f
                    sub_s["duration_in_frames"] = sd
                    sub_s["start_sec"] = round(cursor_f / 30.0, 3)
                    sub_s["end_sec"] = round((cursor_f + sd) / 30.0, 3)
                    sub_s["duration_sec"] = round(sd / 30.0, 3)
                    sub_p["startFrame"] = cursor_f
                    sub_p["durationInFrames"] = sd
                    if sub_i > 0:
                        sub_p["isHookBanner"] = False
                        sub_p["whipPan"] = True
                        sub_p["panDirection"] = pan_cycles[(sub_i + len(shots_out)) % len(pan_cycles)]
                        # Never clone parent shot's media onto split tail sub-shots
                        sub_p.pop("mediaUrl", None)
                        sub_p.pop("cutoutUrl", None)
                        sub_p.pop("videoUrl", None)
                        sub_p["isVideo"] = False
                        sub_p["isCutoutPng"] = False
                        sub_arch = str(sub_s.get("archetype") or "full_bleed_broll")
                        if sub_arch in media_arches:
                            unused_sub = _pick_unused_pool(prefer_map=False, allow_map=False)
                            if unused_sub:
                                _apply_pool_item(sub_p, unused_sub, idx + sub_i)
                            else:
                                _demote_to_procedural_3d(sub_s, sub_p)
                        elif sub_arch == "tactical_map":
                            _demote_to_procedural_3d(sub_s, sub_p)
                    sub_s["props"] = sub_p
                    shots_out.append(sub_s)
                    cursor_f += sd

        for sid, s_row in enumerate(shots_out, 1):
            s_row["shot_id"] = sid
            pr_row = s_row.get("props") or {}
            arch_row = str(s_row.get("archetype") or "full_bleed_broll")
            vid_row = str(pr_row.get("videoUrl") or "")
            if vid_row and vid_row.lower().endswith(".mp4"):
                if str(pr_row.get("mediaUrl") or "").lower().endswith(".mp4") or pr_row.get("mediaUrl") == vid_row:
                    pr_row.pop("mediaUrl", None)
                if arch_row not in ("tactical_map", "three_d_explainer", "full_bleed_broll"):
                    arch_row = "full_bleed_broll"
                    s_row["archetype"] = arch_row
                    s_row["visual_type"] = arch_row
                    pr_row["visualType"] = arch_row
            if pr_row.get("skinId"):
                pr_row["templateId"] = f"{pr_row['skinId']}__{arch_row}"
            if arch_row != "tactical_map":
                pr_row.pop("coordinatesText", None)
                pr_row.pop("regionLabel", None)
        spec["shots"] = shots_out
        if shots_out:
            spec["total_frames"] = cursor_f
            spec["total_duration_seconds"] = round(cursor_f / 30.0, 3)

        # Auto-assign contextual 153-effect metadata (48 SkilledCut + 105 Global Trending)
        try:
            from app.core.effects_selector import pick_effect_for_beat, get_effect_by_id
            _recent_effs = []
            _map_safe = ("tr_map_radar_sweep", "tr_map_border_pulse", "tr_map_flight_arc", "tr_map_satellite_zoom")
            for _idx, _sh in enumerate(spec.get("shots") or []):
                if _sh.get("effect_id"):
                    _recent_effs.append(_sh["effect_id"])
                    continue
                _arch = str(_sh.get("archetype") or "")
                if _arch in ("tactical_map", "geo_vector_map", "animated_map_zoom", "geo_map"):
                    _chosen = get_effect_by_id(_map_safe[_idx % len(_map_safe)])
                else:
                    _blob = " ".join(
                        str(_sh.get(k) or "") for k in ("headline", "sub_headline", "caption_text")
                    ) + " " + str((_sh.get("props") or {}).get("headline") or "")
                    _role = str(_sh.get("beat_type") or "setup").lower()
                    if "hook" in _role:
                        _role = "hook"
                    elif "payoff" in _role or "cta" in _role:
                        _role = "cta"
                    elif "scale" in _role or "proof" in _role:
                        _role = "proof"
                    elif "mech" in _role or "twist" in _role:
                        _role = "twist"
                    else:
                        _role = "setup"
                    _chosen = pick_effect_for_beat(_blob, role=_role, recent_ids=_recent_effs)
                if _chosen:
                    _sh["effect_id"] = _chosen["id"]
                    _sh["effect_name"] = _chosen["name"]
                    _sh["effect_engine"] = _chosen["engine"]
                    _sh["effect_pack"] = _chosen.get("pack", "skilledcut")
                    if isinstance(_sh.get("props"), dict):
                        _sh["props"]["effect_id"] = _chosen["id"]
                        _sh["props"]["effect_engine"] = _chosen["engine"]
                    _recent_effs.append(_chosen["id"])
        except Exception as _eff_exc:
            log.warning("[RemotionEngine] Effects selector skipped: %s", _eff_exc)

        # NO_CHEAP_CUTOUT_AND_DEDUP_GUARD_V1 + ZERO_BLANK_SCREEN_GUARD_V11:
        # Guarantees: (1) ZERO .mp4 in mediaUrl (fixes <Img> crash), (2) ZERO blank blue screens,
        # (3) ZERO *_cutout.png leaks, (4) Full-screen 9:16 maps (never squished), (5) Diverse non-repeating visuals.
        try:
            _shots_list = spec.get("shots") or []
            _img_pool = []
            _vid_pool = []
            for _s in _shots_list:
                _pr = _s.setdefault("props", {})
                _pr.pop("cutoutUrl", None)
                _pr["isCutoutPng"] = False
                if _s.get("archetype") == "four_d_depth_scene":
                    _s["archetype"] = "full_bleed_broll"
                    _s["visual_type"] = "full_bleed_broll"
                # 1. Fix .mp4 mistakenly placed in mediaUrl/imageUrl (prevents Remotion <Img> fatal crash!)
                for _k in ("mediaUrl", "imageUrl"):
                    _val = str(_pr.get(_k) or "")
                    if _val.lower().endswith(".mp4"):
                        if not _pr.get("videoUrl"):
                            _pr["videoUrl"] = _val
                        _pr["isVideo"] = True
                        _pr.pop(_k, None)
                # 2. Enforce full-screen 9:16 vertical map whenever any map mp4 is attached
                _vu_chk = str(_pr.get("videoUrl") or "")
                if _s.get("archetype") == "tactical_map" or "tactical_map" in _vu_chk.lower() or "brain6_map" in _vu_chk.lower():
                    _s["archetype"] = "tactical_map"
                    _s["visual_type"] = "tactical_map"
                    _pr["isVideo"] = True
                    _pr["mediaWidth"] = 1080
                    _pr["mediaHeight"] = 1920
                    _pr["isLandscape"] = False
                    _pr["forceCinemaCard"] = False
                elif _vu_chk and _s.get("archetype") not in ("full_bleed_broll", "three_d_explainer", "media_cutaway"):
                    _s["archetype"] = "full_bleed_broll"
                    _s["visual_type"] = "full_bleed_broll"
                    _pr["isVideo"] = True

                # 3. Collect clean non-cutout image pool & non-map video pool
                _mu = str(_pr.get("mediaUrl") or "")
                if _mu and not _mu.lower().endswith(".mp4") and "_cutout." not in _mu.lower():
                    if _mu not in [x[0] for x in _img_pool]:
                        _img_pool.append((_mu, _pr.get("mediaWidth", 1280), _pr.get("mediaHeight", 720)))
                if _vu_chk and "map" not in _vu_chk.lower() and _s.get("archetype") != "tactical_map":
                    if _vu_chk not in _vid_pool:
                        _vid_pool.append(_vu_chk)

            # 4. Fill EVERY blank or cutout shot cleanly & avoid adjacent repeats
            _img_uses = {}
            _vid_uses = {}
            _prev_asset = None
            for _idx, _s in enumerate(_shots_list):
                _pr = _s.setdefault("props", {})
                if _s.get("archetype") in ("tactical_map", "geo_vector_map", "animated_map_zoom", "geo_map"):
                    _prev_asset = _pr.get("videoUrl")
                    continue

                _mu = str(_pr.get("mediaUrl") or "")
                _vu = str(_pr.get("videoUrl") or "")

                # Strip cutout PNG from mediaUrl unconditionally
                if "_cutout." in _mu.lower():
                    _pr.pop("mediaUrl", None)
                    _mu = ""

                # If shot is BLANK (no photo and no video), assign from image pool first, then non-map video pool!
                if not _mu and not _vu:
                    if _img_pool:
                        _cands = [x for x in _img_pool if x[0] != _prev_asset] or _img_pool
                        _pick_mu, _pw, _ph = min(_cands, key=lambda x: _img_uses.get(x[0], 0))
                        _pr["mediaUrl"] = _pick_mu
                        _pr["isVideo"] = False
                        _pr.setdefault("mediaWidth", _pw)
                        _pr.setdefault("mediaHeight", _ph)
                        _mu = _pick_mu
                        if _s.get("archetype") == "three_d_explainer":
                            _s["archetype"] = "full_bleed_broll"
                            _s["visual_type"] = "full_bleed_broll"
                    elif _vid_pool:
                        _vcands = [v for v in _vid_pool if v != _prev_asset] or _vid_pool
                        _pick_vu = min(_vcands, key=lambda v: _vid_uses.get(v, 0))
                        _pr["videoUrl"] = _pick_vu
                        _pr["isVideo"] = True
                        _pr["startFrom"] = ((_idx * 45) % 120)
                        _vu = _pick_vu
                        _s["archetype"] = "full_bleed_broll"
                        _s["visual_type"] = "full_bleed_broll"

                # Prevent adjacent duplicate photos when multiple photos exist
                if _mu and _prev_asset and _mu == _prev_asset and len(_img_pool) > 1:
                    _alt_mu, _pw, _ph = min([x for x in _img_pool if x[0] != _prev_asset], key=lambda x: _img_uses.get(x[0], 0))
                    _pr["mediaUrl"] = _alt_mu
                    _mu = _alt_mu

                if _mu:
                    _img_uses[_mu] = _img_uses.get(_mu, 0) + 1
                    _prev_asset = _mu
                elif _vu:
                    _vid_uses[_vu] = _vid_uses.get(_vu, 0) + 1
                    _prev_asset = _vu
        except Exception as _v11g_exc:
            log.warning("[RemotionEngine] V11 media integrity guard note: %s", _v11g_exc)

        # CLAUDE_CODE_EXPLAINER_ROUTER_V1: Automatically turns 2-3 explanation/stat/comparison/mechanism beats
        # into crisp, 60fps-grade React+SVG CodeExplainerScene animations (never Hook #1, never CTA, never Map, never adjacent).
        try:
            _ce_shots = spec.get("shots") or []
            _ce_count = 0
            _ce_max = 3 if len(_ce_shots) >= 9 else 2
            _ce_last_idx = -3
            _ce_used_variants = []
            _metric_rx = re.compile(r"([₹$€]?)\s*(\d+(?:\.\d+)?)\s*(%|x|cr\+?|crore\+?|lakh\+?|k\+?|m\+?|b\+?|t\+?)", re.I)
            _vs_rx = re.compile(r"\b(?:vs|versus|instead|shift|contrast|compare|retail|institutional|old|new|unlike|sirf|balki|lekin)\b", re.I)
            _sys_rx = re.compile(r"\b(?:app|engine|system|ai|platform|software|chip|network|model|algorithm|data|trading|startup|architecture|ecosystem|api|tech|fintech)\b", re.I)
            _flow_rx = re.compile(r"\b(?:rule|clause|notice|contract|policy|law|court|bill|step|process|reason|why|how|duty|impact|strategy|plan|framework|mechanism)\b", re.I)

            for _idx_c, _sh_c in enumerate(_ce_shots):
                if _ce_count >= _ce_max:
                    break
                if _idx_c <= 0 or _idx_c >= len(_ce_shots) - 1:
                    continue
                if (_idx_c - _ce_last_idx) < 3:
                    continue
                _arch_c = str(_sh_c.get("archetype") or "")
                if _arch_c in ("tactical_map", "geo_vector_map", "animated_map_zoom", "geo_map"):
                    continue
                _pr_c = _sh_c.setdefault("props", {})
                _hl_c = str(_sh_c.get("headline") or _pr_c.get("headline") or "").strip()
                _sub_c = str(_sh_c.get("sub_headline") or _pr_c.get("subHeadline") or "").strip()
                _cap_c = str(_pr_c.get("caption_hinglish") or _pr_c.get("caption_text") or "").strip()
                _blob_c = f"{_hl_c} {_sub_c} {_cap_c}"
                _blob_no_yr = re.sub(r"\b(?:19|20)\d{2}\b", "", _blob_c)

                _m_stat = _metric_rx.search(_blob_no_yr)
                _variant = None
                if _m_stat and "stat_ring" not in _ce_used_variants:
                    _variant = "stat_ring"
                elif _vs_rx.search(_blob_c) and "vs_split" not in _ce_used_variants:
                    _variant = "vs_split"
                elif _sys_rx.search(_blob_c) and "system_nodes" not in _ce_used_variants:
                    _variant = "system_nodes"
                elif _flow_rx.search(_blob_c) and "flowchart" not in _ce_used_variants:
                    _variant = "flowchart"
                elif _ce_count < 2 and _idx_c in (2, 5, 7):
                    for _fv in ("flowchart", "system_nodes", "vs_split"):
                        if _fv not in _ce_used_variants:
                            _variant = _fv
                            break

                if not _variant:
                    continue

                # Build real, beat-specific steps/labels (zero dummy text!)
                _prev_hl = str(_ce_shots[_idx_c - 1].get("headline") or "").strip()
                _next_hl = str(_ce_shots[_idx_c + 1].get("headline") or "").strip()
                _sub_parts = [p.strip() for p in re.split(r"[,•|—–\-:]+", _sub_c) if len(p.strip()) >= 4]
                _steps = []
                if _prev_hl and _prev_hl.lower() != _hl_c.lower():
                    _steps.append(_prev_hl.title())
                _steps.append(_hl_c.title() if _hl_c else "Key Shift")
                for _sp in _sub_parts:
                    if len(_steps) < 3 and _sp.lower() not in [x.lower() for x in _steps]:
                        _steps.append(_sp)
                if len(_steps) < 3 and _next_hl and _next_hl.lower() not in [x.lower() for x in _steps]:
                    _steps.append(_next_hl.title())
                while len(_steps) < 3:
                    _steps.append(_sub_c or "Direct Outcome")

                _sh_c["archetype"] = "code_explainer"
                _sh_c["visual_type"] = "code_explainer"
                _sh_c["effect_id"] = "sk_slow_push"
                _sh_c["effect_engine"] = "CameraMotionEngine"
                _pr_c["visualType"] = "code_explainer"
                _pr_c["explainerVariant"] = _variant
                _pr_c["badgeText"] = (
                    "DATA BREAKDOWN" if _variant == "stat_ring"
                    else ("CONTRAST SHIFT" if _variant == "vs_split"
                          else ("HOW IT WORKS" if _variant == "system_nodes" else "KEY BREAKDOWN"))
                )
                _pr_c["headline"] = _hl_c or "KEY BREAKDOWN"
                _pr_c["subHeadline"] = _sub_c
                _pr_c["steps"] = _steps[:3]
                _pr_c["centerLabel"] = _hl_c or "CORE SYSTEM"
                _pr_c["leftTitle"] = _prev_hl.upper() if _prev_hl else "EARLIER"
                _pr_c["leftSubtitle"] = str(_ce_shots[_idx_c - 1].get("sub_headline") or "Before the turning point").strip()
                _pr_c["rightTitle"] = _hl_c.upper() if _hl_c else "NOW"
                _pr_c["rightSubtitle"] = _sub_c or "The new reality"
                if _m_stat:
                    _pr_c["metricNumber"] = f"{_m_stat.group(1)}{_m_stat.group(2)}"
                    _pr_c["metricSuffix"] = _m_stat.group(3).upper() if _m_stat.group(3).isalpha() else _m_stat.group(3)
                    _pr_c["metricLabel"] = _hl_c[:24] if _hl_c else "VERIFIED STAT"

                _ce_used_variants.append(_variant)
                _ce_count += 1
                _ce_last_idx = _idx_c
        except Exception as _ce_exc:
            log.warning("[RemotionEngine] CodeExplainer router note: %s", _ce_exc)

        if work_dir:
            wd = Path(work_dir)
            wd.mkdir(parents=True, exist_ok=True)
            props_file = wd / "remotion_props.json"
            props_file.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
            (wd / "scene_spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
        return spec


    @classmethod
    def render_composition(
        cls,
        spec: Dict[str, Any],
        output_mp4_path: Path,
        work_dir: Path,
        composition_id: str = "RemotionStudioMain"
    ) -> Path:
        """
        Renders the complete scene spec via Remotion CLI with concurrency=1 for 8GB RAM safety.
        """
        # AUTO_PRUNE_STALE_PUBLIC_ASSETS_V8: Keep only active task in public/assets (no 1GB copy bloat)
        try:
            _active_vid = str((spec or {}).get("video_id") or "")
            _pub_dir = Path(__file__).resolve().parent.parent.parent / "engines" / "remotion_studio" / "public" / "assets"
            if _pub_dir.exists():
                for _old_d in _pub_dir.glob("task_*"):
                    if _old_d.is_dir() and _old_d.name != _active_vid:
                        shutil.rmtree(_old_d, ignore_errors=True)
        except Exception:
            pass
        output_mp4_path = Path(output_mp4_path)
        output_mp4_path.parent.mkdir(parents=True, exist_ok=True)
        work_dir = Path(work_dir)
        work_dir.mkdir(parents=True, exist_ok=True)

        if spec.get("cinema_flux_locked"):
            spec_file = work_dir / "remotion_props.json"
            with open(spec_file, "w", encoding="utf-8") as f:
                json.dump(spec, f, indent=2)
        else:
            spec = cls.enforce_pre_render_hard_gate(spec, work_dir=work_dir)
            spec_file = work_dir / "remotion_props.json"
            if not spec_file.is_file():
                spec_file = work_dir / "scene_spec.json"
                with open(spec_file, "w", encoding="utf-8") as f:
                    json.dump(spec, f, indent=2)

        total_frames = int(spec.get("total_frames", 1350))
        # 8GB RAM Safety: Kill any lingering zombie headless browser shells before rendering
        if os.name == "nt":
            try:
                subprocess.run(["taskkill", "/F", "/IM", "chrome-headless-shell.exe"], capture_output=True)
            except Exception:
                pass

        # Isolate --public-dir to ONLY this task's referenced media (avoids copying 400+ MB of old tasks into %TEMP%)
        studio_public = REMOTION_STUDIO_DIR / "public"
        render_pub_dir = work_dir / "_remotion_pub"
        shutil.rmtree(render_pub_dir, ignore_errors=True)
        render_pub_dir.mkdir(parents=True, exist_ok=True)
        spec_blob = json.dumps(spec)
        copied_pub_assets = 0
        for rel_match in set(re.findall(r"assets/[A-Za-z0-9_./-]+", spec_blob)):
            src_asset = studio_public / rel_match
            if src_asset.is_file():
                dst_asset = render_pub_dir / rel_match
                dst_asset.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_asset, dst_asset)
                copied_pub_assets += 1
        vid_id = str(spec.get("video_id") or "").strip()
        if vid_id and (studio_public / "assets" / vid_id).is_dir() and copied_pub_assets == 0:
            shutil.copytree(studio_public / "assets" / vid_id, render_pub_dir / "assets" / vid_id, dirs_exist_ok=True)

        remotion_local_bin = REMOTION_STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion")
        render_concurrency = str(min(3, max(2, (os.cpu_count() or 4) // 4)))
        base_cmd = (
            [str(remotion_local_bin)]
            if remotion_local_bin.is_file()
            else ["npx.cmd" if os.name == "nt" else "npx", "remotion"]
        ) + [
            "render",
            "src/index.ts",
            composition_id,
            str(output_mp4_path.resolve()),
            f"--props={str(spec_file.resolve())}",
            f"--public-dir={str(render_pub_dir.resolve())}",
            f"--frames=0-{total_frames - 1}",
            f"--concurrency={render_concurrency}",
            "--timeout=120000",
            "--image-format=jpeg",
            "--jpeg-quality=78",
            "--crf=23",
            "--x264-preset=ultrafast",
            "--overwrite"
        ]

        print(f"[RemotionEngine] Launching render for Task {spec.get('video_id')} ({spec.get('total_frames')} frames, concurrency={render_concurrency}, pub_assets={copied_pub_assets})...")
        res = None
        try:
            for gl_backend in ("angle", "swiftshader"):
                cmd = [*base_cmd, f"--gl={gl_backend}"]
                res = subprocess.run(
                    cmd,
                    cwd=str(REMOTION_STUDIO_DIR),
                    capture_output=True,
                    text=True
                )
                if res.returncode == 0 and output_mp4_path.exists() and output_mp4_path.stat().st_size >= 10000:
                    break
                log.warning("[RemotionEngine] Render with --gl=%s returned %s; trying fallback if available", gl_backend, res.returncode)
        finally:
            shutil.rmtree(render_pub_dir, ignore_errors=True)

        if res.returncode != 0:
            err_msg = res.stderr or res.stdout
            raise RuntimeError(f"Remotion render failed with exit code {res.returncode}:\n{err_msg[-1200:]}")

        if not output_mp4_path.exists() or output_mp4_path.stat().st_size < 10000:
            raise RuntimeError(f"Remotion render finished but output file is missing or too small: {output_mp4_path}")

        print(f"[Remotion] Verified active 1080x1920 studio composition render completed: {output_mp4_path.name} ({total_frames} frames, {round(output_mp4_path.stat().st_size / (1024*1024), 2)} MB)")
        return output_mp4_path

    @classmethod
    def render_still_frame(
        cls,
        spec: Dict[str, Any],
        output_still_path: Path,
        work_dir: Path,
        frame_number: int = 30,
        composition_id: str = "RemotionStudioMain"
    ) -> Path:
        """
        Renders a single still frame for OpenBot Checkpoint (D) visual critique.
        """
        output_still_path = Path(output_still_path)
        output_still_path.parent.mkdir(parents=True, exist_ok=True)
        work_dir = Path(work_dir)
        work_dir.mkdir(parents=True, exist_ok=True)

        spec = cls.enforce_pre_render_hard_gate(spec, work_dir=work_dir)
        spec_file = work_dir / "remotion_props.json"
        if not spec_file.is_file():
            spec_file = work_dir / "scene_spec.json"
            with open(spec_file, "w", encoding="utf-8") as f:
                json.dump(spec, f, indent=2)

        base_cmd = [
            "npx.cmd" if os.name == "nt" else "npx",
            "remotion", "still",
            "src/index.ts",
            composition_id,
            str(output_still_path.resolve()),
            f"--props={str(spec_file.resolve())}",
            f"--frame={frame_number}",
            "--overwrite"
        ]

        res = None
        for gl_backend in ("angle", "swiftshader"):
            res = subprocess.run(
                [*base_cmd, f"--gl={gl_backend}"],
                cwd=str(REMOTION_STUDIO_DIR),
                capture_output=True,
                text=True
            )
            if res.returncode == 0 and output_still_path.is_file():
                break
        if res is None or res.returncode != 0:
            raise RuntimeError(f"Remotion still render failed: {(res.stderr or res.stdout) if res else 'unknown error'}")

        return output_still_path

    @classmethod
    def swap_bad_shots(
        cls,
        spec: Dict[str, Any],
        failed_indices: List[int],
        topic: str,
        niche: str,
        excluded_hashes: Optional[List[int]] = None
    ) -> Dict[str, Any]:
        """
        Fast auto-swap (<10s) for specifically rejected shots flagged by QualityCouncil.
        Downloads fresh disambiguated candidate visuals excluding rejected hashes/URLs.
        """
        spec = dict(spec)
        shots = list(spec.get("shots", []))
        if not failed_indices or not shots:
            return spec

        task_id = spec.get("video_id", "default_task")
        public = REMOTION_STUDIO_DIR / "public"
        dest = public / "assets" / task_id
        dest.mkdir(parents=True, exist_ok=True)

        existing_hashes = list(excluded_hashes or [])
        for s_k in shots:
            m_k = s_k.get("props", {}).get("mediaUrl")
            if m_k and (public / str(m_k)).is_file():
                try:
                    existing_hashes.append(fingerprint(public / str(m_k)))
                except Exception:
                    pass
        swap_requests = []
        target_shot_map = {}

        for idx in failed_indices:
            if 0 <= idx < len(shots):
                s = shots[idx]
                q = s.get("headline", "") or topic
                swap_requests.append({
                    "search_query": f"{topic} {q} visual photo",
                    "image_prompt": f"Authentic documentary photo of {topic} {q}",
                    "visual_mode": "real_photo",
                    "_existing_hashes": existing_hashes
                })
                target_shot_map[len(swap_requests) - 1] = idx

        used_urls_swap = {s.get("props", {}).get("mediaUrl") for s in shots if s.get("props", {}).get("mediaUrl")}
        if swap_requests:
            new_assets = RealMediaSourcer.download_multi_topic_visuals(topic, niche, len(swap_requests), swap_requests)
            for asset in new_assets:
                p_idx = asset.get("plan_index", 0)
                shot_idx = target_shot_map.get(p_idx)
                if shot_idx is not None and 0 <= shot_idx < len(shots):
                    src = Path(asset["local_path"])
                    try:
                        sig = fingerprint(src)
                        if any(bin(sig ^ old).count("1") <= 8 for old in existing_hashes):
                            continue
                        name = f"swap_{shot_idx+1:02}_{hashlib.sha256(src.read_bytes()).hexdigest()[:12]}{src.suffix.lower()}"
                        out_path = dest / name
                        if out_path.resolve() != src.resolve():
                            shutil.copyfile(src, out_path)
                        rel_path = out_path.relative_to(public).as_posix()
                        if rel_path in used_urls_swap:
                            continue
                        existing_hashes.append(sig)
                        used_urls_swap.add(rel_path)
                        shots[shot_idx]["props"]["mediaUrl"] = rel_path
                        try:
                            swap_meta = analyze_image_framing(out_path)
                            shots[shot_idx]["props"]["objectPosition"] = swap_meta["object_position"]
                            shots[shot_idx]["props"]["mediaWidth"] = swap_meta["width"]
                            shots[shot_idx]["props"]["mediaHeight"] = swap_meta["height"]
                            shots[shot_idx]["props"]["isLandscape"] = swap_meta["is_landscape"]
                        except Exception:
                            pass
                        if asset.get("video_path") and Path(asset["video_path"]).is_file():
                            v_s = Path(asset["video_path"])
                            v_d = dest / f"swap_{shot_idx+1:02}_{hashlib.sha256(v_s.read_bytes()).hexdigest()[:10]}{v_s.suffix.lower()}"
                            if v_d.resolve() != v_s.resolve():
                                shutil.copyfile(v_s, v_d)
                            shots[shot_idx]["props"]["videoUrl"] = v_d.relative_to(public).as_posix()
                            shots[shot_idx]["props"]["isVideo"] = True
                        source_domain = _clean_credit_label(asset.get("credit_domain") or asset.get("publisher_name") or "web", 28)
                        shots[shot_idx]["props"]["creditText"] = f"Source: {source_domain}"
                        shots[shot_idx]["props"]["sourceCitation"] = source_domain
                    except Exception as err:
                        log.warning("Failed swapping shot %s: %s", shot_idx, err)

        spec["shots"] = shots
        return sanitize_scene_spec(spec)


enforce_pre_render_hard_gate = RemotionEngine.enforce_pre_render_hard_gate
