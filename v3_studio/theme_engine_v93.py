"""
V9.3 Dynamic Topic-Aware Theme Engine
- Automatically adapts background, lighting, 3D materials, SVG palettes, and photo borders
  to match the topic's genre and emotional tone (zero permanent blue lock!).
"""
from typing import Dict

THEMES_V93: Dict[str, Dict[str, str]] = {
    "cosmos_gold": {
        "name": "cosmos_gold",
        "bg": "#07050E",
        "panel": "#130D24",
        "accent": "#F59E0B",
        "secondary": "#A855F7",
        "border_hex": "0xF59E0B",
        "mood_alias": "amber_gold",
    },
    "crimson_alert": {
        "name": "crimson_alert",
        "bg": "#0C0507",
        "panel": "#1B0A0F",
        "accent": "#EF4444",
        "secondary": "#F97316",
        "border_hex": "0xEF4444",
        "mood_alias": "crimson_alert",
    },
    "emerald_wealth": {
        "name": "emerald_wealth",
        "bg": "#040E0A",
        "panel": "#0A1F16",
        "accent": "#10B981",
        "secondary": "#FACC15",
        "border_hex": "0x10B981",
        "mood_alias": "emerald_finance",
    },
    "bio_coral": {
        "name": "bio_coral",
        "bg": "#051014",
        "panel": "#0B2026",
        "accent": "#FB7185",
        "secondary": "#2DD4BF",
        "border_hex": "0xFB7185",
        "mood_alias": "bio_coral",
    },
    "solar_amber": {
        "name": "solar_amber",
        "bg": "#0F0B06",
        "panel": "#1E160B",
        "accent": "#D97706",
        "secondary": "#FDE68A",
        "border_hex": "0xD97706",
        "mood_alias": "amber_gold",
    },
    "cyber_cyan": {
        "name": "cyber_cyan",
        "bg": "#050A14",
        "panel": "#0C172B",
        "accent": "#38BDF8",
        "secondary": "#A3E635",
        "border_hex": "0x38BDF8",
        "mood_alias": "cyan_tech",
    },
}


def pick_topic_theme(topic: str, explicit_mood: str = "") -> Dict[str, str]:
    blob = f"{topic or ''} {explicit_mood or ''}".lower()
    if any(w in blob for w in ("space", "nasa", "star", "galaxy", "roman", "hubble", "jwst", "webb", "cosmos", "supernova", "planet", "nebula", "black hole", "meteor", "mars", "moon", "rocket", "orbit", "telescope")):
        return dict(THEMES_V93["cosmos_gold"])
    if any(w in blob for w in ("war", "missile", "attack", "hack", "breach", "cyber", "crisis", "scam", "bribe", "arrest", "murder", "danger", "emergency", "warning", "weapon", "border", "nuclear", "conflict", "crash")):
        return dict(THEMES_V93["crimson_alert"])
    if any(w in blob for w in ("billion", "million", "market", "stock", "economy", "profit", "revenue", "bank", "gdp", "oil", "gold", "tariff", "trade", "startup", "company", "business", "invest", "money", "rupee", "dollar")):
        return dict(THEMES_V93["emerald_wealth"])
    if any(w in blob for w in ("body", "brain", "heart", "health", "cancer", "virus", "dna", "cell", "medicine", "doctor", "human", "psychology", "sleep", "ocean", "marine", "nature", "animal", "biology", "evolution")):
        return dict(THEMES_V93["bio_coral"])
    if any(w in blob for w in ("coal", "mine", "miner", "tunnel", "rescue", "underground", "borehole", "ancient", "history", "mystery", "pyramid", "secret", "hidden", "lost", "archaeology", "empire", "civilization", "century", "myth", "legend", "discovery")):
        return dict(THEMES_V93["solar_amber"])
    return dict(THEMES_V93["cyber_cyan"])


def pick_r3f_scene_sequence(topic: str) -> list:
    """Return an ordered list of DISTINCT multi-part 3D scene kinds tailored to the topic."""
    blob = (topic or "").lower()
    if any(w in blob for w in ("telescope", "roman", "hubble", "jwst", "webb", "star", "galaxy", "space", "nasa", "supernova", "nebula", "cosmos", "planet", "mars", "meteor")):
        return ["space_telescope_3d", "cosmos_deepfield_3d", "orbital_globe_3d", "hardware_cutaway_3d"]
    if any(w in blob for w in ("chip", "ai", "apple", "iphone", "software", "cyber", "hack", "quantum", "processor", "battery", "robot", "display", "tech", "code")):
        return ["hardware_cutaway_3d", "orbital_globe_3d", "economy_towers_3d", "cosmos_deepfield_3d"]
    if any(w in blob for w in ("body", "brain", "dna", "virus", "health", "medicine", "biology", "cell", "heart", "ocean", "nature")):
        return ["bio_helix_3d", "orbital_globe_3d", "hardware_cutaway_3d", "cosmos_deepfield_3d"]
    if any(w in blob for w in ("market", "economy", "billion", "stock", "business", "trade", "oil", "bank", "money", "finance")):
        return ["economy_towers_3d", "orbital_globe_3d", "hardware_cutaway_3d", "cosmos_deepfield_3d"]
    return ["orbital_globe_3d", "hardware_cutaway_3d", "economy_towers_3d", "cosmos_deepfield_3d"]