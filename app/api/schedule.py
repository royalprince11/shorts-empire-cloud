"""
Video Scheduling & Daily Channel Auto-Pilot API Router.
"""
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.scheduler import SchedulerService

router = APIRouter(prefix="/api/schedule", tags=["schedule"])


class ScheduleCreateRequest(BaseModel):
    channel_id: Optional[str] = "channel_01"
    topic: str
    run_at_iso: str
    category: Optional[str] = ""
    subcategory: Optional[str] = ""
    visual_style: Optional[str] = "smart_hybrid"
    production_mode: Optional[str] = None


class AutopilotRuleRequest(BaseModel):
    channel_id: str
    category: Optional[str] = "all"
    subcategory: Optional[str] = "all"
    daily_time_ist: Optional[str] = "18:00"
    enabled: bool = True
    visual_style: Optional[str] = "paper_documentary"


@router.get("/list")
def list_schedule_and_autopilot():
    """Returns upcoming/recent scheduled jobs and channel auto-pilot rules."""
    try:
        return SchedulerService.list_schedule()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/create")
def create_scheduled_video(req: ScheduleCreateRequest):
    """Schedules a specific topic for future IST date & time."""
    eff_style = (req.production_mode or req.visual_style or "").strip() or "smart_hybrid"
    try:
        return SchedulerService.create_scheduled_job(
            channel_id=req.channel_id or "channel_01",
            topic=req.topic,
            run_at_iso=req.run_at_iso,
            category=req.category or "",
            subcategory=req.subcategory or "",
            visual_style=eff_style,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/cancel/{job_id}")
def cancel_scheduled_video(job_id: str):
    """Cancels an upcoming scheduled video safely."""
    try:
        return SchedulerService.cancel_scheduled_job(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/run-now/{job_id}")
def run_scheduled_video_now(job_id: str):
    """Immediately moves a scheduled video into the sequential render queue."""
    try:
        return SchedulerService.run_now_scheduled_job(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/autopilot")
def upsert_channel_autopilot(req: AutopilotRuleRequest):
    """Creates, updates, or toggles a channel's daily IST Auto-Pilot trend rule."""
    try:
        return SchedulerService.upsert_autopilot_rule(
            channel_id=req.channel_id,
            category=req.category or "all",
            subcategory=req.subcategory or "all",
            daily_time_ist=req.daily_time_ist or "18:00",
            enabled=bool(req.enabled),
            visual_style=req.visual_style or "paper_documentary",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
