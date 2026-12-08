"""
NightGuard AI — Motion Detection System

Utilizes OpenCV MOG2 background subtraction for real-time motion detection,
bounding-region tracking, motion activity metrics, and historical logging.
"""

from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Any, Optional

import cv2
import numpy as np

logger = logging.getLogger("nightguard.motion")


class MotionDetector:
    """Detects movement in video frames using MOG2 background subtraction."""

    _instance: Optional[MotionDetector] = None
    _lock = threading.Lock()

    def __init__(self, history: int = 500, var_threshold: int = 25) -> None:
        self.history = history
        self.var_threshold = var_threshold
        self._bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=history,
            varThreshold=var_threshold,
            detectShadows=True,
        )
        self.motion_events: list[dict[str, Any]] = []
        self.motion_active: bool = False
        self._event_lock = threading.Lock()
        self._last_event_time: float = 0.0

    def detect_motion(
        self,
        frame: np.ndarray,
        threshold: int = 25,
        min_area: int = 500,
    ) -> dict[str, Any]:
        """Process a frame and extract motion regions, area, and activity status."""
        if frame is None or frame.size == 0:
            return {
                "motion_detected": False,
                "regions": [],
                "motion_area": 0,
                "timestamp": datetime.now().isoformat(),
            }

        # Downscale for motion mask calculation efficiency
        h, w = frame.shape[:2]
        scale = 1.0
        if w > 640:
            scale = 640.0 / w
            scaled = cv2.resize(frame, (640, int(h * scale)))
        else:
            scaled = frame

        # Apply background subtraction
        fg_mask = self._bg_subtractor.apply(scaled)

        # Remove shadows (value 127 in MOG2) and noise via thresholding & morphological ops
        _, thresh = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)
        thresh = cv2.dilate(thresh, kernel, iterations=2)

        # Find contours
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        regions: list[dict[str, int]] = []
        total_motion_area = 0

        # Adjust minimum area based on scale factor
        adjusted_min_area = int(min_area * (scale**2))

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area >= adjusted_min_area:
                x, y, w_box, h_box = cv2.boundingRect(cnt)
                # Scale coordinates back up to original frame dimensions
                inv_scale = 1.0 / scale
                rx = int(x * inv_scale)
                ry = int(y * inv_scale)
                rw = int(w_box * inv_scale)
                rh = int(h_box * inv_scale)

                regions.append({"x": rx, "y": ry, "w": rw, "h": rh, "area": int(area * inv_scale * inv_scale)})
                total_motion_area += int(area * inv_scale * inv_scale)

        is_motion = len(regions) > 0
        self.motion_active = is_motion
        timestamp_str = datetime.now().isoformat()

        if is_motion:
            event = {
                "timestamp": timestamp_str,
                "region_count": len(regions),
                "regions": regions,
                "total_motion_area": total_motion_area,
            }
            with self._event_lock:
                self.motion_events.append(event)
                # Keep last 100 events
                if len(self.motion_events) > 100:
                    self.motion_events = self.motion_events[-100:]

        return {
            "motion_detected": is_motion,
            "regions": regions,
            "motion_area": total_motion_area,
            "timestamp": timestamp_str,
        }

    def draw_motion(
        self,
        frame: np.ndarray,
        regions: list[dict[str, int]],
    ) -> np.ndarray:
        """Render cyan highlights and indicators around detected motion areas."""
        if frame is None or frame.size == 0 or not regions:
            return frame

        annotated = frame.copy()
        # Cyan in BGR: (255, 255, 0)
        COLOR_MOTION = (255, 255, 0)

        for reg in regions:
            x, y, w, h = reg["x"], reg["y"], reg["w"], reg["h"]
            cv2.rectangle(annotated, (x, y), (x + w, y + h), COLOR_MOTION, 2)

            # Modern label
            label = "MOTION"
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.4
            thickness = 1
            (lw, lh), base = cv2.getTextSize(label, font, font_scale, thickness)

            badge_y = max(y - 4, lh + 4)
            cv2.rectangle(
                annotated,
                (x, badge_y - lh - 4),
                (x + lw + 6, badge_y + base),
                (15, 23, 42),
                cv2.FILLED,
            )
            cv2.rectangle(
                annotated,
                (x, badge_y - lh - 4),
                (x + lw + 6, badge_y + base),
                COLOR_MOTION,
                1,
            )
            cv2.putText(
                annotated,
                label,
                (x + 3, badge_y - 2),
                font,
                font_scale,
                COLOR_MOTION,
                thickness,
                cv2.LINE_AA,
            )

        return annotated

    def get_motion_history(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return the most recent motion events in reverse chronological order."""
        with self._event_lock:
            return list(reversed(self.motion_events[-limit:]))

    def reset(self) -> None:
        """Reset the background subtractor model and clear motion history."""
        with self._lock:
            self._bg_subtractor = cv2.createBackgroundSubtractorMOG2(
                history=self.history,
                varThreshold=self.var_threshold,
                detectShadows=True,
            )
        with self._event_lock:
            self.motion_events.clear()
            self.motion_active = False


# Singleton getter
_motion_instance: Optional[MotionDetector] = None
_motion_lock = threading.Lock()


def get_motion_detector() -> MotionDetector:
    """Return the global MotionDetector singleton."""
    global _motion_instance
    if _motion_instance is None:
        with _motion_lock:
            if _motion_instance is None:
                _motion_instance = MotionDetector()
    return _motion_instance
