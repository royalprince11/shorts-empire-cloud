"""
V12.0 Cloud Autopilot Daemon:
1. --drain-queue: Dispatches the next queued multi-video batch item when no other render run is active.
2. --remind-pending: Sends Telegram approval reminders (with inline buttons) for drafts pending >= 2.5h.
Zero LLM credits, lightweight httpx-only execution.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))
QUEUE_PATH = "_state/tg_batch_queue.json"
REMINDERS_PATH = "_state/tg_reminders_sent.json"
INPUT_MAP = {"action": "action", "niche": "niche", "topic": "topic", "style": "style", "cfg": "run_config_json", "cat": "custom_category"}


def _load_dotenv() -> None:
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        s = ln.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _sb_cfg() -> tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    return url, key


def _sb_storage_get_json(obj_path: str) -> Any:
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


def _sb_storage_put_json(obj_path: str, payload: Any) -> bool:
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


def _tg_send(text: str, reply_markup: Optional[Dict[str, Any]] = None) -> bool:
    tok = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not tok or not cid:
        return False
    body: Dict[str, Any] = {"chat_id": cid, "text": text}
    if reply_markup:
        body["reply_markup"] = reply_markup
    try:
        r = httpx.post(f"https://api.telegram.org/bot{tok}/sendMessage", json=body, timeout=12.0)
        return r.status_code == 200 and bool(r.json().get("ok"))
    except Exception:
        return False


def _gh_cfg() -> tuple[str, str, str]:
    tok = (
        (os.getenv("GH_PAT") or "").strip()
        or (os.getenv("GITHUB_PAT") or "").strip()
        or (os.getenv("GITHUB_TOKEN") or "").strip()
    )
    repo = (os.getenv("GITHUB_REPO") or os.getenv("GITHUB_REPOSITORY") or "royalprince11/Social-Media-Automation").strip()
    wf = (os.getenv("GITHUB_WORKFLOW_FILE") or "daily_shorts_autopilot.yml").strip()
    return tok, repo, wf


def _count_other_active_renders(gh_tok: str, repo: str, wf: str) -> int:
    if not gh_tok:
        return 0
    cur_run_id = str(os.getenv("GITHUB_RUN_ID") or "").strip()
    try:
        r = httpx.get(
            f"https://api.github.com/repos/{repo}/actions/workflows/{wf}/runs?per_page=10",
            headers={
                "Authorization": f"Bearer {gh_tok}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "ShortsEmpire-Daemon",
            },
            timeout=12.0,
        )
        if r.status_code != 200:
            return 0
        runs = r.json().get("workflow_runs") or []
        active = [
            x for x in runs
            if str(x.get("status") or "") in ("in_progress", "queued", "waiting")
            and str(x.get("id") or "") != cur_run_id
        ]
        return len(active)
    except Exception:
        return 0


def _dispatch_one(gh_tok: str, repo: str, wf: str, item: Dict[str, Any]) -> tuple[bool, str]:
    if not gh_tok:
        return False, "GH_PAT/GITHUB_TOKEN missing"
    niche = str(item.get("niche") or "tech_ai").strip()
    topic = str(item.get("topic") or "").strip()
    style = str(item.get("style") or "auto").strip()
    run_cfg = dict(item.get("runConfig") or {})
    run_cfg.setdefault("topic", topic)
    run_cfg.setdefault("force_duplicate", True)
    run_cfg.setdefault("trigger_source", "telegram_batch_queue")

    inputs: Dict[str, str] = {}
    if INPUT_MAP.get("action"):
        inputs[INPUT_MAP["action"]] = "auto_render"
    if INPUT_MAP.get("niche"):
        inputs[INPUT_MAP["niche"]] = niche
    if INPUT_MAP.get("topic"):
        inputs[INPUT_MAP["topic"]] = topic
    if INPUT_MAP.get("style"):
        inputs[INPUT_MAP["style"]] = style
    if INPUT_MAP.get("cat"):
        inputs[INPUT_MAP["cat"]] = niche
    if INPUT_MAP.get("cfg"):
        inputs[INPUT_MAP["cfg"]] = json.dumps(run_cfg, ensure_ascii=False)

    try:
        r = httpx.post(
            f"https://api.github.com/repos/{repo}/actions/workflows/{wf}/dispatches",
            headers={
                "Authorization": f"Bearer {gh_tok}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "User-Agent": "ShortsEmpire-Daemon",
            },
            json={"ref": "main", "inputs": inputs},
            timeout=15.0,
        )
        if r.status_code in (200, 201, 204):
            return True, "dispatched"
        return False, f"GH {r.status_code}: {r.text[:120]}"
    except Exception as exc:
        return False, str(exc)[:120]


def drain_batch_queue() -> Dict[str, Any]:
    data = _sb_storage_get_json(QUEUE_PATH) or {}
    items: List[Dict[str, Any]] = [x for x in (data.get("items") or []) if isinstance(x, dict) and x.get("topic")]
    if not items:
        print("[Daemon] Batch queue is empty.")
        return {"dispatched": False, "remaining": 0}

    gh_tok, repo, wf = _gh_cfg()
    other_active = _count_other_active_renders(gh_tok, repo, wf)
    if other_active > 0:
        print(f"[Daemon] {other_active} render run(s) already active -> keeping {len(items)} item(s) safely queued.")
        return {"dispatched": False, "remaining": len(items), "active": other_active}

    next_item = items.pop(0)
    # Persist popped queue first to prevent any double-dispatch race
    _sb_storage_put_json(QUEUE_PATH, {"items": items, "updated_at": datetime.now(IST).isoformat(timespec="seconds")})

    ok, detail = _dispatch_one(gh_tok, repo, wf, next_item)
    if ok:
        print(f"[Daemon] Dispatched next queued video -> '{next_item['topic']}' (remaining={len(items)})")
        _tg_send(
            f"⏭️ Batch Queue: Agla Video Start Ho Gaya!\n\n"
            f"📌 Topic: {next_item['topic']}\n"
            f"🎯 Niche: {next_item.get('niche', 'tech_ai')} | Style: {next_item.get('style', 'auto')}\n"
            f"📦 Queue Mein Baaki: {len(items)} video(s)"
        )
        return {"dispatched": True, "topic": next_item["topic"], "remaining": len(items)}
    else:
        # Put item back at front if dispatch failed transiently
        items.insert(0, next_item)
        _sb_storage_put_json(QUEUE_PATH, {"items": items, "updated_at": datetime.now(IST).isoformat(timespec="seconds")})
        print(f"[Daemon WARN] Failed to dispatch queued item: {detail}")
        return {"dispatched": False, "error": detail, "remaining": len(items)}


def send_pending_approval_reminders(min_age_hours: float = 2.5) -> int:
    sb_url, sb_key = _sb_cfg()
    if not sb_url or not sb_key:
        print("[Daemon] Supabase env missing -> skipping approval reminders.")
        return 0

    rem_state = _sb_storage_get_json(REMINDERS_PATH) or {}
    sent_ids = set(int(x) for x in (rem_state.get("sent_ids") or []) if str(x).isdigit())

    try:
        r = httpx.get(
            f"{sb_url}/rest/v1/scheduled_posts?status=eq.pending_approval&order=id.desc&limit=15",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
            timeout=12.0,
        )
        if r.status_code != 200 or not isinstance(r.json(), list):
            return 0
        rows = r.json()
    except Exception as exc:
        print(f"[Daemon WARN] Reminder fetch failed: {exc}")
        return 0

    now_utc = datetime.now(timezone.utc)
    reminded = 0
    for row in rows:
        did = int(row.get("id") or 0)
        if not did or did in sent_ids or row.get("reminder_sent"):
            continue
        ts_raw = str(row.get("updated_at") or row.get("created_at") or "").strip()
        if not ts_raw:
            continue
        try:
            dt = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            age_h = (now_utc - dt).total_seconds() / 3600.0
        except Exception:
            continue
        if age_h < min_age_hours or age_h > 48.0:
            continue

        topic = str(row.get("topic") or "Untitled Short").strip()
        niche = str(row.get("niche") or "short").strip()
        slot = str(row.get("scheduled_for_ist") or "Next slot").strip()
        kb = {
            "inline_keyboard": [
                [
                    {"text": f"✅ Approve & Lock (#{did})", "callback_data": f"approve:{did}"},
                    {"text": f"🔧 Auto-Fix (#{did})", "callback_data": f"autofix:{did}"},
                ],
                [
                    {"text": f"💡 Fresh Idea (#{did})", "callback_data": f"newidea:{did}"},
                    {"text": f"🗑️ Cancel (#{did})", "callback_data": f"cancel:{did}"},
                ],
            ]
        }
        msg = (
            f"⏰ Approval Reminder — Draft #{did}\n\n"
            f"📌 Topic: {topic}\n"
            f"🎯 Niche: {niche}\n"
            f"🕒 Slot: {slot}\n\n"
            f"Ye video {age_h:.1f} ghante se review ke liye pending hai. Neeche button dabao ya reply karke change batao!"
        )
        if _tg_send(msg, reply_markup=kb):
            sent_ids.add(did)
            reminded += 1
            try:
                httpx.patch(
                    f"{sb_url}/rest/v1/scheduled_posts?id=eq.{did}",
                    headers={
                        "apikey": sb_key,
                        "Authorization": f"Bearer {sb_key}",
                        "Content-Type": "application/json",
                    },
                    json={"reminder_sent": True},
                    timeout=8.0,
                )
            except Exception:
                pass

    if reminded > 0:
        _sb_storage_put_json(REMINDERS_PATH, {"sent_ids": sorted(sent_ids)[-80:], "updated_at": datetime.now(IST).isoformat(timespec="seconds")})
    print(f"[Daemon] Approval reminder check complete: sent={reminded}")
    return reminded



def dispatch_due_story_packs(max_per_day: int = 4) -> Dict[str, Any]:
    """
    V14.3 TRUE AUTOPILOT:
    Checks all 7 niches for Story Packs whose scheduled_slot_ist <= now_ist (status == 'ready'),
    verifies no other render is running and daily cap is respected, and dispatches the top due Story Pack!
    """
    from brain.story_packs import ALL_NICHES, load_story_packs, save_story_packs

    gh_tok, repo, wf = _gh_cfg()
    if not gh_tok:
        print("[Autopilot-Due] No GH_PAT/GITHUB_TOKEN configured -> skipping auto-dispatch.")
        return {"dispatched": 0, "reason": "no_gh_token"}

    if _count_other_active_renders(gh_tok, repo, wf) > 0:
        print("[Autopilot-Due] Another render is already active -> waiting for next cycle.")
        return {"dispatched": 0, "reason": "render_busy"}

    now_ist = datetime.now(IST)
    today_key = now_ist.strftime("%Y-%m-%d")
    cap_path = "_state/autopilot_daily_cap.json"
    cap_data = _sb_storage_get_json(cap_path) or {}
    dispatched_today = int(cap_data.get(today_key) or 0)
    if dispatched_today >= max_per_day:
        print(f"[Autopilot-Due] Daily auto-render cap reached ({dispatched_today}/{max_per_day}).")
        return {"dispatched": 0, "reason": "daily_cap"}

    due_list: List[tuple[int, float, str, Dict[str, Any]]] = []
    for nk in ALL_NICHES:
        for p in load_story_packs(nk):
            if p.get("status") != "ready":
                continue
            slot_s = str(p.get("scheduled_slot_ist") or "")
            if not slot_s:
                continue
            try:
                sdt = datetime.fromisoformat(slot_s.replace("Z", "+00:00"))
                if sdt.tzinfo is None:
                    sdt = sdt.replace(tzinfo=IST)
                if sdt.astimezone(IST) <= now_ist:
                    urg = 2 if p.get("urgency") == "breaking" else 1
                    due_list.append((urg, float(p.get("trend_score") or 70.0), nk, p))
            except Exception:
                continue

    if not due_list:
        print("[Autopilot-Due] No Story Packs due right now.")
        return {"dispatched": 0, "reason": "none_due"}

    due_list.sort(key=lambda x: (x[0], x[1]), reverse=True)
    _, _, best_niche, best_pack = due_list[0]
    item = {
        "niche": best_niche,
        "topic": str(best_pack.get("topic") or ""),
        "style": "auto",
        "runConfig": {
            "topic": str(best_pack.get("topic") or ""),
            "pack_id": str(best_pack.get("pack_id") or ""),
            "approval_mode": "approval_required",
            "force_duplicate": True,
            "trigger_source": "v14_autopilot_due_pack",
        },
    }
    ok, msg = _dispatch_one(gh_tok, repo, wf, item)
    if ok:
        packs = load_story_packs(best_niche)
        for p in packs:
            if p.get("pack_id") == best_pack.get("pack_id"):
                p["status"] = "dispatched"
                p["dispatched_at"] = now_ist.isoformat(timespec="seconds")
        save_story_packs(best_niche, packs)
        _sb_storage_put_json(cap_path, {today_key: dispatched_today + 1, "updated_at": now_ist.isoformat(timespec="seconds")})
        _tg_send(
            f"🤖 Autopilot Auto-Triggered!\nNiche: #{best_niche}\nTopic: {best_pack['topic'][:95]}\n"
            f"Pack: {best_pack['pack_id']} (Clips={len(best_pack.get('vault_clips') or [])}, Photos={len(best_pack.get('vault_photos') or [])})\n"
            f"Preview ~4-5 min mein yahin aayega!"
        )
        print(f"[Autopilot-Due] DISPATCHED {best_pack['pack_id']} ({best_niche})!")
        return {"dispatched": 1, "pack_id": best_pack["pack_id"], "niche": best_niche}
    print(f"[Autopilot-Due WARN] Dispatch failed ({msg}) — will render on next scheduled autopilot slot.")
    return {"dispatched": 0, "error": msg}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _load_dotenv()
    ap = argparse.ArgumentParser(description="Shorts Empire V12.0 Autopilot Daemon")
    ap.add_argument("--dispatch-due", action="store_true", help="Auto-dispatch due scheduled Story Packs")
    ap.add_argument("--drain-queue", action="store_true", help="Dispatch next queued batch video if runner is free")
    ap.add_argument("--remind-pending", action="store_true", help="Send Telegram reminders for pending approval drafts")
    ap.add_argument("--min-hours", type=float, default=2.5, help="Hours before sending approval reminder")
    args = ap.parse_args()
    r_drain = drain_batch_queue() if args.drain_queue else None
    r_due = dispatch_due_story_packs() if args.dispatch_due else None
    r_rem = send_pending_approval_reminders(min_age_hours=args.min_hours) if args.remind_pending else None
    try:
        from brain.agent_ledger import record_agent_event
        record_agent_event(
            "A10",
            f"Autopilot check complete | Queue={str(r_drain)[:55]} | Due={str(r_due)[:55]}",
            status="ok",
            niche="all",
            mark_hourly=True,
        )
    except Exception:
        pass


if __name__ == "__main__":
    main()
