"""A10 — Autopilot Dispatcher & Permanent Telegram Video Archiver."""
from __future__ import annotations

from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent, sb_get_json


class A10DispatcherAgent(BaseAgent):
    agent_id = "A10"
    name = "Autopilot Dispatcher & Archiver"
    role = "Dispatches due Story Packs, handles Telegram Beat 1-8 edits & locks every MP4 in Permanent Telegram Archive"
    default_next = "Drain queue & permanently backup videos to Telegram Storage"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        if mode == "archive":
            from brain.video_archive import sync_all_supabase_videos
            res = sync_all_supabase_videos(backup_to_telegram=True, max_tg_uploads=5)
            total = int(res.get("total") or 0)
            tg_tot = int(res.get("tg_total") or 0)
        else:
            arc = (context or {}).get("master_archive") or sb_get_json(self.blueprint["supabase_state_paths"]["master_archive"]) or {}
            total = int(arc.get("total_count") or len(arc.get("videos") or []))
            tg_tot = int(arc.get("telegram_backed_up_count") or 0)
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok" if total > 0 else "warn",
            summary=f"Master Video Archive={total} MP4s (zero 25 cap) | Telegram Permanent Backups={tg_tot}/{total}.",
            next_target=self.default_next,
            metrics={"total_videos": total, "telegram_permanent": tg_tot},
        )
