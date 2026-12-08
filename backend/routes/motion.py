"""
NightGuard AI — Motion Detection Routes
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from backend.config.settings import get_settings
from backend.motion.detector import get_motion_detector

router = APIRouter(prefix="/api/motion", tags=["motion"])


@router.get("/status")
async def motion_status() -> dict[str, Any]:
    """Return status and current motion activity flag."""
    detector = get_motion_detector()
    settings = get_settings()
    return {
        "enabled": settings.motion_enabled,
        "motion_active": detector.motion_active,
        "threshold": settings.motion_threshold,
        "min_area": settings.motion_min_area,
        "total_recorded_events": len(detector.motion_events),
    }


@router.get("/history")
async def motion_history(limit: int = 50) -> dict[str, Any]:
    """Retrieve historical motion events."""
    detector = get_motion_detector()
    events = detector.get_motion_history(limit=limit)
    return {"events": events, "count": len(events)}


@router.post("/reset")
async def reset_motion() -> dict[str, Any]:
    """Reset background subtraction model and flush motion events."""
    detector = get_motion_detector()
    detector.reset()
    return {"status": "success", "message": "Motion detector model and history reset"}
