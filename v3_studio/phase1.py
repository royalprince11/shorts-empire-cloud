"""
V3 Studio Phase 1 CLI — 100% Universal (Any Topic OR Live Real-Time Trends)
Usage:
  1) See TODAY's live top trending topics (zero stale cache):
     python -m v3_studio.phase1 --trending --category any
  2) Research + Script + Voice on ANY topic you want:
     python -m v3_studio.phase1 --topic "Your exact topic here"
  3) Auto-pick #1 live trend and run Phase 1:
     python -m v3_studio.phase1 --trending --category tech --pick 1
"""
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Dict

from .config import V3_OUTPUT_DIR, load_env_file
from .research_engine import build_verified_factsheet
from .script_writer import write_v3_script
from .trend_radar import fetch_live_trending_topics
from .voice_engine import synthesize_v3_voice


def _slug(txt: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (txt or "topic").lower()).strip("-")[:36] or "topic"


def print_editorial_review(factsheet: Dict, plan: Dict, voice_meta: Dict, out_dir: Path) -> None:
    print("\n" + "=" * 78)
    print(f"V3 STUDIO PHASE 1 — EDITORIAL REVIEW SHEET ({factsheet['as_of_date']})")
    print("=" * 78)
    print(f"TOPIC       : {plan['topic']}")
    print(f"DOMAIN      : {plan['domain']} | GEOGRAPHIC={plan['is_geographic']} | MOOD={plan.get('accent_mood')}")
    print(f"TITLE       : {plan.get('title')}")
    print(f"HOOK BADGE  : [{plan.get('hook_top')}]  [{plan.get('hook_accent')}]")
    rm = factsheet.get("_research_meta") or {}
    sm = plan.get("_script_meta") or {}
    print(f"SOURCES     : {rm.get('source_count', 0)} filtered (Tier-1={rm.get('tier1_count', 0)}) | Editor Score={sm.get('editor_score')}/100")
    print(f"VISUAL MIX  : {sm.get('visual_mix')} | Words={plan.get('total_words')}")
    if voice_meta:
        print(f"STUDIO VOICE: {voice_meta.get('provider')} | {voice_meta.get('duration_sec')}s | {voice_meta.get('caption_count')} captions | audio={voice_meta.get('audio_path')}")
    print("\n--- VERIFIED NUMBERS USED ---")
    for n in (factsheet.get("verified_numbers") or [])[:6]:
        print(f"  * {n.get('entity')}: {n.get('value')} ({n.get('metric')}, {n.get('period')}) [{n.get('source')}]")

    print("\n--- BEAT-BY-BEAT STORYBOARD PLAN ---")
    for b in plan.get("beats") or []:
        vn = b.get("visual_need")
        extra = ""
        if vn == "data_graphic":
            dg = b.get("data_graphic") or {}
            extra = f" | chart={dg.get('chart_type')} ({dg.get('primary_value') or str(len(dg.get('points') or [])) + ' pts'})"
        elif vn == "mechanism_diagram":
            steps = [s.get("text", "") for s in (b.get("mechanism_diagram") or {}).get("steps") or []]
            extra = f" | steps={steps}"
        elif vn == "hero_3d":
            extra = f" | 3d={b.get('hero_3d_template')}"
        elif vn == "geo_map":
            extra = f" | map={b.get('map_from')}->{b.get('map_to')}"
        print(f"\n[Beat {b['beat_id']} | {str(b.get('role','')).upper():9s} | VISUAL={vn}{extra}]")
        print(f"  SAY (Hinglish)  : {b.get('caption_text')}")
        print(f"  TTS (Devanagari): {b.get('tts_devanagari')}")
        print(f"  WHY THIS VISUAL : {b.get('visual_rationale')}")
        if vn == "real_media":
            print(f"  MUST SHOW       : {b.get('must_show')} | BAN={b.get('must_not_show')}")

    if sm.get("remaining_flags"):
        print(f"\n[FLAGS TO CHECK]: {sm['remaining_flags']}")
    print(f"\nSAVED BUNDLE: {out_dir}")
    print("=" * 78)


def main():
    load_env_file()
    ap = argparse.ArgumentParser(description="V3 Studio Phase 1: Live Trends, Strict Research, 0.01% Script & Voice")
    ap.add_argument("--trending", action="store_true", help="Scan TODAY's live trending topics & viral videos")
    ap.add_argument("--category", default="any", help="Category for --trending: any|tech|finance|geopolitics|science|business|<custom>")
    ap.add_argument("--pick", type=int, default=0, help="If >0 with --trending, auto-run Phase 1 on ranked idea #N")
    ap.add_argument("--topic", default="", help="Run Phase 1 on ANY custom topic")
    ap.add_argument("--speaker", default="aditya", help="Studio voice speaker preset")
    ap.add_argument("--from-factsheet", default="", help="Reuse an existing factsheet.json path (skip web research)")
    ap.add_argument("--no-voice", action="store_true", help="Skip TTS audio generation (fast research+script check)")
    args = ap.parse_args()

    chosen_topic = (args.topic or "").strip()

    if args.trending:
        radar = fetch_live_trending_topics(category=args.category, top_n=6)
        print(f"\n=== V3 LIVE TREND RADAR ({radar['as_of']} | category={radar['category']} | live_signals={radar['raw_count']}, fresh_yt={radar['youtube_fresh_count']}) ===")
        for idea in radar.get("ideas") or []:
            print(f"  [{idea.get('rank')}] ({idea.get('domain')}) {idea.get('topic')}")
            print(f"      Why viral: {idea.get('why_viral')}  [{idea.get('source_hint')}]")
        if args.pick > 0 and radar.get("ideas"):
            idx = min(max(1, args.pick), len(radar["ideas"])) - 1
            chosen_topic = str(radar["ideas"][idx].get("topic") or "").strip()
            print(f"\n[V3-Radar] Auto-selected #{args.pick}: {chosen_topic}")
        elif not chosen_topic:
            return

    if args.from_factsheet:
        fs_path = Path(args.from_factsheet)
        if not fs_path.is_file():
            raise SystemExit(f"Factsheet not found: {fs_path}")
        factsheet = json.loads(fs_path.read_text(encoding="utf-8"))
        out_dir = fs_path.parent
    else:
        if not chosen_topic:
            ap.print_help()
            return
        job_id = f"v3_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}_{_slug(chosen_topic)}"
        out_dir = V3_OUTPUT_DIR / job_id
        out_dir.mkdir(parents=True, exist_ok=True)
        factsheet = build_verified_factsheet(chosen_topic)
        (out_dir / "factsheet.json").write_text(json.dumps(factsheet, ensure_ascii=False, indent=2), encoding="utf-8")

    plan = write_v3_script(factsheet)
    (out_dir / "script_v3.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    voice_meta = {}
    if not args.no_voice:
        voice_meta = synthesize_v3_voice(plan, out_dir, speaker=args.speaker)

    print_editorial_review(factsheet, plan, voice_meta, out_dir)


if __name__ == "__main__":
    main()
