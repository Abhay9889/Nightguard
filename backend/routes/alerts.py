"""
NightGuard AI — Alert REST & SSE routes.

Provides endpoints for listing, inspecting, updating, deleting, and
streaming real-time alerts.
"""

import asyncio
import json
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from backend.alerts.manager import get_alert_manager

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


# ------------------------------------------------------------------
# Request / response models
# ------------------------------------------------------------------

class StatusUpdate(BaseModel):
    """Body for the ``PUT …/status`` endpoint."""
    status: str


# ------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------

@router.get("")
async def list_alerts(
    limit: int = Query(50, ge=1, le=500),
    status: Optional[str] = Query(None),
    camera: Optional[str] = Query(None),
    date: Optional[str] = Query(None, description="YYYY-MM-DD"),
) -> dict:
    """Return a filtered, paginated list of alerts (most recent first)."""
    manager = get_alert_manager()
    alerts = manager.get_alerts(
        limit=limit, status=status, camera=camera, date=date
    )
    return {"alerts": alerts, "count": len(alerts)}


@router.get("/stats")
async def alert_stats() -> dict:
    """Return aggregated alert statistics."""
    manager = get_alert_manager()
    return manager.get_alert_stats()


@router.get("/stream")
async def alert_stream() -> StreamingResponse:
    """Server-Sent Events (SSE) stream for real-time alert notifications.

    The endpoint polls the alert manager every 2 seconds and pushes any
    alerts that appeared since the last check.
    """

    async def _event_generator():
        manager = get_alert_manager()
        last_seen_index: int = len(manager.alerts)

        while True:
            current_length = len(manager.alerts)
            if current_length > last_seen_index:
                new_alerts = manager.alerts[last_seen_index:current_length]
                for alert in new_alerts:
                    payload = json.dumps(alert, default=str)
                    yield f"data: {payload}\n\n"
                last_seen_index = current_length
            else:
                # Send a keep-alive comment to prevent proxy timeouts
                yield ": heartbeat\n\n"

            await asyncio.sleep(2)

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{alert_id}")
async def get_alert(alert_id: str) -> dict:
    """Retrieve a single alert by its ID."""
    manager = get_alert_manager()
    alert = manager.get_alert(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


@router.put("/{alert_id}/status")
async def update_alert_status(alert_id: str, body: StatusUpdate) -> dict:
    """Update an alert's status (``reviewed`` or ``dismissed``)."""
    manager = get_alert_manager()

    if body.status not in ("reviewed", "dismissed"):
        raise HTTPException(
            status_code=400,
            detail="Status must be 'reviewed' or 'dismissed'",
        )

    updated = manager.update_alert_status(alert_id, body.status)
    if updated is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return updated


@router.get("/{alert_id}/snapshot")
async def get_snapshot(alert_id: str) -> FileResponse:
    """Serve the annotated snapshot image for an alert."""
    manager = get_alert_manager()
    path = manager.get_snapshot_path(alert_id)
    if path is None:
        raise HTTPException(
            status_code=404, detail="Snapshot not found"
        )
    return FileResponse(path, media_type="image/jpeg")


@router.delete("/{alert_id}")
async def delete_alert(alert_id: str) -> dict:
    """Delete an alert and its associated snapshot."""
    manager = get_alert_manager()
    removed = manager.delete_alert(alert_id)
    if removed is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"message": "Alert deleted", "alert": removed}
