"""
V14.0 Per-Niche Organized Story-Pack Archivist & Urgency-Based Smart Auto-Scheduler.
Stores structured, ready-to-render Story Packs in Supabase Storage (_story_packs/{niche}.json)
while actual HD clips, 720p screenshots & verified photos live in Telegram Unlimited Vault.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx

IST = timezone(timedelta(hours=5, minutes=30))

ALL_NICHES = (
    "breaking_news",
    "cricket_sports",
    "finance_business",
    "tech_ai",
    "india_geopolitics",
    "science_mystery",
    "history_untold",
)

# Data-backed Indian audience prime windows (HH, MM) in IST per niche
NICHE_PRIME_WINDOWS_IST: Dict[str, List[Tuple[int, int]]] = {
    "tech_ai": [(12, 30), (19, 30), (21, 30)],
    "finance_business": [(12, 30), (19, 30), (21, 0)],
    "cricket_sports": [(18, 30), (21, 0), (13, 0)],
    "india_geopolitics": [(10, 0), (20, 30), (16, 0)],
    "breaking_news": [(10, 0), (16, 0), (20, 30)],
    "science_mystery": [(10, 30), (18, 0), (21, 30)],
    "history_untold": [(10, 30), (18, 0), (21, 0)],
}


def _sb_cfg() -> Tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    return url, key


def _sb_get_json(obj_path: str) -> Any:
    url, key = _sb_cfg()
    if not url or not key:
        return None
    try:
        r = httpx.get(
            f"{url}/storage/v1/object/shorts-vault/{obj_path}?t={int(datetime.now().timestamp())}",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=10.0,
        )
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return None


def _sb_put_json(obj_path: str, payload: Any) -> bool:
    url, key = _sb_cfg()
    if not url or not key:
        return False
    try:
        r = httpx.post(
            f"{url}/storage/v1/object/shorts-vault/{obj_path}",
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "x-upsert": "true",
            },
            content=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            timeout=12.0,
        )
        return r.status_code in (200, 201)
    except Exception:
        return False


def clean_niche(niche: str) -> str:
    n = re.sub(r"[^a-z0-9_]", "", str(niche or "breaking_news").lower())
    return n if n in ALL_NICHES else "breaking_news"


def _packs_path(niche: str) -> str:
    return f"_story_packs/{clean_niche(niche)}.json"


def make_pack_id(niche: str, topic: str) -> str:
    h = hashlib.sha1(f"{clean_niche(niche)}::{re.sub(r'[^a-z0-9]', '', str(topic).lower())[:60]}".encode("utf-8")).hexdigest()[:8]
    return f"pk_{clean_niche(niche)[:4]}_{h}"


def compute_smart_slot_ist(
    niche: str,
    urgency: str = "prime",
    existing_slots_iso: Optional[List[str]] = None,
    now_ist: Optional[datetime] = None,
) -> str:
    """
    Urgency-based Smart Auto-Scheduler:
    - 'breaking' -> Urgent 60-minute first-mover slot (avoids collisions within 35 min)
    - 'prime' / 'evergreen' -> Next clash-free niche prime IST window
    """
    nk = clean_niche(niche)
    now = now_ist or datetime.now(IST)
    taken: List[datetime] = []
    for s in (existing_slots_iso or []):
        try:
            dt = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=IST)
            else:
                dt = dt.astimezone(IST)
            taken.append(dt)
        except Exception:
            continue

    def _clashes(cand: datetime) -> bool:
        return any(abs((cand - t).total_seconds()) < 35 * 60 for t in taken)

    if str(urgency or "").lower() == "breaking":
        cand = (now + timedelta(minutes=60)).replace(second=0, microsecond=0)
        for _ in range(8):
            if not _clashes(cand):
                return cand.isoformat(timespec="seconds")
            cand += timedelta(minutes=45)
        return cand.isoformat(timespec="seconds")

    windows = NICHE_PRIME_WINDOWS_IST.get(nk, [(10, 0), (16, 0), (20, 30)])
    for day_offset in range(0, 5):
        day_base = (now + timedelta(days=day_offset)).replace(second=0, microsecond=0)
        for hh, mm in sorted(windows):
            cand = day_base.replace(hour=hh, minute=mm)
            if cand <= now + timedelta(minutes=30):
                continue
            if not _clashes(cand):
                return cand.isoformat(timespec="seconds")
    return (now + timedelta(hours=3)).replace(second=0, microsecond=0).isoformat(timespec="seconds")


def load_story_packs(niche: str) -> List[Dict[str, Any]]:
    data = _sb_get_json(_packs_path(niche))
    if isinstance(data, dict) and isinstance(data.get("packs"), list):
        return [p for p in data["packs"] if isinstance(p, dict) and p.get("pack_id")]
    return []


def save_story_packs(niche: str, packs: List[Dict[str, Any]]) -> bool:
    nk = clean_niche(niche)
    now = datetime.now(IST)
    pruned: List[Dict[str, Any]] = []
    for p in packs:
        st = str(p.get("status") or "ready")
        created_s = str(p.get("created_at") or "")
        if st == "ready" and created_s:
            try:
                cdt = datetime.fromisoformat(created_s.replace("Z", "+00:00"))
                if cdt.tzinfo is None:
                    cdt = cdt.replace(tzinfo=IST)
                age_h = (now - cdt.astimezone(IST)).total_seconds() / 3600.0
                max_h = 24.0 if str(p.get("urgency") or "") == "breaking" else 72.0
                if age_h > max_h:
                    p = {**p, "status": "expired"}
            except Exception:
                pass
        pruned.append(p)
    pruned = pruned[-40:]
    ready_cnt = sum(1 for x in pruned if x.get("status") == "ready")
    return _sb_put_json(
        _packs_path(nk),
        {
            "niche": nk,
            "total_packs": len(pruned),
            "ready_packs": ready_cnt,
            "updated_at": now.isoformat(timespec="seconds"),
            "packs": pruned,
        },
    )


def upsert_story_pack(niche: str, pack: Dict[str, Any]) -> Dict[str, Any]:
    nk = clean_niche(niche)
    packs = load_story_packs(nk)
    pid = str(pack.get("pack_id") or make_pack_id(nk, str(pack.get("topic") or "story")))
    existing_slots = [str(x.get("scheduled_slot_ist") or "") for x in packs if x.get("status") == "ready" and x.get("pack_id") != pid]
    if not pack.get("scheduled_slot_ist"):
        pack["scheduled_slot_ist"] = compute_smart_slot_ist(nk, urgency=str(pack.get("urgency") or "prime"), existing_slots_iso=existing_slots)
    pack["pack_id"] = pid
    pack["niche"] = nk
    pack.setdefault("status", "ready")
    pack.setdefault("created_at", datetime.now(IST).isoformat(timespec="seconds"))
    pack["updated_at"] = datetime.now(IST).isoformat(timespec="seconds")

    packs = [x for x in packs if x.get("pack_id") != pid]
    packs.append(pack)
    save_story_packs(nk, packs)
    return pack


def _toks(text: str) -> Set[str]:
    stop = {"the", "and", "for", "with", "from", "that", "this", "into", "over", "india", "indian", "news", "video", "short"}
    return {t for t in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()) if t not in stop}


def pick_best_ready_pack(niche: str, topic_hint: str = "") -> Optional[Dict[str, Any]]:
    """
    Pick the highest-value ready Story Pack for THIS niche.
    - If topic_hint is given (e.g. user requested a specific topic), return ONLY a pack matching >=2 concrete keywords.
    - If topic_hint is empty (autopilot), return the highest-urgency / highest-score ready pack!
    """
    ready = [p for p in load_story_packs(niche) if p.get("status") == "ready"]
    if not ready:
        return None
    if topic_hint and len(topic_hint.strip()) >= 5:
        ht = _toks(topic_hint)
        best: Optional[Tuple[int, Dict[str, Any]]] = None
        for p in ready:
            pt = _toks(f"{p.get('topic', '')} {' '.join(p.get('tags') or [])}")
            ov = len(ht & pt)
            if ov >= 2 and (best is None or ov > best[0]):
                best = (ov, p)
        return best[1] if best else None

    def _rank(p: Dict[str, Any]) -> Tuple[int, float, int]:
        urg = 2 if p.get("urgency") == "breaking" else (1 if p.get("urgency") == "prime" else 0)
        sc = float(p.get("trend_score") or 70.0)
        media_n = len(p.get("vault_clips") or []) * 2 + len(p.get("vault_screenshots") or []) + len(p.get("vault_photos") or [])
        return (urg, sc, media_n)

    ready.sort(key=_rank, reverse=True)
    return ready[0]


def mark_pack_used(niche: str, pack_id: str) -> bool:
    if not pack_id:
        return False
    nk = clean_niche(niche)
    packs = load_story_packs(nk)
    changed = False
    for p in packs:
        if p.get("pack_id") == pack_id:
            p["status"] = "used"
            p["used_at"] = datetime.now(IST).isoformat(timespec="seconds")
            changed = True
    if changed:
        save_story_packs(nk, packs)
    return changed
