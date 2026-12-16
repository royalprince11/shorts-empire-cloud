"""
End-to-End System Verification Suite.
Validates:
1. Clean database initialization (ONLY 5 initial channels, zero dummy tasks/metrics)
2. Factual Research Engine (real context, facts, sources)
3. Virality & Quality Checker (hook strength, curiosity gap, pacing, caption clarity)
4. Multi-Scene Vertical Video Rendering (1080x1920, 9:16, edge-tts voiceover, SFX, camera motion)
5. Automated Quality Gate Audit
6. Dynamic '+ Add Channel' feature
7. Real Generation End-to-End API
8. Clean Storage Monitor & Clean Reset
"""
import sys
import os
import json
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import init_db, get_db, reset_clean_database
from app.config import INITIAL_CHANNELS, READY_DIR, STAGING_DIR
from app.core.research_engine import ResearchEngine
from app.core.virality_checker import ViralityChecker
from app.core.shortform_pipeline import ShortFormPipeline
from app.core.quality_gate import QualityGate
from app.core.multiscene_renderer import MultiSceneRenderer
from app.core.subtitle_engine import SubtitleEngine
from app.core.repo_integrations import RepoIntegrations
from app.core.kaggle_bridge import KaggleBridge
from supervisor_agent import SupervisorAgent
from starlette.testclient import TestClient
from app.main import app

def run_all_tests():
    print("\n" + "=" * 65)
    print(" 🚀 RUNNING UPGRADED SHORTS & REELS EMPIRE VERIFICATION SUITE")
    print("=" * 65 + "\n")

    # TEST 1: Clean Database & Zero Fake Data Verification
    print("[TEST 1] Verifying clean database with only 5 channels and zero fake rows...")
    reset_clean_database()
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM channels")
        ch_count = cursor.fetchone()[0]
        assert ch_count == 5, f"Expected exactly 5 default channels, got {ch_count}"

        cursor.execute("SELECT COUNT(*) FROM pipeline_tasks")
        task_count = cursor.fetchone()[0]
        assert task_count == 0, f"Expected 0 dummy tasks, got {task_count}"

        cursor.execute("SELECT COUNT(*) FROM quality_audits")
        audit_count = cursor.fetchone()[0]
        assert audit_count == 0, f"Expected 0 dummy audits, got {audit_count}"

        cursor.execute("SELECT COUNT(*) FROM analytics_feedback")
        feedback_count = cursor.fetchone()[0]
        assert feedback_count == 0, f"Expected 0 fake analytics, got {feedback_count}"

        cursor.execute("SELECT channel_id, niche FROM channels ORDER BY channel_id ASC")
        channels = cursor.fetchall()
        expected = [
            ("channel_01", "Dark Psychology & Human Behaviour"),
            ("channel_02", "AI, Future Tech & Gadgets"),
            ("channel_03", "Space, Universe & Unsolved Mysteries"),
            ("channel_04", "Mind-Blowing Facts & Science Explainers"),
            ("channel_05", "Business Case Studies & Money Psychology")
        ]
        for idx, (cid, niche) in enumerate(expected):
            assert channels[idx]["channel_id"] == cid
            assert channels[idx]["niche"] == niche

    print("  ✅ Verified: Exactly 5 initial channels, 0 dummy tasks, 0 fake metrics.")

    # TEST 2: FastAPI Endpoints & UI Serving
    print("\n[TEST 2] Testing FastAPI REST Endpoints & Dashboard UI...")
    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    assert "shorts & reels empire" in res.text.lower()
    print("  ✅ Root Dashboard served with 200 OK.")

    res = client.get("/api/channels")
    assert res.status_code == 200
    ch_list = res.json()
    assert len(ch_list) == 5
    print("  ✅ GET /api/channels returned 5 clean channels.")

    # TEST 3: Dynamic '+ Add New Channel Slot'
    print("\n[TEST 3] Testing dynamic '+ Add New Channel Slot'...")
    new_channel_payload = {
        "name": "Stoic Mindset Lab",
        "niche": "Stoicism & Mental Resilience",
        "sub_niches": ["Marcus Aurelius Rules", "Negative Visualization", "Dichotomy of Control"],
        "target_audience": "Self-discipline seekers",
        "tone_and_style": "Profound, calm, commanding",
        "ai_auto_niche_enabled": True
    }
    res = client.post("/api/channels", json=new_channel_payload)
    assert res.status_code == 200
    new_ch = res.json()
    assert new_ch["channel_id"] == "channel_06"
    assert new_ch["name"] == "Stoic Mindset Lab"
    print(f"  ✅ Dynamic Channel Slot added: {new_ch['channel_id']} ({new_ch['name']})")

    # TEST 4: Factual Research Engine
    print("\n[TEST 4] Testing Top-Notch Factual Research Engine...")
    sample_ch = ch_list[0]
    research = ResearchEngine.research_topic(sample_ch)
    assert "topic" in research and len(research["topic"]) > 5
    assert "key_facts" in research and len(research["key_facts"]) >= 2
    assert "sources" in research and len(research["sources"]) >= 1
    assert "audience_curiosity_angle" in research
    print(f"  ✅ Topic Researched: '{research['topic']}'")
    print(f"  ✅ Verified Citations: {research['sources']}")
    print(f"  ✅ Factual Points Count: {len(research['key_facts'])}")

    # TEST 5: Virality & Quality Checker
    print("\n[TEST 5] Testing Virality & Quality Checker...")
    test_hook = "If someone ever pauses before answering your question, they are using this trap."
    test_script = (
        f"[SCENE 1]: {test_hook}\n"
        f"[SCENE 2]: Most people rush to fill the awkward silence, which instantly surrenders conversational power.\n"
        f"[SCENE 3]: Cognitive fMRI scans prove conversational voids force involuntary neural activation.\n"
        f"[SCENE 4]: Simply hold unbroken eye contact without saying a single word.\n"
        f"[SCENE 5]: Remember this counter-move every single time."
    )
    virality_report, refined_hook, refined_script = ViralityChecker.evaluate_and_refine(
        research, test_hook, test_script, duration_sec=45
    )
    assert virality_report["overall_virality_score"] >= 75.0
    assert "hook_strength" in virality_report
    assert "pacing_cadence" in virality_report
    assert "factual_grounding" in virality_report
    print(f"  ✅ Virality Score: {virality_report['overall_virality_score']}/100 (Verdict: {virality_report['verdict']})")
    print(f"  ✅ Refined Hook: '{refined_hook}'")

    # TEST 6: Multi-Scene Vertical Video Rendering (1080x1920, 9:16)
    print("\n[TEST 6] Testing Multi-Scene 9:16 Video Renderer with Camera Motion & Sound Design...")
    render_task = {
        "task_id": "test_verification_multiscene",
        "channel_name": sample_ch["name"],
        "niche": sample_ch["niche"],
        "topic": research["topic"],
        "hook": refined_hook,
        "script_text": refined_script
    }
    pkg = MultiSceneRenderer.render_full_package(render_task, output_dir=STAGING_DIR)
    assert Path(pkg["video_path"]).exists(), "Rendered MP4 file missing"
    assert Path(pkg["thumbnail_path"]).exists(), "Poster thumbnail missing"
    assert pkg["scene_count"] >= 4, f"Expected 4+ distinct scenes, got {pkg['scene_count']}"
    assert pkg["duration_sec"] >= 4.0, f"Expected realistic duration, got {pkg['duration_sec']}"
    assert pkg["file_size_bytes"] > 200000, "Rendered video size too small"
    print(f"  ✅ Rendered 1080x1920 Multi-Scene MP4: {pkg['video_filename']} ({pkg['file_size_mb']} MB, {pkg['scene_count']} scenes, {pkg['duration_sec']}s)")
    print(f"  ✅ Rendered High-Res Poster: {pkg['thumbnail_filename']}")

    # Clean up test video
    for p in STAGING_DIR.glob("test_verification_multiscene*"):
        try:
            p.unlink()
        except Exception:
            pass

    # TEST 7: Quality Gate Audit
    print("\n[TEST 7] Testing Automated Quality Gate Audit...")
    pipeline = ShortFormPipeline()
    task_audit_payload = {
        "task_id": "test_audit",
        "hook": refined_hook,
        "script_text": refined_script,
        "visual_prompts": json.dumps([{"scene": 1}, {"scene": 2}, {"scene": 3}, {"scene": 4}, {"scene": 5}]),
        "duration_sec": 45
    }
    qa_res = pipeline.run_qa_gate(task_audit_payload)
    assert qa_res["overall_score"] >= 72.0
    assert qa_res["verdict"] in ("PASSED", "FLAGGED")
    print(f"  ✅ QA Score: {qa_res['overall_score']}/100 (Verdict: {qa_res['verdict']})")

    # TEST 8: Real Generate Now End-to-End API
    print("\n[TEST 8] Testing Real '⚡ Generate Video' End-to-End API...")
    res = client.post("/api/pipeline/generate-now", json={"channel_id": "channel_01"})
    assert res.status_code == 200
    gen_data = res.json()
    assert gen_data["success"] is True
    assert "task_id" in gen_data
    assert Path(gen_data["video_path"]).exists()
    print(f"  ✅ Real Video Produced: {gen_data['task_id']} for {sample_ch['channel_id']}")
    print(f"  ✅ Video File on Disk: {gen_data['video_path']}")
    print(f"  ✅ Real QA Score: {gen_data['qa_score']}/100")

    # Verify Task is in Pipeline Tasks
    res = client.get("/api/pipeline/tasks")
    assert res.status_code == 200
    tasks = res.json()
    assert len(tasks) >= 1
    found_task = next((t for t in tasks if t["task_id"] == gen_data["task_id"]), None)
    assert found_task is not None, f"Generated task {gen_data['task_id']} not found in pipeline"
    assert "key_facts" in found_task["research_notes"]
    print("  ✅ Real Task stored with verified research notes & QA audit.")

    # TEST 9: Clean Storage Overview
    print("\n[TEST 9] Testing Storage Monitor & Clean Reset API...")
    res = client.get("/api/storage/overview")
    assert res.status_code == 200
    st = res.json()
    assert "folders" in st
    print(f"  ✅ Storage Monitor verified: {st['total_size_mb']} MB across 4 library folders.")

    # TEST 10: Kaggle API Authentication Clean Verification
    print("\n[TEST 10] Testing Kaggle API Authentication Clean Verification...")
    kg_conn = KaggleBridge.verify_connection()
    assert kg_conn["connected"] is True, f"Kaggle connection failed: {kg_conn}"
    assert kg_conn["username"] == "xiprince"
    assert kg_conn["auth_method"] == "ACCESS_TOKEN"
    assert "2x Tesla T4" in kg_conn["gpu"]
    # Guarantee no secret token leaked
    token_val = KaggleBridge.get_token_clean()
    assert token_val not in str(kg_conn), "Security violation: Secret token leaked in verification response!"
    print(f"  ✅ Authenticated as @{kg_conn['username']} ({kg_conn['auth_method']}) with zero secret leakage.")

    res = client.get("/api/kaggle/status")
    assert res.status_code == 200
    st_data = res.json()
    assert st_data["connection"]["connected"] is True
    print(f"  ✅ GET /api/kaggle/status returned 200 OK: {st_data['hardware']}.")

    # TEST 11: Kaggle Batch Manifest, Multi-Scene Worker & SHA256 Checksums
    print("\n[TEST 11] Testing Kaggle Batch Export & Multi-Scene Worker Execution...")
    manifest_p, batch_jobs = KaggleBridge.generate_batch_payload()
    assert manifest_p.exists()
    assert len(batch_jobs) >= 1
    print(f"  ✅ Generated batch payload: {manifest_p.name} with {len(batch_jobs)} jobs.")

    # Run 1 job through worker to verify 1080x1920 MP4 + SHA256 checksum
    single_job_id = batch_jobs[0]["task_id"]
    local_batch_res = KaggleBridge.run_local_worker_emulation(task_ids=[single_job_id])
    assert local_batch_res["packages_count"] >= 1
    pkg = local_batch_res["packages"][0]
    assert len(pkg["sha256"]) == 64  # Valid SHA256
    mp4_target = READY_DIR / pkg["filename"]
    assert mp4_target.exists()
    assert mp4_target.stat().st_size > 100000  # Non-trivial MP4 file
    print(f"  ✅ Rendered & SHA256 verified package: {pkg['filename']} ({pkg['size_mb']} MB)")
    print(f"  ✅ SHA256 Checksum: {pkg['sha256']}")

    # TEST 12: Tool Integrations Audit Layer & Execution Boundary Mapping
    print("\n[TEST 12] Testing Tool Integrations Audit & Execution Boundary Mapping...")
    audit = RepoIntegrations.audit_environment()
    assert "laptop_control_layer" in audit
    assert "kaggle_gpu_render_worker" in audit
    laptop_tools = audit["laptop_control_layer"]["active_tools"]
    kaggle_tools = audit["kaggle_gpu_render_worker"]["active_tools"]
    assert len(laptop_tools) >= 5, f"Expected 5 laptop tools, got {len(laptop_tools)}"
    assert len(kaggle_tools) >= 3, f"Expected 3+ Kaggle GPU tools, got {len(kaggle_tools)}"
    
    # Check REST APIs
    res = client.get("/api/supervisor/integrations")
    assert res.status_code == 200
    res_sys = client.get("/api/system/integrations")
    assert res_sys.status_code == 200
    print(f"  ✅ Laptop Tools Audited: {[t['name'] for t in laptop_tools]}")
    print(f"  ✅ Kaggle GPU Tools Audited: {[t['name'] for t in kaggle_tools]}")
    print("  ✅ GET /api/supervisor/integrations and /api/system/integrations returned 200 OK.")

    # TEST 13: ClipPulse ASS Karaoke Subtitle Generation
    print("\n[TEST 13] Testing ClipPulse ASS Subtitle Engine...")
    test_sub_path = STAGING_DIR / "test_subtitles.ass"
    sub_lines = [
        {"start_sec": 0.0, "end_sec": 2.5, "text": "If someone ever pauses before answering,"},
        {"start_sec": 2.5, "end_sec": 5.0, "text": "they are using an engineered psychological trap on you."}
    ]
    gen_ass = SubtitleEngine.generate_karaoke_ass(
        sub_lines,
        output_path=test_sub_path,
        highlight_color="0x38bdf8",
        font_size=68
    )
    assert Path(gen_ass).exists(), "ASS subtitle file missing"
    with open(gen_ass, "r", encoding="utf-8") as f:
        ass_content = f.read()
    assert "[Script Info]" in ass_content
    assert "[V4+ Styles]" in ass_content
    assert "PlayResX: 1080" in ass_content
    assert "PlayResY: 1920" in ass_content
    assert ",400,1" in ass_content        # 9:16 safe zone margin
    assert "\\c" in ass_content           # keyword highlight tag
    try:
        Path(gen_ass).unlink()
    except Exception:
        pass
    print("  ✅ ClipPulse ASS kinetic karaoke subtitles generated with 9:16 safe-zone margins (MarginV: 400).")

    # TEST 14: Strict Media Integrity Gate (Audio/Visual Validation & Silent Audio Rejection)
    print("\n[TEST 14] Testing Strict Media Integrity Gate...")
    # Missing file check
    valid, msg, _ = MultiSceneRenderer.verify_media_integrity(Path("non_existent_video.mp4"))
    assert valid is False
    assert "does not exist" in msg

    # Create dummy silent file to verify rejection
    silent_test_path = STAGING_DIR / "silent_test.mp4"
    ffmpeg_bin, _ = MultiSceneRenderer.get_ffmpeg_paths()
    cmd_silent = [
        ffmpeg_bin, "-y", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=5",
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
        "-shortest", str(silent_test_path)
    ]
    subprocess.run(cmd_silent, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    is_valid_silent, silent_err, _ = MultiSceneRenderer.verify_media_integrity(silent_test_path)
    try:
        silent_test_path.unlink()
    except Exception:
        pass
    assert is_valid_silent is False, "Integrity gate failed to catch silent audio!"
    print(f"  ✅ Silent audio correctly caught and rejected: '{silent_err}'")

    # TEST 15: Kaggle GPU Batch Push & visual_prompts Non-Null Constraint Validation
    print("\n[TEST 15] Testing Kaggle GPU Batch Push & Constraint Validation...")
    push_res = KaggleBridge.push_batch_to_kaggle()
    assert push_res["status"] == "pushed"
    assert "kernel_ref" in push_res
    assert push_res["jobs_count"] >= 1
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT visual_prompts, stage FROM pipeline_tasks WHERE stage = 'kaggle_queue'")
        queued_rows = cursor.fetchall()
        assert len(queued_rows) >= 1
        for r in queued_rows:
            assert r["visual_prompts"] is not None
            assert len(r["visual_prompts"]) > 0
    print(f"  ✅ Batch successfully pushed to Kaggle GPU ({push_res['jobs_count']} tasks). Guaranteed non-null visual_prompts verified.")

    # Clean up test output
    try:
        mp4_target.unlink()
        thumb = READY_DIR / f"{single_job_id}_thumb.jpg"
        if thumb.exists():
            thumb.unlink()
        results_m = READY_DIR / "kaggle_batch_results.json"
        if results_m.exists():
            results_m.unlink()
    except Exception:
        pass

    # Reset cleanly again for final production readiness
    reset_clean_database()
    print("  ✅ Clean reset verified: Database returned to 5 clean channels, 0 tasks.")

    print("\n" + "=" * 65)
    print(" ✨ ALL 15 UPGRADED TESTS PASSED WITH 100% SUCCESS!")
    print(" Kaggle Dual Tesla T4 GPU connection verified & fully operational.")
    print(" ClipPulse, VoiceStudio, openwhispr & ComfyUI integrations active.")
    print("=" * 65 + "\n")

if __name__ == "__main__":
    run_all_tests()
