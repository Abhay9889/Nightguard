"""
NightGuard AI — Application Configuration

Centralized settings management with singleton access, runtime updates,
and serialization support.
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Settings:
    """Application-wide configuration for NightGuard AI."""

    # Camera
    camera_source: int = 0

    # Detection
    detection_confidence: float = 0.45
    iou_threshold: float = 0.45

    # Display / Mode
    night_mode: str = "auto"  # "day", "night", "auto"
    motion_enabled: bool = True
    detection_enabled: bool = True
    show_boxes: bool = True

    # Storage paths
    alerts_dir: str = "data/alerts"
    processed_dir: str = "data/processed"
    uploads_dir: str = "data/uploads"

    # Multi-scale detection
    multi_scale: bool = True
    upscale_factor: float = 1.4

    # Night-vision enhancement (CLAHE + gamma)
    clahe_clip: float = 3.0
    clahe_grid: int = 8
    gamma: float = 1.5

    # Motion detection
    motion_threshold: int = 25
    motion_min_area: int = 500

    def to_dict(self) -> dict[str, Any]:
        """Serialize all settings to a plain dictionary."""
        return asdict(self)

    def update_settings(self, data: dict[str, Any]) -> dict[str, Any]:
        """Update settings from a dictionary of key-value pairs.

        Only known fields are accepted; unknown keys are silently ignored.
        Returns the full settings dict after the update.
        """
        valid_fields = {f.name for f in self.__dataclass_fields__.values()}
        for key, value in data.items():
            if key in valid_fields:
                # Coerce the incoming value to the declared type so that
                # JSON floats/ints coming over the wire match the field type.
                expected_type = type(getattr(self, key))
                try:
                    coerced = expected_type(value)
                except (TypeError, ValueError):
                    coerced = value
                setattr(self, key, coerced)
        return self.to_dict()


# ---------------------------------------------------------------------------
# Singleton access
# ---------------------------------------------------------------------------
_settings_instance: Settings | None = None
_settings_lock = threading.Lock()


def get_settings() -> Settings:
    """Return the global Settings singleton, creating it on first call."""
    global _settings_instance
    if _settings_instance is None:
        with _settings_lock:
            if _settings_instance is None:
                _settings_instance = Settings()
    return _settings_instance
