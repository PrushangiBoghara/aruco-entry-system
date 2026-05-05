"""
Detector heartbeat — single-file mailbox the detector writes to and the
Flask `/api/health/detector` route reads. File-based (not a DB collection)
so the Flask side has no extra writes per frame and the heartbeat survives
even if MongoDB is unavailable.
"""
import json
import os
from datetime import datetime
from typing import Any

API_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HEARTBEAT_DIR = os.path.join(API_ROOT, "runtime")
HEARTBEAT_PATH = os.path.join(HEARTBEAT_DIR, "detector.json")

# How long after the last heartbeat we consider the detector offline.
DETECTOR_STALE_SECONDS = 10


def write_heartbeat(payload: dict[str, Any]) -> None:
    """Atomically write a heartbeat snapshot. Never raises."""
    try:
        os.makedirs(HEARTBEAT_DIR, exist_ok=True)
        payload = dict(payload)
        payload["timestamp"] = datetime.now().isoformat()
        # Write to a temp file then rename — readers never see a partial write.
        tmp = HEARTBEAT_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(payload, f)
        os.replace(tmp, HEARTBEAT_PATH)
    except OSError:
        pass


def read_heartbeat() -> dict | None:
    """Read the most recent heartbeat. Returns None if not present / unreadable."""
    if not os.path.exists(HEARTBEAT_PATH):
        return None
    try:
        with open(HEARTBEAT_PATH, "r") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def detector_status() -> dict:
    """Return current detector status with age and online/offline classification."""
    hb = read_heartbeat()
    if hb is None:
        return {
            "status": "offline",
            "reason": "never_started",
            "last_seen": None,
            "seconds_ago": None,
            "camera_status": None,
            "items_checked_out": None,
        }

    try:
        last_seen = datetime.fromisoformat(hb["timestamp"])
        age = (datetime.now() - last_seen).total_seconds()
    except (KeyError, ValueError):
        return {
            "status": "unknown",
            "reason": "heartbeat_unreadable",
            "last_seen": hb.get("timestamp"),
            "seconds_ago": None,
            "camera_status": None,
            "items_checked_out": None,
        }

    is_online = age < DETECTOR_STALE_SECONDS
    return {
        "status": "online" if is_online else "offline",
        "reason": None if is_online else "heartbeat_stale",
        "last_seen": hb["timestamp"],
        "seconds_ago": round(age, 1),
        "camera_status": hb.get("camera_status"),
        "items_checked_out": hb.get("items_checked_out"),
    }
