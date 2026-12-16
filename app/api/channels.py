"""
Channels API Router.
Supports dynamic channel slots (channel_01..05 + Unlimited Add-Ons).
"""
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from app.database import get_db, get_iso_now
from app.models import ChannelCreate, ChannelUpdate, ChannelResponse, OAuthConnectRequest
from app.core.autopilot_scheduler import ChannelAutopilotEngine
from app.core.director_brain import DirectorBrain
from app.core.oauth_manager import OAuthManager
from app.core.publisher_brain import YouTubePublisher
from app.core.scheduler import IST, SchedulerService, _parse_iso_to_ist, infer_channel_category_sub

router = APIRouter(prefix="/api/channels", tags=["channels"])


def _format_channel(row: Dict[str, Any]) -> Dict[str, Any]:
    ch = dict(row)
    try:
        ch["sub_niches"] = json.loads(ch["sub_niches"])
    except Exception:
        ch["sub_niches"] = []
    try:
        ch["posting_schedule"] = json.loads(ch["posting_schedule"])
    except Exception:
        ch["posting_schedule"] = ["12:00", "18:30", "21:00"]
    ch["ai_auto_niche_enabled"] = bool(ch["ai_auto_niche_enabled"])
    inferred_cat, inferred_sub = infer_channel_category_sub(ch.get("niche", ""), ch.get("name", ""))
    ch["category"] = (ch.get("default_category") or "").strip() or inferred_cat
    ch["subcategory"] = (ch.get("default_subcategory") or "").strip() or inferred_sub
    ch["default_language"] = (ch.get("default_language") or "").strip() or "Hinglish"
    ch["visual_style"] = (ch.get("visual_style") or "").strip() or "paper_documentary"
    ch["default_hashtags"] = ch.get("default_hashtags") or ""
    ch["social_handle"] = ch.get("social_handle") or ""
    ch["autopilot_enabled"] = bool(ch.get("autopilot_enabled"))
    ch["videos_per_day"] = max(1, min(6, int(ch.get("videos_per_day") or 1)))
    try:
        pts = json.loads(ch.get("publish_times_ist") or "[]")
        ch["publish_times_ist"] = pts if isinstance(pts, list) and pts else ch["posting_schedule"][:1]
    except Exception:
        ch["publish_times_ist"] = ch["posting_schedule"][:1] or ["18:00"]
    ch["production_mode"] = DirectorBrain.resolve_production_mode(ch.get("production_mode"), ch.get("visual_style"))
    ch["oauth_connected"] = YouTubePublisher.has_oauth_token(ch.get("channel_id", ""))
    return ch

@router.get("", response_model=List[ChannelResponse])
@router.get("/", response_model=List[ChannelResponse])
def list_channels():
    """Returns all channel slots. If 0 channels, auto-seeds default channel."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM channels ORDER BY channel_id ASC")
        rows = cursor.fetchall()
        if not rows:
            now = get_iso_now()
            default_id = "channel_01"
            sub_niches = ["Geopolitics & Defense", "Historical Mysteries", "Infrastructure Mega Projects"]
            schedules = ["12:00", "18:30", "21:00"]
            cursor.execute("""
            INSERT INTO channels (
                channel_id, name, niche, sub_niches, ai_auto_niche_enabled,
                target_audience, tone_and_style, posting_schedule,
                youtube_status, instagram_status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                default_id,
                "India Documentary Studio",
                "Documentary & Current Affairs",
                json.dumps(sub_niches),
                1,
                "Curious youth and professionals",
                "Authoritative, investigative, cinematic",
                json.dumps(schedules),
                "sandbox_active",
                "sandbox_active",
                now,
                now
            ))
            cursor.execute("SELECT * FROM channels ORDER BY channel_id ASC")
            rows = cursor.fetchall()
        return [_format_channel(row) for row in rows]

@router.post("", response_model=ChannelResponse)
def add_new_channel_slot(data: ChannelCreate):
    """
    '+ Add New Channel Slot' endpoint.
    Dynamically creates an additional channel slot (e.g. channel_06, channel_07...).
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT channel_id FROM channels ORDER BY channel_id ASC")
        existing_ids = [row["channel_id"] for row in cursor.fetchall()]

        # Generate next available channel_id slot
        slot_num = 1
        while f"channel_{slot_num:02d}" in existing_ids:
            slot_num += 1
        new_channel_id = f"channel_{slot_num:02d}"

        now = get_iso_now()
        sub_niches = data.sub_niches or [f"{data.niche} Breakdown", f"Viral {data.niche} Cases"]
        schedules = data.posting_schedule or ["12:00", "18:30", "21:00"]
        inf_cat, inf_sub = infer_channel_category_sub(data.niche, data.name)
        def_cat = (data.category or "").strip() or inf_cat
        def_sub = (data.subcategory or "").strip() or inf_sub
        def_lang = (data.default_language or "").strip() or "Hinglish"
        vis_style = (data.visual_style or "").strip() or "paper_documentary"
        def_tags = (data.default_hashtags or "").strip()
        handle = (data.social_handle or "").strip()

        cursor.execute("""
        INSERT INTO channels (
            channel_id, name, niche, sub_niches, ai_auto_niche_enabled,
            target_audience, tone_and_style, posting_schedule,
            youtube_status, instagram_status,
            default_category, default_subcategory, default_language,
            visual_style, default_hashtags, social_handle,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            new_channel_id,
            data.name,
            data.niche,
            json.dumps(sub_niches),
            1 if data.ai_auto_niche_enabled else 0,
            data.target_audience or "General audience",
            data.tone_and_style or "Punchy, fast-paced, high retention",
            json.dumps(schedules),
            "sandbox_active",
            "sandbox_active",
            def_cat,
            def_sub,
            def_lang,
            vis_style,
            def_tags,
            handle,
            now,
            now
        ))

        cursor.execute("SELECT * FROM channels WHERE channel_id = ?", (new_channel_id,))
        return _format_channel(cursor.fetchone())

@router.get("/{channel_id}", response_model=ChannelResponse)
def get_channel(channel_id: str):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Channel slot not found")
        return _format_channel(row)

@router.put("/{channel_id}", response_model=ChannelResponse)
def update_channel(channel_id: str, data: ChannelUpdate):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Channel slot not found")

        current = dict(row)
        name = data.name if data.name is not None else current["name"]
        niche = data.niche if data.niche is not None else current["niche"]
        sub_niches = json.dumps(data.sub_niches) if data.sub_niches is not None else current["sub_niches"]
        ai_auto = 1 if (data.ai_auto_niche_enabled if data.ai_auto_niche_enabled is not None else current["ai_auto_niche_enabled"]) else 0
        target = data.target_audience if data.target_audience is not None else current["target_audience"]
        tone = data.tone_and_style if data.tone_and_style is not None else current["tone_and_style"]
        schedule = json.dumps(data.posting_schedule) if data.posting_schedule is not None else current["posting_schedule"]
        yt_status = data.youtube_status if data.youtube_status is not None else current["youtube_status"]
        ig_status = data.instagram_status if data.instagram_status is not None else current["instagram_status"]
        inf_cat, inf_sub = infer_channel_category_sub(niche, name)
        def_cat = data.category if data.category is not None else (current.get("default_category") or inf_cat)
        def_sub = data.subcategory if data.subcategory is not None else (current.get("default_subcategory") or inf_sub)
        def_lang = data.default_language if data.default_language is not None else (current.get("default_language") or "Hinglish")
        vis_style = data.visual_style if data.visual_style is not None else (current.get("visual_style") or "paper_documentary")
        def_tags = data.default_hashtags if data.default_hashtags is not None else (current.get("default_hashtags") or "")
        handle = data.social_handle if data.social_handle is not None else (current.get("social_handle") or "")

        cursor.execute("""
        UPDATE channels SET
            name = ?, niche = ?, sub_niches = ?, ai_auto_niche_enabled = ?,
            target_audience = ?, tone_and_style = ?, posting_schedule = ?,
            youtube_status = ?, instagram_status = ?,
            default_category = ?, default_subcategory = ?, default_language = ?,
            visual_style = ?, default_hashtags = ?, social_handle = ?,
            updated_at = ?
        WHERE channel_id = ?
        """, (
            name, niche, sub_niches, ai_auto, target, tone, schedule,
            yt_status, ig_status, def_cat, def_sub, def_lang, vis_style,
            def_tags, handle, get_iso_now(), channel_id
        ))

        cursor.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,))
        return _format_channel(cursor.fetchone())

@router.post("/{channel_id}/connect-oauth")
def connect_channel_oauth(channel_id: str, req: OAuthConnectRequest):
    """Configures OAuth credentials or Sandbox Simulation for YouTube or Instagram."""
    res = OAuthManager.connect_account(
        channel_id=channel_id,
        platform=req.platform,
        client_id=req.client_id,
        client_secret=req.client_secret,
        access_token=req.access_token,
        account_name=req.account_name,
        sandbox_simulate=req.sandbox_simulate
    )
    if "error" in res:
        raise HTTPException(status_code=400, detail=res["error"])
    return res

@router.delete("/{channel_id}")
def delete_channel(channel_id: str):
    """Deletes a custom channel slot."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT channel_id FROM channels WHERE channel_id = ?", (channel_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Channel not found")
        cursor.execute("DELETE FROM channels WHERE channel_id = ?", (channel_id,))
    return {"status": "deleted", "channel_id": channel_id}


class ChannelVideoUpdateRequest(BaseModel):
    caption_title: Optional[str] = None
    caption_description: Optional[str] = None
    caption_hashtags: Optional[str] = None
    published_url: Optional[str] = None
    mark_posted: Optional[bool] = None


def _fmt_ist_label(iso_str: Optional[str]) -> str:
    if not iso_str:
        return ""
    try:
        return _parse_iso_to_ist(str(iso_str)).strftime("%d %b %Y, %I:%M %p IST")
    except Exception:
        return str(iso_str)[:16]


@router.get("/{channel_id}/workspace")
def get_channel_workspace(channel_id: str):
    """Returns full per-channel hub: overview metrics, grouped videos, captions, schedules, and niche settings."""
    SchedulerService._ensure_ready()
    with get_db() as conn:
        ch_row = conn.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,)).fetchone()
        if not ch_row:
            raise HTTPException(status_code=404, detail="Channel not found")
        ch = _format_channel(ch_row)

        ap_row = conn.execute(
            "SELECT * FROM autopilot_rules WHERE channel_id = ?", (channel_id,)
        ).fetchone()
        if ap_row:
            autopilot_rule = {
                **dict(ap_row),
                "enabled": bool(ap_row["enabled"]),
                "channel_name": ch["name"],
            }
        else:
            slots = ch.get("posting_schedule") or ["18:00"]
            autopilot_rule = {
                "id": "",
                "channel_id": channel_id,
                "channel_name": ch["name"],
                "category": ch["category"],
                "subcategory": ch["subcategory"],
                "daily_time_ist": slots[0] if slots else "18:00",
                "visual_style": ch["visual_style"],
                "enabled": False,
                "last_run_date": "",
                "last_task_id": "",
            }

        task_rows = conn.execute(
            """
            SELECT * FROM pipeline_tasks
            WHERE channel_id = ?
            ORDER BY created_at DESC
            """,
            (channel_id,),
        ).fetchall()
        audit_map = {
            r["task_id"]: dict(r)
            for r in conn.execute(
                "SELECT task_id, overall_score, verdict FROM quality_audits WHERE task_id IN (SELECT task_id FROM pipeline_tasks WHERE channel_id = ?)",
                (channel_id,),
            ).fetchall()
        }
        sched_rows = conn.execute(
            """
            SELECT * FROM scheduled_jobs
            WHERE channel_id = ? AND status = 'scheduled'
            ORDER BY run_at_iso ASC
            """,
            (channel_id,),
        ).fetchall()

    ready_videos: List[Dict[str, Any]] = []
    scheduled_videos: List[Dict[str, Any]] = []
    posted_videos: List[Dict[str, Any]] = []

    for r in task_rows:
        t = dict(r)
        st = str(t.get("stage") or "").lower()
        has_mp4 = bool(str(t.get("video_path") or "").strip())
        if not has_mp4 and st not in ("scheduled", "posted", "published"):
            continue
        try:
            notes = json.loads(t.get("research_notes") or "{}")
            if not isinstance(notes, dict):
                notes = {}
        except Exception:
            notes = {}
        sp = notes.get("social_pack") if isinstance(notes.get("social_pack"), dict) else {}
        raw_tags = sp.get("hashtags", "")
        if isinstance(raw_tags, list):
            tags_str = " ".join(str(x) for x in raw_tags)
        else:
            tags_str = str(raw_tags or ch.get("default_hashtags") or "#Shorts #Reels")

        audit = audit_map.get(t["task_id"], {})
        tid = t["task_id"]
        vid_card = {
            "task_id": tid,
            "channel_id": channel_id,
            "topic": t.get("topic") or "Untitled Video",
            "hook": t.get("hook") or "",
            "duration_sec": int(t.get("duration_sec") or 0),
            "stage": st,
            "qa_score": round(float(audit.get("overall_score") or 0), 1),
            "virality_score": round(float(t.get("virality_score") or 0), 1),
            "video_url": f"/api/storage/task-media/{tid}.mp4" if has_mp4 else "",
            "thumbnail_url": f"/api/storage/task-media/{tid}_thumb.jpg" if has_mp4 else "",
            "caption_title": sp.get("viral_title") or t.get("topic") or "",
            "caption_description": sp.get("description") or t.get("hook") or "",
            "caption_hashtags": tags_str,
            "published_url": (t.get("published_url") or notes.get("published_url") or ""),
            "published_time": _fmt_ist_label(t.get("published_time")),
            "scheduled_time": _fmt_ist_label(t.get("scheduled_time")),
            "created_at": _fmt_ist_label(t.get("created_at")),
            "created_at_iso": t.get("created_at") or "",
            "published_time_raw": t.get("published_time") or t.get("updated_at") or "",
        }
        if st in ("posted", "published"):
            posted_videos.append(vid_card)
        elif st == "scheduled":
            scheduled_videos.append(vid_card)
        elif has_mp4:
            ready_videos.append(vid_card)

    upcoming_schedule = [
        SchedulerService._format_scheduled_row(sr, {channel_id: ch["name"]})
        for sr in sched_rows
    ]
    last_post_at = posted_videos[0]["published_time"] if posted_videos else "No posts yet"
    if upcoming_schedule:
        next_sched_at = upcoming_schedule[0]["run_at_ist_label"]
    elif autopilot_rule.get("enabled"):
        next_sched_at = f"Daily {autopilot_rule.get('daily_time_ist', '18:00')} IST (Auto-Pilot)"
    else:
        next_sched_at = "Not scheduled"

    return {
        "channel": {**ch, "autopilot_rule": autopilot_rule},
        "overview": {
            "last_post_at": last_post_at,
            "next_scheduled_at": next_sched_at,
            "ready_count": len(ready_videos),
            "scheduled_count": len(scheduled_videos) + len(upcoming_schedule),
            "posted_count": len(posted_videos),
            "autopilot_enabled": bool(autopilot_rule.get("enabled")),
        },
        "videos": {
            "ready": ready_videos,
            "scheduled": scheduled_videos,
            "posted": posted_videos,
        },
        "upcoming_schedule": upcoming_schedule,
    }


@router.post("/{channel_id}/videos/{task_id}")
def update_channel_video_metadata(channel_id: str, task_id: str, req: ChannelVideoUpdateRequest):
    """Saves editable caption/title/hashtags, published post URL, and optional Mark as Posted transition."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM pipeline_tasks WHERE task_id = ? AND channel_id = ?",
            (task_id, channel_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Video task not found for this channel")

        cur = dict(row)
        try:
            notes = json.loads(cur.get("research_notes") or "{}")
            if not isinstance(notes, dict):
                notes = {}
        except Exception:
            notes = {}
        sp = notes.get("social_pack") if isinstance(notes.get("social_pack"), dict) else {}

        if req.caption_title is not None:
            sp["viral_title"] = req.caption_title.strip()
        if req.caption_description is not None:
            sp["description"] = req.caption_description.strip()
        if req.caption_hashtags is not None:
            sp["hashtags"] = [t for t in req.caption_hashtags.split() if t.strip()]

        notes["social_pack"] = sp
        pub_url = req.published_url.strip() if req.published_url is not None else (cur.get("published_url") or "")
        if pub_url:
            notes["published_url"] = pub_url

        now_iso = get_iso_now()
        new_stage = cur["stage"]
        pub_time = cur.get("published_time") or ""
        if req.mark_posted:
            new_stage = "posted"
            pub_time = now_iso

        conn.execute(
            """
            UPDATE pipeline_tasks
            SET research_notes = ?,
                published_url = ?,
                stage = ?,
                published_time = ?,
                updated_at = ?
            WHERE task_id = ? AND channel_id = ?
            """,
            (json.dumps(notes, ensure_ascii=False), pub_url, new_stage, pub_time, now_iso, task_id, channel_id),
        )

    return {
        "success": True,
        "task_id": task_id,
        "channel_id": channel_id,
        "stage": new_stage,
        "published_url": pub_url,
        "published_time": _fmt_ist_label(pub_time),
    }


class ChannelAutopilotRequest(BaseModel):
    autopilot_enabled: bool = True
    videos_per_day: int = 1
    publish_times_ist: Optional[List[str]] = None
    production_mode: str = "smart_hybrid"


@router.get("/{channel_id}/autopilot")
def get_channel_autopilot_settings(channel_id: str) -> Dict[str, Any]:
    """Returns per-channel 24x7 Auto-Pilot switch, videos/day, IST slots, production_mode & YouTube OAuth status."""
    try:
        return {"ok": True, **ChannelAutopilotEngine.get_channel_autopilot(channel_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/{channel_id}/autopilot")
@router.put("/{channel_id}/autopilot")
def update_channel_autopilot_settings(channel_id: str, req: ChannelAutopilotRequest) -> Dict[str, Any]:
    """Updates per-channel 24x7 Auto-Pilot switch, videos/day, publish times & production_mode."""
    try:
        return ChannelAutopilotEngine.set_channel_autopilot(
            channel_id,
            autopilot_enabled=req.autopilot_enabled,
            videos_per_day=req.videos_per_day,
            publish_times_ist=req.publish_times_ist,
            production_mode=req.production_mode,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
