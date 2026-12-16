"""
Shorts Empire V16.0 — Real-Time Per-Niche 12-Agent + Super-Agent Ledger
Tracks global + per-niche live state (`running`/`ok`/`warn`/`error`), exact timestamps,
what each agent just finished, its next target, proof metrics, and currently rendering video.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = Path(__file__).resolve().parent.parent

ALL_NICHES = (
    "tech_ai", "finance_business", "cricket_sports",
    "india_geopolitics", "science_mystery", "history_untold", "breaking_news",
)

AGENT_CATALOG: List[Dict[str, str]] = [
    {"id": "S00", "name": "Super-Agent Chief Director", "role": "Orchestrates all 12 niche agents, weekly plan & final quality lock", "default_next": "Supervise next hourly cycle & active video"},
    {"id": "A01", "name": "Radar & Trend Scout", "role": "Scans 85+ Indian & global RSS/HN feeds every hour", "default_next": "Next hourly :00 trend scan"},
    {"id": "A02", "name": "Niche Strategist", "role": "Picks no-repeat viral topics & 7-day weekly plan per niche", "default_next": "Refresh weekly topic calendar"},
    {"id": "A03", "name": "Media & Clip Harvester", "role": "Harvests fresh HD clips & photos into Telegram Vault", "default_next": "Harvest fresh B-roll for top stories"},
    {"id": "A04", "name": "Vision & Watermark Gate", "role": "Filters out watermarks, talking heads & mismatched visuals", "default_next": "Verify incoming media batch"},
    {"id": "A05", "name": "Hook & Script Director", "role": "Writes 7-8 beat Hinglish scripts + V16 motion blueprints", "default_next": "Await next queued render"},
    {"id": "A06", "name": "Stage-2 Fact Critic", "role": "Verifies dates, numbers, acronyms & complete endings", "default_next": "Audit next draft script"},
    {"id": "A07", "name": "Google Neural Voice", "role": "Synthesizes crisp 1-shot Devanagari Indian male audio", "default_next": "Voice next approved script"},
    {"id": "A08", "name": "Motion-Graphics Editor", "role": "Renders TrajectorySim, Speedometer, FlowBlueprint & Remotion MP4", "default_next": "Render next Story Pack"},
    {"id": "A09", "name": "SuperAgent Visual QA", "role": "Audits every beat frame & heals weak visuals without black cards", "default_next": "QA next pre-render sheet"},
    {"id": "A10", "name": "Autopilot Dispatcher", "role": "Auto-dispatches due Story Packs & drains render queue", "default_next": "Check due slots at next :00"},
    {"id": "A11", "name": "Self-Learning Trainer", "role": "Extracts winning rules & updates per-niche brains", "default_next": "Learn from next completed render"},
    {"id": "A12", "name": "Growth & Health Monitor", "role": "Syncs YouTube/Instagram views, Part-2 triggers & API health", "default_next": "Sync analytics at next hourly run"},
]
AGENT_MAP = {a["id"]: a for a in AGENT_CATALOG}


def _ist_str() -> str:
    return datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")


def _sb_cfg() -> tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    return url, key


def _blank_agents_map() -> Dict[str, Dict[str, Any]]:
    out = {}
    for a in AGENT_CATALOG:
        out[a["id"]] = {
            "id": a["id"],
            "name": a["name"],
            "role": a["role"],
            "status": "idle",
            "last_run_ist": "",
            "last_niche": "all",
            "last_summary": "Ready for next autonomous cycle.",
            "next_target": a["default_next"],
            "runs_count": 0,
            "metrics": {},
        }
    return out


def _default_state() -> Dict[str, Any]:
    return {
        "version": "v16.0",
        "updated_at": _ist_str(),
        "last_hourly_cycle_ist": "",
        "active_render": None,
        "agents": _blank_agents_map(),
        "by_niche": {nk: _blank_agents_map() for nk in ALL_NICHES},
        "events": [],
    }


def load_agent_feed() -> Dict[str, Any]:
    base = _default_state()
    sb_url, sb_key = _sb_cfg()
    if sb_url and sb_key:
        try:
            r = httpx.get(
                f"{sb_url}/storage/v1/object/shorts-vault/_state/agent_activity_feed.json",
                headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
                timeout=8.0,
            )
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict):
                    for aid, ainfo in (data.get("agents") or {}).items():
                        if aid in base["agents"] and isinstance(ainfo, dict):
                            base["agents"][aid] = {**base["agents"][aid], **ainfo}
                    raw_bn = data.get("by_niche") or {}
                    for nk in ALL_NICHES:
                        if isinstance(raw_bn.get(nk), dict):
                            for aid, ainfo in raw_bn[nk].items():
                                if aid in base["by_niche"][nk] and isinstance(ainfo, dict):
                                    base["by_niche"][nk][aid] = {**base["by_niche"][nk][aid], **ainfo}
                    base["events"] = list(data.get("events") or [])[:100]
                    base["last_hourly_cycle_ist"] = str(data.get("last_hourly_cycle_ist") or "")
                    base["active_render"] = data.get("active_render")
                    base["updated_at"] = str(data.get("updated_at") or base["updated_at"])
        except Exception:
            pass
    return base


def record_agent_event(
    agent_id: str,
    summary: str,
    status: str = "ok",
    niche: str = "all",
    metrics: Optional[Dict[str, Any]] = None,
    mark_hourly: bool = False,
    next_target: str = "",
    active_stage: str = "",
    active_topic: str = "",
) -> bool:
    try:
        aid = str(agent_id or "A01").upper()
        meta = AGENT_MAP.get(aid, {"id": aid, "name": aid, "role": "Autonomous Agent", "default_next": "Await next cycle"})
        nk = str(niche or "all").strip().lower()
        now_ist = _ist_str()
        state = load_agent_feed()

        def _upd(slot: Dict[str, Any]) -> Dict[str, Any]:
            slot.update({
                "id": aid,
                "name": meta["name"],
                "role": meta["role"],
                "status": status,
                "last_run_ist": now_ist,
                "last_niche": nk,
                "last_summary": str(summary or "")[:240],
                "next_target": (next_target or meta.get("default_next") or "Await next cycle")[:140],
                "runs_count": int(slot.get("runs_count") or 0) + (0 if status == "running" else 1),
                "metrics": metrics or slot.get("metrics") or {},
            })
            return slot

        state["agents"][aid] = _upd(state["agents"].get(aid, {"runs_count": 0}))
        if nk in state["by_niche"]:
            state["by_niche"][nk][aid] = _upd(state["by_niche"][nk].get(aid, {"runs_count": 0}))
        elif nk == "all":
            for _n in ALL_NICHES:
                state["by_niche"][_n][aid] = _upd(state["by_niche"][_n].get(aid, {"runs_count": 0}))

        if active_stage:
            if active_stage.lower() == "completed":
                state["active_render"] = None
            else:
                state["active_render"] = {
                    "niche": nk,
                    "topic": str(active_topic or "")[:140],
                    "stage": active_stage,
                    "agent_id": aid,
                    "agent_name": meta["name"],
                    "updated_ist": now_ist,
                    "ts_unix": int(time.time()),
                }

        ev = {
            "ts_ist": now_ist,
            "ts_unix": int(time.time()),
            "agent_id": aid,
            "agent_name": meta["name"],
            "niche": nk,
            "status": status,
            "summary": str(summary or "")[:240],
            "next_target": (next_target or meta.get("default_next") or "")[:120],
            "metrics": metrics or {},
        }
        state["events"] = ([ev] + list(state.get("events") or []))[:100]
        state["updated_at"] = now_ist
        if mark_hourly:
            state["last_hourly_cycle_ist"] = now_ist

        sb_url, sb_key = _sb_cfg()
        if not (sb_url and sb_key):
            return False
        raw = json.dumps(state, ensure_ascii=False).encode("utf-8")
        r = httpx.post(
            f"{sb_url}/storage/v1/object/shorts-vault/_state/agent_activity_feed.json",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json", "x-upsert": "true"},
            content=raw,
            timeout=10.0,
        )
        return r.status_code in (200, 201)
    except Exception as exc:
        print(f"[AgentLedger WARN] {exc}")
        return False
