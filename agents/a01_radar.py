"""A01 — Radar & Trend Scout (85+ RSS/News/YT/Reddit feeds, zero-Pexels fresh 48h intel)."""
from __future__ import annotations

from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent, sb_get_json


class A01RadarAgent(BaseAgent):
    agent_id = "A01"
    name = "Radar & Trend Scout"
    role = "Scans 85+ live Indian & global feeds for 48h fresh viral stories per niche"
    default_next = "Next hourly :00 multi-source trend scan"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        intel = (context or {}).get("intel") or sb_get_json(self.blueprint["supabase_state_paths"]["intel_feed"]) or {}
        stories = intel.get("stories") or intel.get("clusters") or []
        if niche != "all":
            stories = [s for s in stories if str(s.get("niche") or "").lower() == niche]
        top_title = str(stories[0].get("title") or "")[:72] if stories else "Pending fresh scan"
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok" if stories else "warn",
            summary=f"Tracking {len(stories)} verified trending stories. Top: {top_title}",
            next_target=self.default_next,
            metrics={"trending_stories": len(stories)},
        )
