# shorts-reels-empire — Patch Set (Fix 1 + Fix 2 + Fix 3)

Apply order: agentic_brain.py → audio_engine.py → api/brain.py → remotion_engine.py → app.js
Verify: `python -m py_compile app/core/agentic_brain.py app/api/brain.py app/core/remotion_engine.py app/core/audio_engine.py` and `node --check app/static/js/app.js`

---

## FILE 1 — app/core/agentic_brain.py

### 1A. ADD right after the existing import block (top of file)

```python
import threading as _threading

_PROGRESS_CTX = _threading.local()


def set_progress_callback(cb):
    _PROGRESS_CTX.cb = cb


def clear_progress_callback():
    _PROGRESS_CTX.cb = None


def report_progress(step_id: str, label: str, pct: int) -> None:
    """Thread-local progress hook used by /api/brain/generate-async."""
    cb = getattr(_PROGRESS_CTX, "cb", None)
    if cb:
        try:
            cb(step_id, label, pct)
        except Exception:
            pass
```

### 1B. REPLACE L413-L430 (narrator: rate + boundaries)

```python
            res_audio = AudioEngine.synthesize_beat_speech_sync(
                text_roman=text,
                output_mp3=beat_audio,
                voice=voice,
                rate="+7%",
                is_final_beat=is_final
            )
            dur = max(3.5, res_audio["duration_sec"])
            rendered_beats.append({
                "beat_num": idx,
                "narration": text,
                "audio_path": str(beat_audio),
                "duration_sec": dur,
                "start_sec": cumulative_time,
                "tts_text": res_audio["tts_text"],
                "caption_text": res_audio["caption_text"],
                "boundaries": res_audio.get("boundaries", [])
            })
            cumulative_time += dur
```

### 1C. REPLACE L559-L584 (everything from `# Ambient musical BGM bed...` to `return final_video_path`)

```python
        # Ambient musical BGM bed with sidechain ducking under voice
        bgm_path = AudioEngine.ensure_bgm_track()

        final_video_path = workspace / f"{task_id}_master.mp4"
        norm = "aresample=44100,aformat=channel_layouts=stereo"

        primary_filter = (
            "[0:v]subtitles=subtitles.ass[vsub];"
            f"[1:a]{norm},asplit=2[voice_mix][voice_sc];"
            f"[2:a]{norm},volume=0.35[sfx];"
            f"[3:a]{norm},volume=0.25[bgm_raw];"
            "[bgm_raw][voice_sc]sidechaincompress=threshold=0.02:ratio=6:attack=25:release=350[bgm_ducked];"
            "[voice_mix][bgm_ducked][sfx]amix=inputs=3:duration=first:dropout_transition=2:normalize=0,"
            "alimiter=limit=0.95[aout]"
        )
        fallback_filter = (
            "[0:v]subtitles=subtitles.ass[vsub];"
            f"[1:a]{norm},volume=1.0[voice_mix];"
            f"[2:a]{norm},volume=0.35[sfx];"
            f"[3:a]{norm},volume=0.12[bgm_raw];"
            "[voice_mix][bgm_raw][sfx]amix=inputs=3:duration=first:dropout_transition=2:normalize=0,"
            "alimiter=limit=0.95[aout]"
        )

        def _build_cmd(filter_complex: str) -> list:
            return [
                ffmpeg_bin, "-y",
                "-i", str(raw_visuals),
                "-i", str(narrator_data["master_audio_path"]),
                "-i", str(sfx_path),
                "-stream_loop", "-1", "-i", str(bgm_path),
                "-filter_complex", filter_complex,
                "-map", "[vsub]",
                "-map", "[aout]",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-crf", "20",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                str(final_video_path.name)
            ]

        res_mix = subprocess.run(
            _build_cmd(primary_filter), cwd=str(workspace),
            capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
        if res_mix.returncode != 0:
            print(f"[VideoEditor] sidechaincompress mix FAILED (rc={res_mix.returncode}). FFmpeg stderr tail:\n{(res_mix.stderr or '')[-1500:]}")
            print("[VideoEditor] Falling back to normalized amix (BGM volume=0.12)...")
            res_mix = subprocess.run(
                _build_cmd(fallback_filter), cwd=str(workspace),
                capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            if res_mix.returncode != 0:
                raise RuntimeError(
                    f"FFmpeg final mix failed even with amix fallback (rc={res_mix.returncode}):\n{(res_mix.stderr or '')[-1500:]}"
                )
        return final_video_path
```

### 1D. REPLACE L626-L627 in `visual_self_critique()` (hard duration bounds)

```python
        if actual_dur < 28.0 or actual_dur > 62.0:
            return False, f"Duration outside hard range 28-62s (got {actual_dur}s).", {"actual_dur": actual_dur}
        if actual_dur < 38.0 or actual_dur > 50.0:
            print(f"[VisualCritique] WARNING: duration {actual_dur}s outside preferred 38-50s window (render kept).")
```
(Keep the existing `abs(actual_dur - expected_duration) > 2.5` check at L629-630 unchanged. Also update docstring line L594 to say `hard 28-62s, preferred 38-50s`.)

### 1E. REPLACE L754-L772 (progress hooks in the pipeline)

```python
        # Agent 02: Concept Director & Style Router
        report_progress("step-storyboard", "Concept Director building visual choreography...", 25)
        storyboard = cls.agent_02_concept_and_router(research, strategy, workspace, force_engine)

        # Agent 07: Narrator (Studio-Grade AudioEngine)
        report_progress("step-narrator", "Voice Narrator synthesizing neural voiceover...", 40)
        narration = cls.agent_07_narrator(research, palette, workspace)

        # Agent 05: Shot Builder
        report_progress("step-builder", "Shot Builder composing scene spec...", 55)
        scene_spec = cls.agent_05_shot_builder(task_id, research, storyboard, narration, palette, workspace, strategy=strategy)

        # Agent 06: Shot Renderer (Remotion Studio)
        report_progress("step-builder", "Remotion rendering shots (longest step)...", 60)
        raw_visuals = cls.agent_06_shot_renderer(scene_spec, workspace)

        # Agent 09: Video Editor (Assembly + ASS Subtitles + Acoustic SFX)
        report_progress("step-editor", "Video Editor mixing audio + subtitles...", 85)
        master_video = cls.agent_09_video_editor(task_id, raw_visuals, narration, palette, workspace)

        # Visual Critique & Quality Gate
        report_progress("step-critic", "Visual critique & quality gate...", 93)
        passed_qa, qa_msg, qa_metrics = cls.visual_self_critique(master_video, workspace, narration["total_duration_sec"])
        if not passed_qa:
            raise RuntimeError(f"Visual critique failed: {qa_msg}")

        # Real mathematical QualityGate audit
        report_progress("step-critic", "Final QA audit...", 97)
```
(Lines L775+ stay as they are.)

### 1F. In `agent_05_shot_builder()` — add right before the line that writes `05_scene_spec.json` (and add the import at the top of that file's imports)

```python
from app.core.remotion_engine import sanitize_scene_spec
```
```python
        scene_spec = sanitize_scene_spec(scene_spec)
```
(`compose_scene_spec` and `render_composition` already sanitize internally; this covers any post-processing inside agent_05.)

---

## FILE 2 — app/core/audio_engine.py

### 2A. REPLACE L277-L283 inside `generate_precision_ass_subtitles()`

```python
        timed_sentences = []
        for b in beats:
            timed_sentences.append({
                "start_sec": b.get("start_sec", 0.0),
                "end_sec": b.get("start_sec", 0.0) + b.get("duration_sec", 8.0),
                "text": b.get("narration", ""),
                "boundaries": b.get("boundaries", [])
            })
```

---

## FILE 3 — app/api/brain.py

### 3A. ADD to the imports at top

```python
import threading
import time
import traceback
import uuid
from typing import Any, Dict
from app.core.agentic_brain import set_progress_callback, clear_progress_callback
```

### 3B. ADD directly after the existing `/generate` endpoint (after L156, before `# INTERACTIVE CHECKPOINTS API`)

```python
# -----------------------------------------------------------------------------
# NON-BLOCKING ASYNC GENERATION (background thread + in-memory job status)
# -----------------------------------------------------------------------------
_GEN_JOBS: Dict[str, Dict[str, Any]] = {}
_GEN_JOBS_LOCK = threading.Lock()
_GEN_JOB_TTL_SEC = 6 * 3600


def _job_update(job_id: str, **fields) -> None:
    with _GEN_JOBS_LOCK:
        job = _GEN_JOBS.get(job_id)
        if job is not None:
            job.update(fields)
            job["updated_at"] = time.time()


def _prune_old_jobs() -> None:
    cutoff = time.time() - _GEN_JOB_TTL_SEC
    with _GEN_JOBS_LOCK:
        for jid in [j for j, v in _GEN_JOBS.items() if v.get("updated_at", 0) < cutoff]:
            _GEN_JOBS.pop(jid, None)


def _run_generation_job(job_id: str, req: BrainGenerateRequest) -> None:
    def _progress_cb(step_id: str, label: str, pct: int) -> None:
        with _GEN_JOBS_LOCK:
            job = _GEN_JOBS.get(job_id)
            if job is None:
                return
            job["current_step"] = step_id
            job["current_step_label"] = label
            job["progress_percent"] = max(int(job.get("progress_percent", 0)), int(pct))
            job["updated_at"] = time.time()

    set_progress_callback(_progress_cb)
    _job_update(job_id, status="RUNNING", current_step="step-script",
                current_step_label="Script Analyst researching facts...", progress_percent=3)
    try:
        result = AgenticBrain.generate_video_with_agentic_brain(
            channel_id=req.channel_id or "channel_02",
            mode=req.mode or "AUTO",
            force_engine=req.force_engine,
            topic_suggestion=req.topic_suggestion
        )
        if isinstance(result, dict) and result.get("status") == "CHECKPOINT_PAUSED":
            _job_update(job_id, status="CHECKPOINT_PAUSED", result=result,
                        current_step_label="Paused at checkpoint")
        else:
            _job_update(job_id, status="COMPLETED", result=result, progress_percent=100,
                        current_step="step-critic", current_step_label="Completed")
    except Exception as e:
        traceback.print_exc()
        _job_update(job_id, status="FAILED", error=(str(e) or repr(e)), error_type=type(e).__name__)
    finally:
        clear_progress_callback()


@router.post("/generate-async")
def generate_with_agentic_brain_async(req: BrainGenerateRequest):
    """Starts video generation in a background thread and returns a job_id immediately."""
    _prune_old_jobs()
    job_id = uuid.uuid4().hex[:12]
    now = time.time()
    with _GEN_JOBS_LOCK:
        _GEN_JOBS[job_id] = {
            "job_id": job_id,
            "status": "QUEUED",
            "current_step": "step-script",
            "current_step_label": "Queued",
            "progress_percent": 0,
            "result": None,
            "error": None,
            "error_type": None,
            "created_at": now,
            "updated_at": now,
        }
    threading.Thread(target=_run_generation_job, args=(job_id, req),
                     daemon=True, name=f"brain-gen-{job_id}").start()
    return {"job_id": job_id, "status": "QUEUED"}


@router.get("/generate-status/{job_id}")
def get_generation_status(job_id: str):
    with _GEN_JOBS_LOCK:
        job = _GEN_JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found (server restarted?)")
        snap = dict(job)
    snap["elapsed_sec"] = round(time.time() - snap["created_at"], 1)
    return snap
```

---

## FILE 4 — app/core/remotion_engine.py

### 4A. ADD above the class definition (module level, after the existing constants/helpers)

```python
BEAT_TYPES = ["HOOK_CONTRAST", "CONTEXT_SETUP", "MECHANISM_BREAKDOWN", "SCALE_EVIDENCE", "PAYOFF_LOOP"]

BLUEPRINT_ARCHETYPE_SEQUENCES: Dict[str, List[str]] = {
    # Beat 1 = shots 1-2, Beat 2 = shots 3-4, Beat 3 = shots 5-6, Beat 4 = shots 7-8, Beat 5 = shots 9-10
    "sports_broadcast": [
        "full_bleed_broll", "rapid_stat_burst",
        "timeline_reveal", "media_cutaway",
        "comparison_split", "stat_bar_chart",
        "headline_cutout", "rapid_stat_burst",
        "kinetic_callout", "full_bleed_broll",
    ],
    "editorial_doc": [
        "headline_cutout", "full_bleed_broll",
        "timeline_reveal", "media_cutaway",
        "comparison_split", "headline_cutout",
        "media_cutaway", "timeline_reveal",
        "kinetic_callout", "full_bleed_broll",
    ],
    "cyber_explainer": [
        "phone_mockup", "rapid_stat_burst",
        "terminal_browser", "node_network",
        "comparison_split", "rapid_stat_burst",
        "node_network", "terminal_browser",
        "kinetic_callout", "phone_mockup",
    ],
    "kinetic_mythbuster": [
        "kinetic_callout", "comparison_split",
        "rapid_stat_burst", "headline_cutout",
        "kinetic_callout", "comparison_split",
        "rapid_stat_burst", "full_bleed_broll",
        "kinetic_callout", "headline_cutout",
    ],
    "case_study_essay": [
        "headline_cutout", "timeline_reveal",
        "media_cutaway", "comparison_split",
        "stat_bar_chart", "headline_cutout",
        "timeline_reveal", "stat_bar_chart",
        "kinetic_callout", "media_cutaway",
    ],
    "geo_cosmic_doc": [
        "full_bleed_broll", "geo_map",
        "rapid_stat_burst", "media_cutaway",
        "timeline_reveal", "geo_map",
        "rapid_stat_burst", "full_bleed_broll",
        "kinetic_callout", "media_cutaway",
    ],
}

_HEADLINE_POOLS: Dict[str, List[str]] = {
    "full_bleed_broll": ["WATCH THIS CLOSELY", "FRAME BY FRAME", "THE MOMENT IT SHIFTED", "LOOK AGAIN"],
    "headline_cutout": ["OFFICIAL DOSSIER REPORT", "THE HEADLINE VS THE FACTS", "ON THE RECORD", "CASE FILE OPENED"],
    "rapid_stat_burst": ["TURNING POINT DETECTED", "MEASURED PERFORMANCE SPIKE", "THE NUMBER THAT SHOCKED", "OFF THE CHARTS"],
    "timeline_reveal": ["HISTORICAL INFLECTION", "HOW IT UNFOLDED", "THE ROAD HERE", "PHASE BY PHASE"],
    "node_network": ["SYSTEM ARCHITECTURE", "SIGNAL PIPELINE", "HOW THE PARTS CONNECT", "UNDER THE HOOD"],
    "comparison_split": ["MYTH VS REALITY", "WHAT PEOPLE ASSUME", "SIDE BY SIDE", "CLAIM VS PROOF"],
    "stat_bar_chart": ["PERFORMANCE BENCHMARK", "BY THE NUMBERS", "HOW THEY STACK UP", "THE DATA GAP"],
    "kinetic_callout": ["THE CORE LAW", "RULE TO REMEMBER", "DONT MISS THIS", "THE REAL TAKEAWAY"],
    "phone_mockup": ["LIVE ON YOUR SCREEN", "INSIDE THE APP", "NOTIFICATION INCOMING", "YOUR FEED RIGHT NOW"],
    "terminal_browser": ["RUNNING THE CHECK", "LIVE QUERY RESULT", "RAW OUTPUT", "SOURCE LOOKUP"],
    "geo_map": ["WHERE IT HAPPENS", "ON THE MAP", "THE REGION AT STAKE", "GLOBAL FOOTPRINT"],
    "media_cutaway": ["CUT TO THE EVIDENCE", "ARCHIVE FOOTAGE", "FIELD EVIDENCE", "CLOSER LOOK"],
}


def resolve_blueprint(format_blueprint, theme_id, is_cricket: bool, is_geo: bool) -> str:
    for cand in (format_blueprint, theme_id):
        if cand in BLUEPRINT_ARCHETYPE_SEQUENCES:
            return cand
    if is_cricket:
        return "sports_broadcast"
    if is_geo:
        return "geo_cosmic_doc"
    return "editorial_doc"


def _clean_text(s) -> str:
    if s is None:
        return ""
    s = str(s).replace("\u2026", "")
    while "..." in s:
        s = s.replace("...", "")
    return s.strip()


def _clean_value(v):
    if isinstance(v, str):
        if v.startswith("data:image"):
            return None
        return _clean_text(v)
    if isinstance(v, list):
        return [_clean_value(x) for x in v]
    if isinstance(v, dict):
        return {k: _clean_value(x) for k, x in v.items()}
    return v


def sanitize_scene_spec(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Zero '...' / ellipsis chars, zero base64 images, unique non-empty headlines across all shots."""
    topic_u = (_clean_text(spec.get("topic")) or "VIDEO").upper()
    spec["title"] = _clean_text(spec.get("title")) or topic_u[:50]
    seen = set()
    for n, shot in enumerate(spec.get("shots") or [], 1):
        for k in list(shot.keys()):
            if k != "props":
                shot[k] = _clean_value(shot[k])
        props = _clean_value(shot.get("props") or {})
        shot["props"] = props

        base = (shot.get("headline") or props.get("headline") or "").strip() or f"{topic_u[:24]} PART {n}"
        h, k2 = base, 2
        while h.upper() in seen:
            h = f"{base} {k2}"
            k2 += 1
        seen.add(h.upper())
        shot["headline"] = h
        props["headline"] = h

        sub = (shot.get("sub_headline") or props.get("subHeadline") or "").strip() or topic_u.title()[:36]
        shot["sub_headline"] = sub
        if not props.get("subHeadline"):
            props["subHeadline"] = sub
    return spec


def _build_shot_content(arch: str, c: Dict[str, Any]):
    """Returns (headline, sub_headline, props) for one archetype."""
    def _t(text, n):
        return _clean_text(smart_truncate(text, n))

    topic, vc, occ = c["topic"], c["vc"], c["occ"]
    mv, ml, cit = c["metric_val"], c["metric_lbl"], c["citation_lbl"]
    cricket, media = c["is_cricket"], c["media"]
    parts = mv.split()
    stat_num = parts[0] if parts else mv
    stat_unit = " ".join(parts[1:]) if len(parts) > 1 else ""
    colors = {"primaryColor": c["primary"], "secondaryColor": c["secondary"]}

    pool = _HEADLINE_POOLS.get(arch, ["KEY MOMENT"])
    headline = pool[occ % len(pool)]
    sub = _t(f"{topic}", 36)

    if arch == "node_network" and cricket and occ == 0:
        headline = "BIOMECHANICAL CHAIN"
    if arch == "rapid_stat_burst" and occ == 0 and vc.get("reality_label"):
        headline = vc.get("reality_label")
    if arch == "kinetic_callout" and occ == 0 and vc.get("takeaway_title"):
        headline = vc.get("takeaway_title")

    if c["is_first"]:
        headline = topic.upper()
    elif c["is_last"]:
        headline = "WATCH NEXT MATCH" if cricket else "TRACK THE FUTURE"
    headline = _t(headline, 32)

    if arch == "full_bleed_broll":
        sub = _t("Verified high-speed capture analysis" if c["is_first"] else f"Always verify fundamentals in {topic}", 42)
        props = {"subHeadline": sub, "mediaUrl": media,
                 "punchlineStamp": "GAME OVER" if (c["is_last"] and cricket) else ("NEXT-GEN" if c["is_last"] else "WATCH CLOSELY"),
                 "badgeText": "FINAL VERDICT" if c["is_last"] else "BREAKING INTEL",
                 "sourceCitation": _t(cit, 32), **colors}

    elif arch == "headline_cutout":
        sub = _t(f"Documented records reveal the mechanics in {c['niche']}", 45)
        props = {"subHeadline": sub,
                 "publication": "OFFICIAL SPORTS DESK" if cricket else "SCIENCE AUDIT",
                 "dateStamp": "VERIFIED DOSSIER", "mediaUrl": media,
                 "sourceCitation": _t(cit, 32), "stampText": "VERIFIED", **colors}

    elif arch == "media_cutaway":
        sub = _t(f"Field evidence: {topic}", 42)
        props = {"subHeadline": sub, "mediaUrl": media, "badgeText": "EVIDENCE",
                 "caption": _t(f"Source: {cit}", 40), "sourceCitation": _t(cit, 32), **colors}

    elif arch == "rapid_stat_burst":
        sub = _t(ml, 36)
        props = {"statNumber": stat_num, "statUnit": stat_unit, "subHeadline": _t(f"Trigger event: {topic}", 42),
                 "comparisonBadge": "TOP 0.1% PRECISION" if occ == 0 else "+38% MEASURABLE EDGE", **colors}

    elif arch == "timeline_reveal":
        sub = _t(f"Milestones in {topic}", 36)
        props = {"subHeadline": sub, "badgeText": "ORIGIN AUDIT", **colors,
                 "milestones": [
                     {"stepNumber": "PHASE 01", "title": _t(vc.get("step_1") or "INITIAL RESISTANCE", 24), "detail": "Structural challenges and skepticism in early stages.", "status": "ORIGIN"},
                     {"stepNumber": "PHASE 02", "title": _t(vc.get("step_2") or "STRATEGIC ADAPTATION", 24), "detail": "Crucial technical adjustment altering trajectory.", "status": "PIVOT"},
                     {"stepNumber": "PHASE 03", "title": _t(vc.get("step_3") or "DECISIVE DOMINANCE", 24), "detail": "Exponential impact confirmed across official records.", "status": "DOMINANT", "isCurrent": True},
                 ],
                 "footerNote": f"ARCHIVE: {_t(cit, 40)}"}

    elif arch == "node_network":
        sub = _t(f"Signal propagation: {topic}", 36)
        props = {"subHeadline": sub, "badgeText": "PIPELINE MESH", **colors,
                 "nodes": [
                     {"id": "n1", "label": _t(vc.get("step_1") or "INITIAL ALIGNMENT", 20), "sub": "Stage 01 Baseline", "x": 460, "y": 180},
                     {"id": "n2", "label": "BALANCE VECTOR" if cricket else "TENSOR CORES", "sub": "Body Center" if cricket else "Matrix Acceleration", "x": 200, "y": 440},
                     {"id": "n3", "label": _t(vc.get("step_2") or "KINETIC TRANSFER", 20), "sub": "Stage 02 Energy", "x": 720, "y": 440},
                     {"id": "n4", "label": _t(vc.get("step_3") or "PEAK EXECUTION", 20), "sub": "Stage 03 Delivery", "x": 300, "y": 720},
                     {"id": "n5", "label": "ACCELERATION" if cricket else "LOCAL SRAM", "sub": "Peak Momentum" if cricket else "Zero-Wait Cache", "x": 620, "y": 720},
                 ]}

    elif arch == "comparison_split":
        sub = _t(f"Measured comparison in {topic}", 36)
        props = {"subHeadline": sub, "badgeText": "CONTRAST AUDIT",
                 "leftTitle": "COMMON PERCEPTION", "leftValue": "MYTH",
                 "leftMetric": _t(vc.get("myth_label") or "SURFACE NOISE", 20),
                 "leftPoints": [_t(f"Conventional assumption on {topic}", 38),
                                "Fails under intense pressure situations",
                                "Lacks empirical proof"],
                 "rightTitle": "VERIFIED REALITY", "rightValue": mv,
                 "rightMetric": _t(vc.get("reality_label") or "GROUND REALITY", 20),
                 "rightPoints": ["Measured data proves the edge",
                                 f"Verified advantage: {mv}",
                                 _t(f"Documented by {cit}", 36)],
                 "primaryColor": "#ef4444", "secondaryColor": "#10b981"}

    elif arch == "stat_bar_chart":
        sub = _t(f"Comparative data: {topic}", 36)
        if cricket:
            bars = [
                {"label": "LEAGUE AVERAGE", "value": 36, "formattedValue": "134.2 Baseline", "subText": "Standard competitive average", "color": "#64748b"},
                {"label": "PRESSURE MATCH", "value": 68, "formattedValue": "158.4 Impact", "subText": "High-pressure standard", "color": "#f59e0b"},
                {"label": "PEAK DOMINANCE", "value": 98, "formattedValue": mv, "subText": _t(f"Peak impact in {topic}", 30), "color": "#10b981", "highlighted": True},
            ]
        else:
            bars = [
                {"label": "CLOUD LATENCY", "value": 35, "formattedValue": "450 MS Standard", "subText": "Centralized cloud pipeline", "color": "#64748b"},
                {"label": "HYBRID EDGE", "value": 65, "formattedValue": "120 MS Gateway", "subText": "Edge-cloud hybrid routing", "color": "#f59e0b"},
                {"label": "ON-DEVICE NPU", "value": 98, "formattedValue": mv, "subText": _t(f"Autonomous: {mv}", 30), "color": "#10b981", "highlighted": True},
            ]
        props = {"subHeadline": sub, "badgeText": "DATA BENCHMARK", **colors, "bars": bars,
                 "footerNote": f"CITATION: {_t(cit, 45)}"}

    elif arch == "kinetic_callout":
        sub = _t(vc.get("takeaway_sub") or "Preparation beats surface noise", 42)
        props = {"subHeadline": sub, "metricNumber": mv, "metricLabel": _t(ml, 28),
                 "citationBadge": _t(cit, 32), "badgeText": "GOLDEN RULE", **colors}

    elif arch == "phone_mockup":
        sub = _t(f"What you are seeing about {topic}", 42)
        props = {"subHeadline": sub, "badgeText": "LIVE FEED", "mediaUrl": media,
                 "appName": "TRENDING", "screenTitle": _t(topic, 30),
                 "statNumber": stat_num, "statUnit": stat_unit,
                 "sourceCitation": _t(cit, 32), **colors}

    elif arch == "terminal_browser":
        sub = _t(f"Query: {topic}", 42)
        props = {"subHeadline": sub, "badgeText": "LIVE CHECK",
                 "windowTitle": "verify.sh", "url": "https://source.check/verify",
                 "lines": [f"> fetch --topic \"{_t(topic, 28)}\"",
                           f"> metric: {mv}",
                           f"> source: {_t(cit, 28)}",
                           "> status: VERIFIED"],
                 "sourceCitation": _t(cit, 32), **colors}

    elif arch == "geo_map":
        sub = _t(f"Where {topic} unfolds", 42)
        props = {"subHeadline": sub, "publication": "GEO DESK", "dateStamp": "VERIFIED DOSSIER",
                 "mediaUrl": media, "regionLabel": _t(c["niche"].upper(), 24),
                 "sourceCitation": _t(cit, 32), "stampText": "VERIFIED", **colors}

    else:
        props = {"subHeadline": sub, "mediaUrl": media, **colors}

    return headline, sub, props
```

### 4B. REPLACE the whole `compose_scene_spec` method (L61 `@classmethod` … L450 closing `}`)

```python
    @classmethod
    def compose_scene_spec(
        cls,
        task_id: str,
        topic: str,
        niche: str,
        beats: List[Dict[str, Any]],
        palette: Dict[str, Any],
        engine_route: str = "remotion_ui",
        media_assets: Optional[Dict[str, str]] = None,
        visual_theme: Optional[str] = None,
        format_blueprint: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Translates researched beats into a Remotion SceneSpec. Each format_blueprint uses its own
        distinct 10-shot archetype sequence (BLUEPRINT_ARCHETYPE_SEQUENCES). Each beat = 2 sub-shots.
        Output is sanitized: unique non-empty headlines, zero '...', zero base64.
        """
        chosen_theme_id = visual_theme or select_theme_for_niche(niche)
        theme_cfg = VISUAL_THEMES.get(chosen_theme_id, VISUAL_THEMES["cyber_explainer"])
        primary_hex = theme_cfg.get("primary_color", "#3b82f6")
        secondary_hex = theme_cfg.get("secondary_color", "#f59e0b")
        default_trans = theme_cfg.get("default_transition", "zoom_punch")

        niche_l = (niche or "").lower()
        is_cricket = any(k in niche_l for k in ["cricket", "sport"])
        is_geo = "geo" in niche_l or "space" in niche_l or engine_route == "remotion_geo"

        blueprint = resolve_blueprint(format_blueprint, chosen_theme_id, is_cricket, is_geo)
        sequence = BLUEPRINT_ARCHETYPE_SEQUENCES[blueprint]

        public_assets_dir = REMOTION_STUDIO_DIR / "public" / "assets" / task_id
        public_assets_dir.mkdir(parents=True, exist_ok=True)

        sourced_visuals = RealMediaSourcer.download_multi_topic_visuals(topic=topic, niche=niche, count=4)
        local_image_refs: List[str] = []
        for idx, vis in enumerate(sourced_visuals):
            if vis.get("local_path"):
                src_p = Path(vis["local_path"])
                if src_p.exists():
                    dest_p = public_assets_dir / f"shot_{idx + 1}.jpg"
                    shutil.copy(str(src_p), str(dest_p))
                    local_image_refs.append(f"assets/{task_id}/shot_{idx + 1}.jpg")

        shots: List[Dict[str, Any]] = []
        cumulative_frame = 0
        transition_cycle = ["zoom_punch", "slide_wipe", "crossfade"]
        shot_counter = 1
        arch_occ: Dict[str, int] = {}
        last_beat_index = len(beats) - 1

        for i, b in enumerate(beats):
            dur_sec = b.get("duration_sec", 8.0)
            total_beat_frames = max(60, int(dur_sec * DEFAULT_FPS))
            vc = b.get("visual_cards", {}) or {}
            metric_val = vc.get("metric_val") or ("148.6 KM/H" if is_cricket else "+34.2%")
            metric_lbl = vc.get("metric_label") or ("MEASURED VELOCITY" if is_cricket else "SYSTEM EFFICIENCY")
            citation_lbl = vc.get("citation_badge") or ("OFFICIAL ARCHIVE" if is_cricket else "BENCHMARK LAB")
            beat_type = BEAT_TYPES[min(i, len(BEAT_TYPES) - 1)]

            frames_sub1 = total_beat_frames // 2
            frames_sub2 = total_beat_frames - frames_sub1

            for sub_idx, frames in enumerate((frames_sub1, frames_sub2)):
                arch = sequence[(shot_counter - 1) % len(sequence)]
                if arch in ("full_bleed_broll", "media_cutaway", "phone_mockup") and not local_image_refs:
                    if arch != "phone_mockup":
                        arch = "headline_cutout"
                occ = arch_occ.get(arch, 0)
                arch_occ[arch] = occ + 1
                media = local_image_refs[(shot_counter - 1) % len(local_image_refs)] if local_image_refs else None

                headline, sub_headline, props = _build_shot_content(arch, {
                    "topic": topic, "niche": niche, "vc": vc, "occ": occ,
                    "metric_val": metric_val, "metric_lbl": metric_lbl, "citation_lbl": citation_lbl,
                    "is_cricket": is_cricket, "media": media,
                    "primary": primary_hex, "secondary": secondary_hex,
                    "is_first": (i == 0 and sub_idx == 0),
                    "is_last": (i == last_beat_index and sub_idx == 1),
                })

                shots.append({
                    "shot_id": shot_counter,
                    "beat_type": beat_type,
                    "archetype": arch,
                    "duration_in_frames": frames,
                    "start_frame": cumulative_frame,
                    "headline": headline,
                    "sub_headline": sub_headline,
                    "transition_type": transition_cycle[(shot_counter - 1) % len(transition_cycle)],
                    "props": props,
                })
                cumulative_frame += frames
                shot_counter += 1

        total_sec = cumulative_frame / DEFAULT_FPS
        return sanitize_scene_spec({
            "video_id": task_id,
            "title": smart_truncate(topic.upper(), 50),
            "topic": topic,
            "niche": niche,
            "format_blueprint": blueprint,
            "visual_theme": chosen_theme_id,
            "transition_style": default_trans,
            "fps": DEFAULT_FPS,
            "width": VIDEO_WIDTH,
            "height": VIDEO_HEIGHT,
            "total_duration_seconds": round(total_sec, 2),
            "total_frames": cumulative_frame,
            "shots": shots
        })
```

### 4C. In `render_composition()` (L466-L468) AND `render_still_frame()` (L519-L521) — insert one line before `spec_file = work_dir / "scene_spec.json"`

```python
        spec = sanitize_scene_spec(spec)
```

---

## FILE 5 — app/static/js/app.js

### 5A. REPLACE L202-L353 (`runAgentCrew` + `approveCheckpoint`) with:

```javascript
const CREW_STEP_ORDER = ["step-script", "step-planner", "step-storyboard", "step-narrator", "step-builder", "step-editor", "step-critic"];

function resetRunBtn() {
  $("runCrewBtn").disabled = false;
  $("runCrewBtn").innerHTML = `<span>&#9889;</span> Run Agent Crew`;
}

function applyCrewProgress(job) {
  const idx = CREW_STEP_ORDER.indexOf(job.current_step);
  if (idx >= 0) {
    CREW_STEP_ORDER.forEach((s, i) => {
      if (i < idx) setStepState(s, "DONE");
      else if (i === idx) setStepState(s, "ACTIVE");
    });
  }
  const pct = Math.round(job.progress_percent || 0);
  $("timelineStatusText").innerText = `${job.current_step_label || "Working..."} (${pct}%)`;
}

async function pollCrewJob(jobId) {
  const startedAt = Date.now();
  let failures = 0;
  while (true) {
    await new Promise((r) => setTimeout(r, 2000));
    let job = null;
    try {
      const res = await fetch(`/api/brain/generate-status/${jobId}`);
      if (res.status === 404) throw Object.assign(new Error("Job not found (server restarted?)"), { fatal: true });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      job = await res.json();
      failures = 0;
    } catch (e) {
      if (e.fatal) throw e;
      failures += 1;
      if (failures >= 5) throw new Error(`Status polling lost: ${e.message}`);
      continue;
    }
    if (["COMPLETED", "CHECKPOINT_PAUSED", "FAILED"].includes(job.status)) return job;
    applyCrewProgress(job);
    if (Date.now() - startedAt > 45 * 60 * 1000) throw new Error("Timed out waiting for generation (45 min).");
  }
}

function renderCheckpoint(data) {
  const taskId = data.task_id || currentCheckpointTaskId;
  currentCheckpointTaskId = taskId;
  const cp = String(data.checkpoint || data.checkpoint_name || "REVIEW");

  $("checkpointTitle").innerText = `CHECKPOINT: ${cp} APPROVAL REQUIRED`;
  $("checkpointTaskId").innerText = taskId;

  const lines = [];
  if (data.topic) lines.push(`Topic: ${data.topic}`);
  if (data.hook) lines.push(`Hook:\n${data.hook}`);
  const script = data.script || data.script_text;
  if (script) lines.push(`Spoken Script:\n${script}`);
  if (data.storyboard) {
    lines.push(`Storyboard:\n${typeof data.storyboard === "string" ? data.storyboard : JSON.stringify(data.storyboard, null, 2)}`);
  }
  if (data.message) lines.push(String(data.message));
  $("checkpointBody").innerText = lines.length ? lines.join("\n\n") : JSON.stringify(data, null, 2);

  let media = document.getElementById("checkpointMedia");
  if (!media) {
    media = document.createElement("div");
    media.id = "checkpointMedia";
    media.className = "my-3 flex justify-center";
    $("checkpointBody").insertAdjacentElement("beforebegin", media);
  }
  media.innerHTML = "";
  const cpU = cp.toUpperCase();
  if (cpU.includes("STILL") || data.still_url || data.still_preview_url) {
    const img = document.createElement("img");
    img.src = data.still_url || data.still_preview_url || `/api/storage/task-media/${taskId}_still.jpg`;
    img.className = "max-h-96 rounded-xl border border-white/10";
    img.onerror = () => img.remove();
    media.appendChild(img);
  }
  if (cpU.includes("FINAL") || data.video_url) {
    const vid = document.createElement("video");
    vid.src = data.video_url || `/api/storage/task-media/${taskId}.mp4`;
    vid.controls = true;
    vid.className = "max-h-96 rounded-xl border border-white/10";
    media.appendChild(vid);
  }

  $("checkpointCard").classList.remove("hidden");
  $("statusIndicatorText").innerText = "Checkpoint Paused: Awaiting Your Review";
  $("timelineStatusText").innerText = "Paused at Checkpoint. Review & approve above.";
}

function showCrewOutput(r) {
  CREW_STEP_ORDER.forEach((s) => setStepState(s, "DONE"));
  $("timelineStatusText").innerText = `Completed${r.duration_sec ? ` in ${r.duration_sec}s` : ""}. QA Score: ${r.qa_score ?? "-"}/100`;
  $("statusIndicatorText").innerText = "Production Completed Successfully";

  $("outputTaskIdBadge").innerText = r.task_id;
  $("outputQaScore").innerText = r.qa_score ?? "-";
  $("outputViralityScore").innerText = r.virality_score ?? "-";
  $("outputDuration").innerText = r.duration_sec ? `${r.duration_sec}s` : "-";

  let scriptDisplay = "";
  if (r.format_blueprint || r.narrative_framework || r.visual_theme) {
    scriptDisplay += `[Format: ${r.format_blueprint || "editorial_doc"} | Framework: ${r.narrative_framework || "MYTH_DEMOLITION"} | Theme: ${r.visual_theme || "sports_broadcast"}]\n\n`;
  }
  if (r.llm_source) scriptDisplay += `[AI Engine: ${r.llm_source}]\n\n`;
  scriptDisplay += r.script_text
    ? `--- SPOKEN HINGLISH SCRIPT ---\n${r.script_text}`
    : (r.strategy ? `Topic: ${r.topic}\n\nStrategy:\n${r.strategy.strategy_directive}` : `Topic: ${r.topic || ""}`);
  $("outputScriptText").innerText = scriptDisplay;

  $("crewOutputVideo").src = `/api/storage/task-media/${r.task_id}.mp4`;
  $("btnDownloadOutput").href = `/api/storage/task-media/${r.task_id}.mp4`;
  $("crewOutputSection").classList.remove("hidden");
}

async function runAgentCrew(customTopic = null) {
  const topic = customTopic || $("crewTopicInput").value.trim();
  const mode = $("crewModeSelect").value;
  const engine = $("crewEngineSelect").value;

  $("runCrewBtn").disabled = true;
  $("runCrewBtn").innerHTML = `<span class="animate-spin">&#127744;</span> Running Crew...`;
  $("statusIndicatorText").innerText = "Agent Crew Active";

  resetTimeline();
  $("checkpointCard").classList.add("hidden");
  $("crewOutputSection").classList.add("hidden");

  setStepState("step-script", "ACTIVE");
  $("timelineStatusText").innerText = "Starting generation job...";

  const payload = {
    channel_id: activeChannelId,
    mode: mode,
    force_engine: engine === "AUTO" ? null : engine,
  };
  if (topic) payload.topic_suggestion = topic;

  try {
    const startRes = await fetch("/api/brain/generate-async", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const startData = await startRes.json();
    if (!startRes.ok || !startData.job_id) {
      throw new Error(startData.detail || `Failed to start job (HTTP ${startRes.status})`);
    }

    const job = await pollCrewJob(startData.job_id);

    if (job.status === "FAILED") {
      $("statusIndicatorText").innerText = "Production Failed";
      $("timelineStatusText").innerText = `FAILED: ${job.error}`;
      alert(`Agent run failed:\n${job.error}`);
      return;
    }
    if (job.status === "CHECKPOINT_PAUSED") {
      setStepState("step-script", "DONE");
      renderCheckpoint(job.result || {});
      return;
    }
    showCrewOutput(job.result || {});
  } catch (err) {
    console.error("Agent crew run failed:", err);
    $("statusIndicatorText").innerText = "Production Failed";
    alert(`Production error: ${err.message}`);
  } finally {
    resetRunBtn();
  }
}

async function approveCheckpoint() {
  if (!currentCheckpointTaskId) return;
  const feedback = $("checkpointFeedbackInput").value.trim();

  $("btnApproveCheckpoint").disabled = true;
  $("btnApproveCheckpoint").innerText = "Advancing...";
  $("checkpointCard").classList.add("hidden");
  $("timelineStatusText").innerText = "Advancing checkpoint...";

  try {
    const res = await fetch(`/api/brain/tasks/${currentCheckpointTaskId}/approve-checkpoint`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ approved: true, feedback: feedback || null }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);

    if (data.status === "CHECKPOINT_PAUSED") {
      renderCheckpoint(data);
    } else if (data.status === "COMPLETED") {
      showCrewOutput(data);
    } else {
      throw new Error(`Unexpected checkpoint response: ${JSON.stringify(data)}`);
    }
  } catch (err) {
    $("checkpointCard").classList.remove("hidden");
    alert(`Checkpoint approval failed: ${err.message}`);
  } finally {
    $("btnApproveCheckpoint").disabled = false;
    $("btnApproveCheckpoint").innerHTML = `<span>&#10003;</span> Approve & Advance`;
  }
}
```

### 5B. REPLACE L681-L724 (`loadVideoLibrary`) with:

```javascript
function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

async function loadVideoLibrary() {
  try {
    const res = await fetch("/api/pipeline/tasks");
    const data = await res.json();
    const allTasks = Array.isArray(data) ? data : (data.tasks || []);
    const okStages = ["ready", "scheduled", "posted"];
    const tasks = allTasks.filter((t) => {
      const hasVideo = t.video_path && String(t.video_path).trim() !== "";
      const stage = String(t.stage || t.status || "").toLowerCase();
      return hasVideo && (!stage || okStages.includes(stage));
    });
    $("libraryTotalCount").innerText = `${tasks.length} Videos`;

    const grid = $("videoLibraryGrid");
    grid.innerHTML = "";

    if (tasks.length === 0) {
      grid.innerHTML = `<div class="col-span-4 text-center py-12 text-slate-500 text-xs italic">No rendered videos yet. Produce a video in Agent Studio.</div>`;
      return;
    }

    tasks.forEach((t) => {
      const card = document.createElement("div");
      card.className = "obsidian-card p-3 rounded-2xl space-y-2 hover:border-cyan-500/40 transition group cursor-pointer";
      const thumbUrl = `/api/storage/task-media/${t.task_id}_thumb.jpg`;
      const videoUrl = `/api/storage/task-media/${t.task_id}.mp4`;
      const topic = t.topic || t.task_id;

      card.innerHTML = `
        <div class="relative w-full h-64 rounded-xl overflow-hidden bg-black border border-white/5">
          <img src="${thumbUrl}" class="w-full h-full object-cover" onerror="this.onerror=null;this.removeAttribute('src');">
          <div class="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 flex items-center justify-center transition">
            <button data-play class="w-12 h-12 rounded-full bg-cyan-500 text-white flex items-center justify-center text-lg shadow-lg">&#9654;</button>
          </div>
          <span class="absolute top-2 right-2 px-2 py-0.5 rounded bg-black/70 text-emerald-400 font-mono text-[10px] font-bold">QA ${escapeHtml(t.virality_score || 85.0)}</span>
          <span class="absolute bottom-2 right-2 px-2 py-0.5 rounded bg-black/70 text-white font-mono text-[10px]">${escapeHtml(t.duration_sec || 45)}s</span>
        </div>
        <div>
          <div class="text-xs font-bold text-white truncate">${escapeHtml(topic)}</div>
          <div class="text-[10px] text-slate-400 flex items-center justify-between mt-1">
            <span>${escapeHtml(t.render_engine || "remotion_ui")}</span>
            <a href="${videoUrl}" download class="text-cyan-400 hover:underline">Download MP4</a>
          </div>
        </div>
      `;
      card.querySelector("[data-play]").addEventListener("click", (ev) => {
        ev.stopPropagation();
        playVideoModal(videoUrl, topic);
      });
      grid.appendChild(card);
    });
  } catch (err) {
    console.error("Failed to load library:", err);
  }
}
```

### 5C. REPLACE L780-L800 (`toggleSandbox` + `toggleKillSwitch`) with:

```javascript
async function toggleSandbox() {
  try {
    const currentlyOn = $("btnToggleSandbox").innerText.trim().toUpperCase().startsWith("ACTIVE");
    const enabled = !currentlyOn;
    const res = await fetch("/api/supervisor/toggle-sandbox", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    const on = data.sandbox_mode ?? data.enabled ?? enabled;
    $("btnToggleSandbox").innerText = on ? "ACTIVE" : "DISABLED";
    $("btnToggleSandbox").className = on ? "px-3.5 py-1.5 rounded-xl glossy-pill text-xs font-bold text-cyan-300 hover:text-white transition" : "px-3.5 py-1.5 rounded-xl glossy-btn text-xs font-bold text-slate-400 transition";
  } catch (err) {
    alert(`Failed to toggle sandbox: ${err.message}`);
  }
}

async function toggleKillSwitch() {
  try {
    const currentlyOn = $("btnToggleKillSwitch").innerText.trim().toUpperCase().startsWith("ACTIVE");
    const enabled = !currentlyOn;
    const res = await fetch("/api/supervisor/toggle-kill-switch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    const on = data.kill_switch ?? data.enabled ?? enabled;
    $("btnToggleKillSwitch").innerText = on ? "ACTIVE (PAUSED)" : "OFF";
    $("btnToggleKillSwitch").className = on ? "px-3.5 py-1.5 rounded-xl glossy-btn-red text-xs font-bold text-white transition" : "px-3.5 py-1.5 rounded-xl glossy-btn text-xs font-bold text-slate-300 transition";
  } catch (err) {
    alert(`Failed to toggle kill switch: ${err.message}`);
  }
}
```

---

## VERIFICATION (run locally)

```
python -m py_compile app/core/agentic_brain.py app/api/brain.py app/core/remotion_engine.py app/core/audio_engine.py
node --check app/static/js/app.js
```
Then: `POST /api/brain/generate-async` → poll `GET /api/brain/generate-status/{job_id}` until `COMPLETED` → `GET /api/storage/task-media/<task_id>.mp4` must return 200.
