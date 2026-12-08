"""
NightGuard AI — Advanced Surveillance and Threat Assessment Application
Core FastAPI Application Entry Point
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config.settings import get_settings
from backend.routes.alerts import router as alerts_router
from backend.routes.camera import router as camera_router
from backend.routes.detection import router as detection_router
from backend.routes.enhancement import router as enhancement_router
from backend.routes.motion import router as motion_router
from backend.routes.reports import router as reports_router
from backend.routes.settings import router as settings_router
from backend.routes.upload import router as upload_router
from backend.services.camera import get_camera_manager
from backend.utils.file_utils import ensure_directories


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan context manager for startup and shutdown routines."""
    # Startup: Ensure necessary persistent data folders exist
    ensure_directories()
    settings = get_settings()
    os.makedirs(settings.alerts_dir, exist_ok=True)
    os.makedirs(settings.processed_dir, exist_ok=True)
    os.makedirs(settings.uploads_dir, exist_ok=True)

    print("================================================================")
    print("  NightGuard AI — Advanced Surveillance & Threat Assessment   ")
    print("  Real-time AI Video Analytics & Threat Assessment Online       ")
    print("================================================================")

    yield

    # Shutdown: Release hardware camera gracefully
    print("NightGuard AI shutting down. Releasing camera resources...")
    cam_mgr = get_camera_manager()
    cam_mgr.release()


app = FastAPI(
    title="NightGuard AI",
    description="Enterprise-grade AI surveillance, human & object detection, and threat assessment platform.",
    version="2.0.0",
    lifespan=lifespan,
)

# Enable CORS for local and networked access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(camera_router)
app.include_router(detection_router)
app.include_router(enhancement_router)
app.include_router(motion_router)
app.include_router(alerts_router)
app.include_router(reports_router)
app.include_router(upload_router)
app.include_router(settings_router)

# Mount Static Assets
static_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/health")
async def health_check():
    """System health check endpoint."""
    return {"status": "ok", "app": "NightGuard Surveillance"}


@app.get("/")
async def root():
    """Serve the single-page application dashboard."""
    index_file = os.path.join(static_dir, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "NightGuard AI API online. Static frontend not yet compiled."}


# Optional PyAutoGUI Local Operation Helper (per requirements)
@app.post("/api/system/desktop-alert")
async def trigger_desktop_notification():
    """Optional authorized local desktop alert ring/notification using PyAutoGUI."""
    try:
        import pyautogui

        # Flash or alert safely
        pyautogui.alert(
            text="NightGuard AI: Security incident or human detected in restricted area.",
            title="NightGuard Security Alert",
            button="Acknowledge",
        )
        return {"status": "success", "message": "Desktop alert acknowledged"}
    except Exception as e:
        return {"status": "skipped", "message": f"PyAutoGUI desktop alert omitted or unsupported: {e}"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
