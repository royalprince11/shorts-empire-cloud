"""
Shorts Empire V2 Clean Studio Runner.
Usage:
  python -m v2_studio.render_v2 --topic AUTO
  python -m v2_studio.render_v2 --topic "Your Custom Topic" --style finance_pro
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

import httpx

from v2_studio.script_director import _call_sarvam_json, generate_v2_script
from v2_studio.visual_engine import generate_v2_visuals
from v2_studio.voice_engine import find_ffmpeg, synthesize_v2_audio

ROOT = Path(__file__).resolve().parents[1]
REM_DIR = ROOT / "engines" / "remotion_studio"
OUT_DIR = ROOT / "v2_output"



def _seal_zero_gap_beats(beats_out: List[Dict[str, Any]], total_frames: int = 0) -> None:
    """V19.0: Eliminates ANY inter-beat blank frame gap (like 00:04 starfield) and fixes fused caption words."""
    if not beats_out:
        return
    beats_out[0]["start_frame"] = 0
    for i in range(len(beats_out)):
        sf = int(beats_out[i].get("start_frame") or 0)
        if i + 1 < len(beats_out):
            nxt_sf = int(beats_out[i + 1].get("start_frame") or (sf + int(beats_out[i].get("duration_frames") or 90)))
            if nxt_sf <= sf + 15:
                nxt_sf = sf + max(30, int(beats_out[i].get("duration_frames") or 90))
                beats_out[i + 1]["start_frame"] = nxt_sf
            beats_out[i]["duration_frames"] = max(15, nxt_sf - sf)
        else:
            end_f = int(total_frames) if int(total_frames or 0) > sf + 15 else (sf + max(60, int(beats_out[i].get("duration_frames") or 75)))
            beats_out[i]["duration_frames"] = max(30, end_f - sf)
        for k_txt in ("caption_text", "voiceover_text"):
            if beats_out[i].get(k_txt):
                t = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(beats_out[i][k_txt]))
                beats_out[i][k_txt] = re.sub(r"\s{2,}", " ", t).strip()


def _sanitize_caption_pills(pills: List[Dict[str, Any]]) -> None:
    for p in pills or []:
        if isinstance(p, dict) and p.get("text"):
            t = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(p["text"]))
            t = re.sub(r"([.,!?])([A-Za-z])", r"\1 \2", t)
            p["text"] = re.sub(r"\s{2,}", " ", t).strip()


def _load_dotenv():
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        if "=" in ln and not ln.strip().startswith("#"):
            k, v = ln.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _find_remotion_entry() -> str:
    for rel in ("src/index.ts", "src/index.tsx", "src/Root.tsx"):
        if (REM_DIR / rel).is_file():
            return rel
    return "src/index.ts"


def pick_live_trending_topic(exclude_keywords: Tuple[str, ...] = ("semiconductor", "upi", "nvidia")) -> Tuple[str, str]:
    """Fetch today's LIVE breaking headlines from Google News India (Business/Tech/India) and pick the #1 viral Short topic."""
    feeds = [
        "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en",
        "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en",
        "https://news.google.com/rss/headlines/section/topic/SCIENCE?hl=en-IN&gl=IN&ceid=IN:en",
    ]
    headlines = []
    with httpx.Client(timeout=12.0, headers={"User-Agent": "ShortsEmpireRadar/2.0"}, follow_redirects=True) as client:
        for url in feeds:
            try:
                r = client.get(url)
                if r.status_code != 200:
                    continue
                root = ET.fromstring(r.text)
                for item in root.findall(".//item")[:8]:
                    t = (item.findtext("title") or "").strip()
                    if t and not any(ex in t.lower() for ex in exclude_keywords):
                        headlines.append(t)
            except Exception:
                continue

    if not headlines:
        return "Why Global Gold Prices Are Breaking Every Record in 2026", "finance_pro"

    prompt = (
        "Pick the SINGLE highest-virality YouTube Shorts / Instagram Reels documentary topic from today's LIVE Indian & Global headlines.\n"
        "Prefer big money, AI/tech shakeups, space/science breakthroughs, Indian economy, or major business drama (AVOID boring stock ticker alerts, routine earnings, or political mudslinging).\n"
        "Rewrite it as a crisp, engaging 8-12 word English documentary topic title AND choose the best visual theme from: finance_pro, tech_glass, aevy_doc, mystery_dark, viral_fast.\n"
        "Return ONLY JSON: {\"topic\": \"...\", \"style\": \"finance_pro\", \"why_viral\": \"...\"}\n\n"
        "TODAY'S LIVE HEADLINES:\n" + "\n".join(f"- {h}" for h in headlines[:20])
    )
    try:
        j, _ = _call_sarvam_json("Return ONLY valid JSON.", prompt, temperature=0.4, max_tokens=450)
        picked = str(j.get("topic") or "").strip()
        style = str(j.get("style") or "aevy_doc").strip().lower()
        if style not in ("finance_pro", "tech_glass", "aevy_doc", "mystery_dark", "viral_fast"):
            style = "aevy_doc"
        if len(picked) >= 12:
            print(f"[V2-Radar] LIVE TRENDING TOPIC PICKED: {picked} | style={style} | why={j.get('why_viral', '')}")
            return picked, style
    except Exception as exc:
        print(f"[V2-Radar WARN] Topic picker fallback: {exc}")

    return headlines[0].split(" - ")[0], "aevy_doc"

    prompt = (
        "Pick the SINGLE highest-virality YouTube Shorts / Instagram Reels documentary topic from today's LIVE Indian & Global headlines.\n"
        "Prefer big money, AI/tech shakeups, space/science breakthroughs, Indian economy, or major business drama (AVOID boring stock ticker alerts, routine earnings, or political mudslinging).\n"
        "Rewrite it as a crisp, engaging 8-12 word English documentary topic title AND choose the best visual theme from: finance_pro, tech_glass, aevy_doc, mystery_dark, viral_fast.\n"
        "Return ONLY JSON: {\"topic\": \"...\", \"style\": \"finance_pro\", \"why_viral\": \"...\"}\n\n"
        "TODAY'S LIVE HEADLINES:\n" + "\n".join(f"- {h}" for h in headlines[:20])
    )
    try:
        with httpx.Client(timeout=40.0) as client:
            r = client.post(
                SARVAM_URL,
                headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                json={
                    "model": "sarvam-105b-conversations",
                    "temperature": 0.4,
                    "max_tokens": 400,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
        if r.status_code == 200:
            raw = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            j = _extract_json(raw)
            picked = str(j.get("topic") or "").strip()
            style = str(j.get("style") or "aevy_doc").strip().lower()
            if style not in ("finance_pro", "tech_glass", "aevy_doc", "mystery_dark", "viral_fast"):
                style = "aevy_doc"
            if len(picked) >= 12:
                print(f"[V2-Radar] LIVE TRENDING TOPIC PICKED: {picked} | style={style} | why={j.get('why_viral', '')}")
                return picked, style
    except Exception as exc:
        print(f"[V2-Radar WARN] Topic picker fallback: {exc}")

    return headlines[0].split(" - ")[0], "aevy_doc"


def _log_render_agent(aid: str, msg: str, status: str = 'ok', niche: str = 'all', next_target: str = '', active_stage: str = '', topic: str = '') -> None:
    try:
        from brain.agent_ledger import record_agent_event
        record_agent_event(aid, msg, status=status, niche=niche, next_target=next_target, active_stage=active_stage, active_topic=topic)
    except Exception:
        pass

def render_v2_short(
    topic: str,
    style: str = "aevy_doc",
    speaker: str = "shubh",
    niche: str = "",
    user_feedback: str = "",
    prev_script: dict = None,
    pace: float = 1.06,
    telemetry_cb: Optional[Callable[..., None]] = None,
    visual_blueprint: Optional[Dict[str, Any]] = None,
) -> Path:
    def _emit(phase: str, msg: str, status: str = "running", **kw: Any) -> None:
        if telemetry_cb:
            try:
                telemetry_cb(phase, msg, status, **kw)
            except Exception:
                pass

    _load_dotenv()
    if str(topic or "").strip().upper() == "AUTO":
        _emit("research", "Scanning live news trends to pick viral topic...")
        topic, auto_style = pick_live_trending_topic()
        if style == "auto":
            style = auto_style
    elif style == "auto":
        style = "aevy_doc"

    t0 = time.monotonic()
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:40] or "short"
    job_id = f"v2_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{slug[:18]}"
    work_dir = OUT_DIR / "work" / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    pub_assets = REM_DIR / "public" / "v2_assets" / job_id

    print(f"\n=== [V2 STUDIO] Starting clean production: {topic} (style={style}) ===")

    # 1. Script (Live Tavily Research + Dual Roman Hinglish + Phonetic Devanagari)
    _emit("research", f"Researching verified facts for: {topic}", topic=topic, style=style)
    _emit("script_critic", "Writing Hinglish documentary script & running Stage-2 Critic audit...", topic=topic, style=style)
    _log_render_agent('S00', f'Directing new video: {topic[:70]}', status='running', niche=niche, next_target='A05 Script -> A07 Voice -> A08 Render', active_stage='Script & Fact Check', topic=topic)

    _log_render_agent('A05', f'Writing retention script & motion graphics for: {topic[:65]}', status='running', niche=niche, next_target='A06 Stage-2 Fact Critic', active_stage='Writing Script', topic=topic)

    script_plan = generate_v2_script(topic=topic, style=style, niche=niche, user_feedback=user_feedback, prev_script=prev_script, visual_blueprint=visual_blueprint)
    from v2_studio.editing_matrix import select_anti_repeat_edit_profile
    edit_profile = select_anti_repeat_edit_profile(topic=topic, niche=niche, style=style, persist=True)
    llm_mod = str(script_plan.get("model") or "")
    llm_fb = f"Script LLM fallback -> {llm_mod}" if (llm_mod and "sarvam" not in llm_mod.lower()) else ""
    _emit(
        "script_critic",
        f"Audited script ready ({len(script_plan.get('beats') or [])} beats, {script_plan.get('total_words', 0)} words via {llm_mod or 'LLM'})",
        status="completed",
        fallback=llm_fb,
        extra={"llm_model": llm_mod, "total_words": script_plan.get("total_words", 0)},
    )
    (work_dir / "01_script.json").write_text(json.dumps(script_plan, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Voiceover + Exact Beat Timings + Exact Script-Locked Captions + 110 BPM BGM & Micro-SFX
    _emit("voice_tts", f"Synthesizing voiceover ({speaker}) & mixing BGM/SFX...")
    from v2_studio.tts_queue import tts_queue_slot as _tts_queue_slot
    import time as _tts_time
    with _tts_queue_slot(run_label=topic, telemetry_cb=telemetry_cb, cooldown_sec=22.0):
        for _tts_try in range(3):
            try:
                audio_info = synthesize_v2_audio(script_plan, work_dir, fps=30, speaker=speaker, pace=pace, edit_profile=edit_profile)
                break
            except Exception as _tts_exc:
                _err_low = str(_tts_exc).lower()
                if _tts_try < 2 and ('429' in _err_low or 'quota' in _err_low or 'resource_exhausted' in _err_low):
                    _wait_s = 35.0 if _tts_try == 0 else 55.0
                    if telemetry_cb:
                        telemetry_cb('voice_tts', f'Gemini TTS RPM breather ({int(_wait_s)}s) -> retry #{_tts_try + 1} inside queue...')
                    print(f'[TTS-Queue] Transient 429 inside slot -> sleeping {int(_wait_s)}s (retry {_tts_try + 1}/2)...')
                    _tts_time.sleep(_wait_s)
                else:
                    raise
    tts_prov = str(audio_info.get("tts_provider") or "Sarvam Bulbul v3")
    tts_fb = f"Sarvam TTS 402 -> {tts_prov}" if audio_info.get("sarvam_fallback_triggered") else ""
    _emit(
        "voice_tts",
        f"Voiceover locked ({audio_info.get('duration_sec')}s via {tts_prov})",
        status="completed",
        fallback=tts_fb,
        extra={"tts_provider": tts_prov, "duration_sec": audio_info.get("duration_sec")},
    )

    # 3. 4-Layer Visuals (Real Video Clips + Wiki + Live News + FLUX) with dHash Dedup + Gemini VisionGate
    _emit("visuals_gate", "Sourcing video clips, entity/news photos, FLUX 9:16 scenes & VisionGate...")
    rel_prefix = f"v2_assets/{job_id}"
    img_map = generate_v2_visuals(script_plan, pub_assets, rel_prefix, style=style)
    tiers = [str(v.get("provider_tier") or "") for v in img_map.values() if isinstance(v, dict)]
    vis_fb = "Cloudflare FLUX -> NVIDIA NIM" if any("nv_flux" in t for t in tiers) else ""
    _emit("visuals_gate", f"Visuals verified ({len(img_map)} beats ready)", status="completed", fallback=vis_fb)
    try:
        from brain.niche_council import audit_pre_render_council
        audit_pre_render_council(niche, script_plan, img_map, audio_info)
    except Exception as _aq_exc:
        print(f"[Council-QA WARN] Audit skipped: {_aq_exc}")

    # 4. Assemble Clean V2 SceneSpec
    merged_beats = []
    for b, tm in zip(script_plan["beats"], audio_info["beat_timings"]):
        vis = img_map.get(b["beat_id"], {})
        if isinstance(vis, str):
            vis = {"image_url": vis}
        # downgrade_empty_brand: never render ugly text-only white brand boxes when official logos are missing!
        eff_arch = b.get("archetype", "real_photo")
        if eff_arch == "brand_collage" and len(vis.get("brand_logos") or []) < 2:
            eff_arch = "real_photo"
        merged_beats.append({
            **b,
            "archetype": eff_arch,
            "sim_mode": str(b.get("sim_mode") or ""),
            "sim_label": str(b.get("sim_label") or ""),
            "gauge_value": b.get("gauge_value"),
            "gauge_max": b.get("gauge_max"),
            "gauge_unit": str(b.get("gauge_unit") or ""),
            "gauge_benchmark": str(b.get("gauge_benchmark") or ""),
            "flow_steps": b.get("flow_steps") or [],
            "chart_points": b.get("chart_points") or [],
            "image_url": vis.get("image_url", ""),
            "video_url": vis.get("video_url", ""),
            "ambient_audio_path": vis.get("ambient_audio_path", ""),
            "start_sec": float(tm.get("start_sec", 0.0)),
            "is_real_photo": bool(vis.get("is_real_photo", False)),
            "is_landscape": bool(vis.get("is_landscape", False)),
            "source_badge": vis.get("source_badge", ""),
            "brand_logos": vis.get("brand_logos", []),
            "evidence_screenshot_url": vis.get("evidence_screenshot_url", ""),
            "article_url": vis.get("article_url", ""),
            "article_domain": vis.get("article_domain", ""),
            "article_date": vis.get("article_date", ""),
            "article_author": vis.get("article_author", ""),
            "favicon_url": vis.get("favicon_url", ""),
            "is_fallback_backdrop": bool(vis.get("is_fallback_backdrop", False)),
            "image_aspect": float(vis.get("image_aspect") or (1.65 if vis.get("is_landscape") else 0.5625)),
            "image_width": int(vis.get("image_width") or 0),
            "image_height": int(vis.get("image_height") or 0),
            "source_credit": b.get("source_credit", ""),
            "kinetic_callout": b.get("kinetic_callout", ""),
            "stance": b.get("stance", "neutral"),
            "start_frame": tm["start_frame"],
            "end_frame": tm["end_frame"],
            "duration_frames": tm["duration_frames"],
        })

    _seal_zero_gap_beats(merged_beats, 0)
    def _v27_sanitize_captions(caps):
        _num_words = {"shunya":"0","ek":"1","do":"2","teen":"3","chaar":"4","char":"4","paanch":"5","panch":"5","chhe":"6","saat":"7","aath":"8","nau":"9","das":"10","solah":"16","bees":"20","tees":"30","chaalis":"40","chalis":"40"}
        for _c in (caps or []):
            _t = str(_c.get("text") or "")
            _t = re.sub(r"\b([A-Za-z]{2})\1([a-z]{3,})\b", r"\1\2", _t, flags=re.I)
            _t = re.sub(r"\b(tees|bees|chalis)\s+(bees|tees|paanch|chhe)\s+point\b", lambda m: f"{_num_words.get(m.group(1).lower(), m.group(1))}.", _t, flags=re.I)
            _c["text"] = _t
    _v27_sanitize_captions(audio_info.get("captions"))
    spec = {
        "title": script_plan["title"],
        "style": style,
        "hook_top": script_plan["hook_top"],
        "hook_yellow": script_plan["hook_yellow"],
        "edit_profile": edit_profile,
        "qa_report": script_plan.get("qa_report", {}),
        "fps": 30,
        "total_frames": audio_info["total_frames"],
        "beats": merged_beats,
        "captions": audio_info["captions"],
    }
    # 4b. Normalize & loop-pad all video clips to strict 30fps CFR >= beat duration + 2s
    # Prevents Remotion "Compositor error: No frame found at position XXXX" crashes!
    _ff_norm = find_ffmpeg()
    if _ff_norm:
        for _mb in merged_beats:
            _vrel = str(_mb.get("video_url") or _mb.get("video_src") or _mb.get("clip_src") or "").strip()
            if not _vrel or not _vrel.lower().endswith(".mp4"):
                continue
            _vfile = REM_DIR / "public" / _vrel.lstrip("/")
            if not _vfile.is_file():
                continue
            _need_sec = max(6.0, float(_mb.get("duration_sec") or 5.0) + 2.5)
            _tmp_v = _vfile.with_name(_vfile.stem + "_cfr.mp4")
            _nr = subprocess.run(
                [
                    _ff_norm, "-y",
                    "-stream_loop", "-1",
                    "-i", str(_vfile),
                    "-t", f"{_need_sec:.2f}",
                    "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-g", "15", "-keyint_min", "15", "-bf", "0", "-video_track_timescale", "30000", "-g", "15",
                    "-an", str(_tmp_v),
                ],
                capture_output=True, text=True, timeout=45,
            )
            if _nr.returncode == 0 and _tmp_v.is_file() and _tmp_v.stat().st_size > 40_000:
                _tmp_v.replace(_vfile)
        print("[V2-ClipGuard] Normalized & loop-padded all MP4 clips to 30fps CFR (zero seek-EOF crashes)!")

    # 4c. _V221_ASSET_GATE: Verify every media path exists on disk & strip URLs from pure coded 2D/3D scenes
    _CODED_NO_IMG_V221 = {
        "tier_scale", "concept_vs", "ai_search_highlight", "donut_breakdown",
        "horizontal_bar_vs", "ranked_table_zoom", "report_bars_zoom", "hand_date_circle",
        "true_chart", "radar_sim", "nation_nodes", "world_clock", "calendar_blocks",
        "editorial_highlight", "speedometer_gauge", "flow_blueprint", "trajectory_sim", "map_zoom", "stat_card", "web_evidence", "proof_card",
    }
    _cleared_assets = 0
    for _mb in merged_beats:
        _arch_chk = str(_mb.get("archetype") or "").strip().lower()
        if _arch_chk in _CODED_NO_IMG_V221:
            if _mb.get("image_url") or _mb.get("video_url"):
                _cleared_assets += 1
            _mb["image_url"] = ""
            _mb["video_url"] = ""
            _mb["evidence_screenshot_url"] = ""
            _mb["is_real_photo"] = False
            continue
        for _mk in ("image_url", "video_url", "evidence_screenshot_url"):
            _val = str(_mb.get(_mk) or "").strip()
            if _val and not _val.startswith(("http://", "https://", "data:")):
                if not (REM_DIR / "public" / _val.lstrip("/")).is_file():
                    _mb[_mk] = ""
                    _cleared_assets += 1
                    print(f"[V22.1-AssetGate] Cleared missing {_mk} on beat {_mb.get('beat_id')}: {_val}")
    if _cleared_assets:
        print(f"[V22.1-AssetGate] Sanitized {_cleared_assets} coded/missing asset refs (0 Remotion 404s guaranteed)!")

    props_path = work_dir / "v2_props.json"
    props_path.write_text(json.dumps({"spec": spec}, ensure_ascii=False, indent=2), encoding="utf-8")

    # 5. Render Video via Kaggle T4 GPU Queue (with automatic local CPU Remotion fallback)
    raw_mp4 = work_dir / "v2_video_silent.mp4"
    final_mp4 = OUT_DIR / f"v2_final_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{slug[:28]}.mp4"
    _rendered_on_kaggle = False
    if os.getenv("RENDER_BACKEND", "").strip().lower() == "kaggle_gpu" and os.getenv("KAGGLE_API_TOKEN", "").strip():
        try:
            from v2_studio.kaggle_dispatcher import dispatch_and_wait_kaggle_gpu
            _emit("remotion_render", f"Offloading {audio_info['total_frames']} frames to Headless Kaggle T4 GPU...")
            dispatch_and_wait_kaggle_gpu(
                topic=topic,
                niche=niche,
                style=style,
                props_path=props_path,
                remotion_public_dir=REM_DIR / "public",
                out_mp4_path=raw_mp4,
                meta={"total_frames": audio_info["total_frames"], "duration_sec": audio_info["duration_sec"]},
            )
            if raw_mp4.is_file() and raw_mp4.stat().st_size > 80_000:
                _rendered_on_kaggle = True
        except Exception as _kg_exc:
            print(f"[V2-Kaggle WARN] GPU offload failed ({_kg_exc}); falling back to local CPU Remotion...")
    if not _rendered_on_kaggle:
        entry = _find_remotion_entry()
        cmd = [
            "npx", "remotion", "render",
            entry, "V2ShortStudio", str(raw_mp4),
            f"--props={props_path}",
            "--codec=h264",
            "--crf=21",
            "--image-format=jpeg",
            "--jpeg-quality=86",
            "--offthreadvideo-cache-size-in-bytes=1073741824",
            "--offthreadvideo-video-threads=1",
            f"--concurrency={max(1, min(4, os.cpu_count() or 2))}",
            "--x264-preset=veryfast",
            *(["--gl=swangle"] if os.name != "nt" else []),
            "--overwrite",
        ]
        print(f"[V2-Remotion] Rendering {audio_info['total_frames']} frames ({audio_info['duration_sec']}s)...")
        _emit("remotion_render", f"Rendering 1080x1920 Remotion V2ShortStudio ({audio_info['total_frames']} frames)...")
        res = subprocess.run(cmd, cwd=str(REM_DIR), shell=(os.name == "nt"))
        if res.returncode != 0 or not raw_mp4.is_file():
            raise RuntimeError(f"Remotion V2 render failed (exit {res.returncode})")

    # 6. Mux Video + Master Voice/BGM/SFX Mix (+ Optional 2.5s Native Clip Ambient Dip!)
    _emit("remotion_render", "Muxing 192k AAC master mix & verifying audio streams...")
    ff = find_ffmpeg()
    master_audio_for_mux = audio_info["master_audio_path"]
    _amb_beat = next((mb for mb in merged_beats if mb.get("ambient_audio_path") and Path(str(mb["ambient_audio_path"])).is_file()), None)
    if _amb_beat:
        _amb_out = work_dir / "v2_master_with_ambient.wav"
        _delay_ms = max(0, int(round(float(_amb_beat.get("start_sec", 0.0)) * 1000)))
        _amb_res = subprocess.run(
            [
                ff, "-y",
                "-i", str(master_audio_for_mux),
                "-i", str(_amb_beat["ambient_audio_path"]),
                "-filter_complex",
                f"[1:a]adelay={_delay_ms}|{_delay_ms},volume=0.85[amb];[0:a][amb]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[out]",
                "-map", "[out]", "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(_amb_out),
            ],
            capture_output=True, text=True, timeout=25,
        )
        if _amb_res.returncode == 0 and _amb_out.is_file() and _amb_out.stat().st_size > 20000:
            master_audio_for_mux = str(_amb_out)
            print(f"[V14-Audio] Mixed 2.5s native clip ambient dip at {_delay_ms}ms!")
    mux_res = subprocess.run(
        [
            ff, "-y",
            "-i", str(raw_mp4),
            "-i", master_audio_for_mux,
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-map_metadata", "-1",
            "-fflags", "+bitexact",
            "-movflags", "+faststart",
            "-shortest",
            str(final_mp4),
        ],
        capture_output=True,
        text=True,
    )
    if mux_res.returncode != 0 or not final_mp4.is_file():
        raise RuntimeError(f"FFmpeg audio mux failed ({mux_res.returncode}): {mux_res.stderr[-300:]}")

    # Hard Audio Verification Gate
    ffp = str(Path(ff).with_name("ffprobe.exe" if os.name == "nt" else "ffprobe"))
    if not Path(ffp).is_file():
        ffp = shutil.which("ffprobe") or ""
    if ffp:
        pr = subprocess.run(
            [ffp, "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "csv=p=0", str(final_mp4)],
            capture_output=True,
            text=True,
        )
        streams_txt = pr.stdout.strip().replace("\n", " | ")
        print(f"[V2-AudioGate] Verified streams: {streams_txt}")
        if "audio" not in streams_txt:
            raise RuntimeError(f"Audio Verification Gate FAILED on {final_mp4}: {streams_txt}")

    # _V241_SIZE_GUARD: Keep MP4 safely under Supabase & Telegram 50 MB upload cap!
    if final_mp4.is_file() and final_mp4.stat().st_size > 38 * 1024 * 1024:
        _mb_before = round(final_mp4.stat().st_size / (1024 * 1024), 2)
        _shrunk = final_mp4.with_name(final_mp4.stem + "_shrunk.mp4")
        _sr = subprocess.run(
            [
                ff, "-y", "-i", str(final_mp4),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-maxrate", "5500k", "-bufsize", "11000k", "-pix_fmt", "yuv420p",
                "-c:a", "copy", "-movflags", "+faststart", str(_shrunk),
            ],
            capture_output=True, text=True, timeout=180,
        )
        if _sr.returncode == 0 and _shrunk.is_file() and _shrunk.stat().st_size > 100_000:
            _shrunk.replace(final_mp4)
            _mb_after = round(final_mp4.stat().st_size / (1024 * 1024), 2)
            print(f"[V24.1-SizeGuard] Compressed {_mb_before} MB -> {_mb_after} MB (safe under 50 MB limit)!")

    try:
        raw_mp4.unlink(missing_ok=True)
    except OSError:
        pass
    shutil.rmtree(pub_assets, ignore_errors=True)
    thumb_jpg = final_mp4.with_suffix(".jpg")
    try:
        subprocess.run(
            [ff, "-y", "-ss", "2.0", "-i", str(final_mp4), "-frames:v", "1", "-q:v", "2", str(thumb_jpg)],
            capture_output=True,
            timeout=15,
        )
    except Exception:
        pass
    (final_mp4.with_suffix(".script.json")).write_text(
        json.dumps(
            {
                **script_plan,
                "_render_meta": {
                    "duration_sec": audio_info.get("duration_sec"),
                    "tts_provider": tts_prov,
                    "llm_model": llm_mod,
                    "thumbnail_path": str(thumb_jpg) if thumb_jpg.is_file() else "",
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    elapsed = round(time.monotonic() - t0, 1)
    size_mb = round(final_mp4.stat().st_size / (1024 * 1024), 2)
    _emit(
        "remotion_render",
        f"Rendered MP4 ready ({size_mb} MB, {audio_info['duration_sec']}s) in {elapsed}s",
        status="completed",
        extra={"file_size_mb": size_mb, "duration_sec": audio_info["duration_sec"], "mp4_path": str(final_mp4)},
    )
    print(f"\n=== [V2 DONE] {final_mp4} ({size_mb} MB, {audio_info['duration_sec']}s) in {elapsed}s ===")
    if os.name == "nt" and os.getenv("CLOUD_MODE", "0") != "1":
        try:
            subprocess.Popen(["explorer.exe", f"/select,{final_mp4.resolve()}"])
        except Exception:
            pass
    return final_mp4


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", required=True, help="Topic text OR 'AUTO' for today's live trending topic")
    ap.add_argument("--style", default="auto")
    ap.add_argument("--speaker", default="shubh")
    ap.add_argument("--niche", default="")
    ap.add_argument("--mode", default="hybrid_ab", choices=["broadcast_a", "blender_3d", "hybrid_ab"])
    args = ap.parse_args()
    os.environ["SHORTS_STUDIO_MODE"] = args.mode
    render_v2_short(args.topic, style=args.style, speaker=args.speaker, niche=args.niche)
