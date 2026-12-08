"""
NightGuard AI — Camera Manager

Thread-safe camera capture via OpenCV with singleton access, graceful
disconnect handling, and utility helpers (screenshot, probe available indices).
"""

from __future__ import annotations

import os
import threading
from datetime import datetime
from typing import Optional

import cv2
import numpy as np


class CameraManager:
    """Manages a single OpenCV VideoCapture with thread-safe operations."""

    def __init__(self) -> None:
        self._cap: Optional[cv2.VideoCapture] = None
        self._source: int = 0
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def open(self, source: int = 0) -> bool:
        """Open the camera at the given index. Returns True on success."""
        with self._lock:
            # Release any existing capture first
            if self._cap is not None:
                try:
                    self._cap.release()
                except Exception:
                    pass

            self._source = source
            try:
                self._cap = cv2.VideoCapture(source)
                if self._cap.isOpened():
                    return True
                # Failed — clean up
                self._cap.release()
                self._cap = None
                return False
            except Exception:
                self._cap = None
                return False

    def release(self) -> None:
        """Release the camera resource."""
        with self._lock:
            if self._cap is not None:
                try:
                    self._cap.release()
                except Exception:
                    pass
                self._cap = None

    def is_opened(self) -> bool:
        """Check whether the camera is currently open."""
        with self._lock:
            if self._cap is None:
                return False
            try:
                return self._cap.isOpened()
            except Exception:
                return False

    # ------------------------------------------------------------------
    # Frame capture
    # ------------------------------------------------------------------

    def read_frame(self) -> Optional[np.ndarray]:
        """Read a single frame from the camera.

        Returns the BGR frame as a NumPy array, or ``None`` if the camera
        is unavailable or the read fails.
        """
        with self._lock:
            if self._cap is None:
                return None
            try:
                ret, frame = self._cap.read()
                if ret and frame is not None:
                    return frame
                return None
            except Exception:
                # Camera likely disconnected
                return None

    # ------------------------------------------------------------------
    # Info helpers
    # ------------------------------------------------------------------

    def get_camera_info(self) -> dict:
        """Return a dictionary describing the current camera state."""
        with self._lock:
            if self._cap is None or not self._cap.isOpened():
                return {
                    "source": self._source,
                    "is_opened": False,
                    "width": 0,
                    "height": 0,
                    "fps": 0,
                }
            try:
                return {
                    "source": self._source,
                    "is_opened": True,
                    "width": int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                    "height": int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                    "fps": round(self._cap.get(cv2.CAP_PROP_FPS), 2),
                }
            except Exception:
                return {
                    "source": self._source,
                    "is_opened": False,
                    "width": 0,
                    "height": 0,
                    "fps": 0,
                }

    @staticmethod
    def list_cameras(max_check: int = 5) -> list[dict]:
        """Probe camera indices 0..max_check-1 and return available ones."""
        available: list[dict] = []
        for idx in range(max_check):
            try:
                cap = cv2.VideoCapture(idx)
                if cap.isOpened():
                    info = {
                        "index": idx,
                        "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                        "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                        "fps": round(cap.get(cv2.CAP_PROP_FPS), 2),
                    }
                    available.append(info)
                    cap.release()
            except Exception:
                continue
        return available

    # ------------------------------------------------------------------
    # Screenshot
    # ------------------------------------------------------------------

    def capture_screenshot(self, save_dir: str) -> Optional[str]:
        """Capture the current frame and save it as a timestamped PNG.

        Returns the file path on success, or ``None`` if the camera is
        unavailable.
        """
        frame = self.read_frame()
        if frame is None:
            return None

        os.makedirs(save_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"screenshot_{timestamp}.png"
        filepath = os.path.join(save_dir, filename)

        try:
            cv2.imwrite(filepath, frame)
            return filepath
        except Exception:
            return None


# ---------------------------------------------------------------------------
# Singleton access
# ---------------------------------------------------------------------------
_camera_manager_instance: Optional[CameraManager] = None
_camera_lock = threading.Lock()


def get_camera_manager() -> CameraManager:
    """Return the global CameraManager singleton."""
    global _camera_manager_instance
    if _camera_manager_instance is None:
        with _camera_lock:
            if _camera_manager_instance is None:
                _camera_manager_instance = CameraManager()
    return _camera_manager_instance
