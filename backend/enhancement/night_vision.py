"""
NightGuard AI — Night Vision Image Enhancement Pipeline

Implements a multi-stage enhancement pipeline for low-light surveillance:
1. Color space conversion (BGR -> LAB)
2. CLAHE (Contrast Limited Adaptive Histogram Equalization) on L channel
3. Re-composition & Gamma Correction
4. Fast spatial denoising
5. Automatic Day / Night scene luminance classification
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger("nightguard.enhancement")


class NightVisionEnhancer:
    """Enhances low-light video frames for surveillance and object detection."""

    _instance: Optional[NightVisionEnhancer] = None
    _lock = threading.Lock()

    def __init__(self) -> None:
        self._cached_clahe_params: Tuple[float, int] = (-1.0, -1)
        self._clahe: Optional[cv2.CLAHE] = None

    def _get_clahe(self, clip_limit: float = 3.0, grid_size: int = 8) -> cv2.CLAHE:
        """Cache CLAHE object to avoid repeated allocation in live loops."""
        params = (clip_limit, grid_size)
        if self._clahe is None or self._cached_clahe_params != params:
            self._clahe = cv2.createCLAHE(
                clipLimit=clip_limit,
                tileGridSize=(grid_size, grid_size),
            )
            self._cached_clahe_params = params
        return self._clahe

    def is_low_light(self, frame: np.ndarray, threshold: float = 80.0) -> bool:
        """Determine if a frame is low-light by analyzing mean luminance."""
        if frame is None or frame.size == 0:
            return False
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mean_brightness = float(np.mean(gray))
        return mean_brightness < threshold

    def get_brightness(self, frame: np.ndarray) -> float:
        """Return average brightness of a frame (0-255)."""
        if frame is None or frame.size == 0:
            return 0.0
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return float(round(float(np.mean(gray)), 2))

    def enhance(
        self,
        frame: np.ndarray,
        clip_limit: float = 3.0,
        grid_size: int = 8,
        gamma: float = 1.5,
        apply_denoise: bool = True,
    ) -> np.ndarray:
        """Execute the full 4-stage low-light enhancement pipeline."""
        if frame is None or frame.size == 0:
            return frame

        # Stage 1 & 2: LAB conversion + CLAHE on Luminance (L) channel
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l_channel, a_channel, b_channel = cv2.split(lab)

        clahe = self._get_clahe(clip_limit=clip_limit, grid_size=grid_size)
        enhanced_l = clahe.apply(l_channel)

        merged_lab = cv2.merge((enhanced_l, a_channel, b_channel))
        clahe_frame = cv2.cvtColor(merged_lab, cv2.COLOR_LAB2BGR)

        # Stage 3: Gamma correction for shadow lift
        if abs(gamma - 1.0) > 0.01:
            # Build lookup table for speed
            inv_gamma = 1.0 / max(gamma, 0.1)
            lut = np.array([((i / 255.0) ** inv_gamma) * 255 for i in np.arange(0, 256)]).astype("uint8")
            enhanced = cv2.LUT(clahe_frame, lut)
        else:
            enhanced = clahe_frame

        # Stage 4: Noise Reduction
        # For real-time performance on CPU video streams, bilateralFilter or fastNlMeans
        if apply_denoise:
            # Bilateral filter preserves sharp edges (essential for YOLO detection) while smoothing noise
            enhanced = cv2.bilateralFilter(enhanced, d=5, sigmaColor=35, sigmaSpace=35)

        return enhanced

    def auto_enhance(
        self,
        frame: np.ndarray,
        mode: str = "auto",
        clip_limit: float = 3.0,
        grid_size: int = 8,
        gamma: float = 1.5,
    ) -> Tuple[np.ndarray, bool]:
        """Apply enhancement conditionally based on operational mode:

        - 'day': bypass enhancement
        - 'night': force enhancement
        - 'auto': enhance if luminance falls below low-light threshold
        Returns (output_frame, was_enhanced_boolean).
        """
        if frame is None or frame.size == 0:
            return frame, False

        mode = (mode or "auto").lower()

        if mode == "day":
            return frame, False

        if mode == "night":
            enhanced = self.enhance(
                frame,
                clip_limit=clip_limit,
                grid_size=grid_size,
                gamma=gamma,
                apply_denoise=True,
            )
            return enhanced, True

        # mode == "auto"
        if self.is_low_light(frame, threshold=85.0):
            enhanced = self.enhance(
                frame,
                clip_limit=clip_limit,
                grid_size=grid_size,
                gamma=gamma,
                apply_denoise=True,
            )
            return enhanced, True

        return frame, False

    def get_enhancement_comparison(
        self,
        frame: np.ndarray,
        clip_limit: float = 3.0,
        grid_size: int = 8,
        gamma: float = 1.5,
    ) -> dict[str, Any]:
        """Return original, enhanced, and brightness comparison metrics."""
        orig_brightness = self.get_brightness(frame)
        enhanced = self.enhance(
            frame,
            clip_limit=clip_limit,
            grid_size=grid_size,
            gamma=gamma,
            apply_denoise=True,
        )
        enh_brightness = self.get_brightness(enhanced)

        return {
            "original_frame": frame,
            "enhanced_frame": enhanced,
            "is_low_light": orig_brightness < 85.0,
            "metrics": {
                "original_brightness": orig_brightness,
                "enhanced_brightness": enh_brightness,
                "brightness_gain_pct": round(
                    ((enh_brightness - orig_brightness) / max(orig_brightness, 1e-3)) * 100, 1
                ),
            },
        }


# Singleton getter
_enhancer_instance: Optional[NightVisionEnhancer] = None
_enhancer_lock = threading.Lock()


def get_enhancer() -> NightVisionEnhancer:
    """Return the global NightVisionEnhancer singleton."""
    global _enhancer_instance
    if _enhancer_instance is None:
        with _enhancer_lock:
            if _enhancer_instance is None:
                _enhancer_instance = NightVisionEnhancer()
    return _enhancer_instance
