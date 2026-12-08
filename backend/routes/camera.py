"""
NightGuard AI — Camera & Live Surveillance Streaming Routes

Handles camera device discovery, initialization, state management, screenshots,
and the core MJPEG video streaming pipeline with real-time YOLOv8 detection,
night-vision enhancement, motion tracking, and automated human alert generation.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
import os
import threading
import time
from typing import Any, AsyncGenerator

import cv2
import numpy as np
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from backend.alerts.manager import get_alert_manager
from backend.config.settings import get_settings
from backend.detection.yolo_detector import get_detector
from backend.enhancement.night_vision import get_enhancer
from backend.motion.detector import get_motion_detector
from backend.routes.detection import record_detection
from backend.routes.reports import log_motion_event
from backend.services.camera import get_camera_manager
from backend.utils.image_utils import frame_to_jpeg, resize_frame

logger = logging.getLogger("nightguard.camera")

router = APIRouter(prefix="/api/camera", tags=["camera"])


# The stream and the dashboard run in separate requests.  Keep the most
# recent completed inference here so the dashboard can show meaningful live
# analysis without competing for the camera or the YOLO model.
_live_analysis_lock = threading.Lock()
_live_analysis: dict[str, Any] = {
    "timestamp": None,
    "detections": [],
    "human_count": 0,
    "object_count": 0,
    "total_count": 0,
    "state": "Waiting for the first analysis frame",
}


def _store_live_analysis(detections: list[dict[str, Any]]) -> None:
    human_count = sum(1 for item in detections if item.get("category") == "human")
    object_count = len(detections) - human_count
    if human_count:
        state = "Human detected"
    elif object_count:
        state = "Non-human objects detected"
    else:
        state = "Scene clear"
    with _live_analysis_lock:
        _live_analysis.update(
            {
                "timestamp": datetime.now().isoformat(),
                "detections": detections,
                "human_count": human_count,
                "object_count": object_count,
                "total_count": len(detections),
                "state": state,
            }
        )


def _detect_live_frame(
    detector: Any, frame: np.ndarray, confidence: float
) -> list[dict[str, Any]]:
    """Run a bounded-size single-pass inference for responsive live video."""
    original_height, original_width = frame.shape[:2]
    inference_frame = resize_frame(frame, max_width=640)
    detections = detector.detect(inference_frame, confidence=confidence)
    inference_width = inference_frame.shape[1]
    if inference_width == original_width:
        return detections

    scale = original_width / inference_width
    for detection in detections:
        x1, y1, x2, y2 = detection["bbox"]
        detection["bbox"] = [
            int(x1 * scale), int(y1 * scale),
            int(x2 * scale), int(y2 * scale),
        ]
    return detections


class CameraStartRequest(BaseModel):
    source: int = 0


@router.get("/list")
async def list_available_cameras(max_check: int = Query(4, ge=1, le=10)) -> dict[str, Any]:
    """Scan and list connected hardware camera devices."""
    cam_mgr = get_camera_manager()
    cameras = cam_mgr.list_cameras(max_check=max_check)
    return {"cameras": cameras, "count": len(cameras)}


@router.get("/info")
async def get_camera_info() -> dict[str, Any]:
    """Return operational metadata about the active camera."""
    cam_mgr = get_camera_manager()
    return cam_mgr.get_camera_info()


@router.get("/analysis")
async def get_live_analysis() -> dict[str, Any]:
    """Return the latest completed inference from the live video stream."""
    with _live_analysis_lock:
        analysis = dict(_live_analysis)
        analysis["detections"] = list(_live_analysis["detections"])
    analysis["camera"] = get_camera_manager().get_camera_info()
    return analysis


@router.post("/start")
async def start_camera(payload: CameraStartRequest) -> dict[str, Any]:
    """Open and initialize a camera feed."""
    cam_mgr = get_camera_manager()
    settings = get_settings()

    success = cam_mgr.open(source=payload.source)
    if success:
        settings.update_settings({"camera_source": payload.source})
        return {"status": "success", "message": f"Camera {payload.source} opened successfully", "source": payload.source}
    else:
        # Note: Even if physical webcam cannot open, stream fallback pattern is available
        return {
            "status": "warning",
            "message": f"Camera {payload.source} hardware could not be opened (may be in use or unavailable). Fallback surveillance feed active.",
            "source": payload.source,
        }


@router.post("/stop")
async def stop_camera() -> dict[str, Any]:
    """Close and release the active camera."""
    cam_mgr = get_camera_manager()
    cam_mgr.release()
    return {"status": "success", "message": "Camera stopped"}


@router.get("/screenshot")
async def capture_screenshot() -> dict[str, Any]:
    """Capture and store the current camera frame to disk."""
    cam_mgr = get_camera_manager()
    settings = get_settings()
    os.makedirs(settings.processed_dir, exist_ok=True)

    frame = cam_mgr.read_frame()
    if frame is None:
        # Fallback to test frame
        frame = _generate_standby_frame(timestamp_text="STANDBY CAPTURE")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"capture_{ts}.jpg"
    filepath = os.path.join(settings.processed_dir, filename)
    cv2.imwrite(filepath, frame)

    return {
        "status": "success",
        "filename": filename,
        "path": filepath,
        "download_url": f"/api/upload/processed/{filename}",
    }


def _generate_standby_frame(timestamp_text: str = "") -> np.ndarray:
    """Generate a realistic surveillance simulation frame when hardware webcam is absent or busy."""
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)

    # Dark surveillance room gradient
    for y in range(720):
        shade = int(14 + (y / 720.0) * 18)
        frame[y, :] = (shade + 6, shade + 4, shade)

    # Subtle surveillance grid lines
    grid_color = (28, 38, 55)
    for x in range(0, 1280, 80):
        cv2.line(frame, (x, 0), (x, 720), grid_color, 1)
    for y in range(0, 720, 80):
        cv2.line(frame, (0, y), (1280, y), grid_color, 1)

    # Crosshair in center
    cx, cy = 640, 360
    cv2.line(frame, (cx - 30, cy), (cx + 30, cy), (40, 180, 220), 1)
    cv2.line(frame, (cx, cy - 30), (cx, cy + 30), (40, 180, 220), 1)
    cv2.circle(frame, (cx, cy), 18, (40, 180, 220), 1)

    # Simulated motion/object target for demonstration when no physical camera is plugged in
    t = time.time()
    sim_x = int(cx + 260 * np.sin(t * 0.8))
    sim_y = int(cy + 100 * np.cos(t * 0.8))

    # Draw simulated patrol test target
    cv2.rectangle(frame, (sim_x - 35, sim_y - 70), (sim_x + 35, sim_y + 70), (35, 55, 75), cv2.FILLED)
    cv2.circle(frame, (sim_x, sim_y - 85), 20, (35, 55, 75), cv2.FILLED)

    # Surveillance HUD overlays
    now = datetime.now()
    hud_time = now.strftime("%Y-%m-%d  %H:%M:%S.") + f"{int(now.microsecond / 1000):03d}"
    cv2.putText(frame, "NIGHTGUARD AI — SIMULATED CAM FEED (HARDWARE OFFLINE)", (36, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 220, 255), 2, cv2.LINE_AA)
    cv2.putText(frame, f"REC [LIVE]  {hud_time}", (36, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 136), 1, cv2.LINE_AA)
    cv2.putText(frame, "OPTICAL SENSOR: 1080P IR SENSOR | FPS: 30.0", (36, 680), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (148, 163, 184), 1, cv2.LINE_AA)
    cv2.putText(frame, "SYSTEM STATUS: MONITORING ACTIVE", (920, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 136), 1, cv2.LINE_AA)

    return frame


@router.post("/test-automation")
async def test_automation() -> dict[str, Any]:
    """Test the daemon worker that sends a Gmail incident-activity alert."""
    from backend.services.automation import trigger_detection_automation
    snapshot_file = os.path.abspath("data/alerts/test_snapshot.jpg")
    sample_alert = {
        "id": "ALT-MANUAL-TEST",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "human_count": 1,
        "camera_source": "Camera 0 (Manual Test)",
        "severity": "HIGH",
        "snapshot_path": snapshot_file
    }
    started = trigger_detection_automation(sample_alert, snapshot_file)
    return {
        "status": "success" if started else "cooldown",
        "message": "Daemon thread launched: opening Gmail, pasting recorded activity, and sending the human-detection alert." if started else "Automation is currently on cooldown (15s window)."
    }


@router.get("/stream")
async def video_stream() -> StreamingResponse:
    """Core MJPEG live surveillance stream endpoint."""

    async def _frame_generator() -> AsyncGenerator[bytes, None]:
        cam_mgr = get_camera_manager()
        enhancer = get_enhancer()
        motion_detector = get_motion_detector()
        alert_mgr = get_alert_manager()
        detector = get_detector()

        # Try opening camera if not yet opened
        if not cam_mgr.is_opened():
            cam_mgr.open(get_settings().camera_source)

        frame_idx = 0
        cached_detections: list[dict[str, Any]] = []
        analysis_task: asyncio.Task[list[dict[str, Any]]] | None = None
        last_analysis_started = 0.0

        try:
            while True:
                settings = get_settings()
                raw_frame = cam_mgr.read_frame()

                # If no hardware frame, generate high-fidelity simulated surveillance HUD
                is_simulation = False
                if raw_frame is None:
                    raw_frame = _generate_standby_frame()
                    is_simulation = True

                work_frame = raw_frame.copy()

                # Step 1: Low-Light Image Enhancement (if requested / low-light)
                enhanced_frame, was_enhanced = enhancer.auto_enhance(
                    work_frame,
                    mode=settings.night_mode,
                    clip_limit=settings.clahe_clip,
                    grid_size=settings.clahe_grid,
                    gamma=settings.gamma,
                )
                output_frame = enhanced_frame

                # Step 2: Motion Detection (every frame)
                if settings.motion_enabled:
                    motion_res = motion_detector.detect_motion(
                        output_frame,
                        threshold=settings.motion_threshold,
                        min_area=settings.motion_min_area,
                    )
                    if motion_res["motion_detected"]:
                        log_motion_event(motion_res)
                        output_frame = motion_detector.draw_motion(output_frame, motion_res["regions"])

                # Step 3: YOLO analysis.  It runs off the event loop so the
                # MJPEG response remains live while a CPU-only inference is in
                # progress.  This is especially important on first model load.
                if settings.detection_enabled:
                    frame_idx += 1
                    if analysis_task is not None and analysis_task.done():
                        try:
                            cached_detections = analysis_task.result()
                            _store_live_analysis(cached_detections)
                            if cached_detections:
                                record_detection(cached_detections, source=f"Camera {settings.camera_source}")
                                human_count = sum(1 for d in cached_detections if d.get("category") == "human")
                                if human_count > 0:
                                    new_alert = alert_mgr.generate_alert(
                                        detections=cached_detections,
                                        frame=output_frame,
                                        camera_source=f"Camera {settings.camera_source}",
                                    )
                                    if new_alert:
                                        from backend.services.automation import trigger_detection_automation
                                        trigger_detection_automation(new_alert, new_alert.get("snapshot_path"))
                        except Exception as error:
                            logger.exception("Live analysis failed: %s", error)
                        analysis_task = None

                    # Analyse at most once a second.  The first frame is sent
                    # immediately, so viewers never wait for model warm-up.
                    if analysis_task is None and time.monotonic() - last_analysis_started >= 1.0:
                        analysis_task = asyncio.create_task(
                            asyncio.to_thread(
                                _detect_live_frame,
                                detector,
                                output_frame.copy(),
                                settings.detection_confidence,
                            )
                        )
                        last_analysis_started = time.monotonic()

                    detections = cached_detections

                    # Draw bounding boxes if enabled
                    if settings.show_boxes and detections:
                        output_frame = detector.draw_detections(output_frame, detections)

                # Add modern HUD watermark and status indicators
                hud_color = (0, 255, 136) if not is_simulation else (0, 220, 255)
                feed_label = f"CAM {settings.camera_source:02d} [LIVE]" if not is_simulation else "CAM [SIMULATION/ONLINE]"
                cv2.putText(output_frame, feed_label, (20, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.55, hud_color, 2, cv2.LINE_AA)

                # Night mode indicator
                if was_enhanced:
                    cv2.putText(output_frame, "NV: ENHANCED", (20, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 200, 255), 1, cv2.LINE_AA)

                # Encode to JPEG
                jpeg_bytes = frame_to_jpeg(output_frame, quality=80)
                if jpeg_bytes:
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + jpeg_bytes + b"\r\n"
                    )

                # Yield control to event loop (~25-30 FPS)
                await asyncio.sleep(0.033)

        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Streaming error: {e}")
        finally:
            if analysis_task is not None and not analysis_task.done():
                analysis_task.cancel()

    return StreamingResponse(
        _frame_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )
