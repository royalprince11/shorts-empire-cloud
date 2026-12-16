"""A04 — Vision & Entity-Lock Gatekeeper (blocks wrong people, BBC TWO logos, CFP sports & gibberish AI text)."""
from __future__ import annotations

from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent
from agents.project_context import REPO_ROOT


class A04VisionGateAgent(BaseAgent):
    agent_id = "A04"
    name = "Vision & Entity-Lock Gate"
    role = "Rejects wrong celebrities, TV channel logos (BBC TWO), CFP leaks, watermarks & blurry ceilings"
    default_next = "Gate incoming Vault & web media"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        tv = (REPO_ROOT / "brain" / "telegram_vault.py").read_text(encoding="utf-8-sig", errors="ignore")
        ve = (REPO_ROOT / "v2_studio" / "visual_engine.py").read_text(encoding="utf-8-sig", errors="ignore")
        entity_lock = "entity_hint" in tv and "entity_hint=entity" in ve
        vault_vg = "_gemini_vision_accepts(_raw_vp" in ve
        junk_guard = "BBC TWO" in ve
        all_ok = entity_lock and vault_vg and junk_guard
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok" if all_ok else "warn",
            summary=f"Entity-Lock={entity_lock} | Vault VisionGate={vault_vg} | Junk Blocker={junk_guard}.",
            next_target=self.default_next,
            metrics={"entity_lock": entity_lock, "vault_vision_gate": vault_vg, "junk_guard": junk_guard},
        )
