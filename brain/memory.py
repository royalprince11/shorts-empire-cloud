"""
Self-Learning Brain Memory & Approval Queue Layer:
- Local SQLite (brain_data/brain_memory.db) + automatic Supabase REST sync when configured.
- Tracks watched creators, viral outliers, trained playbooks, AND scheduled_posts with versioned revision history.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "brain_data"
DB_PATH = DATA_DIR / "brain_memory.db"
IST = timezone(timedelta(hours=5, minutes=30))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ist_now() -> datetime:
    return datetime.now(IST)


class BrainMemory:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
        self.sb_key = (
            (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
            or (os.getenv("SUPABASE_KEY") or "").strip()
        )
        self.last_sync_error: str = ""
        self.last_synced_at: str = ""
        self._init_db()
        if self.cloud_enabled:
            self.sync_from_cloud()

    @property
    def cloud_enabled(self) -> bool:
        return bool(self.sb_url and self.sb_key)

    def _conn(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path))
        con.row_factory = sqlite3.Row
        return con

    def _init_db(self) -> None:
        with self._conn() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS watchlist_channels (
                    handle TEXT PRIMARY KEY,
                    channel_id TEXT,
                    niche TEXT NOT NULL,
                    display_name TEXT,
                    median_views INTEGER DEFAULT 0,
                    last_scanned_at TEXT
                );
                CREATE TABLE IF NOT EXISTS viral_outliers (
                    video_id TEXT PRIMARY KEY,
                    channel_handle TEXT NOT NULL,
                    niche TEXT NOT NULL,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL,
                    published_at TEXT,
                    views INTEGER DEFAULT 0,
                    median_views INTEGER DEFAULT 0,
                    outlier_score REAL DEFAULT 1.0,
                    views_per_hour REAL DEFAULT 0.0,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS niche_playbooks (
                    niche TEXT PRIMARY KEY,
                    winning_hooks_json TEXT DEFAULT '[]',
                    viral_angles_json TEXT DEFAULT '[]',
                    recommended_style TEXT DEFAULT 'aevy_doc',
                    avoid_patterns_json TEXT DEFAULT '[]',
                    top_ideas_json TEXT DEFAULT '[]',
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS scheduled_posts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    niche TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    style TEXT DEFAULT 'aevy_doc',
                    mode TEXT DEFAULT 'scheduled',
                    scheduled_for_ist TEXT NOT NULL,
                    video_path TEXT DEFAULT '',
                    script_json TEXT DEFAULT '{}',
                    feedback_log_json TEXT DEFAULT '[]',
                    version INTEGER DEFAULT 1,
                    status TEXT DEFAULT 'pending_approval',
                    tg_message_id INTEGER DEFAULT 0,
                    reminder_sent INTEGER DEFAULT 0,
                    created_at TEXT,
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS produced_videos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    niche TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    style TEXT,
                    video_path TEXT,
                    status TEXT DEFAULT 'rendered',
                    created_at TEXT
                );
                """
            )

    def _sb_headers(self, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        h: Dict[str, str] = {
            "apikey": self.sb_key,
            "Content-Type": "application/json",
        }
        if self.sb_key.startswith("eyJ"):
            h["Authorization"] = f"Bearer {self.sb_key}"
        if extra:
            h.update(extra)
        return h

    def _sb_upsert(self, table: str, rows: List[Dict[str, Any]], on_conflict: str) -> bool:
        if not self.cloud_enabled or not rows:
            return False
        try:
            url = f"{self.sb_url}/rest/v1/{table}?on_conflict={on_conflict}"
            headers = self._sb_headers({"Prefer": "resolution=merge-duplicates,return=minimal"})
            with httpx.Client(timeout=15.0) as client:
                r = client.post(url, headers=headers, json=rows)
            if r.status_code not in (200, 201, 204):
                self.last_sync_error = f"{table} HTTP {r.status_code}: {r.text[:140]}"
                print(f"[Brain-Cloud WARN] Supabase {self.last_sync_error}")
                return False
            self.last_synced_at = utc_now()
            return True
        except Exception as exc:
            self.last_sync_error = f"{table}: {exc}"
            print(f"[Brain-Cloud WARN] Supabase {table} sync skipped: {exc}")
            return False

    def _sb_storage_put_json(self, path_in_bucket: str, data: Any) -> bool:
        if not self.cloud_enabled:
            return False
        try:
            headers = {
                "apikey": self.sb_key,
                "Authorization": f"Bearer {self.sb_key}",
                "Content-Type": "application/json",
                "x-upsert": "true",
            }
            with httpx.Client(timeout=12.0) as client:
                r = client.post(
                    f"{self.sb_url}/storage/v1/object/shorts-vault/{path_in_bucket}",
                    headers=headers,
                    content=json.dumps(data, ensure_ascii=False).encode("utf-8"),
                )
            return r.status_code in (200, 201)
        except Exception:
            return False

    def _sb_select(self, table: str, limit: int = 200) -> List[Dict[str, Any]]:
        if not self.cloud_enabled:
            return []
        try:
            url = f"{self.sb_url}/rest/v1/{table}?select=*&limit={limit}"
            with httpx.Client(timeout=15.0) as client:
                r = client.get(url, headers=self._sb_headers())
            if r.status_code == 200 and isinstance(r.json(), list):
                return r.json()
            print(f"[Brain-Cloud WARN] Supabase pull {table} HTTP {r.status_code}: {r.text[:120]}")
        except Exception as exc:
            print(f"[Brain-Cloud WARN] Supabase pull {table} skipped: {exc}")
        return []

    def sync_from_cloud(self) -> Dict[str, int]:
        """Hydrate local SQLite from Supabase (essential for fresh GitHub Actions runners)."""
        counts = {"watchlist": 0, "playbooks": 0, "produced": 0, "scheduled": 0}
        if not self.cloud_enabled:
            return counts
        with self._conn() as con:
            for r in self._sb_select("watchlist_channels", limit=300):
                if r.get("handle") and r.get("niche"):
                    con.execute(
                        """
                        INSERT INTO watchlist_channels (handle, channel_id, niche, display_name, median_views, last_scanned_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(handle) DO UPDATE SET
                            channel_id=CASE WHEN excluded.channel_id != '' THEN excluded.channel_id ELSE watchlist_channels.channel_id END,
                            median_views=MAX(watchlist_channels.median_views, excluded.median_views),
                            last_scanned_at=CASE WHEN excluded.last_scanned_at > watchlist_channels.last_scanned_at THEN excluded.last_scanned_at ELSE watchlist_channels.last_scanned_at END
                        """,
                        (
                            str(r["handle"]),
                            str(r.get("channel_id") or ""),
                            str(r["niche"]),
                            str(r.get("display_name") or r["handle"]),
                            int(r.get("median_views") or 0),
                            str(r.get("last_scanned_at") or ""),
                        ),
                    )
                    counts["watchlist"] += 1

            for r in self._sb_select("niche_playbooks", limit=50):
                if r.get("niche"):
                    con.execute(
                        """
                        INSERT INTO niche_playbooks (niche, winning_hooks_json, viral_angles_json, recommended_style, avoid_patterns_json, top_ideas_json, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(niche) DO UPDATE SET
                            winning_hooks_json=excluded.winning_hooks_json,
                            viral_angles_json=excluded.viral_angles_json,
                            recommended_style=excluded.recommended_style,
                            avoid_patterns_json=excluded.avoid_patterns_json,
                            top_ideas_json=excluded.top_ideas_json,
                            updated_at=excluded.updated_at
                        WHERE excluded.updated_at >= COALESCE(niche_playbooks.updated_at, '')
                        """,
                        (
                            str(r["niche"]),
                            json.dumps(r["winning_hooks_json"], ensure_ascii=False) if isinstance(r.get("winning_hooks_json"), list) else str(r.get("winning_hooks_json") or "[]"),
                            json.dumps(r["viral_angles_json"], ensure_ascii=False) if isinstance(r.get("viral_angles_json"), list) else str(r.get("viral_angles_json") or "[]"),
                            str(r.get("recommended_style") or "aevy_doc"),
                            json.dumps(r["avoid_patterns_json"], ensure_ascii=False) if isinstance(r.get("avoid_patterns_json"), list) else str(r.get("avoid_patterns_json") or "[]"),
                            json.dumps(r["top_ideas_json"], ensure_ascii=False) if isinstance(r.get("top_ideas_json"), list) else str(r.get("top_ideas_json") or "[]"),
                            str(r.get("updated_at") or ""),
                        ),
                    )
                    counts["playbooks"] += 1

            existing_topics = {
                str(x["topic"]).strip().lower()
                for x in con.execute("SELECT topic FROM produced_videos").fetchall()
            }
            for r in self._sb_select("produced_videos", limit=200):
                t = str(r.get("topic") or "").strip()
                if t and t.lower() not in existing_topics:
                    con.execute(
                        "INSERT INTO produced_videos (niche, topic, style, video_path, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (
                            str(r.get("niche") or "breaking_news"),
                            t,
                            str(r.get("style") or "aevy_doc"),
                            str(r.get("video_path") or ""),
                            str(r.get("status") or "rendered"),
                            str(r.get("created_at") or utc_now()),
                        ),
                    )
                    existing_topics.add(t.lower())
                    counts["produced"] += 1

            for r in self._sb_select("scheduled_posts", limit=150):
                if r.get("topic") and r.get("scheduled_for_ist"):
                    sj = r.get("script_json")
                    sj_str = json.dumps(sj, ensure_ascii=False) if isinstance(sj, dict) else str(sj or "{}")
                    fb = r.get("feedback_log")
                    fb_str = json.dumps(fb, ensure_ascii=False) if isinstance(fb, list) else str(fb or "[]")
                    rid = int(r["id"]) if r.get("id") else None
                    if rid:
                        con.execute(
                            """
                            INSERT INTO scheduled_posts (id, niche, topic, style, mode, scheduled_for_ist, video_path, script_json, feedback_log_json, version, status, tg_message_id, reminder_sent, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(id) DO UPDATE SET
                                status=excluded.status,
                                scheduled_for_ist=excluded.scheduled_for_ist,
                                video_path=CASE WHEN excluded.video_path != '' THEN excluded.video_path ELSE scheduled_posts.video_path END,
                                script_json=excluded.script_json,
                                feedback_log_json=excluded.feedback_log_json,
                                version=excluded.version,
                                updated_at=excluded.updated_at
                            WHERE COALESCE(excluded.updated_at, '') >= COALESCE(scheduled_posts.updated_at, '')
                            """,
                            (
                                rid,
                                str(r.get("niche") or "breaking_news"),
                                str(r["topic"]),
                                str(r.get("style") or "aevy_doc"),
                                str(r.get("mode") or "scheduled"),
                                str(r["scheduled_for_ist"]),
                                str(r.get("video_path") or ""),
                                sj_str,
                                fb_str,
                                int(r.get("version") or 1),
                                str(r.get("status") or "pending_approval"),
                                int(r.get("tg_message_id") or 0),
                                1 if r.get("reminder_sent") else 0,
                                str(r.get("created_at") or utc_now()),
                                str(r.get("updated_at") or utc_now()),
                            ),
                        )
                        counts["scheduled"] += 1
        self.last_synced_at = utc_now()
        return counts

    def _push_scheduled_post_cloud(self, post: Optional[Dict[str, Any]]) -> None:
        if not self.cloud_enabled or not post:
            return
        row = {
            "id": int(post["id"]),
            "niche": str(post["niche"]),
            "topic": str(post["topic"]),
            "style": str(post.get("style") or "aevy_doc"),
            "mode": str(post.get("mode") or "scheduled"),
            "scheduled_for_ist": str(post["scheduled_for_ist"]),
            "video_path": str(post.get("video_path") or ""),
            "script_json": post.get("script_plan") or {},
            "feedback_log": post.get("feedback_log") or [],
            "version": int(post.get("version") or 1),
            "status": str(post.get("status") or "pending_approval"),
            "tg_message_id": int(post.get("tg_message_id") or 0),
            "reminder_sent": bool(post.get("reminder_sent", False)),
            "created_at": str(post.get("created_at") or utc_now()),
            "updated_at": str(post.get("updated_at") or utc_now()),
        }
        self._sb_upsert("scheduled_posts", [row], "id")
        all_posts = self.list_scheduled_posts(statuses=None, limit=60)
        self._sb_storage_put_json("_state/publish_queue.json", {"updated_at": utc_now(), "posts": all_posts})

    def sync_local_to_cloud(self) -> Dict[str, Any]:
        """Push existing local SQLite brain state up to Supabase (including scheduled_posts & publish_queue)."""
        pushed = {"watchlist": 0, "playbooks": 0, "outliers": 0, "produced": 0, "scheduled": 0}
        if not self.cloud_enabled:
            return pushed
        with self._conn() as con:
            wl = [dict(r) for r in con.execute("SELECT * FROM watchlist_channels").fetchall()]
            if wl and self._sb_upsert("watchlist_channels", wl, "handle"):
                pushed["watchlist"] = len(wl)
            pbs = [dict(r) for r in con.execute("SELECT * FROM niche_playbooks").fetchall()]
            if pbs and self._sb_upsert("niche_playbooks", pbs, "niche"):
                pushed["playbooks"] = len(pbs)
            outs = [dict(r) for r in con.execute("SELECT * FROM viral_outliers ORDER BY created_at DESC LIMIT 150").fetchall()]
            if outs and self._sb_upsert("viral_outliers", outs, "video_id"):
                pushed["outliers"] = len(outs)
            prods_raw = [dict(r) for r in con.execute("SELECT niche, topic, style, video_path, status, created_at FROM produced_videos").fetchall()]
            prods = []
            seen_k = set()
            for pr in prods_raw:
                tk = re.sub(r"[^a-z0-9]+", "-", str(pr.get("topic") or "").lower()).strip("-")[:90]
                if tk and tk not in seen_k:
                    seen_k.add(tk)
                    pr["topic_key"] = tk
                    prods.append(pr)
            if prods and self._sb_upsert("produced_videos", prods, "topic_key"):
                pushed["produced"] = len(prods)
            scheds = [self._hydrate_post(r) for r in con.execute("SELECT * FROM scheduled_posts ORDER BY id DESC LIMIT 60").fetchall()]
            sched_rows = []
            for sp in scheds:
                if sp:
                    sched_rows.append({
                        "id": int(sp["id"]),
                        "niche": sp["niche"],
                        "topic": sp["topic"],
                        "style": sp.get("style") or "aevy_doc",
                        "mode": sp.get("mode") or "scheduled",
                        "scheduled_for_ist": sp["scheduled_for_ist"],
                        "video_path": sp.get("video_path") or "",
                        "script_json": sp.get("script_plan") or {},
                        "feedback_log": sp.get("feedback_log") or [],
                        "version": int(sp.get("version") or 1),
                        "status": sp.get("status") or "pending_approval",
                        "tg_message_id": int(sp.get("tg_message_id") or 0),
                        "reminder_sent": bool(sp.get("reminder_sent", False)),
                        "created_at": sp.get("created_at") or utc_now(),
                        "updated_at": sp.get("updated_at") or utc_now(),
                    })
            if sched_rows and self._sb_upsert("scheduled_posts", sched_rows, "id"):
                pushed["scheduled"] = len(sched_rows)
            self._sb_storage_put_json("_state/publish_queue.json", {"updated_at": utc_now(), "posts": [s for s in scheds if s]})
        return pushed


    # --- Watchlist Operations ---
    def seed_watchlist(self, default_map: Dict[str, List[Dict[str, str]]]) -> None:
        with self._conn() as con:
            for niche, chans in default_map.items():
                for c in chans:
                    handle = c["handle"].strip()
                    if not handle.startswith("@"):
                        handle = "@" + handle
                    con.execute(
                        """
                        INSERT OR IGNORE INTO watchlist_channels (handle, channel_id, niche, display_name, median_views, last_scanned_at)
                        VALUES (?, '', ?, ?, 0, '')
                        """,
                        (handle, niche, c.get("name") or handle),
                    )

    def add_channel(self, handle: str, niche: str, display_name: str = "") -> None:
        h = handle.strip()
        if not h.startswith("@"):
            h = "@" + h
        with self._conn() as con:
            con.execute(
                """
                INSERT INTO watchlist_channels (handle, channel_id, niche, display_name, median_views, last_scanned_at)
                VALUES (?, '', ?, ?, 0, '')
                ON CONFLICT(handle) DO UPDATE SET niche=excluded.niche
                """,
                (h, niche.strip().lower(), display_name or h),
            )

    def get_watchlist(self, niche: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._conn() as con:
            if niche:
                rows = con.execute("SELECT * FROM watchlist_channels WHERE niche=? ORDER BY handle", (niche,)).fetchall()
            else:
                rows = con.execute("SELECT * FROM watchlist_channels ORDER BY niche, handle").fetchall()
        return [dict(r) for r in rows]

    def update_channel_meta(self, handle: str, channel_id: str, median_views: int) -> None:
        now = utc_now()
        with self._conn() as con:
            con.execute(
                "UPDATE watchlist_channels SET channel_id=?, median_views=?, last_scanned_at=? WHERE handle=?",
                (channel_id, int(median_views), now, handle),
            )
            row = con.execute("SELECT * FROM watchlist_channels WHERE handle=?", (handle,)).fetchone()
        if row:
            self._sb_upsert("watchlist_channels", [dict(row)], "handle")

    # --- Viral Outliers Operations ---
    def save_outliers(self, items: List[Dict[str, Any]]) -> int:
        if not items:
            return 0
        now = utc_now()
        sb_rows = []
        with self._conn() as con:
            for it in items:
                row = {
                    "video_id": str(it["video_id"]),
                    "channel_handle": str(it["channel_handle"]),
                    "niche": str(it["niche"]),
                    "title": str(it["title"]),
                    "url": str(it["url"]),
                    "published_at": str(it.get("published_at") or ""),
                    "views": int(it.get("views") or 0),
                    "median_views": int(it.get("median_views") or 0),
                    "outlier_score": float(it.get("outlier_score") or 1.0),
                    "views_per_hour": float(it.get("views_per_hour") or 0.0),
                    "created_at": now,
                }
                con.execute(
                    """
                    INSERT INTO viral_outliers
                      (video_id, channel_handle, niche, title, url, published_at, views, median_views, outlier_score, views_per_hour, created_at)
                    VALUES
                      (:video_id, :channel_handle, :niche, :title, :url, :published_at, :views, :median_views, :outlier_score, :views_per_hour, :created_at)
                    ON CONFLICT(video_id) DO UPDATE SET
                      views=excluded.views,
                      median_views=excluded.median_views,
                      outlier_score=excluded.outlier_score,
                      views_per_hour=excluded.views_per_hour,
                      created_at=excluded.created_at
                    """,
                    row,
                )
                sb_rows.append(row)
        self._sb_upsert("viral_outliers", sb_rows, "video_id")
        return len(sb_rows)

    def get_top_outliers(self, niche: Optional[str] = None, limit: int = 15) -> List[Dict[str, Any]]:
        with self._conn() as con:
            if niche:
                rows = con.execute(
                    """
                    SELECT * FROM viral_outliers
                    WHERE niche=?
                    ORDER BY (outlier_score * 0.65 + (CASE WHEN views_per_hour > 500 THEN 1.5 ELSE 0 END)) DESC, views DESC
                    LIMIT ?
                    """,
                    (niche, limit),
                ).fetchall()
            else:
                rows = con.execute(
                    "SELECT * FROM viral_outliers ORDER BY outlier_score DESC, views DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    # --- Playbook Operations ---
    def save_playbook(self, niche: str, playbook: Dict[str, Any]) -> None:
        now = utc_now()
        row = {
            "niche": niche,
            "winning_hooks_json": json.dumps(playbook.get("winning_hooks") or [], ensure_ascii=False),
            "viral_angles_json": json.dumps(playbook.get("viral_angles") or [], ensure_ascii=False),
            "recommended_style": str(playbook.get("recommended_style") or "aevy_doc"),
            "avoid_patterns_json": json.dumps(playbook.get("avoid_patterns") or [], ensure_ascii=False),
            "top_ideas_json": json.dumps(playbook.get("top_ideas") or [], ensure_ascii=False),
            "updated_at": now,
        }
        with self._conn() as con:
            con.execute(
                """
                INSERT INTO niche_playbooks
                    (niche, winning_hooks_json, viral_angles_json, recommended_style, avoid_patterns_json, top_ideas_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(niche) DO UPDATE SET
                    winning_hooks_json=excluded.winning_hooks_json,
                    viral_angles_json=excluded.viral_angles_json,
                    recommended_style=excluded.recommended_style,
                    avoid_patterns_json=excluded.avoid_patterns_json,
                    top_ideas_json=excluded.top_ideas_json,
                    updated_at=excluded.updated_at
                """,
                (
                    row["niche"],
                    row["winning_hooks_json"],
                    row["viral_angles_json"],
                    row["recommended_style"],
                    row["avoid_patterns_json"],
                    row["top_ideas_json"],
                    row["updated_at"],
                ),
            )
        self._sb_upsert("niche_playbooks", [row], "niche")


    def get_playbook(self, niche: str) -> Optional[Dict[str, Any]]:
        with self._conn() as con:
            row = con.execute("SELECT * FROM niche_playbooks WHERE niche=?", (niche,)).fetchone()
        if not row:
            return None
        return {
            "niche": row["niche"],
            "winning_hooks": json.loads(row["winning_hooks_json"] or "[]"),
            "viral_angles": json.loads(row["viral_angles_json"] or "[]"),
            "recommended_style": row["recommended_style"] or "aevy_doc",
            "avoid_patterns": json.loads(row["avoid_patterns_json"] or "[]"),
            "top_ideas": json.loads(row["top_ideas_json"] or "[]"),
            "updated_at": row["updated_at"],
        }

    def get_all_playbooks(self) -> List[Dict[str, Any]]:
        with self._conn() as con:
            rows = con.execute("SELECT niche FROM niche_playbooks ORDER BY niche").fetchall()
        return [pb for r in rows if (pb := self.get_playbook(r["niche"]))]

    # --- Scheduled Posts & Approval Queue Operations ---
    def _hydrate_post(self, row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
        if not row:
            return None
        d = dict(row)
        d["script_plan"] = json.loads(d.pop("script_json", "{}") or "{}")
        d["feedback_log"] = json.loads(d.pop("feedback_log_json", "[]") or "[]")
        d["reminder_sent"] = bool(d.get("reminder_sent", 0))
        return d

    def create_scheduled_post(
        self,
        niche: str,
        topic: str,
        style: str,
        scheduled_for_ist: str,
        video_path: str,
        script_plan: Optional[Dict[str, Any]] = None,
        mode: str = "scheduled",
        status: str = "pending_approval",
    ) -> int:
        now = utc_now()
        sp_json = json.dumps(script_plan or {}, ensure_ascii=False)
        with self._conn() as con:
            cur = con.execute(
                """
                INSERT INTO scheduled_posts
                  (niche, topic, style, mode, scheduled_for_ist, video_path, script_json, feedback_log_json, version, status, tg_message_id, reminder_sent, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, '[]', 1, ?, 0, 0, ?, ?)
                """,
                (niche, topic, style, mode, scheduled_for_ist, video_path, sp_json, status or "pending_approval", now, now),
            )
            did = int(cur.lastrowid)
        self._push_scheduled_post_cloud(self.get_scheduled_post(did))
        return did

    def get_scheduled_post(self, draft_id: int) -> Optional[Dict[str, Any]]:
        with self._conn() as con:
            row = con.execute("SELECT * FROM scheduled_posts WHERE id=?", (int(draft_id),)).fetchone()
        return self._hydrate_post(row)

    def get_post_by_tg_message(self, tg_message_id: int) -> Optional[Dict[str, Any]]:
        with self._conn() as con:
            row = con.execute(
                "SELECT * FROM scheduled_posts WHERE tg_message_id=? ORDER BY id DESC LIMIT 1",
                (int(tg_message_id),),
            ).fetchone()
        return self._hydrate_post(row)

    def get_latest_active_draft(self) -> Optional[Dict[str, Any]]:
        with self._conn() as con:
            row = con.execute(
                "SELECT * FROM scheduled_posts WHERE status IN ('pending_approval', 'revising') ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return self._hydrate_post(row)

    def list_scheduled_posts(self, statuses: Optional[List[str]] = None, limit: int = 15) -> List[Dict[str, Any]]:
        with self._conn() as con:
            if statuses:
                qs = ",".join("?" for _ in statuses)
                rows = con.execute(
                    f"SELECT * FROM scheduled_posts WHERE status IN ({qs}) ORDER BY scheduled_for_ist ASC LIMIT ?",
                    (*statuses, limit),
                ).fetchall()
            else:
                rows = con.execute(
                    "SELECT * FROM scheduled_posts ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [self._hydrate_post(r) for r in rows if r]

    def update_scheduled_post(self, draft_id: int, **fields: Any) -> None:
        if not fields:
            return
        now = utc_now()
        cols = []
        vals = []
        for k, v in fields.items():
            if k == "script_plan":
                cols.append("script_json=?")
                vals.append(json.dumps(v or {}, ensure_ascii=False))
            elif k == "feedback_log":
                cols.append("feedback_log_json=?")
                vals.append(json.dumps(v or [], ensure_ascii=False))
            elif k == "reminder_sent":
                cols.append("reminder_sent=?")
                vals.append(1 if v else 0)
            else:
                cols.append(f"{k}=?")
                vals.append(v)
        cols.append("updated_at=?")
        vals.append(now)
        vals.append(int(draft_id))
        with self._conn() as con:
            con.execute(f"UPDATE scheduled_posts SET {', '.join(cols)} WHERE id=?", vals)
        self._push_scheduled_post_cloud(self.get_scheduled_post(draft_id))

    # --- Produced Videos Log ---
    def log_produced_video(self, niche: str, topic: str, style: str, video_path: str, status: str = "rendered") -> None:
        now = utc_now()
        with self._conn() as con:
            con.execute(
                "INSERT INTO produced_videos (niche, topic, style, video_path, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (niche, topic, style, video_path, status, now),
            )
        tkey = re.sub(r"[^a-z0-9]+", "-", str(topic or "").lower()).strip("-")[:90] or f"vid-{int(datetime.now().timestamp())}"
        self._sb_upsert(
            "produced_videos",
            [{"topic_key": tkey, "niche": niche, "topic": topic, "style": style, "video_path": video_path, "status": status, "created_at": now}],
            "topic_key",
        )


    def get_recent_produced_topics(self, limit: int = 35) -> List[str]:
        with self._conn() as con:
            r1 = con.execute("SELECT topic FROM produced_videos ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            r2 = con.execute("SELECT topic FROM scheduled_posts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        seen = []
        for r in list(r1) + list(r2):
            t = str(r["topic"])
            if t not in seen:
                seen.append(t)
        return seen[:limit]

    def has_recent_duplicate(self, niche: str, topic: str, days: int = 30) -> Optional[str]:
        """Category-aware duplicate topic guard across SQLite + Supabase history."""
        toks = set(re.findall(r"[a-z0-9]{3,}", str(topic or "").lower()))
        if not toks:
            return None
        cutoff_utc = (datetime.now(timezone.utc) - timedelta(days=max(1, int(days)))).isoformat()
        with self._conn() as con:
            rows = con.execute(
                "SELECT topic, created_at FROM produced_videos WHERE niche=? ORDER BY id DESC LIMIT 60",
                (niche,),
            ).fetchall()
            rows += con.execute(
                "SELECT topic, created_at FROM scheduled_posts WHERE niche=? AND status != 'cancelled' ORDER BY id DESC LIMIT 40",
                (niche,),
            ).fetchall()
        for r in rows:
            t_old = str(r["topic"] or "").strip()
            ts_old = str(r["created_at"] or "")
            if ts_old and ts_old < cutoff_utc:
                continue
            otoks = set(re.findall(r"[a-z0-9]{3,}", t_old.lower()))
            if otoks:
                jac = len(toks & otoks) / float(max(1, min(len(toks), len(otoks))))
                if jac >= 0.72 or t_old.lower() == str(topic or "").strip().lower():
                    return t_old
        return None

    def get_real_sync_report(self) -> Dict[str, Any]:
        """Probe live Supabase tables rather than returning fake True booleans."""
        if not self.cloud_enabled:
            return {"status": "Not Configured", "ok": False, "error": "SUPABASE_URL or key missing", "tables": {}}
        tables = {}
        errors = []
        with httpx.Client(timeout=10.0) as client:
            for tbl in ("watchlist_channels", "niche_playbooks", "produced_videos", "scheduled_posts", "studio_videos", "studio_jobs"):
                try:
                    r = client.get(f"{self.sb_url}/rest/v1/{tbl}?select=*&limit=1", headers=self._sb_headers())
                    tables[tbl] = {"ok": r.status_code == 200, "http_status": r.status_code}
                    if r.status_code != 200:
                        errors.append(f"{tbl}:HTTP_{r.status_code}")
                except Exception as exc:
                    tables[tbl] = {"ok": False, "error": str(exc)[:80]}
                    errors.append(f"{tbl}:{exc}")
        ok_n = sum(1 for v in tables.values() if v.get("ok"))
        st = "Synced" if ok_n == len(tables) else ("Partial" if ok_n > 0 else "Error")
        return {
            "status": st,
            "ok": ok_n == len(tables),
            "synced_at": self.last_synced_at or utc_now(),
            "error": " | ".join(errors[:3]),
            "tables": tables,
        }

    def get_training_proof(self) -> Dict[str, Any]:
        """Return concrete storage & self-training proof across SQLite + Supabase."""
        per_niche: Dict[str, Any] = {}
        with self._conn() as con:
            ch_rows = con.execute("SELECT handle, channel_id, niche, display_name, median_views, last_scanned_at FROM watchlist_channels ORDER BY niche, handle").fetchall()
            out_rows = con.execute("SELECT niche, title, channel_handle, views, outlier_score, views_per_hour, created_at FROM viral_outliers ORDER BY outlier_score DESC, views DESC").fetchall()
            pb_rows = con.execute("SELECT niche, recommended_style, winning_hooks_json, viral_angles_json, top_ideas_json, updated_at FROM niche_playbooks ORDER BY niche").fetchall()

        for c in ch_rows:
            d = dict(c)
            slot = per_niche.setdefault(d["niche"], {"channels": [], "outliers_count": 0, "top_outliers": [], "playbook": None})
            slot["channels"].append(d)
        for o in out_rows:
            d = dict(o)
            slot = per_niche.setdefault(d["niche"], {"channels": [], "outliers_count": 0, "top_outliers": [], "playbook": None})
            slot["outliers_count"] += 1
            if len(slot["top_outliers"]) < 5:
                slot["top_outliers"].append(d)
        for p in pb_rows:
            d = dict(p)
            slot = per_niche.setdefault(d["niche"], {"channels": [], "outliers_count": 0, "top_outliers": [], "playbook": None})
            slot["playbook"] = {
                "recommended_style": d.get("recommended_style") or "aevy_doc",
                "hooks_count": len(json.loads(d.get("winning_hooks_json") or "[]")),
                "angles_count": len(json.loads(d.get("viral_angles_json") or "[]")),
                "ideas_count": len(json.loads(d.get("top_ideas_json") or "[]")),
                "updated_at": d.get("updated_at") or "",
            }

        return {
            "storage_locations": {
                "local_sqlite": str(self.db_path),
                "supabase_tables": [
                    "watchlist_channels",
                    "viral_outliers",
                    "niche_playbooks",
                    "produced_videos",
                    "scheduled_posts",
                ],
                "supabase_storage_bucket": "shorts-vault/_state/*",
            },
            "summary": self.stats_summary(),
            "by_niche": per_niche,
        }

    def stats_summary(self) -> Dict[str, Any]:
        with self._conn() as con:
            ch_n = con.execute("SELECT COUNT(*) FROM watchlist_channels").fetchone()[0]
            out_n = con.execute("SELECT COUNT(*) FROM viral_outliers").fetchone()[0]
            pb_n = con.execute("SELECT COUNT(*) FROM niche_playbooks").fetchone()[0]
            pend_n = con.execute("SELECT COUNT(*) FROM scheduled_posts WHERE status='pending_approval'").fetchone()[0]
            appr_n = con.execute("SELECT COUNT(*) FROM scheduled_posts WHERE status='approved'").fetchone()[0]
            vid_n = con.execute("SELECT COUNT(*) FROM produced_videos").fetchone()[0]
        return {
            "channels": ch_n,
            "tracked_videos": out_n,
            "playbooks": pb_n,
            "pending_approval": pend_n,
            "approved_scheduled": appr_n,
            "produced_videos": vid_n,
            "cloud_supabase": self.cloud_enabled and not bool(self.last_sync_error),
            "last_sync_error": self.last_sync_error,
        }
