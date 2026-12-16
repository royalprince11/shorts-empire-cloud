"""
V4.1 Modal.com Serverless GPU Worker (Wan-AI/Wan2.2-TI2V-5B-Diffusers on NVIDIA L4 — 24GB VRAM, Zero Queue)
Deploy once:
  pip install modal && modal setup
  modal deploy modal_wan3d_worker/app.py
"""
import os
import subprocess
import tempfile
import time
from pathlib import Path

import modal

app = modal.App("v4-wan3d-gpu-worker")
weights_vol = modal.Volume.from_name("v4-wan3d-weights", create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg", "git")
    .uv_pip_install(
        "torch>=2.5.0",
        "diffusers>=0.35.0",
        "transformers>=4.49.0",
        "accelerate>=1.2.0",
        "ftfy",
        "sentencepiece",
        "hf_transfer",
        "pillow",
        "numpy",
        "fastapi[standard]",
    )
    .env({"HF_HOME": "/models/hf_cache", "HF_HUB_ENABLE_HF_TRANSFER": "1"})
)


@app.cls(
    image=image,
    gpu="L4",
    timeout=900,
    scaledown_window=120,
    volumes={"/models": weights_vol},
)
class Wan3DWorker:
    @modal.enter()
    def load_model(self):
        import torch
        from diffusers import AutoencoderKLWan, WanPipeline

        model_id = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
        vae = AutoencoderKLWan.from_pretrained(model_id, subfolder="vae", torch_dtype=torch.float32)
        self.pipe = WanPipeline.from_pretrained(model_id, vae=vae, torch_dtype=torch.bfloat16)
        self.pipe.to("cuda")
        self.pipe.vae.enable_tiling()
        weights_vol.commit()

    @modal.method()
    def render_clip(self, prompt: str, negative_prompt: str = "", seed: int = 4201, num_frames: int = 81, steps: int = 28) -> bytes:
        import numpy as np
        import torch
        from PIL import Image

        gen = torch.Generator(device="cuda").manual_seed(seed)
        out = self.pipe(
            prompt=prompt,
            negative_prompt=negative_prompt or "blurry, static, low quality, text, watermark",
            height=832,
            width=480,
            num_frames=num_frames,
            num_inference_steps=steps,
            guidance_scale=5.0,
            generator=gen,
        )
        frames = [np.array(f.convert("RGB"), dtype=np.uint8) if isinstance(f, Image.Image) else np.clip(np.asarray(f) * 255.0, 0, 255).astype(np.uint8) for f in out.frames[0]]
        h, w, _ = frames[0].shape
        with tempfile.TemporaryDirectory() as td:
            out_mp4 = Path(td) / "clip.mp4"
            cmd = [
                "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
                "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", "24", "-i", "-",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,unsharp=5:5:0.45:5:5:0.0,setpts=1.22*PTS,fps=30,format=yuv420p",
                "-r", "30", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-g", "15", "-keyint_min", "15", "-bf", "0", "-movflags", "+faststart",
                str(out_mp4),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            for a in frames:
                proc.stdin.write(a.tobytes())
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError(proc.stderr.read().decode("utf-8", errors="ignore")[-300:])
            return out_mp4.read_bytes()