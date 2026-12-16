"""
FastAPI Application Entry Point.
Serves the Clean Modern Command Center Web Dashboard and REST API.
Launches the Autonomous AI Supervisor in an asynchronous background worker.
Guarantees NO FAKE OR DEMO DATA on startup.
"""
import sys
import os
import asyncio

# Windows Python 3.14+ asyncio ProactorEventLoop fix for ConnectionResetError [WinError 10054]
if sys.platform == "win32":
    try:
        import socket
        import asyncio.proactor_events

        def _safe_call_connection_lost(self, exc):
            try:
                if getattr(self, "_protocol", None) is not None:
                    self._protocol.connection_lost(exc)
            finally:
                if hasattr(self, "_sock") and self._sock is not None:
                    if hasattr(self._sock, "shutdown") and getattr(self._sock, "fileno", lambda: -1)() != -1:
                        try:
                            self._sock.shutdown(socket.SHUT_RDWR)
                        except (OSError, ConnectionResetError):
                            pass
                    try:
                        self._sock.close()
                    except Exception:
                        pass
                    self._sock = None
                server = getattr(self, "_server", None)
                if server is not None:
                    try:
                        server._detach(self)
                    except Exception:
                        pass
                    self._server = None
                self._called_connection_lost = True

        asyncio.proactor_events._ProactorBasePipeTransport._call_connection_lost = _safe_call_connection_lost
    except Exception:
        pass

from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import APIRouter, FastAPI, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import (
    BASE_DIR, DATA_DIR, LIBRARY_DIR, STAGING_DIR, READY_DIR,
    SUPERVISOR_INTERVAL_SEC
)
from app.database import init_db
from app.api import channels, pipeline, supervisor, storage, analytics, kaggle, brain, calendar, queue, schedule, settings, diagnostics, publish
from app.core.job_queue import RenderQueueManager
from app.core.scheduler import SchedulerService
from supervisor_agent import SupervisorAgent

supervisor_agent_instance = None
supervisor_background_task = None
hourly_trends_background_task = None
scheduler_background_task = None


async def run_supervisor_loop():
    """Background async worker running the supervisor orchestrator loop."""
    global supervisor_agent_instance
    supervisor_agent_instance = SupervisorAgent()
    print("[+] Background Supervisor Agent loop started.")
    while True:
        try:
            supervisor_agent_instance.run_cycle()
        except Exception as e:
            print(f"[-] Background Supervisor error: {e}")
        await asyncio.sleep(SUPERVISOR_INTERVAL_SEC)


async def run_hourly_trends_loop():
    """Always-on Hourly Trends Engine: warms on startup & refreshes live RSS/Google Trends every 60 minutes."""
    from app.core.trend_radar import TrendRadar
    await asyncio.sleep(1.5)
    while True:
        try:
            await asyncio.to_thread(TrendRadar.get_hourly_trends, "all", False)
        except Exception as e:
            print(f"[-] Hourly Trends background refresh notice: {e}")
        await asyncio.sleep(3600)


async def run_scheduler_loop():
    """IST Scheduler & 24x7 Channel Auto-Pilot background worker checking every 30s."""
    from app.core.autopilot_scheduler import ChannelAutopilotEngine
    await asyncio.sleep(2.5)
    while True:
        try:
            await asyncio.to_thread(SchedulerService.tick)
            await asyncio.to_thread(ChannelAutopilotEngine.run_autopilot_cycle)
        except Exception as e:
            print(f"[-] Scheduler loop notice: {e}")
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize clean database & start persistent sequential render queue worker
    init_db(clean_reset=False)
    RenderQueueManager.start_worker()

    global supervisor_background_task, hourly_trends_background_task, scheduler_background_task
    supervisor_background_task = asyncio.create_task(run_supervisor_loop())
    hourly_trends_background_task = asyncio.create_task(run_hourly_trends_loop())
    scheduler_background_task = asyncio.create_task(run_scheduler_loop())
    yield
    # Shutdown
    RenderQueueManager.stop_worker()
    for bg in (supervisor_background_task, hourly_trends_background_task, scheduler_background_task):
        if bg:
            bg.cancel()
            try:
                await bg
            except asyncio.CancelledError:
                pass
    print("[*] Background Supervisor Agent, Render Queue & IST Scheduler stopped gracefully.")


app = FastAPI(
    title="Shorts & Reels Empire",
    description="Autonomous Multi-Channel Short-Form Video Production Engine",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Static Assets
static_path = BASE_DIR / "app" / "static"
app.mount("/static", StaticFiles(directory=str(static_path)), name="static")

# Include API Routers
app.include_router(channels.router)
app.include_router(pipeline.router)
app.include_router(supervisor.router)
app.include_router(storage.router)
app.include_router(analytics.router)
app.include_router(kaggle.router)
app.include_router(brain.router)
app.include_router(calendar.router)
app.include_router(queue.router)
app.include_router(schedule.router)
app.include_router(settings.router)
app.include_router(diagnostics.router)
app.include_router(publish.router)

# STEP3_VIRAL_YOUTUBE_RADAR
from app.api.radar import router as radar_router
app.include_router(radar_router)


@app.get("/api/trends/hourly")
def api_hourly_trends(
    category: str = Query("all"),
    subcategory: str = Query("all"),
    refresh: bool = Query(False),
):
    from app.core.trend_radar import TrendRadar
    return TrendRadar.get_hourly_trends(category=category, force_refresh=refresh, subcategory=subcategory)


@app.post("/api/trends/refresh")
def api_refresh_hourly_trends(
    category: str = Query("all"),
    subcategory: str = Query("all"),
):
    from app.core.trend_radar import TrendRadar
    return TrendRadar.refresh_hourly_trends(category=category, subcategory=subcategory)


@app.get("/api/trends/suggest")
def api_suggest_topics_for_channel(
    channel_id: str = Query("channel_01"),
    limit: int = Query(5, ge=1, le=10),
):
    from app.core.trend_radar import TrendRadar
    return TrendRadar.suggest_topics_for_channel(channel_id=channel_id, limit=limit)

@app.get("/api/system/integrations")
def get_system_integrations_endpoint():
    """Returns audited sibling repo integrations and execution boundary mapping."""
    from app.core.repo_integrations import RepoIntegrations
    return RepoIntegrations.audit_environment()

@app.get("/")
def serve_dashboard():
    """Serves the Command Center Single Page Application."""
    html_file = BASE_DIR / "app" / "templates" / "index.html"
    return FileResponse(html_file, media_type="text/html")


@app.get("/api/effects")
def api_list_effects(pack: str = "", category: str = ""):
    from app.core.effects_selector import load_effects_registry, list_all_effects
    reg = load_effects_registry()
    items = list_all_effects(pack=pack or None, category=category or None)
    return {
        "total_effects": reg.get("total_effects", len(items)),
        "skilledcut_count": reg.get("skilledcut_count", 0),
        "global_trending_count": reg.get("global_trending_count", 0),
        "filtered_count": len(items),
        "effects": items,
    }


@app.get("/api/visual-library")
def api_visual_library(niche: str = ""):
    from app.core.visual_library import load_visual_library, list_visual_library
    reg = load_visual_library()
    items = list_visual_library(niche=niche or None)
    return {"total_visuals": reg.get("total_visuals", len(items)), "niches": reg.get("niches", []), "filtered_count": len(items), "visuals": items}
