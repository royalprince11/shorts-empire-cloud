"""
Kaggle Cloud GPU Integration API Router.
Provides non-technical, simple controls for:
- Connection and authentication verification
- Pushing 1080x1920 multi-scene video batches to Kaggle GPU (2x Tesla T4)
- Checking remote batch render status
- Pulling completed packages with SHA256 checksum verification
- Local laptop worker fallback (₹0 budget, low RAM)
"""
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.kaggle_bridge import KaggleBridge
from app.database import get_db

router = APIRouter(prefix="/api/kaggle", tags=["Kaggle GPU"])

class BatchPushRequest(BaseModel):
    task_ids: Optional[List[str]] = None
    kernel_slug: Optional[str] = "shorts-reels-gpu-renderer"

class BatchPullRequest(BaseModel):
    kernel_ref: Optional[str] = None
    kernel_slug: Optional[str] = "shorts-reels-gpu-renderer"

class WorkerUrlRequest(BaseModel):
    worker_url: str = ""

@router.get("/worker")
def get_kaggle_worker_status() -> Dict[str, Any]:
    """Returns configured KAGGLE_WORKER_URL and live GPU /health probe."""
    health = KaggleBridge.check_worker_health(timeout=4.0, use_cache=False)
    return {
        "worker_url": health.get("worker_url", ""),
        "online": bool(health.get("online", False)),
        "health": health,
    }

@router.post("/worker")
def save_kaggle_worker_url(req: WorkerUrlRequest) -> Dict[str, Any]:
    """Saves KAGGLE_WORKER_URL into supervisor_settings (no .env/schema changes) and probes /health."""
    health = KaggleBridge.set_worker_url(req.worker_url)
    return {
        "success": True,
        "worker_url": health.get("worker_url", ""),
        "online": bool(health.get("online", False)),
        "health": health,
    }

@router.post("/test-worker")
def test_kaggle_worker_url(req: WorkerUrlRequest = WorkerUrlRequest()) -> Dict[str, Any]:
    """Tests live GPU /health connectivity for the supplied or saved KAGGLE_WORKER_URL."""
    url = req.worker_url.strip() if req.worker_url and req.worker_url.strip() else None
    if url is not None:
        health = KaggleBridge.set_worker_url(url)
    else:
        health = KaggleBridge.check_worker_health(timeout=6.0, use_cache=False)
    return {
        "worker_url": health.get("worker_url", ""),
        "online": bool(health.get("online", False)),
        "health": health,
    }

@router.get("/status")
def get_kaggle_status() -> Dict[str, Any]:
    """Returns Kaggle API connectivity and current cloud worker status."""
    conn_info = KaggleBridge.verify_connection()

    # Query database for queue stats
    with get_db() as conn:
        kaggle_queued = conn.execute("SELECT COUNT(*) FROM pipeline_tasks WHERE stage = 'kaggle_queue'").fetchone()[0]
        rendering_count = conn.execute("SELECT COUNT(*) FROM pipeline_tasks WHERE stage IN ('rendering', 'visuals')").fetchone()[0]
        ready_count = conn.execute("SELECT COUNT(*) FROM pipeline_tasks WHERE stage = 'ready'").fetchone()[0]

    return {
        "connection": conn_info,
        "queue_stats": {
            "kaggle_queued": kaggle_queued,
            "rendering_pending": rendering_count,
            "ready_videos": ready_count
        },
        "hardware": "2x Tesla T4 GPU (Cloud Accelerator)",
        "weekly_quota": "30 hrs / week free"
    }

@router.post("/verify")
def verify_kaggle_connection() -> Dict[str, Any]:
    """Tests Kaggle API authentication cleanly without exposing credentials."""
    return KaggleBridge.verify_connection()

@router.post("/push-batch")
def push_batch_to_gpu(req: BatchPushRequest = BatchPushRequest()) -> Dict[str, Any]:
    """Pushes a batch of 1080x1920 video jobs to Kaggle GPU for rendering."""
    try:
        result = KaggleBridge.push_batch_to_kaggle(
            task_ids=req.task_ids,
            slug=req.kernel_slug or "shorts-reels-gpu-renderer"
        )
        return {
            "success": True,
            "message": f"Batch of {result['jobs_count']} tasks pushed to Kaggle 2x Tesla T4 GPU.",
            "data": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to push batch to Kaggle: {str(e)}")

@router.get("/batch-status")
def check_gpu_batch_status(slug: str = "shorts-reels-gpu-renderer") -> Dict[str, Any]:
    """Checks whether the Kaggle GPU worker is QUEUED, RUNNING, or COMPLETE."""
    try:
        return KaggleBridge.check_batch_status(slug=slug)
    except Exception as e:
        return {
            "status": "ERROR",
            "is_complete": False,
            "is_running": False,
            "error": str(e)
        }

@router.post("/pull-batch")
def pull_gpu_batch(req: BatchPullRequest = BatchPullRequest()) -> Dict[str, Any]:
    """
    Pulls completed MP4 files from Kaggle, verifies SHA256 checksums,
    and updates tasks into library/ready/.
    """
    try:
        result = KaggleBridge.pull_batch_results(
            kernel_ref=req.kernel_ref,
            slug=req.kernel_slug or "shorts-reels-gpu-renderer"
        )
        return {
            "success": True,
            "message": f"Successfully pulled and verified {result['packages_count']} packages into library/ready/.",
            "data": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to pull batch from Kaggle: {str(e)}")

@router.post("/run-local-batch")
def run_local_batch(req: BatchPushRequest = BatchPushRequest()) -> Dict[str, Any]:
    """Runs the worker script locally for zero-wait laptop batch rendering."""
    try:
        result = KaggleBridge.run_local_worker_emulation(task_ids=req.task_ids)
        return {
            "success": True,
            "message": f"Completed local batch of {result['packages_count']} packages.",
            "data": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Local batch execution failed: {str(e)}")
