"""
Detector heartbeat — single-file mailbox the detector writes to and the
Flask `/api/health/detector` route reads. File-based (not a DB collection)
so the Flask side has no extra writes per frame and the heartbeat survives
even if MongoDB is unavailable.
"""
import json
import os
import signal
import subprocess
import sys
from datetime import datetime
from typing import Any

API_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HEARTBEAT_DIR = os.path.join(API_ROOT, "runtime")
HEARTBEAT_PATH = os.path.join(HEARTBEAT_DIR, "detector.json")

DETECTOR_STALE_SECONDS = 10


def write_heartbeat(payload: dict[str, Any]) -> None:
    """Atomically write a heartbeat snapshot. Never raises."""
    try:
        os.makedirs(HEARTBEAT_DIR, exist_ok=True)
        payload = dict(payload)
        payload["timestamp"] = datetime.now().isoformat()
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
            "pid": None,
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
            "pid": hb.get("pid"),
        }

    is_online = age < DETECTOR_STALE_SECONDS
    return {
        "status": "online" if is_online else "offline",
        "reason": None if is_online else "heartbeat_stale",
        "last_seen": hb["timestamp"],
        "seconds_ago": round(age, 1),
        "camera_status": hb.get("camera_status"),
        "items_checked_out": hb.get("items_checked_out"),
        "pid": hb.get("pid"),
    }


def _clear_heartbeat() -> None:
    """Remove the heartbeat file so the dashboard immediately sees 'offline'."""
    try:
        os.remove(HEARTBEAT_PATH)
    except OSError:
        pass


def stop_detector() -> tuple[bool, str]:
    """
    Terminate the running detector process.
    Reads its PID from the heartbeat file and kills it.
    """
    hb = read_heartbeat()
    if not hb:
        return False, "No heartbeat found — detector may not be running."

    pid = hb.get("pid")
    if not pid:
        return False, "PID not in heartbeat — start the detector once manually first."

    try:
        pid = int(pid)
        if sys.platform == "win32":
            result = subprocess.run(
                ["taskkill", "/F", "/PID", str(pid)],
                capture_output=True,
                timeout=5,
            )
            if result.returncode == 0:
                _clear_heartbeat()
                return True, f"Detector (PID {pid}) stopped."
            return False, f"taskkill failed: {result.stderr.decode().strip()}"
        else:
            os.kill(pid, signal.SIGTERM)
            _clear_heartbeat()
            return True, f"Detector (PID {pid}) sent SIGTERM."
    except ProcessLookupError:
        _clear_heartbeat()
        return False, f"Process {pid} not found — detector may have already stopped."
    except Exception as e:
        return False, str(e)


def start_detector() -> tuple[bool, str]:
    """
    Spawn the detector process.
    On Windows: opens a new titled console window so the OpenCV feed is visible.
    On Linux/macOS: spawns in a detached background process.
    """
    python = sys.executable
    script = os.path.join(API_ROOT, "scripts", "run_detector.py")

    if not os.path.exists(script):
        return False, f"Detector script not found: {script}"

    try:
        if sys.platform == "win32":
            # CREATE_NEW_CONSOLE opens a new visible console window without
            # going through cmd.exe — avoids the '&' path separator issue.
            subprocess.Popen(
                [python, script],
                creationflags=subprocess.CREATE_NEW_CONSOLE,
                cwd=API_ROOT,
            )
        else:
            subprocess.Popen(
                [python, script],
                start_new_session=True,
                cwd=API_ROOT,
            )
        return True, "Detector started."
    except Exception as e:
        return False, str(e)
