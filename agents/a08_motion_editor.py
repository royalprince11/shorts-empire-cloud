"""A08 — Broadcast Motion-Graphics Editor (Remotion V17 MotionScenePack + Smart Semantic Router)."""
from __future__ import annotations

from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent
from agents.project_context import REPO_ROOT


class A08MotionEditorAgent(BaseAgent):
    agent_id = "A08"
    name = "Broadcast Motion-Graphics Editor"
    role = "Renders 1080x1920 Remotion Shorts using V17 MotionScenePack (WorldClock, Calendar, Radar, Nations, TrueChart, 3D Editorial)"
    default_next = "Render next queued Short with V17 MotionScenePack"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        pack_p = REPO_ROOT / "engines" / "remotion_studio" / "src" / "scenes" / "MotionScenePack.tsx"
        comp_p = REPO_ROOT / "engines" / "remotion_studio" / "src" / "V2StudioComposition.tsx"
        has_pack = pack_p.is_file()
        comp_txt = comp_p.read_text(encoding="utf-8-sig", errors="ignore") if comp_p.is_file() else ""
        mounted = sum(1 for c in ("WorldClockScene", "CalendarBlocksScene", "RadarCrossSectionScene", "NationNodesScene", "TrueChartScene", "EditorialHighlightScene") if c in comp_txt)
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok" if (has_pack and mounted == 6) else "warn",
            summary=f"V17 MotionScenePack={'READY' if has_pack else 'MISSING'} | {mounted}/6 broadcast scenes mounted (Smart Router ON).",
            next_target=self.default_next,
            metrics={"motion_pack": has_pack, "mounted_scenes": mounted},
        )
