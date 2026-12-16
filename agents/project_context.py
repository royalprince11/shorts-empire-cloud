"""
Single Source of Truth for ALL 12 Niche Agents + S00 Super-Agent.
Every agent reads this shared architectural contract so zero blind edits or rule violations occur.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

REPO_ROOT = Path(__file__).resolve().parent.parent

PROJECT_BLUEPRINT: Dict[str, Any] = {
    "system_name": "Shorts Empire Autonomous Studio OS",
    "version": "v18.1",
    "repo": "royalprince11/Social-Media-Automation",
    "studio_url": "https://shorts-empire-studio.pages.dev",
    "niches": (
        "tech_ai",
        "finance_business",
        "cricket_sports",
        "india_geopolitics",
        "science_mystery",
        "history_untold",
        "breaking_news",
    ),
    "constraints": {
        "pexels_api": "DISABLED_PERMANENTLY (paused by provider; zero-key Wikimedia/NASA/Archive + verified press photos only)",
        "entity_lock": "STRICT (never cross-contaminate people/brands inside same niche vault)",
        "video_storage": "Permanent Telegram Storage Channel + Supabase shorts-vault/_state/master_video_archive.json (zero 25 cap)",
        "llm_cascade": "brain/llm_router.py -> Gemini (multi-key x 5 models) -> NVIDIA NIM -> Cloudflare Workers AI (Sarvam 402 bypassed)",
        "caption_safe_zone": "1080x1920 @ 30fps | SAFE_TOP=165px, SAFE_BOTTOM=470px (zero subtitle overlap)",
        "zero_flat_cards": "NEVER morph valid real photos into flat black text boxes; use V17.0 MotionScenePack",
    },
    "remotion_v17_scenes": (
        "world_clock",
        "calendar_blocks",
        "radar_sim",
        "nation_nodes",
        "true_chart",
        "editorial_highlight",
        "speedometer_gauge",
        "flow_blueprint",
        "spotlight_anatomy",
    ),
    "ui_architecture": {
        "tabs": ("Mission Control", "Create Studio", "Videos & Vault", "Channels & Queue"),
        "theme": "Neumorphism Auto System Day/Night",
        "alerts": "In-App Notification Bell + Chrome Desktop Notifications (sw.js) + 75m Scraper Watchdog",
        "telegram_controls": ("Approve & Lock", "Publish Now", "Fix Specific Beat 1-8", "Upgrade Motion FX", "Rewrite Hook", "Faster Pace", "Fresh Idea", "Cancel"),
    },
    "supabase_state_paths": {
        "agent_feed": "_state/agent_activity_feed.json",
        "weekly_plan": "_state/weekly_plan.json",
        "intel_feed": "_state/intel_feed.json",
        "master_archive": "_state/master_video_archive.json",
        "vault_config": "_state/tg_vault_config.json",
        "latest_draft": "_drafts/latest.json",
        "blueprint_status": "_state/agents_blueprint_status.json",
    },
}
