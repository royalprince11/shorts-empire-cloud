"""
Persistent Sequential Background Render Queue Worker.
Runs strictly 1 active render at a time to protect 8GB RAM / GPU stability while
allowing unlimited queued video jobs across restarts via SQLite (`render_queue`).
"""
import json
import logging
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from app.core.agentic_brain import (
    AgenticBrain,
    clear_progress_callback,
    set_progress_callback,
)
from app.database import get_db, get_iso_now, get_studio_preferences, init_db

log = logging.getLogger(__name__)


def _parse_iso_ts(iso_str: Optional[str]) -> Optional[float]:
    if not iso_str:
        return None
    try:
        return datetime.fromisoformat(str(iso_str).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


class RenderQueueManager:
    """Thread-safe SQLite-backed sequential video production queue."""

    _lock = threading.RLock()
    _wakeup = threading.Condition(_lock)
    _worker_thread: Optional[threading.Thread] = None
    _stop_requested: bool = False
    _initialized: bool = False
    _executor: Optional[Callable[..., Dict[str, Any]]] = None  # Optional override for tests

    @classmethod
    def _ensure_ready(cls) -> None:
        if not cls._initialized:
            init_db(clean_reset=False)
            cls._initialized = True

    @classmethod
    def start_worker(cls) -> None:
        """Starts the worker thread cleanly; recovers interrupted running rows ONLY when booting a fresh worker."""
        cls._ensure_ready()
        with cls._lock:
            # If worker is already running in this process, only wake it up — NEVER disturb live running jobs.
            if cls._worker_thread and cls._worker_thread.is_alive():
                cls._stop_requested = False
                cls._wakeup.notify_all()
                return

            now_iso = get_iso_now()
            with get_db() as conn:
                interrupted = conn.execute(
                    "SELECT task_id FROM render_queue WHERE status = 'running'"
                ).fetchall()
                if interrupted:
                    ids = [r["task_id"] for r in interrupted]
                    conn.execute(
                        """
                        UPDATE render_queue
                        SET status = 'failed',
                            current_step_label = 'Interrupted by server restart',
                            error_message = 'Interrupted by server restart — click Retry to re-enqueue',
                            completed_at = ?,
                            updated_at = ?
                        WHERE status = 'running'
                        """,
                        (now_iso, now_iso),
                    )
                    for tid in ids:
                        conn.execute(
                            """
                            UPDATE pipeline_tasks
                            SET stage = 'failed',
                                last_error = 'Interrupted by server restart',
                                updated_at = ?
                            WHERE task_id = ? AND stage IN ('queued', 'running')
                            """,
                            (now_iso, tid),
                        )

            cls._stop_requested = False
            cls._worker_thread = threading.Thread(
                target=cls._worker_loop,
                name="empire-render-queue-worker",
                daemon=True,
            )
            cls._worker_thread.start()
            log.info("[RenderQueue] Sequential background worker started.")

    @classmethod
    def stop_worker(cls, timeout: float = 2.0) -> None:
        """Signals the background queue loop to stop cleanly on shutdown."""
        thread_ref = None
        with cls._lock:
            cls._stop_requested = True
            cls._wakeup.notify_all()
            thread_ref = cls._worker_thread
        if thread_ref and thread_ref.is_alive() and threading.current_thread() is not thread_ref:
            thread_ref.join(timeout=timeout)

    @classmethod
    def set_executor(cls, fn: Optional[Callable[..., Dict[str, Any]]]) -> None:
        """Allows automated tests to swap the pipeline execution function safely."""
        with cls._lock:
            cls._executor = fn

    @classmethod
    def _resolve_channel_id(cls, conn, requested_channel_id: Optional[str]) -> str:
        cid = (requested_channel_id or "").strip() or "channel_01"
        row = conn.execute("SELECT channel_id FROM channels WHERE channel_id = ?", (cid,)).fetchone()
        if row:
            return row["channel_id"]
        fallback = conn.execute("SELECT channel_id FROM channels ORDER BY channel_id ASC LIMIT 1").fetchone()
        if fallback:
            return fallback["channel_id"]
        raise ValueError(f"Channel not found: {cid}")

    @classmethod
    def _format_row(
        cls,
        row: Any,
        queue_position: Optional[int] = None,
        queued_ahead: Optional[int] = None,
    ) -> Dict[str, Any]:
        item = dict(row)
        try:
            parsed_res = json.loads(item.get("result_json") or "{}")
            if not isinstance(parsed_res, dict):
                parsed_res = {}
        except Exception:
            parsed_res = {}

        started_ts = _parse_iso_ts(item.get("started_at"))
        created_ts = _parse_iso_ts(item.get("created_at"))
        completed_ts = _parse_iso_ts(item.get("completed_at"))
        end_ts = completed_ts if item.get("status") in ("completed", "failed", "cancelled") and completed_ts else time.time()
        ref_ts = started_ts or created_ts or end_ts
        elapsed_sec = round(max(0.0, end_ts - ref_ts), 1)

        out = {
            "queue_seq": item["queue_seq"],
            "task_id": item["task_id"],
            "job_id": item["task_id"],
            "channel_id": item["channel_id"],
            "topic": item.get("topic") or parsed_res.get("topic") or "Autonomous Topic",
            "mode": item.get("mode") or "AUTO",
            "force_engine": item.get("force_engine") or None,
            "visual_style": item.get("visual_style") or "paper_documentary",
            "category": item.get("category") or "",
            "subcategory": item.get("subcategory") or "",
            "status": item["status"],
            "current_step": item.get("current_step") or "step-research",
            "current_step_label": item.get("current_step_label") or "Waiting in queue...",
            "progress_percent": int(item.get("progress_percent") or 0),
            "duration_sec": float(item.get("duration_sec") or parsed_res.get("duration_sec") or 0.0),
            "virality_score": float(item.get("virality_score") or parsed_res.get("virality_score") or 0.0),
            "qa_score": float(item.get("qa_score") or parsed_res.get("qa_score") or 0.0),
            "video_path": item.get("video_path") or parsed_res.get("video_path") or "",
            "error": item.get("error_message") or None,
            "error_message": item.get("error_message") or "",
            "result": parsed_res or None,
            "queue_position": queue_position,
            "queued_ahead": queued_ahead,
            "elapsed_sec": elapsed_sec,
            "created_at": item.get("created_at") or "",
            "started_at": item.get("started_at") or "",
            "completed_at": item.get("completed_at") or "",
            "updated_at": item.get("updated_at") or "",
        }
        return out

    @classmethod
    def _compute_positions(cls, conn, row: Any) -> tuple[Optional[int], Optional[int]]:
        status = row["status"]
        if status == "running":
            return 1, 0
        if status != "queued":
            return None, None
        running_cnt = conn.execute(
            "SELECT COUNT(*) FROM render_queue WHERE status = 'running'"
        ).fetchone()[0]
        row_prio = int(row["priority"] or 0) if "priority" in row.keys() else 0
        earlier_queued = conn.execute(
            """
            SELECT COUNT(*) FROM render_queue
            WHERE status = 'queued'
              AND (priority > ? OR (priority = ? AND queue_seq < ?))
            """,
            (row_prio, row_prio, row["queue_seq"]),
        ).fetchone()[0]
        ahead = int(running_cnt) + int(earlier_queued)
        return ahead + 1, ahead

    @classmethod
    def _resolve_production_defaults(cls, conn, channel_id: str, visual_style: Optional[str]) -> Dict[str, Any]:
        prefs = dict(get_studio_preferences(conn))
        ch = conn.execute(
            "SELECT default_language, visual_style, default_hashtags FROM channels WHERE channel_id = ?",
            (channel_id,),
        ).fetchone()
        if ch:
            if ch["default_language"]:
                prefs["default_language"] = ch["default_language"]
            if (not visual_style) and ch["visual_style"]:
                prefs["visual_style"] = ch["visual_style"]
            if ch["default_hashtags"]:
                prefs["default_hashtags"] = ch["default_hashtags"]
        return prefs

    @classmethod
    def enqueue(
        cls,
        channel_id: Optional[str] = "channel_01",
        topic: Optional[str] = None,
        mode: Optional[str] = "AUTO",
        force_engine: Optional[str] = None,
        visual_style: Optional[str] = None,
        production_mode: Optional[str] = None,
        category: Optional[str] = None,
        subcategory: Optional[str] = None,
        task_id: Optional[str] = None,
        auto_start: bool = True,
        priority: bool = False,
    ) -> Dict[str, Any]:
        """Persists a new video job into the sequential SQLite queue and returns immediately."""
        cls._ensure_ready()
        clean_topic = (topic or "").strip()
        clean_mode = (mode or "AUTO").strip().upper() or "AUTO"
        clean_engine = (force_engine or "").strip()
        clean_cat = (category or "").strip()
        clean_sub = (subcategory or "").strip()
        prio_val = 1 if priority else 0
        tid = (task_id or "").strip() or f"task_{uuid.uuid4().hex}"
        now_iso = get_iso_now()

        with cls._lock:
            with get_db() as conn:
                resolved_cid = cls._resolve_channel_id(conn, channel_id)
                eff_requested_style = (production_mode or visual_style or "").strip() or None
                resolved_prefs = cls._resolve_production_defaults(conn, resolved_cid, eff_requested_style)
                clean_style = (
                    (eff_requested_style or "")
                    or str(resolved_prefs.get("visual_style") or "smart_hybrid")
                ) or "smart_hybrid"

                conn.execute(
                    """
                    INSERT INTO render_queue (
                        task_id, channel_id, topic, mode, force_engine, visual_style,
                        category, subcategory, status, current_step, current_step_label,
                        progress_percent, priority, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'queued', 'step-research', ?, 0, ?, ?, ?)
                    """,
                    (
                        tid, resolved_cid, clean_topic, clean_mode, clean_engine,
                        clean_style, clean_cat, clean_sub, "Waiting in queue...", prio_val, now_iso, now_iso,
                    ),
                )
                row = conn.execute("SELECT * FROM render_queue WHERE task_id = ?", (tid,)).fetchone()
                pos, ahead = cls._compute_positions(conn, row)
                initial_label = (
                    "Queued (#1 — starting now...)"
                    if pos == 1
                    else f"Queued at position #{pos}..."
                )
                conn.execute(
                    "UPDATE render_queue SET current_step_label = ? WHERE task_id = ?",
                    (initial_label, tid),
                )
                conn.execute(
                    """
                    INSERT OR REPLACE INTO pipeline_tasks (
                        task_id, channel_id, topic, research_notes, virality_score,
                        hook, script_text, visual_prompts, duration_sec, stage,
                        checkpoint_stage, render_engine, visual_theme,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, 0.0, '', '', '[]', 45, 'queued', 'APPROVED', ?, '', ?, ?)
                    """,
                    (
                        tid, resolved_cid, clean_topic or "Autonomous Trending Topic",
                        json.dumps({"studio_preferences": resolved_prefs}, ensure_ascii=False),
                        clean_engine or "remotion_ui", now_iso, now_iso,
                    ),
                )
                row = conn.execute("SELECT * FROM render_queue WHERE task_id = ?", (tid,)).fetchone()
                formatted = cls._format_row(row, queue_position=pos, queued_ahead=ahead)

            if auto_start:
                cls.start_worker()
            else:
                cls._wakeup.notify_all()

        return {
            "success": True,
            "queued": True,
            "priority": bool(prio_val),
            "task_id": tid,
            "job_id": tid,
            "channel_id": resolved_cid,
            "topic": formatted["topic"],
            "status": formatted["status"],
            "queue_position": formatted["queue_position"],
            "queued_ahead": formatted["queued_ahead"],
            "production_defaults": resolved_prefs,
            "message": f"Added to render queue (#{formatted['queue_position']})",
        }

    @classmethod
    def cancel(cls, task_id: str) -> Dict[str, Any]:
        """Safely cancels a queued (not yet running) job."""
        cls._ensure_ready()
        now_iso = get_iso_now()
        with cls._lock:
            with get_db() as conn:
                row = conn.execute(
                    "SELECT * FROM render_queue WHERE task_id = ?", (task_id,)
                ).fetchone()
                if not row:
                    raise KeyError(f"Queue job {task_id} not found")
                if row["status"] != "queued":
                    raise ValueError(
                        f"Cannot cancel job {task_id} because status is '{row['status']}'"
                    )
                cur = conn.execute(
                    """
                    UPDATE render_queue
                    SET status = 'cancelled',
                        current_step_label = 'Cancelled by user',
                        completed_at = ?,
                        updated_at = ?
                    WHERE task_id = ? AND status = 'queued'
                    """,
                    (now_iso, now_iso, task_id),
                )
                if cur.rowcount == 0:
                    raise ValueError(f"Job {task_id} already started before cancellation")
                conn.execute(
                    """
                    UPDATE pipeline_tasks
                    SET stage = 'cancelled', last_error = 'Cancelled by user', updated_at = ?
                    WHERE task_id = ?
                    """,
                    (now_iso, task_id),
                )
                updated = conn.execute(
                    "SELECT * FROM render_queue WHERE task_id = ?", (task_id,)
                ).fetchone()
                return {
                    "success": True,
                    **cls._format_row(updated, queue_position=None, queued_ahead=None),
                }

    @classmethod
    def retry(cls, task_id: str, auto_start: bool = True) -> Dict[str, Any]:
        """Re-enqueues a failed or cancelled job cleanly at the back of the queue."""
        cls._ensure_ready()
        now_iso = get_iso_now()
        with cls._lock:
            with get_db() as conn:
                row = conn.execute(
                    "SELECT * FROM render_queue WHERE task_id = ?", (task_id,)
                ).fetchone()
                if not row:
                    raise KeyError(f"Queue job {task_id} not found")
                if row["status"] not in ("failed", "cancelled"):
                    raise ValueError(
                        f"Only failed or cancelled jobs can be retried (current status: '{row['status']}')"
                    )
                payload = dict(row)
                conn.execute("DELETE FROM render_queue WHERE task_id = ?", (task_id,))
                running_cnt = conn.execute(
                    "SELECT COUNT(*) FROM render_queue WHERE status = 'running'"
                ).fetchone()[0]
                queued_cnt = conn.execute(
                    "SELECT COUNT(*) FROM render_queue WHERE status = 'queued'"
                ).fetchone()[0]
                ahead = int(running_cnt) + int(queued_cnt)
                pos = ahead + 1
                conn.execute(
                    """
                    INSERT INTO render_queue (
                        task_id, channel_id, topic, mode, force_engine, visual_style,
                        category, subcategory, status, current_step, current_step_label,
                        progress_percent, error_message, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'queued', 'step-research', ?, 0, '', ?, ?)
                    """,
                    (
                        task_id,
                        payload["channel_id"],
                        payload.get("topic") or "",
                        payload.get("mode") or "AUTO",
                        payload.get("force_engine") or "",
                        payload.get("visual_style") or "paper_documentary",
                        payload.get("category") or "",
                        payload.get("subcategory") or "",
                        f"Retrying in queue (#{pos})...",
                        now_iso,
                        now_iso,
                    ),
                )
                conn.execute(
                    """
                    UPDATE pipeline_tasks
                    SET stage = 'queued', last_error = '', updated_at = ?
                    WHERE task_id = ?
                    """,
                    (now_iso, task_id),
                )
                new_row = conn.execute(
                    "SELECT * FROM render_queue WHERE task_id = ?", (task_id,)
                ).fetchone()
                formatted = cls._format_row(new_row, queue_position=pos, queued_ahead=ahead)

            if auto_start:
                cls.start_worker()
            else:
                cls._wakeup.notify_all()

        return {
            "success": True,
            "retried": True,
            "message": f"Re-queued (#{formatted['queue_position']})",
            **formatted,
        }

    @classmethod
    def get_status(cls, task_id: str) -> Optional[Dict[str, Any]]:
        """Returns the current queue status, stage progress, and result for a task_id."""
        cls._ensure_ready()
        with get_db() as conn:
            row = conn.execute(
                "SELECT * FROM render_queue WHERE task_id = ?", (task_id,)
            ).fetchone()
            if not row:
                return None
            pos, ahead = cls._compute_positions(conn, row)
            return cls._format_row(row, queue_position=pos, queued_ahead=ahead)

    @classmethod
    def list_queue(cls, limit_recent: int = 20) -> Dict[str, Any]:
        """Returns active rendering job, upcoming queued jobs with positions, and recent history."""
        cls._ensure_ready()
        with get_db() as conn:
            active_row = conn.execute(
                "SELECT * FROM render_queue WHERE status = 'running' ORDER BY queue_seq ASC LIMIT 1"
            ).fetchone()
            queued_rows = conn.execute(
                "SELECT * FROM render_queue WHERE status = 'queued' ORDER BY priority DESC, queue_seq ASC"
            ).fetchall()
            recent_rows = conn.execute(
                """
                SELECT * FROM render_queue
                WHERE status IN ('completed', 'failed', 'cancelled')
                ORDER BY COALESCE(NULLIF(completed_at, ''), updated_at) DESC, queue_seq DESC
                LIMIT ?
                """,
                (max(1, min(100, int(limit_recent))),),
            ).fetchall()
            counts_rows = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM render_queue GROUP BY status"
            ).fetchall()
            counts = {r["status"]: int(r["cnt"]) for r in counts_rows}

        active = cls._format_row(active_row, queue_position=1, queued_ahead=0) if active_row else None
        running_offset = 1 if active else 0
        queued: List[Dict[str, Any]] = []
        for idx, qrow in enumerate(queued_rows):
            ahead = running_offset + idx
            queued.append(cls._format_row(qrow, queue_position=ahead + 1, queued_ahead=ahead))
        recent = [cls._format_row(rrow) for rrow in recent_rows]

        running_cnt = 1 if active else 0
        queued_cnt = len(queued)
        return {
            "active": active,
            "queued": queued,
            "recent": recent,
            "running_count": running_cnt,
            "queued_count": queued_cnt,
            "pending_count": running_cnt + queued_cnt,
            "completed_count": counts.get("completed", 0),
            "failed_count": counts.get("failed", 0),
            "cancelled_count": counts.get("cancelled", 0),
            "worker_alive": bool(cls._worker_thread and cls._worker_thread.is_alive()),
        }

    @classmethod
    def _claim_next_job(cls) -> Optional[Dict[str, Any]]:
        now_iso = get_iso_now()
        with cls._lock:
            with get_db() as conn:
                already = conn.execute(
                    "SELECT 1 FROM render_queue WHERE status = 'running' LIMIT 1"
                ).fetchone()
                if already:
                    return None
                nxt = conn.execute(
                    "SELECT * FROM render_queue WHERE status = 'queued' ORDER BY priority DESC, queue_seq ASC LIMIT 1"
                ).fetchone()
                if not nxt:
                    return None
                tid = nxt["task_id"]
                cur = conn.execute(
                    """
                    UPDATE render_queue
                    SET status = 'running',
                        current_step = 'step-research',
                        current_step_label = '1/6 Live Research...',
                        progress_percent = 3,
                        started_at = ?,
                        updated_at = ?
                    WHERE task_id = ? AND status = 'queued'
                    """,
                    (now_iso, now_iso, tid),
                )
                if cur.rowcount == 0:
                    return None
                conn.execute(
                    "UPDATE pipeline_tasks SET stage = 'running', updated_at = ? WHERE task_id = ?",
                    (now_iso, tid),
                )
                claimed = conn.execute(
                    "SELECT * FROM render_queue WHERE task_id = ?", (tid,)
                ).fetchone()
                return dict(claimed) if claimed else None

    @classmethod
    def _execute_claimed_job(cls, job: Dict[str, Any]) -> None:
        tid = job["task_id"]
        locked_topic = (job.get("topic") or "").strip() or None

        def _on_progress(step_id: str, label: str, pct: int) -> None:
            now_iso = get_iso_now()
            try:
                with get_db() as conn:
                    conn.execute(
                        """
                        UPDATE render_queue
                        SET current_step = ?,
                            current_step_label = ?,
                            progress_percent = MAX(progress_percent, ?),
                            updated_at = ?
                        WHERE task_id = ? AND status = 'running'
                        """,
                        (str(step_id), str(label), int(pct), now_iso, tid),
                    )
            except Exception:
                pass

        set_progress_callback(_on_progress)
        try:
            with cls._lock:
                runner = cls._executor
            if runner is not None:
                result = runner(job)
            else:
                with get_db() as conn:
                    resolved_prefs = cls._resolve_production_defaults(
                        conn, job["channel_id"], job.get("visual_style")
                    )
                result = AgenticBrain.generate_video_with_agentic_brain(
                    channel_id=job["channel_id"],
                    mode=job.get("mode") or "AUTO",
                    topic_suggestion=locked_topic,
                    force_engine=(job.get("force_engine") or None),
                    custom_topic=locked_topic,
                    visual_style=job.get("visual_style") or "paper_documentary",
                    task_id=tid,
                    studio_prefs=resolved_prefs,
                )

            now_iso = get_iso_now()
            res_dict = result if isinstance(result, dict) else {"result": result}
            final_status = "completed"
            step_label = "6/6 QC & Master Complete"
            pct = 100
            if res_dict.get("status") == "CHECKPOINT_PAUSED":
                step_label = "Paused at Checkpoint A"

            with get_db() as conn:
                conn.execute(
                    """
                    UPDATE render_queue
                    SET status = ?,
                        topic = COALESCE(NULLIF(?, ''), topic),
                        current_step = 'step-critic',
                        current_step_label = ?,
                        progress_percent = ?,
                        duration_sec = ?,
                        virality_score = ?,
                        qa_score = ?,
                        video_path = ?,
                        result_json = ?,
                        completed_at = ?,
                        updated_at = ?
                    WHERE task_id = ?
                    """,
                    (
                        final_status,
                        str(res_dict.get("topic") or ""),
                        step_label,
                        pct,
                        float(res_dict.get("duration_sec") or 0.0),
                        float(res_dict.get("virality_score") or 0.0),
                        float(res_dict.get("qa_score") or 0.0),
                        str(res_dict.get("video_path") or ""),
                        json.dumps(res_dict, ensure_ascii=False, default=str),
                        now_iso,
                        now_iso,
                        tid,
                    ),
                )
        except Exception as exc:
            err_msg = (str(exc) or repr(exc))[:1200]
            log.error("[RenderQueue] Job %s failed: %s", tid, err_msg, exc_info=True)
            now_iso = get_iso_now()
            with get_db() as conn:
                conn.execute(
                    """
                    UPDATE render_queue
                    SET status = 'failed',
                        current_step_label = ?,
                        error_message = ?,
                        completed_at = ?,
                        updated_at = ?
                    WHERE task_id = ?
                    """,
                    (f"Failed: {err_msg[:90]}", err_msg, now_iso, now_iso, tid),
                )
                conn.execute(
                    """
                    UPDATE pipeline_tasks
                    SET stage = 'failed', last_error = ?, updated_at = ?
                    WHERE task_id = ?
                    """,
                    (err_msg, now_iso, tid),
                )
        finally:
            clear_progress_callback()

    @classmethod
    def _worker_loop(cls) -> None:
        while True:
            with cls._lock:
                if cls._stop_requested:
                    return
                job = cls._claim_next_job()
                if not job:
                    cls._wakeup.wait(timeout=2.0)
                    continue
            cls._execute_claimed_job(job)
