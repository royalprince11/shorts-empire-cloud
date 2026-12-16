"""
V7.0 Headless Kaggle Cloud Studio Worker
Runs inside Kaggle Cloud (P100 GPU OR 4-vCPU 30GB-RAM CPU — ZERO laptop load, ZERO GitHub Actions minutes!).
Clones latest `royalprince11/Social-Media-Automation`, loads secrets from `xiprince/shorts-empire-secrets`,
renders the full 1080p Short, and writes final MP4 to `/kaggle/working/final_v7_short.mp4`.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

WORK = Path("/kaggle/working")
REPO = Path("/tmp/shorts_empire_v7")
JOB_CFG_STR = r"""__V7_JOB_JSON__"""


def _sh(cmd, cwd=None, check=True):
    print(f"$ {' '.join(cmd)}", flush=True)
    return subprocess.run(cmd, cwd=cwd, check=check)


def _load_kaggle_secrets():
    for root in (Path("/kaggle/input/shorts-empire-secrets"), Path("/kaggle/input")):
        if not root.is_dir():
            continue
        for cand in list(root.rglob(".env")) + list(root.rglob("secrets.json")) + list(root.rglob("env.txt")):
            if cand.suffix == ".json":
                try:
                    data = json.loads(cand.read_text(encoding="utf-8-sig"))
                    for k, v in data.items():
                        if v:
                            os.environ[str(k)] = str(v)
                    return cand
                except Exception:
                    continue
            else:
                for ln in cand.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
                    ln = ln.strip()
                    if ln and not ln.startswith("#") and "=" in ln:
                        k, v = ln.split("=", 1)
                        os.environ[k.strip()] = v.strip().strip('"').strip("'")
                return cand
    return None


def main():
    cfg = json.loads(JOB_CFG_STR)
    print(f"=== V7.0 KAGGLE CLOUD WORKER | MODE={cfg.get('mode')} | TOPIC={cfg.get('topic') or cfg.get('category')} ===", flush=True)

    # Check GPU status cleanly
    try:
        import torch
        if torch.cuda.is_available():
            print(f"[GPU ACTIVE] {torch.cuda.get_device_name(0)} ({round(torch.cuda.get_device_properties(0).total_memory/1e9, 1)} GB VRAM)", flush=True)
        else:
            print("[CPU CLOUD MODE] 4-vCPU / 30GB RAM Kaggle Cloud Runner active!", flush=True)
    except Exception:
        print("[CPU CLOUD MODE] Kaggle Cloud Runner active!", flush=True)

    if cfg.get("probe_only"):
        (WORK / "probe_ok.json").write_text(json.dumps({"status": "ok", "mode": "probe"}), encoding="utf-8")
        print("[PROBE COMPLETE] Kaggle Cloud Worker executed cleanly!", flush=True)
        return

    sec_src = _load_kaggle_secrets()
    print(f"[Secrets] Loaded from: {sec_src}", flush=True)

    if REPO.exists():
        shutil.rmtree(REPO, ignore_errors=True)
    _sh(["git", "clone", "--depth", "1", "https://github.com/royalprince11/Social-Media-Automation.git", str(REPO)])

    # Write loaded secrets into repo .env for v3_studio
    env_lines = [f"{k}={v}" for k, v in os.environ.items() if any(k.startswith(p) for p in ("GEMINI_", "CLOUDFLARE_", "TAVILY_", "UNSPLASH_", "HF_", "NVIDIA_", "SARVAM_", "TELEGRAM_", "SUPABASE_", "TTS_", "EDGE_", "VOICE_"))]
    (REPO / ".env").write_text("\n".join(env_lines) + "\n", encoding="utf-8")

    # Install lightweight Python + Node deps for Remotion & v3_studio
    _sh([sys.executable, "-m", "pip", "install", "-q", "httpx", "pillow", "numpy", "edge-tts", "gradio_client", "onnxruntime"])
    rem_dir = REPO / "engines" / "remotion_studio"
    if rem_dir.is_dir() and not (rem_dir / "node_modules").is_dir():
        _sh(["npm", "ci", "--no-audit", "--no-fund"], cwd=str(rem_dir), check=False)

    cmd = [sys.executable, "-m", "v3_studio.produce", "--mode", "explainer3d"]
    if cfg.get("topic"):
        cmd += ["--topic", str(cfg["topic"])]
    else:
        cmd += ["--trending", "--category", str(cfg.get("category") or "science"), "--pick", str(cfg.get("pick") or 1)]
    _sh(cmd, cwd=str(REPO))

    mp4s = sorted((REPO / "v3_output").glob("v3_final_*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not mp4s:
        raise RuntimeError("No final MP4 produced inside Kaggle worker!")
    out_mp4 = WORK / "final_v7_short.mp4"
    shutil.copy2(mp4s[0], out_mp4)
    print(f"[KAGGLE CLOUD DONE] Saved -> {out_mp4} ({out_mp4.stat().st_size/(1024*1024):.2f} MB)", flush=True)


if __name__ == "__main__":
    main()