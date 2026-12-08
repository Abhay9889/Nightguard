"""
NightGuard AI — Shared Image Utilities

Frame encoding, resizing, persistence, and timestamp helpers used across
detection, enhancement, and streaming pipelines.
"""

from __future__ import annotations

import base64
import os
from datetime import datetime

import cv2
import numpy as np


def frame_to_jpeg(frame: np.ndarray, quality: int = 85) -> bytes:
    """Encode a BGR frame to JPEG bytes.

    Parameters
    ----------
    frame : np.ndarray
        BGR image array.
    quality : int
        JPEG quality (0-100).

    Returns
    -------
    bytes
        JPEG-encoded image bytes.
    """
    encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
    success, buffer = cv2.imencode(".jpg", frame, encode_params)
    if not success:
        raise ValueError("Failed to encode frame to JPEG")
    return buffer.tobytes()


def frame_to_base64(frame: np.ndarray) -> str:
    """Encode a BGR frame to a base64 data URI (JPEG).

    Returns
    -------
    str
        A ``data:image/jpeg;base64,…`` string.
    """
    jpeg_bytes = frame_to_jpeg(frame)
    b64 = base64.b64encode(jpeg_bytes).decode("utf-8")
    return f"data:image/jpeg;base64,{b64}"


def save_frame(
    frame: np.ndarray,
    directory: str,
    prefix: str = "frame",
) -> str:
    """Save a frame as a timestamped PNG and return the file path.

    Parameters
    ----------
    frame : np.ndarray
        BGR image to save.
    directory : str
        Target directory (created if missing).
    prefix : str
        Filename prefix.

    Returns
    -------
    str
        Absolute path to the saved image.
    """
    os.makedirs(directory, exist_ok=True)
    ts = get_file_timestamp()
    filename = f"{prefix}_{ts}.png"
    filepath = os.path.join(directory, filename)
    cv2.imwrite(filepath, frame)
    return filepath


def resize_frame(frame: np.ndarray, max_width: int = 1280) -> np.ndarray:
    """Resize a frame so its width does not exceed *max_width*.

    The aspect ratio is preserved.  If the frame is already smaller,
    it is returned unchanged.
    """
    h, w = frame.shape[:2]
    if w <= max_width:
        return frame
    scale = max_width / w
    new_w = max_width
    new_h = int(h * scale)
    return cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)


def get_timestamp() -> str:
    """Return the current time as an ISO-8601 formatted string."""
    return datetime.now().isoformat()


def get_file_timestamp() -> str:
    """Return a filename-safe timestamp string (no colons or dots)."""
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")
