"""
Distributed Cloud FIFO Queue for Voiceover TTS (Zero Edge-TTS, Zero Parallel 429 Collisions):
- Allows 5-6 GitHub Actions runners to run Research + Script in PARALLEL.
- Serializes ONLY the Voiceover TTS phase strictly 1-by-1 via Supabase Storage tickets
  (`shorts-vault/_state/tts_queue/{epoch_ms}_{run_id}.json`) + 22s RPM cooldown.
- Deadlock-proof: `finally:` always releases ticket, and orphaned tickets >5 mins old auto-expire.
"""
from __future__ import annotations

import json
import os
import random
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

import httpx

ROOT = Path(__file__).resolve().parents[1]
QUEUE_PREFIX = "_state/tts_queue"
COOLDOWN_OBJ = "_state/tts_cooldown.json"


def _load_dotenv_if_needed() -> None:
    if os.getenv("SUPABASE_URL"):
        return
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        if "=" in ln and not ln.strip().startswith("#"):
            k, v = ln.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _sb_creds() -> tuple[str, str]:
    _load_dotenv_if_needed()
    u = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    k = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    return u, k


def _st_headers(sb_key: str, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    h = {"apikey": sb_key, "Authorization": f"Bearer {sb_key}"}
    if extra:
        h.update(extra)
    return h


def _list_tickets(client: httpx.Client, sb_url: str, sb_key: str) -> List[str]:
    r = client.post(
        f"{sb_url}/storage/v1/object/list/shorts-vault",
        headers=_st_headers(sb_key, {"Content-Type": "application/json"}),
        json={"prefix": QUEUE_PREFIX, "limit": 100, "offset": 0, "sortBy": {"column": "name", "order": "asc"}},
    )
    if r.status_code != 200:
        return []
    rows = r.json() if isinstance(r.json(), list) else []
    return sorted(
        str(row.get("name") or "")
        for row in rows
        if isinstance(row, dict) and str(row.get("name") or "").endswith(".json")
    )


def _delete_ticket(client: httpx.Client, sb_url: str, sb_key: str, filename: str) -> None:
    full_path = f"{QUEUE_PREFIX}/{filename}"
    try:
        r = client.request(
            "DELETE",
            f"{sb_url}/storage/v1/object/shorts-vault",
            headers=_st_headers(sb_key, {"Content-Type": "application/json"}),
            json={"prefixes": [full_path]},
        )
        if r.status_code not in (200, 204):
            client.delete(
                f"{sb_url}/storage/v1/object/shorts-vault/{full_path}",
                headers=_st_headers(sb_key),
            )
    except Exception:
        pass


def _ticket_age_sec(filename: str, now_s: float) -> float:
    try:
        return max(0.0, now_s - (int(filename.split("_", 1)[0]) / 1000.0))
    except Exception:
        return 0.0


def _read_cooldown_wait(client: httpx.Client, sb_url: str, sb_key: str) -> float:
    try:
        r = client.get(
            f"{sb_url}/storage/v1/object/shorts-vault/{COOLDOWN_OBJ}",
            headers=_st_headers(sb_key, {"Cache-Control": "no-cache"}),
        )
        if r.status_code == 200:
            nxt = float((r.json() or {}).get("next_allowed_epoch") or 0.0)
            rem = nxt - time.time()
            return rem if 0.0 < rem <= 60.0 else 0.0
    except Exception:
        pass
    return 0.0


def _write_cooldown(client: httpx.Client, sb_url: str, sb_key: str, cooldown_sec: float, run_label: str) -> None:
    try:
        payload = {
            "next_allowed_epoch": (time.time() + float(cooldown_sec)) if cooldown_sec > 0 else 0.0,
            "cooldown_sec": float(cooldown_sec),
            "last_run": str(run_label or "")[:80],
        }
        client.post(
            f"{sb_url}/storage/v1/object/shorts-vault/{COOLDOWN_OBJ}",
            headers=_st_headers(sb_key, {"Content-Type": "application/json", "x-upsert": "true"}),
            content=json.dumps(payload).encode("utf-8"),
        )
    except Exception:
        pass


@contextmanager
def tts_queue_slot(
    run_label: str = "",
    telemetry_cb: Optional[Callable[..., None]] = None,
    *,
    cooldown_sec: float = 22.0,
    stale_timeout_sec: float = 300.0,
    max_wait_sec: float = 900.0,
    poll_sec: float = 5.0,
    settle_sec: float = 1.5,
) -> Iterator[Dict[str, Any]]:
    """Acquire exclusive FIFO turn for Voiceover TTS across parallel cloud runners."""
    sb_url, sb_key = _sb_creds()
    if not (sb_url and sb_key):
        yield {"queued": False, "reason": "no_supabase_creds"}
        return

    ts_ms = int(time.time() * 1000)
    run_tag = os.getenv("GITHUB_RUN_NUMBER") or uuid.uuid4().hex[:6]
    ticket_name = f"{ts_ms:015d}_{run_tag}_{uuid.uuid4().hex[:6]}.json"
    ticket_obj = f"{QUEUE_PREFIX}/{ticket_name}"
    meta = {"ticket": ticket_name, "waited_sec": 0.0, "queued": True}

    with httpx.Client(timeout=12.0) as client:
        try:
            body = json.dumps({
                "ticket": ticket_name,
                "run_label": str(run_label or "")[:90],
                "ts_ms": ts_ms,
                "gh_run": os.getenv("GITHUB_RUN_NUMBER") or "",
            }).encode("utf-8")
            up = client.post(
                f"{sb_url}/storage/v1/object/shorts-vault/{ticket_obj}",
                headers=_st_headers(sb_key, {"Content-Type": "application/json", "x-upsert": "true"}),
                content=body,
            )
            if up.status_code not in (200, 201):
                print(f"[TTS-Queue WARN] Ticket enqueue HTTP {up.status_code} -> running directly")
                yield {"queued": False, "reason": f"http_{up.status_code}"}
                return
        except Exception as exc:
            print(f"[TTS-Queue WARN] Ticket enqueue failed ({exc}) -> running directly")
            yield {"queued": False, "reason": "enqueue_err"}
            return

        time.sleep(settle_sec + random.uniform(0.1, 0.5))
        wait_start = time.time()
        last_reported_pos = -1

        try:
            while True:
                tickets = _list_tickets(client, sb_url, sb_key)
                now_s = time.time()
                live_tickets: List[str] = []
                for t in tickets:
                    if t != ticket_name and _ticket_age_sec(t, now_s) > stale_timeout_sec:
                        print(f"[TTS-Queue] Auto-cleaning stale ticket (>5m): {t}")
                        _delete_ticket(client, sb_url, sb_key, t)
                        continue
                    live_tickets.append(t)

                if ticket_name not in live_tickets:
                    live_tickets.append(ticket_name)
                    live_tickets.sort()

                pos = live_tickets.index(ticket_name)
                total = len(live_tickets)

                if pos == 0:
                    rem_cd = _read_cooldown_wait(client, sb_url, sb_key)
                    if rem_cd > 0.5:
                        msg = f"TTS Queue: Turn #1/{total} — RPM breather {int(round(rem_cd))}s before voiceover..."
                        print(f"[TTS-Queue] {msg}")
                        if telemetry_cb:
                            telemetry_cb("voice_tts", msg)
                        time.sleep(rem_cd)
                    meta["waited_sec"] = round(time.time() - wait_start, 1)
                    if total > 1 or meta["waited_sec"] >= 3.0:
                        print(f"[TTS-Queue] Acquired TTS slot ({ticket_name}) after {meta['waited_sec']}s wait (queue={total})")
                    break

                if (time.time() - wait_start) >= max_wait_sec:
                    print(f"[TTS-Queue WARN] Max wait ({max_wait_sec}s) reached -> proceeding")
                    break

                if pos != last_reported_pos:
                    msg = f"TTS Queue: Waiting in line (#{pos + 1} of {total}) — next up after active voiceover finishes..."
                    print(f"[TTS-Queue] {msg}")
                    if telemetry_cb:
                        telemetry_cb("voice_tts", msg)
                    last_reported_pos = pos

                time.sleep(poll_sec)

            yield meta
        finally:
            _write_cooldown(client, sb_url, sb_key, cooldown_sec, run_label)
            _delete_ticket(client, sb_url, sb_key, ticket_name)
            print(f"[TTS-Queue] Released TTS slot ({ticket_name}) -> next queued video unlocked!")
