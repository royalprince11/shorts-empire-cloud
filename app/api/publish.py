"""
Phase 5: Auto-Packaging & YouTube Publishing API Router (`/api/publish/*`).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.core.publisher_brain import (
    YouTubePublisher,
    _clamp_title_60,
    package_video_for_publish,
)
from app.database import get_db, get_iso_now

router = APIRouter(prefix="/api/publish", tags=["publish"])


class PublishPackageUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[Any] = None  # List[str] or comma/space-separated str
    privacy_status: Optional[str] = None
    publish_at: Optional[str] = None


class PublishUploadRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[Any] = None
    privacy_status: Optional[str] = "private"
    publish_at: Optional[str] = None
    post_render_audit: Optional[str] = None


def _parse_tags(raw: Any) -> Optional[List[str]]:
    if raw is None:
        return None
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()][:12]
    txt = str(raw).strip()
    if not txt:
        return []
    parts = [p.strip().lstrip("#") for p in re.split(r"[,;\n]+", txt) if p.strip()]
    return parts[:12]


@router.get("/list")
def list_publish_packages(channel_id: str = Query("ALL")) -> Dict[str, Any]:
    """Lists all packaged/ready/scheduled/published videos (auto-packaging any newly ready tasks)."""
    cid_filter = (channel_id or "ALL").strip()
    with get_db() as conn:
        ch_map = {r["channel_id"]: dict(r) for r in conn.execute("SELECT * FROM channels").fetchall()}
        missing = conn.execute(
            """
            SELECT t.task_id, t.channel_id, t.topic, t.video_path
            FROM pipeline_tasks t
            LEFT JOIN publish_packages p ON p.task_id = t.task_id
            WHERE t.stage IN ('ready', 'completed', 'scheduled', 'posted', 'published')
              AND t.video_path != '' AND p.task_id IS NULL
            ORDER BY t.created_at DESC
            LIMIT 25
            """
        ).fetchall()

    for m in missing:
        try:
            package_video_for_publish(
                m["task_id"],
                channel_id=m["channel_id"],
                topic=m["topic"],
                video_path=Path(m["video_path"]) if m["video_path"] else None,
            )
        except Exception:
            pass

    with get_db() as conn:
        if cid_filter and cid_filter.upper() != "ALL":
            rows = conn.execute(
                "SELECT * FROM publish_packages WHERE channel_id = ? ORDER BY updated_at DESC",
                (cid_filter,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM publish_packages ORDER BY updated_at DESC"
            ).fetchall()

    items: List[Dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        try:
            tags = json.loads(d.pop("tags_json", "[]") or "[]")
        except Exception:
            tags = []
        cid = d.get("channel_id", "")
        tid = d.get("task_id", "")
        ch = ch_map.get(cid, {})
        items.append(
            {
                **d,
                "tags": tags,
                "tags_text": ", ".join(tags),
                "channel_name": ch.get("name", cid),
                "oauth_connected": YouTubePublisher.has_oauth_token(cid),
                "video_url": f"/api/storage/task-media/{tid}.mp4" if d.get("video_path") else "",
                "thumbnail_url": f"/api/storage/task-media/{tid}_thumb.jpg" if d.get("thumbnail_path") else "",
            }
        )

    return {
        "status": "ok",
        "count": len(items),
        "packages": items,
    }


@router.post("/package/{task_id}")
def generate_publish_package(task_id: str, force_refresh: bool = Query(True)) -> Dict[str, Any]:
    """Generates or refreshes SEO metadata + sharpest 3s thumbnail frame for a task."""
    with get_db() as conn:
        pt = conn.execute("SELECT * FROM pipeline_tasks WHERE task_id = ?", (task_id,)).fetchone()
    if not pt:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")
    pkg = package_video_for_publish(
        task_id,
        channel_id=pt["channel_id"],
        topic=pt["topic"],
        force_refresh=force_refresh,
    )
    return {"ok": True, "package": pkg}


@router.put("/package/{task_id}")
def update_publish_package(task_id: str, req: PublishPackageUpdateRequest) -> Dict[str, Any]:
    """Updates editable Title (<= 60 chars), Description, Tags, Privacy Status & Schedule time."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM publish_packages WHERE task_id = ?", (task_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Publish package for '{task_id}' not found")
        cur = dict(row)
        new_title = _clamp_title_60(req.title) if req.title is not None else cur["title"]
        new_desc = req.description.strip() if req.description is not None else cur["description"]
        parsed_tags = _parse_tags(req.tags)
        new_tags_json = json.dumps(parsed_tags, ensure_ascii=False) if parsed_tags is not None else cur["tags_json"]
        new_priv = (req.privacy_status or cur.get("privacy_status") or "private").strip().lower()
        if new_priv not in ("public", "unlisted", "private"):
            new_priv = "private"
        new_pub_at = req.publish_at.strip() if req.publish_at is not None else (cur.get("publish_at") or "")
        if new_pub_at:
            new_priv = "private"

        now_iso = get_iso_now()
        conn.execute(
            """
            UPDATE publish_packages
            SET title = ?, description = ?, tags_json = ?,
                privacy_status = ?, publish_at = ?, updated_at = ?
            WHERE task_id = ?
            """,
            (new_title, new_desc, new_tags_json, new_priv, new_pub_at, now_iso, task_id),
        )
        updated = conn.execute("SELECT * FROM publish_packages WHERE task_id = ?", (task_id,)).fetchone()

    d = dict(updated)
    try:
        d["tags"] = json.loads(d.pop("tags_json", "[]") or "[]")
    except Exception:
        d["tags"] = []
    return {"ok": True, "package": d}


@router.post("/upload/{task_id}")
def upload_publish_package(task_id: str, req: Optional[PublishUploadRequest] = None) -> Dict[str, Any]:
    """
    Uploads verified video to YouTube Data API v3 (ONLY if `POST_RENDER_AUDIT == PASS`).
    Gracefully saves `READY_FOR_UPLOAD` when channel OAuth credentials are not connected yet.
    """
    body = req or PublishUploadRequest()
    res = YouTubePublisher.publish_or_queue(
        task_id,
        post_render_audit=body.post_render_audit,
        privacy_status=body.privacy_status or "private",
        publish_at=body.publish_at,
        title=body.title,
        description=body.description,
        tags=_parse_tags(body.tags),
    )
    if res.get("blocked"):
        raise HTTPException(status_code=409, detail=res.get("error") or "Upload blocked by POST_RENDER_AUDIT gate")
    return res
