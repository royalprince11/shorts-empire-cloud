"""
Shorts Empire V18.2 — Permanent Unlimited Telegram Media Vault Archive
HARD LOCKED to Shorts Empire Media Vault (_state/tg_vault_config.json).
NEVER falls back to TELEGRAM_CHAT_ID (Shorts Empire Studio).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

IST = timezone(timedelta(hours=5, minutes=30))
ARCHIVE_PATH = "_state/master_video_archive.json"
VAULT_CFG_PATH = "_state/tg_vault_config.json"


def _sb_cfg() -> Tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    return url, key


def resolve_media_vault_target() -> Tuple[str, str, str]:
    """
    Resolve (bot_token, media_vault_channel_id, vault_title) with HARD SAFETY LOCK.
    Raises RuntimeError if it cannot confirm a dedicated Media Vault channel distinct from Studio chat.
    """
    tok = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    studio_cid = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not tok:
        raise RuntimeError("TELEGRAM_BOT_TOKEN missing")

    vault_cid = (os.getenv("TELEGRAM_VAULT_CHANNEL_ID") or "").strip()
    vault_title = "Shorts Empire Media Vault"

    sb_url, sb_key = _sb_cfg()
    if not vault_cid and sb_url and sb_key:
        try:
            r = httpx.get(
                f"{sb_url}/storage/v1/object/shorts-vault/{VAULT_CFG_PATH}?t={int(time.time())}",
                headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
                timeout=8.0,
            )
            if r.status_code == 200:
                cfg = r.json()
                if isinstance(cfg, dict):
                    vault_cid = str(cfg.get("vault_channel_id") or cfg.get("channel_id") or cfg.get("chat_id") or "").strip()
                    vault_title = str(cfg.get("title") or cfg.get("channel_title") or vault_title).strip()
        except Exception:
            pass

    if not vault_cid:
        try:
            from brain.telegram_vault import get_vault_channel_id
            vault_cid = str(get_vault_channel_id() or "").strip()
        except Exception:
            pass

    if not vault_cid:
        raise RuntimeError("HARD LOCK ABORT: Media Vault channel ID not found in _state/tg_vault_config.json!")
    if studio_cid and vault_cid == studio_cid:
        raise RuntimeError(
            f"HARD LOCK ABORT: Resolved Vault ID ({vault_cid}) equals TELEGRAM_CHAT_ID (Shorts Empire Studio)! Refusing to spam Studio."
        )

    # Confirm actual Telegram channel metadata via getChat
    try:
        cr = httpx.post(f"https://api.telegram.org/bot{tok}/getChat", json={"chat_id": vault_cid}, timeout=8.0)
        if cr.status_code == 200 and cr.json().get("ok"):
            chat_obj = cr.json().get("result") or {}
            ctype = str(chat_obj.get("type") or "")
            vault_title = str(chat_obj.get("title") or vault_title)
            if ctype == "private":
                raise RuntimeError(f"HARD LOCK ABORT: Target {vault_cid} is a private DM chat, not Media Vault channel!")
    except RuntimeError:
        raise
    except Exception:
        pass

    return tok, vault_cid, vault_title


def load_master_archive() -> List[Dict[str, Any]]:
    sb_url, sb_key = _sb_cfg()
    if not (sb_url and sb_key):
        return []
    try:
        r = httpx.get(
            f"{sb_url}/storage/v1/object/shorts-vault/{ARCHIVE_PATH}?t={int(time.time())}",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
            timeout=10.0,
        )
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, dict) and isinstance(data.get("videos"), list):
                return data["videos"]
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def save_master_archive(videos: List[Dict[str, Any]]) -> bool:
    sb_url, sb_key = _sb_cfg()
    if not (sb_url and sb_key):
        return False
    seen = set()
    clean: List[Dict[str, Any]] = []
    for v in videos:
        key = str(v.get("filename") or v.get("video_url") or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        clean.append(v)
    clean.sort(key=lambda x: str(x.get("created_at") or x.get("filename") or ""), reverse=True)
    payload = {
        "version": "v18.2",
        "updated_ist": datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST"),
        "total_count": len(clean),
        "telegram_backed_up_count": sum(1 for x in clean if x.get("tg_file_id")),
        "videos": clean,
    }
    try:
        r = httpx.post(
            f"{sb_url}/storage/v1/object/shorts-vault/{ARCHIVE_PATH}",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json", "x-upsert": "true"},
            content=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            timeout=12.0,
        )
        return r.status_code in (200, 201)
    except Exception:
        return False


def _upload_mp4_to_media_vault(mp4_path: Path, topic: str, niche: str) -> Dict[str, Any]:
    if not mp4_path.is_file():
        return {}
    tok, vault_cid, vault_title = resolve_media_vault_target()
    cap = f"🎞️ VAULT ARCHIVE [{niche}]\n📌 {topic[:160]}\n📁 {mp4_path.name}"
    with httpx.Client(timeout=120.0) as client:
        with mp4_path.open("rb") as fh:
            r = client.post(
                f"https://api.telegram.org/bot{tok}/sendVideo",
                data={"chat_id": vault_cid, "caption": cap[:950], "supports_streaming": "true"},
                files={"video": (mp4_path.name, fh, "video/mp4")},
            )
    if r.status_code == 200 and r.json().get("ok"):
        res = r.json().get("result") or {}
        vid_obj = res.get("video") or res.get("document") or {}
        fid = str(vid_obj.get("file_id") or "")
        if fid:
            return {
                "tg_file_id": fid,
                "tg_message_id": int(res.get("message_id") or 0),
                "tg_channel_id": vault_cid,
                "tg_channel_title": vault_title,
            }
    print(f"[VideoArchive VAULT WARN] HTTP {r.status_code}: {r.text[:160]}")
    return {}


def archive_rendered_video(
    *,
    local_mp4: Optional[Path],
    topic: str,
    niche: str,
    video_url: str = "",
    qa_score: int = 0,
    draft_id: int = 0,
) -> Dict[str, Any]:
    """Automatically saves every newly rendered MP4 into Shorts Empire Media Vault + Master Archive."""
    fname = local_mp4.name if (local_mp4 and local_mp4.is_file()) else Path(video_url).name
    tg_meta: Dict[str, Any] = {}
    if local_mp4 and local_mp4.is_file():
        try:
            tg_meta = _upload_mp4_to_media_vault(local_mp4, topic, niche)
        except Exception as exc:
            print(f"[VideoArchive VAULT LOCK] {exc}")
    entry = {
        "id": f"arc_{fname}",
        "filename": fname,
        "topic": str(topic or fname)[:180],
        "niche": str(niche or "general"),
        "video_url": str(video_url or ""),
        "qa_score": int(qa_score or 0),
        "draft_id": int(draft_id or 0),
        "status": "tg_archived" if tg_meta.get("tg_file_id") else "ready",
        "created_at": datetime.now(IST).isoformat(timespec="seconds"),
        **tg_meta,
    }
    cur = load_master_archive()
    cur = [x for x in cur if x.get("filename") != fname]
    cur.insert(0, entry)
    save_master_archive(cur)
    print(f"[VideoArchive V18.2 OK] '{fname}' -> {tg_meta.get('tg_channel_title', 'IndexOnly')} | Total={len(cur)}")
    return entry


def _parse_filename_meta(name: str) -> Tuple[str, str]:
    m = re.match(r"(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})_(?:r\d+_)?(.+)\.mp4$", name)
    if m:
        iso = f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{m.group(4)}:{m.group(5)}:{m.group(6)}+05:30"
        title = m.group(7).replace("-", " ").replace("_", " ").strip().title()
        return title, iso
    return name.replace(".mp4", "").replace("-", " ").replace("_", " ").title(), ""


def sync_all_supabase_videos(backup_to_telegram: bool = False, max_tg_uploads: int = 5) -> Dict[str, Any]:
    """Recovers ALL MP4s from Supabase shorts-vault/videos/ and backs them up ONLY into Shorts Empire Media Vault."""
    sb_url, sb_key = _sb_cfg()
    if not (sb_url and sb_key):
        return {"ok": False, "error": "Supabase env missing"}

    vault_title = ""
    if backup_to_telegram:
        _, vault_cid, vault_title = resolve_media_vault_target()
        print(f"[MediaVault LOCK VERIFIED] Target='{vault_title}' ({vault_cid}) — Studio chat protected!")

    hdrs = {"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json"}
    r = httpx.post(
        f"{sb_url}/storage/v1/object/list/shorts-vault",
        headers=hdrs,
        json={"prefix": "videos", "limit": 1000, "sortBy": {"column": "created_at", "order": "desc"}},
        timeout=15.0,
    )
    items = r.json() if r.status_code == 200 and isinstance(r.json(), list) else []
    existing = {str(x.get("filename") or ""): x for x in load_master_archive()}

    # First ensure all bucket items are registered in existing
    for it in items:
        nm = str(it.get("name") or "")
        if not nm.endswith(".mp4"):
            continue
        pub_url = f"{sb_url}/storage/v1/object/public/shorts-vault/videos/{nm}"
        title, parsed_iso = _parse_filename_meta(nm)
        cur_ent = existing.get(nm) or {
            "id": f"sb_{nm}",
            "filename": nm,
            "topic": title,
            "niche": "archive",
            "video_url": pub_url,
            "status": "ready",
            "created_at": str(it.get("created_at") or parsed_iso or ""),
            "size_mb": round(float(((it.get("metadata") or {}).get("size") or 0)) / 1048576.0, 2),
        }
        if not cur_ent.get("video_url"):
            cur_ent["video_url"] = pub_url
        existing[nm] = cur_ent

    tg_uploaded = 0
    if backup_to_telegram and max_tg_uploads > 0:
        ordered = sorted(existing.values(), key=lambda x: str(x.get("created_at") or x.get("filename") or ""), reverse=True)
        for cur_ent in ordered:
            if tg_uploaded >= max_tg_uploads:
                break
            if cur_ent.get("tg_file_id"):
                continue
            nm = str(cur_ent.get("filename") or "")
            pub_url = str(cur_ent.get("video_url") or "")
            if not (nm and pub_url):
                continue
            try:
                vr = httpx.get(pub_url, timeout=60.0, follow_redirects=True)
                if vr.status_code == 200 and len(vr.content) > 50000:
                    with tempfile.TemporaryDirectory() as td:
                        tmp_f = Path(td) / nm
                        tmp_f.write_bytes(vr.content)
                        tg_m = _upload_mp4_to_media_vault(tmp_f, cur_ent["topic"], cur_ent.get("niche") or "archive")
                        if tg_m.get("tg_file_id"):
                            cur_ent.update(tg_m)
                            cur_ent["status"] = "tg_archived"
                            existing[nm] = cur_ent
                            tg_uploaded += 1
                            # Save incrementally after EACH upload so zero duplicates ever occur!
                            save_master_archive(list(existing.values()))
                            print(f"  [MediaVault {tg_uploaded}/{max_tg_uploads}] Stored '{nm}' -> {vault_title}!")
                            time.sleep(1.5)
            except Exception as exc:
                print(f"  [MediaVault WARN] {nm}: {exc}")

    all_vids = list(existing.values())
    ok = save_master_archive(all_vids)
    tg_total = sum(1 for x in all_vids if x.get("tg_file_id"))
    print(f"[VideoArchive V18.2 SYNC] Total={len(all_vids)} MP4s | MediaVaultPermanent={tg_total} (+{tg_uploaded} new) | Saved={ok}")
    return {"ok": ok, "total": len(all_vids), "tg_total": tg_total, "tg_uploaded_now": tg_uploaded, "vault_title": vault_title}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Shorts Empire V18.2 Media Vault Permanent Archive")
    ap.add_argument("--sync", action="store_true", help="Index all Supabase MP4s")
    ap.add_argument("--backup-tg", action="store_true", help="Backup unarchived MP4s ONLY into Shorts Empire Media Vault")
    ap.add_argument("--max-uploads", type=int, default=5, help="Max uploads per batch")
    args = ap.parse_args()
    sync_all_supabase_videos(backup_to_telegram=args.backup_tg, max_tg_uploads=args.max_uploads)


if __name__ == "__main__":
    main()
