"""
NightGuard AI — Night Vision Enhancement Routes
"""

from __future__ import annotations

import base64
from typing import Any

import cv2
import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.config.settings import get_settings
from backend.enhancement.night_vision import get_enhancer

router = APIRouter(prefix="/api/enhancement", tags=["enhancement"])


class EnhanceRequest(BaseModel):
    image_base64: str
    clip_limit: float | None = None
    grid_size: int | None = None
    gamma: float | None = None


def decode_image_base64(data_uri: str) -> np.ndarray:
    try:
        raw = data_uri.split(",")[-1]
        img_bytes = base64.b64decode(raw)
        nparr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("Failed to decode image")
        return frame
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image format: {e}")


def encode_image_base64(frame: np.ndarray, quality: int = 85) -> str:
    _, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    return base64.b64encode(buf).decode("utf-8")


@router.get("/status")
async def enhancement_status() -> dict[str, Any]:
    """Return status of enhancement configuration."""
    settings = get_settings()
    return {
        "night_mode": settings.night_mode,
        "clahe_clip": settings.clahe_clip,
        "clahe_grid": settings.clahe_grid,
        "gamma": settings.gamma,
    }


@router.post("/enhance")
async def enhance_image(payload: EnhanceRequest) -> dict[str, Any]:
    """Run low-light enhancement pipeline on base64 image."""
    frame = decode_image_base64(payload.image_base64)
    settings = get_settings()
    enhancer = get_enhancer()

    clip = payload.clip_limit if payload.clip_limit is not None else settings.clahe_clip
    grid = payload.grid_size if payload.grid_size is not None else settings.clahe_grid
    gamma = payload.gamma if payload.gamma is not None else settings.gamma

    enhanced = enhancer.enhance(frame, clip_limit=clip, grid_size=grid, gamma=gamma, apply_denoise=True)
    orig_b = enhancer.get_brightness(frame)
    enh_b = enhancer.get_brightness(enhanced)

    enhanced_b64 = encode_image_base64(enhanced)

    return {
        "status": "success",
        "enhanced_image": f"data:image/jpeg;base64,{enhanced_b64}",
        "original_brightness": orig_b,
        "enhanced_brightness": enh_b,
        "is_low_light": orig_b < 85.0,
    }


@router.post("/compare")
async def compare_image(payload: EnhanceRequest) -> dict[str, Any]:
    """Return both original and enhanced images with comparative metrics."""
    frame = decode_image_base64(payload.image_base64)
    settings = get_settings()
    enhancer = get_enhancer()

    clip = payload.clip_limit if payload.clip_limit is not None else settings.clahe_clip
    grid = payload.grid_size if payload.grid_size is not None else settings.clahe_grid
    gamma = payload.gamma if payload.gamma is not None else settings.gamma

    comparison = enhancer.get_enhancement_comparison(frame, clip_limit=clip, grid_size=grid, gamma=gamma)

    orig_b64 = encode_image_base64(comparison["original_frame"])
    enh_b64 = encode_image_base64(comparison["enhanced_frame"])

    return {
        "status": "success",
        "original_image": f"data:image/jpeg;base64,{orig_b64}",
        "enhanced_image": f"data:image/jpeg;base64,{enh_b64}",
        "is_low_light": comparison["is_low_light"],
        "metrics": comparison["metrics"],
    }
