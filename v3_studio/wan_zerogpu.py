"""
V5.2 Universal Headless ZeroGPU H200 3D Video Engine
- Seamless 8.0s ping-pong (forward+reverse at native low-res BEFORE 1080p upscale + optical-flow 30fps)
  -> NEVER hits Chromium <Video loop> end-of-stream seek deadlock!
- Supports comma-separated HF_TOKENS rotation + instant ZeroGPU quota short-circuit.
"""
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .config import load_env_file
from .depth3d_engine import generate_photorealistic_scene

ZEROGPU_SPACES = (
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "linoyts/wan2-2-i2v-rCM",
)
_EXHAUSTED_TOKENS = set()


def _find_ffmpeg() -> Optional[str]:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        from v2_studio.voice_engine import find_ffmpeg
        return find_ffmpeg()
    except Exception:
        return None


def _get_hf_tokens() -> List[Optional[str]]:
    load_env_file()
    raw = ",".join(filter(None, [os.getenv("HF_TOKENS") or "", os.getenv("HF_TOKEN") or ""]))
    toks = []
    for t in raw.split(","):
        t = t.strip()
        if t and t not in toks and t not in _EXHAUSTED_TOKENS:
            toks.append(t)
    if "ANON" not in _EXHAUSTED_TOKENS:
        toks.append(None)
    return toks


def _extract_video_path(res) -> Optional[Path]:
    if isinstance(res, str) and Path(res).is_file():
        return Path(res)
    if isinstance(res, dict):
        for k in ("video", "path", "url"):
            v = res.get(k)
            if isinstance(v, str) and Path(v).is_file():
                return Path(v)
            if isinstance(v, dict):
                p = _extract_video_path(v)
                if p:
                    return p
    if isinstance(res, (list, tuple)):
        for item in res:
            p = _extract_video_path(item)
            if p:
                return p
    return None


def build_universal_3d_prompts(beat: Dict, topic: str, style_bible: str = "") -> Tuple[str, str]:
    scene_custom = str(beat.get("scene_3d_prompt") or "").strip()
    motion_custom = str(beat.get("motion_3d_prompt") or "").strip()
    rat = str(beat.get("visual_rationale") or "").strip()
    must = str(beat.get("must_show") or "").strip()
    cap = str(beat.get("caption_text") or "").strip()
    ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
    ex_title = str(ex.get("title") or "").strip()

    bible = style_bible.strip() or (
        "Unreal Engine 5 and Blender Cycles high-budget 3D documentary animation style, "
        "dramatic moody volumetric lighting, ultra-detailed physically based 3D materials, 35mm cinema lens"
    )
    core_subject = scene_custom or rat or must or ex_title or cap or topic

    keyframe_prompt = (
        f"{bible}. Documentary 3D cutaway/action scene for '{topic}': {core_subject}. "
        f"Strong foreground-to-background 3D depth, dramatic lighting, clean 9:16 vertical composition. "
        f"NO text, NO letters, NO numbers, NO watermarks, NO UI overlays."
    )
    if motion_custom:
        motion_prompt = (
            f"{motion_custom}. Smooth continuous 3D camera glide, natural fluid physical motion, "
            f"cinematic volumetric lighting, ultra-stable 3D documentary animation."
        )
    else:
        motion_prompt = (
            f"Smooth continuous 3D documentary camera fly-through showing {core_subject} for {topic}. "
            f"Dynamic realistic physical movement of main subjects, atmospheric light rays, crisp 3D depth parallax."
        )
    return keyframe_prompt, motion_prompt


def _encode_smooth_30fps_1080p(src_vid: Path, out_mp4: Path, slow_factor: float = 1.15) -> bool:
    """Native low-res ping-pong (makes ~8.0s clip -> zero loop seek!) + Optical-Flow 30fps + 1080p Lanczos."""
    ff = _find_ffmpeg()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if not ff:
        shutil.copy2(src_vid, out_mp4)
        return out_mp4.is_file()

    fc_mci = (
        f"[0:v]setpts={slow_factor:.3f}*PTS,"
        f"minterpolate=fps=30:mi_mode=mci:mc_mode=obmc:me_mode=bidir:vsbmc=1,split[a][b];"
        f"[b]reverse[r];"
        f"[a][r]concat=n=2:v=1:a=0,"
        f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop=1080:1920,unsharp=5:5:0.35:5:5:0.0,format=yuv420p[out]"
    )
    fc_blend = (
        f"[0:v]setpts={slow_factor:.3f}*PTS,"
        f"minterpolate=fps=30:mi_mode=blend,split[a][b];"
        f"[b]reverse[r];"
        f"[a][r]concat=n=2:v=1:a=0,"
        f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop=1080:1920,unsharp=5:5:0.35:5:5:0.0,format=yuv420p[out]"
    )

    for fc in (fc_mci, fc_blend):
        cmd = [
            ff, "-y", "-i", str(src_vid),
            "-filter_complex", fc, "-map", "[out]",
            "-r", "30", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
            "-g", "15", "-keyint_min", "15", "-bf", "0",
            "-video_track_timescale", "30000", "-movflags", "+faststart",
            str(out_mp4),
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if r.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 80_000:
                return True
        except Exception:
            continue
    return False


def _try_single_space(sp_id: str, token: Optional[str], keyframe_jpg: Path, motion_prompt: str, out_mp4: Path, duration_sec: float, steps: int) -> Tuple[bool, str]:
    from gradio_client import Client, handle_file

    t0 = time.time()
    client = Client(sp_id, token=token) if token else Client(sp_id)
    api = client.view_api(return_format="dict")
    named = api.get("named_endpoints") or {}

    chosen_ep = None
    for ep_name, ep_meta in named.items():
        low = ep_name.lower()
        if any(k in low for k in ("generate", "predict", "infer", "run", "video", "i2v")):
            chosen_ep = (ep_name, ep_meta)
            break
    if not chosen_ep and named:
        chosen_ep = next(iter(named.items()))
    if not chosen_ep:
        return False, "no_named_endpoints"

    ep_name, ep_meta = chosen_ep
    params = ep_meta.get("parameters") or []
    kwargs = {}
    img_set = False
    prompt_set = False
    for p in params:
        pname = p.get("parameter_name") or ""
        comp = (p.get("component") or "").lower()
        lbl = (p.get("label") or "").lower()
        has_def = p.get("parameter_has_default", False)
        if not img_set and ("image" in comp or "image" in pname.lower() or "start" in lbl):
            kwargs[pname] = handle_file(str(keyframe_jpg))
            img_set = True
        elif not prompt_set and ("textbox" in comp or "prompt" in pname.lower()) and "neg" not in pname.lower() and "neg" not in lbl:
            kwargs[pname] = motion_prompt
            prompt_set = True
        elif "neg" in pname.lower() or "neg" in lbl:
            kwargs[pname] = "static image, frozen, stutter, jerky motion, blurry, distorted text, watermark, subtitle"
        elif "duration" in pname.lower() or "seconds" in pname.lower():
            kwargs[pname] = float(duration_sec)
        elif "step" in pname.lower():
            kwargs[pname] = int(steps)
        elif has_def:
            kwargs[pname] = p.get("parameter_default")

    res = client.predict(api_name=ep_name, **kwargs)
    vid_p = _extract_video_path(res)
    if not vid_p or not vid_p.is_file():
        return False, "no_video_returned"

    if _encode_smooth_30fps_1080p(vid_p, out_mp4, slow_factor=1.15):
        dt = round(time.time() - t0, 1)
        return True, f"v52_wan22_8s({sp_id.split('/')[-1]},{dt}s)"
    return False, "ffmpeg_encode_failed"


def animate_keyframe_zerogpu(
    keyframe_jpg: Path,
    motion_prompt: str,
    out_mp4: Path,
    duration_sec: float = 3.5,
    steps: int = 6,
) -> Tuple[bool, str]:
    if not keyframe_jpg.is_file():
        return False, "missing_keyframe"
    tokens = _get_hf_tokens()
    if not tokens:
        return False, "zerogpu_daily_quota_exhausted_for_all_tokens"

    errors: List[str] = []
    for tok in tokens:
        tok_id = tok if tok else "ANON"
        for sp_id in ZEROGPU_SPACES:
            try:
                ok, msg = _try_single_space(sp_id, tok, keyframe_jpg, motion_prompt, out_mp4, duration_sec, steps)
                if ok:
                    return True, msg
                errors.append(f"{sp_id}:{msg}")
            except Exception as exc:
                err_s = str(exc).replace("\n", " ")[:140]
                errors.append(f"{sp_id}:{err_s}")
                if "quota" in err_s.lower() or "exceeded" in err_s.lower():
                    _EXHAUSTED_TOKENS.add(tok_id)
                    print(f"    [V5.2-ZeroGPU] Quota hit on {tok_id[:8]} -> short-circuiting immediately!", flush=True)
                    break
                print(f"    [V5.2-ZeroGPU ERR] {sp_id} -> {err_s}", flush=True)
    return False, " | ".join(errors)


def render_wan22_3d_explainer(
    mode: str,
    beat: Dict,
    topic: str,
    out_mp4: Path,
    style_bible: str = "",
) -> Tuple[bool, str]:
    kf_jpg = out_mp4.with_suffix(".wan_kf.jpg")
    kf_prompt, motion_prompt = build_universal_3d_prompts(beat, topic, style_bible=style_bible)
    ok_kf, src_kf = generate_photorealistic_scene(kf_prompt, kf_jpg)
    if not ok_kf or not kf_jpg.is_file():
        return False, f"kf_gen_fail:{src_kf}"

    ok_v, src_v = animate_keyframe_zerogpu(kf_jpg, motion_prompt, out_mp4, duration_sec=3.5, steps=6)
    if ok_v:
        return True, f"{src_kf}->{src_v}"
    return False, src_v