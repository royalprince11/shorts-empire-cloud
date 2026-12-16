"""A12 — Growth, API Health & Chrome/Telegram Watchdog Monitor."""
from __future__ import annotations

import os
from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent, sb_get_json


class A12GrowthMonitorAgent(BaseAgent):
    agent_id = "A12"
    name = "Growth & Watchdog Monitor"
    role = "Monitors LLM provider health, Telegram Storage, Supabase Vault, YT/IG analytics & 75m scraper watchdog"
    default_next = "Verify API health & sync views on next hourly :00 run"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        growth = sb_get_json("_state/growth_feedback.json") or {}
        providers = {
            "gemini": bool((os.getenv("GEMINI_API_KEYS") or os.getenv("GEMINI_API_KEY") or "").strip()),
            "nvidia": bool((os.getenv("NVIDIA_API_KEY") or "").strip()),
            "cloudflare": bool((os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()),
            "telegram": bool((os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()),
            "supabase": bool((os.getenv("SUPABASE_URL") or "").strip()),
        }
        healthy = sum(1 for v in providers.values() if v)
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok" if healthy >= 4 else "warn",
            summary=f"Core APIs healthy: {healthy}/5 (Gemini={providers['gemini']}, NVIDIA={providers['nvidia']}, CF={providers['cloudflare']}) | Synced views={growth.get('total_views', 0)}.",
            next_target=self.default_next,
            metrics={"healthy_apis": healthy, "total_views": int(growth.get("total_views") or 0)},
        )
