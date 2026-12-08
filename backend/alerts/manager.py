"""
NightGuard AI — Alert Management System.

Manages human-detection alerts with cooldown-based deduplication, snapshot
saving (annotated JPEG), filtering, statistics, and singleton access.
"""

import os
import time
import json
import threading
from datetime import datetime, timedelta
from typing import Optional

import cv2
import numpy as np


class AlertManager:
    """Manages human detection alerts with deduplication and snapshot saving."""

    def __init__(self, alerts_dir: str = "data/alerts") -> None:
        self.alerts_dir: str = alerts_dir
        self.alerts: list[dict] = []
        self.alert_counter: int = 0
        self._lock: threading.Lock = threading.Lock()
        self._last_alert_time: float = 0
        self._cooldown_seconds: int = 10  # prevent duplicate alerts for same continuous detection
        os.makedirs(alerts_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Alert generation
    # ------------------------------------------------------------------

    def generate_alert(
        self,
        detections: list[dict],
        frame: np.ndarray,
        camera_source: str = "Camera 0",
    ) -> Optional[dict]:
        """Create an alert **only** when humans are detected.

        Returns the alert dict on success, or ``None`` when the detection
        list contains no humans or the cooldown period has not elapsed.
        """
        # Count human detections only
        human_detections = [
            d for d in detections if d.get("category") == "human"
        ]
        human_count = len(human_detections)

        if human_count == 0:
            return None

        with self._lock:
            # Cooldown check — prevent spam for continuous detections
            now = time.time()
            if now - self._last_alert_time < self._cooldown_seconds:
                return None

            self.alert_counter += 1
            alert_id = f"ALT-{self.alert_counter:05d}"
            timestamp = datetime.now()
            timestamp_iso = timestamp.isoformat()

            # Build a simplified summary of every detection in this frame
            detections_summary: list[dict] = [
                {
                    "class_name": d.get("class_name", "unknown"),
                    "confidence": round(d.get("confidence", 0.0), 3),
                    "category": d.get("category", "unknown"),
                }
                for d in detections
            ]

            # Determine severity based on human count
            if human_count >= 3:
                severity = "high"
            elif human_count >= 1:
                severity = "medium"
            else:
                severity = "low"

            # Save annotated snapshot
            snapshot_path = self._save_snapshot(
                alert_id, timestamp, detections, frame
            )

            alert: dict = {
                "id": alert_id,
                "timestamp": timestamp_iso,
                "camera_source": camera_source,
                "human_count": human_count,
                "total_detections": len(detections),
                "detections": detections_summary,
                "snapshot_path": snapshot_path,
                "status": "new",
                "severity": severity,
            }

            self.alerts.append(alert)
            self._last_alert_time = now

        return alert

    # ------------------------------------------------------------------
    # Snapshot helper
    # ------------------------------------------------------------------

    def _save_snapshot(
        self,
        alert_id: str,
        timestamp: datetime,
        detections: list[dict],
        frame: np.ndarray,
    ) -> str:
        """Draw bounding boxes on *frame* and write to disk as JPEG."""
        annotated = frame.copy()

        for det in detections:
            bbox = det.get("bbox") or det.get("box")
            if not bbox:
                continue

            # Expect [x1, y1, x2, y2]
            x1, y1, x2, y2 = (int(v) for v in bbox[:4])

            # Colour: red for humans, green otherwise
            is_human = det.get("category") == "human"
            colour = (0, 0, 255) if is_human else (0, 255, 0)

            cv2.rectangle(annotated, (x1, y1), (x2, y2), colour, 2)

            label_parts: list[str] = []
            if det.get("class_name"):
                label_parts.append(det["class_name"])
            if det.get("confidence") is not None:
                label_parts.append(f"{det['confidence']:.0%}")
            label = " ".join(label_parts)

            if label:
                # Background rectangle for text readability
                (tw, th), baseline = cv2.getTextSize(
                    label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
                )
                cv2.rectangle(
                    annotated,
                    (x1, y1 - th - baseline - 4),
                    (x1 + tw + 4, y1),
                    colour,
                    cv2.FILLED,
                )
                cv2.putText(
                    annotated,
                    label,
                    (x1 + 2, y1 - baseline - 2),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1,
                    cv2.LINE_AA,
                )

        ts_str = timestamp.strftime("%Y%m%d_%H%M%S")
        filename = f"alert_{alert_id}_{ts_str}.jpg"
        filepath = os.path.join(self.alerts_dir, filename)
        cv2.imwrite(filepath, annotated, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return filepath

    # ------------------------------------------------------------------
    # Query helpers
    # ------------------------------------------------------------------

    def get_alerts(
        self,
        limit: int = 50,
        status: Optional[str] = None,
        camera: Optional[str] = None,
        date: Optional[str] = None,
    ) -> list[dict]:
        """Return alerts filtered by *status*, *camera*, and *date*.

        *date* is expected as a ``YYYY-MM-DD`` string.  Results are
        returned most-recent-first, capped at *limit*.
        """
        with self._lock:
            filtered = list(self.alerts)

        if status is not None:
            filtered = [a for a in filtered if a["status"] == status]
        if camera is not None:
            filtered = [a for a in filtered if a["camera_source"] == camera]
        if date is not None:
            filtered = [
                a for a in filtered if a["timestamp"].startswith(date)
            ]

        # Most-recent first
        filtered.sort(key=lambda a: a["timestamp"], reverse=True)
        return filtered[:limit]

    def get_alert(self, alert_id: str) -> Optional[dict]:
        """Return a single alert by its ID, or ``None``."""
        with self._lock:
            for alert in self.alerts:
                if alert["id"] == alert_id:
                    return alert
        return None

    def update_alert_status(
        self, alert_id: str, status: str
    ) -> Optional[dict]:
        """Set an alert's status to *reviewed* or *dismissed*.

        Returns the updated alert dict, or ``None`` if not found or
        *status* is invalid.
        """
        if status not in ("reviewed", "dismissed"):
            return None

        with self._lock:
            for alert in self.alerts:
                if alert["id"] == alert_id:
                    alert["status"] = status
                    return alert
        return None

    def delete_alert(self, alert_id: str) -> Optional[dict]:
        """Remove an alert (and its snapshot) by ID.

        Returns the deleted alert dict, or ``None`` if not found.
        """
        with self._lock:
            for idx, alert in enumerate(self.alerts):
                if alert["id"] == alert_id:
                    removed = self.alerts.pop(idx)
                    # Best-effort snapshot cleanup
                    snapshot = removed.get("snapshot_path")
                    if snapshot and os.path.isfile(snapshot):
                        try:
                            os.remove(snapshot)
                        except OSError:
                            pass
                    return removed
        return None

    # ------------------------------------------------------------------
    # Statistics
    # ------------------------------------------------------------------

    def get_alert_stats(self) -> dict:
        """Aggregate statistics across all recorded alerts."""
        with self._lock:
            alerts_copy = list(self.alerts)

        now = datetime.now()
        today_str = now.strftime("%Y-%m-%d")
        hour_ago = now - timedelta(hours=1)

        total = len(alerts_copy)
        new_count = sum(1 for a in alerts_copy if a["status"] == "new")
        reviewed_count = sum(
            1 for a in alerts_copy if a["status"] == "reviewed"
        )
        dismissed_count = sum(
            1 for a in alerts_copy if a["status"] == "dismissed"
        )
        high_severity = sum(
            1 for a in alerts_copy if a["severity"] == "high"
        )
        medium_severity = sum(
            1 for a in alerts_copy if a["severity"] == "medium"
        )
        alerts_today = sum(
            1 for a in alerts_copy if a["timestamp"].startswith(today_str)
        )

        alerts_this_hour = 0
        for a in alerts_copy:
            try:
                ts = datetime.fromisoformat(a["timestamp"])
                if ts >= hour_ago:
                    alerts_this_hour += 1
            except (ValueError, TypeError):
                pass

        return {
            "total_alerts": total,
            "new_count": new_count,
            "reviewed_count": reviewed_count,
            "dismissed_count": dismissed_count,
            "high_severity": high_severity,
            "medium_severity": medium_severity,
            "alerts_today": alerts_today,
            "alerts_this_hour": alerts_this_hour,
        }

    # ------------------------------------------------------------------
    # Snapshot path lookup
    # ------------------------------------------------------------------

    def get_snapshot_path(self, alert_id: str) -> Optional[str]:
        """Return the full filesystem path to an alert's snapshot JPEG."""
        alert = self.get_alert(alert_id)
        if alert is None:
            return None
        path = alert.get("snapshot_path")
        if path and os.path.isfile(path):
            return path
        return None


# ----------------------------------------------------------------------
# Singleton accessor
# ----------------------------------------------------------------------

_alert_manager_instance: Optional[AlertManager] = None
_instance_lock = threading.Lock()


def get_alert_manager() -> AlertManager:
    """Return (and lazily create) the singleton :class:`AlertManager`."""
    global _alert_manager_instance
    if _alert_manager_instance is None:
        with _instance_lock:
            if _alert_manager_instance is None:
                _alert_manager_instance = AlertManager()
    return _alert_manager_instance
