"""
V6.0 Multi-Channel Empire Batch Producer (Zero per-video video-gen API cost)
Run 5 niches x 3-5 videos/day automatically on local PC or GitHub Actions:
  python -m v3_studio.batch_empire --channels tech,science,business,geopolitics,general --per-channel 3
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description="V6.0 Multi-Channel Zero-Cost Shorts Batch Runner")
    ap.add_argument("--channels", default="tech,science,business,geopolitics,general", help="Comma-separated niche categories")
    ap.add_argument("--per-channel", type=int, default=3, help="Videos per channel (5x3=15, 5x5=25)")
    args = ap.parse_args()

    cats = [c.strip() for c in args.channels.split(",") if c.strip()]
    total = len(cats) * args.per_channel
    done_ok, done_fail = 0, 0
    t0 = time.time()

    print(f"=== V6.0 EMPIRE BATCH: {len(cats)} channels x {args.per_channel} = {total} Shorts (0-Cost Repo-First) ===", flush=True)
    for cat in cats:
        for rank in range(1, args.per_channel + 1):
            idx = done_ok + done_fail + 1
            print(f"\n[{idx}/{total}] Channel={cat.upper()} | Trend Rank=#{rank}", flush=True)
            r = subprocess.run(
                [sys.executable, "-m", "v3_studio.produce", "--mode", "explainer3d", "--trending", "--category", cat, "--pick", str(rank)],
                cwd=str(ROOT),
            )
            if r.returncode == 0:
                done_ok += 1
            else:
                done_fail += 1

    print(f"\n=== BATCH COMPLETE in {(time.time() - t0)/60:.1f}m | Success={done_ok}/{total} | Failed={done_fail} ===", flush=True)


if __name__ == "__main__":
    main()