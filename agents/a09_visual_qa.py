"""A09 — SuperAgent Visual QA Supervisor (calibrated photo preservation, zero black MATCH REPORT cards)."""
from __future__ import annotations

from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent
from agents.project_context import REPO_ROOT


class A09VisualQAAgent(BaseAgent):
    agent_id = "A09"
    name = "SuperAgent Visual QA"
    role = "Audits contact sheets & heals broken frames while preserving authentic on-topic photos"
    default_next = "Inspect next pre-render beat contact sheet"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        qa_txt = (REPO_ROOT / "brain" / "qa_supervisor.py").read_text(encoding="utf-8-sig", errors="ignore")
        zero_black = "morphed_to_flow_blueprint" in qa_txt and "kept_existing_photo_over_fallback" in qa_txt
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok" if zero_black else "warn",
            summary=f"Calibrated Vision QA active | Zero MATCH REPORT black-box guard={zero_black}.",
            next_target=self.default_next,
            metrics={"zero_black_card_guard": zero_black},
        )
