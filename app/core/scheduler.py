"""
Persistent Scheduler & Daily Channel Auto-Pilot Engine (IST-aware).
Checks every 30s in the FastAPI background loop and hands off due scheduled videos
or daily channel Auto-Pilot trend picks cleanly into RenderQueueManager.
"""
import logging
import re
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from app.core.job_queue import RenderQueueManager
from app.core.trend_radar import TrendRadar, infer_channel_category_sub
from app.database import get_db, get_iso_now, get_studio_preferences, init_db

log = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))
_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def now_ist() -> datetime:
    return datetime.now(IST)


def _parse_iso_to_ist(raw: str) -> datetime:
    txt = (raw or "").strip()
    if not txt:
        raise ValueError("Missing run_at_iso datetime")
    if txt.endswith("Z"):
        txt = txt[:-1] + "+00:00"
    dt = datetime.fromisoformat(txt)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt.astimezone(IST)


def _channel_category_default(niche: str, name: str = "") -> tuple[str, str]:
    return infer_channel_category_sub(niche, name)


class SchedulerService:
    """Thread-safe SQLite scheduler for one-shot scheduled jobs and daily IST auto-pilot rules."""

    _lock = threading.RLock()
    _initialized = False

    @classmethod
    def _ensure_ready(cls) -> None:
        if not cls._initialized:
            init_db(clean_reset=False)
            cls._initialized = True

    @classmethod
    def _resolve_channel(cls, conn, requested_channel_id: Optional[str]) -> Dict[str, Any]:
        cid = (requested_channel_id or "").strip() or "channel_01"
        row = conn.execute("SELECT * FROM channels WHERE channel_id = ?", (cid,)).fetchone()
        if not row:
            row = conn.execute("SELECT * FROM channels ORDER BY channel_id ASC LIMIT 1").fetchone()
        if not row:
            raise ValueError(f"Channel not found: {cid}")
        return dict(row)

    @classmethod
    def _format_scheduled_row(cls, row: Any, channel_names: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        item = dict(row)
        try:
            dt_ist = _parse_iso_to_ist(item["run_at_iso"])
            run_ist_label = dt_ist.strftime("%d %b %Y, %I:%M %p IST")
            run_at_local = dt_ist.strftime("%Y-%m-%dT%H:%M")
        except Exception:
            run_ist_label = item.get("run_at_iso", "")
            run_at_local = item.get("run_at_iso", "")
        cid = item["channel_id"]
        return {
            **item,
            "channel_name": (channel_names or {}).get(cid, cid),
            "run_at_ist_label": run_ist_label,
            "run_at_local": run_at_local,
        }

    @classmethod
    def _format_autopilot_row(cls, row: Any, channel_map: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
        item = dict(row)
        cid = item["channel_id"]
        ch = (channel_map or {}).get(cid, {})
        item["enabled"] = bool(item.get("enabled", 0))
        item["channel_name"] = ch.get("name", cid)
        item["channel_niche"] = ch.get("niche", "")
        return item

    @classmethod
    def create_scheduled_job(
        cls,
        channel_id: Optional[str],
        topic: str,
        run_at_iso: str,
        category: str = "",
        subcategory: str = "",
        visual_style: str = "paper_documentary",
    ) -> Dict[str, Any]:
        cls._ensure_ready()
        clean_topic = (topic or "").strip()
        if not clean_topic:
            raise ValueError("Topic cannot be empty when scheduling a video")
        dt_ist = _parse_iso_to_ist(run_at_iso)
        normalized_iso = dt_ist.isoformat()
        jid = f"sched_{uuid.uuid4().hex[:12]}"
        now_iso = get_iso_now()

        with cls._lock:
            with get_db() as conn:
                ch = cls._resolve_channel(conn, channel_id)
                conn.execute(
                    """
                    INSERT INTO scheduled_jobs (
                        id, channel_id, topic, category, subcategory,
                        visual_style, run_at_iso, status, task_id, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'scheduled', '', ?)
                    """,
                    (
                        jid,
                        ch["channel_id"],
                        clean_topic,
                        (category or "").strip(),
                        (subcategory or "").strip(),
                        (visual_style or "paper_documentary").strip() or "paper_documentary",
                        normalized_iso,
                        now_iso,
                    ),
                )
                row = conn.execute("SELECT * FROM scheduled_jobs WHERE id = ?", (jid,)).fetchone()
                return {
                    "success": True,
                    "job": cls._format_scheduled_row(row, {ch["channel_id"]: ch["name"]}),
                }

    @classmethod
    def list_schedule(cls) -> Dict[str, Any]:
        cls._ensure_ready()
        with get_db() as conn:
            ch_rows = conn.execute("SELECT * FROM channels ORDER BY channel_id ASC").fetchall()
            ch_map = {r["channel_id"]: dict(r) for r in ch_rows}
            ch_names = {cid: c["name"] for cid, c in ch_map.items()}

            sched_rows = conn.execute(
                """
                SELECT * FROM scheduled_jobs
                ORDER BY CASE status WHEN 'scheduled' THEN 0 WHEN 'enqueued' THEN 1 ELSE 2 END,
                         run_at_iso ASC, created_at DESC
                LIMIT 50
                """
            ).fetchall()
            rule_rows = conn.execute(
                "SELECT * FROM autopilot_rules ORDER BY daily_time_ist ASC, channel_id ASC"
            ).fetchall()

        rules_by_channel = {r["channel_id"]: cls._format_autopilot_row(r, ch_map) for r in rule_rows}
        # Surface existing rules plus clean unconfigured channel stubs so UI cards are immediately editable per channel
        all_channel_rules: List[Dict[str, Any]] = []
        for cid, ch in ch_map.items():
            if cid in rules_by_channel:
                all_channel_rules.append(rules_by_channel[cid])
            else:
                def_cat = (ch.get("default_category") or "").strip()
                def_sub = (ch.get("default_subcategory") or "").strip()
                if not def_cat:
                    def_cat, def_sub = infer_channel_category_sub(ch.get("niche", ""), ch.get("name", ""))
                try:
                    sched_slots = ch.get("posting_schedule")
                    import json as _json
                    slots = _json.loads(sched_slots) if isinstance(sched_slots, str) else list(sched_slots or [])
                    def_time = slots[0] if slots and _HHMM_RE.match(str(slots[0])) else "18:00"
                except Exception:
                    def_time = "18:00"
                all_channel_rules.append({
                    "id": "",
                    "channel_id": cid,
                    "channel_name": ch.get("name", cid),
                    "channel_niche": ch.get("niche", ""),
                    "category": def_cat,
                    "subcategory": def_sub or "all",
                    "daily_time_ist": def_time,
                    "visual_style": ch.get("visual_style") or "paper_documentary",
                    "enabled": False,
                    "last_run_date": "",
                    "last_task_id": "",
                    "updated_at": "",
                })

        scheduled_list = [cls._format_scheduled_row(r, ch_names) for r in sched_rows]
        upcoming_count = sum(1 for j in scheduled_list if j["status"] == "scheduled")
        active_rules_count = sum(1 for r in rules_by_channel.values() if r["enabled"])
        return {
            "scheduled_jobs": scheduled_list,
            "autopilot_rules": all_channel_rules,
            "upcoming_count": upcoming_count,
            "active_autopilot_count": active_rules_count,
            "server_time_ist": now_ist().strftime("%d %b %Y, %I:%M:%S %p IST"),
        }

    @classmethod
    def cancel_scheduled_job(cls, job_id: str) -> Dict[str, Any]:
        cls._ensure_ready()
        with cls._lock:
            with get_db() as conn:
                row = conn.execute("SELECT * FROM scheduled_jobs WHERE id = ?", (job_id,)).fetchone()
                if not row:
                    raise KeyError(f"Scheduled job {job_id} not found")
                if row["status"] != "scheduled":
                    raise ValueError(f"Cannot cancel scheduled job in '{row['status']}' state")
                conn.execute(
                    "UPDATE scheduled_jobs SET status = 'cancelled' WHERE id = ? AND status = 'scheduled'",
                    (job_id,),
                )
                updated = conn.execute("SELECT * FROM scheduled_jobs WHERE id = ?", (job_id,)).fetchone()
                ch = conn.execute("SELECT name FROM channels WHERE channel_id = ?", (updated["channel_id"],)).fetchone()
                names = {updated["channel_id"]: ch["name"]} if ch else {}
                return {"success": True, "job": cls._format_scheduled_row(updated, names)}

    @classmethod
    def run_now_scheduled_job(cls, job_id: str) -> Dict[str, Any]:
        cls._ensure_ready()
        with cls._lock:
            with get_db() as conn:
                row = conn.execute("SELECT * FROM scheduled_jobs WHERE id = ?", (job_id,)).fetchone()
                if not row:
                    raise KeyError(f"Scheduled job {job_id} not found")
                if row["status"] != "scheduled":
                    raise ValueError(f"Scheduled job is already '{row['status']}'")
                cur = conn.execute(
                    "UPDATE scheduled_jobs SET status = 'enqueued' WHERE id = ? AND status = 'scheduled'",
                    (job_id,),
                )
                if cur.rowcount == 0:
                    raise ValueError("Scheduled job already transitioned")
                job_dict = dict(row)

            enq = RenderQueueManager.enqueue(
                channel_id=job_dict["channel_id"],
                topic=job_dict["topic"],
                mode="AUTO",
                visual_style=job_dict.get("visual_style") or "paper_documentary",
                category=job_dict.get("category") or "",
                subcategory=job_dict.get("subcategory") or "",
            )
            with get_db() as conn:
                conn.execute(
                    "UPDATE scheduled_jobs SET task_id = ? WHERE id = ?",
                    (enq["task_id"], job_id),
                )
                updated = conn.execute("SELECT * FROM scheduled_jobs WHERE id = ?", (job_id,)).fetchone()
                ch = conn.execute("SELECT name FROM channels WHERE channel_id = ?", (updated["channel_id"],)).fetchone()
                names = {updated["channel_id"]: ch["name"]} if ch else {}
                return {
                    "success": True,
                    "job": cls._format_scheduled_row(updated, names),
                    "queue": enq,
                }

    @classmethod
    def upsert_autopilot_rule(
        cls,
        channel_id: str,
        category: str = "all",
        subcategory: str = "all",
        daily_time_ist: str = "18:00",
        enabled: bool = True,
        visual_style: str = "paper_documentary",
    ) -> Dict[str, Any]:
        cls._ensure_ready()
        time_str = (daily_time_ist or "18:00").strip()
        if not _HHMM_RE.match(time_str):
            raise ValueError("daily_time_ist must be HH:MM in 24-hour IST format (e.g. 18:00)")
        now_iso = get_iso_now()

        with cls._lock:
            with get_db() as conn:
                ch = cls._resolve_channel(conn, channel_id)
                cid = ch["channel_id"]
                existing = conn.execute(
                    "SELECT * FROM autopilot_rules WHERE channel_id = ?", (cid,)
                ).fetchone()
                rid = existing["id"] if existing else f"auto_{cid}"
                last_run = existing["last_run_date"] if existing else ""
                last_tid = existing["last_task_id"] if existing else ""
                conn.execute(
                    """
                    INSERT INTO autopilot_rules (
                        id, channel_id, category, subcategory, daily_time_ist,
                        visual_style, enabled, last_run_date, last_task_id, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(channel_id) DO UPDATE SET
                        category = excluded.category,
                        subcategory = excluded.subcategory,
                        daily_time_ist = excluded.daily_time_ist,
                        visual_style = excluded.visual_style,
                        enabled = excluded.enabled,
                        updated_at = excluded.updated_at
                    """,
                    (
                        rid,
                        cid,
                        (category or "all").strip().lower() or "all",
                        (subcategory or "all").strip().lower() or "all",
                        time_str,
                        (visual_style or "paper_documentary").strip() or "paper_documentary",
                        1 if enabled else 0,
                        last_run,
                        last_tid,
                        now_iso,
                    ),
                )
                row = conn.execute(
                    "SELECT * FROM autopilot_rules WHERE channel_id = ?", (cid,)
                ).fetchone()
                return {
                    "success": True,
                    "rule": cls._format_autopilot_row(row, {cid: ch}),
                }

    @classmethod
    def _pick_autopilot_topic(cls, category: str, subcategory: str, channel_niche: str) -> str:
        try:
            data = TrendRadar.get_hourly_trends(
                category=category or "all",
                force_refresh=False,
                subcategory=subcategory or "all",
            )
            items = list(data.get("items") or [])
            with get_db() as conn:
                recent_topics = {
                    str(r["topic"] or "").strip().casefold()
                    for r in conn.execute(
                        "SELECT topic FROM render_queue ORDER BY queue_seq DESC LIMIT 25"
                    ).fetchall()
                }
            for it in items:
                title = str(it.get("title") or "").strip()
                if title and title.casefold() not in recent_topics:
                    return title
            if items and items[0].get("title"):
                return str(items[0]["title"]).strip()
        except Exception as exc:
            log.warning("[Scheduler] Auto-Pilot trend lookup fallback: %s", exc)
        return f"Latest Top {category if category != 'all' else channel_niche} Development"

    @classmethod
    def tick(cls, current_dt_ist: Optional[datetime] = None) -> Dict[str, int]:
        """Executes one scheduler check: enqueues due scheduled jobs & due daily auto-pilot rules."""
        cls._ensure_ready()
        cur_ist = (current_dt_ist or now_ist()).astimezone(IST)
        cur_utc = cur_ist.astimezone(timezone.utc)
        today_ist = cur_ist.strftime("%Y-%m-%d")
        cur_hhmm = cur_ist.strftime("%H:%M")
        enqueued_scheduled = 0
        triggered_autopilot = 0

        with cls._lock:
            with get_db() as conn:
                ks = conn.execute(
                    "SELECT value FROM supervisor_settings WHERE key = 'kill_switch'"
                ).fetchone()
                if ks and str(ks["value"]) == "1":
                    return {"scheduled_triggered": 0, "autopilot_triggered": 0}

                due_candidates = conn.execute(
                    "SELECT * FROM scheduled_jobs WHERE status = 'scheduled' ORDER BY run_at_iso ASC"
                ).fetchall()
                rules = conn.execute(
                    "SELECT * FROM autopilot_rules WHERE enabled = 1"
                ).fetchall()
                ch_map = {
                    r["channel_id"]: dict(r)
                    for r in conn.execute("SELECT * FROM channels").fetchall()
                }
                studio_prefs = get_studio_preferences(conn)
                autopilot_global = bool(studio_prefs.get("autopilot_global_enabled", True))
                max_daily_renders = max(1, int(studio_prefs.get("max_daily_renders", 12) or 12))
                today_utc_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                today_renders = conn.execute(
                    "SELECT COUNT(*) FROM render_queue WHERE created_at LIKE ?",
                    (f"{today_utc_prefix}%",),
                ).fetchone()[0]

            # 1. Enqueue due scheduled jobs cleanly
            for srow in due_candidates:
                try:
                    due_utc = _parse_iso_to_ist(srow["run_at_iso"]).astimezone(timezone.utc)
                except Exception:
                    continue
                if due_utc > cur_utc:
                    continue
                with get_db() as conn:
                    claimed = conn.execute(
                        "UPDATE scheduled_jobs SET status = 'enqueued' WHERE id = ? AND status = 'scheduled'",
                        (srow["id"],),
                    )
                    if claimed.rowcount == 0:
                        continue
                enq = RenderQueueManager.enqueue(
                    channel_id=srow["channel_id"],
                    topic=srow["topic"],
                    mode="AUTO",
                    visual_style=srow["visual_style"] or "paper_documentary",
                    category=srow["category"] or "",
                    subcategory=srow["subcategory"] or "",
                )
                with get_db() as conn:
                    conn.execute(
                        "UPDATE scheduled_jobs SET task_id = ? WHERE id = ?",
                        (enq["task_id"], srow["id"]),
                    )
                enqueued_scheduled += 1

            # 2. Trigger due daily Auto-Pilot channel rules cleanly (once per IST calendar day)
            for rrow in rules:
                if not autopilot_global or today_renders >= max_daily_renders:
                    break
                if rrow["last_run_date"] == today_ist:
                    continue
                if cur_hhmm < rrow["daily_time_ist"]:
                    continue
                ch = ch_map.get(rrow["channel_id"], {})
                picked_topic = cls._pick_autopilot_topic(
                    rrow["category"],
                    rrow["subcategory"],
                    ch.get("niche", "Documentary"),
                )
                enq = RenderQueueManager.enqueue(
                    channel_id=rrow["channel_id"],
                    topic=picked_topic,
                    mode="AUTO",
                    visual_style=rrow["visual_style"] or "paper_documentary",
                    category=rrow["category"] or "",
                    subcategory=rrow["subcategory"] or "",
                )
                with get_db() as conn:
                    conn.execute(
                        """
                        UPDATE autopilot_rules
                        SET last_run_date = ?, last_task_id = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (today_ist, enq["task_id"], get_iso_now(), rrow["id"]),
                    )
                triggered_autopilot += 1
                today_renders += 1

        return {
            "scheduled_triggered": enqueued_scheduled,
            "autopilot_triggered": triggered_autopilot,
        }
