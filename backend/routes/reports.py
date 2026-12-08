"""
NightGuard AI — Detection Reporting & Activity Timeline routes.

Provides endpoints for detection summaries, paginated logs, hourly
statistics, an activity timeline, and processed-file serving.  Exposes
helper functions that other modules can call to record events.
"""

import os
import threading
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from backend.alerts.manager import get_alert_manager

router = APIRouter(prefix="/api/reports", tags=["reports"])

# ------------------------------------------------------------------
# Module-level event stores
# ------------------------------------------------------------------

_detection_log: list[dict] = []
_motion_log: list[dict] = []
_activity_timeline: list[dict] = []
_log_lock = threading.Lock()

# Cumulative counters for the summary endpoint
_summary_stats: dict = {
    "total_detections": 0,
    "humans": 0,
    "vehicles": 0,
    "animals": 0,
    "objects": 0,
    "motion_events": 0,
    "processing_time_ms": 0.0,
}


# ------------------------------------------------------------------
# Public helpers — called by detection / motion modules
# ------------------------------------------------------------------

def log_detection_event(
    detections: list[dict], source: str = "live"
) -> None:
    """Record a batch of detections and update counters.

    Call this from any module that produces detection results so that
    reports stay in sync.
    """
    timestamp = datetime.now().isoformat()

    with _log_lock:
        for det in detections:
            category = det.get("category", "unknown")
            class_name = det.get("class_name", "unknown")
            confidence = round(det.get("confidence", 0.0), 3)

            entry: dict = {
                "timestamp": timestamp,
                "source": source,
                "class_name": class_name,
                "category": category,
                "confidence": confidence,
            }

            # Copy optional bbox if present
            bbox = det.get("bbox") or det.get("box")
            if bbox:
                entry["bbox"] = list(bbox[:4])

            _detection_log.append(entry)

            # Update summary counters
            _summary_stats["total_detections"] += 1
            if category == "human":
                _summary_stats["humans"] += 1
            elif category == "vehicle":
                _summary_stats["vehicles"] += 1
            elif category == "animal":
                _summary_stats["animals"] += 1
            else:
                _summary_stats["objects"] += 1

        # Add a single timeline event for this detection batch
        human_count = sum(
            1 for d in detections if d.get("category") == "human"
        )
        summary_parts: list[str] = []
        if human_count:
            summary_parts.append(
                f"{human_count} human{'s' if human_count != 1 else ''}"
            )
        other_count = len(detections) - human_count
        if other_count:
            summary_parts.append(
                f"{other_count} other object{'s' if other_count != 1 else ''}"
            )

        _activity_timeline.append(
            {
                "type": "detection",
                "timestamp": timestamp,
                "summary": f"Detected {', '.join(summary_parts)}" if summary_parts else "Detection event",
                "details": {
                    "source": source,
                    "total": len(detections),
                    "human_count": human_count,
                },
            }
        )


def log_motion_event(motion_data: dict) -> None:
    """Record a motion-detection event."""
    timestamp = datetime.now().isoformat()

    with _log_lock:
        event: dict = {
            "timestamp": timestamp,
            **motion_data,
        }
        _motion_log.append(event)
        _summary_stats["motion_events"] += 1

        level = motion_data.get("level", "unknown")
        score = motion_data.get("score", motion_data.get("motion_score", 0))

        _activity_timeline.append(
            {
                "type": "motion",
                "timestamp": timestamp,
                "summary": f"Motion detected — level: {level}, score: {score}",
                "details": motion_data,
            }
        )


def add_processing_time(ms: float) -> None:
    """Accumulate processing time (milliseconds) into the summary."""
    with _log_lock:
        _summary_stats["processing_time_ms"] += ms


def get_activity_timeline(limit: int = 50) -> list[dict]:
    """Return the most recent *limit* timeline events, newest first.

    Merges detection, motion, and alert events.
    """
    manager = get_alert_manager()

    with _log_lock:
        timeline = list(_activity_timeline)

    # Fold alert events into the timeline
    for alert in manager.alerts:
        timeline.append(
            {
                "type": "alert",
                "timestamp": alert["timestamp"],
                "summary": (
                    f"Alert {alert['id']}: {alert['human_count']} human(s) "
                    f"detected — severity {alert['severity']}"
                ),
                "details": {
                    "alert_id": alert["id"],
                    "severity": alert["severity"],
                    "camera": alert["camera_source"],
                    "human_count": alert["human_count"],
                },
            }
        )

    timeline.sort(key=lambda e: e["timestamp"], reverse=True)
    return timeline[:limit]


# ------------------------------------------------------------------
# REST endpoints
# ------------------------------------------------------------------

@router.get("/summary")
async def report_summary() -> dict:
    """Overall detection / alert / motion summary."""
    manager = get_alert_manager()
    alert_stats = manager.get_alert_stats()

    with _log_lock:
        stats = dict(_summary_stats)

    stats["alerts"] = alert_stats["total_alerts"]
    return stats


@router.get("/detection-log")
async def detection_log(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=500),
    category: Optional[str] = Query(None),
    date: Optional[str] = Query(None, description="YYYY-MM-DD"),
) -> dict:
    """Paginated detection log with optional category and date filters."""
    with _log_lock:
        entries = list(_detection_log)

    if category is not None:
        entries = [e for e in entries if e.get("category") == category]
    if date is not None:
        entries = [e for e in entries if e["timestamp"].startswith(date)]

    # Most-recent first
    entries.sort(key=lambda e: e["timestamp"], reverse=True)

    total = len(entries)
    start = (page - 1) * limit
    end = start + limit
    page_entries = entries[start:end]

    return {
        "detections": page_entries,
        "total": total,
        "page": page,
        "limit": limit,
        "pages": max(1, (total + limit - 1) // limit),
    }


@router.get("/detection-stats")
async def detection_stats() -> dict:
    """Aggregated detection statistics by category and by hour."""
    with _log_lock:
        entries = list(_detection_log)

    # --- By category ---
    by_category: dict[str, int] = {}
    for e in entries:
        cat = e.get("category", "unknown")
        by_category[cat] = by_category.get(cat, 0) + 1

    # --- By hour ---
    by_hour: dict[str, int] = {}
    for e in entries:
        try:
            ts = datetime.fromisoformat(e["timestamp"])
            hour_key = ts.strftime("%Y-%m-%d %H:00")
        except (ValueError, TypeError):
            hour_key = "unknown"
        by_hour[hour_key] = by_hour.get(hour_key, 0) + 1

    # Sort hour keys chronologically
    sorted_hours = sorted(by_hour.items(), key=lambda kv: kv[0])

    return {
        "by_category": by_category,
        "by_hour": [{"hour": h, "count": c} for h, c in sorted_hours],
        "total": len(entries),
    }


@router.get("/timeline")
async def timeline(
    limit: int = Query(50, ge=1, le=200),
) -> dict:
    """Activity timeline of recent detection, alert, and motion events."""
    events = get_activity_timeline(limit=limit)
    return {"events": events, "count": len(events)}


@router.get("/processed")
async def list_processed() -> dict:
    """List all media files in ``data/processed``."""
    processed_dir = os.path.join("data", "processed")
    if not os.path.isdir(processed_dir):
        return {"files": [], "count": 0}

    files: list[dict] = []
    for name in os.listdir(processed_dir):
        filepath = os.path.join(processed_dir, name)
        if not os.path.isfile(filepath):
            continue
        stat = os.stat(filepath)
        files.append(
            {
                "name": name,
                "path": filepath,
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(
                    stat.st_mtime
                ).isoformat(),
                "extension": os.path.splitext(name)[1].lower(),
            }
        )

    files.sort(key=lambda f: f["modified"], reverse=True)
    return {"files": files, "count": len(files)}


@router.get("/processed/{filename}")
async def serve_processed(filename: str) -> FileResponse:
    """Serve a single processed media file."""
    filepath = os.path.join("data", "processed", filename)
    if not os.path.isfile(filepath):
        raise HTTPException(status_code=404, detail="File not found")

    # Infer media type from extension
    ext = os.path.splitext(filename)[1].lower()
    media_map: dict[str, str] = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".mp4": "video/mp4",
        ".avi": "video/x-msvideo",
        ".webm": "video/webm",
    }
    media_type = media_map.get(ext, "application/octet-stream")

    return FileResponse(filepath, media_type=media_type)
