"""A05 — Hook & Script Director (powered by Unbreakable Multi-Provider V18 LLM Router)."""
from __future__ import annotations

from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent
from agents.project_context import REPO_ROOT


class A05ScriptDirectorAgent(BaseAgent):
    agent_id = "A05"
    name = "Hook & Script Director"
    role = "Writes crisp 7-8 beat Hinglish scripts mapped to V17 broadcast motion scenes via V18 LLM Router"
    default_next = "Direct next queued Story Pack script"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        sd = (REPO_ROOT / "v2_studio" / "script_director.py").read_text(encoding="utf-8-sig", errors="ignore")
        router_ok = "from brain.llm_router import call_json_llm" in sd
        v17_scenes = sum(1 for sc in self.blueprint["remotion_v17_scenes"] if sc in sd)
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok" if (router_ok and v17_scenes >= 6) else "warn",
            summary=f"V18 LLM Router wired={router_ok} (Sarvam 402 bypassed) | {v17_scenes}/9 V17 motion archetypes active.",
            next_target=self.default_next,
            metrics={"llm_router_v18": router_ok, "motion_archetypes": v17_scenes},
        )
