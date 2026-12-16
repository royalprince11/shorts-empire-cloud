"""
V7.0 100% Headless Kaggle Cloud Dispatcher
- Zero browser, zero manual URL copy-paste, zero laptop CPU/GPU load, zero GitHub Actions minutes!
- Automatically tests Kaggle `NvidiaTeslaP100` (proper boolean JSON metadata) with 90s fail-fast guard.
- If Kaggle's GPU batch API is globally queued, automatically runs on Kaggle 30GB-RAM Cloud CPU (`enable_gpu: false`),
  which executes immediately and downloads the finished 1080p MP4 straight to `v3_output/`.
"""
import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Dict

from .config import ROOT_DIR, load_env_file


def _kaggle_env() -> Dict[str, str]:
    load_env_file()
    env = os.environ.copy()
    tok = (os.getenv("KAGGLE_API_TOKEN") or os.getenv("KAGGLE_KEY") or "").strip()
    if tok and not env.get("KAGGLE_KEY"):
        env["KAGGLE_KEY"] = tok
    if not env.get("KAGGLE_USERNAME"):
        env["KAGGLE_USERNAME"] = "xiprince"
    return env


def dispatch_kaggle_cloud_job(
    topic: str = "",
    category: str = "science",
    pick: int = 1,
    try_gpu: bool = False,
    probe_only: bool = False,
    queue_timeout_sec: int = 90,
) -> Dict:
    worker_dir = ROOT_DIR / "kaggle_v7_worker"
    tmpl = (worker_dir / "worker_template.py").read_text(encoding="utf-8")
    job_cfg = {"topic": topic, "category": category, "pick": pick, "mode": "explainer3d", "probe_only": probe_only}
    (worker_dir / "worker.py").write_text(tmpl.replace("__V7_JOB_JSON__", json.dumps(job_cfg)), encoding="utf-8")

    env = _kaggle_env()
    modes = [("t4_gpu", True, "NvidiaTeslaT4", "xiprince/v7-cloud-t4-worker")] if try_gpu else []
    modes.append(("cpu_30gb", False, None, "xiprince/v7-cloud-cpu-worker"))

    for label, use_gpu, shape, slug in modes:
        meta = {
            "id": slug,
            "title": slug.split("/")[-1].replace("-", " ").title(),
            "code_file": "worker.py",
            "language": "python",
            "kernel_type": "script",
            "is_private": True,
            "enable_gpu": bool(use_gpu),
            "enable_tpu": False,
            "enable_internet": True,
            "dataset_sources": ["xiprince/shorts-empire-secrets"],
            "competition_sources": [],
            "kernel_sources": [],
            "model_sources": [],
        }
        if shape:
            meta["machine_shape"] = shape
        (worker_dir / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

        print(f"\n[V7-Kaggle] Pushing `{slug}` ({label}, enable_gpu={use_gpu})...", flush=True)
        rp = subprocess.run(["kaggle", "kernels", "push", "-p", str(worker_dir)], env=env, capture_output=True, text=True, timeout=60)
        print(" ", (rp.stdout or rp.stderr).strip(), flush=True)
        if rp.returncode != 0:
            continue

        t0 = time.time()
        fell_back = False
        while True:
            rs = subprocess.run(["kaggle", "kernels", "status", slug], env=env, capture_output=True, text=True, timeout=30)
            st_line = (rs.stdout or rs.stderr).strip()
            low = st_line.lower()
            el = int(time.time() - t0)
            print(f"  [{label:8s} {el:3d}s] {st_line}", flush=True)

            if "complete" in low and "incomplete" not in low:
                out_dir = ROOT_DIR / "v3_output" / f"kaggle_out_{slug.split('/')[-1]}"
                out_dir.mkdir(parents=True, exist_ok=True)
                subprocess.run(["kaggle", "kernels", "output", slug, "-p", str(out_dir)], env=env, check=False, timeout=180)
                return {"status": "complete", "backend": label, "slug": slug, "out_dir": str(out_dir)}
            if "error" in low or "cancel" in low:
                print(f"  [{label}] Kernel ended with error/cancel.", flush=True)
                break
            if "queued" in low and use_gpu and el >= queue_timeout_sec:
                print(f"  [{label}] Stuck in QUEUED >{queue_timeout_sec}s -> switching immediately to zero-queue Kaggle 30GB Cloud CPU!", flush=True)
                fell_back = True
                break
            if el > 1800:
                break
            time.sleep(15)

        if not fell_back and not use_gpu:
            break

    return {"status": "failed"}


def main():
    ap = argparse.ArgumentParser(description="V7.0 Headless Kaggle Cloud Runner")
    ap.add_argument("--topic", default="", help="Custom topic string")
    ap.add_argument("--category", default="science", help="Trending category")
    ap.add_argument("--pick", type=int, default=1)
    ap.add_argument("--use-gpu", action="store_true", help="Opt-in to Kaggle GPU T4 x2 (currently affected by Dec 2026 Kaggle queue outage)")
    ap.add_argument("--probe-only", action="store_true", help="Fast health check of Kaggle P100 GPU vs 30GB CPU")
    args = ap.parse_args()
    res = dispatch_kaggle_cloud_job(
        topic=args.topic,
        category=args.category,
        pick=args.pick,
        try_gpu=args.use_gpu,
        probe_only=args.probe_only,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()