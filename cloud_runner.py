import inspect
import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import httpx
from dotenv import load_dotenv

load_dotenv(override=False)

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "cloud_output"

FALLBACK_TOPICS = [
    "Why Planes Never Fly Over the Pacific Ocean in a Straight Line",
    "Why You Can Never Sink in the Dead Sea",
    "What Actually Happens Inside a Black Hole Event Horizon",
    "Why the Ocean Floor Is Less Mapped Than Mars",
    "Why Lightning Strikes Twice in the Same Place",
    "Why Antarctica Has a Blood Red Waterfall",
    "Why Bridges Never Collapse From Wind Anymore",
]


def _pick_fallback_topic() -> str:
    day_idx = datetime.now(timezone.utc).timetuple().tm_yday
    return FALLBACK_TOPICS[day_idx % len(FALLBACK_TOPICS)]


def _upload_to_youtube(video_path: Path, meta: Dict[str, Any]) -> Optional[str]:
    cid = (os.getenv("YT_CLIENT_ID") or "").strip()
    csec = (os.getenv("YT_CLIENT_SECRET") or "").strip()
    rtok = (os.getenv("YT_REFRESH_TOKEN") or "").strip()
    if not (cid and csec and rtok):
        print("[YouTube] OAuth secrets not set -> skipping upload (video saved in GitHub Artifact).")
        return None

    privacy = (os.getenv("YT_PRIVACY") or "unlisted").strip().lower()
    if privacy not in ("public", "unlisted", "private"):
        privacy = "unlisted"

    with httpx.Client(timeout=httpx.Timeout(180.0, connect=15.0)) as client:
        tok_r = client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": cid,
                "client_secret": csec,
                "refresh_token": rtok,
                "grant_type": "refresh_token",
            },
        )
        tok_r.raise_for_status()
        access_token = tok_r.json()["access_token"]

        title = str(meta.get("title") or meta.get("topic") or "Mind-Blowing Science Fact")[:92].strip()
        if "#shorts" not in title.lower():
            title = f"{title} #Shorts"[:100]

        desc = (
            f"{meta.get('hook') or meta.get('topic')}\n\n"
            f"Science Warp — Daily mind-blowing facts & mysteries explained in 60 seconds.\n"
            f"#Shorts #ScienceFacts #FactTechzStyle #HinglishFacts #ScienceWarp"
        )
        body = {
            "snippet": {
                "title": title,
                "description": desc,
                "tags": ["Shorts", "Science", "Facts", "Hinglish", "Mystery", "ScienceWarp"],
                "categoryId": "28",
                "defaultLanguage": "hi",
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
            },
        }
        video_bytes = video_path.read_bytes()
        init_r = client.post(
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(len(video_bytes)),
                "X-Upload-Content-Type": "video/mp4",
            },
            json=body,
        )
        init_r.raise_for_status()
        upload_url = init_r.headers["Location"]

        up_r = client.put(
            upload_url,
            headers={"Content-Type": "video/mp4", "Content-Length": str(len(video_bytes))},
            content=video_bytes,
        )
        up_r.raise_for_status()
        vid_id = up_r.json().get("id")
        print(f"[YouTube] Uploaded ({privacy}): https://youtube.com/shorts/{vid_id}")
        return vid_id


def main() -> int:
    os.environ.setdefault("CONTENT_MODE", "facttechz")
    os.environ.setdefault("TTS_PROVIDER", "nvidia_nim")
    os.environ.setdefault("NVIDIA_TTS_VOICE", "Magpie-Multilingual.HI-IN.Pascal")

    channel_id = (os.getenv("CHANNEL_ID") or "channel_04").strip()
    custom_topic = (os.getenv("CUSTOM_TOPIC") or "").strip()
    if custom_topic:
        auto_topic = custom_topic
    else:
        try:
            from app.core.topic_autopilot import pick_fresh_topic
            picked = pick_fresh_topic(os.environ["CONTENT_MODE"], channel_id, record=True)
            auto_topic = picked["topic"]
            print(f"[TopicAutopilot] Live pick ({picked.get('source')}): {auto_topic}")
        except Exception as _tp_exc:
            print(f"[TopicAutopilot] Fallback ({_tp_exc})")
            auto_topic = _pick_fallback_topic()

    print(f"[CloudRunner] Channel={channel_id} | Mode={os.environ['CONTENT_MODE']} | TTS={os.environ['TTS_PROVIDER']}")
    print(f"[CloudRunner] Topic={auto_topic}")
    job_id = (os.getenv("JOB_ID") or "").strip()
    run_num = (os.getenv("GITHUB_RUN_NUMBER") or "").strip()
    try:
        from app.core.supabase_vault import update_studio_job
        update_studio_job(job_id, "running", github_run_id=run_num)
    except Exception:
        pass

    try:
        from app.database import init_db
        init_db()
        print("[CloudRunner] Initialized SQLite schema & default channels.")
    except Exception as exc:
        print(f"[CloudRunner] DB init warning: {exc}")

    from app.core.agentic_brain import AgenticBrain

    fn = AgenticBrain.generate_video_with_agentic_brain
    params = inspect.signature(fn).parameters
    kwargs: Dict[str, Any] = {"channel_id": channel_id}
    if "mode" in params:
        kwargs["mode"] = "AUTO"
    if "force_engine" in params:
        kwargs["force_engine"] = "remotion_ui"
    for k in ("topic_suggestion", "topic", "custom_topic"):
        if k in params:
            kwargs[k] = auto_topic
            break

    t0 = time.perf_counter()
    res = fn(**kwargs)
    elapsed = round(time.perf_counter() - t0, 1)

    if not isinstance(res, dict):
        raise RuntimeError(f"Unexpected pipeline return type: {type(res)}")

    video_path = None
    for k in ("video_path", "output_path", "final_video", "mp4_path"):
        cand = res.get(k)
        if cand and Path(str(cand)).is_file():
            video_path = Path(str(cand))
            break
    if not video_path:
        raise RuntimeError(f"Rendered MP4 missing in result: {list(res.keys())}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    final_mp4 = OUT_DIR / "short_final.mp4"
    shutil.copy2(video_path, final_mp4)

    thumb_src = res.get("thumbnail_path")
    # EDITORIAL_HERO_THUMB: Capture crisp neon-highlighted hero frame directly from final MP4
    _thumb_done = False
    if os.getenv("EDITORIAL_PRO_MODE", "1").strip() != "0" and (OUT_DIR / "short_final.mp4").is_file():
        try:
            import subprocess as _sp
            _r = _sp.run(["ffmpeg", "-y", "-ss", "2.5", "-i", str(OUT_DIR / "short_final.mp4"), "-vframes", "1", "-q:v", "2", str(OUT_DIR / "thumbnail.jpg")], capture_output=True)
            _thumb_done = _r.returncode == 0 and (OUT_DIR / "thumbnail.jpg").is_file()
        except Exception:
            _thumb_done = False
    if (not _thumb_done) and thumb_src and Path(str(thumb_src)).is_file():
        shutil.copy2(Path(str(thumb_src)), OUT_DIR / "thumbnail.jpg")

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_sec": elapsed,
        "channel_id": channel_id,
        "content_mode": os.environ["CONTENT_MODE"],
        "topic": res.get("topic") or auto_topic,
        "title": res.get("headline") or res.get("topic") or auto_topic,
        "hook": res.get("hook") or "",
        "script_text": res.get("script_text") or "",
        "llm_source": res.get("llm_source") or "",
        "duration_sec": res.get("duration_sec") or 0,
        "file_size_mb": round(final_mp4.stat().st_size / (1024 * 1024), 2),
        "qa_score": res.get("qa_score"),
        "virality_score": res.get("virality_score"),
    }

    try:
        yt_id = _upload_to_youtube(final_mp4, meta)
        if yt_id:
            meta["youtube_url"] = f"https://youtube.com/shorts/{yt_id}"
    except Exception as exc:
        print(f"[YouTube] Upload warning (artifact still saved): {exc}")
        meta["youtube_error"] = str(exc)

    try:
        from app.core.supabase_vault import sync_render_to_supabase
        sb_res = sync_render_to_supabase(final_mp4, OUT_DIR / "thumbnail.jpg", meta)
        if sb_res.get("ok"):
            meta["supabase_video_url"] = sb_res.get("video_url")
            meta["supabase_thumbnail_url"] = sb_res.get("thumbnail_url")
    except Exception as exc:
        print(f"[SupabaseVault] Sync warning (artifact still saved): {exc}")
        meta["supabase_error"] = str(exc)

        (OUT_DIR / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        from app.core.supabase_vault import update_studio_job
        update_studio_job(job_id, "completed", github_run_id=run_num)
    except Exception:
        pass
    print(f"[CloudRunner] DONE in {elapsed}s -> {final_mp4} ({meta['file_size_mb']} MB)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as _fatal:
        try:
            from app.core.supabase_vault import update_studio_job
            update_studio_job(os.getenv("JOB_ID") or "", "failed", error_message=str(_fatal), github_run_id=os.getenv("GITHUB_RUN_NUMBER") or "")
        except Exception:
            pass
        raise
