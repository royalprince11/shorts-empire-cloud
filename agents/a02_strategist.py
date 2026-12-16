"""A02 — Niche Strategist & 7-Day Weekly Planner (no-repeat topic selection per niche)."""
from __future__ import annotations

from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent, sb_get_json


class A02StrategistAgent(BaseAgent):
    agent_id = "A02"
    name = "Niche Strategist & Planner"
    role = "Builds 7-day no-repeat viral content plans & Story Pack queues per niche"
    default_next = "Refresh 7-day weekly topic slots"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        if mode == "plan":
            from brain.weekly_planner import build_weekly_plan
            wp = build_weekly_plan()
        else:
            wp = (context or {}).get("weekly_plan") or sb_get_json(self.blueprint["supabase_state_paths"]["weekly_plan"]) or {}
        days = wp.get("days") or []
        slots = [s for d in days for s in (d.get("slots") or []) if niche == "all" or s.get("niche") == niche]
        next_topic = str(slots[0].get("topic") or "")[:68] if slots else "Generate plan"
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok" if slots else "warn",
            summary=f"7-Day Plan active ({len(slots)} slots). Next up: {next_topic}",
            next_target=f"Queue render for: {next_topic[:46]}" if slots else self.default_next,
            metrics={"planned_slots": len(slots), "days_covered": len(days)},
        )
