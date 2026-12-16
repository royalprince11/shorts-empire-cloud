"""
Content Calendar API Router for Shorts & Reels Empire.
Provides full CRUD, automated 7/14-day schedule generation via Content Planner Agent,
one-click production trigger, and CSV export for Google Sheets / Excel.
"""
import io
import csv
import json
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel

from app.database import get_db, get_iso_now
from app.core.agentic_brain import AgenticBrain

router = APIRouter(prefix="/api/calendar", tags=["calendar"])


class GenerateCalendarPlanRequest(BaseModel):
    channel_id: str
    days: int = 7


class UpdateCalendarItemRequest(BaseModel):
    title: Optional[str] = None
    topic: Optional[str] = None
    hook: Optional[str] = None
    format_style: Optional[str] = None
    scheduled_date: Optional[str] = None
    scheduled_time: Optional[str] = None
    status: Optional[str] = None


@router.get("")
def list_calendar_items(channel_id: Optional[str] = Query(None)):
    """Returns scheduled content calendar items, optionally filtered by channel."""
    with get_db() as conn:
        if channel_id:
            rows = conn.execute("""
                SELECT c.*, ch.name as channel_name, ch.niche
                FROM content_calendar c
                JOIN channels ch ON c.channel_id = ch.channel_id
                WHERE c.channel_id = ?
                ORDER BY c.scheduled_date ASC, c.scheduled_time ASC
            """, (channel_id,)).fetchall()
        else:
            rows = conn.execute("""
                SELECT c.*, ch.name as channel_name, ch.niche
                FROM content_calendar c
                JOIN channels ch ON c.channel_id = ch.channel_id
                ORDER BY c.scheduled_date ASC, c.scheduled_time ASC
            """).fetchall()

    return {"items": [dict(r) for r in rows]}


@router.post("/generate-plan")
def generate_calendar_plan(req: GenerateCalendarPlanRequest):
    """Invokes Content Planner Agent to auto-plan 7 or 14 days of content."""
    try:
        items = AgenticBrain.agent_12_content_planner(req.channel_id, req.days)
        return {"success": True, "channel_id": req.channel_id, "days": req.days, "planned_items": items}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{calendar_id}")
def update_calendar_item(calendar_id: str, req: UpdateCalendarItemRequest):
    """Updates fields of a calendar schedule entry."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM content_calendar WHERE calendar_id = ?", (calendar_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Calendar item not found")

        current = dict(row)
        title = req.title if req.title is not None else current["title"]
        topic = req.topic if req.topic is not None else current["topic"]
        hook = req.hook if req.hook is not None else current["hook"]
        format_style = req.format_style if req.format_style is not None else current["format_style"]
        scheduled_date = req.scheduled_date if req.scheduled_date is not None else current["scheduled_date"]
        scheduled_time = req.scheduled_time if req.scheduled_time is not None else current["scheduled_time"]
        status = req.status if req.status is not None else current["status"]

        conn.execute("""
            UPDATE content_calendar SET
                title = ?,
                topic = ?,
                hook = ?,
                format_style = ?,
                scheduled_date = ?,
                scheduled_time = ?,
                status = ?
            WHERE calendar_id = ?
        """, (title, topic, hook, format_style, scheduled_date, scheduled_time, status, calendar_id))

    return {"success": True, "calendar_id": calendar_id, "message": "Updated successfully"}


@router.delete("/{calendar_id}")
def delete_calendar_item(calendar_id: str):
    """Deletes a calendar row."""
    with get_db() as conn:
        conn.execute("DELETE FROM content_calendar WHERE calendar_id = ?", (calendar_id,))
    return {"success": True, "calendar_id": calendar_id, "message": "Deleted"}


@router.post("/{calendar_id}/produce")
def produce_calendar_item_video(calendar_id: str):
    """
    Launches the autonomous Agent Crew for this calendar row.
    Updates status to PRODUCING and subsequently COMPLETED with the resulting task_id.
    """
    with get_db() as conn:
        row = conn.execute("SELECT * FROM content_calendar WHERE calendar_id = ?", (calendar_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Calendar item not found")
        item = dict(row)

    channel_id = item["channel_id"]
    topic = item["topic"]

    # Mark as PRODUCING
    with get_db() as conn:
        conn.execute("UPDATE content_calendar SET status = 'PRODUCING' WHERE calendar_id = ?", (calendar_id,))

    try:
        # Run agent crew
        result = AgenticBrain.generate_video_with_agentic_brain(
            channel_id=channel_id,
            mode="AUTO",
            topic_suggestion=topic,
            force_engine=item.get("recommended_engine", "remotion_ui")
        )
        task_id = result.get("task_id", "")
        with get_db() as conn:
            conn.execute("""
                UPDATE content_calendar SET
                    status = 'COMPLETED',
                    task_id = ?
                WHERE calendar_id = ?
            """, (task_id, calendar_id))

        return {
            "success": True,
            "calendar_id": calendar_id,
            "task_id": task_id,
            "status": "COMPLETED",
            "production_result": result
        }
    except Exception as e:
        with get_db() as conn:
            conn.execute("UPDATE content_calendar SET status = 'FAILED' WHERE calendar_id = ?", (calendar_id,))
        raise HTTPException(status_code=500, detail=f"Production failed: {e}")


@router.get("/export-csv")
def export_calendar_csv(channel_id: Optional[str] = Query(None)):
    """Exports the content calendar as a CSV file ready for Google Sheets or Excel."""
    with get_db() as conn:
        if channel_id:
            rows = conn.execute("""
                SELECT c.calendar_id, c.scheduled_date, c.scheduled_time,
                       c.title, c.topic, c.hook, c.format_style,
                       c.target_duration_sec, c.inspiration_creator,
                       c.recommended_engine, c.status, c.task_id,
                       ch.name as channel_name, ch.niche
                FROM content_calendar c
                JOIN channels ch ON c.channel_id = ch.channel_id
                WHERE c.channel_id = ?
                ORDER BY c.scheduled_date ASC, c.scheduled_time ASC
            """, (channel_id,)).fetchall()
        else:
            rows = conn.execute("""
                SELECT c.calendar_id, c.scheduled_date, c.scheduled_time,
                       c.title, c.topic, c.hook, c.format_style,
                       c.target_duration_sec, c.inspiration_creator,
                       c.recommended_engine, c.status, c.task_id,
                       ch.name as channel_name, ch.niche
                FROM content_calendar c
                JOIN channels ch ON c.channel_id = ch.channel_id
                ORDER BY c.scheduled_date ASC, c.scheduled_time ASC
            """).fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Calendar ID", "Channel", "Niche", "Scheduled Date", "Scheduled Time",
        "Title", "Topic", "Hook", "Format Style", "Target Duration (s)",
        "Inspiration / Competitor", "Recommended Engine", "Status", "Task ID"
    ])

    for r in rows:
        writer.writerow([
            r["calendar_id"], r["channel_name"], r["niche"],
            r["scheduled_date"], r["scheduled_time"],
            r["title"], r["topic"], r["hook"], r["format_style"],
            r["target_duration_sec"], r["inspiration_creator"],
            r["recommended_engine"], r["status"], r["task_id"]
        ])

    csv_data = output.getvalue()
    filename = f"content_calendar_{channel_id or 'all'}.csv"
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
