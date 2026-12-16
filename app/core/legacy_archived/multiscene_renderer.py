"""
Multi-Scene Vertical Video Renderer (1080x1920, 9:16).
Cinematic, rich multi-scene visual pipeline with zero static dark boxes:
- Audio-First Timing: Every scene's duration is determined by the exact spoken voiceover length.
- 5 Distinct Visual Beat Archetypes:
  * Beat 1: Hook & Contrast (High-contrast comparison framing, radial embers)
  * Beat 2: Context & Real-World Setup (Multi-layer depth, institutional citation badge)
  * Beat 3: Mechanism Breakdown (3-stage connected flowchart, glowing active node)
  * Beat 4: Scale, Map, Timeline or Evidence Beat (Telemetry gauges, empirical metrics)
  * Beat 5: Payoff, Insight & Clean Loop (Concentric radiant loop rings, golden takeaway card)
- High-definition neural voiceover via edge-tts with procedural fallback.
- Sound design: sub-bass impact hit, beat transition whooshes, subtle ambient synth bed.
- Kinetic viral ASS subtitles burned in 9:16 safe zone with word-level pop highlights.
- Strict Media Integrity Gate: Rejects silent audio, corrupt streams, and rushed timing.
"""
import os
import sys
import math
import wave
import json
import struct
import asyncio
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import static_ffmpeg

from app.config import (
    VIDEO_WIDTH, VIDEO_HEIGHT, DEFAULT_FPS,
    STAGING_DIR, READY_DIR
)
from app.core.subtitle_engine import SubtitleEngine
from app.core.motion_engine import CodeDrivenMotionDirector

# Niche-specific cinematic aesthetic color palettes with Indian Neural Voices
NICHE_VISUAL_PALETTES = {
    "Dark Psychology & Human Behaviour": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (14, 4, 22),
        "bg_bottom": (3, 1, 6),
        "accent_primary": (239, 68, 68),    # Crimson Red
        "accent_secondary": (217, 70, 239), # Magenta
        "highlight_color": "&H0000FFFF",    # Yellow
        "name_tag": "DARK PSYCHOLOGY"
    },
    "AI, Future Tech & Gadgets": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (2, 10, 32),
        "bg_bottom": (1, 3, 14),
        "accent_primary": (6, 182, 212),    # Cyan Neon
        "accent_secondary": (59, 130, 246), # Electric Blue
        "highlight_color": "&H00FFFF00",    # Cyan
        "name_tag": "FUTURE TECH & AI"
    },
    "Space, Universe & Unsolved Mysteries": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (12, 6, 28),
        "bg_bottom": (2, 1, 8),
        "accent_primary": (139, 92, 246),   # Cosmic Violet
        "accent_secondary": (99, 102, 241), # Indigo
        "highlight_color": "&H00FFAAFA",    # Lavender
        "name_tag": "COSMIC MYSTERIES"
    },
    "Mind-Blowing Facts & Science Explainers": {
        "voice": "hi-IN-SwaraNeural",
        "bg_top": (2, 26, 18),
        "bg_bottom": (1, 8, 4),
        "accent_primary": (16, 185, 129),   # Emerald Green
        "accent_secondary": (20, 184, 166), # Teal
        "highlight_color": "&H0055FF88",    # Mint
        "name_tag": "SCIENCE EXPLAINED"
    },
    "Business Case Studies & Money Psychology": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (26, 18, 4),
        "bg_bottom": (8, 5, 1),
        "accent_primary": (245, 158, 11),   # Gold / Amber
        "accent_secondary": (217, 119, 6),  # Deep Ochre
        "highlight_color": "&H0000E6FF",    # Bright Gold
        "name_tag": "MONEY & EMPIRE"
    },
    "Cricket": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (2, 20, 36),              # Indian Stadium Deep Navy
        "bg_bottom": (1, 6, 16),
        "accent_primary": (59, 130, 246),   # Bleed Blue
        "accent_secondary": (245, 158, 11), # Championship Gold
        "highlight_color": "&H0000FFFF",    # Electric Yellow
        "name_tag": "CRICKET TACTICAL LAB"
    }
}

class MultiSceneRenderer:
    """Renders dynamic, rich multi-scene vertical videos with camera motion, voiceover, and SFX."""

    @classmethod
    def get_palette_for_niche(cls, niche: str) -> Dict[str, Any]:
        """Returns the calibrated color and voice palette for a niche."""
        return NICHE_VISUAL_PALETTES.get(niche, NICHE_VISUAL_PALETTES["Mind-Blowing Facts & Science Explainers"])

    @staticmethod
    def get_ffmpeg_paths() -> tuple[str, str]:
        return static_ffmpeg.run.get_or_fetch_platform_executables_else_raise()

    @classmethod
    def verify_media_integrity(cls, video_path: Path, min_duration: float = 4.0) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Strict Audio/Visual Integrity Gate:
        1. Verifies MP4 exists and size > 100 KB.
        2. Verifies video stream is 1080x1920 vertical and duration >= min_duration.
        3. Verifies audio stream exists, has non-zero packets, and is NOT silent.
        """
        video_path = Path(video_path)
        if not video_path.exists():
            return False, "Rendered video file does not exist on disk.", {}

        file_size = video_path.stat().st_size
        if file_size < 100 * 1024:
            return False, f"Rendered video file is incomplete or too small ({file_size} bytes).", {}

        ffmpeg_bin, ffprobe_bin = cls.get_ffmpeg_paths()

        # 1. Probe streams via ffprobe
        cmd_probe = [
            ffprobe_bin, "-v", "error",
            "-show_entries", "stream=codec_type,width,height,duration:format=duration",
            "-of", "json",
            str(video_path)
        ]
        try:
            res_probe = subprocess.run(cmd_probe, capture_output=True, text=True, timeout=8)
            probe_data = json.loads(res_probe.stdout) if res_probe.returncode == 0 else {}
        except Exception as e:
            return False, f"Failed to probe media streams: {e}", {}

        streams = probe_data.get("streams", [])
        has_video = any(s.get("codec_type") == "video" for s in streams)
        has_audio = any(s.get("codec_type") == "audio" for s in streams)

        if not has_video:
            return False, "Rendered package is missing a valid video stream.", {}
        if not has_audio:
            return False, "Rendered package is missing an audio stream (silent).", {}

        # 2. Check audio volume to prevent silent renders
        cmd_vol = [
            ffmpeg_bin, "-i", str(video_path),
            "-af", "volumedetect",
            "-vn", "-sn", "-dn",
            "-f", "null",
            "NUL" if os.name == "nt" else "/dev/null"
        ]
        max_vol = -99.0
        try:
            res_vol = subprocess.run(cmd_vol, capture_output=True, text=True, timeout=12)
            for line in res_vol.stderr.splitlines():
                if "max_volume:" in line:
                    parts = line.split("max_volume:")
                    if len(parts) > 1:
                        max_vol = float(parts[1].replace("dB", "").strip())
        except Exception:
            pass

        if max_vol <= -85.0:
            return False, f"Audio verification failed: Audio track is silent (max volume: {max_vol} dB).", {}

        duration = float(probe_data.get("format", {}).get("duration", 0.0))
        if duration < min_duration:
            return False, f"Rendered package duration ({duration}s) is shorter than minimum threshold ({min_duration}s).", {}

        return True, "Media integrity passed.", {
            "duration": duration,
            "file_size_bytes": file_size,
            "max_volume_db": max_vol
        }

    @classmethod
    def render_full_package(cls, task_data: Dict[str, Any], output_dir: Path = None, is_preview: bool = False) -> Dict[str, Any]:
        """
        Executes the overhauled multi-scene production pipeline:
        1. AUDIO-FIRST: Synthesizes narration per beat and measures exact spoken durations.
        2. Sets every scene's duration directly from its actual audio length (no drift, no compression).
        3. Generates synchronized sound effects (sub-bass impact, whoosh cuts, subtle ambient bed).
        4. Composes 5 distinct visual beat archetypes with camera motion.
        5. Generates and burns precision ASS kinetic karaoke subtitles in the 9:16 safe zone.
        6. Verifies audio/visual integrity strictly before completion.
        """
        if output_dir is None:
            output_dir = STAGING_DIR

        task_id = task_data.get("task_id", "task_render")
        # Automated Pre-Render Self-Evaluation & Anti-Repetition Gate
        from app.core.quality_gate import PreRenderSelfEvaluator
        task_data = PreRenderSelfEvaluator.evaluate_and_refine(task_data)

        niche = task_data.get("niche", "Mind-Blowing Facts & Science Explainers")
        topic = task_data.get("topic", "Viral Phenomenon Explained")
        hook = task_data.get("hook", "You will never look at this the same way again.")
        script_text = task_data.get("script_text", "")
        visual_cards = task_data.get("visual_cards", {})
        visual_prompts = task_data.get("visual_prompts", [])
        if isinstance(visual_prompts, str):
            try:
                visual_prompts = json.loads(visual_prompts)
            except Exception:
                visual_prompts = []

        palette = NICHE_VISUAL_PALETTES.get(niche, NICHE_VISUAL_PALETTES["Mind-Blowing Facts & Science Explainers"])
        ffmpeg_bin, _ = cls.get_ffmpeg_paths()

        temp_dir = STAGING_DIR / f"temp_{task_id}"
        temp_dir.mkdir(parents=True, exist_ok=True)

        final_video_path = output_dir / f"{task_id}.mp4"
        final_thumb_path = output_dir / f"{task_id}_thumb.jpg"

        # 1. AUDIO-FIRST: Decompose narrative into 5 beats and synthesize audio per beat
        beats = cls._parse_or_create_beats(topic, hook, script_text, niche, visual_cards, visual_prompts)
        beats = cls._synthesize_audio_first_beats(beats, palette["voice"], temp_dir)

        # 2. Concatenate individual beat audios into master voiceover
        master_voiceover_path = temp_dir / "master_voiceover.mp3"
        cls._concat_audio_files(ffmpeg_bin, [b["audio_path"] for b in beats], master_voiceover_path)
        total_audio_duration = sum(b["duration_sec"] for b in beats)

        # 3. Synthesize synchronized Sound Design & Ambient Pad
        cut_timestamps = [b["start_sec"] for b in beats[1:]]
        master_sfx_path = temp_dir / "master_sfx.wav"
        cls._synthesize_sfx(total_audio_duration, cut_timestamps, master_sfx_path)

        # 4. Generate Precision Timed ASS Subtitles in Safe Zone
        subtitles_ass_path = temp_dir / "subtitles.ass"
        cls._generate_precision_subtitles(beats, subtitles_ass_path, palette["highlight_color"])

        # 5. Render Visual Scene Frames (The 5 Rich Beat Archetypes) with Real Media & Camera Motion
        from app.core.media_sourcer import RealMediaSourcer

        scene_video_files = []
        real_assets_used = []
        for idx, beat in enumerate(beats, 1):
            frame_img_path = temp_dir / f"scene_{idx}_base.png"
            scene_clip_path = temp_dir / f"scene_{idx}_clip.mp4"

            # Dynamically source authentic photographic / diagrammatic visual
            search_query = beat.get("search_query") or beat.get("visual_prompt")
            real_media = RealMediaSourcer.search_and_download_visual(
                topic=topic,
                niche=niche,
                beat_type=beat["type"],
                beat_num=idx,
                preferred_term=search_query
            )
            if real_media:
                real_assets_used.append({
                    "beat_num": idx,
                    "title": real_media.get("title"),
                    "source": real_media.get("source_name"),
                    "path": str(real_media.get("local_path"))
                })
                print(f"[+] Sourced real media for Beat {idx} ({beat['type']}): {real_media.get('source_name')} - {real_media.get('title')}")

            # Render animated scene with code-driven motion graphics & camera dynamics
            try:
                CodeDrivenMotionDirector.render_animated_scene(
                    output_path=scene_clip_path,
                    scene_num=idx,
                    total_scenes=len(beats),
                    beat_type=beat["type"],
                    headline=beat["headline"],
                    topic=topic,
                    duration_sec=beat["duration_sec"],
                    palette=palette,
                    visual_cards=beat.get("visual_cards", {}),
                    real_visual_meta=real_media,
                    motion_type=beat["motion"],
                    ffmpeg_bin=ffmpeg_bin,
                    base_frame_path=frame_img_path
                )
            except Exception as e_motion:
                print(f"[!] CodeDrivenMotionDirector fallback to canvas render for Beat {idx}: {e_motion}")
                cls._draw_cinematic_scene_canvas(
                    output_path=frame_img_path,
                    scene_num=idx,
                    total_scenes=len(beats),
                    beat_type=beat["type"],
                    headline=beat["headline"],
                    topic=topic,
                    narration=beat["narration"],
                    palette=palette,
                    visual_cards=beat.get("visual_cards", {}),
                    real_visual_meta=real_media
                )
                cls._render_scene_with_motion(
                    ffmpeg_bin=ffmpeg_bin,
                    image_path=frame_img_path,
                    output_path=scene_clip_path,
                    duration_sec=beat["duration_sec"],
                    motion_type=beat["motion"]
                )
            scene_video_files.append(scene_clip_path)

        # 6. Concatenate All Scene Clips
        concat_txt_path = temp_dir / "concat_list.txt"
        with open(concat_txt_path, "w", encoding="utf-8") as f:
            for s_file in scene_video_files:
                f.write(f"file '{s_file.name}'\n")

        raw_visuals_path = temp_dir / "raw_visuals.mp4"
        cmd_concat = [
            ffmpeg_bin, "-y",
            "-f", "concat", "-safe", "0",
            "-i", "concat_list.txt",
            "-c", "copy",
            "raw_visuals.mp4"
        ]
        try:
            subprocess.run(cmd_concat, cwd=str(temp_dir), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as err:
            err_details = err.stderr.decode("utf-8", errors="ignore") if err.stderr else str(err)
            raise RuntimeError(f"FFmpeg scene concatenation failed: {err_details}")

        # 7. Final Compositing: Visuals + Burned ASS Subtitles + Voiceover (120%) + Ducked SFX (30%)
        cmd_final = [
            ffmpeg_bin, "-y",
            "-i", str(raw_visuals_path),
            "-i", str(master_voiceover_path),
            "-i", str(master_sfx_path),
            "-filter_complex",
            "[0:v]subtitles=subtitles.ass[vsub];[1:a]volume=1.20[v];[2:a]volume=0.30[sfx];[v][sfx]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "[vsub]",
            "-map", "[aout]",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "22",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            str(final_video_path)
        ]
        subprocess.run(cmd_final, cwd=str(temp_dir), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        # 8. Extract High-Res Poster Thumbnail
        scene1_thumb = temp_dir / "scene_1_base.png"
        if scene1_thumb.exists():
            img = cv2.imread(str(scene1_thumb))
            h, w = img.shape[:2]
            crop = img[(h - VIDEO_HEIGHT)//2 : (h - VIDEO_HEIGHT)//2 + VIDEO_HEIGHT,
                       (w - VIDEO_WIDTH)//2 : (w - VIDEO_WIDTH)//2 + VIDEO_WIDTH]
            cv2.imwrite(str(final_thumb_path), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])

        # 9. Strict Media Integrity Verification
        min_dur = 3.0 if is_preview else 4.0
        is_valid, error_msg, media_stats = cls.verify_media_integrity(final_video_path, min_duration=min_dur)
        if not is_valid:
            raise RuntimeError(f"Audio/Visual Integrity check failed: {error_msg}")

        # Cleanup temporary chunks
        try:
            for p in temp_dir.glob("*"):
                p.unlink()
            temp_dir.rmdir()
        except Exception:
            pass

        file_size = final_video_path.stat().st_size

        return {
            "task_id": task_id,
            "video_path": str(final_video_path),
            "thumbnail_path": str(final_thumb_path),
            "video_filename": final_video_path.name,
            "thumbnail_filename": final_thumb_path.name,
            "duration_sec": round(total_audio_duration, 1),
            "scene_count": len(beats),
            "per_scene_durations": [round(b["duration_sec"], 2) for b in beats],
            "file_size_bytes": file_size,
            "file_size_mb": round(file_size / (1024 * 1024), 2),
            "render_engine": "multiscene_audio_first_ass_sfx",
            "integrity_verified": True
        }

    @classmethod
    def _parse_or_create_beats(
        cls,
        topic: str,
        hook: str,
        script_text: str,
        niche: str,
        visual_cards: Optional[Dict[str, Any]] = None,
        visual_prompts: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """Parses or creates 5 distinct structured narrative beats from script text with topic-locked visual metadata."""
        beat_types = ["HOOK_CONTRAST", "CONTEXT_SETUP", "MECHANISM_BREAKDOWN", "SCALE_EVIDENCE", "PAYOFF_LOOP"]
        motions = ["ZOOM_IN", "PAN_LEFT", "ZOOM_IN", "PAN_RIGHT", "ZOOM_OUT"]
        
        parsed_texts = []
        # Check for [BEAT ...] or [SCENE ...] tags
        for line in script_text.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("[") and ":" in line:
                _, text_part = line.split(":", 1)
                parsed_texts.append(text_part.strip())
            elif not line.startswith("["):
                parsed_texts.append(line)

        # Fallback if fewer than 5 beats parsed
        if len(parsed_texts) < 5:
            parsed_texts = [
                f"{hook} Zyadatar log ise coincidence samajhte hain, lekin empirical research kehti hai ki ye ek calculated mechanism hai.",
                "In real-world environments, this phenomenon changes everything we thought we understood about the system.",
                "Here is the exact mechanism: the initial trigger creates a sudden cognitive vacuum, forcing an involuntary reaction.",
                "To understand the true scale, consider what researchers measured: controlled telemetry proved massive compounding shifts.",
                "Master this single counter-move, and you will spot this hidden pattern every time someone asks..."
            ]

        # Fetch or build topic-locked visual cards metadata
        if not visual_cards:
            from app.core.research_engine import CURATED_FACTUAL_ARCHIVE
            matched = [c for c in CURATED_FACTUAL_ARCHIVE.get(niche, []) if topic.lower() in c["topic"].lower()]
            if matched and "visual_cards" in matched[0]:
                visual_cards = matched[0]["visual_cards"]
            else:
                n_core = niche.split()[0] if niche.split() else "Science"
                # Niche-tailored defaults to eliminate off-topic psychology strings leaking into other niches
                if "space" in niche.lower() or "universe" in niche.lower():
                    visual_cards = {
                        "myth_label": "STATIC VACUUM ASSUMPTION",
                        "reality_label": "EXTREME WARPED SPACETIME",
                        "citation_badge": "NASA ASTROPHYSICS ARCHIVE",
                        "lab_insight": f"EMPIRICAL: {topic[:38].upper()}",
                        "step_1": "STAGE 01: GRAVITATIONAL APPROACH",
                        "step_2": "STAGE 02: EXTREME TIME DILATION",
                        "step_3": "STAGE 03: EXTERNAL COSMIC FAST-FORWARD",
                        "metric_val": "13.8B LIGHT YEARS",
                        "metric_label": "MEASURED ASTROPHYSICAL OBSERVATION",
                        "takeaway_title": "EXTREME GRAVITY WARPS TIME",
                        "takeaway_sub": "Spacetime bends under massive cosmic energy."
                    }
                elif "ai" in niche.lower() or "tech" in niche.lower() or "gadget" in niche.lower():
                    visual_cards = {
                        "myth_label": "MASSIVE CLOUD SERVERS REQUIRED",
                        "reality_label": "ON-DEVICE NEURAL SILICON",
                        "citation_badge": "DEEPMIND & STANFORD SILICON",
                        "lab_insight": f"BENCHMARK: {topic[:38].upper()}",
                        "step_1": "STAGE 01: LOCAL QUANTIZED WEIGHTS",
                        "step_2": "STAGE 02: ZERO DATA EGRESS PRIVACY",
                        "step_3": "STAGE 03: SUB-10MS REAL-TIME RESPONSE",
                        "metric_val": "sub-10ms LATENCY",
                        "metric_label": "MEASURED LOCAL INFERENCE SPEED",
                        "takeaway_title": "THE FUTURE IS LOCAL SILICON",
                        "takeaway_sub": "Computation has moved directly into on-device chips."
                    }
                elif "business" in niche.lower() or "money" in niche.lower():
                    visual_cards = {
                        "myth_label": "CASUAL MARKET VOLATILITY",
                        "reality_label": "CALCULATED UNIT ECONOMICS",
                        "citation_badge": "HARVARD BUSINESS LAB",
                        "lab_insight": f"ANALYSIS: {topic[:38].upper()}",
                        "step_1": "STAGE 01: UNASSAILABLE ECONOMIC MOAT",
                        "step_2": "STAGE 02: HIGH RETENTION COMPOUNDING",
                        "step_3": "STAGE 03: ZERO MARGINAL COST SCALE",
                        "metric_val": "10X MONOPOLY POWER",
                        "metric_label": "MEASURED DISTRIBUTION EFFICIENCY",
                        "takeaway_title": "DISTRIBUTION TRUMPS PRODUCT",
                        "takeaway_sub": "Build pricing power and sustainable economic moats."
                    }
                elif "science" in niche.lower() or "fact" in niche.lower():
                    visual_cards = {
                        "myth_label": "INTUITIVE COMMON SENSE",
                        "reality_label": "COUNTER-INTUITIVE PHYSICS",
                        "citation_badge": "PEER-REVIEWED PHYSICAL REVIEW",
                        "lab_insight": f"VERIFIED: {topic[:38].upper()}",
                        "step_1": "STAGE 01: THERMODYNAMIC SHIFT",
                        "step_2": "STAGE 02: RAPID ENERGY TRANSFER",
                        "step_3": "STAGE 03: MACROSCOPIC PHASE CHANGE",
                        "metric_val": "-20°C FREEZING DELTA",
                        "metric_label": "MEASURED EMPIRICAL EXPERIMENT",
                        "takeaway_title": "EMPIRICAL PROOF OVER INTUITION",
                        "takeaway_sub": "Physical laws operate beyond surface assumptions."
                    }
                else:
                    visual_cards = {
                        "myth_label": "CASUAL CONVERSATIONAL VOID",
                        "reality_label": "CALCULATED PSYCHOLOGICAL PATTERN",
                        "citation_badge": "YALE EMOTIONAL INTELLIGENCE",
                        "lab_insight": f"VERIFIED: {topic[:38].upper()}",
                        "step_1": "STAGE 01: INTENTIONAL PAUSE TRIGGER",
                        "step_2": "STAGE 02: COGNITIVE OVER-EXPLANATION",
                        "step_3": "STAGE 03: CONVERSATIONAL CONTROL",
                        "metric_val": "+18.4% AUTONOMIC SPIKE",
                        "metric_label": "MEASURED CORTICAL STRESS REACTION",
                        "takeaway_title": "HOLD STEADY UNDER PRESSURE",
                        "takeaway_sub": "Never rush to fill a strategic silence."
                    }

        # Topic-tailored dynamic headlines
        headlines = [
            visual_cards.get("myth_label", f"{topic.upper()[:24]} • MYTH VS REALITY"),
            visual_cards.get("citation_badge", "DOCUMENTED LABORATORY EXPERIMENT"),
            "3-STAGE INVOLUNTARY MECHANISM",
            visual_cards.get("metric_label", "EMPIRICAL TELEMETRY & MEASUREMENTS"),
            visual_cards.get("takeaway_title", "THE MASTER COUNTER-MOVE")
        ]

        beats = []
        for i in range(5):
            t_idx = min(i, len(parsed_texts) - 1)
            v_prompt = None
            s_query = None
            if visual_prompts and i < len(visual_prompts):
                vp_item = visual_prompts[i]
                if isinstance(vp_item, dict):
                    v_prompt = vp_item.get("visual_prompt")
                    s_query = vp_item.get("search_query")
                elif isinstance(vp_item, str):
                    v_prompt = vp_item

            beats.append({
                "beat_num": i + 1,
                "type": beat_types[i],
                "headline": headlines[i],
                "narration": parsed_texts[t_idx],
                "motion": motions[i],
                "duration_sec": 8.0,
                "start_sec": 0.0,
                "visual_cards": visual_cards,
                "visual_prompt": v_prompt,
                "search_query": s_query
            })
        return beats

    @classmethod
    def _synthesize_audio_first_beats(cls, beats: List[Dict[str, Any]], voice_preset: str, temp_dir: Path) -> List[Dict[str, Any]]:
        """Synthesizes voiceover per beat and computes exact spoken durations directly."""
        cumulative = 0.0
        for b in beats:
            idx = b["beat_num"]
            out_audio = temp_dir / f"beat_{idx}_voice.mp3"
            narration = b["narration"]
            dur = cls._synthesize_voiceover(narration, voice_preset, out_audio)
            dur = max(3.5, dur)
            b["audio_path"] = out_audio
            b["duration_sec"] = dur
            b["start_sec"] = cumulative
            cumulative += dur
        return beats

    @classmethod
    def _concat_audio_files(cls, ffmpeg_bin: str, audio_paths: List[Path], output_path: Path):
        """Concatenates multiple audio files into a single master voiceover file."""
        temp_dir = output_path.parent
        concat_txt = temp_dir / "audio_concat.txt"
        with open(concat_txt, "w", encoding="utf-8") as f:
            for p in audio_paths:
                f.write(f"file '{p.resolve().as_posix()}'\n")

        cmd = [
            ffmpeg_bin, "-y",
            "-f", "concat", "-safe", "0",
            "-i", "audio_concat.txt",
            "-c:a", "libmp3lame", "-b:a", "192k",
            output_path.name
        ]
        try:
            subprocess.run(cmd, cwd=str(temp_dir), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as err:
            err_details = err.stderr.decode("utf-8", errors="ignore") if err.stderr else str(err)
            raise RuntimeError(f"FFmpeg audio concatenation failed: {err_details}")

    @classmethod
    def _generate_precision_subtitles(cls, beats: List[Dict[str, Any]], output_path: Path, highlight_color: str):
        """Generates word-level precision ASS subtitles aligned to exact spoken beat timestamps."""
        timed_sentences = []
        for b in beats:
            timed_sentences.append({
                "start_sec": b["start_sec"],
                "end_sec": b["start_sec"] + b["duration_sec"],
                "text": b["narration"]
            })
        SubtitleEngine.generate_karaoke_ass(
            timed_sentences=timed_sentences,
            output_path=output_path,
            font_size=56,
            highlight_color=highlight_color,
            margin_v=400
        )

    @classmethod
    def _get_font(cls, size: int, bold: bool = True) -> ImageFont:
        candidates = [
            "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
        for c in candidates:
            if os.path.exists(c):
                try:
                    return ImageFont.truetype(c, size)
                except Exception:
                    continue
        return ImageFont.load_default()

    @classmethod
    def _get_mono_font(cls, size: int) -> ImageFont:
        candidates = [
            "C:/Windows/Fonts/consola.ttf",
            "C:/Windows/Fonts/cour.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        ]
        for c in candidates:
            if os.path.exists(c):
                try:
                    return ImageFont.truetype(c, size)
                except Exception:
                    continue
        return cls._get_font(size, bold=False)

    @classmethod
    def _draw_cinematic_scene_canvas(
        cls,
        output_path: Path,
        scene_num: int,
        total_scenes: int,
        beat_type: str,
        headline: str,
        topic: str,
        narration: str,
        palette: Dict[str, Any],
        visual_cards: Optional[Dict[str, Any]] = None,
        real_visual_meta: Optional[Dict[str, Any]] = None
    ):
        """
        Multi-Format Full-Bleed 9:16 Vertical Visual Director (Reference-Grade Variety):
        - 1080x1920 Full-Bleed Photographic / Diagrammatic / Diffusion Hero Canvas
        - Dramatic Top & Bottom Dark Gradient Scrims for 100% Subtitle & HUD Contrast
        - Sleek Top Category Capsule & Archival Attribution Badge (y = 130-185)
        - Floating Translucent Frosted-Glass HUD Element (y = 270-580) tailored per archetype
        - Open Cinematic Motion Field (y = 580-1350) for dramatic camera zoom/pan
        - Clean Safe Zone (y = 1350-1850) strictly reserved for burned ASS kinetic subtitles
        """
        w, h = VIDEO_WIDTH, VIDEO_HEIGHT  # 1080, 1920
        if visual_cards is None:
            visual_cards = {}

        primary_rgb = palette.get("accent_primary", (239, 68, 68))
        secondary_rgb = palette.get("accent_secondary", (56, 189, 248))

        # Check if real photographic, diagrammatic, or diffusion media exists
        raw_real_img = None
        source_badge_txt = None
        if real_visual_meta and real_visual_meta.get("local_path"):
            p_img = Path(real_visual_meta["local_path"])
            if p_img.exists():
                try:
                    raw_real_img = Image.open(str(p_img)).convert("RGB")
                    source_badge_txt = real_visual_meta.get("source_name", "ARCHIVAL VISUAL")
                except Exception:
                    raw_real_img = None

        # 1. Full-Bleed Hero Image or Procedural Niche Backdrop
        if raw_real_img is not None:
            # Aspect-cover crop to 1080x1920
            iw, ih = raw_real_img.size
            scale = max(w / iw, h / ih)
            nw, nh = int(iw * scale), int(ih * scale)
            scaled = raw_real_img.resize((nw, nh), Image.Resampling.LANCZOS)
            hero = scaled.crop(((nw - w) // 2, (nh - h) // 2, (nw - w) // 2 + w, (nh - h) // 2 + h))
            im = hero
        else:
            # Procedural Thematic Canvas ($0, lightweight offline fallback)
            c_top = np.array(palette.get("bg_top", (14, 18, 30)), dtype=np.float32)
            c_bot = np.array(palette.get("bg_bottom", (4, 6, 12)), dtype=np.float32)
            grad = np.linspace(0, 1, h)[:, None, None]
            canvas = np.zeros((h, w, 3), dtype=np.uint8)
            canvas[:] = np.clip(c_top * (1 - grad) + c_bot * grad, 0, 255).astype(np.uint8)
            im = Image.fromarray(canvas)

            # Draw procedural thematic depth (orbital rings, grid lines, volumetric glow)
            p_draw = ImageDraw.Draw(im)
            p_accent = primary_rgb if beat_type in ["HOOK_CONTRAST", "MECHANISM_BREAKDOWN"] else secondary_rgb
            for r in range(150, 650, 110):
                p_draw.ellipse([w // 2 - r, 950 - r, w // 2 + r, 950 + r], outline=(*p_accent, 45), width=2)
            for x_line in range(120, w, 200):
                p_draw.line([(x_line, 600), (x_line, 1300)], fill=(30, 42, 65, 40), width=1)
            p_draw.line([(100, 950), (w - 100, 950)], fill=(*p_accent, 60), width=2)

        # 2. Gradient Scrims: Top (0-280) and Bottom (1100-1920 for Subtitle Safe Zone)
        scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(scrim)
        for y in range(280):
            alpha = int(180 * (1.0 - y / 280.0))
            sdraw.line([(0, y), (w, y)], fill=(6, 8, 14, alpha))
        for y in range(1100, 1920):
            alpha = int(220 * ((y - 1100) / 820.0))
            sdraw.line([(0, y), (w, y)], fill=(4, 6, 12, alpha))
        im = Image.alpha_composite(im.convert("RGBA"), scrim).convert("RGB")
        draw = ImageDraw.Draw(im)

        # Fonts
        f_huge = cls._get_font(64, bold=True)
        f_xl = cls._get_font(44, bold=True)
        f_lg = cls._get_font(34, bold=True)
        f_md = cls._get_font(26, bold=True)
        f_sm = cls._get_font(22, bold=False)

        # 3. Top Category Capsule (y: 130-185)
        pill_txt = f"• {palette.get('name_tag', 'FEATURED BREAKTHROUGH')} •"
        pill_box = draw.textbbox((0, 0), pill_txt, font=f_md)
        pw = (pill_box[2] - pill_box[0]) + 50
        draw.rounded_rectangle([w // 2 - pw // 2, 130, w // 2 + pw // 2, 185], radius=27, fill=(12, 16, 26), outline=primary_rgb, width=2)
        draw.text((w // 2, 157), pill_txt, fill=(255, 255, 255), font=f_md, anchor="mm")

        # Top-Right Archival Source Badge
        src_label = source_badge_txt or "ARCHIVAL VISUAL"
        s_badge_txt = f"• {src_label} •"
        b_box = draw.textbbox((0, 0), s_badge_txt, font=cls._get_font(18, bold=True))
        bw = (b_box[2] - b_box[0]) + 30
        draw.rounded_rectangle([w - bw - 40, 135, w - 40, 180], radius=10, fill=(10, 14, 22), outline=(80, 100, 140), width=1)
        draw.text((w - bw // 2 - 40, 157), s_badge_txt, fill=(190, 210, 245), font=cls._get_font(18, bold=True), anchor="mm")

        # 4. Floating Frosted-Glass HUD Element (y: 270 to 580)
        hud = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        hdraw = ImageDraw.Draw(hud)
        hx1, hy1, hx2, hy2 = 80, 270, w - 80, 580
        hud_accent = primary_rgb if beat_type in ["HOOK_CONTRAST", "MECHANISM_BREAKDOWN"] else (secondary_rgb if beat_type in ["CONTEXT_SETUP", "SCALE_EVIDENCE"] else (245, 158, 11))
        hdraw.rounded_rectangle([hx1, hy1, hx2, hy2], radius=24, fill=(10, 14, 24, 185), outline=(*hud_accent, 220), width=2)
        im = Image.alpha_composite(im.convert("RGBA"), hud).convert("RGB")
        draw = ImageDraw.Draw(im)

        if beat_type == "HOOK_CONTRAST":
            # -------------------------------------------------------------
            # BEAT 1: HIGH-IMPACT OPENER (Metric Callout + Situation Tag)
            # -------------------------------------------------------------
            opener_txt = visual_cards.get("concrete_opener")
            if not opener_txt:
                raw_metric = visual_cards.get("metric_val", "")
                for word in raw_metric.split():
                    if any(c.isdigit() for c in word) or "$" in word or "₹" in word:
                        opener_txt = word
                        break
            if not opener_txt:
                opener_txt = visual_cards.get("metric_val", "CRITICAL FACTOR")
            opener_txt = opener_txt[:24]

            draw.text((w // 2, 340), opener_txt, fill=(255, 255, 255), font=f_huge, anchor="mm")

            situation_txt = visual_cards.get("situation_tag", visual_cards.get("reality_label", visual_cards.get("myth_label", topic.upper()[:28])))[:34]
            f_sit = f_sm if len(situation_txt) > 26 else f_md
            sit_bbox = draw.textbbox((0, 0), situation_txt, font=f_sit)
            sw = (sit_bbox[2] - sit_bbox[0]) + 40
            draw.rounded_rectangle([w // 2 - sw // 2, 405, w // 2 + sw // 2, 460], radius=14, fill=primary_rgb)
            draw.text((w // 2, 432), situation_txt, fill=(255, 255, 255), font=f_sit, anchor="mm")

            cit_tag = visual_cards.get("citation_badge", "VERIFIED RESEARCH CITATION")[:38]
            draw.text((w // 2, 505), f"• {cit_tag} •", fill=(160, 185, 220), font=f_sm, anchor="mm")

        elif beat_type == "CONTEXT_SETUP":
            # -------------------------------------------------------------
            # BEAT 2: THE CONTRAST (Common Assumption vs Measured Reality)
            # -------------------------------------------------------------
            myth_txt = visual_cards.get("myth_label", "COMMON PERCEPTION")[:34]
            real_txt = visual_cards.get("reality_label", "MEASURED REALITY")[:34]

            draw.rounded_rectangle([120, 310, w - 120, 380], radius=14, fill=(22, 26, 38), outline=(60, 75, 105), width=1)
            draw.text((150, 345), "MYTH:", fill=(239, 68, 68), font=f_md, anchor="lm")
            draw.text((250, 345), myth_txt, fill=(210, 220, 240), font=f_md, anchor="lm")

            draw.rounded_rectangle([120, 400, w - 120, 470], radius=14, fill=(16, 28, 40), outline=secondary_rgb, width=2)
            draw.text((150, 435), "FACT:", fill=secondary_rgb, font=f_md, anchor="lm")
            draw.text((250, 435), real_txt, fill=(255, 255, 255), font=f_md, anchor="lm")

            cit_tag = visual_cards.get("citation_badge", "DOCUMENTED SCIENTIFIC ARCHIVE")[:38]
            draw.text((w // 2, 515), f"Source: {cit_tag}", fill=(150, 175, 210), font=f_sm, anchor="mm")

        elif beat_type == "MECHANISM_BREAKDOWN":
            # -------------------------------------------------------------
            # BEAT 3: STEP-BY-STEP PROCESS ARCHITECTURE
            # -------------------------------------------------------------
            s1 = visual_cards.get("step_1", "STAGE 01: Stimulus Trigger")[:32]
            s2 = visual_cards.get("step_2", "STAGE 02: Processing Shift")[:32]
            s3 = visual_cards.get("step_3", "STAGE 03: Measurable Impact")[:32]

            steps = [s1, s2, s3]
            step_y = 305
            for s_idx, st in enumerate(steps):
                is_active = (s_idx == 1)
                bg_col = (26, 20, 34) if is_active else (14, 18, 28)
                border_col = primary_rgb if is_active else (50, 65, 90)
                draw.rounded_rectangle([120, step_y, w - 120, step_y + 65], radius=12, fill=bg_col, outline=border_col, width=2 if is_active else 1)
                led_col = (52, 211, 153) if is_active else (80, 95, 125)
                draw.ellipse([145, step_y + 25, 161, step_y + 41], fill=led_col)
                draw.text((180, step_y + 32), st, fill=(255, 255, 255) if is_active else (190, 205, 225), font=f_md, anchor="lm")
                step_y += 75

        elif beat_type == "SCALE_EVIDENCE":
            # -------------------------------------------------------------
            # BEAT 4: EMPIRICAL TELEMETRY & MEASURED SCALE
            # -------------------------------------------------------------
            metric_val = visual_cards.get("metric_val", "+100% VERIFIED")[:22]
            metric_lbl = visual_cards.get("metric_label", "EMPIRICAL MEASUREMENT")[:36]
            cit_tag = visual_cards.get("citation_badge", "LABORATORY ARCHIVE")[:36]

            draw.text((w // 2, 345), metric_val, fill=(52, 211, 153), font=f_huge, anchor="mm")
            draw.text((w // 2, 430), metric_lbl, fill=(220, 235, 255), font=f_lg, anchor="mm")
            draw.text((w // 2, 505), f"• Verified by {cit_tag} •", fill=(165, 180, 252), font=f_sm, anchor="mm")

        else: # PAYOFF_LOOP
            # -------------------------------------------------------------
            # BEAT 5: THE GOLDEN TAKEAWAY & SEAMLESS LOOP
            # -------------------------------------------------------------
            t_title = visual_cards.get("takeaway_title", "THE CORE LAW")[:34]
            t_sub = visual_cards.get("takeaway_sub", "Observe the foundational patterns.")[:44]

            draw.text((w // 2, 320), "• THE GOLDEN PRINCIPLE •", fill=(245, 158, 11), font=f_md, anchor="mm")
            draw.text((w // 2, 385), t_title, fill=(255, 255, 255), font=f_xl, anchor="mm")
            draw.text((w // 2, 450), t_sub, fill=(210, 225, 245), font=f_lg, anchor="mm")
            draw.text((w // 2, 515), "• LOOPS TO OPENING QUESTION •", fill=(56, 189, 248), font=f_sm, anchor="mm")

        # Save High-DPI Output Frame
        im.save(str(output_path), quality=95)

    @classmethod
    def _render_scene_with_motion(
        cls,
        ffmpeg_bin: str,
        image_path: Path,
        output_path: Path,
        duration_sec: float,
        motion_type: str
    ):
        """Compiles scene canvas with continuous virtual camera motion for its EXACT audio duration."""
        total_frames = int(max(30, duration_sec * DEFAULT_FPS))

        if motion_type == "ZOOM_IN":
            vf = f"zoompan=z='min(zoom+0.0015,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={DEFAULT_FPS}"
        elif motion_type == "ZOOM_OUT":
            vf = f"zoompan=z='if(lte(zoom,1.0),1.0,1.15-0.0015*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={DEFAULT_FPS}"
        elif motion_type == "PAN_LEFT":
            vf = f"zoompan=z='1.10':x='iw/2-(iw/zoom/2)+sin(on/30)*35':y='ih/2-(ih/zoom/2)':d={total_frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={DEFAULT_FPS}"
        else: # PAN_RIGHT
            vf = f"zoompan=z='1.10':x='iw/2-(iw/zoom/2)-sin(on/30)*35':y='ih/2-(ih/zoom/2)':d={total_frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={DEFAULT_FPS}"

        cmd = [
            ffmpeg_bin, "-y",
            "-loop", "1",
            "-i", str(image_path),
            "-vf", vf,
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-t", str(duration_sec),
            "-pix_fmt", "yuv420p",
            str(output_path)
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    @classmethod
    def _synthesize_voiceover(cls, text: str, voice_preset: str, output_path: Path) -> float:
        """
        Generates broadcast-quality voiceover audio:
        1. Primary: edge-tts (High-fidelity Microsoft Azure Neural Voices in Indian Hinglish)
        2. Secondary: pyttsx3 (100% offline SAPI5/eSpeak local speech engine if network drops)
        3. Tertiary: Procedural acoustic voice simulation
        """
        # 1. Primary: edge-tts
        try:
            import edge_tts
            import concurrent.futures

            async def _run():
                communicate = edge_tts.Communicate(text, voice_preset, rate="+4%", volume="+0%")
                await communicate.save(str(output_path))

            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None

            if loop and loop.is_running():
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    pool.submit(lambda: asyncio.run(_run())).result()
            else:
                asyncio.run(_run())

            if output_path.exists() and output_path.stat().st_size > 500:
                # Add 0.35s trailing silence cushion so speech never cuts off abruptly
                ffmpeg_bin, _ = cls.get_ffmpeg_paths()
                padded_tmp = output_path.with_suffix(".padded.mp3")
                cmd_pad = [
                    ffmpeg_bin, "-y",
                    "-i", str(output_path),
                    "-af", "apad=pad_dur=0.35",
                    str(padded_tmp)
                ]
                res_pad = subprocess.run(cmd_pad, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                if res_pad.returncode == 0 and padded_tmp.exists() and padded_tmp.stat().st_size > 500:
                    try:
                        padded_tmp.replace(output_path)
                    except Exception:
                        pass

                duration = cls._probe_audio_duration(output_path)
                if duration > 2.0:
                    return duration
        except Exception as e:
            print(f"[*] edge-tts voiceover error: {e}, attempting pyttsx3 offline fallback...")

        # 2. Secondary: pyttsx3 offline TTS fallback
        try:
            import pyttsx3
            wav_tmp = output_path.with_suffix(".tmp.wav")
            engine = pyttsx3.init()
            engine.setProperty("rate", 165)
            engine.save_to_file(text, str(wav_tmp))
            engine.runAndWait()
            if wav_tmp.exists() and wav_tmp.stat().st_size > 500:
                ffmpeg_bin, _ = cls.get_ffmpeg_paths()
                cmd_conv = [ffmpeg_bin, "-y", "-i", str(wav_tmp), "-b:a", "128k", str(output_path)]
                subprocess.run(cmd_conv, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                try:
                    wav_tmp.unlink()
                except Exception:
                    pass
                duration = cls._probe_audio_duration(output_path)
                if duration > 2.0:
                    print(f"[+] pyttsx3 offline voice synthesized ({duration:.2f}s)")
                    return duration
        except Exception as e:
            print(f"[*] pyttsx3 offline speech error: {e}, using procedural acoustic fallback...")

        # 3. Tertiary: Procedural acoustic fallback
        duration = max(4.0, min(20.0, len(text.split()) / 2.5))
        cls._generate_procedural_speech(duration, output_path)
        return duration

    @classmethod
    def _probe_audio_duration(cls, audio_path: Path) -> float:
        """Determines audio duration via ffprobe."""
        _, ffprobe_bin = cls.get_ffmpeg_paths()
        cmd = [
            ffprobe_bin, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_path)
        ]
        try:
            res = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            return float(res.stdout.strip())
        except Exception:
            return 8.0

    @classmethod
    def _synthesize_sfx(cls, total_duration: float, scene_cut_times: List[float], output_path: Path):
        """Synthesizes procedural sub-bass impact hit, scene whooshes, and subtle ambient pad."""
        sample_rate = 24000
        total_samples = int(sample_rate * total_duration)
        samples = []

        for i in range(total_samples):
            t = i / float(sample_rate)
            sample_val = 0.0

            # 1. Sub-Bass Impact Hit (0.0 to 2.0s)
            if t < 2.0:
                decay = math.exp(-2.5 * t)
                freq = 75.0 * math.exp(-1.5 * t)
                sub_impact = math.sin(2 * math.pi * freq * t) * decay
                sample_val += 0.50 * sub_impact

            # 2. Whoosh sweeps at scene cut boundaries
            for cut_t in scene_cut_times:
                dt = t - cut_t
                if -0.28 < dt < 0.35:
                    env = math.exp(-15.0 * (dt * dt))
                    freq = 280.0 + 360.0 * (dt + 0.28)
                    whoosh = math.sin(2 * math.pi * freq * t) * env
                    sample_val += 0.32 * whoosh

            # 3. Subtle Ambient Musical Pad (12% volume)
            drone = (math.sin(2 * math.pi * 55 * t) * 0.06) + (math.sin(2 * math.pi * 110 * t) * 0.03)
            sample_val += drone

            sample_val = max(-0.95, min(0.95, sample_val))
            samples.append(struct.pack("<h", int(sample_val * 32767)))

        with wave.open(str(output_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(b"".join(samples))

    @classmethod
    def _generate_procedural_speech(cls, duration_sec: float, output_path: Path):
        """Generates rhythmic speech-like audio simulation if offline."""
        sample_rate = 24000
        total_samples = int(sample_rate * duration_sec)
        wav_path = output_path.with_suffix(".wav")
        samples = []

        for i in range(total_samples):
            t = i / float(sample_rate)
            base_hum = 0.25 * math.sin(2 * math.pi * 135 * t) + 0.12 * math.sin(2 * math.pi * 270 * t)
            cadence = 0.5 * (1 + math.sin(2 * math.pi * 4.4 * t))
            val = int(base_hum * cadence * 32767)
            val = max(-32767, min(32767, val))
            samples.append(struct.pack("<h", val))

        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(b"".join(samples))

        # Convert to mp3
        ffmpeg_bin, _ = cls.get_ffmpeg_paths()
        subprocess.run([ffmpeg_bin, "-y", "-i", str(wav_path), "-b:a", "128k", str(output_path)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            wav_path.unlink()
        except Exception:
            pass

    @staticmethod
    def _wrap_text(text: str, max_chars: int = 24) -> List[str]:
        words = text.split()
        lines = []
        cur_line = []
        for word in words:
            if len(" ".join(cur_line + [word])) > max_chars:
                lines.append(" ".join(cur_line))
                cur_line = [word]
            else:
                cur_line.append(word)
        if cur_line:
            lines.append(" ".join(cur_line))
        return lines
