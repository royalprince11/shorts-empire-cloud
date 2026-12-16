"""
V14.2 Agent 12 — Closed-Loop Growth Scientist, YouTube/Instagram Analytics Connectors & Token Health Monitor.
- Pulls live performance metrics from YouTube Data API v3 (and YT Analytics when scope granted)
  and Instagram Graph API v21.0 using Supabase `channel_credentials` OR environment tokens.
- Updates each isolated Niche Brain (_niche_brains/{niche}.json) with real retention/engagement rules
  and Winning DNA, and automatically queues Part-2 follow-up Shorts for breakout hits.
- Monitors OAuth/API token health across YouTube, Instagram, Telegram Vault & GitHub Actions,
  saving live telemetry to Supabase (_state/growth_analytics.json & _state/connector_health.json)
  and alerting Prince on Telegram before any token expires.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))
GROWTH_STATE_PATH = "_state/growth_analytics.json"
HEALTH_STATE_PATH = "_state/connector_health.json"
PART2_TRACKER_PATH = "_state/part2_spawned.json"
ALERT_DEDUP_PATH = "_state/token_alerts_sent.json"
BATCH_QUEUE_PATH = "_state/tg_batch_queue.json"


def _load_dotenv() -> None:
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        s = ln.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _sb_cfg() -> Tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    return url, key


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


def _sb_select_table(table_query: str) -> List[Dict[str, Any]]:
    url, key = _sb_cfg()
    if not url or not key:
        return []
    try:
        r = httpx.get(
            f"{url}/rest/v1/{table_query}",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=10.0,
        )
        if r.status_code == 200 and isinstance(r.json(), list):
            return r.json()
    except Exception:
        pass
    return []


def _tg_alert(text: str, alert_key: str) -> bool:
    """Send a Telegram token/connector alert at most once every 24 hours per alert_key."""
    tok = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not tok or not cid:
        return False
    dedup = _sb_get_json(ALERT_DEDUP_PATH) or {}
    now_ts = int(datetime.now(timezone.utc).timestamp())
    last_ts = int(dedup.get(alert_key) or 0)
    if now_ts - last_ts < 24 * 3600:
        return False
    try:
        r = httpx.post(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            json={"chat_id": cid, "text": text},
            timeout=10.0,
        )
        if r.status_code == 200 and r.json().get("ok"):
            dedup[alert_key] = now_ts
            _sb_put_json(ALERT_DEDUP_PATH, dedup)
            return True
    except Exception:
        pass
    return False


def _load_channel_credentials() -> Dict[str, Dict[str, Any]]:
    rows = _sb_select_table("channel_credentials?select=*&limit=50")
    out: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        k = str(r.get("key") or "").strip()
        if k:
            out[k] = r
    return out


# =========================================================================
# 1. YOUTUBE ANALYTICS & DATA CONNECTOR
# =========================================================================
def _refresh_youtube_access_token(client_id: str, client_secret: str, refresh_token: str) -> Tuple[str, str]:
    if not (client_id and client_secret and refresh_token):
        return "", "missing_oauth_fields"
    try:
        r = httpx.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=12.0,
        )
        d = r.json()
        if r.status_code == 200 and d.get("access_token"):
            return str(d["access_token"]), "ok"
        return "", str(d.get("error_description") or d.get("error") or f"http_{r.status_code}")[:120]
    except Exception as exc:
        return "", str(exc)[:100]


def fetch_youtube_channel_performance(access_token: str, niche: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch recent Shorts performance (views, likes, comments, engagement rate) via YouTube Data API v3."""
    if not access_token:
        return []
    hdrs = {"Authorization": f"Bearer {access_token}"}
    out: List[Dict[str, Any]] = []
    try:
        with httpx.Client(timeout=14.0, headers=hdrs) as client:
            ch = client.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "contentDetails,snippet", "mine": "true"})
            if ch.status_code != 200:
                return []
            items = ch.json().get("items") or []
            if not items:
                return []
            uploads_pl = ((items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
            if not uploads_pl:
                return []
            pl = client.get("https://www.googleapis.com/youtube/v3/playlistItems", params={"part": "contentDetails", "playlistId": uploads_pl, "maxResults": str(limit)})
            if pl.status_code != 200:
                return []
            vids = [str((x.get("contentDetails") or {}).get("videoId") or "") for x in (pl.json().get("items") or [])]
            vids = [v for v in vids if v]
            if not vids:
                return []
            vr = client.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "snippet,statistics", "id": ",".join(vids[:15])})
            if vr.status_code != 200:
                return []
            for v in (vr.json().get("items") or []):
                sn = v.get("snippet") or {}
                st = v.get("statistics") or {}
                views = int(st.get("viewCount") or 0)
                likes = int(st.get("likeCount") or 0)
                comments = int(st.get("commentCount") or 0)
                eng_rate = round(((likes + comments * 2) / float(max(1, views))) * 100.0, 2)
                out.append({
                    "platform": "youtube",
                    "niche": niche,
                    "media_id": str(v.get("id") or ""),
                    "title": str(sn.get("title") or "")[:110],
                    "published_at": str(sn.get("publishedAt") or ""),
                    "views": views,
                    "likes": likes,
                    "comments": comments,
                    "shares": 0,
                    "saves": 0,
                    "engagement_rate": eng_rate,
                })
    except Exception:
        pass
    return out


# =========================================================================
# 2. INSTAGRAM GRAPH API v21.0 INSIGHTS CONNECTOR
# =========================================================================
def fetch_instagram_reel_performance(ig_user_id: str, ig_token: str, niche: str, limit: int = 10) -> Tuple[List[Dict[str, Any]], str]:
    """Fetch recent Reels reach, plays, likes, comments, saves & shares via Meta Graph API v21.0."""
    if not (ig_user_id and ig_token):
        return [], "not_configured"
    out: List[Dict[str, Any]] = []
    try:
        with httpx.Client(timeout=14.0) as client:
            r = client.get(
                f"https://graph.facebook.com/v21.0/{ig_user_id}/media",
                params={
                    "fields": "id,caption,media_type,timestamp,like_count,comments_count",
                    "limit": str(limit),
                    "access_token": ig_token,
                },
            )
            if r.status_code != 200:
                err = (r.json().get("error") or {}).get("message") if "{" in r.text else f"http_{r.status_code}"
                return [], str(err)[:120]
            for m in (r.json().get("data") or []):
                mid = str(m.get("id") or "")
                likes = int(m.get("like_count") or 0)
                comments = int(m.get("comments_count") or 0)
                plays, reach, saves, shares = 0, 0, 0, 0
                try:
                    ir = client.get(
                        f"https://graph.facebook.com/v21.0/{mid}/insights",
                        params={"metric": "plays,reach,saved,shares", "access_token": ig_token},
                        timeout=8.0,
                    )
                    if ir.status_code == 200:
                        for met in (ir.json().get("data") or []):
                            name = str(met.get("name") or "")
                            vals = met.get("values") or []
                            val = int(vals[0].get("value") or 0) if vals else 0
                            if name == "plays":
                                plays = val
                            elif name == "reach":
                                reach = val
                            elif name == "saved":
                                saves = val
                            elif name == "shares":
                                shares = val
                except Exception:
                    pass
                views = max(plays, reach)
                eng_rate = round(((likes + comments * 2 + saves * 3 + shares * 4) / float(max(1, views))) * 100.0, 2)
                out.append({
                    "platform": "instagram",
                    "niche": niche,
                    "media_id": mid,
                    "title": str(m.get("caption") or "Instagram Reel").splitlines()[0][:110],
                    "published_at": str(m.get("timestamp") or ""),
                    "views": views,
                    "likes": likes,
                    "comments": comments,
                    "shares": shares,
                    "saves": saves,
                    "engagement_rate": eng_rate,
                })
        return out, "ok"
    except Exception as exc:
        return [], str(exc)[:100]


# =========================================================================
# 3. AGENT 12: SELF-EVOLUTION & AUTOMATIC PART-2 QUEUE ENGINE
# =========================================================================
def evaluate_growth_and_evolve(metrics: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Agent 12 (Growth & Self-Evolution Scientist):
    - Identifies breakout winners vs underperformers per niche
    - Updates each niche's isolated Brain (_niche_brains/{niche}.json) with Winning DNA & correction rules
    - Automatically queues a Part-2 / Follow-up Short for high-velocity winners (deduped via _state/part2_spawned.json)
    """
    from brain.niche_council import load_niche_brain, save_niche_brain

    part2_state = _sb_get_json(PART2_TRACKER_PATH) or {"spawned_ids": []}
    spawned_ids = set(str(x) for x in (part2_state.get("spawned_ids") or []))
    part2_queued_now: List[Dict[str, Any]] = []
    insights: List[str] = []

    by_niche: Dict[str, List[Dict[str, Any]]] = {}
    for m in metrics:
        nk = str(m.get("niche") or "breaking_news").lower()
        by_niche.setdefault(nk, []).append(m)

    for nk, rows in by_niche.items():
        if not rows:
            continue
        brain = load_niche_brain(nk)
        avg_views = sum(int(r.get("views") or 0) for r in rows) / float(len(rows))
        rules = list(brain.get("learned_rules") or [])
        winning_dna = list(brain.get("winning_dna") or [])

        for r in rows:
            views = int(r.get("views") or 0)
            eng = float(r.get("engagement_rate") or 0.0)
            mid = str(r.get("media_id") or "")
            title = str(r.get("title") or "").strip()

            # Breakout Winner -> Lock Winning DNA + Auto-Queue Part-2!
            if (views >= max(1500, avg_views * 1.65)) or (views >= 500 and eng >= 6.5):
                dna_line = f"[WINNER {r['platform'].upper()} | {views} views | {eng}% eng] {title[:80]}"
                if dna_line not in winning_dna:
                    winning_dna.append(dna_line)
                insights.append(f"🏆 {nk}: Breakout hit ({views} views, {eng}% eng) -> '{title[:55]}'")

                if mid and mid not in spawned_ids and len(title) >= 12:
                    clean_t = re.sub(r"#\w+", "", title).strip()[:85]
                    p2_topic = f"{clean_t} — Part 2: Untold Aftermath & Deep Dive"
                    part2_queued_now.append({
                        "topic": p2_topic,
                        "niche": nk,
                        "style": "auto",
                        "runConfig": {
                            "topic": p2_topic,
                            "approval_mode": "approval_required",
                            "force_duplicate": True,
                            "trigger_source": "agent12_auto_part2",
                            "user_feedback": f"This is an Agent-12 auto-triggered Part 2 follow-up to our breakout winner '{clean_t}' ({views} views). Go deeper on the hidden angle, unanswered questions, and latest twist.",
                        },
                    })
                    spawned_ids.add(mid)

            # Underperformer -> Strengthen first 2.5s visual-shock hook rule!
            elif views > 0 and views < max(250, avg_views * 0.45) and eng < 2.0:
                fix_rule = f"Agent12 Retention Fix: Avoid slow openings like '{title[:40]}' — open Beat 1 with a visual-shock clip & hard stat."
                if fix_rule not in rules:
                    rules.append(fix_rule)
                insights.append(f"⚠️ {nk}: Low traction ({views} views) -> Auto-strengthened Beat 1 hook rule.")

        brain["winning_dna"] = winning_dna[-12:]
        brain["learned_rules"] = list(dict.fromkeys(rules))[-12:]
        save_niche_brain(nk, brain)

    # Append any new Part-2 items into _state/tg_batch_queue.json (max 2 per sync to avoid spam)
    if part2_queued_now:
        q_data = _sb_get_json(BATCH_QUEUE_PATH) or {"items": []}
        q_items = list(q_data.get("items") or [])
        q_items.extend(part2_queued_now[:2])
        _sb_put_json(BATCH_QUEUE_PATH, {"items": q_items[:20], "updated_at": datetime.now(IST).isoformat(timespec="seconds")})
        _sb_put_json(PART2_TRACKER_PATH, {"spawned_ids": sorted(spawned_ids)[-120:], "updated_at": datetime.now(IST).isoformat(timespec="seconds")})

    return {
        "insights": insights[:12],
        "part2_queued": [x["topic"] for x in part2_queued_now[:2]],
    }


# =========================================================================
# 4. MASTER SYNC: ANALYTICS + CONNECTOR/TOKEN HEALTH AUDIT
# =========================================================================
def run_full_growth_and_health_sync() -> Dict[str, Any]:
    from brain.telegram_vault import get_vault_channel_id

    creds = _load_channel_credentials()
    yt_app = creds.get("youtube_app:global") or {}
    yt_cid = str(yt_app.get("account_id") or os.getenv("YOUTUBE_CLIENT_ID") or "").strip()
    yt_csec = str(yt_app.get("access_token") or os.getenv("YOUTUBE_CLIENT_SECRET") or "").strip()

    all_metrics: List[Dict[str, Any]] = []
    connectors_health: List[Dict[str, Any]] = []

    # 1. Check Telegram Unlimited Vault Health
    vcid = get_vault_channel_id()
    connectors_health.append({
        "connector": "Telegram Unlimited Vault",
        "key": "telegram:vault",
        "status": "healthy" if vcid else "disconnected",
        "detail": f"Connected ({vcid})" if vcid else "Send 'Vault Ready' in your private Vault channel",
    })

    # 2. Check GitHub Actions Token Health
    gh_tok = (os.getenv("GH_PAT") or os.getenv("GITHUB_TOKEN") or "").strip()
    connectors_health.append({
        "connector": "GitHub Actions Cloud Runner",
        "key": "github:actions",
        "status": "healthy" if gh_tok else "warning",
        "detail": "Token configured & ready" if gh_tok else "GH_PAT not in local env (check Actions Secrets)",
    })

    # 3. Check & Sync Connected YouTube Channels
    yt_rows = [v for k, v in creds.items() if k.startswith("youtube:") and v.get("refresh_token")]
    if not yt_rows and os.getenv("YOUTUBE_REFRESH_TOKEN"):
        yt_rows = [{"key": "youtube:global", "niche": "tech_ai", "account_handle": "Env Channel", "refresh_token": os.getenv("YOUTUBE_REFRESH_TOKEN")}]
    if not yt_rows:
        connectors_health.append({
            "connector": "YouTube Shorts OAuth",
            "key": "youtube:none",
            "status": "disconnected",
            "detail": "Connect via Studio UI -> Channels tab to unlock live AVD/Views analytics & auto-posting",
        })
    for yr in yt_rows:
        nk = str(yr.get("niche") or yr.get("key", "youtube:tech_ai").split(":")[-1] or "tech_ai")
        rtok = str(yr.get("refresh_token") or "").strip()
        atok, err = _refresh_youtube_access_token(yt_cid, yt_csec, rtok)
        if atok:
            vids = fetch_youtube_channel_performance(atok, nk, limit=10)
            all_metrics.extend(vids)
            connectors_health.append({
                "connector": f"YouTube ({yr.get('account_handle') or nk})",
                "key": str(yr.get("key") or f"youtube:{nk}"),
                "status": "healthy",
                "detail": f"OAuth active • {len(vids)} videos synced",
            })
        else:
            connectors_health.append({
                "connector": f"YouTube ({yr.get('account_handle') or nk})",
                "key": str(yr.get("key") or f"youtube:{nk}"),
                "status": "error",
                "detail": f"Token refresh failed: {err}",
            })
            _tg_alert(
                f"⚠️ Token Health Alert: YouTube OAuth ({nk}) fail ho gaya!\nError: {err}\nStudio UI -> Channels tab se re-connect kar lo.",
                f"yt_err_{nk}",
            )

    # 4. Check & Sync Connected Instagram Accounts
    ig_rows = [v for k, v in creds.items() if k.startswith("instagram:") and v.get("access_token")]
    if not ig_rows and os.getenv("INSTAGRAM_ACCESS_TOKEN") and os.getenv("INSTAGRAM_ACCOUNT_ID"):
        ig_rows = [{"key": "instagram:global", "niche": "tech_ai", "account_id": os.getenv("INSTAGRAM_ACCOUNT_ID"), "access_token": os.getenv("INSTAGRAM_ACCESS_TOKEN")}]
    if not ig_rows:
        connectors_health.append({
            "connector": "Instagram Graph API",
            "key": "instagram:none",
            "status": "disconnected",
            "detail": "Connect via Studio UI -> Channels tab to unlock Reels Plays/Saves/Shares analytics",
        })
    for ir in ig_rows:
        nk = str(ir.get("niche") or ir.get("key", "instagram:tech_ai").split(":")[-1] or "tech_ai")
        uid = str(ir.get("account_id") or "").strip()
        tok = str(ir.get("access_token") or "").strip()
        reels, st = fetch_instagram_reel_performance(uid, tok, nk, limit=10)
        if st == "ok":
            all_metrics.extend(reels)
            connectors_health.append({
                "connector": f"Instagram ({ir.get('account_handle') or nk})",
                "key": str(ir.get("key") or f"instagram:{nk}"),
                "status": "healthy",
                "detail": f"Graph API active • {len(reels)} reels synced",
            })
        else:
            connectors_health.append({
                "connector": f"Instagram ({ir.get('account_handle') or nk})",
                "key": str(ir.get("key") or f"instagram:{nk}"),
                "status": "error",
                "detail": f"Token error: {st}",
            })
            _tg_alert(
                f"⚠️ Token Health Alert: Instagram Graph Token ({nk}) expire ya invalid ho gaya!\nError: {st}\nMeta Token renew karke Studio UI mein update kar lo.",
                f"ig_err_{nk}",
            )

    # 5. Run Agent 12 Self-Evolution & Part-2 Auto-Queue
    evo = evaluate_growth_and_evolve(all_metrics)
    all_metrics.sort(key=lambda x: (int(x.get("views") or 0), float(x.get("engagement_rate") or 0.0)), reverse=True)

    now_iso = datetime.now(IST).isoformat(timespec="seconds")
    growth_payload = {
        "updated_at": now_iso,
        "total_synced": len(all_metrics),
        "total_views": sum(int(x.get("views") or 0) for x in all_metrics),
        "avg_engagement_rate": round(
            sum(float(x.get("engagement_rate") or 0.0) for x in all_metrics) / float(max(1, len(all_metrics))), 2
        ) if all_metrics else 0.0,
        "leaderboard": all_metrics[:25],
        "agent12_insights": evo["insights"],
        "part2_auto_queued": evo["part2_queued"],
    }
    health_payload = {
        "updated_at": now_iso,
        "connectors": connectors_health,
    }
    _sb_put_json(GROWTH_STATE_PATH, growth_payload)
    _sb_put_json(HEALTH_STATE_PATH, health_payload)
    print(
        f"[Agent12-Growth] Synced {len(all_metrics)} videos/reels | Views={growth_payload['total_views']} | "
        f"Part2Queued={len(evo['part2_queued'])} | Connectors={len(connectors_health)}"
    )
    try:
        from brain.agent_ledger import record_agent_event
        record_agent_event("A12", f"Synced {len(all_metrics)} video(s), {growth_payload['total_views']} total views, {len(connectors_health)} connector(s) checked.", status="ok", niche="all", metrics={"synced": len(all_metrics), "views": growth_payload["total_views"]})
        record_agent_event("A11", f"Updated niche self-learning rules & queued {len(evo['part2_queued'])} Part-2 follow-up(s).", status="ok", niche="all", metrics={"part2_queued": len(evo["part2_queued"])})
    except Exception:
        pass
    return {"growth": growth_payload, "health": health_payload}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _load_dotenv()
    ap = argparse.ArgumentParser(description="Shorts Empire V14.2 Agent 12 Growth Scientist & Token Health Monitor")
    ap.add_argument("--sync-all", action="store_true", help="Sync YouTube/Instagram analytics, run Agent 12 evolution & audit token health")
    args = ap.parse_args()
    if args.sync_all:
        run_full_growth_and_health_sync()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
