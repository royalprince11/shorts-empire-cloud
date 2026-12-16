"""
Background Render Queue API Router.
Exposes non-blocking enqueue, live queue listing, cancel, retry, and job status endpoints.
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.core.job_queue import RenderQueueManager

router = APIRouter(prefix="/api/queue", tags=["render_queue"])


class QueueEnqueueRequest(BaseModel):
    channel_id: Optional[str] = "channel_01"
    mode: Optional[str] = "AUTO"
    force_engine: Optional[str] = None
    visual_style: Optional[str] = None
    production_mode: Optional[str] = None
    topic_suggestion: Optional[str] = None
    custom_topic: Optional[str] = None
    topic: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    priority: Optional[bool] = False


@router.post("/enqueue")
def enqueue_render_job(req: QueueEnqueueRequest):
    """Enqueues a video generation job cleanly into the sequential SQLite queue and returns immediately."""
    locked_topic = (req.custom_topic or req.topic or req.topic_suggestion or "").strip() or None
    resolved_style = (req.production_mode or req.visual_style or "").strip() or None
    try:
        return RenderQueueManager.enqueue(
            channel_id=req.channel_id or "channel_01",
            topic=locked_topic,
            mode=req.mode or "AUTO",
            force_engine=req.force_engine,
            visual_style=resolved_style,
            production_mode=req.production_mode,
            category=req.category,
            subcategory=req.subcategory,
            priority=bool(req.priority),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/list")
def list_render_queue(limit_recent: int = Query(20, ge=1, le=100)):
    """Returns the currently active job, ordered queued jobs with positions, and recent history."""
    try:
        return RenderQueueManager.list_queue(limit_recent=limit_recent)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/status/{task_id}")
def get_queue_job_status(task_id: str):
    """Returns live progress and metadata for a queued, running, completed, or failed job."""
    snap = RenderQueueManager.get_status(task_id)
    if not snap:
        raise HTTPException(status_code=404, detail=f"Queue job {task_id} not found")
    return snap


@router.post("/cancel/{task_id}")
def cancel_queued_job(task_id: str):
    """Safely cancels a job that is still waiting in queued state."""
    try:
        return RenderQueueManager.cancel(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/retry/{task_id}")
def retry_failed_job(task_id: str):
    """Re-enqueues a failed or cancelled job back into the sequential render queue."""
    try:
        return RenderQueueManager.retry(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
