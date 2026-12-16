"""
V4.0 Reusable Kaggle Cloud GPU 3D Video Dispatcher (Works from Local Laptop & GitHub Actions)
- Injects any topic's 3D explainer job batch cleanly into `kaggle_wan3d_worker/worker.py`.
- Pushes kernel `xiprince/v4-wan3d-gpu-worker` to Kaggle Cloud GPU (`kaggle kernels push`).
- Polls status live until COMPLETE (or prints exact Kaggle error log on failure).
- Pulls rendered 1080x1920 @ 30fps MP4s + `wan3d_contact_sheet.jpg` directly via `kaggle kernels output`.
"""
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional

from .config import ROOT_DIR, load_env_file

WORKER_DIR = ROOT_DIR / "kaggle_wan3d_worker"
WORKER_PY = WORKER_DIR / "worker.py"
META_JSON = WORKER_DIR / "kernel-metadata.json"


def _kaggle_env() -> Dict[str, str]:
    load_env_file()
    env = os.environ.copy()
    k_key = (os.getenv("KAGGLE_KEY") or os.getenv("KAGGLE_API_TOKEN") or "").strip()
    k_user = (os.getenv("KAGGLE_USERNAME") or "").strip()
    if k_key and not env.get("KAGGLE_KEY"):
        env["KAGGLE_KEY"] = k_key
    if k_user and not env.get("KAGGLE_USERNAME"):
        env["KAGGLE_USERNAME"] = k_user
    return env


def _kernel_ref() -> str:
    meta = json.loads(META_JSON.read_text(encoding="utf-8"))
    return str(meta["id"])


def inject_jobs(jobs: List[Dict]) -> None:
    txt = WORKER_PY.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    block = "# === V4_JOBS_START ===\nJOBS_PAYLOAD = " + json.dumps(jobs, ensure_ascii=False, indent=4) + "\n# === V4_JOBS_END ==="
    new_txt, n = re.subn(r"# === V4_JOBS_START ===.*?# === V4_JOBS_END ===", lambda _: block, txt, flags=re.S)
    if n != 1:
        raise RuntimeError("V4_JOBS markers not found in kaggle_wan3d_worker/worker.py")
    WORKER_PY.write_text(new_txt, encoding="utf-8")


def dispatch_wan3d_batch(
    jobs: Optional[List[Dict]] = None,
    out_dir: Optional[Path] = None,
    poll_interval: int = 20,
    timeout_sec: int = 2400,
) -> Dict:
    env = _kaggle_env()
    kref = _kernel_ref()
    target_dir = Path(out_dir) if out_dir else (ROOT_DIR / "v3_output" / "v4_kaggle_gpu_clips")
    target_dir.mkdir(parents=True, exist_ok=True)

    if jobs is not None:
        inject_jobs(jobs)

    print(f"[V4-Kaggle] Pushing GPU kernel `{kref}` to Kaggle Cloud...", flush=True)
    rp = subprocess.run(["kaggle", "kernels", "push", "-p", str(WORKER_DIR)], capture_output=True, text=True, env=env, timeout=60)
    print((rp.stdout or rp.stderr).strip(), flush=True)
    if rp.returncode != 0:
        raise RuntimeError(f"kaggle kernels push failed (rc={rp.returncode}): {rp.stderr or rp.stdout}")

    # Wait briefly for Kaggle to transition status from previous run to QUEUED/RUNNING
    time.sleep(10)
    t0 = time.time()
    last_status = ""
    while time.time() - t0 < timeout_sec:
        rs = subprocess.run(["kaggle", "kernels", "status", kref], capture_output=True, text=True, env=env, timeout=30)
        msg = (rs.stdout or rs.stderr).strip()
        low = msg.lower()
        elapsed = int(time.time() - t0)
        if msg != last_status or elapsed % 60 < poll_interval:
            print(f"  [V4-Kaggle {elapsed:4d}s] {msg}", flush=True)
            last_status = msg
        if "complete" in low and "incomplete" not in low:
            break
        if "queued" in low and elapsed >= 120:
            raise RuntimeError(
                "Kaggle API batch GPU is stuck in QUEUED >120s (active Kaggle backend queue outage). "
                "Switch to Modal Serverless GPU or Kaggle Interactive Tunnel!"
            )
        if "error" in low or "cancel" in low:
            # Pull failure log immediately for exact diagnostics
            log_dir = target_dir / "_err_log"
            log_dir.mkdir(parents=True, exist_ok=True)
            subprocess.run(["kaggle", "kernels", "output", kref, "-p", str(log_dir)], capture_output=True, text=True, env=env, timeout=60)
            for lf in sorted(log_dir.glob("*.log")):
                print(f"\n--- KAGGLE ERROR LOG ({lf.name}) ---\n" + lf.read_text(encoding="utf-8", errors="ignore")[-2500:], flush=True)
            raise RuntimeError(f"Kaggle GPU kernel failed: {msg}")
        time.sleep(poll_interval)
    else:
        raise TimeoutError(f"Kaggle GPU kernel `{kref}` timed out after {timeout_sec}s")

    print(f"[V4-Kaggle] Downloading rendered 1080p 3D clips -> {target_dir}", flush=True)
    ro = subprocess.run(["kaggle", "kernels", "output", kref, "-p", str(target_dir)], capture_output=True, text=True, env=env, timeout=180)
    print((ro.stdout or ro.stderr).strip(), flush=True)
    if ro.returncode != 0:
        raise RuntimeError(f"kaggle kernels output failed: {ro.stderr or ro.stdout}")

    mp4s = sorted(target_dir.glob("*.mp4"))
    sheet = target_dir / "wan3d_contact_sheet.jpg"
    rep_p = target_dir / "v4_report.json"
    rep = json.loads(rep_p.read_text(encoding="utf-8")) if rep_p.is_file() else {}
    return {
        "kernel_ref": kref,
        "out_dir": str(target_dir),
        "mp4s": [str(p) for p in mp4s],
        "contact_sheet": str(sheet) if sheet.is_file() else "",
        "report": rep,
    }


if __name__ == "__main__":
    res = dispatch_wan3d_batch()
    print(json.dumps(res, indent=2))