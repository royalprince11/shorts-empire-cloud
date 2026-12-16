"""
Agentic Brain & Multi-Engine API Router.
Controls 11-Agent OpenBot Studio, engine health checks, Channel Analyst recommendations,
Multi-Creator Tracker, Live Trend Radar, and Interactive Checkpoint Approvals.
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
import shutil
import json
import static_ffmpeg
from pathlib import Path
import threading
import time
import traceback
import uuid
from typing import Any, Dict

from app.core.agentic_brain import AgenticBrain, set_progress_callback, clear_progress_callback
from app.core.job_queue import RenderQueueManager
from app.core.remotion_engine import RemotionEngine
from engines.blender_studio.blender_bridge import BlenderStudioBridge
from app.core.kaggle_bridge import KaggleBridge
from app.core.creator_tracker import CreatorTracker
from app.core.trend_radar import TrendRadar
from app.database import get_db, get_iso_now

router = APIRouter(prefix="/api/brain", tags=["agentic_brain"])


class BrainGenerateRequest(BaseModel):
    channel_id: Optional[str] = "channel_02"
    mode: Optional[str] = "AUTO"  # "AUTO" or "INTERACTIVE"
    force_engine: Optional[str] = None  # "remotion_ui", "remotion_geo", "blender_3d", "hybrid_kaggle_ai"
    visual_style: Optional[str] = None
    production_mode: Optional[str] = None
    topic_suggestion: Optional[str] = None
    custom_topic: Optional[str] = None
    topic: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None


class StoryboardRequest(BaseModel):
    channel_id: Optional[str] = "channel_02"
    topic: Optional[str] = None
    topic_suggestion: Optional[str] = None
    custom_topic: Optional[str] = None
    force_engine: Optional[str] = None
    visual_style: Optional[str] = None


class RenderStoryboardRequest(BaseModel):
    task_id: str
    shots: Optional[List[Dict[str, Any]]] = None
    force_engine: Optional[str] = None


class CheckpointApproveRequest(BaseModel):
    approved: bool = True
    feedback: Optional[str] = None
    edits: Optional[Dict[str, Any]] = None


class AddCreatorRequest(BaseModel):
    platform: str = "YOUTUBE"  # "YOUTUBE" or "INSTAGRAM"
    handle_or_url: str


class ImportReelRequest(BaseModel):
    handle_or_url: str
    views: int
    caption: str
    video_url: Optional[str] = None


@router.get("/engines/status")
def get_all_engines_status():
    """
    Live Installed / Ready / Missing badges for:
    - Remotion Studio (Node.js LTS, React, TypeScript)
    - Remotion Geo (Vector SVG Geo Projection)
    - Blender 3D (Blender runtime + blender_mcp port 9876)
    - FFmpeg / FFprobe Media Stream Engine
    - Kaggle GPU Worker (2x Tesla T4, 32GB VRAM)
    """
    rem_ok, rem_msg = RemotionEngine.is_available()
    remotion_status = {
        "engine_id": "remotion_ui",
        "name": "Remotion Studio 2D/UI",
        "installed": rem_ok,
        "status": "READY" if rem_ok else "MISSING",
        "message": rem_msg,
        "runtime": "Node.js (LTS), React 18, TypeScript"
    }

    # Vector Geo Projection (Strict Honesty Rule: Remotion Vector SVG Projection, WebGL MapLibre Optional)
    geo_status = {
        "engine_id": "remotion_geo",
        "name": "Remotion Vector Geo & Route Telemetry",
        "installed": rem_ok,
        "status": "READY" if rem_ok else "MISSING",
        "message": "Remotion Vector SVG Geo Projection & Telemetry Active" if rem_ok else "Requires Remotion Engine",
        "runtime": "Remotion Vector SVG / Math Projection"
    }

    # Blender 3D (Strict Honesty Rule)
    blender_info = BlenderStudioBridge.get_status()
    blender_status = {
        "engine_id": "blender_3d",
        "name": "Blender 3D Documentary Engine",
        "installed": blender_info["installed"],
        "status": blender_info["status"],
        "message": blender_info["message"],
        "mcp_port": blender_info["mcp_port"],
        "mcp_active": blender_info["mcp_active"]
    }

    # FFmpeg / FFprobe
    ff_bin = shutil.which("ffmpeg")
    try:
        ffmpeg_bin, ffprobe_bin = static_ffmpeg.run.get_or_fetch_platform_executables_else_raise()
        ff_ok = True
        ff_msg = f"FFmpeg & FFprobe available ({ffmpeg_bin})"
    except Exception as e:
        ff_ok = bool(ff_bin)
        ff_msg = str(e)

    ffmpeg_status = {
        "engine_id": "ffmpeg",
        "name": "FFmpeg / FFprobe Media Pipeline",
        "installed": ff_ok,
        "status": "READY" if ff_ok else "MISSING",
        "message": ff_msg
    }

    # Kaggle GPU Worker
    kg_status = KaggleBridge.get_status()
    worker_online = bool(kg_status.get("worker_online", False))
    kaggle_status = {
        "engine_id": "hybrid_kaggle_ai",
        "name": "Kaggle 2x Tesla T4 GPU Cluster",
        "installed": bool(kg_status.get("connected", False) or worker_online),
        "worker_online": worker_online,
        "worker_url": kg_status.get("worker_url", ""),
        "status": "ONLINE" if worker_online else ("READY" if kg_status.get("connected") else "OFFLINE"),
        "message": kg_status.get("message", "Kaggle 2x T4 GPU Worker"),
        "hardware": kg_status.get("gpu", "2x Tesla T4 GPU (32GB VRAM)"),
    }

    return {
        "engines": [
            remotion_status,
            geo_status,
            blender_status,
            ffmpeg_status,
            kaggle_status
        ]
    }


@router.get("/trends/hourly")
def get_hourly_trends_endpoint(
    category: str = Query("all"),
    subcategory: str = Query("all"),
    refresh: bool = Query(False),
):
    """Returns always-on hourly trending topics across categories and sub-categories."""
    try:
        return TrendRadar.get_hourly_trends(category=category, force_refresh=refresh, subcategory=subcategory)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/trends/refresh")
def refresh_hourly_trends_endpoint(
    category: str = Query("all"),
    subcategory: str = Query("all"),
):
    """Manually refreshes the live Hourly Trends Engine immediately."""
    try:
        return TrendRadar.refresh_hourly_trends(category=category, subcategory=subcategory)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/channels/{channel_id}/analyst")
def get_channel_analyst_insights(channel_id: str):
    """Returns persistent history-based Channel Analyst recommendations."""
    try:
        return AgenticBrain.agent_11_channel_analyst(channel_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/generate")
@router.post("/generate/")
def generate_with_agentic_brain(req: BrainGenerateRequest):
    """
    Triggers the Claude-style 11-Agent OpenBot Studio to produce a video
    inside workspace/<task_id>/ with the specified engine.
    """
    locked_topic = (req.custom_topic or req.topic or req.topic_suggestion or "").strip() or None
    try:
        result = AgenticBrain.generate_video_with_agentic_brain(
            channel_id=req.channel_id or "channel_02",
            mode=req.mode or "AUTO",
            force_engine=req.force_engine,
            topic_suggestion=locked_topic,
            custom_topic=locked_topic,
            visual_style=req.visual_style
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/storyboard")
@router.post("/storyboard/")
def generate_storyboard(req: StoryboardRequest):
    """
    Generates preview storyboard (Agents 1-5 + QualityCouncil Pre-Render Critic)
    WITHOUT rendering video frames. Returns editable shots for interactive approval.
    """
    locked_topic = (req.custom_topic or req.topic or req.topic_suggestion or "").strip() or None
    try:
        result = AgenticBrain.create_storyboard(
            channel_id=req.channel_id or "channel_02",
            topic=locked_topic,
            force_engine=req.force_engine,
            visual_style=req.visual_style
        )
        return result
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/render-storyboard")
@router.post("/render-storyboard/")
def render_storyboard_endpoint(req: RenderStoryboardRequest):
    """
    Renders the approved storyboard (with any user edits) to final master video.
    Executes local Remotion engine, video assembly, Post-Render QC Critic, and Social Pack.
    """
    try:
        result = AgenticBrain.render_storyboard(
            task_id=req.task_id,
            shots=req.shots,
            force_engine=req.force_engine
        )
        return result
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# -----------------------------------------------------------------------------
# NON-BLOCKING ASYNC GENERATION (background thread + in-memory job status)
# -----------------------------------------------------------------------------
_GEN_JOBS: Dict[str, Dict[str, Any]] = {}
_GEN_JOBS_LOCK = threading.Lock()
_GEN_JOB_TTL_SEC = 6 * 3600


def _job_update(job_id: str, **fields) -> None:
    with _GEN_JOBS_LOCK:
        job = _GEN_JOBS.get(job_id)
        if job is not None:
            job.update(fields)
            job["updated_at"] = time.time()


def _prune_old_jobs() -> None:
    cutoff = time.time() - _GEN_JOB_TTL_SEC
    with _GEN_JOBS_LOCK:
        for jid in [j for j, v in _GEN_JOBS.items() if v.get("updated_at", 0) < cutoff]:
            _GEN_JOBS.pop(jid, None)


def _run_generation_job(job_id: str, req: BrainGenerateRequest) -> None:
    def _progress_cb(step_id: str, label: str, pct: int) -> None:
        with _GEN_JOBS_LOCK:
            job = _GEN_JOBS.get(job_id)
            if job is None:
                return
            job["current_step"] = step_id
            job["current_step_label"] = label
            job["progress_percent"] = max(int(job.get("progress_percent", 0)), int(pct))
            job["updated_at"] = time.time()

    set_progress_callback(_progress_cb)
    _job_update(job_id, status="RUNNING", current_step="step-script",
                current_step_label="Script Analyst researching facts...", progress_percent=3)
    locked_topic = (req.custom_topic or req.topic or req.topic_suggestion or "").strip() or None
    eff_style = (req.production_mode or req.visual_style or "").strip() or None
    try:
        result = AgenticBrain.generate_video_with_agentic_brain(
            channel_id=req.channel_id or "channel_02",
            mode=req.mode or "AUTO",
            force_engine=req.force_engine,
            topic_suggestion=locked_topic,
            custom_topic=locked_topic,
            visual_style=eff_style
        )
        if isinstance(result, dict) and result.get("status") == "CHECKPOINT_PAUSED":
            _job_update(job_id, status="CHECKPOINT_PAUSED", result=result,
                        current_step_label="Paused at checkpoint")
        else:
            _job_update(job_id, status="COMPLETED", result=result, progress_percent=100,
                        current_step="step-critic", current_step_label="Completed")
    except Exception as e:
        traceback.print_exc()
        _job_update(job_id, status="FAILED", error=(str(e) or repr(e)), error_type=type(e).__name__)
    finally:
        clear_progress_callback()


@router.post("/generate-autonomous")
def generate_autonomous_queued(req: BrainGenerateRequest):
    """Enqueues autonomous video generation into the persistent sequential queue and returns immediately."""
    locked_topic = (req.custom_topic or req.topic or req.topic_suggestion or "").strip() or None
    eff_style = (req.production_mode or req.visual_style or "").strip() or "smart_hybrid"
    try:
        return RenderQueueManager.enqueue(
            channel_id=req.channel_id or "channel_02",
            topic=locked_topic,
            mode=req.mode or "AUTO",
            force_engine=req.force_engine,
            visual_style=eff_style,
            production_mode=req.production_mode,
            category=req.category,
            subcategory=req.subcategory,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate-async")
def generate_with_agentic_brain_async(req: BrainGenerateRequest):
    """Enqueues generation cleanly through the sequential queue worker and returns task/job ID immediately."""
    locked_topic = (req.custom_topic or req.topic or req.topic_suggestion or "").strip() or None
    eff_style = (req.production_mode or req.visual_style or "").strip() or "smart_hybrid"
    try:
        return RenderQueueManager.enqueue(
            channel_id=req.channel_id or "channel_02",
            topic=locked_topic,
            mode=req.mode or "AUTO",
            force_engine=req.force_engine,
            visual_style=eff_style,
            production_mode=req.production_mode,
            category=req.category,
            subcategory=req.subcategory,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/generate-status/{job_id}")
def get_generation_status(job_id: str):
    q_snap = RenderQueueManager.get_status(job_id)
    if q_snap is not None:
        return q_snap
    with _GEN_JOBS_LOCK:
        job = _GEN_JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        snap = dict(job)
    snap["elapsed_sec"] = round(time.time() - snap["created_at"], 1)
    return snap


# -----------------------------------------------------------------------------
# INTERACTIVE CHECKPOINTS API
# -----------------------------------------------------------------------------
@router.post("/tasks/{task_id}/approve-checkpoint")
def approve_checkpoint(task_id: str, req: CheckpointApproveRequest):
    """
    Approves or provides edits for an interactive paused checkpoint:
    A_SCRIPT -> B_STORYBOARD -> D_FIRST_SHOT_STILL -> E_FINAL_POST -> READY
    """
    try:
        result = AgenticBrain.approve_and_advance_checkpoint(
            task_id=task_id,
            approved=req.approved,
            feedback=req.feedback,
            edits=req.edits
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/tasks/{task_id}/checkpoint-status")
def get_task_checkpoint_status(task_id: str):
    """Returns the current state and artifacts of a paused checkpoint task."""
    workspace = AgenticBrain.get_workspace_dir(task_id)
    state_file = workspace / "state.json"
    if not state_file.exists():
        with get_db() as conn:
            task = conn.execute("SELECT * FROM pipeline_tasks WHERE task_id = ?", (task_id,)).fetchone()
            if not task:
                raise HTTPException(status_code=404, detail="Task not found")
            return dict(task)

    with open(state_file, "r", encoding="utf-8") as f:
        state = json.load(f)
    return state


# -----------------------------------------------------------------------------
# MULTI-CREATOR TRACKER API
# -----------------------------------------------------------------------------
@router.get("/channels/{channel_id}/creators")
def get_tracked_creators(channel_id: str):
    """Lists all tracked competitors/creators and their latest content snapshots."""
    with get_db() as conn:
        creators = conn.execute("""
            SELECT * FROM tracked_creators
            WHERE channel_id = ?
            ORDER BY last_synced_at DESC
        """, (channel_id,)).fetchall()

        result = []
        for c in creators:
            c_dict = dict(c)
            c_dict["handle_or_url"] = c_dict.get("handle_or_channel_id", "")
            c_dict["channel_title"] = c_dict.get("display_name", "")
            # Fetch top 5 snapshots
            snaps = conn.execute("""
                SELECT * FROM creator_content_snapshots
                WHERE creator_id = ?
                ORDER BY published_at DESC LIMIT 5
            """, (c_dict["creator_id"],)).fetchall()
            c_dict["snapshots"] = [dict(s) for s in snaps]
            result.append(c_dict)

        # Intelligence summary
        summary = CreatorTracker.get_channel_intelligence_summary(channel_id)
        return {
            "channel_id": channel_id,
            "creators": result,
            "intelligence_summary": summary
        }


@router.post("/channels/{channel_id}/creators")
def add_tracked_creator(channel_id: str, req: AddCreatorRequest):
    """Adds a new competitor/creator to track for the channel."""
    try:
        c_id = CreatorTracker.add_tracked_creator(
            channel_id=channel_id,
            platform=req.platform,
            handle_or_url=req.handle_or_url
        )
        # Immediate sync for YouTube
        if req.platform.upper() == "YOUTUBE":
            synced = CreatorTracker.sync_youtube_creator(c_id)
            return {"success": True, "creator_id": c_id, "synced_snapshots": len(synced)}
        return {"success": True, "creator_id": c_id, "message": "Creator added. Manual import or API sync ready."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/channels/{channel_id}/creators/{creator_id}")
def delete_tracked_creator(channel_id: str, creator_id: str):
    """Removes a creator from tracking."""
    with get_db() as conn:
        conn.execute("DELETE FROM creator_content_snapshots WHERE creator_id = ?", (creator_id,))
        conn.execute("DELETE FROM tracked_creators WHERE creator_id = ? AND channel_id = ?", (creator_id, channel_id))
    return {"success": True, "message": f"Deleted creator {creator_id}"}


@router.post("/channels/{channel_id}/sync-intelligence")
def sync_channel_intelligence(channel_id: str):
    """
    Syncs live YouTube Atom RSS feeds for all tracked creators in this channel
    and fetches live Google Trends India + Google News India signals.
    """
    try:
        # 1. Sync creator content
        sync_results = CreatorTracker.sync_channel_creators(channel_id)
        # 2. Sync trend radar signals
        trend_results = TrendRadar.scan_trends_for_channel(channel_id)
        # 3. Channel intelligence summary
        summary = CreatorTracker.get_channel_intelligence_summary(channel_id)

        return {
            "success": True,
            "channel_id": channel_id,
            "creator_sync": sync_results,
            "trend_sync": trend_results,
            "intelligence_summary": summary
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/creators/{creator_id}/import-reel")
def import_manual_reel(creator_id: str, req: ImportReelRequest):
    """Honesty Rule compliant manual import for Instagram Reels."""
    try:
        snap_id = CreatorTracker.import_instagram_reel_manual(
            creator_id=creator_id,
            reel_url=req.handle_or_url,
            views=req.views,
            caption=req.caption,
            video_url=req.video_url
        )
        return {"success": True, "snapshot_id": snap_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# -----------------------------------------------------------------------------
# LIVE TREND RADAR API
# -----------------------------------------------------------------------------
@router.get("/channels/{channel_id}/trends")
def get_channel_trends(channel_id: str):
    """Returns live scored trend signals for this channel's niche."""
    with get_db() as conn:
        signals = conn.execute("""
            SELECT * FROM trend_signals
            WHERE channel_id = ?
            ORDER BY trend_score DESC, discovered_at DESC
            LIMIT 20
        """, (channel_id,)).fetchall()
        result = []
        for s in signals:
            s_dict = dict(s)
            s_dict["score"] = s_dict.get("trend_score", 0.0)
            s_dict["source_platform"] = s_dict.get("source", "RSS")
            s_dict["topic_title"] = s_dict.get("title", "")
            s_dict["context_summary"] = s_dict.get("summary", "")
            result.append(s_dict)
        return {
            "channel_id": channel_id,
            "trends": result
        }


# -----------------------------------------------------------------------------
# BATCH CREATOR ANALYSIS & STARTER PACK API
# -----------------------------------------------------------------------------
class BulkAddCreatorsRequest(BaseModel):
    handles: List[str]
    platform: str = "youtube"


@router.post("/channels/{channel_id}/load-starter-pack")
def load_channel_starter_pack(channel_id: str):
    """Loads the niche-specific benchmark competitor starter pack for a channel."""
    try:
        res = CreatorTracker.load_starter_pack(channel_id)
        return {"success": True, **res}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/channels/{channel_id}/bulk-add-creators")
def bulk_add_channel_creators(channel_id: str, req: BulkAddCreatorsRequest):
    """Bulk adds up to 50 competitor handles or URLs to a channel."""
    try:
        added = CreatorTracker.bulk_add_creators(channel_id, req.handles, req.platform)
        return {"success": True, "channel_id": channel_id, "creators_added": added}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/channels/{channel_id}/analyze-batch")
def start_channel_batch_analysis(channel_id: str):
    """
    Spawns background batch intelligence analysis across all tracked creators.
    Returns job_id for frontend real-time progress bar polling.
    """
    try:
        job_id = CreatorTracker.start_batch_analysis_job(channel_id)
        return {"success": True, "job_id": job_id, "message": "Batch analysis started in background."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/jobs/{job_id}")
def get_batch_job_status_endpoint(job_id: str):
    """Returns live progress (Channels Analyzed: X / N, progress_percent) for a batch job."""
    status = CreatorTracker.get_batch_job_status(job_id)
    if not status:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return status
