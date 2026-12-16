import logging
import os
from urllib.parse import urlparse as _urlparse

def _clean_sb_url(raw: str) -> str:
    raw = str(raw or "").strip().strip('"').strip("'")
    if not raw:
        return ""
    if not raw.startswith(("http://", "https://")):
        raw = "https://" + raw
    parsed = _urlparse(raw)
    return f"{parsed.scheme}://{parsed.netloc}".rstrip("/") if parsed.netloc else raw.rstrip("/")

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

log = logging.getLogger(__name__)

BUCKET_NAME = "shorts-vault"


def _slug(text: str, max_len: int = 42) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "short").lower()).strip("-")
    return (s[:max_len].strip("-")) or "short"


def _rest_headers(sb_key: str, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    h = {"apikey": sb_key, "Content-Type": "application/json"}
    if sb_key.startswith("eyJ"):
        h["Authorization"] = f"Bearer {sb_key}"
    if extra:
        h.update(extra)
    return h


def _storage_headers(sb_key: str, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    h = {"apikey": sb_key, "Authorization": f"Bearer {sb_key}"}
    if extra:
        h.update(extra)
    return h


def _upload_file(
    client: httpx.Client,
    sb_url: str,
    sb_key: str,
    storage_path: str,
    file_path: Path,
    content_type: str,
) -> Optional[str]:
    if not file_path or not file_path.is_file():
        return None
    url = f"{sb_url}/storage/v1/object/{BUCKET_NAME}/{storage_path}"
    headers = _storage_headers(sb_key, {"Content-Type": content_type, "x-upsert": "true"})
    resp = client.post(url, headers=headers, content=file_path.read_bytes())
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Storage upload failed ({resp.status_code}): {resp.text[:220]}")
    return f"{sb_url}/storage/v1/object/public/{BUCKET_NAME}/{storage_path}"


def _prune_old_videos(client: httpx.Client, sb_url: str, sb_key: str, keep_days: int = 14) -> int:
    """Keep Supabase Free Tier (<1 GB) clean by pruning videos older than keep_days."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat()
    headers = _rest_headers(sb_key)
    st_headers = _storage_headers(sb_key)
    try:
        r = client.get(
            f"{sb_url}/rest/v1/studio_videos",
            headers=headers,
            params={"select": "id,storage_path", "created_at": f"lt.{cutoff}", "limit": "50"},
        )
        if r.status_code != 200:
            return 0
        old_rows = r.json() or []
        if not old_rows:
            return 0
        pruned = 0
        for row in old_rows:
            sp = str(row.get("storage_path") or "").strip()
            if sp:
                # Delete MP4 and matching thumbnail if present
                for target in (sp, sp.replace(".mp4", ".jpg")):
                    client.delete(f"{sb_url}/storage/v1/object/{BUCKET_NAME}/{target}", headers=st_headers)
            vid_id = row.get("id")
            if vid_id:
                client.delete(f"{sb_url}/rest/v1/studio_videos?id=eq.{vid_id}", headers=headers)
                pruned += 1
        return pruned
    except Exception as exc:
        log.warning("[SupabaseVault] Prune skipped: %s", exc)
        return 0


def sync_render_to_supabase(
    video_path: Path,
    thumb_path: Optional[Path],
    meta: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Uploads rendered MP4 + thumbnail to Supabase Storage `shorts-vault`,
    inserts metadata into `studio_videos` & `topic_history`, and prunes >14d files.
    Gracefully skips if SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY are unset.
    """
    sb_url = _clean_sb_url(os.getenv("SUPABASE_URL") or "")
    sb_key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not (sb_url and sb_key):
        print("[SupabaseVault] SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY not set -> skipping cloud vault sync.")
        return {"ok": False, "skipped": True}

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    run_num = (os.getenv("GITHUB_RUN_NUMBER") or "local").strip()
    base_name = f"{ts}_r{run_num}_{_slug(meta.get('topic') or meta.get('title') or 'short')}"
    mp4_storage_path = f"videos/{base_name}.mp4"
    jpg_storage_path = f"videos/{base_name}.jpg"

    rest_headers = _rest_headers(sb_key, {"Prefer": "return=representation"})

    with httpx.Client(timeout=httpx.Timeout(180.0, connect=15.0)) as client:
        video_url = _upload_file(client, sb_url, sb_key, mp4_storage_path, video_path, "video/mp4")
        thumb_url = None
        if thumb_path and Path(thumb_path).is_file():
            try:
                thumb_url = _upload_file(client, sb_url, sb_key, jpg_storage_path, Path(thumb_path), "image/jpeg")
            except Exception as exc:
                print(f"[SupabaseVault] Thumbnail upload warning: {exc}")

        _jid = (os.getenv("JOB_ID") or "").strip() or None
        row_payload = {
            **({"job_id": _jid} if _jid else {}),
            "channel_id": str(meta.get("channel_id") or "channel_04"),
            "content_mode": str(meta.get("content_mode") or "facttechz"),
            "topic": str(meta.get("topic") or "Untitled Short"),
            "title": str(meta.get("title") or meta.get("topic") or "Untitled Short"),
            "hook": str(meta.get("hook") or ""),
            "script_text": str(meta.get("script_text") or ""),
            "llm_source": str(meta.get("llm_source") or ""),
            "duration_sec": float(meta.get("duration_sec") or 0),
            "file_size_mb": float(meta.get("file_size_mb") or 0),
            "qa_score": float(meta.get("qa_score") or 0),
            "virality_score": float(meta.get("virality_score") or 0),
            "video_url": video_url,
            "thumbnail_url": thumb_url,
            "storage_path": mp4_storage_path,
            "youtube_url": meta.get("youtube_url"),
            "github_run_number": run_num,
        }
        ins = client.post(f"{sb_url}/rest/v1/studio_videos", headers=rest_headers, json=row_payload)
        if ins.status_code not in (200, 201):
            raise RuntimeError(f"DB insert studio_videos failed ({ins.status_code}): {ins.text[:220]}")

        # Record topic in Supabase topic_history for cross-run dedup
        try:
            client.post(
                f"{sb_url}/rest/v1/topic_history",
                headers=rest_headers,
                json={
                    "topic": row_payload["topic"],
                    "content_mode": row_payload["content_mode"],
                    "source": "cloud_runner",
                },
            )
        except Exception:
            pass

        pruned = _prune_old_videos(client, sb_url, sb_key, keep_days=14)
        print(f"[SupabaseVault] Synced -> {video_url} (pruned_old={pruned})")
        return {"ok": True, "video_url": video_url, "thumbnail_url": thumb_url, "pruned": pruned}


def update_studio_job(
    job_id: str,
    status: str,
    error_message: Optional[str] = None,
    github_run_id: Optional[str] = None,
) -> None:
    """Update studio_jobs lifecycle (running / completed / failed) in Supabase."""
    jid = str(job_id or "").strip()
    sb_url = _clean_sb_url(os.getenv("SUPABASE_URL") or "")
    sb_key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not (jid and sb_url and sb_key):
        return
    payload: Dict[str, Any] = {
        "status": status,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if error_message is not None:
        payload["error_message"] = str(error_message)[:500]
    if github_run_id:
        payload["github_run_id"] = str(github_run_id)
    try:
        with httpx.Client(timeout=10.0) as client:
            client.patch(
                f"{sb_url}/rest/v1/studio_jobs?id=eq.{jid}",
                headers=_rest_headers(sb_key),
                json=payload,
            )
    except Exception as exc:
        log.debug("[SupabaseVault] update_studio_job skipped: %s", exc)
