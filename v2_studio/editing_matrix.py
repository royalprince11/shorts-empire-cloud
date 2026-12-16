"""
V10.0 Topic-Adaptive HD Template & Audio DNA Matrix:
Matches every Short's visual architecture, HD color palette, caption engine, motion pack,
and studio BGM/SFX profile directly to the topic's actual content & emotional mood,
while persisting history so consecutive videos NEVER look repetitive.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

import httpx

ROOT = Path(__file__).resolve().parents[1]
HISTORY_PATH = ROOT / "brain_data" / "edit_history.json"
IST = timezone(timedelta(hours=5, minutes=30))

ARCHITECTURES = [
    "vox_editorial",
    "apple_bento",
    "newsroom_split",
    "noir_dossier",
    "fullbleed_kinetic",
    "modern_creator",
]

CAPTION_ENGINES = [
    "clean_stroke",
    "karaoke_bar",
    "floating_pill",
    "editorial_ribbon",
]

MOTION_PACKS = [
    "editorial_snap",
    "documentary_drift",
    "cyber_pulse",
    "brutalist_cut",
]

HEADER_STYLES = [
    "minimal_bar",
    "newsroom_ticker",
    "dossier_tab",
    "none_clean",
]

PALETTES = [
    "gold_obsidian",
    "vox_crimson",
    "cyan_indigo",
    "saffron_emerald",
    "lime_cobalt",
    "amber_ruby",
    "warm_terracotta",
    "violet_cyber",
    "emerald_vault",
    "parchment_bronze",
]

# Content-Driven Mood Profiles (Overrides generic niche templates!)
TOPIC_MOOD_PROFILES: Dict[str, Dict[str, Any]] = {
    "emotional_story": {
        "architectures": ["vox_editorial", "modern_creator"],
        "palettes": ["warm_terracotta", "parchment_bronze", "amber_ruby", "vox_crimson"],
        "motion_packs": ["documentary_drift", "editorial_snap"],
        "caption_engines": ["editorial_ribbon", "floating_pill", "clean_stroke"],
        "header_styles": ["minimal_bar", "none_clean"],
        "bgm_track": "epic_editorial",
        "sfx_intensity": 0.72,
    },
    "tech_futuristic": {
        "architectures": ["apple_bento", "modern_creator", "fullbleed_kinetic"],
        "palettes": ["cyan_indigo", "violet_cyber", "lime_cobalt", "gold_obsidian"],
        "motion_packs": ["cyber_pulse", "editorial_snap"],
        "caption_engines": ["floating_pill", "karaoke_bar", "clean_stroke"],
        "header_styles": ["minimal_bar", "none_clean"],
        "bgm_track": "tech_futuristic",
        "sfx_intensity": 0.92,
    },
    "investigative_mystery": {
        "architectures": ["noir_dossier", "fullbleed_kinetic"],
        "palettes": ["amber_ruby", "gold_obsidian", "violet_cyber", "vox_crimson"],
        "motion_packs": ["documentary_drift", "cyber_pulse"],
        "caption_engines": ["clean_stroke", "editorial_ribbon", "karaoke_bar"],
        "header_styles": ["dossier_tab", "minimal_bar"],
        "bgm_track": "investigative_tension",
        "sfx_intensity": 0.95,
    },
    "sports_arena": {
        "architectures": ["fullbleed_kinetic", "modern_creator"],
        "palettes": ["lime_cobalt", "saffron_emerald", "cyan_indigo", "gold_obsidian"],
        "motion_packs": ["brutalist_cut", "editorial_snap"],
        "caption_engines": ["karaoke_bar", "clean_stroke", "floating_pill"],
        "header_styles": ["none_clean", "newsroom_ticker"],
        "bgm_track": "sports_hype",
        "sfx_intensity": 1.0,
    },
    "breaking_geopolitics": {
        "architectures": ["newsroom_split", "noir_dossier", "fullbleed_kinetic"],
        "palettes": ["vox_crimson", "saffron_emerald", "amber_ruby", "gold_obsidian"],
        "motion_packs": ["editorial_snap", "brutalist_cut"],
        "caption_engines": ["karaoke_bar", "clean_stroke", "editorial_ribbon"],
        "header_styles": ["newsroom_ticker", "dossier_tab"],
        "bgm_track": "investigative_tension",
        "sfx_intensity": 0.95,
    },
    "finance_wealth": {
        "architectures": ["modern_creator", "apple_bento", "vox_editorial"],
        "palettes": ["emerald_vault", "gold_obsidian", "saffron_emerald", "cyan_indigo"],
        "motion_packs": ["editorial_snap", "cyber_pulse"],
        "caption_engines": ["floating_pill", "karaoke_bar", "editorial_ribbon"],
        "header_styles": ["minimal_bar", "newsroom_ticker"],
        "bgm_track": "epic_editorial",
        "sfx_intensity": 0.88,
    },
    "history_heritage": {
        "architectures": ["vox_editorial", "noir_dossier"],
        "palettes": ["parchment_bronze", "amber_ruby", "warm_terracotta", "gold_obsidian"],
        "motion_packs": ["documentary_drift", "editorial_snap"],
        "caption_engines": ["editorial_ribbon", "clean_stroke"],
        "header_styles": ["dossier_tab", "minimal_bar"],
        "bgm_track": "epic_editorial",
        "sfx_intensity": 0.82,
    },
}

NICHE_DEFAULT_MOOD: Dict[str, str] = {
    "breaking_news": "breaking_geopolitics",
    "finance_business": "finance_wealth",
    "tech_ai": "tech_futuristic",
    "india_geopolitics": "breaking_geopolitics",
    "science_mystery": "investigative_mystery",
    "history_untold": "history_heritage",
    "cricket_sports": "sports_arena",
}

STYLE_OVERRIDE_ARCH: Dict[str, str] = {
    "tech_glass": "apple_bento",
    "mystery_dark": "noir_dossier",
    "viral_fast": "fullbleed_kinetic",
    "finance_pro": "modern_creator",
    "aevy_doc": "vox_editorial",
}


def detect_topic_mood(topic: str, niche: str = "") -> str:
    """Analyze the actual topic wording to assign the most authentic HD template & audio mood."""
    t = str(topic or "").lower()
    if re.search(r"\b(love|relationship|psycholog|heartbreak|dating|chasing|lonely|mental health|habit|mindset|toxic|attachment|happiness|life lesson|friendship|emotional)\b", t):
        return "emotional_story"
    if re.search(r"\b(cricket|ipl|bcci|kohli|rohit|dhoni|samson|rahul|bumrah|icc|odi|t20|test match|world cup|football|fifa|olympic|stadium|wicket|batting|trophy)\b", t):
        return "sports_arena"
    if re.search(r"\b(ai|openai|gemini|claude|nvidia|gpu|steam|game|gaming|gta|nikon|sony|camera|megapixel|iphone|apple|android|chip|dram|semiconductor|memory|samsung|micron|hynix|cxmt|tsmc|intel|amd|quantum|robot|software|app|cyber|tech|smartphone)\b", t):
        return "tech_futuristic"
    if re.search(r"\b(rbi|repo rate|emi|home loan|nifty|sensex|stock|ipo|rupee|gdp|inflation|tax|startup|billion|crore|bank|economy|business|salary|invest|market|gold price)\b", t):
        return "finance_wealth"
    if re.search(r"\b(ancient|history|fort|asi|excavat|century|mughal|maurya|harappa|empire|dynasty|archaeolog|islamic-era|magic bowl|kingdom|temple|civilization|artifact)\b", t):
        return "history_heritage"
    if re.search(r"\b(black hole|milky way|space|nasa|isro|bacteria|crater|execution|firing squad|murder|crime|mystery|secret|hidden|universe|deep ocean|conspiracy|ufo|alien|scandal)\b", t):
        return "investigative_mystery"
    if re.search(r"\b(defence|defense|army|drdo|missile|navy|air force|parliament|winter session|election|china|pakistan|russia|usa|war|border|geopolitics|modi|supreme court|bill|exports)\b", t):
        return "breaking_geopolitics"
    return NICHE_DEFAULT_MOOD.get(str(niche or "").strip().lower(), "breaking_geopolitics")


def _load_history() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    if HISTORY_PATH.is_file():
        try:
            d = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            if isinstance(d, list):
                items = [x for x in d if isinstance(x, dict)]
        except Exception:
            pass
    if not items:
        sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
        if sb_url:
            try:
                r = httpx.get(f"{sb_url}/storage/v1/object/public/shorts-vault/_state/edit_history.json", timeout=6.0)
                if r.status_code == 200 and isinstance(r.json(), list):
                    items = [x for x in r.json() if isinstance(x, dict)]
            except Exception:
                pass
    return items[-20:]


def _save_history(items: List[Dict[str, Any]]) -> None:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    trimmed = items[-20:]
    HISTORY_PATH.write_text(json.dumps(trimmed, ensure_ascii=False, indent=2), encoding="utf-8")
    sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    sb_key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    if sb_url and sb_key:
        try:
            with httpx.Client(timeout=8.0) as client:
                client.post(
                    f"{sb_url}/storage/v1/object/shorts-vault/_state/edit_history.json",
                    headers={
                        "apikey": sb_key,
                        "Authorization": f"Bearer {sb_key}",
                        "Content-Type": "application/json",
                        "x-upsert": "true",
                    },
                    content=json.dumps(trimmed, ensure_ascii=False).encode("utf-8"),
                )
        except Exception:
            pass


def _pick_non_repeating(pool: List[str], recent: List[str], rng: random.Random) -> str:
    last_1 = set(recent[-1:])
    last_2 = set(recent[-2:])
    fresh2 = [x for x in pool if x not in last_2]
    if fresh2:
        return rng.choice(fresh2)
    fresh1 = [x for x in pool if x not in last_1]
    if fresh1:
        return rng.choice(fresh1)
    return rng.choice(pool)


def select_anti_repeat_edit_profile(
    topic: str,
    niche: str = "",
    style: str = "auto",
    persist: bool = True,
) -> Dict[str, Any]:
    """Select a topic-authentic HD visual template + BGM/SFX profile guaranteed not to look repetitive."""
    history = _load_history()
    recent_archs = [str(h.get("architecture") or "") for h in history]
    recent_caps = [str(h.get("caption_engine") or "") for h in history]
    recent_mots = [str(h.get("motion_pack") or "") for h in history]
    recent_hdrs = [str(h.get("header_style") or "") for h in history]
    recent_pals = [str(h.get("palette") or "") for h in history]

    seed_str = f"{topic}|{niche}|{style}|{len(history)}|{datetime.now(IST).strftime('%Y%m%d%H%M%S')}"
    rng = random.Random(int(hashlib.sha256(seed_str.encode("utf-8")).hexdigest()[:12], 16))

    mood = detect_topic_mood(topic, niche)
    cfg = TOPIC_MOOD_PROFILES.get(mood, TOPIC_MOOD_PROFILES["breaking_geopolitics"])

    # Honor explicit user style override if requested (e.g. from Telegram "dark style mein banao"),
    # otherwise pick the primary content-authentic architecture with anti-repeat diversity!
    arch_pool = list(cfg["architectures"])
    st_low = str(style or "auto").strip().lower()
    if st_low in STYLE_OVERRIDE_ARCH and st_low not in ("auto", ""):
        forced_arch = STYLE_OVERRIDE_ARCH[st_low]
        architecture = forced_arch if (forced_arch in arch_pool or mood not in ("emotional_story", "tech_futuristic")) else arch_pool[0]
    else:
        architecture = _pick_non_repeating(arch_pool, recent_archs, rng)

    palette = _pick_non_repeating(list(cfg["palettes"]), recent_pals, rng)
    caption_engine = _pick_non_repeating(list(cfg["caption_engines"]), recent_caps, rng)
    motion_pack = _pick_non_repeating(list(cfg["motion_packs"]), recent_mots, rng)
    header_style = _pick_non_repeating(list(cfg["header_styles"]), recent_hdrs, rng)

    is_light_surface = architecture == "vox_editorial"
    profile = {
        "topic_mood": mood,
        "architecture": architecture,
        "palette": palette,
        "caption_engine": caption_engine,
        "motion_pack": motion_pack,
        "header_style": header_style,
        "bgm_track": str(cfg.get("bgm_track") or "epic_editorial"),
        "sfx_intensity": float(cfg.get("sfx_intensity") or 0.9),
        "is_light_surface": is_light_surface,
        "combo_id": f"{mood}:{architecture}/{palette}/{caption_engine}/{motion_pack}/{header_style}|bgm={cfg.get('bgm_track')}",
        "created_at_ist": datetime.now(IST).isoformat(timespec="seconds"),
    }

    if persist:
        history.append({"topic": topic[:64], "niche": niche, **profile})
        _save_history(history)

    print(f"[V10-TemplateDNA] Topic Mood='{mood}' -> {profile['combo_id']}")
    return profile
