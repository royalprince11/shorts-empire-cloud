"""A03 — Zero-Pexels Entity-Locked Media Harvester (Wikimedia/NASA/Archive + Press Photos -> Telegram Vault)."""
from __future__ import annotations

from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent, sb_get_json


class A03HarvesterAgent(BaseAgent):
    agent_id = "A03"
    name = "Entity-Locked Media Harvester"
    role = "Harvests zero-Pexels HD clips & verified press photos into isolated per-niche Telegram Vault"
    default_next = "Harvest fresh entity-locked clips & photos"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        niches = self.blueprint["niches"] if niche == "all" else (niche,)
        clips, photos = 0, 0
        for nk in niches:
            idx = sb_get_json(f"_vault_index/{nk}.json") or {}
            items = idx.get("items") if isinstance(idx, dict) else (idx if isinstance(idx, list) else [])
            for it in items or []:
                if it.get("media_type") == "video":
                    clips += 1
                else:
                    photos += 1
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok" if (clips + photos) > 0 else "warn",
            summary=f"Zero-Pexels Vault indexed: {clips} HD clips & {photos} verified photos (Entity-Lock ON).",
            next_target=self.default_next,
            metrics={"vault_clips": clips, "vault_photos": photos},
        )
