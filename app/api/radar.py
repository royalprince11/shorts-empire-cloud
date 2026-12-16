from fastapi import APIRouter, Query
from app.core.viral_youtube_radar import CONTENT_MODES, ViralYouTubeRadar, load_channels

router = APIRouter(prefix="/api/radar", tags=["Viral YouTube Radar"])


@router.get("/modes")
def get_content_modes():
    rows = load_channels("all")
    counts = {m: sum(1 for r in rows if r.get("mode") == m) for m in CONTENT_MODES}
    return {
        "modes": [
            {
                "id": k,
                "label": v["label"],
                "hook_style": v["hook_style"],
                "channels_count": counts.get(k, 0),
            }
            for k, v in CONTENT_MODES.items()
        ],
        "total_channels": len(rows),
    }


@router.get("/youtube")
def scan_viral_youtube(
    mode: str = Query("all", description="all | facttechz | ai_hacks | news"),
    max_channels: int = Query(24, ge=3, le=105),
    max_age_days: int = Query(14, ge=1, le=60),
    top_n: int = Query(20, ge=1, le=50),
):
    return ViralYouTubeRadar.scan(
        mode=mode,
        max_channels=max_channels,
        max_age_days=max_age_days,
        top_n=top_n,
    )
