"""
Configuration settings for Shorts & Reels Empire.
Lightweight, ₹0-budget local architecture.
"""
import os
from pathlib import Path
from typing import List, Dict, Any

# Root Directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LIBRARY_DIR = BASE_DIR / "library"
STAGING_DIR = LIBRARY_DIR / "staging"
READY_DIR = LIBRARY_DIR / "ready"
PUBLISHED_DIR = LIBRARY_DIR / "published"
REJECTED_DIR = LIBRARY_DIR / "rejected"
KAGGLE_DIR = BASE_DIR / "kaggle_renderer"
DB_PATH = DATA_DIR / "empire.db"

# Ensure all vital directories exist
for folder in [DATA_DIR, LIBRARY_DIR, STAGING_DIR, READY_DIR, PUBLISHED_DIR, REJECTED_DIR, KAGGLE_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

# Video Specs (Vertical 9:16 standard for Shorts & Reels)
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
DEFAULT_FPS = 30
MIN_DURATION_SEC = 45
MAX_DURATION_SEC = 60
HOOK_WINDOW_SEC = 3.5

# Supervisor Agent Settings
SUPERVISOR_INTERVAL_SEC = 20  # autonomous cycle tick interval
SANDBOX_MODE_DEFAULT = True   # Dry-Run mode enabled by default
KILL_SWITCH_DEFAULT = False   # Global kill switch (False = Running)
STORAGE_WARNING_THRESHOLD_MB = 15000  # 15 GB alert threshold for low-RAM laptops
MAX_TASK_RETRIES = 3

# Pre-configured Initial 5 High-Growth Niches
INITIAL_CHANNELS: List[Dict[str, Any]] = [
    {
        "channel_id": "channel_01",
        "name": "MindHacks Collective",
        "niche": "Dark Psychology & Human Behaviour",
        "sub_niches": [
            "Manipulation Tactics & Counter-Measures",
            "Micro-Expressions & Body Language",
            "Dark Triad Personality Analysis",
            "Cognitive Biases That Blind Us",
            "Subconscious Persuasion Tricks"
        ],
        "ai_auto_niche_enabled": True,
        "target_audience": "Psychology enthusiasts, thinkers, self-protection seekers (18-35)",
        "tone_and_style": "Intense, analytical, mysterious, gripping voiceover with noir aesthetics",
        "posting_schedule": ["12:00", "18:30", "21:00"],
        "youtube_status": "sandbox_active",
        "instagram_status": "sandbox_active"
    },
    {
        "channel_id": "channel_02",
        "name": "FutureTech Horizon",
        "niche": "AI, Future Tech & Gadgets",
        "sub_niches": [
            "Secret AI Tools Changing Everything",
            "Cyberpunk Wearables & Gadgets",
            "Humanoid Robotics Breakthroughs",
            "Quantum Computing Demystified",
            "Silicon Valley Secret Projects"
        ],
        "ai_auto_niche_enabled": True,
        "target_audience": "Tech early-adopters, coders, creative builders, innovators",
        "tone_and_style": "Fast-paced, energetic, futuristic, punchy with neon cyber overlays",
        "posting_schedule": ["11:30", "17:00", "20:30"],
        "youtube_status": "sandbox_active",
        "instagram_status": "sandbox_active"
    },
    {
        "channel_id": "channel_03",
        "name": "Cosmic Abyss",
        "niche": "Space, Universe & Unsolved Mysteries",
        "sub_niches": [
            "Terrifying Black Hole Paradoxes",
            "James Webb Telescope Anomalies",
            "The Great Filter & Fermi Paradox",
            "Voyager Probe Signals & Deep Space",
            "Time Dilation & Spacetime Warps"
        ],
        "ai_auto_niche_enabled": True,
        "target_audience": "Astronomy buffs, mystery solvers, sci-fi nerds, philosophy fans",
        "tone_and_style": "Awe-inspiring, eerie, cinematic, profound ambient soundscape",
        "posting_schedule": ["13:00", "19:00", "22:00"],
        "youtube_status": "sandbox_active",
        "instagram_status": "sandbox_active"
    },
    {
        "channel_id": "channel_04",
        "name": "Science Warp",
        "niche": "Mind-Blowing Facts & Science Explainers",
        "sub_niches": [
            "Glitches in Everyday Physics",
            "Unbelievable Biological Superpowers",
            "Chemistry Experiments That Look Like Magic",
            "Crazy Optical Illusions & Mind Tricks",
            "Ancient Earth Extremes"
        ],
        "ai_auto_niche_enabled": True,
        "target_audience": "Students, trivia lovers, curious thinkers, viral shorts consumers",
        "tone_and_style": "Witty, high-retention, hyper-visual, snappy kinetic typography",
        "posting_schedule": ["10:30", "16:30", "21:30"],
        "youtube_status": "sandbox_active",
        "instagram_status": "sandbox_active"
    },
    {
        "channel_id": "channel_05",
        "name": "Apex Mogul",
        "niche": "Business Case Studies & Money Psychology",
        "sub_niches": [
            "Billionaire Psychological Warfare",
            "How Brand Scandals Were Turned Into Billions",
            "Subliminal Marketing Strategies",
            "Startup Growth Hacks & Failures",
            "Money Psychology: Why The Rich Stay Rich"
        ],
        "ai_auto_niche_enabled": True,
        "target_audience": "Entrepreneurs, side-hustlers, finance students, business minds",
        "tone_and_style": "Authoritative, cinematic, high-stakes storytelling with crisp data cards",
        "posting_schedule": ["09:00", "14:00", "19:30"],
        "youtube_status": "sandbox_active",
        "instagram_status": "sandbox_active"
    }
]
