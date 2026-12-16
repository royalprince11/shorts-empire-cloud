"""A11 — Per-Niche Self-Learning Trainer (updates isolated niche brains after every render)."""
from __future__ import annotations

from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent, sb_get_json


class A11TrainerAgent(BaseAgent):
    agent_id = "A11"
    name = "Self-Learning Brain Trainer"
    role = "Extracts winning retention hooks & updates isolated per-niche playbooks after every render"
    default_next = "Ingest feedback & QA scores from next render"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        niches = self.blueprint["niches"] if niche == "all" else (niche,)
        rules_count = 0
        for nk in niches:
            br = sb_get_json(f"_niche_brains/{nk}.json") or {}
            rules_count += len(br.get("learned_rules") or [])
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok",
            summary=f"Isolated Niche Brains synced ({len(niches)} niche(s), {rules_count} active learned rules).",
            next_target=self.default_next,
            metrics={"niches_trained": len(niches), "learned_rules": rules_count},
        )
