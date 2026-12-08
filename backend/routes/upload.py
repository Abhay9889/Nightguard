"""
NightGuard AI — Media Upload & Forensic Analysis Routes
"""

from __future__ import annotations

import os
import shutil
import uuid
from datetime import datetime
from typing import Any

import cv2
import numpy as np
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from backend.alerts.manager import get_alert_manager
from backend.config.settings import get_settings
from backend.detection.yolo_detector import get_detector
from backend.enhancement.night_vision import get_enhancer
from backend.routes.detection import record_detection
from backend.services.automation import trigger_detection_automation
from backend.utils.file_utils import get_file_size_str

router = APIRouter(prefix="/api/upload", tags=["upload"])


@router.post("/image")
async def upload_and_analyze_image(file: UploadFile = File(...)) -> dict[str, Any]:
    """Upload an image file, run low-light enhancement + multi-scale YOLO detection,

    and store results in data/processed.
    """
    settings = get_settings()
    os.makedirs(settings.uploads_dir, exist_ok=True)
    os.makedirs(settings.processed_dir, exist_ok=True)

    # Validate content type or filename
    filename = file.filename or f"upload_{uuid.uuid4().hex[:8]}.jpg"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".bmp", ".webp"]:
        raise HTTPException(status_code=400, detail="Unsupported image format")

    unique_id = uuid.uuid4().hex[:8]
    raw_path = os.path.join(settings.uploads_dir, f"raw_{unique_id}_{filename}")

    # Save uploaded file
    try:
        with open(raw_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save upload: {e}")

    # Read image via OpenCV
    frame = cv2.imread(raw_path)
    if frame is None:
        raise HTTPException(status_code=400, detail="Invalid image file or cannot decode")

    # Step 1: Low-light analysis and enhancement
    enhancer = get_enhancer()
    is_low_light = enhancer.is_low_light(frame)
    orig_brightness = enhancer.get_brightness(frame)

    if settings.night_mode == "night" or (settings.night_mode == "auto" and is_low_light):
        processed_frame = enhancer.enhance(
            frame,
            clip_limit=settings.clahe_clip,
            grid_size=settings.clahe_grid,
            gamma=settings.gamma,
        )
        was_enhanced = True
    else:
        processed_frame = frame.copy()
        was_enhanced = False

    enh_brightness = enhancer.get_brightness(processed_frame)

    # Step 2: YOLO Detection
    detector = get_detector()
    if settings.multi_scale:
        detections = detector.detect_multi_scale(
            processed_frame,
            confidence=settings.detection_confidence,
            upscale_factor=settings.upscale_factor,
            iou_threshold=settings.iou_threshold,
        )
    else:
        detections = detector.detect(processed_frame, confidence=settings.detection_confidence)

    # Step 3: Draw detections
    annotated = detector.draw_detections(processed_frame, detections)

    # Step 4: Save processed image to data/processed
    processed_filename = f"processed_{unique_id}_{filename}"
    processed_path = os.path.join(settings.processed_dir, processed_filename)
    cv2.imwrite(processed_path, annotated)

    # Record in detection log
    record_detection(detections, source=f"upload:{filename}")

    human_count = sum(1 for d in detections if d.get("category") == "human")
    object_count = len(detections) - human_count
    automation_started = False

    # Uploaded images use the same human-detection incident workflow as the
    # live camera: archive an annotated snapshot and launch the Gmail worker.
    if human_count:
        alert_manager = get_alert_manager()
        alert = alert_manager.generate_alert(
            detections=detections,
            frame=processed_frame,
            camera_source=f"Uploaded image: {filename}",
        )
        if alert is None:
            # An alert may be suppressed only because a camera alert occurred
            # moments ago. An uploaded image still receives its own email event.
            alert = {
                "id": f"UPL-{unique_id.upper()}",
                "timestamp": datetime.now().isoformat(),
                "human_count": human_count,
                "camera_source": f"Uploaded image: {filename}",
                "severity": "high" if human_count >= 3 else "medium",
                "detections": detections,
                "snapshot_path": processed_path,
            }
        automation_started = trigger_detection_automation(
            alert, alert.get("snapshot_path", processed_path)
        )

    # State assessment
    if human_count > 0:
        detection_state = "State 1: Human Detected"
        state_summary = f"Identified {human_count} human(s) and {object_count} other object(s)."
    elif object_count > 0:
        detection_state = "State 2: Non-Human Objects Only"
        state_summary = f"Identified {object_count} non-human object(s). No humans detected."
    else:
        detection_state = "State 3: Empty Scene"
        state_summary = "No people or objects detected in this frame."

    return {
        "status": "success",
        "detection_state": detection_state,
        "summary": state_summary,
        "filename": filename,
        "processed_file": processed_filename,
        "download_url": f"/api/upload/processed/{processed_filename}",
        "detections": detections,
        "human_count": human_count,
        "object_count": object_count,
        "total_count": len(detections),
        "automation_started": automation_started,
        "enhancement": {
            "applied": was_enhanced,
            "original_brightness": orig_brightness,
            "enhanced_brightness": enh_brightness,
            "is_low_light": is_low_light,
        },
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/processed")
async def list_processed_files() -> dict[str, Any]:
    """List all analyzed and stored processed images in data/processed."""
    settings = get_settings()
    os.makedirs(settings.processed_dir, exist_ok=True)

    files_list = []
    for fname in os.listdir(settings.processed_dir):
        fpath = os.path.join(settings.processed_dir, fname)
        if os.path.isfile(fpath):
            stat = os.stat(fpath)
            files_list.append(
                {
                    "name": fname,
                    "size": get_file_size_str(stat.st_size),
                    "size_bytes": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "download_url": f"/api/upload/processed/{fname}",
                }
            )

    files_list.sort(key=lambda x: x["modified"], reverse=True)
    return {"files": files_list, "count": len(files_list)}


@router.get("/processed/{filename}")
async def serve_processed_file(filename: str):
    """Download or view an analyzed media file from data/processed."""
    settings = get_settings()
    fpath = os.path.join(settings.processed_dir, filename)
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(fpath)
