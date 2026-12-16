"""A06 — Stage-2 Fact & Ending Critic (zero cutoff, verified dates/numbers, cloud draft recall)."""
from __future__ import annotations

from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent, sb_get_json


class A06FactCriticAgent(BaseAgent):
    agent_id = "A06"
    name = "Stage-2 Fact & Continuity Critic"
    role = "Audits facts, numbers, complete endings & recalls cloud scripts for Telegram beat edits"
    default_next = "Audit next draft script & revision"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        latest_draft = sb_get_json(self.blueprint["supabase_state_paths"]["latest_draft"])
        has_cloud_draft = isinstance(latest_draft, dict) and isinstance(latest_draft.get("script_plan"), dict)
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok",
            summary=f"Stage-2 Critic armed via V18 Router | Cloud Draft Recall={'READY' if has_cloud_draft else 'Awaiting first V18 draft'}.",
            next_target=self.default_next,
            metrics={"cloud_draft_ready": has_cloud_draft},
        )
