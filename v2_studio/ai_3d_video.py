"""
V25.0 Real AI 3D Video Creator (₹0 Cloud via Hugging Face ZeroGPU)
Pipeline: Beat Fact -> Professor-Of-How / UE5 3D Diorama Prompt -> FLUX Keyframe ->
Wan 2.2 14B Image-to-Video (Primary) -> LTX-Video Distilled (Fallback) -> 1080x1920 30fps CFR MP4.
"""
import inspect
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional, Tuple


def build_3d_diorama_prompt(
    raw_prompt: str,
    caption: str = "",
    topic: str = "",
    must_show: str = "",
    entity: str = "",
) -> str:
    """Option A Strict Photorealistic Documentary Prompt (ZERO Pixar/cartoon/diorama hallucinations, ZERO text)."""
    ctx = f"{entity} {must_show} {raw_prompt} {caption} {topic}".lower()
    if any(k in ctx for k in ("delhi", "india", "parliament", "diplomat", "bharat")):
        concrete = "cinematic golden-hour aerial drone photograph of New Delhi Raisina Hill and Kartavya Path government boulevard"
    elif any(k in ctx for k in ("tokyo", "japan")):
        concrete = "cinematic dusk aerial photograph of Tokyo financial district skyline and Tokyo Bay bridges"
    elif any(k in ctx for k in ("pakistan", "islamabad")):
        concrete = "cinematic documentary aerial view of Islamabad Margalla Hills and Faisal Mosque avenue at dusk"
    elif any(k in ctx for k in ("china", "beijing", "shanghai")):
        concrete = "cinematic wide aerial shot of Shanghai Pudong skyline and cargo port terminals at twilight"
    elif any(k in ctx for k in ("military", "defense", "navy", "carrier", "jet", "missile")):
        concrete = "photorealistic documentary wide shot of an aircraft carrier naval fleet sailing through open ocean waves"
    else:
        core = re.sub(r"\b(chart|graph|table|rank|score|index|pixar|cartoon|diorama|miniature|3d|text|headline)\b", "", (must_show or raw_prompt or topic), flags=re.I).strip()
        concrete = f"photorealistic National Geographic documentary aerial photograph of {core[:140]}"
    return (
        f"{concrete}, shot on ARRI Alexa 35mm cinema lens, natural dramatic lighting, crisp architectural detail, "
        "vertical 9:16 framing, strictly ZERO text, NO letters, NO numbers, NO watermarks, NO cartoons, NO animals, NO sci-fi"
    )


def build_3d_motion_prompt(caption: str = "", must_show: str = "") -> str:
    """Subtle, realistic drone/cinema camera push for Option A photoreal Wan 2.2 B-roll."""
    return (
        "Smooth slow cinematic aerial drone push-in forward, subtle natural clouds and city traffic lights moving realistically, "
        "steady tripod-grade documentary cinematography, sharp focus, strictly no text, no morphing, no distortion"
    )


def _extract_gradio_video_path(res) -> Optional[Path]:
    obj = res[0] if isinstance(res, (list, tuple)) and res else res
    cand = None
    if isinstance(obj, dict):
        cand = obj.get("video") or obj.get("path") or obj.get("url")
    elif isinstance(obj, (str, Path)):
        cand = str(obj)
    if cand and Path(cand).is_file() and Path(cand).stat().st_size > 25_000:
        return Path(cand)
    return None


def _upscale_to_1080x1920_30fps(src_mp4: Path, dst_mp4: Path, target_sec: float = 6.5) -> bool:
    """Remotion-proof Lanczos 1080x1920 30fps CFR ping-pong loop (0 B-frames, 0-based PTS, keyframe every 0.5s)."""
    ff = shutil.which("ffmpeg")
    if not ff:
        shutil.copy2(src_mp4, dst_mp4)
        return dst_mp4.is_file()
    fc = (
        "[0:v]fps=30,scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        "crop=1080:1920,unsharp=5:5:0.45:3:3:0.0,setsar=1,split=2[v0][v1];"
        "[v1]reverse[vr];"
        "[v0][vr]concat=n=2:v=1:a=0,setpts=N/30/TB,format=yuv420p[out]"
    )
    cmd = [
        ff, "-y", "-fflags", "+genpts",
        "-i", str(src_mp4),
        "-filter_complex", fc, "-map", "[out]",
        "-t", f"{max(6.0, target_sec):.2f}",
        "-r", "30", "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-g", "15", "-keyint_min", "15", "-bf", "0",
        "-video_track_timescale", "30000",
        "-movflags", "+faststart",
        str(dst_mp4),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return r.returncode == 0 and dst_mp4.is_file() and dst_mp4.stat().st_size > 40_000


def animate_3d_keyframe_to_video(
    keyframe_img: Path,
    motion_prompt: str,
    out_vid: Path,
    duration_sec: float = 3.5,
) -> Tuple[bool, str]:
    """
    Animate a 3D diorama keyframe into a real 3D MP4 clip via Hugging Face ZeroGPU.
    Primary: zerogpu-aoti/wan2-2-fp8da-aoti-faster (Wan 2.2 14B)
    Fallback: Lightricks/ltx-video-distilled (LTX-Video)
    """
    if not keyframe_img.is_file():
        return False, "missing_keyframe"

    try:
        from gradio_client import Client, handle_file
    except Exception as exc:
        print(f"  [AI-3D-Video WARN] gradio_client unavailable: {exc}")
        return False, "no_gradio_client"

    hf_tok = (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip() or None
    sig = inspect.signature(Client.__init__)
    tok_kw = "token" if "token" in sig.parameters else "hf_token"
    c_kwargs = {tok_kw: hf_tok} if hf_tok else {}

    # --- ENGINE 1: WAN 2.2 14B FAST (Primary Veo-Grade 3D Video) ---
    try:
        t0 = time.time()
        c_wan = Client("zerogpu-aoti/wan2-2-fp8da-aoti-faster", **c_kwargs)
        res = c_wan.predict(
            input_image=handle_file(str(keyframe_img)),
            prompt=motion_prompt,
            steps=6,
            negative_prompt="blurry, distorted, jittery, watermark, text, letters, gibberish, static image, ugly, low quality, artifacts",
            duration_seconds=float(duration_sec),
            guidance_scale=1,
            guidance_scale_2=1,
            seed=42,
            randomize_seed=True,
            api_name="/generate_video",
        )
        raw_mp4 = _extract_gradio_video_path(res)
        if raw_mp4 and _upscale_to_1080x1920_30fps(raw_mp4, out_vid, target_sec=5.5):
            print(f"  [AI-3D-Video WAN2.2 OK] Animated 3D clip in {time.time()-t0:.1f}s -> {out_vid.name} ({out_vid.stat().st_size//1024} KB)")
            return True, "wan2.2_zerogpu"
    except Exception as exc:
        print(f"  [AI-3D-Video WAN2.2 WARN] {str(exc)[:180]} -> trying LTX-Video fallback...")

    # --- ENGINE 2: LTX-VIDEO DISTILLED (Fast ZeroGPU Fallback) ---
    try:
        t1 = time.time()
        c_ltx = Client("Lightricks/ltx-video-distilled", **c_kwargs)
        res2 = c_ltx.predict(
            prompt=motion_prompt,
            negative_prompt="worst quality, inconsistent motion, blurry, jittery, distorted, text, letters, watermark",
            input_image_filepath=handle_file(str(keyframe_img)),
            input_video_filepath=None,
            height_ui=704,
            width_ui=416,
            mode="image-to-video",
            duration_ui=3,
            ui_frames_to_use=9,
            seed_ui=42,
            randomize_seed=True,
            ui_guidance_scale=1,
            improve_texture_flag=True,
            api_name="/image_to_video",
        )
        raw_mp4_2 = _extract_gradio_video_path(res2)
        if raw_mp4_2 and _upscale_to_1080x1920_30fps(raw_mp4_2, out_vid, target_sec=5.5):
            print(f"  [AI-3D-Video LTX OK] Animated 3D clip in {time.time()-t1:.1f}s -> {out_vid.name} ({out_vid.stat().st_size//1024} KB)")
            return True, "ltx_zerogpu"
    except Exception as exc2:
        print(f"  [AI-3D-Video LTX WARN] {str(exc2)[:180]}")

    return False, "zerogpu_fallback_3d_still"
