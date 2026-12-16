"""
Autonomous Social Media Brain CLI & Unified Cloud/Local Runner:
  python -m brain.run_brain --scan
  python -m brain.run_brain --scan --niches tech_ai,finance_business
  python -m brain.run_brain --auto --niche tech_ai
  python -m brain.run_brain --publish-due [--draft-id 12]
  python -m brain.run_brain --force-sync
  python -m brain.run_brain --bot
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv() -> None:
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        if "=" in ln and not ln.strip().startswith("#"):
            k, v = ln.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _compute_target_slot_ist(custom_ist: str = "", default_slots: Optional[List[str]] = None) -> str:
    from brain.memory import IST, ist_now

    now = ist_now()
    raw = str(custom_ist or "").strip()
    if raw:
        # Full ISO timestamp OR 'HH:MM' IST clock string
        if "T" in raw or "-" in raw:
            try:
                dt = datetime.fromisoformat(raw)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=IST)
                return dt.astimezone(IST).isoformat(timespec="minutes")
            except Exception:
                pass
        if ":" in raw and len(raw) <= 5:
            try:
                hh, mm = map(int, raw.split(":"))
                cand = now.replace(hour=hh % 24, minute=mm % 60, second=0, microsecond=0)
                if (cand - now).total_seconds() < 600:
                    cand += timedelta(days=1)
                return cand.isoformat(timespec="minutes")
            except Exception:
                pass

    slots = default_slots or ["09:00", "18:30"]
    cands: List[datetime] = []
    for day_off in (0, 1):
        base = now + timedelta(days=day_off)
        for s in slots:
            if ":" not in str(s):
                continue
            try:
                hh, mm = map(int, str(s).split(":"))
                dt = base.replace(hour=hh % 24, minute=mm % 60, second=0, microsecond=0)
                if (dt - now).total_seconds() >= 1800:
                    cands.append(dt)
            except Exception:
                pass
    if cands:
        return sorted(cands)[0].isoformat(timespec="minutes")
    return (now + timedelta(hours=2)).replace(second=0, microsecond=0).isoformat(timespec="minutes")


def _execute_publish_targets(
    *,
    mem: Any,
    draft_id: int,
    mp4_path: Optional[Path],
    video_url: str,
    niche: str,
    topic: str,
    title: str,
    description: str,
    tags: List[str],
    platforms: List[str],
    yt_privacy: str,
    yt_category_id: str,
    scheduled_for_ist: str,
) -> Dict[str, Any]:
    from brain.publisher import publish_to_instagram, publish_to_youtube

    results: Dict[str, Any] = {}
    if "youtube" in platforms:
        results["youtube"] = publish_to_youtube(
            video_path=mp4_path,
            video_url=video_url,
            title=title,
            description=description,
            tags=tags,
            niche=niche,
            privacy=yt_privacy,
            category_id=yt_category_id,
            scheduled_for_ist=scheduled_for_ist,
        )
    if "instagram" in platforms:
        results["instagram"] = publish_to_instagram(
            video_url=video_url,
            caption=f"{title}\n\n{description}",
            niche=niche,
        )

    yt_res = results.get("youtube") or {}
    ig_res = results.get("instagram") or {}
    draft = mem.get_scheduled_post(draft_id) if draft_id else None
    if draft:
        sp = dict(draft.get("script_plan") or {})
        pm = dict(sp.get("_publish_meta") or {})
        if yt_res:
            pm["yt_status"] = yt_res.get("status", "")
            if yt_res.get("url"):
                pm["yt_url"] = yt_res["url"]
            if yt_res.get("error"):
                pm["yt_error"] = yt_res["error"]
        if ig_res:
            pm["ig_status"] = ig_res.get("status", "")
            if ig_res.get("url"):
                pm["ig_url"] = ig_res["url"]
            if ig_res.get("error"):
                pm["ig_error"] = ig_res["error"]
        sp["_publish_meta"] = pm

        any_ok = any(v.get("ok") for v in results.values())
        any_token_needed = any(v.get("status") == "Token/Setup Needed" for v in results.values())
        any_failed = any(v.get("status") == "Failed" for v in results.values())
        new_st = (
            "published"
            if any_ok and not any_failed
            else ("setup_needed" if any_token_needed and not any_failed else ("failed" if any_failed else draft.get("status", "approved")))
        )
        mem.update_scheduled_post(draft_id, status=new_st, script_plan=sp)
    return results



def _sb_draft_save(draft_id: int, topic: str, niche: str, script_plan: Dict[str, Any], video_url: str = "") -> None:
    try:
        import httpx
        sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
        sb_key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
        if not (sb_url and sb_key and isinstance(script_plan, dict)):
            return
        payload = json.dumps({
            "draft_id": int(draft_id or 0),
            "topic": str(topic or "")[:200],
            "niche": str(niche or "tech_ai"),
            "video_url": str(video_url or ""),
            "script_plan": script_plan,
        }, ensure_ascii=False).encode("utf-8")
        hdrs = {"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json", "x-upsert": "true"}
        with httpx.Client(timeout=10.0) as client:
            if int(draft_id or 0) > 0:
                client.post(f"{sb_url}/storage/v1/object/shorts-vault/_drafts/draft_{int(draft_id)}.json", headers=hdrs, content=payload)
            client.post(f"{sb_url}/storage/v1/object/shorts-vault/_drafts/latest.json", headers=hdrs, content=payload)
    except Exception as exc:
        print(f"[CloudDraft Save WARN] {exc}")


def _sb_draft_io(draft_id: int) -> Optional[Dict[str, Any]]:
    try:
        import httpx
        sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
        sb_key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
        if not (sb_url and sb_key):
            return None
        hdrs = {"apikey": sb_key, "Authorization": f"Bearer {sb_key}"}
        paths = ([f"_drafts/draft_{int(draft_id)}.json"] if int(draft_id or 0) > 0 else []) + ["_drafts/latest.json"]
        with httpx.Client(timeout=8.0) as client:
            for sp in paths:
                r = client.get(f"{sb_url}/storage/v1/object/shorts-vault/{sp}", headers=hdrs)
                if r.status_code == 200:
                    data = r.json()
                    if isinstance(data, dict) and isinstance(data.get("script_plan"), dict):
                        return data
            if int(draft_id or 0) > 0:
                r2 = client.get(f"{sb_url}/rest/v1/scheduled_posts?id=eq.{int(draft_id)}&select=id,topic,niche,script_plan&limit=1", headers=hdrs)
                if r2.status_code == 200 and isinstance(r2.json(), list) and r2.json():
                    row = r2.json()[0]
                    sp = row.get("script_plan")
                    if isinstance(sp, str):
                        sp = json.loads(sp)
                    if isinstance(sp, dict):
                        return {"draft_id": row.get("id"), "topic": row.get("topic"), "niche": row.get("niche"), "script_plan": sp}
    except Exception as exc:
        print(f"[CloudDraft Load WARN] {exc}")
    return None

def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _load_dotenv()

    from brain.memory import BrainMemory, utc_now
    from brain.playbook_trainer import train_niche_playbook
    from brain.spy_radar import scan_niche_radar
    from brain.studio_config import (
        check_platform_credentials,
        load_studio_settings,
        resolve_effective_settings,
        slugify_category,
    )
    from brain.telemetry import LiveTelemetryTracker
    from brain.telegram_hq import TelegramHQ
    from brain.watchlist import DEFAULT_WATCHLIST

    ap = argparse.ArgumentParser(description="Shorts Empire Autonomous Self-Learning Brain")
    ap.add_argument("--scan", action="store_true", help="Scan YouTubers + live news & self-train playbooks")
    ap.add_argument("--niches", default="all", help="Comma-separated niches or 'all'")
    ap.add_argument("--auto", action="store_true", help="Auto-pick #1 viral idea from learned playbook and render Short")
    ap.add_argument("--publish-due", action="store_true", help="Publish approved scheduled posts that are due or targeted")
    ap.add_argument("--force-sync", action="store_true", help="Bidirectional SQLite <-> Supabase sync & diagnostics")
    ap.add_argument("--hourly-scout", action="store_true", help="Run zero-LLM hourly multi-source news/tech/space/history scout")
    ap.add_argument("--agent-plan", action="store_true", help="Run all 7 specialist agents ANALYSE -> NO-REPEAT -> PLAN cycle")
    ap.add_argument("--niche", default="tech_ai", help="Target niche / custom category")
    ap.add_argument("--topic", default="", help="Optional custom topic override for --auto mode")
    ap.add_argument("--style", default="auto", help="Optional style override for --auto mode")
    ap.add_argument("--mode", default="hybrid_ab", choices=["broadcast_a", "blender_3d", "hybrid_ab"], help="Studio visual mode: broadcast_a (Option A), blender_3d (Option B), hybrid_ab (A+B Flagship)")
    ap.add_argument("--speaker", default="", help="Optional speaker override")
    ap.add_argument("--draft-id", type=int, default=0, help="Target draft_id for revise/publish")
    ap.add_argument("--run-config-json", default="", help="Optional JSON string of per-run overrides")
    ap.add_argument("--bot", action="store_true", help="Run interactive Telegram Command Center")
    args = ap.parse_args()
    os.environ["SHORTS_STUDIO_MODE"] = args.mode

    run_cfg: Dict[str, Any] = {}
    raw_cfg = (args.run_config_json or os.getenv("RUN_CONFIG_JSON") or "").strip()
    if raw_cfg:
        try:
            parsed_cfg = json.loads(raw_cfg)
            if isinstance(parsed_cfg, dict):
                run_cfg = parsed_cfg
        except Exception:
            pass

    target_niche_raw = (os.getenv("CUSTOM_CATEGORY") or args.niche or run_cfg.get("category") or "tech_ai").strip()
    target_niche = slugify_category(target_niche_raw)
    job_id = (os.getenv("UI_JOB_ID") or os.getenv("JOB_ID") or "").strip()
    trigger_source = str(run_cfg.get("trigger_source") or os.getenv("TRIGGER_SOURCE") or ("github_cron" if os.getenv("GITHUB_EVENT_NAME") == "schedule" else ("web_ui" if job_id else "cli")))

    mem = BrainMemory()
    mem.seed_watchlist(DEFAULT_WATCHLIST)
    settings = load_studio_settings()
    tg = TelegramHQ()

    if args.bot:
        tg.run_polling_bot()
        return

    if args.hourly_scout:
        from brain.hourly_scout import run_hourly_scout
        run_hourly_scout()
        return

    if args.agent_plan:
        from brain.niche_agents import AGENT_PROFILES, run_specialist_agent
        for n in AGENT_PROFILES.keys():
            run_specialist_agent(n, execute=False)
        return

    # --- FORCE SYNC ---
    if args.force_sync:
        tel = LiveTelemetryTracker(action="force_sync", niche=target_niche, trigger_source=trigger_source, job_id=job_id)
        try:
            tel.set_phase("supabase_sync", "Pulling & pushing bidirectional Supabase state...")
            pulled = mem.sync_from_cloud()
            pushed = mem.sync_local_to_cloud()
            rep = mem.get_real_sync_report()
            cred_map = {k: check_platform_credentials(k) for k in settings.get("categories", {}).keys()}
            proof = mem.get_training_proof()
            mem._sb_storage_put_json(
                "_state/brain_snapshot.json",
                {
                    "updated_at": utc_now(),
                    "sync_report": rep,
                    "pulled": pulled,
                    "pushed": pushed,
                    "credentials": cred_map,
                    "stats": proof["summary"],
                    "training_proof": proof,
                },
            )
            tel.finish(ok=rep.get("ok", True), summary=f"Cloud Sync {rep.get('status')}", outputs={"sync_report": rep, "pushed": pushed})
            print(f"[ForceSync] {rep['status']} | pulled={pulled} | pushed={pushed}")
        except Exception as exc:
            tel.finish(ok=False, error_message=str(exc))
            raise
        return

    # --- PUBLISH DUE POSTS ---
    if args.publish_due:
        tel = LiveTelemetryTracker(action="publish_due", niche=target_niche, trigger_source=trigger_source, job_id=job_id)
        try:
            tel.set_phase("schedule_publish", "Checking due approved posts for real YouTube/Instagram publishing...")
            draft_target = int(args.draft_id or run_cfg.get("draft_id") or 0)
            due_posts = (
                [p for p in [mem.get_scheduled_post(draft_target)] if p]
                if draft_target > 0
                else mem.list_scheduled_posts(statuses=["approved", "published_ready"], limit=15)
            )
            now = datetime.now(mem.db_path and __import__("brain.memory", fromlist=["IST"]).IST)
            summary_list = []
            for p in due_posts:
                try:
                    sched_dt = datetime.fromisoformat(p["scheduled_for_ist"])
                    if draft_target <= 0 and sched_dt.astimezone(now.tzinfo) > now:
                        continue
                except Exception:
                    pass
                sp = p.get("script_plan") or {}
                pm = sp.get("_publish_meta") or {}
                eff = resolve_effective_settings(settings, p["niche"], run_cfg)
                plats = pm.get("platforms") or eff["platforms"]
                res_p = _execute_publish_targets(
                    mem=mem,
                    draft_id=int(p["id"]),
                    mp4_path=Path(p["video_path"]) if p.get("video_path") else None,
                    video_url=str(pm.get("video_url") or ""),
                    niche=p["niche"],
                    topic=p["topic"],
                    title=str(sp.get("title") or p["topic"]),
                    description=str(sp.get("hook_yellow") or p["topic"]),
                    tags=eff.get("yt_hashtags") or ["#Shorts"],
                    platforms=plats,
                    yt_privacy=str(pm.get("yt_privacy") or eff["yt_privacy"]),
                    yt_category_id=eff["yt_category_id"],
                    scheduled_for_ist=p["scheduled_for_ist"],
                )
                summary_list.append({"draft_id": p["id"], "results": res_p})
            mem.sync_local_to_cloud()
            tel.finish(ok=True, summary=f"Processed {len(summary_list)} publish job(s)", outputs={"publish_results": summary_list})
            print(json.dumps({"ok": True, "processed": summary_list}, indent=2))
        except Exception as exc:
            tel.finish(ok=False, error_message=str(exc))
            raise
        return

    # --- RADAR SCAN & PLAYBOOK TRAINING ---
    if args.scan:
        all_cats = list(dict.fromkeys(list(DEFAULT_WATCHLIST.keys()) + [
            k for k, v in (settings.get("categories") or {}).items() if isinstance(v, dict) and v.get("enabled", True)
        ]))
        target_niches = all_cats if args.niches == "all" else [slugify_category(x) for x in args.niches.split(",") if x.strip()]
        tel = LiveTelemetryTracker(
            action="daily_scan",
            niche=",".join(target_niches[:4]),
            trigger_source=trigger_source,
            job_id=job_id,
        )
        try:
            before_proof = mem.stats_summary()
            print(f"\n=== [AUTONOMOUS BRAIN] Starting YouTuber Spy + Playbook Self-Training ({len(target_niches)} niches) ===")
            for n in target_niches:
                tel.set_phase("radar_scan", f"Scanning creators & live news for '{n}'...")
                res = scan_niche_radar(mem, n)
                tel.set_phase("playbook_training", f"Training viral playbook for '{n}'...")
                pb = train_niche_playbook(mem, n, res)
                print(f"\n--- LEARNED PLAYBOOK: {n.upper()} (Best Style: {pb['recommended_style']}) ---")
                top_out = res.get("top_outliers") or []
                if top_out:
                    o0 = top_out[0]
                    print(f"  #1 Spy Outlier: [{o0['outlier_score']}x | {o0['views']:,} views] {o0['channel_handle']} -> {o0['title'][:85]}")
                for hk in (pb.get("winning_hooks") or [])[:2]:
                    print(f"    * {hk}")
                for i, idea in enumerate((pb.get("top_ideas") or [])[:3], 1):
                    print(f"    {i}. [{idea['viral_score']}/100 | {idea['style']}] {idea['topic']}")

            tel.set_phase("supabase_sync", "Syncing watchlists, outliers & playbooks to Supabase...")
            pushed = mem.sync_local_to_cloud()
            rep = mem.get_real_sync_report()
            cred_map = {k: check_platform_credentials(k) for k in settings.get("categories", {}).keys()}
            proof = mem.get_training_proof()
            after_proof = proof["summary"]
            mem._sb_storage_put_json(
                "_state/brain_snapshot.json",
                {
                    "updated_at": utc_now(),
                    "sync_report": rep,
                    "pushed": pushed,
                    "credentials": cred_map,
                    "stats": after_proof,
                    "training_proof": proof,
                    "before_after": {"before": before_proof, "after": after_proof},
                },
            )
            st = after_proof
            print(
                f"\n=== [BRAIN MEMORY SAVED] Channels={st['channels']} | Videos Tracked={st['tracked_videos']} | "
                f"Playbooks={st['playbooks']} | Cloud={rep['status']} | Telegram={tg.enabled} ==="
            )
            if tg.enabled:
                tg.send_text(tg.format_brief(mem))
                print("[TelegramHQ] Daily Viral Brief sent to your Telegram!")
            tel.finish(ok=True, summary=f"Scanned {len(target_niches)} niches | Sync={rep['status']}", outputs={"stats": st, "sync_report": rep})
        except Exception as exc:
            tel.finish(ok=False, error_message=str(exc))
            raise
        return

    # --- AUTO PRODUCE / REVISE / UPLOAD / SCHEDULE / PUBLISH ---
    if args.auto:
        from app.core.supabase_vault import sync_render_to_supabase
        from v2_studio.render_v2 import render_v2_short

        eff = resolve_effective_settings(
            settings,
            target_niche,
            {
                **run_cfg,
                "style": args.style if args.style != "auto" else run_cfg.get("style"),
                "speaker": args.speaker or run_cfg.get("speaker"),
                "yt_privacy": os.getenv("UI_YT_PRIVACY") or run_cfg.get("yt_privacy"),
            },
        )
        tel = LiveTelemetryTracker(
            action="auto_render",
            niche=target_niche,
            topic=str(args.topic or run_cfg.get("topic") or "").strip(),
            style=eff["style"],
            trigger_source=trigger_source,
            job_id=job_id,
        )
        try:
            custom_topic = str(args.topic or run_cfg.get("topic") or "").strip()
            rev_draft_id = int(args.draft_id or run_cfg.get("draft_id") or 0)
            rev_feedback = str(run_cfg.get("user_feedback") or run_cfg.get("feedback") or "").strip()
            prev_script = None
            if rev_draft_id > 0 or rev_feedback:
                d_row = mem.get_scheduled_post(rev_draft_id) if rev_draft_id > 0 else None
                if d_row:
                    custom_topic = custom_topic or d_row["topic"]
                    prev_script = d_row.get("script_plan")
                if not prev_script:
                    cloud_d = _sb_draft_io(rev_draft_id)
                    if cloud_d:
                        custom_topic = custom_topic or str(cloud_d.get("topic") or "")
                        prev_script = cloud_d.get("script_plan")
                        print(f"[CloudDraft RECALL OK] Loaded {len((prev_script or {}).get('beats') or [])} previous beats for Draft #{rev_draft_id or cloud_d.get('draft_id')}!")
            if run_cfg.get("pace"):
                eff["pace"] = str(run_cfg.get("pace")).strip().lower()
            if run_cfg.get("force_fresh_media"):
                os.environ["FORCE_FRESH_MEDIA"] = "1" 

            chosen_style = eff["style"]
            hook_preview = ""
            if custom_topic:
                chosen_topic = custom_topic
                dup = mem.has_recent_duplicate(target_niche, chosen_topic, days=eff["duplicate_guard_days"])
                if dup and not run_cfg.get("force_duplicate"):
                    tel.log(f"Notice: Topic similar to recent '{dup}' (proceeding as requested custom topic)")
            else:
                pb = mem.get_playbook(target_niche)
                already = {t.strip().lower() for t in mem.get_recent_produced_topics(limit=50)}
                fresh_ideas = [
                    it for it in ((pb or {}).get("top_ideas") or [])
                    if str(it.get("topic") or "").strip().lower() not in already
                    and not mem.has_recent_duplicate(target_niche, str(it.get("topic") or ""), days=eff["duplicate_guard_days"])
                ]
                if not fresh_ideas:
                    tel.set_phase("radar_scan", f"Scanning live radar for fresh '{target_niche}' ideas...")
                    res = scan_niche_radar(mem, target_niche)
                    tel.set_phase("playbook_training", f"Training playbook for '{target_niche}'...")
                    pb = train_niche_playbook(mem, target_niche, res)
                    fresh_ideas = [
                        it for it in ((pb or {}).get("top_ideas") or [])
                        if str(it.get("topic") or "").strip().lower() not in already
                    ] or (pb.get("top_ideas") or [])
                else:
                    tel.set_phase("radar_scan", "Using fresh trained playbook ideas from memory", status="skipped")
                    tel.set_phase("playbook_training", f"Loaded cached playbook ({len(fresh_ideas)} fresh ideas)", status="skipped")
                top = fresh_ideas[0]
                chosen_topic = top["topic"]
                if not args.style or args.style == "auto":
                    chosen_style = top.get("style") or eff["style"]
                hook_preview = top.get("hook_preview", "")

            print(f"\n=== [AUTOPILOT] Producing Short for '{target_niche}': {chosen_topic} (style={chosen_style}, speaker={eff['speaker']}) ===")
            auto_bp = None
            try:
                from brain.niche_agents import AGENT_PROFILES
                from brain.visual_spy import build_youtuber_visual_blueprint
                from brain.hourly_scout import query_cached_intel_images
                prof = AGENT_PROFILES.get(target_niche, {})
                auto_bp = build_youtuber_visual_blueprint(
                    chosen_topic,
                    target_niche,
                    outlier_videos=mem.get_top_outliers(niche=target_niche, limit=6),
                    enable_frame_scan=True,
                )
                if prof:
                    auto_bp["agent_name"] = prof.get("agent_name", "")
                    auto_bp["editing_brief"] = prof.get("editing_brief", "")
                    auto_bp["preferred_archetypes"] = prof.get("preferred_archetypes", [])
                cached_imgs = [x["url"] for x in query_cached_intel_images(chosen_topic, limit=5, niche=target_niche) if x.get("url")]
                if cached_imgs:
                    auto_bp["intel_image_urls"] = cached_imgs
            except Exception as bp_exc:
                print(f"[VisualSpy WARN] Blueprint skipped cleanly: {bp_exc}")
            if run_cfg.get("user_media_urls"):
                auto_bp = auto_bp or {}
                auto_bp["user_media_urls"] = list(run_cfg.get("user_media_urls") or [])
                print(f"[CreatorMedia] Attached {len(auto_bp['user_media_urls'])} priority Telegram media item(s)!")

            active_story_pack = None
            try:
                from brain.story_packs import pick_best_ready_pack
                _pack_hint = chosen_topic if bool(args.topic or run_cfg.get("topic")) else ""
                active_story_pack = pick_best_ready_pack(target_niche, topic_hint=_pack_hint)
                if active_story_pack:
                    if not _pack_hint and active_story_pack.get("topic"):
                        chosen_topic = str(active_story_pack["topic"])
                    auto_bp = auto_bp or {}
                    auto_bp["story_pack"] = active_story_pack
                    _pfacts = " | ".join(active_story_pack.get("verified_facts") or [])
                    _pqs = " | ".join(active_story_pack.get("audience_questions") or [])
                    _p_note = f"[STORY PACK {active_story_pack['pack_id']}] Verified Facts: {_pfacts} | Audience Questions to Answer: {_pqs}"
                    rev_feedback = f"{rev_feedback}\n{_p_note}".strip() if rev_feedback else _p_note
                    print(f"[StoryPack LOCKED] {active_story_pack['pack_id']} ({target_niche}) -> Clips={len(active_story_pack.get('vault_clips') or [])}, Shots={len(active_story_pack.get('vault_screenshots') or [])}, Photos={len(active_story_pack.get('vault_photos') or [])}")
            except Exception as _sp_exc:
                print(f"[StoryPack WARN] Lookup skipped: {_sp_exc}")

            try:
                from brain.niche_council import build_council_pre_production_brief
                _c_brief = build_council_pre_production_brief(target_niche, chosen_topic, mem=mem)
                if _c_brief.get("directive"):
                    rev_feedback = f"{rev_feedback}\n{_c_brief['directive']}".strip() if rev_feedback else _c_brief["directive"]
            except Exception as _cb_exc:
                print(f"[Council WARN] Pre-production brief skipped: {_cb_exc}")

            mp4 = render_v2_short(
                chosen_topic,
                style=chosen_style,
                speaker=eff["speaker"],
                niche=target_niche,
                user_feedback=rev_feedback,
                prev_script=prev_script,
                pace=eff["pace"],
                telemetry_cb=tel.set_phase,
                visual_blueprint=auto_bp,
            )

            # Sync to Supabase Storage (shorts-vault) + studio_videos + produced_videos + scheduled_posts
            tel.set_phase("supabase_sync", "Uploading rendered 9:16 MP4 + thumbnail to Supabase shorts-vault...")
            sidecar = mp4.with_suffix(".script.json")
            script_plan: Dict[str, Any] = {}
            if sidecar.is_file():
                try:
                    script_plan = json.loads(sidecar.read_text(encoding="utf-8"))
                except Exception:
                    script_plan = {}
            thumb_p = mp4.with_suffix(".jpg")
            size_mb = round(mp4.stat().st_size / (1024 * 1024), 2)
            dur_sec = float(((script_plan.get("_render_meta") or {}).get("duration_sec")) or 0.0)
            spoken_txt = " ".join(str(b.get("caption_text") or "") for b in (script_plan.get("beats") or []))

            sb_res = sync_render_to_supabase(
                mp4,
                thumb_p if thumb_p.is_file() else None,
                {
                    "channel_id": os.getenv("UI_CHANNEL_ID") or target_niche,
                    "content_mode": target_niche,
                    "topic": chosen_topic,
                    "title": script_plan.get("title") or chosen_topic,
                    "hook": hook_preview or script_plan.get("hook_top") or "",
                    "script_text": spoken_txt,
                    "llm_source": script_plan.get("model") or "",
                    "duration_sec": dur_sec,
                    "file_size_mb": size_mb,
                },
            )
            video_url = str(sb_res.get("video_url") or "")
            thumb_url = str(sb_res.get("thumbnail_url") or "")
            mem.log_produced_video(target_niche, chosen_topic, chosen_style, video_url or str(mp4), status="synced" if video_url else "rendered")
            try:
                from brain.niche_council import post_production_self_learn
                post_production_self_learn(target_niche, chosen_topic, script_plan, dur_sec)
                if active_story_pack and active_story_pack.get('pack_id'):
                    from brain.story_packs import mark_pack_used
                    mark_pack_used(target_niche, str(active_story_pack['pack_id']))
            except Exception as _sl_exc:
                print(f"[Council-Agent11 WARN] Self-learning skipped: {_sl_exc}")

            sched_slot_ist = _compute_target_slot_ist(
                custom_ist=str(run_cfg.get("schedule_for_ist") or ""),
                default_slots=eff["schedule_slots_ist"],
            )
            approval_mode = eff["approval_mode"]
            if str(run_cfg.get("approval_mode") or "").strip() in ("auto_publish", "approval_required", "draft_only"):
                approval_mode = str(run_cfg["approval_mode"]).strip()
            plats = eff["platforms"]
            creds_now = check_platform_credentials(target_niche)
            init_yt_st = "Pending Approval" if approval_mode == "approval_required" else ("Draft Only" if approval_mode == "draft_only" else ("Scheduled" if creds_now["youtube"]["configured"] else "Token/Setup Needed"))
            init_ig_st = "Pending Approval" if approval_mode == "approval_required" else ("Draft Only" if approval_mode == "draft_only" else ("Queued" if creds_now["instagram"]["configured"] else "Token/Setup Needed"))

            script_plan["_publish_meta"] = {
                "video_url": video_url,
                "thumbnail_url": thumb_url,
                "approval_mode": approval_mode,
                "platforms": plats,
                "yt_privacy": eff["yt_privacy"],
                "yt_status": init_yt_st if "youtube" in plats else "Disabled",
                "ig_status": init_ig_st if "instagram" in plats else "Disabled",
                "trigger_source": trigger_source,
                "category_label": eff["category_label"],
            }

            if rev_draft_id > 0 and mem.get_scheduled_post(rev_draft_id):
                d_cur = mem.get_scheduled_post(rev_draft_id)
                new_ver = int(d_cur.get("version") or 1) + 1
                mem.update_scheduled_post(
                    rev_draft_id,
                    video_path=video_url or str(mp4),
                    script_plan=script_plan,
                    version=new_ver,
                    status="pending_approval" if approval_mode == "approval_required" else ("draft" if approval_mode == "draft_only" else "approved"),
                )
                draft_id = rev_draft_id
            else:
                init_status = (
                    "draft" if approval_mode == "draft_only"
                    else ("approved" if approval_mode == "auto_publish" else "pending_approval")
                )
                draft_id = mem.create_scheduled_post(
                    niche=target_niche,
                    topic=chosen_topic,
                    style=chosen_style,
                    scheduled_for_ist=sched_slot_ist,
                    video_path=video_url or str(mp4),
                    script_plan=script_plan,
                    mode=str(run_cfg.get("mode") or "scheduled"),
                    status=init_status,
                )

            tel.set_phase("supabase_sync", f"Cloud synced (Vault MP4={'OK' if video_url else 'local'}, Draft #{draft_id})", status="completed")

            # Approval / Schedule / Publish phase
            tel.set_phase("schedule_publish", f"Applying category rule ({approval_mode}) & platform targets ({','.join(plats)})...")
            pub_results: Dict[str, Any] = {}
            if approval_mode == "auto_publish" and plats:
                immediate = bool(run_cfg.get("publish_immediately")) or not str(run_cfg.get("schedule_for_ist") or "").strip()
                if immediate:
                    pub_results = _execute_publish_targets(
                        mem=mem,
                        draft_id=draft_id,
                        mp4_path=mp4,
                        video_url=video_url,
                        niche=target_niche,
                        topic=chosen_topic,
                        title=str(script_plan.get("title") or chosen_topic),
                        description=f"{hook_preview or script_plan.get('hook_top') or chosen_topic}\n{' '.join(eff['yt_hashtags'])}",
                        tags=eff["yt_hashtags"],
                        platforms=plats,
                        yt_privacy=eff["yt_privacy"],
                        yt_category_id=eff["yt_category_id"],
                        scheduled_for_ist="" if not str(run_cfg.get("schedule_for_ist") or "").strip() else sched_slot_ist,
                    )

            mem.sync_local_to_cloud()
            if tg.enabled:
                if approval_mode == "approval_required":
                    _sb_draft_save(draft_id, chosen_topic, target_niche, script_plan, video_url=video_url)
                    try:
                        from brain.video_archive import archive_rendered_video
                        _qa_sc = int(((script_plan or {}).get('qa_report') or {}).get('qa_score') or 0)
                        archive_rendered_video(local_mp4=mp4, topic=chosen_topic, niche=target_niche, video_url=video_url, qa_score=_qa_sc, draft_id=draft_id)
                    except Exception as _arc_e:
                        print(f'[VideoArchive WARN] {_arc_e}')
                    tg.send_approval_video(mem, draft_id, local_mp4=mp4)
                else:
                    pub_summary = ""
                    if pub_results:
                        parts_p = [f"{k.upper()}: {v.get('status') or v.get('url') or 'done'}" for k, v in pub_results.items() if isinstance(v, dict)]
                        if parts_p: pub_summary = "\nPublish: " + " | ".join(parts_p)
                    cap = f"[{target_niche.upper()} | {approval_mode}] {chosen_topic}{pub_summary}" + (f"\nVault: {video_url}" if video_url else "")
                    tg.send_video(mp4, caption=cap)

            tel.finish(
                ok=True,
                summary=f"Done ({size_mb} MB) | Draft #{draft_id} ({approval_mode}) -> {sched_slot_ist}",
                outputs={"draft_id": draft_id, "video_url": video_url, "thumbnail_url": thumb_url, "publish_results": pub_results},
            )
        except Exception as exc:
            tel.finish(ok=False, error_message=str(exc))
            raise
        return

    ap.print_help()


if __name__ == "__main__":
    main()
