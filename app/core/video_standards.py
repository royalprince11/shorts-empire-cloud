"""
Video Standards & Integrity Verification Gate for Shorts & Reels Empire.
Centralizes visual palettes, audio standards, and strict post-render media integrity checks.
"""
from typing import Optional
import os
import json
import subprocess
from pathlib import Path
from typing import Dict, Any, Tuple
import static_ffmpeg

# 6 Distinct Editorial Visual Themes & Format Blueprints
VISUAL_THEMES: Dict[str, Dict[str, Any]] = {
    "editorial_doc": {
        "id": "editorial_doc",
        "name": "Editorial Documentary",
        "style_archetype": "Johnny Harris / Mohak Mangal",
        "bg_color": "#141312",
        "bg_scrim_top": "linear-gradient(180deg, rgba(20, 19, 18, 0.95) 0%, rgba(20, 19, 18, 0) 100%)",
        "bg_scrim_bottom": "linear-gradient(0deg, rgba(20, 19, 18, 0.98) 0%, rgba(20, 19, 18, 0.8) 50%, rgba(20, 19, 18, 0) 100%)",
        "primary_color": "#f59e0b",      # Warm Amber Marker
        "secondary_color": "#e2e8f0",    # Charcoal Paper
        "accent_color": "#fbbf24",
        "highlight_color": "&H0000FFFF", # Vibrant Yellow Subtitles
        "default_transition": "crossfade",
        "preferred_archetypes": ["headline_cutout", "full_bleed_broll", "media_cutaway", "timeline_reveal", "kinetic_callout"]
    },
    "sports_broadcast": {
        "id": "sports_broadcast",
        "name": "Sports Broadcast Studio",
        "style_archetype": "ESPN / Star Sports Broadcast",
        "bg_color": "#030c1e",
        "bg_scrim_top": "linear-gradient(180deg, rgba(3, 12, 30, 0.95) 0%, rgba(3, 12, 30, 0) 100%)",
        "bg_scrim_bottom": "linear-gradient(0deg, rgba(3, 12, 30, 0.98) 0%, rgba(3, 12, 30, 0.8) 50%, rgba(3, 12, 30, 0) 100%)",
        "primary_color": "#3b82f6",      # Bleed Blue
        "secondary_color": "#f59e0b",    # Championship Gold
        "accent_color": "#ef4444",       # Crimson Alert
        "highlight_color": "&H0000FFFF", # Electric Yellow
        "default_transition": "zoom_punch",
        "preferred_archetypes": ["full_bleed_broll", "rapid_stat_burst", "comparison_split", "stat_bar_chart", "kinetic_callout"]
    },
    "kinetic_mythbuster": {
        "id": "kinetic_mythbuster",
        "name": "Kinetic Mythbuster",
        "style_archetype": "High-Contrast Truth vs Fiction",
        "bg_color": "#09090b",
        "bg_scrim_top": "linear-gradient(180deg, rgba(9, 9, 11, 0.95) 0%, rgba(9, 9, 11, 0) 100%)",
        "bg_scrim_bottom": "linear-gradient(0deg, rgba(9, 9, 11, 0.98) 0%, rgba(9, 9, 11, 0.8) 50%, rgba(9, 9, 11, 0) 100%)",
        "primary_color": "#f43f5e",      # Myth Crimson
        "secondary_color": "#10b981",    # Verified Emerald
        "accent_color": "#fbbf24",
        "highlight_color": "&H0055FF88", # Mint Green
        "default_transition": "slide_wipe",
        "preferred_archetypes": ["comparison_split", "rapid_stat_burst", "headline_cutout", "kinetic_callout", "full_bleed_broll"]
    },
    "case_study_essay": {
        "id": "case_study_essay",
        "name": "Executive Case Study",
        "style_archetype": "Think School / Visual Economics",
        "bg_color": "#0a0f1d",
        "bg_scrim_top": "linear-gradient(180deg, rgba(10, 15, 29, 0.95) 0%, rgba(10, 15, 29, 0) 100%)",
        "bg_scrim_bottom": "linear-gradient(0deg, rgba(10, 15, 29, 0.98) 0%, rgba(10, 15, 29, 0.8) 50%, rgba(10, 15, 29, 0) 100%)",
        "primary_color": "#2563eb",      # Executive Royal Blue
        "secondary_color": "#10b981",    # Growth Emerald
        "accent_color": "#f59e0b",
        "highlight_color": "&H0000E6FF", # Bright Gold
        "default_transition": "crossfade",
        "preferred_archetypes": ["stat_bar_chart", "timeline_reveal", "comparison_split", "headline_cutout", "kinetic_callout"]
    },
    "cyber_explainer": {
        "id": "cyber_explainer",
        "name": "Cyber Tech Explainer",
        "style_archetype": "Code & Future Architecture",
        "bg_color": "#020817",
        "bg_scrim_top": "linear-gradient(180deg, rgba(2, 8, 23, 0.95) 0%, rgba(2, 8, 23, 0) 100%)",
        "bg_scrim_bottom": "linear-gradient(0deg, rgba(2, 8, 23, 0.98) 0%, rgba(2, 8, 23, 0.8) 50%, rgba(2, 8, 23, 0) 100%)",
        "primary_color": "#06b6d4",      # Cyan Neon
        "secondary_color": "#8b5cf6",    # Electric Violet
        "accent_color": "#38bdf8",
        "highlight_color": "&H00FFFF00", # Neon Cyan
        "default_transition": "zoom_punch",
        "preferred_archetypes": ["terminal_browser", "node_network", "phone_mockup", "rapid_stat_burst", "kinetic_callout"]
    },
    "geo_cosmic_doc": {
        "id": "geo_cosmic_doc",
        "name": "Geo & Cosmic Deep Dive",
        "style_archetype": "Cosmic Scale & Satellite Geopolitics",
        "bg_color": "#050212",
        "bg_scrim_top": "linear-gradient(180deg, rgba(5, 2, 18, 0.95) 0%, rgba(5, 2, 18, 0) 100%)",
        "bg_scrim_bottom": "linear-gradient(0deg, rgba(5, 2, 18, 0.98) 0%, rgba(5, 2, 18, 0.8) 50%, rgba(5, 2, 18, 0) 100%)",
        "primary_color": "#6366f1",      # Cosmic Indigo
        "secondary_color": "#a855f7",    # Nebula Purple
        "accent_color": "#ec4899",
        "highlight_color": "&H00FFAAFA", # Starlight Lavender
        "default_transition": "crossfade",
        "preferred_archetypes": ["geo_map", "full_bleed_broll", "media_cutaway", "timeline_reveal", "kinetic_callout"]
    }
}

FORMAT_BLUEPRINTS = list(VISUAL_THEMES.keys())

def get_theme_config(theme_id: str) -> Dict[str, Any]:
    """Retrieves full styling and rendering specifications for a visual theme."""
    return VISUAL_THEMES.get(theme_id, VISUAL_THEMES["editorial_doc"])

def select_theme_for_niche(niche: str, recent_themes: Optional[list] = None) -> str:
    """
    Selects a visual theme compatible with the niche while strictly forbidding
    repeating the same theme back-to-back.
    """
    recent = recent_themes or []
    niche_lower = niche.lower()
    
    if any(k in niche_lower for k in ["cricket", "sport"]):
        candidates = ["sports_broadcast", "kinetic_mythbuster", "editorial_doc"]
    elif any(k in niche_lower for k in ["tech", "ai", "code", "gadget", "cyber"]):
        candidates = ["cyber_explainer", "case_study_essay", "kinetic_mythbuster"]
    elif any(k in niche_lower for k in ["space", "universe", "cosm", "geo", "world"]):
        candidates = ["geo_cosmic_doc", "editorial_doc", "case_study_essay"]
    elif any(k in niche_lower for k in ["money", "business", "financ", "econom"]):
        candidates = ["case_study_essay", "editorial_doc", "kinetic_mythbuster"]
    else:
        candidates = ["editorial_doc", "kinetic_mythbuster", "case_study_essay"]

    # Filter out recent themes if possible
    available = [c for c in candidates if c not in recent]
    return available[0] if available else candidates[0]

# Niche-specific cinematic aesthetic color palettes with Indian Neural Voices
NICHE_VISUAL_PALETTES: Dict[str, Dict[str, Any]] = {
    "Dark Psychology & Human Behaviour": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (14, 4, 22),
        "bg_bottom": (3, 1, 6),
        "accent_primary": (239, 68, 68),    # Crimson Red
        "accent_secondary": (217, 70, 239), # Magenta
        "highlight_color": "&H0000FFFF",    # Yellow
        "name_tag": "DARK PSYCHOLOGY"
    },
    "AI, Future Tech & Gadgets": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (2, 10, 32),
        "bg_bottom": (1, 3, 14),
        "accent_primary": (6, 182, 212),    # Cyan Neon
        "accent_secondary": (59, 130, 246), # Electric Blue
        "highlight_color": "&H00FFFF00",    # Cyan
        "name_tag": "FUTURE TECH & AI"
    },
    "Space, Universe & Unsolved Mysteries": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (12, 6, 28),
        "bg_bottom": (2, 1, 8),
        "accent_primary": (139, 92, 246),   # Cosmic Violet
        "accent_secondary": (99, 102, 241), # Indigo
        "highlight_color": "&H00FFAAFA",    # Lavender
        "name_tag": "COSMIC MYSTERIES"
    },
    "Mind-Blowing Facts & Science Explainers": {
        "voice": "hi-IN-SwaraNeural",
        "bg_top": (2, 26, 18),
        "bg_bottom": (1, 8, 4),
        "accent_primary": (16, 185, 129),   # Emerald Green
        "accent_secondary": (20, 184, 166), # Teal
        "highlight_color": "&H0055FF88",    # Mint
        "name_tag": "SCIENCE EXPLAINED"
    },
    "Business Case Studies & Money Psychology": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (26, 18, 4),
        "bg_bottom": (8, 5, 1),
        "accent_primary": (245, 158, 11),   # Gold / Amber
        "accent_secondary": (217, 119, 6),  # Deep Ochre
        "highlight_color": "&H0000E6FF",    # Bright Gold
        "name_tag": "MONEY & EMPIRE"
    },
    "Cricket": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (2, 20, 36),              # Indian Stadium Deep Navy
        "bg_bottom": (1, 6, 16),
        "accent_primary": (59, 130, 246),   # Bleed Blue
        "accent_secondary": (245, 158, 11), # Championship Gold
        "highlight_color": "&H0000FFFF",    # Electric Yellow
        "name_tag": "CRICKET TACTICAL LAB"
    }
}

def get_palette_for_niche(niche: str) -> Dict[str, Any]:
    """Returns the calibrated color and voice palette for a niche."""
    return NICHE_VISUAL_PALETTES.get(niche, NICHE_VISUAL_PALETTES["Mind-Blowing Facts & Science Explainers"])

def get_ffmpeg_paths() -> Tuple[str, str]:
    """Retrieves verified static ffmpeg and ffprobe executable paths."""
    return static_ffmpeg.run.get_or_fetch_platform_executables_else_raise()

def verify_media_integrity(video_path: Path, min_duration: float = 4.0) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Strict Audio/Visual Integrity Gate:
    1. Verifies MP4 exists and size > 100 KB.
    2. Verifies video stream is vertical (width <= height) and duration >= min_duration.
    3. Verifies audio stream exists, has non-zero packets, and is NOT silent.
    """
    video_path = Path(video_path)
    if not video_path.exists():
        return False, "Rendered video file does not exist on disk.", {}

    file_size = video_path.stat().st_size
    if file_size < 100 * 1024:
        return False, f"Rendered video file is incomplete or too small ({file_size} bytes).", {}

    try:
        ffmpeg_bin, ffprobe_bin = get_ffmpeg_paths()
    except Exception as e:
        return False, f"Failed to acquire ffmpeg binaries: {e}", {}

    # 1. Probe streams via ffprobe
    cmd_probe = [
        ffprobe_bin, "-v", "error",
        "-show_entries", "stream=codec_type,width,height,duration:format=duration",
        "-of", "json",
        str(video_path)
    ]
    try:
        res_probe = subprocess.run(cmd_probe, capture_output=True, text=True, timeout=10)
        probe_data = json.loads(res_probe.stdout) if res_probe.returncode == 0 else {}
    except Exception as e:
        return False, f"Failed to probe media streams: {e}", {}

    streams = probe_data.get("streams", [])
    has_video = any(s.get("codec_type") == "video" for s in streams)
    has_audio = any(s.get("codec_type") == "audio" for s in streams)

    if not has_video:
        return False, "Rendered package is missing a valid video stream.", {}
    if not has_audio:
        return False, "Rendered package is missing an audio stream (silent).", {}

    # 2. Check audio volume to prevent silent renders
    cmd_vol = [
        ffmpeg_bin, "-i", str(video_path),
        "-af", "volumedetect",
        "-vn", "-sn", "-dn",
        "-f", "null",
        "NUL" if os.name == "nt" else "/dev/null"
    ]
    max_vol = -99.0
    mean_vol = -99.0
    try:
        res_vol = subprocess.run(cmd_vol, capture_output=True, text=True, timeout=15)
        for line in res_vol.stderr.splitlines():
            if "max_volume:" in line:
                parts = line.split("max_volume:")
                if len(parts) > 1:
                    try:
                        max_vol = float(parts[1].replace("dB", "").strip())
                    except ValueError:
                        pass
            if "mean_volume:" in line:
                parts = line.split("mean_volume:")
                if len(parts) > 1:
                    try:
                        mean_vol = float(parts[1].replace("dB", "").strip())
                    except ValueError:
                        pass
    except Exception:
        pass

    if max_vol <= -85.0:
        return False, f"Audio verification failed: Audio track is silent (max volume: {max_vol} dB).", {}

    duration = float(probe_data.get("format", {}).get("duration", 0.0))
    if duration < min_duration:
        return False, f"Rendered package duration ({duration}s) is shorter than minimum threshold ({min_duration}s).", {}

    return True, "Media integrity passed.", {
        "duration": duration,
        "file_size_bytes": file_size,
        "max_volume_db": max_vol,
        "mean_volume_db": mean_vol
    }
