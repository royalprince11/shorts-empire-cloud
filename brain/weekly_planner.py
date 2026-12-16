"""
Shorts Empire V16.0 — Autonomous 7-Day Weekly Content Planner
Builds & persists a transparent 7-day publishing plan across all 7 niches from
live hourly intel + verified Story Packs (`shorts-vault/_state/weekly_plan.json`).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

import httpx

IST = timezone(timedelta(hours=5, minutes=30))
ALL_NICHES = (
    "tech_ai", "finance_business", "cricket_sports",
    "india_geopolitics", "science_mystery", "history_untold", "breaking_news",
)
NICHE_SLOTS = {
    "breaking_news": "09:30 AM IST",
    "finance_business": "12:00 PM IST",
    "tech_ai": "02:30 PM IST",
    "cricket_sports": "05:30 PM IST",
    "india_geopolitics": "07:30 PM IST",
    "science_mystery": "08:30 PM IST",
    "history_untold": "09:30 PM IST",
}
FALLBACK_THEMES = {
    "tech_ai": ["AI chip architecture breakthrough", "Next-gen smartphone battery physics", "Cybersecurity zero-day defense", "Autonomous robotics factory shift", "Cloud AI vs local edge models", "Quantum encryption timeline", "Open-source AI model disruption"],
    "finance_business": ["RBI gold & forex strategy", "UPI global expansion economics", "Indian IPO boom valuation check", "Semiconductor supply chain in India", "EV battery manufacturing economics", "Credit card & fintech shift in India", "Global oil price impact on rupee"],
    "cricket_sports": ["Fast bowling yorker biomechanics", "Spin drift & Magnus effect physics", "IPL auction analytics strategy", "DRS ball-tracking radar accuracy", "Modern powerplay strike-rate shift", "Test vs T20 batting trigger mechanics", "Death-overs field placement science"],
    "india_geopolitics": ["BrahMos supersonic Mach 3 engineering", "India semiconductor corridor diplomacy", "Malacca Strait naval choke point", "IMEC trade corridor map breakdown", "Indigenous fighter jet engine tech", "Himalayan border infra tunnels", "India-Middle East energy security"],
    "science_mystery": ["ISRO Gaganyaan human spaceflight", "Deep-sea hydrothermal vent life", "Solar storm impact on satellites", "James Webb distant exoplanet clues", "Nuclear fusion magnetic containment", "Antarctic subglacial lake discovery", "Asteroid mining rare-earth economics"],
    "history_untold": ["Chola naval expedition logistics", "Indus Valley urban drainage engineering", "Ancient Indian wootz steel metallurgy", "Nalanda university knowledge network", "Maratha naval forts architecture", "Silk Road Indian textile dominance", "Vijayanagara hydraulic canal engineering"],
    "breaking_news": ["Top verified Indian policy shift", "Major tech regulation update", "High-impact infrastructure milestone", "National sports headline breakdown", "Key economic indicator release", "Global market ripple on India", "Viral verified public-interest story"],
}


def _sb_cfg() -> tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    return url, key


def _sb_get(path: str) -> Any:
    u, k = _sb_cfg()
    if not (u and k):
        return None
    try:
        r = httpx.get(f"{u}/storage/v1/object/shorts-vault/{path}", headers={"apikey": k, "Authorization": f"Bearer {k}"}, timeout=8.0)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


def _sb_put(path: str, payload: Any) -> bool:
    u, k = _sb_cfg()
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


def build_weekly_plan() -> Dict[str, Any]:
    now = datetime.now(IST)
    intel = _sb_get("_state/intel_feed.json") or {}
    stories = intel.get("stories") or intel.get("clusters") or []
    by_niche_intel: Dict[str, List[Dict[str, Any]]] = {nk: [] for nk in ALL_NICHES}
    for st in stories:
        nk = str(st.get("niche") or "").strip().lower()
        if nk in by_niche_intel:
            by_niche_intel[nk].append(st)

    by_niche_packs: Dict[str, List[Dict[str, Any]]] = {}
    for nk in ALL_NICHES:
        pk = _sb_get(f"_story_packs/{nk}.json") or {}
        by_niche_packs[nk] = [p for p in (pk.get("packs") or []) if isinstance(p, dict) and p.get("status") != "dropped"]

    days: List[Dict[str, Any]] = []
    total_items = 0
    for d_off in range(7):
        dt = now + timedelta(days=d_off)
        day_label = "Today" if d_off == 0 else ("Tomorrow" if d_off == 1 else dt.strftime("%a, %d %b"))
        iso_date = dt.strftime("%Y-%m-%d")
        slots: List[Dict[str, Any]] = []
        for nk in ALL_NICHES:
            packs = by_niche_packs.get(nk) or []
            intel_list = by_niche_intel.get(nk) or []
            if d_off < len(packs):
                p = packs[d_off]
                slots.append({
                    "date": iso_date,
                    "day_label": day_label,
                    "slot_ist": NICHE_SLOTS.get(nk, "06:00 PM IST"),
                    "niche": nk,
                    "topic": str(p.get("topic") or "")[:130],
                    "reason": f"Live Story Pack (Score {p.get('trend_score', 85)}, {p.get('urgency', 'prime')})",
                    "clips_count": len(p.get("vault_clips") or []),
                    "photos_count": len(p.get("vault_photos") or []),
                    "pack_id": str(p.get("pack_id") or ""),
                    "status": str(p.get("status") or "ready"),
                })
            elif d_off < len(intel_list):
                st = intel_list[d_off]
                slots.append({
                    "date": iso_date,
                    "day_label": day_label,
                    "slot_ist": NICHE_SLOTS.get(nk, "06:00 PM IST"),
                    "niche": nk,
                    "topic": str(st.get("title") or "")[:130],
                    "reason": f"Trending Intel (Heat {st.get('heat_score', 75)})",
                    "clips_count": 0,
                    "photos_count": len(st.get("image_urls") or []),
                    "pack_id": "",
                    "status": "planned",
                })
            else:
                fb = FALLBACK_THEMES[nk][d_off % len(FALLBACK_THEMES[nk])]
                slots.append({
                    "date": iso_date,
                    "day_label": day_label,
                    "slot_ist": NICHE_SLOTS.get(nk, "06:00 PM IST"),
                    "niche": nk,
                    "topic": fb,
                    "reason": "Evergreen High-Retention Motion Explainer Slot",
                    "clips_count": 0,
                    "photos_count": 0,
                    "pack_id": "",
                    "status": "planned",
                })
            total_items += 1
        days.append({"date": iso_date, "day_label": day_label, "slots": slots})

    plan = {
        "version": "v16.0",
        "generated_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
        "total_slots": total_items,
        "days": days,
    }
    ok = _sb_put("_state/weekly_plan.json", plan)
    try:
        from brain.agent_ledger import record_agent_event
        record_agent_event(
            "S00",
            f"Published 7-Day Weekly Content Plan ({total_items} slots across 7 niches).",
            status="ok" if ok else "warn",
            niche="all",
            next_target="Monitor active renders & next hourly scout",
            metrics={"weekly_slots": total_items},
        )
    except Exception:
        pass
    print(f"[WeeklyPlanner-V16] Generated 7-day plan ({total_items} slots) | Supabase={ok}")
    return plan


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Shorts Empire V16.0 Autonomous 7-Day Weekly Planner")
    ap.add_argument("--refresh", action="store_true", help="Build and upload fresh 7-day plan")
    args = ap.parse_args()
    if args.refresh or True:
        build_weekly_plan()


if __name__ == "__main__":
    main()
