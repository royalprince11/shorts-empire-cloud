"""
Phase 5: Closed-Loop Channel Analytics & Optimization Rules Engine (`AnalyticsBrain`).
- Syncs per-video YouTube performance at 24h / 72h / 7d intervals into `video_analytics`
- Generates structured optimization rules (`get_channel_optimization_rules`) consumed by Phase 1 `ResearchEngine`
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from app.core.publisher_brain import YouTubePublisher
from app.database import get_db, get_iso_now

log = logging.getLogger(__name__)


def _classify_hook_style(hook: str) -> str:
    txt = str(hook or "").strip()
    low = txt.lower()
    if "?" in txt or any(w in low for w in ("kyun", "kaise", "kya", "why", "how", "what")):
        return "question_curiosity"
    if re.search(r"\d", txt) or any(w in low for w in ("crore", "billion", "million", "percent", "%", "lakh")):
        return "numeric_shock"
    if any(w in low for w in ("secret", "hidden", "sach", "truth", "exposed", "raaz")):
        return "secret_reveal"
    return "bold_statement"


def _extract_topic_angle(topic: str, niche: str = "") -> str:
    stop = {"the", "and", "for", "with", "that", "this", "from", "into", "how", "why", "what", "mein", "kaise", "kyun"}
    words = [w for w in re.findall(r"[A-Za-z0-9]+", str(topic or "")) if len(w) >= 3 and w.lower() not in stop]
    return " ".join(words[:3]).strip() or (niche or "general")


class AnalyticsBrain:
    """Pulls YouTube Analytics / Data API metrics & derives closed-loop script optimization rules."""

    @classmethod
    def record_video_metrics(
        cls,
        *,
        task_id: str,
        channel_id: str,
        views: int = 0,
        likes: int = 0,
        comments: int = 0,
        average_view_duration: float = 0.0,
        average_view_percentage: float = 0.0,
        subscribers_gained: int = 0,
        interval_label: str = "24h",
        youtube_video_id: str = "",
        topic: str = "",
        hook: str = "",
        niche: str = "",
        duration_sec: float = 0.0,
    ) -> Dict[str, Any]:
        """Inserts/records a telemetry snapshot for a video into `video_analytics`."""
        now_iso = get_iso_now()
        with get_db() as conn:
            if not (topic and hook and duration_sec):
                pt = conn.execute(
                    "SELECT topic, hook, duration_sec FROM pipeline_tasks WHERE task_id = ?",
                    (task_id,),
                ).fetchone()
                if pt:
                    topic = topic or str(pt["topic"] or "")
                    hook = hook or str(pt["hook"] or "")
                    duration_sec = duration_sec or float(pt["duration_sec"] or 0.0)
            if not niche:
                ch = conn.execute(
                    "SELECT niche FROM channels WHERE channel_id = ?",
                    (channel_id,),
                ).fetchone()
                if ch:
                    niche = str(ch["niche"] or "")

            conn.execute(
                """
                INSERT INTO video_analytics (
                    task_id, channel_id, youtube_video_id, topic, hook, niche,
                    duration_sec, interval_label, views, likes, comments,
                    average_view_duration, average_view_percentage, subscribers_gained, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    channel_id,
                    youtube_video_id,
                    topic,
                    hook,
                    niche,
                    float(duration_sec or 0.0),
                    interval_label or "24h",
                    int(views or 0),
                    int(likes or 0),
                    int(comments or 0),
                    float(average_view_duration or 0.0),
                    float(average_view_percentage or 0.0),
                    int(subscribers_gained or 0),
                    now_iso,
                ),
            )
        return {
            "task_id": task_id,
            "channel_id": channel_id,
            "interval_label": interval_label,
            "views": int(views or 0),
            "average_view_percentage": float(average_view_percentage or 0.0),
            "fetched_at": now_iso,
        }

    @classmethod
    def sync_channel_analytics(cls, channel_id: str, interval_label: str = "24h") -> Dict[str, Any]:
        """
        Pulls live metrics from YouTube Data API v3 + YouTube Analytics API v2
        for all published videos of `channel_id` when per-channel OAuth is connected.
        """
        with get_db() as conn:
            pubs = conn.execute(
                """
                SELECT p.task_id, p.channel_id, p.youtube_video_id, p.title,
                       COALESCE(t.topic, p.title) AS topic,
                       COALESCE(t.hook, '') AS hook,
                       COALESCE(t.duration_sec, 45) AS duration_sec
                FROM publish_packages p
                LEFT JOIN pipeline_tasks t ON t.task_id = p.task_id
                WHERE p.channel_id = ? AND p.youtube_video_id != ''
                """,
                (channel_id,),
            ).fetchall()
            pub_rows = [dict(r) for r in pubs]

        if not pub_rows:
            return {"ok": True, "synced_count": 0, "reason": "No published YouTube videos for channel yet"}

        creds = YouTubePublisher.load_credentials(channel_id)
        if creds is None:
            return {"ok": True, "synced_count": 0, "reason": "YouTube OAuth not connected for channel"}

        from googleapiclient.discovery import build

        yt_data = build("youtube", "v3", credentials=creds, cache_discovery=False)
        yt_analytics = None
        try:
            yt_analytics = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
        except Exception:
            yt_analytics = None

        vid_ids = [r["youtube_video_id"] for r in pub_rows if r.get("youtube_video_id")]
        stats_by_vid: Dict[str, Dict[str, Any]] = {}
        for i in range(0, len(vid_ids), 50):
            batch = vid_ids[i : i + 50]
            resp = yt_data.videos().list(part="statistics", id=",".join(batch)).execute()
            for item in resp.get("items") or []:
                st = item.get("statistics") or {}
                stats_by_vid[str(item.get("id"))] = {
                    "views": int(st.get("viewCount") or 0),
                    "likes": int(st.get("likeCount") or 0),
                    "comments": int(st.get("commentCount") or 0),
                }

        end_dt = datetime.now(timezone.utc).date()
        start_dt = end_dt - timedelta(days=30)
        analytics_by_vid: Dict[str, Dict[str, float]] = {}
        if yt_analytics is not None:
            try:
                rep = yt_analytics.reports().query(
                    ids="channel==MINE",
                    startDate=start_dt.isoformat(),
                    endDate=end_dt.isoformat(),
                    metrics="views,likes,comments,averageViewDuration,averageViewPercentage,subscribersGained",
                    dimensions="video",
                    filters=f"video=={','.join(vid_ids[:50])}",
                ).execute()
                for row in rep.get("rows") or []:
                    if len(row) >= 7:
                        analytics_by_vid[str(row[0])] = {
                            "views": int(row[1] or 0),
                            "likes": int(row[2] or 0),
                            "comments": int(row[3] or 0),
                            "average_view_duration": float(row[4] or 0.0),
                            "average_view_percentage": float(row[5] or 0.0),
                            "subscribers_gained": int(row[6] or 0),
                        }
            except Exception as exc:
                log.info("[AnalyticsBrain] YouTube Analytics v2 fallback to Data API stats (%s)", exc)

        synced = 0
        for row in pub_rows:
            vid = row["youtube_video_id"]
            st = {**stats_by_vid.get(vid, {}), **analytics_by_vid.get(vid, {})}
            cls.record_video_metrics(
                task_id=row["task_id"],
                channel_id=channel_id,
                youtube_video_id=vid,
                topic=row["topic"],
                hook=row["hook"],
                duration_sec=float(row.get("duration_sec") or 45),
                interval_label=interval_label,
                views=int(st.get("views") or 0),
                likes=int(st.get("likes") or 0),
                comments=int(st.get("comments") or 0),
                average_view_duration=float(st.get("average_view_duration") or 0.0),
                average_view_percentage=float(st.get("average_view_percentage") or 0.0),
                subscribers_gained=int(st.get("subscribers_gained") or 0),
            )
            synced += 1

        return {"ok": True, "synced_count": synced, "interval_label": interval_label}

    @classmethod
    def get_channel_optimization_rules(cls, channel_id: str) -> Dict[str, Any]:
        """
        Analyzes `video_analytics` (high-retention vs low-retention videos) and emits
        structured closed-loop optimization rules consumed directly by `ResearchEngine`.
        """
        cid = (channel_id or "").strip() or "channel_01"
        with get_db() as conn:
            rows = conn.execute(
                """
                SELECT * FROM video_analytics
                WHERE channel_id = ?
                ORDER BY fetched_at DESC, id DESC
                LIMIT 200
                """,
                (cid,),
            ).fetchall()

        if not rows:
            return {
                "channel_id": cid,
                "rules_active": False,
                "sample_count": 0,
                "total_views": 0,
                "avg_retention_pct": 0.0,
                "top_video": None,
                "winning_hook_styles": [],
                "winning_hooks": [],
                "optimal_duration_sec": 45,
                "top_angles": [],
                "avoid_topics": [],
                "prompt_guidance": "No historical YouTube analytics yet; prioritize high-curiosity 45s pacing.",
                "recent_videos": [],
            }

        # Deduplicate to latest snapshot per task_id
        latest_by_task: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            d = dict(r)
            tid = str(d.get("task_id") or d.get("id"))
            if tid not in latest_by_task:
                latest_by_task[tid] = d
        records = list(latest_by_task.values())

        total_views = sum(int(x.get("views") or 0) for x in records)
        ret_vals = [float(x.get("average_view_percentage") or 0.0) for x in records if float(x.get("average_view_percentage") or 0.0) > 0]
        avg_ret = round(sum(ret_vals) / len(ret_vals), 1) if ret_vals else 0.0

        def _score(item: Dict[str, Any]) -> float:
            return float(item.get("average_view_percentage") or 0.0) * 100.0 + min(5000, int(item.get("views") or 0)) * 0.05

        ranked = sorted(records, key=_score, reverse=True)
        top_n = max(1, (len(ranked) + 1) // 2) if len(ranked) > 1 else 1
        winners = [r for r in ranked[:top_n] if float(r.get("average_view_percentage") or 0.0) >= max(45.0, avg_ret * 0.9)]
        if not winners:
            winners = ranked[:1]

        losers = [
            r
            for r in ranked[top_n:]
            if float(r.get("average_view_percentage") or 0.0) < min(48.0, avg_ret * 0.9 if avg_ret else 48.0)
        ]

        hook_styles: List[str] = []
        winning_hooks: List[str] = []
        top_angles: List[str] = []
        win_durations: List[float] = []
        for w in winners:
            hs = _classify_hook_style(w.get("hook") or w.get("topic") or "")
            if hs not in hook_styles:
                hook_styles.append(hs)
            hk = str(w.get("hook") or "").strip()
            if hk and hk not in winning_hooks:
                winning_hooks.append(hk[:120])
            ang = _extract_topic_angle(w.get("topic") or "", w.get("niche") or "")
            if ang and ang not in top_angles:
                top_angles.append(ang)
            dur = float(w.get("duration_sec") or 0.0) or float(w.get("average_view_duration") or 0.0)
            if 15.0 <= dur <= 90.0:
                win_durations.append(dur)

        avoid_topics: List[str] = []
        winner_topics_cf = {str(w.get("topic") or "").strip().casefold() for w in winners}
        for lo in losers:
            tp = str(lo.get("topic") or "").strip()
            if tp and tp.casefold() not in winner_topics_cf and tp not in avoid_topics:
                avoid_topics.append(tp[:80])

        optimal_dur = int(round(sum(win_durations) / len(win_durations))) if win_durations else 45
        top_rec = max(records, key=lambda x: (int(x.get("views") or 0), float(x.get("average_view_percentage") or 0.0)))

        prompt_guidance = (
            f"Analytics Loop ({len(records)} videos analyzed, avg retention {avg_ret}%): "
            f"Favor hook styles [{', '.join(hook_styles)}]; target ~{optimal_dur}s duration; "
            f"prioritize angles like [{', '.join(top_angles[:4])}]"
            + (f"; avoid weak angles like [{', '.join(avoid_topics[:3])}]." if avoid_topics else ".")
        )

        return {
            "channel_id": cid,
            "rules_active": True,
            "sample_count": len(records),
            "total_views": total_views,
            "avg_retention_pct": avg_ret,
            "top_video": {
                "task_id": top_rec.get("task_id", ""),
                "topic": top_rec.get("topic", ""),
                "views": int(top_rec.get("views") or 0),
                "average_view_percentage": float(top_rec.get("average_view_percentage") or 0.0),
            },
            "winning_hook_styles": hook_styles,
            "winning_hooks": winning_hooks[:5],
            "optimal_duration_sec": optimal_dur,
            "top_angles": top_angles[:5],
            "avoid_topics": avoid_topics[:5],
            "prompt_guidance": prompt_guidance,
            "recent_videos": ranked[:10],
        }
