"""
SQLite Database Layer for Shorts & Reels Empire.
Configured with WAL mode for zero-cost, high-performance concurrency.
Guarantees NO FAKE OR DEMO DATA:
Starts clean with only the 5 initial channels and zero dummy placeholder rows.
"""
import sqlite3
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional
from contextlib import contextmanager
from app.config import (
    DB_PATH, INITIAL_CHANNELS, SANDBOX_MODE_DEFAULT, KILL_SWITCH_DEFAULT,
    STAGING_DIR, READY_DIR, PUBLISHED_DIR, REJECTED_DIR
)

STUDIO_PREF_DEFAULTS: Dict[str, str] = {
    "default_language": "Hinglish",
    "target_duration": "45-55s",
    "voice_pace": "Energetic +15%",
    "subtitle_style": "Bold Kinetic",
    "default_watermark": "@EmpireStudio",
    "default_timezone": "IST +05:30",
    "autopilot_global_enabled": "1",
    "max_daily_renders": "12",
    "auto_cleanup_temp": "1",
}


def get_iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def format_studio_preferences(raw: Dict[str, str]) -> Dict[str, Any]:
    """Converts persisted `studio_settings` string key/values into typed studio preferences."""
    merged = {**STUDIO_PREF_DEFAULTS, **(raw or {})}
    try:
        max_renders = max(1, min(100, int(merged.get("max_daily_renders") or 12)))
    except Exception:
        max_renders = 12
    return {
        "default_language": str(merged["default_language"] or "Hinglish"),
        "target_duration": str(merged["target_duration"] or "45-55s"),
        "voice_pace": str(merged["voice_pace"] or "Energetic +15%"),
        "subtitle_style": str(merged["subtitle_style"] or "Bold Kinetic"),
        "default_watermark": str(merged.get("default_watermark") or ""),
        "default_timezone": str(merged["default_timezone"] or "IST +05:30"),
        "autopilot_global_enabled": str(merged["autopilot_global_enabled"]) in ("1", "true", "True"),
        "max_daily_renders": max_renders,
        "auto_cleanup_temp": str(merged["auto_cleanup_temp"]) in ("1", "true", "True"),
    }


def get_studio_preferences(conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """Reads studio production & automation defaults cleanly from `studio_settings`."""
    def _read(c: sqlite3.Connection) -> Dict[str, Any]:
        exists = c.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='studio_settings'"
        ).fetchone()
        if not exists:
            return format_studio_preferences({})
        now_iso = get_iso_now()
        for k, v in STUDIO_PREF_DEFAULTS.items():
            c.execute(
                "INSERT OR IGNORE INTO studio_settings (key, value, updated_at) VALUES (?, ?, ?)",
                (k, v, now_iso),
            )
        rows = c.execute("SELECT key, value FROM studio_settings").fetchall()
        return format_studio_preferences({r["key"]: r["value"] for r in rows})

    if conn is not None:
        return _read(conn)
    with get_db() as owned:
        return _read(owned)

@contextmanager
def get_db():
    """Provides a thread-safe connection with dictionary-like row access."""
    conn = sqlite3.connect(str(DB_PATH), timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA temp_store=MEMORY;")
    conn.execute("PRAGMA cache_size=-2000;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db(clean_reset: bool = False):
    """
    Initializes database schema and ensures only the 5 initial channels exist.
    Zero dummy/mock video tasks or fake analytics rows are ever created.
    """
    if clean_reset:
        reset_clean_database()
        return

    with get_db() as conn:
        cursor = conn.cursor()

        # 1. Channels Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS channels (
            channel_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            niche TEXT NOT NULL,
            sub_niches TEXT NOT NULL,
            ai_auto_niche_enabled INTEGER DEFAULT 1,
            target_audience TEXT NOT NULL,
            tone_and_style TEXT NOT NULL,
            posting_schedule TEXT NOT NULL,
            youtube_status TEXT DEFAULT 'sandbox_active',
            youtube_channel_name TEXT DEFAULT '',
            youtube_client_id TEXT DEFAULT '',
            youtube_client_secret TEXT DEFAULT '',
            youtube_refresh_token TEXT DEFAULT '',
            youtube_quota_used INTEGER DEFAULT 0,
            instagram_status TEXT DEFAULT 'sandbox_active',
            instagram_account_name TEXT DEFAULT '',
            instagram_access_token TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)

        # Safe migration check: channels extended niche/style/handle metadata
        cursor.execute("PRAGMA table_info(channels)")
        ch_cols = {row["name"]: row for row in cursor.fetchall()}
        for col_name, col_def in (
            ("default_category", "TEXT DEFAULT ''"),
            ("default_subcategory", "TEXT DEFAULT ''"),
            ("default_language", "TEXT DEFAULT 'Hinglish'"),
            ("visual_style", "TEXT DEFAULT 'paper_documentary'"),
            ("default_hashtags", "TEXT DEFAULT ''"),
            ("social_handle", "TEXT DEFAULT ''"),
            ("autopilot_enabled", "INTEGER DEFAULT 0"),
            ("videos_per_day", "INTEGER DEFAULT 1"),
            ("publish_times_ist", "TEXT DEFAULT '[\"18:00\"]'"),
            ("production_mode", "TEXT DEFAULT 'smart_hybrid'"),
        ):
            if col_name not in ch_cols:
                try:
                    cursor.execute(f"ALTER TABLE channels ADD COLUMN {col_name} {col_def}")
                except Exception:
                    pass

        # 2. Pipeline Tasks Table (with research_notes & virality_score)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS pipeline_tasks (
            task_id TEXT PRIMARY KEY,
            channel_id TEXT NOT NULL,
            topic TEXT NOT NULL,
            research_notes TEXT DEFAULT '{}',
            virality_score REAL DEFAULT 0.0,
            virality_notes TEXT DEFAULT '{}',
            hook TEXT NOT NULL,
            script_text TEXT NOT NULL,
            visual_prompts TEXT NOT NULL DEFAULT '[]',
            duration_sec INTEGER DEFAULT 45,
            stage TEXT NOT NULL,
            checkpoint_stage TEXT DEFAULT 'APPROVED',
            format_blueprint TEXT DEFAULT '',
            narrative_framework TEXT DEFAULT '',
            visual_theme TEXT DEFAULT '',
            render_engine TEXT DEFAULT 'remotion_ui',
            video_path TEXT DEFAULT '',
            thumbnail_path TEXT DEFAULT '',
            scheduled_time TEXT DEFAULT '',
            published_time TEXT DEFAULT '',
            retry_count INTEGER DEFAULT 0,
            last_error TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (channel_id) REFERENCES channels (channel_id) ON DELETE CASCADE
        )
        """)

        # Migration check: Ensure existing pipeline_tasks tables have DEFAULT '[]' for visual_prompts and checkpoint_stage
        cursor.execute("PRAGMA table_info(pipeline_tasks)")
        col_info = {row["name"]: row for row in cursor.fetchall()}
        if "checkpoint_stage" not in col_info:
            try:
                cursor.execute("ALTER TABLE pipeline_tasks ADD COLUMN checkpoint_stage TEXT DEFAULT 'APPROVED'")
            except Exception:
                pass
        if "format_blueprint" not in col_info:
            try:
                cursor.execute("ALTER TABLE pipeline_tasks ADD COLUMN format_blueprint TEXT DEFAULT ''")
            except Exception:
                pass
        if "narrative_framework" not in col_info:
            try:
                cursor.execute("ALTER TABLE pipeline_tasks ADD COLUMN narrative_framework TEXT DEFAULT ''")
            except Exception:
                pass
        if "visual_theme" not in col_info:
            try:
                cursor.execute("ALTER TABLE pipeline_tasks ADD COLUMN visual_theme TEXT DEFAULT ''")
            except Exception:
                pass
        if "published_url" not in col_info:
            try:
                cursor.execute("ALTER TABLE pipeline_tasks ADD COLUMN published_url TEXT DEFAULT ''")
            except Exception:
                pass

        # 2b. Persistent Background Render Queue Table (FIFO sequential execution across restarts)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS render_queue (
            queue_seq INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT UNIQUE NOT NULL,
            channel_id TEXT NOT NULL,
            topic TEXT DEFAULT '',
            mode TEXT DEFAULT 'AUTO',
            force_engine TEXT DEFAULT '',
            visual_style TEXT DEFAULT 'paper_documentary',
            category TEXT DEFAULT '',
            subcategory TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'queued',
            current_step TEXT DEFAULT 'step-research',
            current_step_label TEXT DEFAULT 'Waiting in queue...',
            progress_percent INTEGER DEFAULT 0,
            duration_sec REAL DEFAULT 0.0,
            virality_score REAL DEFAULT 0.0,
            qa_score REAL DEFAULT 0.0,
            video_path TEXT DEFAULT '',
            error_message TEXT DEFAULT '',
            result_json TEXT DEFAULT '{}',
            priority INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            started_at TEXT DEFAULT '',
            completed_at TEXT DEFAULT '',
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("PRAGMA table_info(render_queue)")
        rq_cols = {row["name"]: row for row in cursor.fetchall()}
        if "priority" not in rq_cols:
            try:
                cursor.execute("ALTER TABLE render_queue ADD COLUMN priority INTEGER NOT NULL DEFAULT 0")
            except Exception:
                pass
        cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_render_queue_status_seq
        ON render_queue (status, priority DESC, queue_seq)
        """)

        # 2c. Scheduled Jobs Table (One-shot future date/time IST enqueue)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS scheduled_jobs (
            id TEXT PRIMARY KEY,
            channel_id TEXT NOT NULL,
            topic TEXT NOT NULL,
            category TEXT DEFAULT '',
            subcategory TEXT DEFAULT '',
            visual_style TEXT DEFAULT 'paper_documentary',
            run_at_iso TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'scheduled',
            task_id TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (channel_id) REFERENCES channels (channel_id) ON DELETE CASCADE
        )
        """)
        cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_scheduled_jobs_status_run
        ON scheduled_jobs (status, run_at_iso)
        """)

        # 2d. Daily Channel Auto-Pilot Rules Table (IST daily trend auto-enqueue)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS autopilot_rules (
            id TEXT PRIMARY KEY,
            channel_id TEXT UNIQUE NOT NULL,
            category TEXT NOT NULL DEFAULT 'all',
            subcategory TEXT NOT NULL DEFAULT 'all',
            daily_time_ist TEXT NOT NULL DEFAULT '18:00',
            visual_style TEXT DEFAULT 'paper_documentary',
            enabled INTEGER NOT NULL DEFAULT 1,
            last_run_date TEXT DEFAULT '',
            last_task_id TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            FOREIGN KEY (channel_id) REFERENCES channels (channel_id) ON DELETE CASCADE
        )
        """)
        cursor.execute("PRAGMA table_info(autopilot_rules)")
        ap_cols = {row["name"]: row for row in cursor.fetchall()}
        for col_name, col_def in (
            ("videos_per_day", "INTEGER NOT NULL DEFAULT 1"),
            ("publish_times_ist", "TEXT NOT NULL DEFAULT '[\"18:00\"]'"),
            ("production_mode", "TEXT NOT NULL DEFAULT 'smart_hybrid'"),
        ):
            if col_name not in ap_cols:
                try:
                    cursor.execute(f"ALTER TABLE autopilot_rules ADD COLUMN {col_name} {col_def}")
                except Exception:
                    pass

        # 3. Tracked Creators Table (Multi-Creator YouTube & Instagram Intelligence)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS tracked_creators (
            creator_id TEXT PRIMARY KEY,
            channel_id TEXT NOT NULL,
            platform TEXT NOT NULL, -- 'youtube' | 'instagram'
            handle_or_channel_id TEXT NOT NULL,
            display_name TEXT NOT NULL,
            niche_tag TEXT DEFAULT '',
            status TEXT DEFAULT 'ACTIVE', -- 'ACTIVE', 'SYNCED', 'API_REQUIRED', 'MANUAL_IMPORT'
            last_synced_at TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            created_at TEXT DEFAULT '',
            FOREIGN KEY (channel_id) REFERENCES channels (channel_id) ON DELETE CASCADE
        )
        """)
        cursor.execute("PRAGMA table_info(tracked_creators)")
        tc_cols = {row["name"]: row for row in cursor.fetchall()}
        if "created_at" not in tc_cols:
            try:
                cursor.execute("ALTER TABLE tracked_creators ADD COLUMN created_at TEXT DEFAULT ''")
            except Exception:
                pass

        # 4. Creator Content Snapshots Table (Winning Hooks & Formats)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS creator_content_snapshots (
            snapshot_id TEXT PRIMARY KEY,
            creator_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            platform TEXT NOT NULL,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            published_at TEXT NOT NULL,
            views INTEGER DEFAULT 0,
            likes INTEGER DEFAULT 0,
            duration_sec INTEGER DEFAULT 0,
            extracted_hook TEXT DEFAULT '',
            transcript_excerpt TEXT DEFAULT '',
            detected_format TEXT DEFAULT '',
            viral_velocity_score REAL DEFAULT 0.0,
            synced_at TEXT NOT NULL,
            FOREIGN KEY (creator_id) REFERENCES tracked_creators (creator_id) ON DELETE CASCADE
        )
        """)

        # 5. Live Trend Signals Table (Google Trends, News RSS, Reddit, Wikipedia)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS trend_signals (
            trend_id TEXT PRIMARY KEY,
            channel_id TEXT NOT NULL,
            niche TEXT NOT NULL,
            source TEXT NOT NULL,
            title TEXT NOT NULL,
            summary TEXT DEFAULT '',
            url TEXT DEFAULT '',
            trend_score REAL DEFAULT 0.0,
            discovered_at TEXT NOT NULL,
            used_in_task_id TEXT DEFAULT ''
        )
        """)

        # 6. Quality Audits Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS quality_audits (
            audit_id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL,
            hook_score REAL DEFAULT 0.0,
            caption_sync_score REAL DEFAULT 0.0,
            visual_pacing_score REAL DEFAULT 0.0,
            license_score REAL DEFAULT 100.0,
            overall_score REAL DEFAULT 0.0,
            verdict TEXT DEFAULT 'PENDING',
            details_json TEXT DEFAULT '{}',
            created_at TEXT NOT NULL,
            FOREIGN KEY (task_id) REFERENCES pipeline_tasks (task_id) ON DELETE CASCADE
        )
        """)

        # 7. Content Calendar Table (Automated Multi-Day Scheduling)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS content_calendar (
            calendar_id TEXT PRIMARY KEY,
            channel_id TEXT NOT NULL,
            scheduled_date TEXT NOT NULL,
            scheduled_time TEXT NOT NULL,
            title TEXT NOT NULL,
            topic TEXT NOT NULL,
            hook TEXT NOT NULL,
            format_style TEXT NOT NULL,
            target_duration_sec INTEGER DEFAULT 45,
            inspiration_creator TEXT DEFAULT '',
            recommended_engine TEXT DEFAULT 'remotion_ui',
            status TEXT DEFAULT 'PLANNED',
            task_id TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (channel_id) REFERENCES channels (channel_id) ON DELETE CASCADE
        )
        """)

        # 8. Batch Jobs Table (Multi-Creator Background Synchronization)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS batch_jobs (
            job_id TEXT PRIMARY KEY,
            channel_id TEXT NOT NULL,
            status TEXT NOT NULL,
            total_channels INTEGER DEFAULT 0,
            analyzed_channels INTEGER DEFAULT 0,
            progress_percent INTEGER DEFAULT 0,
            result_json TEXT DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)

        # 4. Supervisor Settings Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS supervisor_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """)

        # 4b. Studio User Preferences Table (Production Defaults + Scheduling Preferences)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS studio_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        now_pref = get_iso_now()
        for pk, pv in STUDIO_PREF_DEFAULTS.items():
            cursor.execute(
                "INSERT OR IGNORE INTO studio_settings (key, value, updated_at) VALUES (?, ?, ?)",
                (pk, pv, now_pref),
            )

        # 5. Activity Logs Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS supervisor_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            log_type TEXT NOT NULL,
            task_id TEXT DEFAULT '',
            channel_id TEXT DEFAULT '',
            message TEXT NOT NULL,
            details TEXT DEFAULT '',
            timestamp TEXT NOT NULL
        )
        """)

        # 6. Real Analytics Feedback Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS analytics_feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            niche TEXT NOT NULL,
            views INTEGER DEFAULT 0,
            retention_rate REAL DEFAULT 0.0,
            likes INTEGER DEFAULT 0,
            shares INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0,
            ctr REAL DEFAULT 0.0,
            recorded_at TEXT NOT NULL
        )
        """)

        # 6b. Phase 5: Auto-Packaging & YouTube Publish Packages Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS publish_packages (
            package_id TEXT PRIMARY KEY,
            task_id TEXT UNIQUE NOT NULL,
            channel_id TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            tags_json TEXT DEFAULT '[]',
            video_path TEXT DEFAULT '',
            thumbnail_path TEXT DEFAULT '',
            post_render_audit TEXT DEFAULT 'UNKNOWN',
            upload_status TEXT NOT NULL DEFAULT 'READY_FOR_UPLOAD',
            privacy_status TEXT DEFAULT 'private',
            publish_at TEXT DEFAULT '',
            youtube_video_id TEXT DEFAULT '',
            youtube_url TEXT DEFAULT '',
            error_message TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)

        # 6c. Phase 5: Closed-Loop Per-Video YouTube Analytics Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS video_analytics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            youtube_video_id TEXT DEFAULT '',
            topic TEXT DEFAULT '',
            hook TEXT DEFAULT '',
            niche TEXT DEFAULT '',
            duration_sec REAL DEFAULT 0.0,
            interval_label TEXT DEFAULT '24h',
            views INTEGER DEFAULT 0,
            likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0,
            average_view_duration REAL DEFAULT 0.0,
            average_view_percentage REAL DEFAULT 0.0,
            subscribers_gained INTEGER DEFAULT 0,
            fetched_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_video_analytics_channel_fetched
        ON video_analytics (channel_id, fetched_at DESC)
        """)

        # Initialize Default Settings if not present
        cursor.execute("SELECT COUNT(*) FROM supervisor_settings WHERE key = 'sandbox_mode'")
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                "INSERT INTO supervisor_settings (key, value) VALUES ('sandbox_mode', ?)",
                ("1" if SANDBOX_MODE_DEFAULT else "0",)
            )

        cursor.execute("SELECT COUNT(*) FROM supervisor_settings WHERE key = 'kill_switch'")
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                "INSERT INTO supervisor_settings (key, value) VALUES ('kill_switch', ?)",
                ("1" if KILL_SWITCH_DEFAULT else "0",)
            )

        cursor.execute("SELECT COUNT(*) FROM supervisor_settings WHERE key = 'last_action'")
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                "INSERT INTO supervisor_settings (key, value) VALUES ('last_action', 'System Ready (Clean Database)')",
            )

        # Seed the 5 Default Channels if channels table is empty
        cursor.execute("SELECT COUNT(*) FROM channels")
        if cursor.fetchone()[0] == 0:
            now = get_iso_now()
            for ch in INITIAL_CHANNELS:
                cursor.execute("""
                INSERT INTO channels (
                    channel_id, name, niche, sub_niches, ai_auto_niche_enabled,
                    target_audience, tone_and_style, posting_schedule,
                    youtube_status, instagram_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    ch["channel_id"],
                    ch["name"],
                    ch["niche"],
                    json.dumps(ch["sub_niches"]),
                    1 if ch["ai_auto_niche_enabled"] else 0,
                    ch["target_audience"],
                    ch["tone_and_style"],
                    json.dumps(ch["posting_schedule"]),
                    ch["youtube_status"],
                    ch["instagram_status"],
                    now,
                    now
                ))

        # Seed initial tracked creators for the 5 channels if empty
        cursor.execute("SELECT COUNT(*) FROM tracked_creators")
        if cursor.fetchone()[0] == 0:
            now = get_iso_now()
            initial_creators = [
                ("tc_01_yt", "channel_01", "youtube", "@Psych2go", "Psych2Go", "Dark Psychology & Behavior", "ACTIVE", now, "Top visual psychology hooks"),
                ("tc_01_ig", "channel_01", "instagram", "mindset.therapy", "Mindset Therapy", "Human Behavior", "MANUAL_IMPORT", now, "Viral carousel hooks"),
                ("tc_02_yt", "channel_02", "youtube", "@Fireship", "Fireship Tech", "AI & Developer Tech", "ACTIVE", now, "100-second rapid tech explainers"),
                ("tc_03_yt", "channel_03", "youtube", "@Veritasium", "Veritasium", "Science & Space Mysteries", "ACTIVE", now, "World-class curiosity hooks"),
                ("tc_04_yt", "channel_04", "youtube", "@Mohak_Mangal", "Mohak Mangal", "Facts & India Analysis", "ACTIVE", now, "In-depth Indian societal & scientific breakdown"),
                ("tc_05_yt", "channel_05", "youtube", "@ThinkSchool", "Think School", "Business & Geopolitics", "ACTIVE", now, "Strategic Indian business case studies")
            ]
            for tc in initial_creators:
                cursor.execute("""
                INSERT INTO tracked_creators (
                    creator_id, channel_id, platform, handle_or_channel_id,
                    display_name, niche_tag, status, last_synced_at, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, tc)

def reset_clean_database():
    """Wipes all dummy rows, placeholder tasks, and previous video files."""
    # 1. Clear files from library folders
    for folder in [STAGING_DIR, READY_DIR, PUBLISHED_DIR, REJECTED_DIR]:
        if folder.exists():
            for f in folder.glob("*.*"):
                try:
                    f.unlink()
                except Exception:
                    pass

    # 2. Re-create database cleanly
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DROP TABLE IF EXISTS scheduled_jobs")
        cursor.execute("DROP TABLE IF EXISTS autopilot_rules")
        cursor.execute("DROP TABLE IF EXISTS render_queue")
        cursor.execute("DROP TABLE IF EXISTS batch_jobs")
        cursor.execute("DROP TABLE IF EXISTS content_calendar")
        cursor.execute("DROP TABLE IF EXISTS trend_signals")
        cursor.execute("DROP TABLE IF EXISTS creator_content_snapshots")
        cursor.execute("DROP TABLE IF EXISTS tracked_creators")
        cursor.execute("DROP TABLE IF EXISTS pipeline_tasks")
        cursor.execute("DROP TABLE IF EXISTS quality_audits")
        cursor.execute("DROP TABLE IF EXISTS analytics_feedback")
        cursor.execute("DROP TABLE IF EXISTS supervisor_logs")
        cursor.execute("DROP TABLE IF EXISTS channels")
        cursor.execute("DROP TABLE IF EXISTS supervisor_settings")

    init_db(clean_reset=False)

    with get_db() as conn:
        conn.execute("""
        INSERT INTO supervisor_logs (log_type, channel_id, message, timestamp)
        VALUES ('INFO', 'system', 'Clean database initialized. Ready for real generation.', ?)
        """, (get_iso_now(),))
