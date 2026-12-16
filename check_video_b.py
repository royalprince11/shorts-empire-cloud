import os
import sqlite3
import subprocess
import urllib.request
from pathlib import Path

WORKSPACE = Path(r"C:\Users\Prince\.gemini\antigravity\scratch\shorts-reels-empire")
DB_PATH = WORKSPACE / "data" / "empire.db"

def main():
    print("=== VERIFYING VIDEO B IN EMPIRE SYSTEM ===")
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    rows = c.execute("""
        SELECT task_id, channel_id, topic, narrative_framework, visual_theme, 
               format_blueprint, duration_sec, stage, video_path, visual_prompts
        FROM pipeline_tasks 
        WHERE channel_id = 'channel_02'
        ORDER BY created_at DESC LIMIT 1
    """).fetchall()
    
    if not rows:
        print("[!] No task found for channel_02 yet.")
        return
        
    task = rows[0]
    task_id, channel_id, topic, framework, theme, blueprint, duration, stage, video_path, visual_prompts = task
    
    print(f"Task ID: {task_id}")
    print(f"Channel: {channel_id}")
    print(f"Topic: {topic}")
    print(f"Narrative Framework: {framework}")
    print(f"Visual Theme: {theme}")
    print(f"Format Blueprint: {blueprint}")
    print(f"Stage: {stage}")
    print(f"Reported Duration: {duration}s")
    
    has_base64 = "data:image" in (visual_prompts or "")
    print(f"Base64 in visual_prompts: {has_base64}")
    
    db_size_kb = os.path.getsize(DB_PATH) / 1024
    print(f"SQLite DB Size: {db_size_kb:.1f} KB (Target: < 1000 KB)")
    
    # Locate video file
    cand_paths = [
        WORKSPACE / "library" / "published" / f"{task_id}.mp4",
        WORKSPACE / "library" / "ready" / f"{task_id}.mp4",
        WORKSPACE / "workspace" / task_id / "final_burn_subtitles.mp4",
        Path(video_path) if video_path else None
    ]
    actual_file = None
    for p in cand_paths:
        if p and p.exists() and p.stat().st_size > 100000:
            actual_file = p
            break
            
    if not actual_file:
        print(f"[!] Video file not found yet for {task_id}")
        return
        
    print(f"Actual Video File: {actual_file} ({actual_file.stat().st_size / (1024*1024):.2f} MB)")
    
    # ffprobe duration
    ffprobe_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(actual_file)]
    dur_str = subprocess.check_output(ffprobe_cmd).decode().strip()
    exact_duration = float(dur_str)
    print(f"Exact Duration via ffprobe: {exact_duration:.2f}s")
    
    # volumedetect
    vol_cmd = ["ffmpeg", "-i", str(actual_file), "-af", "volumedetect", "-vn", "-sn", "-dn", "-f", "null", "NUL"]
    vol_res = subprocess.run(vol_cmd, capture_output=True, text=True)
    max_vol = None
    mean_vol = None
    for l in vol_res.stderr.splitlines():
        if "max_volume:" in l:
            max_vol = l.strip()
        if "mean_volume:" in l:
            mean_vol = l.strip()
    print(f"Volume Analysis: {max_vol}, {mean_vol}")
    
    # Storage API test
    url = f"http://127.0.0.1:8000/api/storage/task-media/{task_id}.mp4"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req) as resp:
            print(f"Storage API GET {url} -> HTTP {resp.status}, Content-Length: {resp.getheader('Content-Length')}")
    except Exception as e:
        print(f"[!] Storage API request failed: {e}")

if __name__ == "__main__":
    main()
