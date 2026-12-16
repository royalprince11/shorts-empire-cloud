"""
V13.0 Per-Niche Telegram Unlimited Media Vault.
Stores harvested YouTube creator clips (3-6s HD MP4), verified news photos, charts,
and visual references inside Prince's private Telegram Vault Channel (unlimited free storage),
while keeping a fast, isolated per-niche metadata index in Supabase (_vault_index/{niche}.json).
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx

IST = timezone(timedelta(hours=5, minutes=30))
VAULT_CFG_PATH = "_state/tg_vault_config.json"
VALID_NICHES = (
    "breaking_news",
    "cricket_sports",
    "finance_business",
    "tech_ai",
    "india_geopolitics",
    "science_mystery",
    "history_untold",
)


def _sb_cfg() -> Tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    return url, key


def _tg_token() -> str:
    return (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()


def _sb_get_json(obj_path: str) -> Any:
    url, key = _sb_cfg()
    if not url or not key:
        return None
    try:
        r = httpx.get(
            f"{url}/storage/v1/object/shorts-vault/{obj_path}?t={int(datetime.now().timestamp())}",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=10.0,
        )
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return None


def _sb_put_json(obj_path: str, payload: Any) -> bool:
    url, key = _sb_cfg()
    if not url or not key:
        return False
    try:
        r = httpx.post(
            f"{url}/storage/v1/object/shorts-vault/{obj_path}",
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "x-upsert": "true",
            },
            content=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            timeout=12.0,
        )
        return r.status_code in (200, 201)
    except Exception:
        return False


def get_vault_channel_id() -> str:
    """Resolve Telegram Vault Channel ID from env OR Supabase auto-bound _state/tg_vault_config.json."""
    env_cid = (os.getenv("TELEGRAM_VAULT_CHANNEL_ID") or "").strip()
    if env_cid:
        return env_cid
    cfg = _sb_get_json(VAULT_CFG_PATH)
    if isinstance(cfg, dict):
        cid = str(cfg.get("vault_channel_id") or "").strip()
        if cid:
            return cid
    return ""


def _niche_index_path(niche: str) -> str:
    clean = re.sub(r"[^a-z0-9_]", "", str(niche or "breaking_news").lower()) or "breaking_news"
    return f"_vault_index/{clean}.json"


def load_niche_vault_index(niche: str) -> List[Dict[str, Any]]:
    data = _sb_get_json(_niche_index_path(niche))
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        return [x for x in data["items"] if isinstance(x, dict) and x.get("file_id")]
    return []


def save_niche_vault_index(niche: str, items: List[Dict[str, Any]]) -> bool:
    # Keep newest 350 rich items per niche (unlimited Telegram files, crisp fast JSON lookup!)
    return _sb_put_json(
        _niche_index_path(niche),
        {
            "niche": niche,
            "count": len(items[-350:]),
            "updated_at": datetime.now(IST).isoformat(timespec="seconds"),
            "items": items[-350:],
        },
    )


def upload_asset_to_vault(
    file_path: Path,
    niche: str,
    media_type: str,
    topic: str,
    tags: List[str],
    source_creator: str = "",
    verified_facts: str = "",
    quality_score: int = 80,
) -> Optional[Dict[str, Any]]:
    """
    Upload a harvested HD clip (<=18MB) or verified photo to Telegram Unlimited Vault Channel
    and record its file_id + searchable metadata inside the niche's isolated Vault Index.
    """
    tok = _tg_token()
    vcid = get_vault_channel_id()
    if not tok or not vcid or not file_path.is_file():
        return None
    fsize = file_path.stat().st_size
    if fsize < 4000 or fsize > 18 * 1024 * 1024:
        return None

    mtype = "video" if media_type == "video" else "photo"
    clean_tags = [re.sub(r"[^a-zA-Z0-9_]", "", t).lower() for t in (tags or []) if len(str(t).strip()) >= 2][:10]
    cap_lines = [
        f"#{niche} #{mtype} | {topic[:90]}",
        f"Source: {source_creator[:48] or 'Web/YT'} | QA: {quality_score}/100",
        f"Tags: {' '.join('#' + t for t in clean_tags[:6])}",
    ]
    if verified_facts:
        cap_lines.append(f"Facts: {verified_facts[:220]}")
    caption = "\n".join(cap_lines)[:950]

    method = "sendVideo" if mtype == "video" else "sendPhoto"
    field = "video" if mtype == "video" else "photo"
    mime = "video/mp4" if mtype == "video" else "image/jpeg"

    try:
        with httpx.Client(timeout=35.0) as client:
            with file_path.open("rb") as fh:
                r = client.post(
                    f"https://api.telegram.org/bot{tok}/{method}",
                    data={"chat_id": vcid, "caption": caption},
                    files={field: (file_path.name, fh, mime)},
                )
        if r.status_code != 200:
            return None
        res = r.json().get("result") or {}
        file_id = ""
        if mtype == "video":
            file_id = str((res.get("video") or res.get("document") or {}).get("file_id") or "")
        else:
            photos = res.get("photo") or []
            if photos:
                file_id = str(photos[-1].get("file_id") or "")
        if not file_id:
            return None

        entry = {
            "file_id": file_id,
            "message_id": int(res.get("message_id") or 0),
            "niche": niche,
            "media_type": mtype,
            "topic": topic[:120],
            "tags": clean_tags,
            "source": source_creator[:50] or "VAULT",
            "facts": verified_facts[:260],
            "quality_score": int(quality_score),
            "added_at": datetime.now(IST).isoformat(timespec="seconds"),
        }
        existing = load_niche_vault_index(niche)
        # Avoid exact duplicate file_id or identical topic+source+media_type
        existing = [
            x for x in existing
            if x.get("file_id") != file_id
            and not (x.get("topic") == entry["topic"] and x.get("source") == entry["source"] and x.get("media_type") == mtype)
        ]
        existing.append(entry)
        save_niche_vault_index(niche, existing)
        return entry
    except Exception as exc:
        print(f"[TelegramVault WARN] upload failed: {exc}")
        return None


def download_vault_file(file_id: str, out_path: Path) -> bool:
    """Download a stored HD clip or photo from Telegram Unlimited Vault by file_id."""
    tok = _tg_token()
    if not tok or not file_id:
        return False
    try:
        with httpx.Client(timeout=25.0, follow_redirects=True) as client:
            meta = client.post(f"https://api.telegram.org/bot{tok}/getFile", json={"file_id": file_id}).json()
            fp = (meta.get("result") or {}).get("file_path")
            if not fp:
                return False
            r = client.get(f"https://api.telegram.org/file/bot{tok}/{fp}")
            if r.status_code != 200 or len(r.content) < 4000:
                return False
            out_path.write_bytes(r.content)
            return True
    except Exception:
        return False


def _token_set(text: str) -> Set[str]:
    stop = {"the", "and", "for", "with", "from", "that", "this", "into", "over", "about", "what", "when", "why", "how", "india", "indian", "news", "video", "short"}
    return {t for t in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()) if t not in stop}


def search_niche_vault(
    niche: str,
    queries: List[str],
    topic: str = "",
    prefer_video: bool = True,
    used_file_ids: Optional[Set[str]] = None,
    limit: int = 5,
    entity_hint: str = "",
) -> List[Dict[str, Any]]:
    """
    V17.0 Entity-Locked Vault Matcher:
    NEVER cross-contaminates subjects inside the same niche (e.g., Rohit/Bumrah on Vinod Kambli,
    or CFP Football on PM Modi). Requires strong topic/entity token match!
    """
    items = load_niche_vault_index(niche)
    if not items:
        return []
    used = used_file_ids or set()
    generic_niche_words = {
        "india", "indian", "cricket", "match", "player", "team", "sport", "sports",
        "news", "breaking", "latest", "update", "today", "video", "photo", "story",
        "market", "stock", "finance", "business", "tech", "science", "history", "world",
        "government", "economy", "missile", "defence", "military", "space", "global",
    }
    q_toks = _token_set(" ".join(queries or [])) - generic_niche_words
    t_toks = _token_set(topic) - generic_niche_words
    ent_toks = _token_set(entity_hint) - generic_niche_words
    target_toks = q_toks | t_toks | ent_toks
    if not target_toks:
        return []

    scored: List[Tuple[float, Dict[str, Any]]] = []
    for it in items:
        fid = str(it.get("file_id") or "")
        if not fid or fid in used:
            continue
        it_text = f"{it.get('topic', '')} {' '.join(it.get('tags') or [])} {it.get('facts', '')}"
        it_toks = _token_set(it_text) - generic_niche_words
        if not it_toks:
            continue

        # STRICT ENTITY LOCK: if a specific person/brand entity is requested, it MUST appear in the vault asset!
        if ent_toks and not (ent_toks & it_toks):
            continue

        overlap = target_toks & it_toks
        topic_overlap = t_toks & it_toks
        # Require at least 2 specific shared tokens (or 1 exact entity token) so random niche photos NEVER leak!
        if len(overlap) < 2 and not (ent_toks and (ent_toks & it_toks)):
            continue
        if t_toks and len(topic_overlap) == 0 and not (ent_toks & it_toks):
            continue

        score = float(len(overlap) * 3.0 + len(topic_overlap) * 4.0)
        if prefer_video and it.get("media_type") == "video":
            score += 2.5
        score += float(it.get("quality_score") or 70) / 100.0
        scored.append((score, it))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [it for _, it in scored[:limit]]
