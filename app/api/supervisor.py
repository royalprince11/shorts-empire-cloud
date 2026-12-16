"""
Supervisor Management API Router.
Controls the autonomous agent, kill switch, sandbox mode, and logs.
"""
from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List
from app.database import get_db, get_iso_now
from app.models import SupervisorStatusResponse, ToggleStateRequest
from supervisor_agent import SupervisorAgent

router = APIRouter(prefix="/api/supervisor", tags=["supervisor"])

@router.get("/status")
def get_supervisor_status():
    """Returns real-time status of the autonomous background orchestrator."""
    with get_db() as conn:
        cursor = conn.cursor()

        # Settings
        cursor.execute("SELECT key, value FROM supervisor_settings")
        settings = {row["key"]: row["value"] for row in cursor.fetchall()}

        # Tasks grouped by stage
        cursor.execute("SELECT stage, COUNT(*) as count FROM pipeline_tasks GROUP BY stage")
        tasks_by_stage = {row["stage"]: row["count"] for row in cursor.fetchall()}

        cursor.execute("SELECT COUNT(*) FROM pipeline_tasks")
        total_tasks = cursor.fetchone()[0]

        # Recent Logs
        cursor.execute("""
        SELECT * FROM supervisor_logs
        ORDER BY id DESC LIMIT 20
        """)
        recent_logs = [dict(row) for row in cursor.fetchall()]

    kill_switch = settings.get("kill_switch", "0") == "1"
    sandbox_mode = settings.get("sandbox_mode", "1") == "1"
    last_action = settings.get("last_action", "System Ready")
    last_heartbeat = settings.get("last_heartbeat", "Never")

    return {
        "is_active": not kill_switch,
        "kill_switch_active": kill_switch,
        "sandbox_mode": sandbox_mode,
        "last_action": last_action,
        "last_heartbeat": last_heartbeat,
        "next_scheduled_action": "Continuous autonomous monitoring (every 20s)",
        "total_tasks": total_tasks,
        "tasks_by_stage": tasks_by_stage,
        "recent_logs": recent_logs
    }

@router.post("/trigger-cycle")
def trigger_supervisor_cycle():
    """Triggers an immediate autonomous management cycle."""
    agent = SupervisorAgent()
    result = agent.run_cycle()
    return result

@router.post("/toggle-sandbox")
def toggle_sandbox_mode(req: ToggleStateRequest):
    """Enables or disables Sandbox / Dry-Run Mode."""
    val = "1" if req.enabled else "0"
    with get_db() as conn:
        conn.execute("""
        INSERT INTO supervisor_settings (key, value) VALUES ('sandbox_mode', ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """, (val,))

        action_msg = f"Sandbox Mode set to {'ENABLED (₹0 Safe Dry-Run)' if req.enabled else 'DISABLED (Live OAuth)'}."
        conn.execute("""
        INSERT INTO supervisor_logs (log_type, channel_id, message, timestamp)
        VALUES ('INFO', 'system', ?, ?)
        """, (action_msg, get_iso_now()))

    return {"sandbox_mode": req.enabled, "message": action_msg}

@router.post("/toggle-kill-switch")
def toggle_kill_switch(req: ToggleStateRequest):
    """Toggles Global Emergency Kill Switch."""
    val = "1" if req.enabled else "0"
    with get_db() as conn:
        conn.execute("""
        INSERT INTO supervisor_settings (key, value) VALUES ('kill_switch', ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """, (val,))

        action_msg = f"Global Kill Switch set to {'ON (Supervisor Paused)' if req.enabled else 'OFF (Supervisor Resumed)'}."
        log_type = "WARNING" if req.enabled else "INFO"
        conn.execute("""
        INSERT INTO supervisor_logs (log_type, channel_id, message, timestamp)
        VALUES (?, 'system', ?, ?)
        """, (log_type, action_msg, get_iso_now()))

    return {"kill_switch": req.enabled, "message": action_msg}

@router.get("/logs")
def get_supervisor_logs(limit: int = 50):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM supervisor_logs ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(row) for row in cursor.fetchall()]

@router.get("/integrations")
def get_system_integrations():
    """Returns audited sibling repo integrations and execution boundary mapping."""
    from app.core.repo_integrations import RepoIntegrations
    return RepoIntegrations.audit_environment()
