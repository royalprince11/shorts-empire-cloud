"""
V3 Studio Master Producer CLI — 100% Universal Top-0.01% Documentary Shorts Engine
Usage:
  1) Produce ANY topic end-to-end:
     python -m v3_studio.produce --topic "Your exact topic"
  2) Auto-pick TODAY's live #1 trend and produce end-to-end:
     python -m v3_studio.produce --trending --category any --pick 1
  3) Resume from an existing Phase 1 bundle (skip research/script/voice):
     python -m v3_studio.produce --resume "v3_output/v3_..."
  4) Add --storyboard-only to inspect storyboard.jpg BEFORE rendering the final MP4.
"""
import argparse
import datetime as dt
import json
import re
from pathlib import Path

from .assembler import render_v3_storyboard_and_video
from .config import V3_OUTPUT_DIR, load_env_file
from .media_director import resolve_v3_assets
from .phase1 import print_editorial_review
from .research_engine import build_verified_factsheet
from .script_writer import write_v3_script
from .trend_radar import fetch_live_trending_topics
from .voice_engine import synthesize_v3_voice


def _slug(txt: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (txt or "topic").lower()).strip("-")[:36] or "topic"


def main():
    try:
        from .cinema_audio import install_dark_bgm_defaults
        from .config import ROOT_DIR as _RDIR
        if not (_RDIR / "assets" / "bgm" / "generated_v2" / "dark_tension_v7.mp3").is_file():
            install_dark_bgm_defaults()
    except Exception:
        pass
    load_env_file()
    ap = argparse.ArgumentParser(description="V3 Studio Universal End-to-End Producer")
    ap.add_argument("--topic", default="", help="Produce ANY custom topic end-to-end")
    ap.add_argument("--trending", action="store_true", help="Scan TODAY's live trends")
    ap.add_argument("--category", default="any", help="Category for --trending")
    ap.add_argument("--pick", type=int, default=1, help="Rank #N from live trends (default 1)")
    ap.add_argument("--resume", default="", help="Resume from an existing Phase 1 v3_output folder")
    ap.add_argument("--speaker", default="aditya", help="Studio voice preset")
    ap.add_argument("--mode", default="balanced", choices=["balanced", "explainer3d"], help="Production mode: balanced | explainer3d (3D-First Hybrid)")
    ap.add_argument("--storyboard-only", action="store_true", help="Stop after storyboard.jpg preview")
    args = ap.parse_args()

    if args.resume:
        job_dir = Path(args.resume)
        assert (job_dir / "factsheet.json").is_file(), f"Missing factsheet.json in resume dir: {job_dir}"
        from .brain_v9 import CheckpointStore
        _ckpt = CheckpointStore(chosen_topic)
        factsheet = _ckpt.load('factsheet')
        if factsheet:
            print('[V9.1-Checkpoint] Reused cached factsheet (0 LLM tokens spent!)', flush=True)
        else:
        factsheet = json.loads((job_dir / "factsheet.json").read_text(encoding="utf-8"))
            _ckpt.save('factsheet', factsheet)
        if (job_dir / "script_v3.json").is_file():
            plan = json.loads((job_dir / "script_v3.json").read_text(encoding="utf-8"))
        else:
            print(f"[V3-Produce] Resuming from saved FactSheet: {job_dir.name}")
            plan = write_v3_script(factsheet, mode=args.mode)
            (job_dir / "script_v3.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        if (job_dir / "voice_timeline.json").is_file():
            voice_tl = json.loads((job_dir / "voice_timeline.json").read_text(encoding="utf-8"))
            voice_meta = json.loads((job_dir / "voice_meta.json").read_text(encoding="utf-8")) if (job_dir / "voice_meta.json").is_file() else {}
        else:
            voice_meta = synthesize_v3_voice(plan, job_dir, speaker=args.speaker)
            voice_tl = json.loads((job_dir / "voice_timeline.json").read_text(encoding="utf-8"))
            print_editorial_review(factsheet, plan, voice_meta, job_dir)
        print(f"[V3-Produce] Ready for Phase 3/4: {job_dir.name}")
    else:
        chosen_topic = (args.topic or "").strip()
        if args.trending and not chosen_topic:
            radar = fetch_live_trending_topics(category=args.category, top_n=6)
            ideas = radar.get("ideas") or []
            if not ideas:
                raise SystemExit("No live trending ideas found.")
            idx = min(max(1, args.pick), len(ideas)) - 1
            chosen_topic = str(ideas[idx].get("topic") or "").strip()
            print(f"[V3-Radar] Selected #{args.pick}: {chosen_topic}")
        if not chosen_topic:
            ap.print_help()
            return

        job_dir = V3_OUTPUT_DIR / f"v3_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}_{_slug(chosen_topic)}"
        job_dir.mkdir(parents=True, exist_ok=True)
        factsheet = build_verified_factsheet(chosen_topic)
        (job_dir / "factsheet.json").write_text(json.dumps(factsheet, ensure_ascii=False, indent=2), encoding="utf-8")
        plan = _ckpt.load('script_plan')
        if plan:
            print('[V9.1-Checkpoint] Reused cached script_plan (0 LLM tokens spent!)', flush=True)
        else:
        plan = write_v3_script(factsheet, mode=args.mode)
            _ckpt.save('script_plan', plan)
        (job_dir / "script_v3.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        voice_meta = synthesize_v3_voice(plan, job_dir, speaker=args.speaker)
        voice_tl = json.loads((job_dir / "voice_timeline.json").read_text(encoding="utf-8"))
        print_editorial_review(factsheet, plan, voice_meta, job_dir)

    audio_path = Path(str(voice_meta.get("audio_path") or "")) if voice_meta.get("audio_path") else (job_dir / "v2_master_mix.wav")
    if not audio_path.is_file():
        wavs = sorted(list(job_dir.glob("*.wav")) + list(job_dir.glob("*.mp3")), key=lambda p: p.stat().st_size, reverse=True)
        audio_path = wavs[0] if wavs else Path("")

    print("\n--- [PHASE 3] STORY-DRIVEN MEDIA & 3D DIRECTOR ---")
    resolved_map = resolve_v3_assets(plan, factsheet, job_dir)
    (job_dir / "script_v3.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    (job_dir / "assets_v3.json").write_text(json.dumps(resolved_map, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n--- [PHASE 4] STORYBOARD GATE & FINAL 1080P STUDIO RENDER ---")
    out = render_v3_storyboard_and_video(
        job_dir=job_dir,
        script_plan=plan,
        resolved_map=resolved_map,
        voice_tl=voice_tl,
        audio_path=audio_path,
        render_mp4=not args.storyboard_only,
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
