"""
Real Category-Wise Publishing Bridge (YouTube Shorts + Instagram Reels):
- NEVER pretends a video was published if tokens/URLs are missing.
- Explicitly returns statuses: Published | Scheduled | Pending Approval | Draft Only | Token/Setup Needed | Failed.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from brain.studio_config import check_platform_credentials, get_db_channel_credential


def _pick_niche_env(base_name: str, niche: str) -> str:
    sfx = re.sub(r"[^A-Z0-9_]+", "_", str(niche or "").upper()).strip("_")
    if sfx:
        v = (os.getenv(f"{base_name}_{sfx}") or "").strip()
        if v:
            return v
    return (os.getenv(base_name) or "").strip()


def _to_rfc3339_utc(scheduled_for_ist: str) -> str:
    if not scheduled_for_ist:
        return ""
    try:
        dt = datetime.fromisoformat(scheduled_for_ist)
        if dt.tzinfo is None:
            return ""
        now = datetime.now(timezone.utc)
        dt_utc = dt.astimezone(timezone.utc)
        if (dt_utc - now).total_seconds() < 120:
            return ""
        return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return ""


_NICHE_HASHTAGS: Dict[str, str] = {
    "tech_ai": "#AI #TechNews #IndiaTech #FutureTech #Shorts #Reels",
    "finance_business": "#FinanceIndia #BusinessCaseStudy #StockMarketIndia #Economy #Shorts #Reels",
    "cricket_sports": "#CricketIndia #IPL #BCCI #CricketShorts #SportsNews #Reels",
    "india_geopolitics": "#IndiaGeopolitics #DefenceIndia #WorldAffairs #IndiaRising #Shorts #Reels",
    "science_mystery": "#SpaceFacts #ISRO #ScienceExplained #Mystery #Shorts #Reels",
    "history_untold": "#IndianHistory #UntoldHistory #Archaeology #AncientIndia #Shorts #Reels",
    "breaking_news": "#BreakingNewsIndia #CurrentAffairs #IndiaNews #Explained #Shorts #Reels",
}


def package_for_youtube(title: str, description: str, niche: str = "breaking_news") -> Dict[str, str]:
    """V14.2 YouTube Packaging: <=55 char curiosity title + #Shorts + auto-pinned engagement comment."""
    clean_t = re.sub(r"\s*#shorts?\b", "", str(title or "Breaking Deep Dive"), flags=re.I).strip()
    if len(clean_t) > 55:
        clean_t = clean_t[:52].rsplit(" ", 1)[0].rstrip(" ,:-") + "..."
    yt_title = f"{clean_t} #Shorts"[:98]
    tags_line = _NICHE_HASHTAGS.get(str(niche or "").lower(), "#Shorts #India #Explained")
    yt_desc = f"{str(description or clean_t).strip()}\n\n{tags_line}"[:4500]
    first_comment = f"Aapko is story ka sabse shocking part kaunsa laga — aur kya iska Part 2 aana chahiye? 👇"
    return {"title": yt_title, "description": yt_desc, "first_comment": first_comment}


def package_for_instagram(title: str, description: str, niche: str = "breaking_news") -> Dict[str, Any]:
    """V14.2 Instagram Reels Packaging: conversational hook caption + niche hashtags + 3:4 safe cover offset."""
    clean_t = re.sub(r"\s*#shorts?\b", "", str(title or "Deep Dive"), flags=re.I).strip()
    tags_line = _NICHE_HASHTAGS.get(str(niche or "").lower(), "#ReelsIndia #ViralReels #Explained")
    body = str(description or "").strip()
    ig_caption = f"🔥 {clean_t}\n\n{body}\n\nSave this reel & share with someone who needs to see this!\n.\n.\n{tags_line}"[:2150]
    return {"caption": ig_caption, "thumb_offset": 1200}


def post_youtube_first_comment(access_token: str, video_id: str, comment_text: str) -> bool:
    """Post an automatic first engagement comment right after YouTube upload (graceful if scope unavailable)."""
    if not (access_token and video_id and comment_text):
        return False
    try:
        r = httpx.post(
            "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
            json={
                "snippet": {
                    "videoId": video_id,
                    "topLevelComment": {"snippet": {"textOriginal": comment_text[:400]}},
                }
            },
            timeout=12.0,
        )
        if r.status_code in (200, 201):
            print(f"[Publisher-YT] Auto first engagement comment posted on {video_id}!")
            return True
    except Exception:
        pass
    return False


def publish_to_youtube(
    *,
    video_path: Optional[Path],
    video_url: str,
    title: str,
    description: str,
    tags: Optional[List[str]],
    niche: str,
    privacy: str = "unlisted",
    category_id: str = "25",
    scheduled_for_ist: str = "",
) -> Dict[str, Any]:
    yt_pkg = package_for_youtube(title, description, niche)
    title = yt_pkg["title"]
    description = yt_pkg["description"]
    creds = check_platform_credentials(niche).get("youtube") or {}
    if not creds.get("configured"):
        missing = creds.get("missing") or ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"]
        return {
            "ok": False,
            "platform": "youtube",
            "status": "Token/Setup Needed",
            "missing": missing,
            "error": f"Token/Setup Needed: Missing {', '.join(missing)}",
        }

    cid = (os.getenv("YT_CLIENT_ID") or "").strip()
    csec = (os.getenv("YT_CLIENT_SECRET") or "").strip()
    yt_db = get_db_channel_credential("youtube", niche)
    rtok = (yt_db.get("refresh_token") if yt_db else "") or _pick_niche_env("YT_REFRESH_TOKEN", niche)

    video_bytes: Optional[bytes] = None
    if video_path and Path(video_path).is_file():
        video_bytes = Path(video_path).read_bytes()
    elif video_url and video_url.startswith("https://"):
        try:
            with httpx.Client(timeout=120.0, follow_redirects=True) as client:
                dr = client.get(video_url)
            if dr.status_code == 200 and len(dr.content) > 10000:
                video_bytes = dr.content
        except Exception as exc:
            return {"ok": False, "platform": "youtube", "status": "Failed", "error": f"Download from cloud storage failed: {exc}"}

    if not video_bytes:
        return {"ok": False, "platform": "youtube", "status": "Failed", "error": "No valid MP4 file or HTTPS URL available for upload"}

    clean_title = " ".join(str(title or "Shorts Video").split()).strip()[:92]
    if "#shorts" not in clean_title.lower():
        clean_title = f"{clean_title} #Shorts"[:100]
    eff_privacy = privacy if privacy in ("public", "unlisted", "private") else "unlisted"
    publish_at = _to_rfc3339_utc(scheduled_for_ist)
    status_body: Dict[str, Any] = {
        "privacyStatus": "private" if publish_at else eff_privacy,
        "selfDeclaredMadeForKids": False,
    }
    if publish_at:
        status_body["publishAt"] = publish_at

    try:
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
            if tok_r.status_code != 200:
                return {"ok": False, "platform": "youtube", "status": "Failed", "error": f"YouTube OAuth refresh HTTP {tok_r.status_code}: {tok_r.text[:160]}"}
            access_token = tok_r.json().get("access_token") or ""

            body = {
                "snippet": {
                    "title": clean_title,
                    "description": (description or clean_title)[:4500],
                    "tags": (tags or ["Shorts", "India", "Documentary"])[:12],
                    "categoryId": category_id or "25",
                    "defaultLanguage": "hi",
                },
                "status": status_body,
            }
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
            if init_r.status_code not in (200, 201):
                return {"ok": False, "platform": "youtube", "status": "Failed", "error": f"YouTube upload init HTTP {init_r.status_code}: {init_r.text[:160]}"}
            upload_url = init_r.headers["Location"]
            up_r = client.put(
                upload_url,
                headers={"Content-Type": "video/mp4", "Content-Length": str(len(video_bytes))},
                content=video_bytes,
            )
            if up_r.status_code not in (200, 201):
                return {"ok": False, "platform": "youtube", "status": "Failed", "error": f"YouTube media PUT HTTP {up_r.status_code}: {up_r.text[:160]}"}
            vid_id = str(up_r.json().get("id") or "")
            return {
                "ok": True,
                "platform": "youtube",
                "status": "Scheduled" if publish_at else "Published",
                "video_id": vid_id,
                "url": f"https://youtube.com/shorts/{vid_id}" if vid_id else "",
            }
    except Exception as exc:
        return {"ok": False, "platform": "youtube", "status": "Failed", "error": str(exc)[:220]}


def publish_to_instagram(
    *,
    video_url: str,
    caption: str,
    niche: str,
    share_to_feed: bool = True,
) -> Dict[str, Any]:
    _ig_lines = [ln.strip() for ln in str(caption or "").splitlines() if ln.strip()]
    _ig_title = _ig_lines[0] if _ig_lines else "Deep Dive"
    _ig_body = "\n".join(_ig_lines[1:]) if len(_ig_lines) > 1 else ""
    ig_pkg = package_for_instagram(_ig_title, _ig_body, niche)
    caption = ig_pkg["caption"]
    creds = check_platform_credentials(niche).get("instagram") or {}
    if not creds.get("configured"):
        missing = creds.get("missing") or ["IG_USER_ID", "IG_ACCESS_TOKEN"]
        return {
            "ok": False,
            "platform": "instagram",
            "status": "Token/Setup Needed",
            "missing": missing,
            "error": f"Token/Setup Needed: Missing {', '.join(missing)}",
        }
    if not video_url or not video_url.startswith("https://"):
        return {
            "ok": False,
            "platform": "instagram",
            "status": "Failed",
            "error": "Instagram Graph API requires a public HTTPS video_url (sync MP4 to Supabase shorts-vault first).",
        }

    ig_db = get_db_channel_credential("instagram", niche)
    ig_uid = (ig_db.get("account_id") if ig_db else "") or _pick_niche_env("IG_USER_ID", niche)
    ig_tok = (ig_db.get("access_token") if ig_db else "") or _pick_niche_env("IG_ACCESS_TOKEN", niche)

    try:
        with httpx.Client(timeout=30.0) as client:
            c_r = client.post(
                f"https://graph.facebook.com/v21.0/{ig_uid}/media",
                data={
                    "media_type": "REELS",
                    "video_url": video_url,
                    "caption": (caption or "Shorts Empire")[:2000],
                    "share_to_feed": "true" if share_to_feed else "false",
                    "access_token": ig_tok,
                },
            )
            if c_r.status_code != 200 or not c_r.json().get("id"):
                return {"ok": False, "platform": "instagram", "status": "Failed", "error": f"IG container HTTP {c_r.status_code}: {c_r.text[:180]}"}
            creation_id = str(c_r.json()["id"])

            deadline = time.monotonic() + 90.0
            while time.monotonic() < deadline:
                st_r = client.get(
                    f"https://graph.facebook.com/v21.0/{creation_id}",
                    params={"fields": "status_code,status", "access_token": ig_tok},
                )
                if st_r.status_code == 200:
                    sc = str(st_r.json().get("status_code") or "").upper()
                    if sc == "FINISHED":
                        break
                    if sc == "ERROR":
                        return {"ok": False, "platform": "instagram", "status": "Failed", "error": f"IG processing error: {st_r.text[:160]}"}
                time.sleep(3.5)

            p_r = client.post(
                f"https://graph.facebook.com/v21.0/{ig_uid}/media_publish",
                data={"creation_id": creation_id, "access_token": ig_tok},
            )
            if p_r.status_code != 200 or not p_r.json().get("id"):
                return {"ok": False, "platform": "instagram", "status": "Failed", "error": f"IG publish HTTP {p_r.status_code}: {p_r.text[:180]}"}
            media_id = str(p_r.json()["id"])
            perm = ""
            try:
                pr = client.get(
                    f"https://graph.facebook.com/v21.0/{media_id}",
                    params={"fields": "permalink", "access_token": ig_tok},
                )
                if pr.status_code == 200:
                    perm = str(pr.json().get("permalink") or "")
            except Exception:
                pass
            return {
                "ok": True,
                "platform": "instagram",
                "status": "Published",
                "media_id": media_id,
                "url": perm,
            }
    except Exception as exc:
        return {"ok": False, "platform": "instagram", "status": "Failed", "error": str(exc)[:220]}
