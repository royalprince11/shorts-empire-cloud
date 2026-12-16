"""
Per-Niche Autonomous Specialist Agents:
Each niche runs its own independent specialist agent with distinct visual style, voice,
template mix, and decision loop:
  ANALYSE (Hourly Intel Feed + YouTuber Outliers) ->
  NO-REPEAT LOCK (30-day semantic guard across DB & Queue) ->
  THINK & PLAN (Pick #1 non-duplicate story + YouTuber Non-Face Visual Blueprint) ->
  EXECUTE (Render 9:16 Short -> Supabase Vault + Telegram Storage) ->
  APPROVAL & SCHEDULE (IST Category Queue + YT/IG Publisher)

Usage:
  python -m brain.niche_agents --plan-only --niche tech_ai
  python -m brain.niche_agents --plan-only --niche all
  python -m brain.niche_agents --run --niche finance_business
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from brain.hourly_scout import DB_PATH, run_hourly_scout
from brain.memory import BrainMemory, ist_now, utc_now
from brain.studio_config import (
    check_platform_credentials,
    load_studio_settings,
    resolve_effective_settings,
    slugify_category,
)
from brain.visual_spy import build_youtuber_visual_blueprint

ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))
AGENTS_LOCAL_STATE = ROOT / "brain_data" / "agents_state.json"

AGENT_PROFILES: Dict[str, Dict[str, Any]] = {
    "breaking_news": {
        "agent_name": "NewsDesk Agent",
        "role": "Fast Indian & Global Breaking News Producer",
        "default_style": "aevy_doc",
        "default_speaker": "aditya",
        "preferred_archetypes": ["real_photo", "headline_cutout", "news_collage", "stat_card"],
        "editing_brief": "Urgent breaking-news pacing, real press clippings, crisp India-first impact angle.",
    },
    "finance_business": {
        "agent_name": "Finance Analyst Agent",
        "role": "Indian Economy, Startups & Corporate Case-Study Producer",
        "default_style": "finance_pro",
        "default_speaker": "shubh",
        "preferred_archetypes": ["real_photo", "stat_card", "split_compare", "brand_collage", "proof_card"],
        "editing_brief": "Sharp money/valuation breakdown, clear Before-vs-After or Company-vs-Company numbers.",
    },
    "tech_ai": {
        "agent_name": "Tech & AI Agent",
        "role": "AI Models, Gadgets, Chips & Future Tech Producer",
        "default_style": "tech_glass",
        "default_speaker": "aditya",
        "preferred_archetypes": ["real_photo", "spec_grid", "news_collage", "brand_collage", "timeline_reveal"],
        "editing_brief": "Modern dark-glass tech showcase, real product/hardware photos, spec_grid for numbers/specs.",
    },
    "india_geopolitics": {
        "agent_name": "Geo-Strategy Agent",
        "role": "India Foreign Policy, Defence & Global Power Producer",
        "default_style": "aevy_doc",
        "default_speaker": "shubh",
        "preferred_archetypes": ["real_photo", "map_zoom", "headline_cutout", "timeline_reveal"],
        "editing_brief": "Strategic documentary tone, real leaders/summit photos, vector map routes when geography matters.",
    },
    "science_mystery": {
        "agent_name": "Space & Science Agent",
        "role": "ISRO, NASA, Physics & Deep-Space Mystery Producer",
        "default_style": "mystery_dark",
        "default_speaker": "shubh",
        "preferred_archetypes": ["real_photo", "news_collage", "stat_card", "spec_grid", "proof_card"],
        "editing_brief": "High-curiosity cosmic storytelling, authentic NASA/ISRO/observatory photography, dramatic reveal.",
    },
    "history_untold": {
        "agent_name": "History Detective Agent",
        "role": "Ancient India, Archaeology & Untold History Producer",
        "default_style": "mystery_dark",
        "default_speaker": "shubh",
        "preferred_archetypes": ["real_photo", "timeline_reveal", "news_collage", "map_zoom"],
        "editing_brief": "Investigative historical narrative, authentic archaeological sites/artifacts, chronological timeline_reveal.",
    },
    "cricket_sports": {
        "agent_name": "Cricket Tactician Agent",
        "role": "BCCI, IPL & Indian Cricket Story Producer",
        "default_style": "viral_fast",
        "default_speaker": "rahul",
        "preferred_archetypes": ["real_photo", "real_video", "stat_card", "split_compare", "news_collage"],
        "editing_brief": "High-energy stadium broadcast feel, verified player/match photos, crisp career/record comparisons.",
    },
}


def _load_dotenv() -> None:
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        if "=" in ln and not ln.strip().startswith("#"):
            k, v = ln.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _load_niche_intel_stories(niche: str, limit: int = 20) -> List[Dict[str, Any]]:
    stories: List[Dict[str, Any]] = []
    if DB_PATH.is_file():
        try:
            with sqlite3.connect(str(DB_PATH)) as con:
                con.row_factory = sqlite3.Row
                rows = con.execute(
                    "SELECT * FROM intel_feed WHERE niche=? ORDER BY heat_score DESC, scraped_at DESC LIMIT ?",
                    (niche, limit),
                ).fetchall()
            for r in rows:
                d = dict(r)
                d["sources"] = json.loads(d.pop("sources_json", "[]") or "[]")
                d["image_urls"] = json.loads(d.pop("image_urls_json", "[]") or "[]")
                d["video_urls"] = json.loads(d.pop("video_urls_json", "[]") or "[]")
                stories.append(d)
        except Exception:
            pass

    if not stories:
        sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
        if sb_url:
            try:
                r = httpx.get(f"{sb_url}/storage/v1/object/public/shorts-vault/_state/intel_feed.json", timeout=8.0)
                if r.status_code == 200:
                    for it in (r.json().get("items") or []):
                        if str(it.get("niche") or "") == niche:
                            stories.append(it)
            except Exception:
                pass
    return stories[:limit]


def _save_agent_state(mem: BrainMemory, niche: str, record: Dict[str, Any]) -> None:
    AGENTS_LOCAL_STATE.parent.mkdir(parents=True, exist_ok=True)
    bundle: Dict[str, Any] = {"updated_at_ist": ist_now().isoformat(timespec="seconds"), "agents": {}}
    if AGENTS_LOCAL_STATE.is_file():
        try:
            old = json.loads(AGENTS_LOCAL_STATE.read_text(encoding="utf-8"))
            if isinstance(old.get("agents"), dict):
                bundle["agents"] = old["agents"]
        except Exception:
            pass
    bundle["agents"][niche] = record
    bundle["updated_at_ist"] = ist_now().isoformat(timespec="seconds")
    AGENTS_LOCAL_STATE.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    mem._sb_storage_put_json("_state/agents_state.json", bundle)


def run_specialist_agent(
    niche: str,
    *,
    execute: bool = False,
    custom_topic: str = "",
    enable_frame_scan: bool = True,
) -> Dict[str, Any]:
    _load_dotenv()
    slug = slugify_category(niche)
    profile = AGENT_PROFILES.get(slug, {
        "agent_name": f"{slug.replace('_', ' ').title()} Agent",
        "role": "Autonomous Category Producer",
        "default_style": "aevy_doc",
        "default_speaker": "shubh",
        "preferred_archetypes": ["real_photo", "news_collage", "stat_card"],
        "editing_brief": "Clean documentary storytelling with real-world photos.",
    })

    mem = BrainMemory()
    settings = load_studio_settings()
    eff = resolve_effective_settings(settings, slug)
    now_ist = ist_now().isoformat(timespec="seconds")

    # ------------------------------------------------------------------
    # PHASE 1: ANALYSE (Read Hourly Intel Feed + Playbook + YouTuber Outliers)
    # ------------------------------------------------------------------
    intel_stories = _load_niche_intel_stories(slug, limit=25)
    if not intel_stories:
        print(f"[{profile['agent_name']}] Intel feed empty for '{slug}' -> running fast Scout refresh...")
        run_hourly_scout(limit_per_niche=4)
        intel_stories = _load_niche_intel_stories(slug, limit=25)

    pb = mem.get_playbook(slug) or {}
    outliers = mem.get_top_outliers(niche=slug, limit=8)

    # ------------------------------------------------------------------
    # PHASE 2: NO-REPEAT LOCK & THINK (Select #1 Fresh High-Heat Story)
    # ------------------------------------------------------------------
    chosen_topic = custom_topic.strip()
    chosen_source = "custom_override"
    chosen_images: List[str] = []
    chosen_heat = 0
    skipped_dups: List[str] = []

    if not chosen_topic:
        # Rank candidates: Hourly Intel Feed (weighted by Heat + real images) + Trained Playbook Ideas
        candidates: List[Dict[str, Any]] = []
        for st in intel_stories:
            imgs_l = list(st.get("image_urls") or [])
            srcs_l = list(st.get("sources") or [])
            heat_v = int(st.get("heat_score") or 1)
            # Fresh multi-source Hourly Intel with real photos gets priority over older cached playbook ideas!
            intel_score = 72 + (heat_v * 6) + (14 if imgs_l else 0) + (6 if st.get("region") == "IN" else 0)
            candidates.append({
                "topic": str(st.get("title") or "").strip(),
                "score": intel_score,
                "source": f"HourlyIntel ({', '.join(srcs_l[:2])})",
                "images": imgs_l,
                "heat": heat_v,
            })
        for idm in (pb.get("top_ideas") or []):
            t = str(idm.get("topic") or "").strip()
            if t:
                candidates.append({
                    "topic": t,
                    "score": int(round(int(idm.get("viral_score") or 80) * 0.88)),
                    "source": "TrainedPlaybook",
                    "images": [],
                    "heat": 3,
                })

        candidates.sort(key=lambda x: x["score"], reverse=True)
        for cand in candidates:
            t = cand["topic"]
            if len(t) < 14:
                continue
            dup = mem.has_recent_duplicate(slug, t, days=eff["duplicate_guard_days"])
            if dup:
                skipped_dups.append(t[:60])
                continue
            chosen_topic = t
            chosen_source = cand["source"]
            chosen_images = cand["images"]
            chosen_heat = cand["heat"]
            break

    if not chosen_topic:
        chosen_topic = f"Latest {eff['category_label']} Breakthrough in India"
        chosen_source = "fallback"

    # ------------------------------------------------------------------
    # PHASE 3: PLAN (YouTuber Non-Face Visual Blueprint + Editing Style)
    # ------------------------------------------------------------------
    blueprint = build_youtuber_visual_blueprint(
        chosen_topic,
        slug,
        outlier_videos=outliers,
        enable_frame_scan=enable_frame_scan and execute,
    )
    blueprint["agent_name"] = profile["agent_name"]
    blueprint["editing_brief"] = profile["editing_brief"]
    blueprint["preferred_archetypes"] = profile["preferred_archetypes"]
    if chosen_images:
        blueprint["intel_image_urls"] = chosen_images[:5]

    chosen_style = eff["style"] if eff["style"] and eff["style"] != "auto" else profile["default_style"]
    chosen_speaker = eff["speaker"] or profile["default_speaker"]

    plan_record: Dict[str, Any] = {
        "niche": slug,
        "agent_name": profile["agent_name"],
        "role": profile["role"],
        "phase": "planned" if not execute else "executing",
        "updated_at_ist": now_ist,
        "analysed_intel_count": len(intel_stories),
        "analysed_outliers_count": len(outliers),
        "skipped_duplicates_count": len(skipped_dups),
        "chosen_topic": chosen_topic,
        "chosen_source": chosen_source,
        "heat_score": chosen_heat,
        "pre_cached_images": len(chosen_images),
        "style": chosen_style,
        "speaker": chosen_speaker,
        "approval_mode": eff["approval_mode"],
        "schedule_slots_ist": eff["schedule_slots_ist"],
        "visual_blueprint": {
            "mode": blueprint["mode"],
            "web_queries": blueprint["web_queries"],
            "non_face_cues": blueprint["non_face_cues"],
            "preferred_archetypes": profile["preferred_archetypes"],
        },
    }
    _save_agent_state(mem, slug, plan_record)

    print(
        f"[{profile['agent_name']}] ANALYSED {len(intel_stories)} intel + {len(outliers)} outliers "
        f"(blocked {len(skipped_dups)} repeats) -> PICKED: \"{chosen_topic[:82]}\" "
        f"[src={chosen_source} | imgs={len(chosen_images)} | style={chosen_style} | voice={chosen_speaker}]"
    )

    if not execute:
        return plan_record

    # ------------------------------------------------------------------
    # PHASE 4: EXECUTE -> APPROVAL -> SCHEDULE (Full Autonomous Render)
    # ------------------------------------------------------------------
    from app.core.supabase_vault import sync_render_to_supabase
    from brain.run_brain import _compute_target_slot_ist
    from brain.telegram_hq import TelegramHQ
    from brain.telemetry import LiveTelemetryTracker
    from v2_studio.render_v2 import render_v2_short

    tel = LiveTelemetryTracker(
        action="agent_execute",
        niche=slug,
        topic=chosen_topic,
        style=chosen_style,
        trigger_source=f"agent:{slug}",
    )
    try:
        tel.set_phase("radar_scan", f"{profile['agent_name']} analysed {len(intel_stories)} live intel stories", status="completed")
        tel.set_phase("playbook_training", f"Visual blueprint ready ({blueprint['mode']}, {len(blueprint['web_queries'])} web queries)", status="completed")

        mp4 = render_v2_short(
            chosen_topic,
            style=chosen_style,
            speaker=chosen_speaker,
            niche=slug,
            pace=eff["pace"],
            telemetry_cb=tel.set_phase,
            visual_blueprint=blueprint,
        )

        tel.set_phase("supabase_sync", "Uploading rendered Short to Supabase Vault & Approval Queue...")
        sidecar = mp4.with_suffix(".script.json")
        script_plan = json.loads(sidecar.read_text(encoding="utf-8")) if sidecar.is_file() else {}
        thumb_p = mp4.with_suffix(".jpg")
        size_mb = round(mp4.stat().st_size / (1024 * 1024), 2)

        sb_res = sync_render_to_supabase(
            mp4,
            thumb_p if thumb_p.is_file() else None,
            {
                "channel_id": slug,
                "content_mode": slug,
                "topic": chosen_topic,
                "title": script_plan.get("title") or chosen_topic,
                "hook": script_plan.get("hook_top") or "",
                "script_text": " ".join(str(b.get("caption_text") or "") for b in (script_plan.get("beats") or [])),
                "llm_source": script_plan.get("model") or "",
                "duration_sec": float(((script_plan.get("_render_meta") or {}).get("duration_sec")) or 0.0),
                "file_size_mb": size_mb,
            },
        )
        video_url = str(sb_res.get("video_url") or "")
        mem.log_produced_video(slug, chosen_topic, chosen_style, video_url or str(mp4), status="synced" if video_url else "rendered")

        slot_ist = _compute_target_slot_ist(default_slots=eff["schedule_slots_ist"])
        creds = check_platform_credentials(slug)
        script_plan["_publish_meta"] = {
            "video_url": video_url,
            "thumbnail_url": str(sb_res.get("thumbnail_url") or ""),
            "approval_mode": eff["approval_mode"],
            "platforms": eff["platforms"],
            "yt_privacy": eff["yt_privacy"],
            "yt_status": "Pending Approval" if eff["approval_mode"] == "approval_required" else ("Scheduled" if creds["youtube"]["configured"] else "Token/Setup Needed"),
            "ig_status": "Pending Approval" if eff["approval_mode"] == "approval_required" else ("Queued" if creds["instagram"]["configured"] else "Token/Setup Needed"),
            "trigger_source": f"agent:{slug}",
            "agent_name": profile["agent_name"],
        }
        init_status = "draft" if eff["approval_mode"] == "draft_only" else ("approved" if eff["approval_mode"] == "auto_publish" else "pending_approval")
        draft_id = mem.create_scheduled_post(
            niche=slug,
            topic=chosen_topic,
            style=chosen_style,
            scheduled_for_ist=slot_ist,
            video_path=video_url or str(mp4),
            script_plan=script_plan,
            mode="agent_scheduled",
            status=init_status,
        )
        mem.sync_local_to_cloud()

        tg = TelegramHQ()
        if tg.enabled:
            tg.send_approval_video(mem, draft_id)

        plan_record["phase"] = "awaiting_approval" if init_status == "pending_approval" else init_status
        plan_record["draft_id"] = draft_id
        plan_record["video_url"] = video_url
        plan_record["scheduled_for_ist"] = slot_ist
        _save_agent_state(mem, slug, plan_record)
        tel.finish(ok=True, summary=f"{profile['agent_name']} done -> Draft #{draft_id} ({slot_ist})")
        return plan_record
    except Exception as exc:
        plan_record["phase"] = "failed"
        plan_record["error"] = str(exc)[:240]
        _save_agent_state(mem, slug, plan_record)
        tel.finish(ok=False, error_message=str(exc))
        raise


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Shorts Empire Per-Niche Specialist Agents")
    ap.add_argument("--niche", default="all", help="Single niche slug or 'all'")
    ap.add_argument("--plan-only", action="store_true", help="Run ANALYSE -> NO-REPEAT -> THINK & PLAN (0 render cost)")
    ap.add_argument("--run", action="store_true", help="Run full ANALYSE -> PLAN -> EXECUTE -> APPROVAL cycle")
    ap.add_argument("--topic", default="", help="Optional manual topic override")
    args = ap.parse_args()

    targets = list(AGENT_PROFILES.keys()) if args.niche.strip().lower() == "all" else [slugify_category(args.niche)]
    results = []
    for n in targets:
        results.append(run_specialist_agent(n, execute=bool(args.run and not args.plan_only), custom_topic=args.topic))
    print(f"\n[SpecialistAgents] Completed {len(results)} agent cycle(s) (mode={'EXECUTE' if args.run and not args.plan_only else 'PLAN_ONLY'}).")
    try:
        from brain.agent_ledger import record_agent_event
        record_agent_event(
            "A02",
            f"Planned {len(results)} niche cycle(s) ({args.niche}) with no-repeat angle selection.",
            status="ok",
            niche=str(args.niche or "all"),
            metrics={"cycles": len(results)},
        )
    except Exception:
        pass


if __name__ == "__main__":
    main()
