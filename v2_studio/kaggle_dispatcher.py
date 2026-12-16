"""
Shorts Empire — Zero-Link Kaggle GPU Dispatcher & Output Puller
1. Zips v2_props.json + referenced Remotion public/ assets -> uploads to Supabase Storage (`render-bundles`)
2. Enqueues `queued` row in Supabase `render_jobs` & pushes `kaggle_worker` if idle
3. Polls `render_jobs` until `done`, waits for Kaggle kernel output commit, pulls `out_<job>.mp4`
   directly via `kaggle kernels output` (0 Supabase output egress!) into `out_mp4_path`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

ROOT = Path(__file__).resolve().parents[1]
KAGGLE_DIR = ROOT / "kaggle_worker"
BUCKET = "render-bundles"


def _sb_env() -> tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_SERVICE_KEY")
        or os.getenv("SUPABASE_KEY")
        or ""
    ).strip()
    if not (url and key):
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY for Kaggle queue dispatch")
    return url, key


def _kernel_id() -> str:
    meta = json.loads((KAGGLE_DIR / "kernel-metadata.json").read_text(encoding="utf-8"))
    return str(meta["id"])


def build_render_bundle(props_path: Path, remotion_public_dir: Path, out_zip: Path) -> Path:
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(props_path, arcname="remotion_props.json")
        props_text = props_path.read_text(encoding="utf-8")
        if remotion_public_dir.is_dir():
            for fp in remotion_public_dir.rglob("*"):
                if fp.is_file():
                    rel = fp.relative_to(remotion_public_dir).as_posix()
                    if rel in props_text or fp.name in props_text:
                        zf.write(fp, arcname=f"public/{rel}")
    return out_zip


def _kernel_status(kernel_id: str) -> str:
    st = subprocess.run(["kaggle", "kernels", "status", kernel_id], capture_output=True, text=True)
    return (st.stdout + "\n" + st.stderr).strip().lower()


def trigger_kaggle_worker_if_idle() -> bool:
    kid = _kernel_id()
    status_out = _kernel_status(kid)
    if "running" in status_out or "queued" in status_out:
        print(f"[Kaggle-GPU] Worker {kid} already active ({status_out}); it will pick up queued job automatically.")
        return False

    worker_py = KAGGLE_DIR / "worker.py"
    txt = worker_py.read_text(encoding="utf-8")
    txt = re.sub(r"# BUILD_NONCE:.*", f"# BUILD_NONCE: {int(time.time())}", txt)
    worker_py.write_text(txt, encoding="utf-8")

    push = subprocess.run(["kaggle", "kernels", "push", "-p", str(KAGGLE_DIR)], capture_output=True, text=True)
    if push.returncode != 0:
        raise RuntimeError(f"kaggle kernels push failed:\n{push.stdout}\n{push.stderr}")
    print(f"[Kaggle-GPU] Triggered headless T4 GPU run: {push.stdout.strip()}")
    return True


def _delete_bundle_safe(sb_url: str, sb_key: str, bundle_obj: str) -> None:
    try:
        httpx.delete(
            f"{sb_url}/storage/v1/object/{BUCKET}",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json"},
            json={"prefixes": [bundle_obj.lstrip("/")]},
            timeout=15.0,
        )
    except Exception:
        pass


def dispatch_and_wait_kaggle_gpu(
    topic: str,
    niche: str,
    style: str,
    props_path: Path,
    remotion_public_dir: Path,
    out_mp4_path: Path,
    max_wait_sec: int = 1080,
    meta: Optional[Dict[str, Any]] = None,
) -> Path:
    sb_url, sb_key = _sb_env()
    kid = _kernel_id()
    ts = int(time.time())
    bundle_zip = props_path.parent / f"kaggle_bundle_{ts}.zip"
    build_render_bundle(props_path, remotion_public_dir, bundle_zip)

    zip_mb = round(bundle_zip.stat().st_size / (1024 * 1024), 2)
    bundle_obj = f"inputs/job_{ts}.zip"
    hdrs = {"apikey": sb_key, "Authorization": f"Bearer {sb_key}"}

    with httpx.Client(timeout=120.0) as client:
        up = client.post(
            f"{sb_url}/storage/v1/object/{BUCKET}/{bundle_obj}",
            headers={**hdrs, "Content-Type": "application/zip", "x-upsert": "true"},
            content=bundle_zip.read_bytes(),
        )
        up.raise_for_status()
        bundle_zip.unlink(missing_ok=True)

        ins = client.post(
            f"{sb_url}/rest/v1/render_jobs",
            headers={**hdrs, "Content-Type": "application/json", "Prefer": "return=representation"},
            json={
                "status": "queued",
                "topic": topic,
                "niche": niche,
                "style": style,
                "bundle_path": bundle_obj,
                "meta_json": meta or {},
            },
        )
        ins.raise_for_status()
        job = ins.json()[0]

    jid = str(job["id"])
    expected_file = f"out_{jid[:8]}.mp4"
    print(f"[Kaggle-GPU] Enqueued job={jid[:8]} (bundle={zip_mb} MB) -> triggering {kid}...")

    try:
        trigger_kaggle_worker_if_idle()
        t_start = time.monotonic()
        last_log = 0.0
        job_done = False

        with httpx.Client(timeout=20.0) as client:
            while time.monotonic() - t_start < max_wait_sec:
                time.sleep(10)
                elapsed = int(time.monotonic() - t_start)
                r = client.get(
                    f"{sb_url}/rest/v1/render_jobs",
                    headers=hdrs,
                    params={"id": f"eq.{jid}", "select": "status,output_video_url,error_log"},
                )
                r.raise_for_status()
                rows = r.json()
                row = rows[0] if rows else {}
                st = str(row.get("status") or "")

                if st == "done":
                    print(f"[Kaggle-GPU] Job {jid[:8]} finished on T4 GPU in {elapsed}s! Waiting for output commit...")
                    job_done = True
                    break
                if st == "failed":
                    raise RuntimeError(f"Kaggle GPU worker job failed: {row.get('error_log')}")

                if elapsed - last_log >= 30:
                    kst = _kernel_status(kid)
                    print(f"[Kaggle-GPU] {elapsed}s elapsed | job_status={st} | kernel={kst}")
                    last_log = elapsed
                    if ("error" in kst or "cancel" in kst) and elapsed > 45:
                        raise RuntimeError(f"Kaggle kernel aborted: {kst}")
                    if "complete" in kst and st == "queued" and elapsed > 90:
                        # Previous run finished before claiming our job; re-push once
                        trigger_kaggle_worker_if_idle()

        if not job_done:
            raise TimeoutError(f"Kaggle GPU job {jid[:8]} timed out after {max_wait_sec}s")

        # Wait for Kaggle to finalize /kaggle/working output & pull single MP4
        dl_dir = props_path.parent / f"kaggle_out_{jid[:8]}"
        for attempt in range(1, 16):
            kst = _kernel_status(kid)
            if "complete" in kst or attempt >= 5:
                if dl_dir.exists():
                    shutil.rmtree(dl_dir, ignore_errors=True)
                dl_dir.mkdir(parents=True, exist_ok=True)
                out_res = subprocess.run(
                    ["kaggle", "kernels", "output", kid, "-p", str(dl_dir)],
                    capture_output=True,
                    text=True,
                )
                cand = dl_dir / expected_file
                if out_res.returncode == 0 and cand.is_file() and cand.stat().st_size > 80_000:
                    shutil.copy2(cand, out_mp4_path)
                    shutil.rmtree(dl_dir, ignore_errors=True)
                    size_mb = round(out_mp4_path.stat().st_size / (1024 * 1024), 2)
                    print(f"[Kaggle-GPU] Pulled crisp GPU render {expected_file} ({size_mb} MB) cleanly!")
                    return out_mp4_path
            time.sleep(8)

        raise RuntimeError(f"Could not download {expected_file} from Kaggle kernel output after completion")
    except Exception:
        _delete_bundle_safe(sb_url, sb_key, bundle_obj)
        raise
