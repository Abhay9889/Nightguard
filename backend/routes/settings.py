"""
NightGuard AI — System Settings & Status Routes
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from backend.config.settings import get_settings
from backend.services.camera import get_camera_manager

router = APIRouter(prefix="/api/settings", tags=["settings"])


class SettingsUpdateModel(BaseModel):
    camera_source: int | None = None
    detection_confidence: float | None = None
    iou_threshold: float | None = None
    night_mode: str | None = None
    motion_enabled: bool | None = None
    detection_enabled: bool | None = None
    show_boxes: bool | None = None
    alerts_dir: str | None = None
    processed_dir: str | None = None
    uploads_dir: str | None = None
    multi_scale: bool | None = None
    upscale_factor: float | None = None
    clahe_clip: float | None = None
    clahe_grid: int | None = None
    gamma: float | None = None
    motion_threshold: int | None = None
    motion_min_area: int | None = None


@router.get("")
async def get_all_settings() -> dict[str, Any]:
    """Retrieve all current application configuration values."""
    settings = get_settings()
    return settings.to_dict()


@router.put("")
async def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    """Update application configuration."""
    settings = get_settings()
    updated = settings.update_settings(payload)
    return {"status": "success", "settings": updated}


@router.get("/status")
async def get_system_status() -> dict[str, Any]:
    """System health & runtime inspection."""
    settings = get_settings()
    cam_mgr = get_camera_manager()

    # Check detector status lazily
    model_loaded = False
    try:
        from backend.detection.yolo_detector import get_detector

        det = get_detector()
        model_loaded = det.model is not None
    except Exception:
        model_loaded = False

    return {
        "status": "online",
        "camera_opened": cam_mgr.is_opened(),
        "camera_source": settings.camera_source,
        "detection_model_loaded": model_loaded,
        "multi_scale_enabled": settings.multi_scale,
        "night_mode": settings.night_mode,
        "motion_detection_enabled": settings.motion_enabled,
        "detection_enabled": settings.detection_enabled,
    }
