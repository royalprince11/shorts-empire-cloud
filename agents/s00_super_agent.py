"""
S00 — Super-Agent Chief Director & Modular 12-Agent Orchestrator
Usage:
  python -m agents.s00_super_agent --mode audit --niche all
  python -m agents.s00_super_agent --mode full --niche all
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Type

from agents.a01_radar import A01RadarAgent
from agents.a02_strategist import A02StrategistAgent
from agents.a03_harvester import A03HarvesterAgent
from agents.a04_vision_gate import A04VisionGateAgent
from agents.a05_script_director import A05ScriptDirectorAgent
from agents.a06_fact_critic import A06FactCriticAgent
from agents.a07_voice_engine import A07VoiceEngineAgent
from agents.a08_motion_editor import A08MotionEditorAgent
from agents.a09_visual_qa import A09VisualQAAgent
from agents.a10_dispatcher import A10DispatcherAgent
from agents.a11_trainer import A11TrainerAgent
from agents.a12_growth_monitor import A12GrowthMonitorAgent
from agents.base_agent import AgentResult, BaseAgent, sb_get_json, sb_put_json
from agents.project_context import PROJECT_BLUEPRINT

IST = timezone(timedelta(hours=5, minutes=30))

AGENT_REGISTRY: List[Type[BaseAgent]] = [
    A01RadarAgent,
    A02StrategistAgent,
    A03HarvesterAgent,
    A04VisionGateAgent,
    A05ScriptDirectorAgent,
    A06FactCriticAgent,
    A07VoiceEngineAgent,
    A08MotionEditorAgent,
    A09VisualQAAgent,
    A10DispatcherAgent,
    A11TrainerAgent,
    A12GrowthMonitorAgent,
]


class S00SuperAgent(BaseAgent):
    agent_id = "S00"
    name = "Super-Agent Chief Director"
    role = "Orchestrates all 12 dedicated niche specialist modules with full project blueprint awareness"
    default_next = "Supervise next hourly :00 cycle & active renders"

    def orchestrate(self, niche: str = "all", mode: str = "audit") -> Dict[str, Any]:
        # Pre-load shared cloud states once so all 12 agents run fast with zero redundant calls
        shared_ctx = {
            "intel": sb_get_json(PROJECT_BLUEPRINT["supabase_state_paths"]["intel_feed"]) or {},
            "weekly_plan": sb_get_json(PROJECT_BLUEPRINT["supabase_state_paths"]["weekly_plan"]) or {},
            "master_archive": sb_get_json(PROJECT_BLUEPRINT["supabase_state_paths"]["master_archive"]) or {},
        }
        results: List[Dict[str, Any]] = []
        ok_cnt = 0
        for cls in AGENT_REGISTRY:
            agent = cls()
            ag_mode = "plan" if (mode == "full" and agent.agent_id == "A02") else ("archive" if (mode == "full" and agent.agent_id == "A10") else mode)
            res: AgentResult = agent.run(niche=niche, mode=ag_mode, context=shared_ctx, emit_ledger=True)
            results.append(res.to_dict())
            if res.status == "ok":
                ok_cnt += 1

        summary = f"Super-Agent orchestrated 12/12 modular agents ({ok_cnt}/12 OK) for niche='{niche}' [mode={mode}]."
        self._emit(
            niche,
            "ok" if ok_cnt >= 10 else "warn",
            summary,
            self.default_next,
            metrics={"agents_ok": ok_cnt, "agents_total": len(results), "mode": mode},
        )
        report = {
            "version": PROJECT_BLUEPRINT["version"],
            "updated_ist": datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST"),
            "niche": niche,
            "mode": mode,
            "ok_count": ok_cnt,
            "total_agents": len(results),
            "blueprint": PROJECT_BLUEPRINT,
            "agents": results,
        }
        sb_put_json(PROJECT_BLUEPRINT["supabase_state_paths"]["blueprint_status"], report)
        return report


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Shorts Empire V18.1 — S00 Super-Agent & 12 Modular Agents")
    ap.add_argument("--mode", choices=("audit", "plan", "archive", "full"), default="audit")
    ap.add_argument("--niche", default="all")
    args = ap.parse_args()
    sup = S00SuperAgent()
    rep = sup.orchestrate(niche=args.niche, mode=args.mode)
    print(f"[S00-SuperAgent V18.1] {rep['ok_count']}/{rep['total_agents']} agents OK | niche={rep['niche']} | mode={rep['mode']}")
    for a in rep["agents"]:
        print(f"  [{a['agent_id']}] {a['status'].upper():4s} | {a['name']}: {a['summary']}")


if __name__ == "__main__":
    main()
