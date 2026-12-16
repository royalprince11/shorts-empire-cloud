"""
Phase 3: Provider-Agnostic Block C Direct Text-to-Video Client & 3D/2D Prompt Architect.

Supports swapping smoothly across GPU providers (`kaggle_t2v` default, `cloud_gpu_t2v`, `veo_api`)
strictly from runtime config without altering pipeline code.

Zero Silent Fallback Guarantee:
- In `three_d_explainer` (or strict Block C) mode when GPU is ONLINE, HTTP errors / timeouts log
  the exact endpoint, status code, and response body clearly and raise `BlockCT2VError`
  instead of silently substituting web photo cards.
- In Hybrid Documentary mode when GPU is OFFLINE, cleanly logs `BLOCK_C_OFFLINE_SKIP` so the
  beat hands over gracefully to Block A / Block B.
"""
from __future__ import annotations

import base64
import logging
import os
import random
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import cv2
import httpx
import numpy as np

from app.core.kaggle_bridge import KaggleBridge

log = logging.getLogger(__name__)


class BlockCT2VError(RuntimeError):
    """Explicit fatal/logged Block C Direct T2V error (prevents silent web photo fallback)."""


_STYLE_PRESETS = {
    "3d_explainer": (
        "3D isometric documentary explainer animation, Blender Cycles Octane volumetric render, "
        "smooth clay-matte and brushed metallic textures, clean high-contrast cinematic studio rim lighting, "
        "smooth dynamic orbital camera push-in, crisp focal depth"
    ),
    "2d_motion": (
        "sleek high-contrast 2D/2.5D editorial vector motion graphics animation, clean geometric layers, "
        "illuminated trajectory arcs on dark obsidian slate backdrop, smooth kinetic pan and parallax depth"
    ),
}


def build_t2v_prompt(
    entity: str = "",
    context: str = "",
    action: str = "",
    *,
    style: str = "3d_explainer",
    topic: str = "",
) -> str:
    """
    Phase 3 Prompt Architect:
    Converts a beat's `entity + context + action` into a high-motion 9:16 Direct T2V prompt
    with zero on-screen text and zero watermarks.
    """
    canon_style = "2d_motion" if str(style or "").strip().lower() in ("2d", "2d_motion", "motion_2d") else "3d_explainer"
    preset = _STYLE_PRESETS[canon_style]
    parts = [p.strip() for p in (entity, context, action) if str(p or "").strip()]
    subject_clause = ", ".join(dict.fromkeys(parts)) if parts else (topic.strip() or "cinematic mechanism breakdown")
    return (
        f"{subject_clause}. {preset}, continuous smooth subject & camera motion, "
        f"vertical 9:16 portrait composition, strictly zero text, no letters, no numbers, no logos, no watermark."
    )


def validate_t2v_clip(video_path: Path) -> Tuple[bool, str, Dict[str, Any]]:
    """
    OpenCV Post-Download Sanity Gate:
    Verifies every returned Block C `.mp4` has > 12 decodable frames, non-blank visual contrast
    (`std_dev >= 14.0`, `mean_brightness >= 12.0`), and real motion between frames (`diff >= 1.5`).
    """
    vp = Path(video_path) if video_path else None
    if not vp or not vp.is_file() or vp.stat().st_size < 4096:
        return False, "Missing or undersized MP4 clip", {}

    cap = cv2.VideoCapture(str(vp))
    frames = []
    try:
        if not cap.isOpened():
            return False, "OpenCV failed to open MP4 stream", {}
        while True:
            ok, bgr = cap.read()
            if not ok or bgr is None or bgr.size == 0:
                break
            frames.append(bgr)
    finally:
        cap.release()

    frame_count = len(frames)
    if frame_count <= 12:
        return False, f"Insufficient frames: {frame_count} <= 12", {"frame_count": frame_count}

    picks = sorted({0, frame_count // 4, frame_count // 2, (3 * frame_count) // 4, frame_count - 1})
    stds = []
    brights = []
    diffs = []
    prev = None
    for idx in picks:
        bgr = frames[idx]
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        brights.append(float(np.mean(gray)))
        stds.append(float(np.std(gray)))
        if prev is not None:
            diffs.append(float(np.mean(np.abs(bgr.astype(np.float32) - prev.astype(np.float32)))))
        prev = bgr

    min_b = min(brights)
    min_std = min(stds)
    max_diff = max(diffs) if diffs else 0.0
    metrics = {
        "frame_count": frame_count,
        "min_brightness": round(min_b, 2),
        "min_std_dev": round(min_std, 2),
        "max_frame_diff": round(max_diff, 2),
    }
    if min_b < 12.0:
        return False, f"Near-black clip (min_brightness={min_b:.2f} < 12)", metrics
    if min_std < 14.0:
        return False, f"Blank/flat clip (min_std_dev={min_std:.2f} < 14)", metrics
    if max_diff < 1.5:
        return False, f"Static/frozen clip (max_frame_diff={max_diff:.2f} < 1.5)", metrics
    return True, "Validated moving MP4", metrics


class BlockCVideoClient:
    """Provider-agnostic Direct Text-to-Video client (`kaggle_t2v` | `cloud_gpu_t2v` | `veo_api`)."""

    SUPPORTED_PROVIDERS = ("kaggle_t2v", "cloud_gpu_t2v", "veo_api")
    REQUEST_TIMEOUT = httpx.Timeout(connect=15.0, read=180.0, write=30.0, pool=15.0)

    @classmethod
    def resolve_provider_and_endpoint(
        cls,
        provider_override: Optional[str] = None,
        endpoint_override: Optional[str] = None,
    ) -> Tuple[str, str]:
        """Resolves active Block C provider + endpoint URL from Settings DB / env / KaggleBridge."""
        prov = (provider_override or os.getenv("BLOCK_C_PROVIDER") or "").strip().lower()
        ep_url = (endpoint_override or os.getenv("BLOCK_C_ENDPOINT_URL") or "").strip().rstrip("/")
        if not prov or not ep_url:
            try:
                from app.database import get_db
                with get_db() as conn:
                    rows = conn.execute(
                        "SELECT key, value FROM supervisor_settings WHERE key IN ('block_c_provider', 'block_c_endpoint_url')"
                    ).fetchall()
                    kv = {r["key"]: str(r["value"] or "").strip() for r in rows}
                prov = prov or kv.get("block_c_provider", "").lower()
                ep_url = ep_url or kv.get("block_c_endpoint_url", "").rstrip("/")
            except Exception:
                pass

        if prov not in cls.SUPPORTED_PROVIDERS:
            prov = "kaggle_t2v"
        if prov == "kaggle_t2v" and not ep_url:
            ep_url = KaggleBridge.get_worker_url()
        return prov, ep_url

    @classmethod
    def check_readiness(
        cls,
        provider: Optional[str] = None,
        endpoint_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        prov, base_url = cls.resolve_provider_and_endpoint(provider, endpoint_url)
        if not base_url:
            return {"online": False, "t2v_ready": False, "provider": prov, "url": "", "reason": "No GPU endpoint URL configured"}
        try:
            with httpx.Client(timeout=5.0, follow_redirects=True) as client:
                r = client.get(f"{base_url}/health")
                if r.status_code == 200:
                    data = r.json()
                    is_ok = bool(data.get("online", True)) or str(data.get("status", "")).lower() == "ok"
                    t2v_ok = bool(data.get("t2v_ready", "/gpu/generate-t2v" in (data.get("endpoints") or []) or "/gpu/animate-3d" in (data.get("endpoints") or [])))
                    return {
                        "online": is_ok,
                        "t2v_ready": t2v_ok,
                        "provider": prov,
                        "url": base_url,
                        "gpu": data.get("gpu") or data.get("gpu_summary") or "",
                        "endpoints": data.get("endpoints") or [],
                    }
                return {"online": False, "t2v_ready": False, "provider": prov, "url": base_url, "reason": f"HTTP {r.status_code}"}
        except Exception as exc:
            return {"online": False, "t2v_ready": False, "provider": prov, "url": base_url, "reason": f"{type(exc).__name__}: {exc}"}

    @classmethod
    def _post_t2v(
        cls,
        base_url: str,
        payload: Dict[str, Any],
        timeout: Optional[httpx.Timeout] = None,
    ) -> Tuple[int, str, bytes]:
        """Executes Direct T2V HTTP call with 1 automatic retry on transient network drops ONLY."""
        eff_timeout = timeout or cls.REQUEST_TIMEOUT
        ep = f"{base_url.rstrip('/')}/gpu/generate-t2v"
        last_exc: Optional[Exception] = None
        for attempt in range(2):
            try:
                with httpx.Client(timeout=eff_timeout, follow_redirects=True) as client:
                    r = client.post(ep, json=payload)
                    if r.status_code >= 400:
                        body_txt = (r.text or "")[:600]
                        log.error("[BlockC-T2V] Endpoint %s returned HTTP %d: %s", ep, r.status_code, body_txt)
                        raise BlockCT2VError(f"Block C Direct T2V failed at {ep} (HTTP {r.status_code}): {body_txt}")
                    data = r.json()
                    b64 = data.get("video_b64")
                    if not b64:
                        log.error("[BlockC-T2V] Endpoint %s returned HTTP 200 without video_b64: %s", ep, str(data)[:400])
                        raise BlockCT2VError(f"Block C {ep} returned 200 without video_b64")
                    return r.status_code, str(data.get("engine_used") or "LTX-Video-T2V"), base64.b64decode(b64)
            except (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError, httpx.TransportError) as exc:
                last_exc = exc
                if attempt == 0:
                    log.warning("[BlockC-T2V] Transient network drop on %s (%s); retrying once...", ep, type(exc).__name__)
                    time.sleep(1.0)
                    continue
                log.error("[BlockC-T2V] Transport failure after retry at %s (%s: %s)", ep, type(exc).__name__, exc)
                raise BlockCT2VError(f"Block C {ep} transport failure: {type(exc).__name__}: {exc}") from exc
        raise BlockCT2VError(f"Block C {ep} unreachable: {last_exc}")

    @classmethod
    def generate_clip(
        cls,
        *,
        entity: str = "",
        context: str = "",
        action: str = "",
        topic: str = "",
        style: str = "3d_explainer",
        duration_sec: float = 3.0,
        aspect_ratio: str = "9:16",
        seed: Optional[int] = None,
        out_path: Optional[Path] = None,
        strict: bool = True,
        provider: Optional[str] = None,
        endpoint_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generates and validates a 9:16 Direct Text-to-Video clip for a single beat.
        - `strict=True` (3D Explainer / explicit Block C lock): raises `BlockCT2VError` on offline or HTTP error (NEVER silent web photo fallback).
        - `strict=False` (Hybrid Documentary): logs `BLOCK_C_OFFLINE_SKIP` if GPU `/health` is unreachable so beat hands over cleanly to Block A/B.
        """
        prov, base_url = cls.resolve_provider_and_endpoint(provider, endpoint_url)
        readiness = cls.check_readiness(provider=prov, endpoint_url=base_url)

        if not readiness.get("online"):
            reason = readiness.get("reason", "offline")
            if not strict:
                log.info("BLOCK_C_OFFLINE_SKIP (%s: %s) -> routing beat cleanly to Block A/B", prov, reason)
                return {"status": "BLOCK_C_OFFLINE_SKIP", "video_path": None, "provider": prov, "reason": reason}
            raise BlockCT2VError(f"Block C GPU offline ({prov} at '{base_url}'): {reason}")

        if prov == "veo_api" and not base_url:
            raise BlockCT2VError("veo_api provider selected without endpoint URL")

        canon_style = "2d_motion" if str(style or "").strip().lower() in ("2d", "2d_motion", "motion_2d") else "3d_explainer"
        prompt = build_t2v_prompt(entity=entity, context=context, action=action, style=canon_style, topic=topic)
        payload = {
            "prompt": prompt,
            "style": canon_style,
            "duration_sec": max(2.0, min(5.0, float(duration_sec or 3.0))),
            "aspect_ratio": aspect_ratio or "9:16",
            "seed": int(seed) if seed is not None else random.randint(1, 999999),
        }

        dest = Path(out_path) if out_path else Path(tempfile.mkstemp(suffix=".mp4")[1])
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp_dest = dest.with_name(f"{dest.stem}.tmp{dest.suffix}")

        eps = [str(e).strip() for e in (readiness.get("endpoints") or []) if str(e).strip()]
        has_direct_t2v = (not eps) or ("/gpu/generate-t2v" in eps)
        has_legacy_live_gpu = (not has_direct_t2v) and ("/gpu/animate-3d" in eps) and (
            "/gpu/generate-visual" in eps or "/gpu/generate-image" in eps
        )

        if has_legacy_live_gpu:
            log.info("[BlockC-T2V] /gpu/generate-t2v absent on live worker %s; running live /gpu/generate-visual + /gpu/animate-3d", eps)
            still_tmp = dest.with_name(f"{dest.stem}_keyframe.jpg")
            try:
                still_p = KaggleBridge.gpu_generate_visual(prompt, out_path=still_tmp, timeout_sec=120.0)
                if not still_p or not Path(still_p).is_file():
                    raise BlockCT2VError("Live GPU /gpu/generate-visual returned no still image")
                anim_p = KaggleBridge.gpu_animate_3d(
                    prompt=prompt,
                    image_path=Path(still_p),
                    duration_sec=payload["duration_sec"],
                    out_path=tmp_dest,
                )
                if not anim_p or not Path(anim_p).is_file():
                    raise BlockCT2VError("Live GPU /gpu/animate-3d returned no MP4 clip")
                status_code, engine_used = 200, "LiveGPU-Flux+LTX"
            except BlockCT2VError:
                raise
            except Exception as exc:
                log.error("[BlockC-T2V] Live GPU fallback failed (%s: %s)", type(exc).__name__, exc)
                raise BlockCT2VError(f"Block C live GPU pipeline failed: {type(exc).__name__}: {exc}") from exc
            finally:
                still_tmp.unlink(missing_ok=True)
        else:
            status_code, engine_used, raw_bytes = cls._post_t2v(base_url, payload)
            tmp_dest.write_bytes(raw_bytes)

        ok, val_msg, val_metrics = validate_t2v_clip(tmp_dest)
        if not ok:
            tmp_dest.unlink(missing_ok=True)
            log.error("[BlockC-T2V] OpenCV clip validation failed (%s | %s)", val_msg, val_metrics)
            raise BlockCT2VError(f"Block C returned invalid MP4 clip ({val_msg})")

        tmp_dest.replace(dest)
        return {
            "status": "OK",
            "http_status": status_code,
            "provider": prov,
            "engine_used": engine_used,
            "video_path": str(dest),
            "prompt": prompt,
            "validation": val_metrics,
        }
