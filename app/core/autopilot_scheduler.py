"""
Phase 5: 24x7 Autonomous Channel Auto-Pilot Scheduler (`ChannelAutopilotEngine`).
- Manages per-channel `autopilot_enabled` (0/1), `videos_per_day`, `publish_times_ist`, `production_mode`
- Automatically selects deduped trending topics -> runs Pipeline + Audit -> packages/publishes -> syncs analytics daily
"""
from __future__ import annotations

import json
import logging
import re
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.core.analytics_brain import AnalyticsBrain
from app.core.director_brain import DirectorBrain
from app.core.job_queue import RenderQueueManager
from app.core.publisher_brain import YouTubePublisher, package_video_for_publish
from app.core.scheduler import IST, SchedulerService, _HHMM_RE, now_ist
from app.core.trend_radar import TrendRadar, infer_channel_category_sub
from app.database import get_db, get_iso_now, get_studio_preferences, init_db

log = logging.getLogger(__name__)


def _parse_times_list(raw: Any, fallback_time: str = "18:00") -> List[str]:
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                raw = parsed
            else:
                raw = [x.strip() for x in raw.split(",") if x.strip()]
        except Exception:
            raw = [x.strip() for x in raw.split(",") if x.strip()]
    out = [str(t).strip() for t in (raw or []) if _HHMM_RE.match(str(t).strip())]
    return sorted(dict.fromkeys(out)) or [fallback_time if _HHMM_RE.match(fallback_time) else "18:00"]


class ChannelAutopilotEngine:
    """Thread-safe 24x7 per-channel Auto-Pilot coordinator."""

    _lock = threading.RLock()
    _last_analytics_sync_ist: str = ""

    @classmethod
    def get_channel_autopilot(cls, channel_id: str) -> Dict[str, Any]:
        init_db(clean_reset=False)
        with get_db() as conn:
            ch = conn.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,)).fetchone()
            if not ch:
                raise KeyError(f"Channel '{channel_id}' not found")
            ap = conn.execute("SELECT * FROM autopilot_rules WHERE channel_id = ?", (channel_id,)).fetchone()
            ch_d = dict(ch)
            ap_d = dict(ap) if ap else {}

        enabled = bool(ch_d.get("autopilot_enabled")) or bool(ap_d.get("enabled"))
        vpd = max(1, min(6, int(ch_d.get("videos_per_day") or ap_d.get("videos_per_day") or 1)))
        times = _parse_times_list(
            ch_d.get("publish_times_ist") or ap_d.get("publish_times_ist"),
            str(ap_d.get("daily_time_ist") or "18:00"),
        )
        mode = DirectorBrain.resolve_production_mode(
            ch_d.get("production_mode") or ap_d.get("production_mode"),
            ch_d.get("visual_style") or ap_d.get("visual_style"),
        )
        return {
            "channel_id": channel_id,
            "channel_name": ch_d.get("name", channel_id),
            "autopilot_enabled": enabled,
            "videos_per_day": vpd,
            "publish_times_ist": times,
            "production_mode": mode,
            "oauth_connected": YouTubePublisher.has_oauth_token(channel_id),
            "last_run_date": ap_d.get("last_run_date", ""),
            "last_task_id": ap_d.get("last_task_id", ""),
        }

    @classmethod
    def set_channel_autopilot(
        cls,
        channel_id: str,
        *,
        autopilot_enabled: bool,
        videos_per_day: int = 1,
        publish_times_ist: Optional[List[str]] = None,
        production_mode: str = "smart_hybrid",
    ) -> Dict[str, Any]:
        init_db(clean_reset=False)
        vpd = max(1, min(6, int(videos_per_day or 1)))
        times = _parse_times_list(publish_times_ist or ["18:00"])
        mode = DirectorBrain.resolve_production_mode(production_mode)
        now_iso = get_iso_now()

        with cls._lock:
            with get_db() as conn:
                ch = conn.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,)).fetchone()
                if not ch:
                    raise KeyError(f"Channel '{channel_id}' not found")
                ch_d = dict(ch)
                cat, sub = infer_channel_category_sub(ch_d.get("niche", ""), ch_d.get("name", ""))
                eff_cat = (ch_d.get("default_category") or "").strip() or cat
                eff_sub = (ch_d.get("default_subcategory") or "").strip() or sub

                conn.execute(
                    """
                    UPDATE channels
                    SET autopilot_enabled = ?,
                        videos_per_day = ?,
                        publish_times_ist = ?,
                        production_mode = ?,
                        visual_style = ?,
                        posting_schedule = ?,
                        updated_at = ?
                    WHERE channel_id = ?
                    """,
                    (
                        1 if autopilot_enabled else 0,
                        vpd,
                        json.dumps(times),
                        mode,
                        mode,
                        json.dumps(times),
                        now_iso,
                        channel_id,
                    ),
                )

                existing_ap = conn.execute(
                    "SELECT * FROM autopilot_rules WHERE channel_id = ?", (channel_id,)
                ).fetchone()
                rid = existing_ap["id"] if existing_ap else f"auto_{channel_id}"
                last_run = existing_ap["last_run_date"] if existing_ap else ""
                last_tid = existing_ap["last_task_id"] if existing_ap else ""
                conn.execute(
                    """
                    INSERT INTO autopilot_rules (
                        id, channel_id, category, subcategory, daily_time_ist,
                        visual_style, enabled, last_run_date, last_task_id, updated_at,
                        videos_per_day, publish_times_ist, production_mode
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(channel_id) DO UPDATE SET
                        category = excluded.category,
                        subcategory = excluded.subcategory,
                        daily_time_ist = excluded.daily_time_ist,
                        visual_style = excluded.visual_style,
                        enabled = excluded.enabled,
                        updated_at = excluded.updated_at,
                        videos_per_day = excluded.videos_per_day,
                        publish_times_ist = excluded.publish_times_ist,
                        production_mode = excluded.production_mode
                    """,
                    (
                        rid,
                        channel_id,
                        eff_cat,
                        eff_sub,
                        times[0],
                        mode,
                        1 if autopilot_enabled else 0,
                        last_run,
                        last_tid,
                        now_iso,
                        vpd,
                        json.dumps(times),
                        mode,
                    ),
                )

        return {"success": True, **cls.get_channel_autopilot(channel_id)}

    @classmethod
    def _pick_fresh_topic(cls, channel_id: str, category: str, subcategory: str, niche: str) -> str:
        with get_db() as conn:
            past_rows = conn.execute(
                """
                SELECT topic FROM pipeline_tasks WHERE channel_id = ?
                UNION
                SELECT topic FROM render_queue WHERE channel_id = ?
                """,
                (channel_id, channel_id),
            ).fetchall()
        past_cf = {str(r["topic"] or "").strip().casefold() for r in past_rows}

        try:
            sug = TrendRadar.suggest_topics_for_channel(channel_id=channel_id, limit=6)
            for item in (sug.get("suggestions") or sug.get("items") or []):
                t = str(item.get("title") or item.get("topic") or "").strip()
                if t and t.casefold() not in past_cf:
                    return t
        except Exception:
            pass
        return SchedulerService._pick_autopilot_topic(category, subcategory, niche)

    @classmethod
    def package_completed_ready_tasks(cls) -> Dict[str, int]:
        """Auto-packages newly completed audited tasks and auto-publishes when live OAuth + non-sandbox is enabled."""
        packaged = 0
        published = 0
        with get_db() as conn:
            sb = conn.execute("SELECT value FROM supervisor_settings WHERE key = 'sandbox_mode'").fetchone()
            sandbox_active = True if not sb else str(sb["value"]) == "1"
            ready_rows = conn.execute(
                """
                SELECT t.task_id, t.channel_id, t.topic, t.video_path,
                       COALESCE(c.autopilot_enabled, 0) AS ch_autopilot
                FROM pipeline_tasks t
                JOIN channels c ON c.channel_id = t.channel_id
                LEFT JOIN publish_packages p ON p.task_id = t.task_id
                WHERE t.stage IN ('ready', 'completed') AND t.video_path != '' AND p.task_id IS NULL
                ORDER BY t.created_at DESC
                LIMIT 10
                """
            ).fetchall()

        for row in ready_rows:
            pkg = package_video_for_publish(
                row["task_id"],
                channel_id=row["channel_id"],
                topic=row["topic"],
            )
            packaged += 1
            if (
                row["ch_autopilot"]
                and not sandbox_active
                and pkg.get("post_render_audit") == "PASS"
                and YouTubePublisher.has_oauth_token(row["channel_id"])
            ):
                pub_res = YouTubePublisher.publish_or_queue(
                    row["task_id"],
                    channel_id=row["channel_id"],
                    post_render_audit="PASS",
                    privacy_status="public",
                )
                if pub_res.get("status") in ("PUBLISHED", "SCHEDULED"):
                    published += 1
        return {"packaged": packaged, "published": published}

    @classmethod
    def run_autopilot_cycle(cls, current_dt_ist: Optional[datetime] = None) -> Dict[str, Any]:
        """Executes one complete 24x7 Auto-Pilot cycle across all enabled channels."""
        init_db(clean_reset=False)
        cur_ist = (current_dt_ist or now_ist()).astimezone(IST)
        today_ist = cur_ist.strftime("%Y-%m-%d")
        cur_hhmm = cur_ist.strftime("%H:%M")

        enqueued = 0
        with cls._lock:
            with get_db() as conn:
                ks = conn.execute("SELECT value FROM supervisor_settings WHERE key = 'kill_switch'").fetchone()
                if ks and str(ks["value"]) == "1":
                    return {"enqueued": 0, "packaged": 0, "published": 0, "analytics_synced": 0}
                prefs = get_studio_preferences(conn)
                if not bool(prefs.get("autopilot_global_enabled", True)):
                    return {"enqueued": 0, "packaged": 0, "published": 0, "analytics_synced": 0}
                max_daily = max(1, int(prefs.get("max_daily_renders", 12) or 12))
                today_utc_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                today_total = conn.execute(
                    "SELECT COUNT(*) FROM render_queue WHERE created_at LIKE ?",
                    (f"{today_utc_prefix}%",),
                ).fetchone()[0]
                ch_rows = conn.execute(
                    """
                    SELECT c.*, COALESCE(a.videos_per_day, c.videos_per_day, 1) AS ap_vpd,
                           COALESCE(a.publish_times_ist, c.publish_times_ist, '["18:00"]') AS ap_times,
                           COALESCE(a.production_mode, c.production_mode, 'smart_hybrid') AS ap_mode
                    FROM channels c
                    LEFT JOIN autopilot_rules a ON a.channel_id = c.channel_id
                    WHERE c.autopilot_enabled = 1 OR COALESCE(a.enabled, 0) = 1
                    """
                ).fetchall()

            for ch in ch_rows:
                if today_total >= max_daily:
                    break
                cid = ch["channel_id"]
                vpd = max(1, min(6, int(ch["ap_vpd"] or 1)))
                times = _parse_times_list(ch["ap_times"])[:vpd]
                due_slots = [t for t in times if cur_hhmm >= t]
                if not due_slots:
                    continue

                with get_db() as conn:
                    ch_today = conn.execute(
                        "SELECT COUNT(*) FROM render_queue WHERE channel_id = ? AND created_at LIKE ?",
                        (cid, f"{today_utc_prefix}%"),
                    ).fetchone()[0]
                if ch_today >= len(due_slots):
                    continue

                cat, sub = infer_channel_category_sub(ch["niche"], ch["name"])
                mode = DirectorBrain.resolve_production_mode(ch["ap_mode"], ch["visual_style"])
                topic = cls._pick_fresh_topic(cid, ch["default_category"] or cat, ch["default_subcategory"] or sub, ch["niche"])
                enq = RenderQueueManager.enqueue(
                    channel_id=cid,
                    topic=topic,
                    mode="AUTO",
                    visual_style=mode,
                    production_mode=mode,
                    category=ch["default_category"] or cat,
                    subcategory=ch["default_subcategory"] or sub,
                )
                with get_db() as conn:
                    conn.execute(
                        """
                        UPDATE autopilot_rules
                        SET last_run_date = ?, last_task_id = ?, updated_at = ?
                        WHERE channel_id = ?
                        """,
                        (today_ist, enq["task_id"], get_iso_now(), cid),
                    )
                enqueued += 1
                today_total += 1

        pack_res = cls.package_completed_ready_tasks()

        # Daily analytics sync pass
        synced_total = 0
        if cls._last_analytics_sync_ist != today_ist:
            cls._last_analytics_sync_ist = today_ist
            with get_db() as conn:
                cids = [r["channel_id"] for r in conn.execute("SELECT channel_id FROM channels").fetchall()]
            for cid in cids:
                if YouTubePublisher.has_oauth_token(cid):
                    try:
                        sres = AnalyticsBrain.sync_channel_analytics(cid, interval_label="24h")
                        synced_total += int(sres.get("synced_count") or 0)
                    except Exception as exc:
                        log.warning("[Autopilot] Daily analytics sync note for %s: %s", cid, exc)

        return {
            "enqueued": enqueued,
            "packaged": pack_res["packaged"],
            "published": pack_res["published"],
            "analytics_synced": synced_total,
        }
