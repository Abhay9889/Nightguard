"""Send Gmail alerts from human-detection incidents.

When a human is detected, a new tab opens in Chrome with a pre-filled Gmail
compose window (to / subject / body) and the message is sent with Ctrl+Enter.
"""

from __future__ import annotations

import logging
import os
import threading
import time
import webbrowser
from datetime import datetime
from typing import Any, Optional
from urllib.parse import quote

import pyautogui

logger = logging.getLogger("nightguard.automation")

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.15

TARGET_EMAIL = "xx@gmail.com"
EMAIL_SUBJECT = "Human Detected"
COOLDOWN_SECONDS = 15
GMAIL_LOAD_WAIT = 6.0     # seconds to wait for Gmail compose to render
AUTO_SEND = True          # False = only open the compose tab, send manually
GMAIL_ACCOUNT_INDEX = 0   # /u/0 = first logged-in Google account in Chrome

# Optional: force Chrome. Leave the unused paths; the first one that exists is used.
CHROME_PATHS = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
)

_last_automation_time = 0.0
_automation_lock = threading.Lock()


def _get_browser():
    """Return a Chrome controller if found, otherwise the system default browser."""
    for path in CHROME_PATHS:
        if os.path.exists(path):
            webbrowser.register("chrome-nightguard", None, webbrowser.BackgroundBrowser(path))
            return webbrowser.get("chrome-nightguard")
    return webbrowser  # default browser


def _recorded_activity(alert: dict[str, Any], snapshot_path: Optional[str]) -> str:
    """Build the text that will go into the Gmail message body."""
    alert_id = alert.get("id", f"ALT-{int(time.time())}")
    timestamp = alert.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    human_count = alert.get("human_count", 1)
    camera = alert.get("camera_source", "Camera 0")
    severity = str(alert.get("severity", "HIGH")).upper()
    detections = alert.get("detections", [])

    lines = [
        "NIGHTGUARD RECORDED ACTIVITY",
        "=" * 32,
        "STATUS: Human detected in camera perimeter",
        f"Alert ID: {alert_id}",
        f"Timestamp: {timestamp}",
        f"Humans detected: {human_count}",
        f"Camera source: {camera}",
        f"Severity: {severity}",
    ]
    if detections:
        lines.append("Detections:")
        lines.extend(
            f"- {item.get('class_name', 'unknown')} ({item.get('confidence', 0):.0%})"
            for item in detections[:5]  # keep the URL short
        )
    if snapshot_path:
        lines.append(f"Snapshot saved locally: {os.path.abspath(snapshot_path)}")
    lines.extend(("", "This alert was generated automatically after human detection."))
    return "\n".join(lines)


def _build_compose_url(body: str) -> str:
    return (
        f"https://mail.google.com/mail/u/{GMAIL_ACCOUNT_INDEX}/"
        f"?view=cm&fs=1&tf=1"
        f"&to={quote(TARGET_EMAIL)}"
        f"&su={quote(EMAIL_SUBJECT)}"
        f"&body={quote(body)}"
    )


def _gmail_worker(alert: dict[str, Any], snapshot_path: Optional[str]) -> None:
    """Daemon worker: opens a new Chrome tab with Gmail compose and sends it."""
    try:
        alert_id = alert.get("id", f"ALT-{int(time.time())}")
        activity = _recorded_activity(alert, snapshot_path)

        os.makedirs("data/alerts", exist_ok=True)
        with open("data/alerts/email_records.log", "a", encoding="utf-8") as log_file:
            log_file.write(f"[{datetime.now().isoformat()}] GMAIL SEND REQUEST -> {TARGET_EMAIL}\n")
            log_file.write(activity + "\n" + "=" * 60 + "\n")

        url = _build_compose_url(activity)
        logger.info("Opening new Chrome tab for Gmail compose...")
        _get_browser().open_new_tab(url)

        if AUTO_SEND:
            logger.info("Waiting for Gmail compose to render...")
            time.sleep(GMAIL_LOAD_WAIT)
            pyautogui.hotkey("ctrl", "enter")  # Gmail "Send" shortcut
            with open("data/alerts/email_records.log", "a", encoding="utf-8") as log_file:
                log_file.write(f"[{datetime.now().isoformat()}] GMAIL SEND SHORTCUT ISSUED -> {alert_id}\n")
            logger.info("Gmail incident alert sent to %s for %s", TARGET_EMAIL, alert_id)
        else:
            logger.info("Compose tab opened for %s (AUTO_SEND disabled).", TARGET_EMAIL)
    except Exception:
        logger.exception("Unable to send Gmail incident alert")


def trigger_detection_automation(alert: dict[str, Any], snapshot_path: Optional[str] = None) -> bool:
    """Start the detached Gmail worker after a human detection."""
    global _last_automation_time

    with _automation_lock:
        now = time.time()
        if now - _last_automation_time < COOLDOWN_SECONDS:
            logger.info("Automation skipped: cooldown window active.")
            return False
        _last_automation_time = now

    thread = threading.Thread(
        target=_gmail_worker,
        args=(alert, snapshot_path),
        daemon=True,
        name="NightGuard-Gmail-Alert",
    )
    thread.start()
    return True