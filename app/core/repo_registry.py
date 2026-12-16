"""
Central Open-Source Repo & Capability Registry (`REPO_REGISTRY`).

Tracks all 8 integrated open-source generation, sourcing, segmentation,
mapping, rendering, and audio engines with structured I/O contracts,
capability metadata, fallback routing, and live runtime health checks.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import time
from typing import Any, Dict, List, Optional, Tuple

from app.config import BASE_DIR, DATA_DIR
from app.core.kaggle_bridge import KaggleBridge

REMOTION_STUDIO_DIR = BASE_DIR / "engines" / "remotion_studio"
WORLD_GEOJSON_PATH = DATA_DIR / "geo" / "ne_110m_countries.geojson"


def _has_module(mod_name: str) -> bool:
    try:
        return importlib.util.find_spec(mod_name) is not None
    except Exception:
        return False


def _has_binary(*names: str) -> Optional[str]:
    for n in names:
        hit = shutil.which(n)
        if hit:
            return hit
    return None


def _check_flux_schnell_3d(check_network: bool = False) -> Tuple[bool, str]:
    kaggle_url = (os.getenv("KAGGLE_GPU_URL") or os.getenv("KAGGLE_WORKER_URL") or "").strip()
    try:
        kaggle_url = kaggle_url or KaggleBridge.get_worker_url()
    except Exception:
        pass
    nvidia_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if kaggle_url:
        if check_network:
            try:
                health = KaggleBridge.check_worker_health(url=kaggle_url, timeout=4.0, use_cache=False)
                if health.get("online"):
                    return True, f"Kaggle Flux.1-schnell GPU online ({kaggle_url})"
            except Exception as exc:
                if nvidia_key:
                    return True, f"Kaggle probe error ({exc}); NVIDIA Flux fallback configured"
                return False, f"Kaggle GPU offline ({exc})"
        return True, f"Kaggle worker URL configured ({kaggle_url})"
    if nvidia_key:
        return True, "NVIDIA NIM Flux API configured"
    return False, "No KAGGLE_WORKER_URL in DB/env or NVIDIA_API_KEY; reroutes to web_photo_vision / yt_broll_cutter"


def _check_ltx_video_3d(check_network: bool = False) -> Tuple[bool, str]:
    kaggle_url = (os.getenv("KAGGLE_GPU_URL") or os.getenv("KAGGLE_WORKER_URL") or "").strip()
    try:
        kaggle_url = kaggle_url or KaggleBridge.get_worker_url()
    except Exception:
        pass
    if not kaggle_url:
        return False, "LTX-Video requires active Kaggle T4 GPU worker; reroutes to yt_broll_cutter / web_photo_vision"
    if check_network:
        try:
            health = KaggleBridge.check_worker_health(url=kaggle_url, timeout=4.0, use_cache=False)
            if health.get("online"):
                return True, f"Kaggle LTX-Video worker online ({kaggle_url})"
            return False, f"Kaggle GPU worker offline ({health.get('status')}); reroutes to yt_broll_cutter"
        except Exception as exc:
            return False, f"Kaggle probe failed ({exc})"
    return True, f"Kaggle worker URL configured for LTX-Video ({kaggle_url})"


def _check_web_photo_vision(check_network: bool = False) -> Tuple[bool, str]:
    has_cv2 = _has_module("cv2")
    has_traf = _has_module("trafilatura")
    has_ddg = _has_module("ddgs") or _has_module("duckduckgo_search")
    has_httpx = _has_module("httpx")
    has_pil = _has_module("PIL")
    ok = has_cv2 and has_httpx and has_pil
    details = (
        f"cv2={has_cv2}, trafilatura={has_traf}, ddg={has_ddg}, "
        f"vision_gate={bool((os.getenv('OPENAI_API_KEY') or os.getenv('NVIDIA_API_KEY') or '').strip())}"
    )
    return ok, details


def _check_yt_broll_cutter(check_network: bool = False) -> Tuple[bool, str]:
    has_ytdlp = _has_module("yt_dlp")
    has_scene = _has_module("scenedetect")
    ffmpeg_ok = bool(_has_binary("ffmpeg") or _has_module("imageio_ffmpeg"))
    ok = has_ytdlp and ffmpeg_ok
    return ok, f"yt_dlp={has_ytdlp}, pyscenedetect={has_scene}, ffmpeg={ffmpeg_ok}"


def _check_rembg_4d_cutout(check_network: bool = False) -> Tuple[bool, str]:
    has_rembg = _has_module("rembg")
    has_ort = _has_module("onnxruntime")
    has_cv2 = _has_module("cv2")
    return (has_rembg and has_ort and has_cv2), f"rembg={has_rembg}, onnxruntime={has_ort}, haar_guard={has_cv2}"


def _check_world_tactical_map(check_network: bool = False) -> Tuple[bool, str]:
    geo_exists = WORLD_GEOJSON_PATH.is_file()
    has_cv2 = _has_module("cv2")
    has_shapely = _has_module("shapely")
    ffmpeg_ok = bool(_has_binary("ffmpeg") or _has_module("imageio_ffmpeg"))
    ok = geo_exists and has_cv2 and ffmpeg_ok
    return ok, f"ne_110m_geojson={geo_exists}, cv2={has_cv2}, shapely={has_shapely}, ffmpeg={ffmpeg_ok}"


def _check_remotion_3d_stage(check_network: bool = False) -> Tuple[bool, str]:
    has_node = bool(_has_binary("node"))
    has_pkg = (REMOTION_STUDIO_DIR / "package.json").is_file()
    has_modules = (REMOTION_STUDIO_DIR / "node_modules" / "@remotion").is_dir()
    ok = has_node and has_pkg and has_modules
    return ok, f"node={has_node}, package_json={has_pkg}, node_modules={has_modules}"


def _check_voice_sync_sfx(check_network: bool = False) -> Tuple[bool, str]:
    has_edge = _has_module("edge_tts")
    has_fw = _has_module("faster_whisper")
    ffmpeg_ok = bool(_has_binary("ffmpeg") or _has_module("imageio_ffmpeg"))
    ok = has_edge and ffmpeg_ok
    return ok, f"edge_tts={has_edge}, faster_whisper={has_fw}, ffmpeg={ffmpeg_ok}"


_HEALTH_CHECKERS = {
    "flux_schnell_3d": _check_flux_schnell_3d,
    "ltx_video_3d": _check_ltx_video_3d,
    "web_photo_vision": _check_web_photo_vision,
    "yt_broll_cutter": _check_yt_broll_cutter,
    "rembg_4d_cutout": _check_rembg_4d_cutout,
    "world_tactical_map": _check_world_tactical_map,
    "remotion_3d_stage": _check_remotion_3d_stage,
    "voice_sync_sfx": _check_voice_sync_sfx,
}


REPO_REGISTRY: Dict[str, Dict[str, Any]] = {
    "flux_schnell_3d": {
        "engine_id": "flux_schnell_3d",
        "repo_slug": "black-forest-labs/FLUX.1-schnell",
        "category": "ai_3d_keyframe",
        "strengths": (
            "Cohesive 3D stylized keyframes & dramatic metaphorical scenes via Kaggle T4 GPU or NVIDIA NIM."
        ),
        "input_contract": {
            "required": ["prompt", "out_path"],
            "optional": ["steps", "style_bible", "timeout_sec"],
        },
        "output_contract": {
            "artifact_type": "image/jpeg",
            "fields": ["local_path", "source_name", "credit_domain", "focal_x", "focal_y", "object_position"],
        },
        "timeout_sec": 55.0,
        "fallback_engines": ["web_photo_vision", "yt_broll_cutter"],
    },
    "ltx_video_3d": {
        "engine_id": "ltx_video_3d",
        "repo_slug": "Lightricks/LTX-Video",
        "category": "ai_3d_motion",
        "strengths": "Animated 3D motion B-roll clips on Kaggle GPU for hero/twist beats.",
        "input_contract": {
            "required": ["prompt", "duration_sec", "out_path"],
            "optional": ["steps", "timeout_sec"],
        },
        "output_contract": {
            "artifact_type": "video/mp4",
            "fields": ["video_path", "local_path", "source_name", "focal_x", "focal_y", "object_position"],
        },
        "timeout_sec": 75.0,
        "fallback_engines": ["yt_broll_cutter", "flux_schnell_3d", "web_photo_vision"],
    },
    "web_photo_vision": {
        "engine_id": "web_photo_vision",
        "repo_slug": "adbar/trafilatura + ddgs + opencv-haar-saliency",
        "category": "real_world_media",
        "strengths": (
            "Live editorial article/photo scraping, Vision relevance gate, and smart Haar face + saliency 9:16 focal crop."
        ),
        "input_contract": {
            "required": ["topic", "niche", "shot_plan"],
            "optional": ["relaxed_vision", "timeout_sec", "task_dir"],
        },
        "output_contract": {
            "artifact_type": "image/jpeg",
            "fields": ["local_path", "credit_domain", "publisher_name", "focal_x", "focal_y", "object_position", "is_landscape"],
        },
        "timeout_sec": 42.0,
        "fallback_engines": ["yt_broll_cutter", "flux_schnell_3d"],
    },
    "yt_broll_cutter": {
        "engine_id": "yt_broll_cutter",
        "repo_slug": "yt-dlp/yt-dlp + Breakthrough/PySceneDetect",
        "category": "video_broll",
        "strengths": "Fast 3-5s fair-use YouTube action clips, sharp mid-frames, and smart face/saliency focal framing.",
        "input_contract": {
            "required": ["topic", "max_items"],
            "optional": ["niche", "include_clip", "timeout_sec", "dest_dir"],
        },
        "output_contract": {
            "artifact_type": "video/mp4",
            "fields": ["video_path", "local_path", "yt_channel", "credit_domain", "focal_x", "focal_y", "object_position"],
        },
        "timeout_sec": 12.0,
        "fallback_engines": ["web_photo_vision", "flux_schnell_3d"],
    },
    "rembg_4d_cutout": {
        "engine_id": "rembg_4d_cutout",
        "repo_slug": "danielgatis/rembg + microsoft/onnxruntime",
        "category": "foreground_segmentation",
        "strengths": "Portrait-guarded RGBA cutouts for 4D depth parallax and paper collage overlays.",
        "input_contract": {
            "required": ["image_path"],
            "optional": ["outline_px", "grayscale_subject", "require_portrait"],
        },
        "output_contract": {
            "artifact_type": "image/png",
            "fields": ["cutout_path"],
        },
        "timeout_sec": 12.0,
        "fallback_engines": ["web_photo_vision"],
    },
    "world_tactical_map": {
        "engine_id": "world_tactical_map",
        "repo_slug": "nvkelso/natural-earth-vector + remotion-three + cobe",
        "category": "geospatial_animation",
        "strengths": "Zoom-in tactical country/corridor MP4 maps & 3D globe vectors from Natural Earth 110m GeoJSON.",
        "input_contract": {
            "required": ["output_mp4_path", "map_spec"],
            "optional": ["duration_sec", "fps"],
        },
        "output_contract": {
            "artifact_type": "video/mp4",
            "fields": ["map_video_path", "locationName", "coordinatesText", "originCoords", "destCoords"],
        },
        "timeout_sec": 10.0,
        "fallback_engines": ["web_photo_vision"],
    },
    "remotion_3d_stage": {
        "engine_id": "remotion_3d_stage",
        "repo_slug": "remotion-dev/remotion + pmndrs/react-three-fiber + rough-stuff/rough",
        "category": "video_compositor",
        "strengths": "1080x1920 9:16 30fps multi-layout compositor consuming 100 modular templates and theme tokens.",
        "input_contract": {
            "required": ["scene_spec", "remotion_props_path", "out_path"],
            "optional": ["gl_backend", "timeout_sec"],
        },
        "output_contract": {
            "artifact_type": "video/mp4",
            "fields": ["raw_visuals_path", "remotion_props_path"],
        },
        "timeout_sec": 240.0,
        "fallback_engines": [],
    },
    "voice_sync_sfx": {
        "engine_id": "voice_sync_sfx",
        "repo_slug": "rany2/edge-tts + SYSTRAN/faster-whisper",
        "category": "audio_alignment_sfx",
        "strengths": "Expressive Hinglish speech synthesis, word-level boundary alignment, and beat-locked spatial SFX.",
        "input_contract": {
            "required": ["shots_plan", "voice", "workspace"],
            "optional": ["rate", "pitch", "music_bed"],
        },
        "output_contract": {
            "artifact_type": "audio/wav",
            "fields": ["beats", "audio_path", "total_duration_sec", "sfx_events"],
        },
        "timeout_sec": 45.0,
        "fallback_engines": [],
    },
}


def get_engine_contract(engine_id: str) -> Dict[str, Any]:
    """Returns a shallow copy of the contract entry for an engine in `REPO_REGISTRY`."""
    if engine_id not in REPO_REGISTRY:
        raise KeyError(f"Unknown engine_id in REPO_REGISTRY: {engine_id}")
    return dict(REPO_REGISTRY[engine_id])


def check_engine_health(engine_id: str, check_network: bool = False) -> Dict[str, Any]:
    """Runs bounded live runtime health verification for one registered engine."""
    contract = get_engine_contract(engine_id)
    fn = _HEALTH_CHECKERS[engine_id]
    t0 = time.monotonic()
    try:
        online, details = fn(check_network=check_network)
    except Exception as exc:
        online, details = False, f"probe_exception: {exc}"
    latency_ms = round((time.monotonic() - t0) * 1000.0, 2)
    return {
        "engine_id": engine_id,
        "repo_slug": contract["repo_slug"],
        "category": contract["category"],
        "online": bool(online),
        "details": details,
        "latency_ms": latency_ms,
        "fallback_engines": list(contract["fallback_engines"]),
    }


def check_all_engines(check_network: bool = False) -> Dict[str, Dict[str, Any]]:
    """Checks live health for every engine in `REPO_REGISTRY`."""
    return {eid: check_engine_health(eid, check_network=check_network) for eid in REPO_REGISTRY}


def select_best_engine_for_beat(
    beat_layout: str,
    visual_style: str = "auto_director",
    health_map: Optional[Dict[str, Dict[str, Any]]] = None,
    has_geo: bool = False,
) -> Tuple[str, List[str]]:
    """
    Selects the primary engine and ordered fallbacks for a beat layout using
    live health status so offline GPU nodes reroute immediately without blocking.
    """
    health = health_map if health_map is not None else check_all_engines(check_network=False)
    style = (visual_style or "auto_director").lower()
    layout = (beat_layout or "full_bleed_broll").lower()

    if has_geo or layout in ("tactical_geo_map", "tactical_map", "geo_vector_map", "three_d_globe"):
        candidates = ["world_tactical_map", "web_photo_vision", "yt_broll_cutter"]
    elif layout in ("four_d_portrait_depth", "four_d_depth_scene"):
        candidates = ["rembg_4d_cutout", "web_photo_vision", "flux_schnell_3d"]
    elif layout in ("three_d_explainer",) or style == "three_d_explainer":
        candidates = ["ltx_video_3d", "flux_schnell_3d", "yt_broll_cutter", "web_photo_vision"]
    elif layout in ("rapid_broll_montage",):
        candidates = ["yt_broll_cutter", "web_photo_vision", "ltx_video_3d"]
    else:
        candidates = ["web_photo_vision", "yt_broll_cutter", "flux_schnell_3d"]

    online_order = [eid for eid in candidates if health.get(eid, {}).get("online", False)]
    offline_tail = [eid for eid in candidates if eid not in online_order]
    ordered = online_order + offline_tail
    if not ordered:
        ordered = ["web_photo_vision", "yt_broll_cutter"]
    return ordered[0], ordered[1:]
