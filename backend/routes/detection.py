"""
NightGuard AI — AI Detection Routes
"""

from __future__ import annotations

import base64
import threading
from datetime import datetime
from typing import Any

import cv2
import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.config.settings import get_settings
from backend.detection.yolo_detector import get_detector
from backend.routes.reports import log_detection_event

router = APIRouter(prefix="/api/detection", tags=["detection"])

# In-memory recent detections buffer
_recent_detections: list[dict[str, Any]] = []
_recent_lock = threading.Lock()


def record_detection(detections: list[dict[str, Any]], source: str = "live") -> None:
    """Store recent detection results in the active buffer."""
    if not detections:
        return
    now_iso = datetime.now().isoformat()
    record = {
        "timestamp": now_iso,
        "source": source,
        "detections": detections,
        "human_count": sum(1 for d in detections if d.get("category") == "human"),
        "object_count": sum(1 for d in detections if d.get("category") != "human"),
    }
    with _recent_lock:
        _recent_detections.append(record)
        if len(_recent_detections) > 100:
            _recent_detections.pop(0)

    # Also forward to reports
    log_detection_event(detections, source=source)


class AnalyzeRequest(BaseModel):
    image_base64: str
    confidence: float | None = None
    multi_scale: bool | None = None


@router.get("/status")
async def detection_status() -> dict[str, Any]:
    """Return detector status, loaded classes, and configuration."""
    detector = get_detector()
    settings = get_settings()
    return {
        "model_loaded": detector.model is not None,
        "model_name": detector.model_name,
        "classes_count": len(detector.names),
        "multi_scale_enabled": settings.multi_scale,
        "default_confidence": settings.detection_confidence,
    }


@router.post("/analyze")
async def analyze_image(payload: AnalyzeRequest) -> dict[str, Any]:
    """Run YOLOv8 object detection on a provided base64 encoded image."""
    try:
        header_split = payload.image_base64.split(",")
        raw_b64 = header_split[-1]
        img_bytes = base64.b64decode(raw_b64)
        nparr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("Could not decode image from base64")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image format: {e}")

    settings = get_settings()
    detector = get_detector()
    conf = payload.confidence if payload.confidence is not None else settings.detection_confidence
    multi_scale = payload.multi_scale if payload.multi_scale is not None else settings.multi_scale

    if multi_scale:
        detections = detector.detect_multi_scale(
            frame,
            confidence=conf,
            upscale_factor=settings.upscale_factor,
            iou_threshold=settings.iou_threshold,
        )
    else:
        detections = detector.detect(frame, confidence=conf)

    # Generate annotated frame
    annotated = detector.draw_detections(frame, detections)
    _, buffer = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    annotated_b64 = base64.b64encode(buffer).decode("utf-8")

    # Record in history
    record_detection(detections, source="manual_analysis")

    human_count = sum(1 for d in detections if d.get("category") == "human")
    object_count = len(detections) - human_count

    return {
        "status": "success",
        "detections": detections,
        "human_count": human_count,
        "object_count": object_count,
        "total_count": len(detections),
        "annotated_image": f"data:image/jpeg;base64,{annotated_b64}",
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/results")
async def get_recent_results(limit: int = 50) -> dict[str, Any]:
    """Return recent detection logs."""
    with _recent_lock:
        results = list(reversed(_recent_detections[-limit:]))
    return {"results": results, "count": len(results)}


@router.get("/stats")
async def get_detection_stats() -> dict[str, Any]:
    """Calculate aggregated detection counts from recent detections."""
    with _recent_lock:
        all_recs = list(_recent_detections)

    total_detections = 0
    humans = 0
    vehicles = 0
    animals = 0
    objects = 0

    for rec in all_recs:
        for d in rec.get("detections", []):
            total_detections += 1
            cat = d.get("category")
            if cat == "human":
                humans += 1
            elif cat == "vehicle":
                vehicles += 1
            elif cat == "animal":
                animals += 1
            else:
                objects += 1

    return {
        "total_detections": total_detections,
        "humans": humans,
        "vehicles": vehicles,
        "animals": animals,
        "objects": objects,
        "events_count": len(all_recs),
    }
