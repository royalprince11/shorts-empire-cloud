"""
Storage & Media Stream API Router.
Tracks real library storage and streams multi-scene 9:16 vertical MP4 video files.
"""
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from app.config import (
    LIBRARY_DIR, STAGING_DIR, READY_DIR, PUBLISHED_DIR, REJECTED_DIR,
    STORAGE_WARNING_THRESHOLD_MB
)
from app.database import get_db, get_iso_now, reset_clean_database

router = APIRouter(prefix="/api/storage", tags=["storage"])

FOLDER_MAP = {
    "staging": STAGING_DIR,
    "ready": READY_DIR,
    "published": PUBLISHED_DIR,
    "rejected": REJECTED_DIR
}

@router.get("/overview")
def get_storage_overview():
    total_bytes = 0
    folder_metrics = []

    for name, path in FOLDER_MAP.items():
        files = [f for f in path.glob("**/*") if f.is_file()]
        size_bytes = sum(f.stat().st_size for f in files)
        total_bytes += size_bytes
        size_mb = round(size_bytes / (1024 * 1024), 2)

        folder_metrics.append({
            "name": name,
            "path": str(path),
            "file_count": len(files),
            "size_mb": size_mb,
            "status": "Healthy" if size_mb < 5000 else "High Usage"
        })

    total_mb = round(total_bytes / (1024 * 1024), 2)
    is_warning = total_mb > STORAGE_WARNING_THRESHOLD_MB

    return {
        "folders": folder_metrics,
        "total_size_mb": total_mb,
        "warning_threshold_mb": STORAGE_WARNING_THRESHOLD_MB,
        "is_warning": is_warning
    }

@router.post("/purge-staging")
def purge_staging_folder():
    deleted_count = 0
    for f in STAGING_DIR.glob("*.*"):
        if f.is_file():
            try:
                f.unlink()
                deleted_count += 1
            except Exception:
                pass

    with get_db() as conn:
        conn.execute("""
        INSERT INTO supervisor_logs (log_type, channel_id, message, timestamp)
        VALUES ('INFO', 'system', ?, ?)
        """, (f"Storage cleanup: Purged {deleted_count} temporary files from staging.", get_iso_now()))

    return {"status": "purged", "deleted_files_count": deleted_count}


@router.post("/purge-caches")
def purge_stale_caches():
    """Safely purges temporary media/BGM/bundler caches while preserving DB history, ready, and published videos."""
    import shutil
    root = LIBRARY_DIR.parent
    deleted_files = 0
    freed_bytes = 0

    for cache_target in (
        LIBRARY_DIR / "assets" / "cache",
        STAGING_DIR,
        root / "staging",
        root / "assets" / "bgm" / "generated_v2",
        root / "engines" / "remotion_studio" / ".remotion",
        root / "engines" / "remotion_studio" / "node_modules" / ".cache",
    ):
        if cache_target.exists():
            for p in list(cache_target.rglob("*")):
                if p.is_file():
                    try:
                        sz = p.stat().st_size
                        p.unlink()
                        deleted_files += 1
                        freed_bytes += sz
                    except Exception:
                        pass
            for sub in sorted([d for d in cache_target.rglob("*") if d.is_dir()], reverse=True):
                try:
                    shutil.rmtree(sub, ignore_errors=True)
                except Exception:
                    pass

    return {
        "status": "caches_purged",
        "deleted_files": deleted_files,
        "freed_mb": round(freed_bytes / (1024 * 1024), 2),
    }

@router.post("/clean-reset")
def execute_clean_reset():
    """Resets database and library to clean state (5 initial channels, zero dummy tasks)."""
    reset_clean_database()
    return {"status": "reset_successful", "message": "Clean database initialized with zero dummy rows."}

WORKSPACE_ROOT = LIBRARY_DIR.parent / "workspace"

@router.api_route("/task-media/{filename}", methods=["GET", "HEAD"])
def stream_task_media(filename: str):
    """
    Unified media resolver for task outputs (videos and thumbnails).
    Searches across READY_DIR -> PUBLISHED_DIR -> STAGING_DIR -> WORKSPACE_ROOT.
    Supports HTTP Range requests for video players.
    """
    safe_name = Path(filename).name
    task_id = safe_name.split(".")[0].replace("_thumb", "")
    
    candidate_paths = [
        READY_DIR / safe_name,
        PUBLISHED_DIR / safe_name,
        STAGING_DIR / safe_name,
        WORKSPACE_ROOT / task_id / safe_name,
        WORKSPACE_ROOT / task_id / f"{task_id}_master.mp4" if safe_name.endswith(".mp4") else WORKSPACE_ROOT / task_id / "checkpoint_d_still.jpg",
        WORKSPACE_ROOT / safe_name
    ]

    resolved_path = None
    for p in candidate_paths:
        if p.exists() and p.is_file():
            resolved_path = p
            break

    if not resolved_path:
        raise HTTPException(status_code=404, detail=f"Media file '{safe_name}' not found in any library or workspace folder.")

    media_type = "video/mp4" if safe_name.endswith(".mp4") else ("image/jpeg" if safe_name.endswith((".jpg", ".jpeg")) else "application/octet-stream")
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "public, max-age=3600"
    }
    return FileResponse(resolved_path, media_type=media_type, headers=headers)

@router.api_route("/file/{folder}/{filename}", methods=["GET", "HEAD"])
def legacy_stream_file(folder: str, filename: str):
    """Legacy route compatibility that proxies to stream_task_media."""
    return stream_task_media(filename)

@router.api_route("/media/{folder}/{filename}", methods=["GET", "HEAD"])
def stream_media_file(folder: str, filename: str):
    if folder not in FOLDER_MAP:
        raise HTTPException(status_code=400, detail="Invalid library folder")

    safe_name = Path(filename).name
    file_path = FOLDER_MAP[folder] / safe_name

    if not file_path.exists():
        # Fallback to general task media resolver before 404
        return stream_task_media(safe_name)

    media_type = "video/mp4" if safe_name.endswith(".mp4") else "image/jpeg"
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "public, max-age=3600"
    }
    return FileResponse(file_path, media_type=media_type, headers=headers)
