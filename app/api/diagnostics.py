"""
Phase 4 Diagnostic API Router (`GET /api/health/engines` + `POST /api/test-block`).
Allows fast, isolated 1-unit verification of every production block without full renders.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Dict

import cv2
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.config import BASE_DIR, DATA_DIR, STAGING_DIR
from app.core.block_c_t2v import BlockCT2VError, BlockCVideoClient
from app.core.remotion_engine import RemotionEngine
from app.database import get_iso_now

router = APIRouter(tags=["diagnostics"])

DIAG_MEDIA_DIR = STAGING_DIR / "block_tests"


class BlockTestRequest(BaseModel):
    block: str
    sample_input: str = ""


def _has_mod(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def _has_ffmpeg() -> bool:
    return bool(shutil.which("ffmpeg") or _has_mod("static_ffmpeg") or _has_mod("imageio_ffmpeg"))


@router.get("/api/health/engines")
def get_engines_health() -> Dict[str, Any]:
    """
    Live status of all 6 core Empire production engines:
    `research`, `tts`, `block_a_media`, `block_b_map`, `block_c_t2v_gpu`, `remotion`.
    """
    has_llm = bool(
        (os.getenv("NVIDIA_API_KEY") or "").strip()
        or (os.getenv("GEMINI_API_KEY") or "").strip()
        or (os.getenv("GROQ_API_KEY") or "").strip()
    )
    has_traf = _has_mod("trafilatura")
    has_yt_tx = _has_mod("youtube_transcript_api")
    has_ddg = _has_mod("ddgs") or _has_mod("duckduckgo_search")
    research_ok = _has_mod("httpx") and (has_traf or has_ddg or has_llm)

    has_edge_tts = _has_mod("edge_tts")
    has_whisper = _has_mod("faster_whisper")
    ffmpeg_ok = _has_ffmpeg()
    tts_ok = has_edge_tts and ffmpeg_ok

    has_cv2 = _has_mod("cv2")
    has_pil = _has_mod("PIL")
    has_ytdlp = _has_mod("yt_dlp")
    block_a_ok = has_cv2 and has_pil and (has_ytdlp or has_traf or has_ddg)

    geo_path_1 = DATA_DIR / "geo" / "ne_110m_countries.geojson"
    geo_path_2 = BASE_DIR / "app" / "assets" / "geo" / "world_countries.geojson"
    geo_exists = geo_path_1.is_file() or geo_path_2.is_file()
    block_b_ok = geo_exists and has_cv2

    try:
        c_health = BlockCVideoClient.check_readiness()
    except Exception as exc:
        c_health = {"online": False, "t2v_ready": False, "provider": "kaggle_t2v", "reason": f"{type(exc).__name__}: {exc}"}
    block_c_ok = bool(c_health.get("online"))

    try:
        rem_ok, rem_msg = RemotionEngine.is_available()
    except Exception as exc:
        rem_ok, rem_msg = False, f"{type(exc).__name__}: {exc}"

    engines: Dict[str, Dict[str, Any]] = {
        "research": {
            "status": "ONLINE" if research_ok else "DEGRADED",
            "online": bool(research_ok),
            "label": "4-Stage Deep Research + Fact Vault",
            "details": f"trafilatura={has_traf}, yt_transcript={has_yt_tx}, ddg={has_ddg}, llm_key={has_llm}",
        },
        "tts": {
            "status": "ONLINE" if tts_ok else "OFFLINE",
            "online": bool(tts_ok),
            "label": "Hinglish Audio Engine + Whisper Align",
            "details": f"edge_tts={has_edge_tts}, faster_whisper={has_whisper}, ffmpeg={ffmpeg_ok}",
        },
        "block_a_media": {
            "status": "ONLINE" if block_a_ok else "OFFLINE",
            "online": bool(block_a_ok),
            "label": "Block A: Documentary Media & YT B-Roll",
            "details": f"yt_dlp={has_ytdlp}, cv2={has_cv2}, pillow={has_pil}",
        },
        "block_b_map": {
            "status": "ONLINE" if block_b_ok else "OFFLINE",
            "online": bool(block_b_ok),
            "label": "Block B: 2.5D GeoJSON Tactical Map",
            "details": f"geojson={geo_exists}, cv2={has_cv2}",
        },
        "block_c_t2v_gpu": {
            "status": "ONLINE" if block_c_ok else "OFFLINE",
            "online": bool(block_c_ok),
            "t2v_ready": bool(c_health.get("t2v_ready", block_c_ok)),
            "provider": c_health.get("provider", "kaggle_t2v"),
            "url": c_health.get("url", ""),
            "gpu": c_health.get("gpu", ""),
            "label": "Block C: Direct 3D/2D T2V GPU",
            "details": (
                f"{c_health.get('provider', 'kaggle_t2v')} ({c_health.get('gpu') or c_health.get('url') or 'ready'})"
                if block_c_ok
                else str(c_health.get("reason") or "GPU endpoint offline or not configured")
            ),
        },
        "remotion": {
            "status": "ONLINE" if rem_ok else "OFFLINE",
            "online": bool(rem_ok),
            "label": "Remotion 1080x1920 Studio",
            "details": rem_msg,
        },
    }

    return {
        "status": "ok",
        "checked_at": get_iso_now(),
        "engines": engines,
        **engines,
    }


@router.post("/api/test-block")
def test_single_block(req: BlockTestRequest) -> Dict[str, Any]:
    """Runs an isolated 1-unit fast test for `research`, `tts`, `map`, or `t2v`."""
    block = (req.block or "").strip().lower()
    sample = (req.sample_input or "").strip()
    DIAG_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    stamp = f"{int(time.time())}_{uuid.uuid4().hex[:6]}"

    if block == "research":
        topic = sample or "India semiconductor mission 2026"
        try:
            from app.core.fact_vault import FactVaultEngine

            res = FactVaultEngine.run_deep_research(topic, workspace=DIAG_MEDIA_DIR / f"research_{stamp}")
            facts = res.get("fact_vault") or []
            sample_beats = [
                {
                    "beat_index": idx,
                    "headline": str(f.get("entity") or topic)[:48],
                    "fact": str(f.get("fact") or "")[:220],
                    "entity": f.get("entity", ""),
                    "context": f.get("context", ""),
                    "year": f.get("year", ""),
                    "source_name": f.get("source_name", "Editorial Archive"),
                }
                for idx, f in enumerate(facts[:2])
            ]
            return {
                "ok": True,
                "block": "research",
                "topic": topic,
                "source_count": int(res.get("sources_count") or 0),
                "articles_count": int(res.get("articles_count") or 0),
                "has_wikipedia_timeline": bool(res.get("has_wikipedia_timeline")),
                "youtube_transcripts_count": int(res.get("youtube_transcripts_count") or 0),
                "fact_count": len(facts),
                "sample_beats": sample_beats,
                "elapsed_sec": res.get("elapsed_sec", 0.0),
            }
        except Exception as exc:
            return {"ok": False, "block": "research", "error": f"{type(exc).__name__}: {exc}"}

    if block == "tts":
        text_in = sample or "2026 mein India ka semiconductor mission 76000 crore cross kar gaya."
        from app.core.audio_engine import AudioEngine

        normalized_preview = AudioEngine.clean_spoken_text(
            AudioEngine.expand_abbreviations(text_in),
            caption_text=text_in,
            headline_text=text_in,
        )
        out_mp3 = DIAG_MEDIA_DIR / f"tts_{stamp}.mp3"
        try:
            synth = AudioEngine.synthesize_beat_speech_sync(
                text_in,
                out_mp3,
                voice="hi-IN-MadhurNeural",
                tts_text_override=normalized_preview,
                provider="edge",
            )
            return {
                "ok": True,
                "block": "tts",
                "normalized_text": synth.get("tts_text") or normalized_preview,
                "duration_sec": round(float(synth.get("duration_sec") or 0.0), 2),
                "audio_url": f"/api/diagnostics/media/{out_mp3.name}",
                "provider": synth.get("provider", "edge-tts"),
            }
        except Exception as exc:
            return {
                "ok": False,
                "block": "tts",
                "normalized_text": normalized_preview,
                "error": f"{type(exc).__name__}: {exc}",
            }

    if block == "map":
        loc_text = sample or "Strait of Hormuz Iran Oman maritime corridor"
        from app.core.tactical_map_renderer import TacticalMapRenderer, extract_tactical_map_spec

        beat = {"headline": loc_text, "caption_hinglish": loc_text, "location": loc_text}
        spec = extract_tactical_map_spec(loc_text, [beat], 0)
        if not spec:
            return {
                "ok": False,
                "block": "map",
                "status": "NO_GEO_MATCH",
                "message": f"NO_GEO_MATCH: No resolvable country/city found in '{loc_text}'.",
            }
        mp4_path = DIAG_MEDIA_DIR / f"map_{stamp}.mp4"
        jpg_path = DIAG_MEDIA_DIR / f"map_{stamp}.jpg"
        rendered = TacticalMapRenderer.render_clip(mp4_path, spec, duration_sec=1.6)
        if not rendered or not Path(rendered).is_file():
            return {"ok": False, "block": "map", "status": "ERROR", "error": "Map renderer returned no output file"}

        cap = cv2.VideoCapture(str(rendered))
        try:
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            if total > 2:
                cap.set(cv2.CAP_PROP_POS_FRAMES, total // 2)
            ok_f, frame = cap.read()
            if ok_f and frame is not None and frame.size > 0:
                cv2.imwrite(str(jpg_path), frame)
        finally:
            cap.release()

        return {
            "ok": True,
            "block": "map",
            "status": "OK",
            "title": spec.get("title", ""),
            "markers": [m.get("label") for m in (spec.get("markers") or [])],
            "preview_url": f"/api/diagnostics/media/{jpg_path.name}" if jpg_path.is_file() else "",
            "video_url": f"/api/diagnostics/media/{mp4_path.name}",
        }

    if block == "t2v":
        prompt_seed = sample or "Isometric 3D semiconductor wafer lithography laser beam cleanroom"
        out_mp4 = DIAG_MEDIA_DIR / f"t2v_{stamp}.mp4"
        try:
            res = BlockCVideoClient.generate_clip(
                entity=prompt_seed,
                context=prompt_seed,
                action="smooth dynamic orbital camera push-in",
                topic=prompt_seed,
                style="3d_explainer",
                duration_sec=3.0,
                out_path=out_mp4,
                strict=True,
            )
            return {
                "ok": True,
                "block": "t2v",
                "status": "OK",
                "provider": res.get("provider"),
                "engine_used": res.get("engine_used"),
                "prompt": res.get("prompt"),
                "validation": res.get("validation"),
                "video_url": f"/api/diagnostics/media/{out_mp4.name}",
            }
        except BlockCT2VError as exc:
            return {"ok": False, "block": "t2v", "status": "ERROR", "error": str(exc)}
        except Exception as exc:
            return {"ok": False, "block": "t2v", "status": "ERROR", "error": f"{type(exc).__name__}: {exc}"}

    raise HTTPException(status_code=400, detail=f"Unsupported block '{block}'. Expected one of: research, tts, map, t2v")


@router.api_route("/api/diagnostics/media/{filename}", methods=["GET", "HEAD"])
def serve_diagnostic_media(filename: str):
    """Serves generated 1-unit block tester media previews safely from `staging/block_tests`."""
    safe_name = Path(filename).name
    target = (DIAG_MEDIA_DIR / safe_name).resolve()
    root_resolved = DIAG_MEDIA_DIR.resolve()
    if root_resolved not in target.parents or not target.is_file():
        raise HTTPException(status_code=404, detail=f"Diagnostic media '{safe_name}' not found")
    ext = target.suffix.lower()
    media_type = (
        "video/mp4" if ext == ".mp4"
        else "audio/mpeg" if ext == ".mp3"
        else "image/png" if ext == ".png"
        else "image/jpeg"
    )
    return FileResponse(target, media_type=media_type, headers={"Cache-Control": "no-store"})
