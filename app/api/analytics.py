"""
Analytics Feedback Loop API Router (`/api/analytics/*`).
Combines legacy telemetry + Phase 5 `video_analytics` & closed-loop `AnalyticsBrain` rules.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.core.analytics_brain import AnalyticsBrain
from app.database import get_db

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


class RecordMetricsRequest(BaseModel):
    task_id: str
    channel_id: str = "channel_01"
    views: int = 0
    likes: int = 0
    comments: int = 0
    average_view_duration: float = 0.0
    average_view_percentage: float = 0.0
    subscribers_gained: int = 0
    interval_label: str = "24h"
    youtube_video_id: str = ""
    topic: str = ""
    hook: str = ""
    niche: str = ""
    duration_sec: float = 45.0


@router.get("/summary")
def get_analytics_summary(channel_id: str = Query("ALL")) -> Dict[str, Any]:
    """Returns overall channel summary + `video_analytics` closed-loop optimization rules."""
    cid = (channel_id or "ALL").strip()
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
        SELECT
            COUNT(*) as total_posts,
            COALESCE(SUM(views), 0) as total_views,
            COALESCE(AVG(retention_rate), 0.0) as avg_retention,
            COALESCE(SUM(likes), 0) as total_likes,
            COALESCE(SUM(shares), 0) as total_shares,
            COALESCE(AVG(ctr), 0.0) as avg_ctr
        FROM analytics_feedback
        """)
        legacy_overall = dict(cursor.fetchone())

        cursor.execute("""
        SELECT
            channel_id,
            niche,
            COUNT(*) as post_count,
            SUM(views) as views,
            ROUND(AVG(retention_rate) * 100, 1) as avg_retention_pct,
            SUM(likes) as likes
        FROM analytics_feedback
        GROUP BY channel_id, niche
        ORDER BY views DESC
        """)
        by_niche = [dict(row) for row in cursor.fetchall()]

        cursor.execute("""
        SELECT a.*, p.topic, p.hook
        FROM analytics_feedback a
        JOIN pipeline_tasks p ON a.task_id = p.task_id
        ORDER BY a.id DESC LIMIT 10
        """)
        recent_feedback = [dict(row) for row in cursor.fetchall()]

        if cid and cid.upper() != "ALL":
            va_rows = conn.execute(
                "SELECT * FROM video_analytics WHERE channel_id = ? ORDER BY fetched_at DESC, id DESC LIMIT 100",
                (cid,),
            ).fetchall()
        else:
            va_rows = conn.execute(
                "SELECT * FROM video_analytics ORDER BY fetched_at DESC, id DESC LIMIT 100"
            ).fetchall()

    va_list = [dict(r) for r in va_rows]
    va_views = sum(int(x.get("views") or 0) for x in va_list)
    va_rets = [float(x.get("average_view_percentage") or 0.0) for x in va_list if float(x.get("average_view_percentage") or 0.0) > 0]
    va_avg_ret = round(sum(va_rets) / len(va_rets), 1) if va_rets else round(legacy_overall["avg_retention"] * 100, 1)
    top_vid = max(va_list, key=lambda x: (int(x.get("views") or 0), float(x.get("average_view_percentage") or 0.0)), default=None)

    target_cid = cid if (cid and cid.upper() != "ALL") else "channel_01"
    opt_rules = AnalyticsBrain.get_channel_optimization_rules(target_cid)

    return {
        "overall": {
            "total_posts": legacy_overall["total_posts"] + len(va_list),
            "total_views": legacy_overall["total_views"] + va_views,
            "avg_retention_pct": va_avg_ret,
            "total_likes": legacy_overall["total_likes"] + sum(int(x.get("likes") or 0) for x in va_list),
            "total_shares": legacy_overall["total_shares"],
            "avg_ctr_pct": round(legacy_overall["avg_ctr"] * 100, 1),
            "top_video": {
                "topic": top_vid.get("topic", ""),
                "views": int(top_vid.get("views") or 0),
                "average_view_percentage": float(top_vid.get("average_view_percentage") or 0.0),
            } if top_vid else opt_rules.get("top_video"),
        },
        "by_niche": by_niche,
        "recent_feedback": recent_feedback,
        "video_analytics": va_list[:20],
        "optimization_rules": opt_rules,
    }


@router.get("/channel/{channel_id}")
def get_channel_analytics(channel_id: str) -> Dict[str, Any]:
    """Returns telemetry summary cards & AI feedback rules for a specific channel."""
    return {
        "ok": True,
        **AnalyticsBrain.get_channel_optimization_rules(channel_id),
    }


@router.post("/sync/{channel_id}")
def sync_channel_analytics_endpoint(channel_id: str, interval_label: str = Query("24h")) -> Dict[str, Any]:
    """Triggers YouTube Analytics / Data API sync for `channel_id` and refreshes rules."""
    sync_res = AnalyticsBrain.sync_channel_analytics(channel_id, interval_label=interval_label)
    rules = AnalyticsBrain.get_channel_optimization_rules(channel_id)
    return {**sync_res, "optimization_rules": rules}


@router.post("/record")
def record_metrics_endpoint(req: RecordMetricsRequest) -> Dict[str, Any]:
    """Records a video metrics snapshot cleanly into `video_analytics`."""
    saved = AnalyticsBrain.record_video_metrics(**req.model_dump())
    return {"ok": True, "recorded": saved}
