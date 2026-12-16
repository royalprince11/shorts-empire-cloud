"""
V4.1 Zero-Queue Cloud GPU 3D Video Client
Connects to either:
  - Live Kaggle Interactive GPU Tunnel (`https://xxxx.trycloudflare.com`)
  - Modal Serverless GPU Endpoint (`https://xxxx.modal.run`)
Submits 3D explainer jobs asynchronously, polls cleanly (no HTTP timeout), downloads 1080p MP4s,
and generates `wan3d_contact_sheet.jpg`.
"""
import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional

import httpx
from PIL import Image, ImageDraw

from .config import ROOT_DIR, load_env_file

DEFAULT_PROOF_JOBS = [
    {
        "clip_id": "v4_3d_mine_blast",
        "prompt": (
            "Cinematic 3D documentary animation in the style of Unreal Engine 5 and Blender Cycles architectural cutaway. "
            "Camera flies smoothly forward deep inside a dark rocky underground coal mine tunnel supported by heavy steel arch ribs and wet railway tracks. "
            "Glowing orange-yellow methane gas pockets swirl near the ceiling and suddenly ignite into a dramatic expanding fiery shockwave that rushes down the shaft, "
            "dislodging jagged dark coal rocks and billowing thick volumetric dust and smoke toward the lens. "
            "Dramatic moody industrial lighting, ultra-sharp 3D physically based materials, smooth fluid motion, no text, no watermark."
        ),
        "negative_prompt": "static image, slideshow, blurry, low quality, cartoon 2d flat, distorted text, watermark, subtitle",
        "seed": 4201,
    },
    {
        "clip_id": "v4_3d_rescue_team",
        "prompt": (
            "Cinematic 3D documentary animation in the style of Unreal Engine 5 and Blender Cycles explainer film. "
            "Tracking camera glides behind three rescue engineers wearing high-visibility orange helmets with bright glowing LED headlamps and oxygen breathing packs "
            "actively walking forward through a narrow reinforced underground emergency bypass tunnel. "
            "Cool cyan fresh-air ventilation mist streams along heavy overhead pipes while bright headlamp beams cut through dark humid air, "
            "illuminating rough wet rock walls and collapsed debris visible through a side opening. "
            "Ultra-detailed 3D PBR textures, realistic volumetric light rays, fluid character walking motion, no text, no watermark."
        ),
        "negative_prompt": "static image, frozen statue, blurry, low quality, cartoon 2d flat, distorted text, watermark, subtitle",
        "seed": 4202,
    },
]


def _find_ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    from v2_studio.voice_engine import find_ffmpeg
    return find_ffmpeg()


def _make_contact_sheet(mp4s: List[Path], out_jpg: Path) -> Optional[Path]:
    if not mp4s:
        return None
    ff = _find_ffmpeg()
    panels = []
    for mp4 in mp4s:
        for frac, tag in ((0.18, "START"), (0.55, "MID"), (0.88, "END")):
            sp = out_jpg.parent / f"_tmp_{mp4.stem}_{tag}.jpg"
            subprocess.run(
                [ff, "-y", "-ss", f"{frac * 3.5:.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(sp)],
                capture_output=True,
            )
            if sp.is_file():
                with Image.open(sp).convert("RGB") as im:
                    panels.append((f"{mp4.stem} [{tag}]", im.copy()))
                sp.unlink(missing_ok=True)
    if not panels:
        return None
    cols = min(3, len(panels))
    rows = (len(panels) + cols - 1) // cols
    pw, ph, pad = 360, 640, 18
    sheet = Image.new("RGB", (pad * (cols + 1) + pw * cols, 54 + pad * (rows + 1) + ph * rows), (5, 9, 18))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 16), "V4.1 CLOUD GPU (WAN2.2-TI2V-5B) — REAL ANIMATED 3D EXPLAINER CLIPS", fill=(56, 189, 248))
    for i, (lbl, im) in enumerate(panels):
        c, r = i % cols, i // cols
        x = pad + c * (pw + pad)
        y = 54 + pad + r * (ph + pad)
        sheet.paste(im.resize((pw, ph), Image.LANCZOS), (x, y))
        dr.rectangle([x, y, x + pw - 1, y + ph - 1], outline=(56, 189, 248), width=2)
        dr.rectangle([x + 6, y + 6, x + 280, y + 30], fill=(5, 9, 18))
        dr.text((x + 12, y + 11), lbl[:34], fill=(250, 204, 21))
    sheet.save(out_jpg, "JPEG", quality=93)
    return out_jpg


def render_batch_via_worker(
    worker_url: str,
    jobs: Optional[List[Dict]] = None,
    out_dir: Optional[Path] = None,
) -> Dict:
    base = worker_url.strip().rstrip("/")
    if not base.startswith(("http://", "https://")):
        raise ValueError(f"Invalid worker URL: {worker_url}")

    target_dir = Path(out_dir) if out_dir else (ROOT_DIR / "v3_output" / "v4_kaggle_gpu_clips")
    target_dir.mkdir(parents=True, exist_ok=True)
    batch = jobs if jobs is not None else DEFAULT_PROOF_JOBS

    # 1. Wait until GPU worker finishes loading Wan2.2 weights
    print(f"[V4.1-Client] Connecting to GPU worker: {base}", flush=True)
    t_wait = time.time()
    while True:
        try:
            r = httpx.get(f"{base}/health", timeout=15)
            if r.status_code == 200:
                h = r.json()
                st = h.get("status", "")
                if st == "ready":
                    print(f"  [GPU READY] {h.get('gpu')} ({h.get('vram_gb')}GB) | model={h.get('model_id')}", flush=True)
                    break
                if st == "error":
                    raise RuntimeError(f"GPU worker model load failed: {h.get('error')}")
                print(f"  [GPU {int(time.time() - t_wait):3d}s] status={st} on {h.get('gpu')} (downloading/loading Wan2.2 weights...)", flush=True)
        except httpx.HTTPError as exc:
            print(f"  [GPU {int(time.time() - t_wait):3d}s] waiting for tunnel... ({str(exc)[:60]})", flush=True)
        if time.time() - t_wait > 900:
            raise TimeoutError("GPU worker did not become ready within 15 mins")
        time.sleep(10)

    # 2. Submit all jobs asynchronously
    submitted = []
    for job in batch:
        rs = httpx.post(f"{base}/jobs", json=job, timeout=30)
        rs.raise_for_status()
        jid = rs.json()["job_id"]
        submitted.append((jid, job["clip_id"]))
        print(f"  [SUBMITTED] {job['clip_id']} -> job_id={jid}", flush=True)

    # 3. Poll & download each finished 1080p MP4
    mp4s: List[Path] = []
    for jid, cid in submitted:
        while True:
            rp = httpx.get(f"{base}/jobs/{jid}", timeout=20)
            rp.raise_for_status()
            info = rp.json()
            st = info.get("status")
            print(f"  [{cid}] status={st} elapsed={info.get('elapsed_sec')}s", flush=True)
            if st == "done":
                out_mp4 = target_dir / f"{cid}.mp4"
                with httpx.stream("GET", f"{base}/jobs/{jid}/download", timeout=120) as resp:
                    resp.raise_for_status()
                    with open(out_mp4, "wb") as f:
                        for chunk in resp.iter_bytes(65536):
                            f.write(chunk)
                print(f"  [DOWNLOADED] {out_mp4.name} ({out_mp4.stat().st_size // 1024} KB)!", flush=True)
                mp4s.append(out_mp4)
                break
            if st == "error":
                raise RuntimeError(f"Render job {cid} failed: {info.get('error')}")
            time.sleep(12)

    sheet = _make_contact_sheet(mp4s, target_dir / "wan3d_contact_sheet.jpg")
    return {
        "worker_url": base,
        "out_dir": str(target_dir),
        "mp4s": [str(p) for p in mp4s],
        "contact_sheet": str(sheet) if sheet else "",
    }


def main():
    load_env_file()
    ap = argparse.ArgumentParser(description="V4.1 Zero-Queue Cloud GPU 3D Video Client")
    ap.add_argument("--url", default="", help="Live Kaggle Interactive Tunnel URL or Modal URL")
    args = ap.parse_args()
    url = (args.url or os.getenv("WAN3D_WORKER_URL") or os.getenv("KAGGLE_WORKER_URL") or "").strip()
    if not url:
        raise SystemExit("Pass --url https://<your-tunnel>.trycloudflare.com (printed by Kaggle notebook)")
    res = render_batch_via_worker(url)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()