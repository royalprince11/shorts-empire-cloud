# === V4.1 KAGGLE INTERACTIVE GPU SERVER (WAN2.2-TI2V-5B + CLOUDFLARE TUNNEL) ===
# In Kaggle Notebook: Settings -> Accelerator: GPU T4 x2 | Internet: ON -> Paste & Run!
import gc
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

os.environ["HF_HOME"] = "/tmp/hf_cache"
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

OUT_DIR = Path("/tmp/v4_renders")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _sh(cmd, check=True):
    return subprocess.run(cmd, check=check)


print("[1/4] Installing FastAPI + Diffusers (Wan2.2) + cloudflared...", flush=True)
_sh([
    sys.executable, "-m", "pip", "install", "-q", "--upgrade",
    "fastapi", "uvicorn", "diffusers>=0.35.0", "transformers>=4.49.0",
    "accelerate>=1.2.0", "ftfy", "sentencepiece", "hf_transfer", "pillow",
])
if not shutil.which("ffmpeg"):
    _sh(["apt-get", "update", "-qq"], check=False)
    _sh(["apt-get", "install", "-y", "-qq", "ffmpeg"], check=False)

cf_bin = Path("/tmp/cloudflared")
if not cf_bin.is_file():
    _sh([
        "curl", "-fsSL",
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
        "-o", str(cf_bin),
    ])
    os.chmod(cf_bin, 0o755)

import torch
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

if not torch.cuda.is_available():
    raise RuntimeError("GPU NOT ENABLED! In Kaggle right sidebar -> Accelerator -> select 'GPU T4 x2' and re-run.")

STATE = {
    "status": "loading_model",
    "gpu": torch.cuda.get_device_name(0),
    "gpu_count": torch.cuda.device_count(),
    "vram_gb": round(torch.cuda.get_device_properties(0).total_memory / (1024 ** 3), 1),
    "model_id": "",
    "error": "",
    "tunnel_url": "",
}
PIPE_CTX = {"pipe": None, "fps_native": 24, "default_frames": 81, "default_steps": 28, "cfg": 5.0}
JOBS = {}
JOB_Q = queue.Queue()


def _encode_1080p(frames, out_mp4: Path, src_fps: int = 24, target_fps: int = 30, slow_factor: float = 1.22):
    import numpy as np
    from PIL import Image

    arrs = []
    for f in frames:
        if isinstance(f, Image.Image):
            a = np.array(f.convert("RGB"), dtype=np.uint8)
        else:
            a = np.asarray(f)
            if a.dtype != np.uint8:
                a = np.clip(a * 255.0 if float(a.max()) <= 1.5 else a, 0, 255).astype(np.uint8)
            if a.ndim == 3 and a.shape[2] == 4:
                a = a[:, :, :3]
        arrs.append(a)
    h, w, _ = arrs[0].shape
    vf = (
        f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop=1080:1920,unsharp=5:5:0.45:5:5:0.0,"
        f"setpts={slow_factor:.3f}*PTS,fps={target_fps},format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(src_fps), "-i", "-",
        "-vf", vf, "-r", str(target_fps), "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-g", "15", "-keyint_min", "15", "-bf", "0",
        "-video_track_timescale", "30000", "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for a in arrs:
        proc.stdin.write(a.tobytes())
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="ignore")
    if proc.wait() != 0 or not out_mp4.is_file():
        raise RuntimeError(f"FFmpeg failed: {err[-300:]}")
    return len(arrs), w, h


def _load_model_bg():
    try:
        try:
            from diffusers import WanPipeline, AutoencoderKLWan
        except Exception:
            _sh([sys.executable, "-m", "pip", "install", "-q", "git+https://github.com/huggingface/diffusers.git"])
            from diffusers import WanPipeline, AutoencoderKLWan

        cap = torch.cuda.get_device_capability(0)
        dtype = torch.bfloat16 if cap[0] >= 8 else torch.float16
        candidates = [
            ("Wan-AI/Wan2.2-TI2V-5B-Diffusers", 24, 81, 28, 5.0),
            ("Wan-AI/Wan2.1-T2V-1.3B-Diffusers", 16, 65, 30, 5.0),
        ]
        last_err = ""
        for model_id, fps_n, def_f, def_s, cfg in candidates:
            try:
                print(f"[Model] Loading {model_id} on {STATE['gpu']} ({dtype})...", flush=True)
                t0 = time.time()
                vae = AutoencoderKLWan.from_pretrained(model_id, subfolder="vae", torch_dtype=torch.float32)
                pipe = WanPipeline.from_pretrained(model_id, vae=vae, torch_dtype=dtype)
                pipe.enable_model_cpu_offload()
                if hasattr(pipe.vae, "enable_tiling"):
                    pipe.vae.enable_tiling()
                if hasattr(pipe.vae, "enable_slicing"):
                    pipe.vae.enable_slicing()
                PIPE_CTX.update({"pipe": pipe, "fps_native": fps_n, "default_frames": def_f, "default_steps": def_s, "cfg": cfg})
                STATE["model_id"] = model_id
                STATE["status"] = "ready"
                print(f"[Model READY] {model_id} loaded in {time.time() - t0:.1f}s!", flush=True)
                return
            except Exception as exc:
                last_err = f"{model_id}: {exc}"
                print(f"[Model WARN] {last_err}", flush=True)
                gc.collect()
                torch.cuda.empty_cache()
        STATE["status"] = "error"
        STATE["error"] = last_err
    except Exception as exc:
        STATE["status"] = "error"
        STATE["error"] = str(exc)


def _worker_loop():
    while True:
        jid = JOB_Q.get()
        job = JOBS.get(jid)
        if not job:
            continue
        while STATE["status"] == "loading_model":
            time.sleep(2)
        if STATE["status"] != "ready" or PIPE_CTX["pipe"] is None:
            job["status"] = "error"
            job["error"] = STATE.get("error") or "Model not ready"
            continue

        job["status"] = "running"
        job["started_at"] = time.time()
        try:
            pipe = PIPE_CTX["pipe"]
            req = job["req"]
            n_frames = int(req.get("num_frames") or PIPE_CTX["default_frames"])
            steps = int(req.get("steps") or PIPE_CTX["default_steps"])
            w = int(req.get("width") or 480)
            h = int(req.get("height") or 832)
            seed = int(req.get("seed") or 4201)
            print(f"[Render START] {req['clip_id']} ({w}x{h}, {n_frames}f, {steps} steps)", flush=True)

            gen = torch.Generator(device="cpu").manual_seed(seed)
            try:
                out = pipe(
                    prompt=req["prompt"],
                    negative_prompt=req.get("negative_prompt") or "blurry, static, low quality, text, watermark",
                    height=h, width=w, num_frames=n_frames,
                    num_inference_steps=steps, guidance_scale=PIPE_CTX["cfg"], generator=gen,
                )
            except torch.cuda.OutOfMemoryError:
                print("[OOM GUARD] Switching to sequential CPU offload + 65f...", flush=True)
                gc.collect()
                torch.cuda.empty_cache()
                pipe.enable_sequential_cpu_offload()
                gen = torch.Generator(device="cpu").manual_seed(seed)
                out = pipe(
                    prompt=req["prompt"],
                    negative_prompt=req.get("negative_prompt") or "blurry, static, low quality, text, watermark",
                    height=h, width=w, num_frames=65,
                    num_inference_steps=24, guidance_scale=PIPE_CTX["cfg"], generator=gen,
                )

            out_mp4 = OUT_DIR / f"{jid}_{req['clip_id']}.mp4"
            nf, fw, fh = _encode_1080p(out.frames[0], out_mp4, src_fps=PIPE_CTX["fps_native"])
            job["file"] = str(out_mp4)
            job["kb"] = out_mp4.stat().st_size // 1024
            job["elapsed_sec"] = round(time.time() - job["started_at"], 1)
            job["status"] = "done"
            print(f"[Render DONE] {req['clip_id']} -> {job['kb']} KB in {job['elapsed_sec']}s!", flush=True)
            del out
            gc.collect()
            torch.cuda.empty_cache()
        except Exception as exc:
            job["status"] = "error"
            job["error"] = str(exc)
            print(f"[Render ERR] {exc}", flush=True)


app = FastAPI(title="V4.1 Kaggle Interactive Wan3D GPU Server")


class RenderReq(BaseModel):
    clip_id: str = "clip_01"
    prompt: str
    negative_prompt: str = "static image, blurry, low quality, cartoon 2d flat, distorted text, watermark"
    width: int = 480
    height: int = 832
    num_frames: int = 0
    steps: int = 0
    seed: int = 4201


@app.get("/health")
def health():
    return {**STATE, "queued_jobs": JOB_Q.qsize()}


@app.post("/jobs")
def submit_job(req: RenderReq):
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = {"job_id": jid, "status": "queued", "req": req.model_dump(), "created_at": time.time()}
    JOB_Q.put(jid)
    return {"job_id": jid, "status": "queued"}


@app.get("/jobs/{jid}")
def job_status(jid: str):
    job = JOBS.get(jid)
    if not job:
        raise HTTPException(404, "job not found")
    elapsed = round(time.time() - job.get("started_at", job["created_at"]), 1)
    return {
        "job_id": jid,
        "clip_id": job["req"]["clip_id"],
        "status": job["status"],
        "elapsed_sec": job.get("elapsed_sec", elapsed),
        "kb": job.get("kb", 0),
        "error": job.get("error", ""),
    }


@app.get("/jobs/{jid}/download")
def job_download(jid: str):
    job = JOBS.get(jid)
    if not job or job.get("status") != "done" or not job.get("file"):
        raise HTTPException(404, "clip not ready")
    return FileResponse(job["file"], media_type="video/mp4", filename=f"{job['req']['clip_id']}.mp4")


def _start_tunnel():
    proc = subprocess.Popen(
        [str(cf_bin), "tunnel", "--url", "http://127.0.0.1:8000", "--no-autoupdate"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
    )
    for line in proc.stdout:
        m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
        if m and not STATE["tunnel_url"]:
            STATE["tunnel_url"] = m.group(0)
            print("\n" + "=" * 72, flush=True)
            print(f"LIVE KAGGLE GPU WORKER URL: {STATE['tunnel_url']}", flush=True)
            print("Copy this URL into your PowerShell command!", flush=True)
            print("=" * 72 + "\n", flush=True)


print(f"[2/4] GPU Ready: {STATE['gpu']} x{STATE['gpu_count']} ({STATE['vram_gb']} GB VRAM)", flush=True)
threading.Thread(target=_load_model_bg, daemon=True).start()
threading.Thread(target=_worker_loop, daemon=True).start()
threading.Thread(target=_start_tunnel, daemon=True).start()

print("[3/4] Starting FastAPI Server on :8000 (tunnel URL will appear in ~10s)...", flush=True)
config = uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="warning")
server = uvicorn.Server(config)
try:
    import asyncio
    loop = asyncio.get_running_loop()
    loop.create_task(server.serve())
    # In Jupyter/Kaggle keep cell alive cleanly until manually stopped
    while True:
        time.sleep(5)
except RuntimeError:
    server.run()