import urllib.request
import json
import time

def main():
    print(">>> Sending POST /api/brain/generate-async...")
    payload = {
        "channel_id": "channel_02",
        "mode": "AUTO",
        "force_engine": "remotion_ui",
        "topic_suggestion": "Next-Gen Quantum NPUs: Silicon That Defies Moores Law"
    }
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/brain/generate-async",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        print("Started:", res)
        job_id = res["job_id"]

    print(f">>> Polling job {job_id}...")
    last_pct = -1
    while True:
        time.sleep(3)
        status_url = f"http://127.0.0.1:8000/api/brain/generate-status/{job_id}"
        with urllib.request.urlopen(status_url) as s_resp:
            job = json.loads(s_resp.read().decode("utf-8"))
        status = job.get("status")
        pct = job.get("progress_percent", 0)
        step_label = job.get("current_step_label", "")
        elapsed = job.get("elapsed_sec", 0)
        if pct != last_pct:
            print(f"[{pct}%] {step_label} (Status: {status}, Elapsed: {elapsed}s)")
            last_pct = pct
        if status in ["COMPLETED", "CHECKPOINT_PAUSED", "FAILED"]:
            print(f">>> Final status: {status}")
            if status == "FAILED":
                print("ERROR:", job.get("error"))
                raise SystemExit(1)
            task_id = job.get("result", {}).get("task_id")
            print(f"Task ID: {task_id}")
            
            # Test GET /api/storage/task-media/<task_id>.mp4
            media_url = f"http://127.0.0.1:8000/api/storage/task-media/{task_id}.mp4"
            m_req = urllib.request.Request(media_url)
            with urllib.request.urlopen(m_req) as m_resp:
                cl = m_resp.getheader("Content-Length")
                print(f"GET {media_url} -> HTTP {m_resp.status}, Content-Length: {cl} bytes")
                assert m_resp.status == 200
                assert int(cl) > 1000000
                
            # Test GET /api/pipeline/tasks
            tasks_url = "http://127.0.0.1:8000/api/pipeline/tasks"
            with urllib.request.urlopen(tasks_url) as t_resp:
                tasks_data = json.loads(t_resp.read().decode("utf-8"))
                tasks_list = tasks_data if isinstance(tasks_data, list) else tasks_data.get("tasks", [])
                print(f"GET {tasks_url} -> HTTP {t_resp.status}, Count: {len(tasks_list)} tasks")
                assert len(tasks_list) > 0
                
            print(">>> ALL VERIFICATION CHECKS PASSED SUCCESSFULLY!")
            break

if __name__ == "__main__":
    main()
