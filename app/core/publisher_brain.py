"""
Phase 5: Auto-Packaging SEO Generator, Best-Frame Thumbnail Extractor & YouTube Data API v3 Publisher.
Strict safety locks:
- Blocks YouTube upload whenever `POST_RENDER_AUDIT != 'PASS'`.
- Gracefully saves complete SEO publish packages as `READY_FOR_UPLOAD` when channel OAuth is absent.
"""
from __future__ import annotations

import json
import logging
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from app.config import DATA_DIR, READY_DIR, STAGING_DIR
from app.database import get_db, get_iso_now

log = logging.getLogger(__name__)

TOKENS_DIR = DATA_DIR / "tokens"


class PublishGateError(RuntimeError):
    """Raised or signaled when attempting upload with failed/missing post-render audit."""


def _clean_cid_suffix(channel_id: str) -> str:
    cid = re.sub(r"[^a-zA-Z0-9_-]+", "", str(channel_id or "channel_01").strip())
    if not cid:
        return "01"
    if cid.startswith("channel_"):
        return cid[len("channel_"):] or "01"
    return cid


def get_channel_token_path(channel_id: str) -> Path:
    """Returns canonical per-channel OAuth2 token path `data/tokens/channel_<id>.json`."""
    TOKENS_DIR.mkdir(parents=True, exist_ok=True)
    suffix = _clean_cid_suffix(channel_id)
    primary = TOKENS_DIR / f"channel_{suffix}.json"
    if primary.is_file():
        return primary
    alt = TOKENS_DIR / f"{re.sub(r'[^a-zA-Z0-9_-]+', '', str(channel_id or ''))}.json"
    if alt.is_file():
        return alt
    return primary


def extract_best_thumbnail(
    video_path: Path,
    out_jpg: Optional[Path] = None,
    max_window_sec: float = 3.0,
) -> Optional[Path]:
    """
    Extracts the sharpest, highest-contrast frame from the first `max_window_sec` (default 3.0s)
    of a finished 9:16 MP4 using OpenCV Laplacian variance + contrast scoring.
    """
    vp = Path(video_path) if video_path else None
    if not vp or not vp.is_file():
        return None

    dest = Path(out_jpg) if out_jpg else (READY_DIR / f"{vp.stem}_thumb.jpg")
    dest.parent.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(vp))
    best_frame = None
    best_score = -1.0
    try:
        if not cap.isOpened():
            return None
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
        if fps <= 1.0 or fps > 120.0:
            fps = 30.0
        max_frames = max(3, int(round(max_window_sec * fps)))
        step = max(1, max_frames // 15)

        frame_idx = 0
        while frame_idx < max_frames:
            ok, frame = cap.read()
            if not ok or frame is None or frame.size == 0:
                break
            if frame_idx % step == 0:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                mean_luma = float(np.mean(gray))
                std_luma = float(np.std(gray))
                if mean_luma >= 14.0 and std_luma >= 10.0:
                    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                    score = sharpness * (1.0 + min(std_luma, 80.0) / 40.0)
                    if score > best_score:
                        best_score = score
                        best_frame = frame.copy()
            frame_idx += 1
    finally:
        cap.release()

    if best_frame is None:
        return None
    if cv2.imwrite(str(dest), best_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 92]):
        return dest
    return None


def _clamp_title_60(raw_title: str) -> str:
    txt = " ".join(str(raw_title or "").split()).strip(" -:|")
    if len(txt) <= 60:
        return txt or "Hidden Truth Explained #Shorts"
    cut = txt[:59]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0].rstrip(" -:|,")
    if len(cut) > 57:
        cut = cut[:57].rstrip()
    return (cut + "?") if (cut and not cut.endswith(("?", "!", "."))) else (cut or txt[:60])


def _niche_hashtags(topic: str, niche: str, extra_hashtags: Optional[List[str]] = None) -> List[str]:
    tags: List[str] = ["#Shorts"]
    blob = f"{topic} {niche}".lower()
    if any(w in blob for w in ("india", "indian", "delhi", "mumbai")):
        tags.append("#India")
    if any(w in blob for w in ("tech", "ai", "chip", "semiconductor", "quantum", "science")):
        tags.extend(["#TechExplained", "#ScienceFacts"])
    elif any(w in blob for w in ("geopolit", "war", "border", "defense", "missile", "navy", "strait")):
        tags.extend(["#Geopolitics", "#WorldAffairs"])
    elif any(w in blob for w in ("finance", "economy", "market", "business", "billion")):
        tags.extend(["#BusinessCaseStudy", "#FinanceIndia"])
    elif any(w in blob for w in ("cricket", "sport", "match", "ipl")):
        tags.extend(["#CricketShorts", "#SportsAnalysis"])
    else:
        tags.extend(["#Documentary", "#Facts"])

    for h in (extra_hashtags or []):
        clean = str(h or "").strip()
        if clean and not clean.startswith("#"):
            clean = f"#{clean}"
        clean = re.sub(r"[^a-zA-Z0-9_#]", "", clean)
        if len(clean) >= 3 and clean.lower() not in {t.lower() for t in tags}:
            tags.append(clean)

    tags.append("#YouTubeShorts")
    deduped: List[str] = []
    seen = set()
    for t in tags:
        tl = t.lower()
        if tl not in seen:
            seen.add(tl)
            deduped.append(t)
    return deduped[:5] if len(deduped) >= 3 else (deduped + ["#Explainer", "#Trending"])[:4]


def build_seo_package(
    topic: str,
    niche: str = "",
    *,
    fact_vault: Optional[List[Dict[str, Any]]] = None,
    hook: str = "",
    script_text: str = "",
    extra_hashtags: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Generates high-CTR grounded SEO packaging from finished `fact_vault` + script:
    - `title`: <= 60 chars, curiosity-driven, zero fabricated claims
    - `description`: 2-3 crisp lines + 3-5 niche hashtags including `#Shorts`
    - `tags`: 8-12 focused discovery tags
    """
    clean_topic = " ".join(str(topic or "Breaking Investigation").split()).strip()
    facts = [f for f in (fact_vault or []) if isinstance(f, dict)]

    # Grounded curiosity title <= 60 chars
    key_year = next((str(f.get("year") or "").strip() for f in facts if str(f.get("year") or "").strip()), "")
    if len(clean_topic) <= 44 and key_year and key_year not in clean_topic:
        candidate_title = f"{clean_topic} ({key_year}): The Real Truth"
    elif len(clean_topic) <= 42:
        candidate_title = f"Why {clean_topic} Changes Everything"
    else:
        candidate_title = clean_topic
    title = _clamp_title_60(candidate_title)

    # 2-3 punchy grounded lines + 3-5 hashtags
    line1 = (hook or "").strip() or (
        str(facts[0].get("fact") or "").strip() if facts else f"{clean_topic} — verified deep breakdown."
    )
    line1 = " ".join(line1.split())[:140]
    line2 = (
        str(facts[1].get("fact") or "").strip()
        if len(facts) > 1
        else "Watch till the end for the documented evidence & timeline."
    )
    line2 = " ".join(line2.split())[:140]
    hashtags = _niche_hashtags(clean_topic, niche, extra_hashtags=extra_hashtags)
    description = f"{line1}\n{line2}\n\n{' '.join(hashtags)}"

    # Focused 8-12 tags
    stop = {"the", "and", "for", "with", "that", "this", "from", "into", "what", "why", "how", "are", "was"}
    words = [
        w.lower()
        for w in re.findall(r"[A-Za-z0-9]{3,}", f"{clean_topic} {niche}")
        if w.lower() not in stop
    ]
    raw_tags: List[str] = [clean_topic[:35].lower()]
    for f in facts[:4]:
        ent = str(f.get("entity") or "").strip().lower()
        if ent and len(ent) >= 3:
            raw_tags.append(ent[:32])
    raw_tags.extend(words)
    raw_tags.extend(["youtube shorts", "shorts", "documentary", "explained", "hindi facts", "deep dive", "trending", "analysis"])

    tags: List[str] = []
    seen_tags = set()
    for t in raw_tags:
        clean_t = re.sub(r"\s+", " ", str(t).strip())
        if len(clean_t) >= 3 and clean_t.lower() not in seen_tags:
            seen_tags.add(clean_t.lower())
            tags.append(clean_t)
        if len(tags) >= 12:
            break

    return {
        "title": title,
        "description": description,
        "tags": tags[:12],
        "hashtags": hashtags,
    }


def _resolve_task_audit_status(task_id: str) -> str:
    with get_db() as conn:
        qa = conn.execute(
            "SELECT verdict FROM quality_audits WHERE task_id = ? ORDER BY created_at DESC LIMIT 1",
            (task_id,),
        ).fetchone()
        if qa:
            v = str(qa["verdict"] or "").strip().upper()
            if v in ("APPROVE", "PASS", "PASSED"):
                return "PASS"
            if v in ("FAIL", "REJECT", "REJECTED", "HARD_STOP"):
                return "FAIL"
        pt = conn.execute("SELECT stage FROM pipeline_tasks WHERE task_id = ?", (task_id,)).fetchone()
        if pt and str(pt["stage"] or "").lower() in ("ready", "posted", "published", "completed", "approved"):
            return "PASS"
    return "UNKNOWN"


def package_video_for_publish(
    task_id: str,
    channel_id: Optional[str] = None,
    video_path: Optional[Path] = None,
    topic: Optional[str] = None,
    *,
    post_render_audit: Optional[str] = None,
    thumbnail_path: Optional[Path] = None,
    fact_vault: Optional[List[Dict[str, Any]]] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Auto-packages a finished video into `publish_packages` with SEO title (<= 60 chars),
    description, tags (8-12), and sharpest thumbnail extracted from the first 3 seconds.
    """
    now_iso = get_iso_now()
    with get_db() as conn:
        pt = conn.execute("SELECT * FROM pipeline_tasks WHERE task_id = ?", (task_id,)).fetchone()
        pt_dict = dict(pt) if pt else {}
        existing_pkg = conn.execute("SELECT * FROM publish_packages WHERE task_id = ?", (task_id,)).fetchone()
        ch_id = (channel_id or pt_dict.get("channel_id") or "channel_01").strip()
        ch_row = conn.execute("SELECT niche, default_hashtags FROM channels WHERE channel_id = ?", (ch_id,)).fetchone()
        niche = (ch_row["niche"] if ch_row else "") or ""
        def_hashtags = [h for h in str((ch_row["default_hashtags"] if ch_row else "") or "").split() if h.strip()]

    eff_topic = (topic or pt_dict.get("topic") or "Untitled Documentary").strip()
    eff_hook = str(pt_dict.get("hook") or "").strip()
    eff_script = str(pt_dict.get("script_text") or "").strip()

    # Locate workspace fact_vault.json if not explicitly supplied
    fv_list = list(fact_vault or [])
    if not fv_list:
        for cand_fv in (
            STAGING_DIR / task_id / "fact_vault.json",
            READY_DIR.parent / "workspace" / task_id / "fact_vault.json",
        ):
            if cand_fv.is_file():
                try:
                    fv_payload = json.loads(cand_fv.read_text(encoding="utf-8"))
                    fv_list = fv_payload.get("fact_vault") or []
                    break
                except Exception:
                    pass

    # Locate final video
    vp = Path(video_path) if video_path else (
        Path(pt_dict["video_path"]) if pt_dict.get("video_path") else (READY_DIR / f"{task_id}.mp4")
    )

    # Extract best thumbnail from first 3 seconds
    thumb_target = Path(thumbnail_path) if thumbnail_path else (READY_DIR / f"{task_id}_thumb.jpg")
    if vp.is_file() and (force_refresh or not thumb_target.is_file()):
        extracted = extract_best_thumbnail(vp, out_jpg=thumb_target, max_window_sec=3.0)
        if extracted and extracted.is_file():
            thumb_target = extracted

    # Merge any existing social_pack overrides unless force_refresh
    seo = build_seo_package(
        eff_topic,
        niche=niche,
        fact_vault=fv_list,
        hook=eff_hook,
        script_text=eff_script,
        extra_hashtags=def_hashtags,
    )
    audit_state = (post_render_audit or _resolve_task_audit_status(task_id)).strip().upper()
    if audit_state in ("APPROVE", "PASSED"):
        audit_state = "PASS"

    pkg_id = existing_pkg["package_id"] if existing_pkg else f"pkg_{uuid.uuid4().hex[:12]}"
    cur_status = existing_pkg["upload_status"] if existing_pkg else "READY_FOR_UPLOAD"
    if cur_status not in ("PUBLISHED", "SCHEDULED"):
        cur_status = "READY_FOR_UPLOAD" if audit_state == "PASS" else "BLOCKED_AUDIT_FAILED"

    title = seo["title"] if (force_refresh or not existing_pkg) else (existing_pkg["title"] or seo["title"])
    title = _clamp_title_60(title)
    desc = seo["description"] if (force_refresh or not existing_pkg) else (existing_pkg["description"] or seo["description"])
    if force_refresh or not existing_pkg:
        tags_list = seo["tags"]
    else:
        try:
            tags_list = json.loads(existing_pkg["tags_json"] or "[]") or seo["tags"]
        except Exception:
            tags_list = seo["tags"]

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO publish_packages (
                package_id, task_id, channel_id, title, description, tags_json,
                video_path, thumbnail_path, post_render_audit, upload_status,
                privacy_status, publish_at, youtube_video_id, youtube_url,
                error_message, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(task_id) DO UPDATE SET
                channel_id = excluded.channel_id,
                title = excluded.title,
                description = excluded.description,
                tags_json = excluded.tags_json,
                video_path = excluded.video_path,
                thumbnail_path = excluded.thumbnail_path,
                post_render_audit = excluded.post_render_audit,
                upload_status = excluded.upload_status,
                updated_at = excluded.updated_at
            """,
            (
                pkg_id,
                task_id,
                ch_id,
                title,
                desc,
                json.dumps(tags_list, ensure_ascii=False),
                str(vp) if vp else "",
                str(thumb_target) if thumb_target.is_file() else "",
                audit_state,
                cur_status,
                existing_pkg["privacy_status"] if existing_pkg else "private",
                existing_pkg["publish_at"] if existing_pkg else "",
                existing_pkg["youtube_video_id"] if existing_pkg else "",
                existing_pkg["youtube_url"] if existing_pkg else "",
                "",
                existing_pkg["created_at"] if existing_pkg else now_iso,
                now_iso,
            ),
        )
        row = conn.execute("SELECT * FROM publish_packages WHERE task_id = ?", (task_id,)).fetchone()
    return _format_package_row(row)


def _format_package_row(row: Any) -> Dict[str, Any]:
    d = dict(row)
    try:
        d["tags"] = json.loads(d.pop("tags_json", "[]") or "[]")
    except Exception:
        d["tags"] = []
    d["oauth_connected"] = YouTubePublisher.has_oauth_token(d.get("channel_id", ""))
    return d


class YouTubePublisher:
    """Per-channel OAuth2 token manager + guarded YouTube Data API v3 Shorts uploader."""

    SCOPES = [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.readonly",
        "https://www.googleapis.com/auth/yt-analytics.readonly",
    ]

    @classmethod
    def has_oauth_token(cls, channel_id: str) -> bool:
        tok = get_channel_token_path(channel_id)
        if tok.is_file() and tok.stat().st_size > 20:
            return True
        return False

    @classmethod
    def save_oauth_token(cls, channel_id: str, token_payload: Dict[str, Any]) -> Path:
        tok = TOKENS_DIR / f"channel_{_clean_cid_suffix(channel_id)}.json"
        tok.parent.mkdir(parents=True, exist_ok=True)
        tok.write_text(json.dumps(token_payload, indent=2), encoding="utf-8")
        return tok

    @classmethod
    def load_credentials(cls, channel_id: str):
        """Loads and automatically refreshes per-channel OAuth2 Credentials if expired."""
        tok_path = get_channel_token_path(channel_id)
        if not tok_path.is_file():
            return None

        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        info = json.loads(tok_path.read_text(encoding="utf-8"))
        creds = Credentials.from_authorized_user_info(info, scopes=cls.SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            tok_path.write_text(creds.to_json(), encoding="utf-8")
        return creds

    @classmethod
    def publish_or_queue(
        cls,
        task_id: str,
        channel_id: Optional[str] = None,
        *,
        post_render_audit: Optional[str] = None,
        privacy_status: str = "private",
        publish_at: Optional[str] = None,
        title: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Enforces strict upload gates:
        1. `POST_RENDER_AUDIT == 'PASS'` required — blocks upload cleanly otherwise (`BLOCKED_AUDIT_FAILED`).
        2. If per-channel OAuth token is absent, saves/returns `READY_FOR_UPLOAD` without crashing.
        3. When OAuth token is connected, executes real resumable YouTube Data API v3 upload.
        """
        now_iso = get_iso_now()
        with get_db() as conn:
            pkg_row = conn.execute("SELECT * FROM publish_packages WHERE task_id = ?", (task_id,)).fetchone()
            pt_row = conn.execute("SELECT * FROM pipeline_tasks WHERE task_id = ?", (task_id,)).fetchone()

        if not pkg_row:
            pkg = package_video_for_publish(
                task_id,
                channel_id=channel_id,
                post_render_audit=post_render_audit,
            )
        else:
            pkg = _format_package_row(pkg_row)

        eff_cid = channel_id or pkg["channel_id"]
        eff_audit = (post_render_audit or pkg.get("post_render_audit") or _resolve_task_audit_status(task_id)).strip().upper()
        if eff_audit in ("APPROVE", "PASSED"):
            eff_audit = "PASS"

        # 1. STRICT POST-RENDER AUDIT GATE
        if eff_audit != "PASS":
            err_msg = f"Upload blocked by safety gate: POST_RENDER_AUDIT='{eff_audit}' (must be 'PASS')"
            log.warning("[YouTubePublisher] %s (task_id=%s)", err_msg, task_id)
            with get_db() as conn:
                conn.execute(
                    """
                    UPDATE publish_packages
                    SET post_render_audit = ?, upload_status = 'BLOCKED_AUDIT_FAILED',
                        error_message = ?, updated_at = ?
                    WHERE task_id = ?
                    """,
                    (eff_audit, err_msg, now_iso, task_id),
                )
            return {
                "ok": False,
                "blocked": True,
                "status": "BLOCKED_AUDIT_FAILED",
                "error": err_msg,
                "task_id": task_id,
            }

        eff_title = _clamp_title_60(title if title is not None else pkg["title"])
        eff_desc = description if description is not None else pkg["description"]
        eff_tags = tags if tags is not None else (pkg.get("tags") or [])
        eff_privacy = (privacy_status or pkg.get("privacy_status") or "private").strip().lower()
        if eff_privacy not in ("public", "unlisted", "private"):
            eff_privacy = "private"
        eff_pub_at = (publish_at or "").strip()
        if eff_pub_at:
            eff_privacy = "private"

        vp = Path(pkg.get("video_path") or (pt_row["video_path"] if pt_row else "") or (READY_DIR / f"{task_id}.mp4"))
        if not vp.is_file():
            err_msg = f"Verified MP4 missing on disk: {vp}"
            with get_db() as conn:
                conn.execute(
                    "UPDATE publish_packages SET error_message = ?, updated_at = ? WHERE task_id = ?",
                    (err_msg, now_iso, task_id),
                )
            return {"ok": False, "status": "MISSING_MEDIA", "error": err_msg, "task_id": task_id}

        # 2. GRACEFUL CREDENTIAL-MISSING MODE -> READY_FOR_UPLOAD
        creds = cls.load_credentials(eff_cid)
        if creds is None:
            with get_db() as conn:
                conn.execute(
                    """
                    UPDATE publish_packages
                    SET title = ?, description = ?, tags_json = ?,
                        post_render_audit = 'PASS', upload_status = 'READY_FOR_UPLOAD',
                        privacy_status = ?, publish_at = ?, error_message = '', updated_at = ?
                    WHERE task_id = ?
                    """,
                    (eff_title, eff_desc, json.dumps(eff_tags), eff_privacy, eff_pub_at, now_iso, task_id),
                )
                saved = conn.execute("SELECT * FROM publish_packages WHERE task_id = ?", (task_id,)).fetchone()
            return {
                "ok": True,
                "status": "READY_FOR_UPLOAD",
                "dry_run": True,
                "message": f"Channel '{eff_cid}' OAuth token not connected yet; package saved as READY_FOR_UPLOAD.",
                "package": _format_package_row(saved),
            }

        # 3. LIVE YOUTUBE DATA API v3 RESUMABLE UPLOAD
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
        status_body: Dict[str, Any] = {
            "privacyStatus": eff_privacy,
            "selfDeclaredMadeForKids": False,
        }
        if eff_pub_at:
            status_body["publishAt"] = eff_pub_at

        snippet_body = {
            "title": eff_title,
            "description": eff_desc,
            "tags": eff_tags[:12],
            "categoryId": "22",
            "defaultLanguage": "hi",
        }
        media = MediaFileUpload(str(vp), chunksize=-1, resumable=True, mimetype="video/mp4")
        resp = youtube.videos().insert(
            part="snippet,status",
            body={"snippet": snippet_body, "status": status_body},
            media_body=media,
        ).execute()

        yt_vid_id = str(resp.get("id") or "")
        yt_url = f"https://youtube.com/shorts/{yt_vid_id}" if yt_vid_id else ""

        thumb_p = Path(pkg.get("thumbnail_path") or "")
        if yt_vid_id and thumb_p.is_file():
            try:
                youtube.thumbnails().set(
                    videoId=yt_vid_id,
                    media_body=MediaFileUpload(str(thumb_p), mimetype="image/jpeg"),
                ).execute()
            except Exception as thumb_exc:
                log.info("[YouTubePublisher] Optional custom thumbnail skipped for %s: %s", yt_vid_id, thumb_exc)

        final_upload_status = "SCHEDULED" if eff_pub_at else "PUBLISHED"
        with get_db() as conn:
            conn.execute(
                """
                UPDATE publish_packages
                SET title = ?, description = ?, tags_json = ?,
                    post_render_audit = 'PASS', upload_status = ?,
                    privacy_status = ?, publish_at = ?, youtube_video_id = ?, youtube_url = ?,
                    error_message = '', updated_at = ?
                WHERE task_id = ?
                """,
                (
                    eff_title,
                    eff_desc,
                    json.dumps(eff_tags),
                    final_upload_status,
                    eff_privacy,
                    eff_pub_at,
                    yt_vid_id,
                    yt_url,
                    now_iso,
                    task_id,
                ),
            )
            conn.execute(
                """
                UPDATE pipeline_tasks
                SET stage = ?, published_url = ?, published_time = ?, updated_at = ?
                WHERE task_id = ?
                """,
                ("scheduled" if eff_pub_at else "posted", yt_url, now_iso, now_iso, task_id),
            )
            updated_row = conn.execute("SELECT * FROM publish_packages WHERE task_id = ?", (task_id,)).fetchone()

        return {
            "ok": True,
            "status": final_upload_status,
            "youtube_video_id": yt_vid_id,
            "youtube_url": yt_url,
            "package": _format_package_row(updated_row),
        }
