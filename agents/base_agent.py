"""Base contract for all 12 specialist agents + S00 Super-Agent."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import httpx

from agents.project_context import PROJECT_BLUEPRINT


def sb_cfg() -> tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    return url, key


def sb_get_json(path: str) -> Optional[Any]:
    u, k = sb_cfg()
    if not (u and k):
        return None
    try:
        r = httpx.get(
            f"{u}/storage/v1/object/shorts-vault/{path}",
            headers={"apikey": k, "Authorization": f"Bearer {k}"},
            timeout=8.0,
        )
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


def sb_put_json(path: str, payload: Any) -> bool:
    u, k = sb_cfg()
    if not (u and k):
        return False
    try:
        r = httpx.post(
            f"{u}/storage/v1/object/shorts-vault/{path}",
            headers={"apikey": k, "Authorization": f"Bearer {k}", "Content-Type": "application/json", "x-upsert": "true"},
            content=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            timeout=10.0,
        )
        return r.status_code in (200, 201)
    except Exception:
        return False


@dataclass
class AgentResult:
    agent_id: str
    agent_name: str
    niche: str
    status: str  # ok | warn | error
    summary: str
    next_target: str
    metrics: Dict[str, Any] = field(default_factory=dict)
    elapsed_ms: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "niche": self.niche,
            "status": self.status,
            "summary": self.summary,
            "next_target": self.next_target,
            "metrics": self.metrics,
            "elapsed_ms": self.elapsed_ms,
        }


class BaseAgent:
    agent_id: str = "A00"
    name: str = "Base Agent"
    role: str = "Autonomous Specialist"
    default_next: str = "Await next hourly cycle"

    def __init__(self) -> None:
        self.blueprint = PROJECT_BLUEPRINT

    def _emit(self, niche: str, status: str, summary: str, next_target: str = "", metrics: Optional[Dict[str, Any]] = None) -> None:
        try:
            from brain.agent_ledger import record_agent_event
            record_agent_event(
                self.agent_id,
                summary,
                status=status,
                niche=niche,
                metrics=metrics or {},
                next_target=next_target or self.default_next,
            )
        except Exception:
            pass

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        raise NotImplementedError

    def run(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None, emit_ledger: bool = True) -> AgentResult:
        t0 = time.time()
        try:
            res = self.execute(niche=niche, mode=mode, context=context or {})
            res.elapsed_ms = int((time.time() - t0) * 1000)
            if emit_ledger:
                self._emit(niche, res.status, res.summary, res.next_target, res.metrics)
            return res
        except Exception as exc:
            ms = int((time.time() - t0) * 1000)
            res = AgentResult(
                agent_id=self.agent_id,
                agent_name=self.name,
                niche=niche,
                status="error",
                summary=f"Error: {str(exc)[:180]}",
                next_target="Retry on next cycle",
                elapsed_ms=ms,
            )
            if emit_ledger:
                self._emit(niche, "error", res.summary, res.next_target)
            return res
