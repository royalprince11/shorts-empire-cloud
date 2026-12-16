"""
Studio User Preferences API Router.
Persists Production Defaults & Scheduling/Automation settings in SQLite `studio_settings`.
"""
from typing import Any, Dict, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.database import (
    STUDIO_PREF_DEFAULTS,
    get_db,
    get_iso_now,
    get_studio_preferences,
    init_db,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


class StudioPreferencesRequest(BaseModel):
    default_language: Optional[str] = None
    target_duration: Optional[str] = None
    voice_pace: Optional[str] = None
    subtitle_style: Optional[str] = None
    default_watermark: Optional[str] = None
    default_timezone: Optional[str] = None
    autopilot_global_enabled: Optional[bool] = None
    max_daily_renders: Optional[int] = None
    auto_cleanup_temp: Optional[bool] = None


@router.get("/preferences")
def get_studio_preferences_endpoint():
    """Returns persisted Studio Production Defaults and Automation preferences."""
    init_db(clean_reset=False)
    return get_studio_preferences()


@router.post("/preferences")
def update_studio_preferences(req: StudioPreferencesRequest):
    """Saves Studio Production Defaults & Scheduling preferences to SQLite."""
    init_db(clean_reset=False)
    now_iso = get_iso_now()
    updates: Dict[str, str] = {}
    if req.default_language is not None:
        updates["default_language"] = req.default_language.strip() or "Hinglish"
    if req.target_duration is not None:
        updates["target_duration"] = req.target_duration.strip() or "45-55s"
    if req.voice_pace is not None:
        updates["voice_pace"] = req.voice_pace.strip() or "Energetic +15%"
    if req.subtitle_style is not None:
        updates["subtitle_style"] = req.subtitle_style.strip() or "Bold Kinetic"
    if req.default_watermark is not None:
        updates["default_watermark"] = req.default_watermark.strip()
    if req.default_timezone is not None:
        updates["default_timezone"] = req.default_timezone.strip() or "IST +05:30"
    if req.autopilot_global_enabled is not None:
        updates["autopilot_global_enabled"] = "1" if req.autopilot_global_enabled else "0"
    if req.max_daily_renders is not None:
        if req.max_daily_renders < 1 or req.max_daily_renders > 100:
            raise HTTPException(status_code=400, detail="max_daily_renders must be between 1 and 100")
        updates["max_daily_renders"] = str(int(req.max_daily_renders))
    if req.auto_cleanup_temp is not None:
        updates["auto_cleanup_temp"] = "1" if req.auto_cleanup_temp else "0"

    with get_db() as conn:
        for pk, pv in STUDIO_PREF_DEFAULTS.items():
            conn.execute(
                "INSERT OR IGNORE INTO studio_settings (key, value, updated_at) VALUES (?, ?, ?)",
                (pk, pv, now_iso),
            )
        for k, v in updates.items():
            conn.execute(
                """
                INSERT INTO studio_settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (k, v, now_iso),
            )
        formatted = get_studio_preferences(conn)
    return {"success": True, "preferences": formatted, **formatted}
