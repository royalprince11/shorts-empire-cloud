"""
Pipeline Tasks API Router.
Controls production stages with real research, virality checks, and multi-scene rendering.
"""
import json
import uuid
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from app.database import get_db, get_iso_now
from app.models import PipelineTaskCreate, PipelineTaskResponse
from app.core.shortform_pipeline import ShortFormPipeline
from supervisor_agent import SupervisorAgent

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])
pipeline_engine = ShortFormPipeline()

class GenerateNowRequest(BaseModel):
    channel_id: Optional[str] = None

def _format_task(row: Dict[str, Any], audit_row: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    task = dict(row)
    try:
        task["visual_prompts"] = json.loads(task["visual_prompts"])
    except Exception:
        task["visual_prompts"] = []

    try:
        task["research_notes"] = json.loads(task.get("research_notes", "{}"))
    except Exception:
        task["research_notes"] = {}

    try:
        task["virality_notes"] = json.loads(task.get("virality_notes", "{}"))
    except Exception:
        task["virality_notes"] = {}

    if audit_row:
        audit = dict(audit_row)
        try:
            audit["details"] = json.loads(audit["details_json"])
        except Exception:
            audit["details"] = {}
        task["audit"] = audit
    else:
        task["audit"] = None

    return task

@router.get("/tasks")
def list_pipeline_tasks(
    channel_id: Optional[str] = Query(None),
    stage: Optional[str] = Query(None)
):
    """Retrieves real generated tasks across the pipeline."""
    with get_db() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM pipeline_tasks WHERE 1=1"
        params = []
        if channel_id and channel_id != "ALL":
            query += " AND channel_id = ?"
            params.append(channel_id)
        if stage:
            query += " AND stage = ?"
            params.append(stage)

        query += " ORDER BY created_at DESC"
        cursor.execute(query, params)
        task_rows = cursor.fetchall()

        cursor.execute("SELECT * FROM quality_audits")
        audits_by_task = {row["task_id"]: row for row in cursor.fetchall()}

        return [_format_task(r, audits_by_task.get(r["task_id"])) for r in task_rows]

@router.post("/generate-now")
def trigger_generate_now(req: GenerateNowRequest):
    """
    Executes real end-to-end video generation:
    Research -> Virality Check -> Script -> Multi-Scene 1080x1920 Video -> Quality Gate -> Ready!
    """
    agent = SupervisorAgent()
    result = agent.generate_single_video_now(req.channel_id)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result

@router.post("/tasks")
def create_pipeline_task(req: PipelineTaskCreate):
    """Generates a video for a specific channel slot."""
    agent = SupervisorAgent()
    result = agent.generate_single_video_now(req.channel_id)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result

@router.get("/tasks/{task_id}")
def get_task_details(task_id: str):
    """Returns task detail, research dossier, and audit report."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM pipeline_tasks WHERE task_id = ?", (task_id,))
        task_row = cursor.fetchone()
        if not task_row:
            raise HTTPException(status_code=404, detail="Task not found")

        cursor.execute("SELECT * FROM quality_audits WHERE task_id = ?", (task_id,))
        audit_row = cursor.fetchone()

        return _format_task(task_row, audit_row)

@router.post("/tasks/{task_id}/approve")
def force_approve_task(task_id: str):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM pipeline_tasks WHERE task_id = ?", (task_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Task not found")

        cursor.execute("""
        UPDATE pipeline_tasks SET stage = 'ready', updated_at = ? WHERE task_id = ?
        """, (get_iso_now(), task_id))

    return {"status": "approved", "task_id": task_id}

@router.post("/tasks/{task_id}/rerun")
def rerun_task_stage(task_id: str, stage: str = Query("virality_check")):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM pipeline_tasks WHERE task_id = ?", (task_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Task not found")

        cursor.execute("""
        UPDATE pipeline_tasks SET stage = ?, retry_count = 0, last_error = '', updated_at = ?
        WHERE task_id = ?
        """, (stage, get_iso_now(), task_id))

    return {"status": "reset", "task_id": task_id, "stage": stage}

@router.delete("/tasks/{task_id}")
def delete_task(task_id: str):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM pipeline_tasks WHERE task_id = ?", (task_id,))
    return {"status": "deleted", "task_id": task_id}
