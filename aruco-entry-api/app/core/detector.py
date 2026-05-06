import os
import time

import cv2
import cv2.aruco as aruco
import numpy as np
from shapely.geometry import Point

from . import sound
from . import heartbeat as hb
from .config import load_cameras
from .tracker import (
    AssetTracker,
    PresenceTracker,
    PRESENCE_CONFIRMING,
    PRESENCE_PRESENT,
    build_polygon,
    ACTION_REMOVED,
    ACTION_RETURNED,
)
from ..db import assets as assets_db
from ..db import logs as logs_db


MODE_ROI = "roi"
MODE_TOGGLE = "toggle"


# --------------------------------------------------------------------
# Drawing helpers
# --------------------------------------------------------------------

def _draw_roi(frame, roi_points: list[list[float]]) -> None:
    h, w, _ = frame.shape
    pts = np.array(
        [[int(p[0] * w), int(p[1] * h)] for p in roi_points],
        dtype=np.int32,
    ).reshape((-1, 1, 2))
    cv2.polylines(frame, [pts], True, (0, 255, 0), 2)


def _draw_label(frame, cx: int, cy: int, text: str, color=(255, 255, 255)) -> None:
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
    cv2.rectangle(frame, (cx, cy - th - 10), (cx + tw + 6, cy), (0, 0, 0), -1)
    cv2.putText(
        frame, text, (cx + 3, cy - 5),
        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2,
    )


def _draw_progress_bar(frame, cx: int, cy: int, current: int, total: int) -> None:
    """Yellow bar above the marker showing 'confirming N/M' progress."""
    bar_w = 80
    bar_h = 6
    x1 = cx - bar_w // 2
    y1 = cy - 30
    cv2.rectangle(frame, (x1, y1), (x1 + bar_w, y1 + bar_h), (60, 60, 60), -1)
    fill = int(bar_w * min(current, total) / max(total, 1))
    cv2.rectangle(frame, (x1, y1), (x1 + fill, y1 + bar_h), (0, 220, 220), -1)


def _draw_banner(frame, text: str, color: tuple[int, int, int]) -> None:
    h, w, _ = frame.shape
    cv2.rectangle(frame, (0, 0), (w, 80), (0, 0, 0), -1)
    cv2.putText(
        frame, text, (w // 3, 50),
        cv2.FONT_HERSHEY_SIMPLEX, 1.5, color, 4,
    )


def _draw_confirmation(frame, title: str, details: str, color: tuple[int, int, int]) -> None:
    h, w, _ = frame.shape
    panel_w = w - 32
    panel_h = min(150, max(120, int(h * 0.22)))
    x1 = 16
    y1 = h - panel_h - 10
    x2 = x1 + panel_w
    y2 = y1 + panel_h
    cv2.rectangle(frame, (x1, y1), (x2, y2), (15, 15, 15), -1)
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
    cv2.putText(
        frame, title, (x1 + 24, y1 + 55),
        cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3,
    )
    cv2.putText(
        frame, details, (x1 + 24, y1 + 108),
        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (235, 235, 235), 2,
    )


def _draw_marker_outline(frame, corners, color: tuple[int, int, int]) -> None:
    pts = corners.astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(frame, [pts], True, color, 3)


def _draw_disconnected_screen(width: int = 1280, height: int = 720) -> np.ndarray:
    """Render the screen shown when the camera is offline."""
    frame = np.full((height, width, 3), 18, dtype=np.uint8)
    cv2.rectangle(frame, (40, 40), (width - 40, height - 40), (60, 60, 80), 2)
    cv2.putText(
        frame, "CAMERA DISCONNECTED", (width // 2 - 360, height // 2 - 30),
        cv2.FONT_HERSHEY_SIMPLEX, 1.6, (80, 80, 240), 3,
    )
    cv2.putText(
        frame, "Reconnecting...", (width // 2 - 130, height // 2 + 30),
        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (200, 200, 200), 2,
    )
    cv2.putText(
        frame, "Use Manual Check Out / Return on the dashboard while offline.",
        (60, height - 80),
        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (180, 180, 180), 1,
    )
    cv2.putText(
        frame, "Press Esc to exit.",
        (60, height - 50),
        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (140, 140, 140), 1,
    )
    return frame


# --------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------

def _marker_min_side(corners) -> float:
    """Returns the shortest side length (pixels) of the marker quad."""
    pts = corners.reshape(-1, 2)
    sides = [
        float(np.hypot(pts[i, 0] - pts[(i + 1) % 4, 0],
                       pts[i, 1] - pts[(i + 1) % 4, 1]))
        for i in range(4)
    ]
    return min(sides)


def _apply_action(
    asset_id: int,
    action: str,
    asset_name: str | None,
    last_action_display: dict[int, tuple[str, float]],
    items_checked_out: int,
) -> int:
    logs_db.log_event(asset_id, action, asset_name)
    if asset_name is not None:
        if action == ACTION_REMOVED:
            assets_db.update_status(asset_id, assets_db.STATUS_CHECKED_OUT)
        else:
            assets_db.update_status(asset_id, assets_db.STATUS_IN_STORAGE)

    last_action_display[asset_id] = (action, time.time())

    if action == ACTION_REMOVED:
        sound.beep_out()
        return items_checked_out + 1
    sound.beep_in()
    return max(0, items_checked_out - 1)


def _get_cached_asset(
    asset_id: int,
    asset_cache: dict[int, tuple[dict | None, float]],
    ttl_seconds: float = 10.0,
) -> dict | None:
    now = time.time()
    cached = asset_cache.get(asset_id)
    if cached and now - cached[1] < ttl_seconds:
        return cached[0]
    asset = assets_db.get_asset(asset_id)
    asset_cache[asset_id] = (asset, now)
    return asset


def _try_open_camera(camera_index: int):
    """
    Attempt to open the camera. Returns the capture object on success,
    None on failure. Never raises.
    """
    try:
        cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(camera_index)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if not cap.isOpened():
            cap.release()
            return None
        return cap
    except cv2.error:
        return None


def _seed_initial_toggle_directions(presence: PresenceTracker) -> None:
    """
    For each registered asset, set the next toggle so that scanning a tool
    that's currently 'checked_out' fires RETURNED, and one that's 'in_storage'
    fires REMOVED. This avoids needing two scans to get back in sync after
    a restart.
    """
    for asset in assets_db.list_assets(active_only=True):
        is_in_storage = asset.get("current_status") == assets_db.STATUS_IN_STORAGE
        # next_returned=True means the next event will be RETURNED, which is
        # what we want when the asset is currently checked out.
        presence.force_initial_direction(int(asset["asset_id"]), not is_in_storage)


# --------------------------------------------------------------------
# Main loop
# --------------------------------------------------------------------

def run_detector(
    camera_index: int = 0,
    mode: str = MODE_TOGGLE,
    confirm_frames: int = 5,
    lose_frames: int = 15,
    cooldown_seconds: float = 3.0,
    min_marker_pixels: int = 40,
    confirmation_seconds: float = 2.0,
) -> None:
    """
    Run the ArUco marker detector loop.

    Args:
        camera_index: webcam index (default 0)
        mode: "toggle" (full-frame in/out alternation) or "roi" (zone crossing)
        confirm_frames: consecutive frames required before logging an event
                        (defends against single-frame false positives).
                        At 30fps, 5 frames ≈ 167ms.
        lose_frames: consecutive missing frames required to reset presence
                     state. At 30fps, 15 frames ≈ 500ms.
        cooldown_seconds: minimum seconds between events for the same marker.
        min_marker_pixels: minimum side length (px) for a detection to count.
                           Smaller markers are filtered out as unreliable noise.
        confirmation_seconds: how long to display the bottom confirmation panel
                              after an event fires.
    """
    cameras = load_cameras()
    cam = cameras[0]
    mode = mode.lower().strip()
    if mode not in (MODE_ROI, MODE_TOGGLE):
        raise ValueError(f"Unsupported detector mode: {mode}")

    # Camera is opened lazily inside the main loop so the detector can
    # keep running (and producing heartbeats) even if the camera is
    # unplugged at startup or disappears mid-session. The dashboard's
    # manual check-out / return flow remains usable while offline.
    cap = None
    consecutive_read_failures = 0
    backoff_seconds = 1.0
    BACKOFF_MAX = 30.0
    MAX_READ_FAILURES = 30  # ~1 second at 30fps before reconnecting

    # Heartbeat — writes the detector's status to disk every few seconds so
    # the Flask /api/health/detector route can report it on the dashboard.
    HEARTBEAT_INTERVAL = 3.0
    last_heartbeat_at = 0.0

    # ArUco detector with sub-pixel corner refinement — significantly
    # reduces false positive detections.
    aruco_dict = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
    parameters = aruco.DetectorParameters()
    parameters.cornerRefinementMethod = aruco.CORNER_REFINE_SUBPIX
    parameters.cornerRefinementWinSize = 5
    parameters.cornerRefinementMaxIterations = 30
    aruco_detector = aruco.ArucoDetector(aruco_dict, parameters)

    # Trackers
    presence = PresenceTracker(
        confirm_frames=confirm_frames,
        lose_frames=lose_frames,
        cooldown_seconds=cooldown_seconds,
    )
    if mode == MODE_TOGGLE:
        _seed_initial_toggle_directions(presence)

    roi_tracker = AssetTracker(cooldown_seconds=2.0, min_pixel_distance=30.0)

    # State for UI overlays
    asset_cache: dict[int, tuple[dict | None, float]] = {}
    last_action_display: dict[int, tuple[str, float]] = {}
    items_checked_out = assets_db.count_checked_out()
    banner_text = ""
    banner_time = 0.0
    confirmation_title = ""
    confirmation_details = ""
    confirmation_color = (255, 255, 255)
    confirmation_time = 0.0
    DISPLAY_TIME = 2.0

    print("=" * 60)
    print("Workshop Asset Tracker — Detector")
    print("=" * 60)
    print(f"  Mode               : {mode}")
    print(f"  Confirm frames     : {confirm_frames}")
    print(f"  Lose frames        : {lose_frames}")
    print(f"  Cooldown seconds   : {cooldown_seconds}")
    print(f"  Min marker pixels  : {min_marker_pixels}")
    print(f"  Currently out      : {items_checked_out}")
    print("  Press Esc in the camera window to quit.")
    print("=" * 60)

    while True:
        # ----------------------------------------------------------------
        # CAMERA HEALTH GATE — open lazily and reconnect on failure
        # ----------------------------------------------------------------
        if cap is None:
            cap = _try_open_camera(camera_index)
            if cap is None:
                # Heartbeat: detector is alive but camera is down
                hb.write_heartbeat({
                    "pid": os.getpid(),
                    "camera_status": "offline",
                    "items_checked_out": items_checked_out,
                    "mode": mode,
                })
                # Show the disconnected screen so the operator knows what's
                # happening, and wait with exponential backoff before retry.
                disc_frame = _draw_disconnected_screen()
                cv2.imshow("Workshop Asset Tracker", disc_frame)
                wait_ms = max(1, int(backoff_seconds * 1000))
                if cv2.waitKey(wait_ms) & 0xFF == 27:
                    break
                print(f"  [!] Camera unavailable. Retrying in {backoff_seconds:.1f}s...")
                backoff_seconds = min(BACKOFF_MAX, backoff_seconds * 1.5)
                continue
            print(f"  [+] Camera connected (index {camera_index})")
            backoff_seconds = 1.0
            consecutive_read_failures = 0

        try:
            ret, frame = cap.read()
        except cv2.error:
            ret, frame = False, None

        if not ret or frame is None:
            consecutive_read_failures += 1
            if consecutive_read_failures > MAX_READ_FAILURES:
                print(f"  [!] Camera read failed {consecutive_read_failures} times — reconnecting")
                try:
                    cap.release()
                except Exception:
                    pass
                cap = None
                consecutive_read_failures = 0
            else:
                cv2.waitKey(50)
            continue
        consecutive_read_failures = 0

        h, w, _ = frame.shape
        now = time.time()

        # Heartbeat (throttled) — camera is healthy and reading frames
        if now - last_heartbeat_at >= HEARTBEAT_INTERVAL:
            hb.write_heartbeat({
                "pid": os.getpid(),
                "camera_status": "online",
                "items_checked_out": items_checked_out,
                "mode": mode,
            })
            last_heartbeat_at = now

        roi_polygons = {}
        if mode == MODE_ROI:
            for roi in cam["rois"]:
                roi_polygons[roi["roi_name"]] = build_polygon(roi["points"], w, h)
                _draw_roi(frame, roi["points"])

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = aruco_detector.detectMarkers(gray)

        seen_this_frame: set[int] = set()
        events_fired_this_frame = 0

        if ids is not None:
            for i in range(len(ids)):
                c = corners[i][0]

                # SIZE FILTER — reject markers below the configured minimum
                # side length. Small detections are unreliable and frequently
                # come from noise / textures rather than real markers.
                if _marker_min_side(c) < min_marker_pixels:
                    continue

                cx = int(c[:, 0].mean())
                cy = int(c[:, 1].mean())
                asset_id = int(ids[i][0])
                seen_this_frame.add(asset_id)

                asset = _get_cached_asset(asset_id, asset_cache)
                asset_name = asset["name"] if asset else None

                action: str | None = None

                # --------------------------------------------------------
                # MODE: ROI (zone-crossing — unchanged behaviour)
                # --------------------------------------------------------
                if mode == MODE_ROI:
                    _draw_marker_outline(frame, c, (0, 220, 100))
                    if not roi_tracker.is_settled(asset_id, cx, cy):
                        _draw_label(frame, cx, cy, asset_name or f"ID:{asset_id}")
                        cv2.circle(frame, (cx, cy), 5, (255, 0, 0), -1)
                        continue
                    roi_tracker.record_position(asset_id, cx, cy)
                    point = Point(cx, cy)
                    current_roi = roi_tracker.find_roi(point, roi_polygons)
                    action = roi_tracker.evaluate(asset_id, current_roi)

                # --------------------------------------------------------
                # MODE: TOGGLE (presence-tracker with confirmation gate)
                # --------------------------------------------------------
                else:
                    state, consecutive, required = presence.progress(asset_id)

                    # Always update presence state — but only let ONE event
                    # fire per frame to avoid burst-logging.
                    if events_fired_this_frame == 0:
                        action = presence.observe_seen(asset_id, now)
                    else:
                        presence.observe_seen(asset_id, now)

                    # Re-read state after observation for accurate UI
                    state, consecutive, required = presence.progress(asset_id)

                    # Color-code the marker outline by state
                    if state == PRESENCE_PRESENT:
                        outline_color = (0, 220, 100)   # green: confirmed
                    elif state == PRESENCE_CONFIRMING:
                        outline_color = (0, 220, 220)   # yellow: confirming
                    else:
                        outline_color = (160, 160, 160) # grey: just-seen
                    _draw_marker_outline(frame, c, outline_color)

                    # Show progress bar while confirming
                    if state == PRESENCE_CONFIRMING:
                        _draw_progress_bar(frame, cx, cy, consecutive, required)

                # Marker label (asset name + state hint)
                label = asset_name if asset_name else f"ID:{asset_id} (?)"
                if mode == MODE_TOGGLE:
                    state, consecutive, required = presence.progress(asset_id)
                    if state == PRESENCE_CONFIRMING:
                        label = f"{label}  {consecutive}/{required}"
                _draw_label(frame, cx, cy, label)
                cv2.circle(frame, (cx, cy), 5, (255, 0, 0), -1)

                # --------------------------------------------------------
                # Event handling
                # --------------------------------------------------------
                if action is not None:
                    events_fired_this_frame += 1
                    if action == ACTION_REMOVED:
                        print(f"  REMOVED  : asset {asset_id} ({asset_name or 'unregistered'})")
                        items_checked_out = _apply_action(
                            asset_id, ACTION_REMOVED, asset_name,
                            last_action_display, items_checked_out,
                        )
                        banner_text = "OUT"
                        banner_time = now
                        confirmation_title = "CHECKED OUT"
                        confirmation_details = f"{asset_name or 'Unregistered marker'} (ID {asset_id})"
                        confirmation_color = (0, 0, 255)
                        confirmation_time = now
                    elif action == ACTION_RETURNED:
                        print(f"  RETURNED : asset {asset_id} ({asset_name or 'unregistered'})")
                        items_checked_out = _apply_action(
                            asset_id, ACTION_RETURNED, asset_name,
                            last_action_display, items_checked_out,
                        )
                        banner_text = "IN"
                        banner_time = now
                        confirmation_title = "RETURNED"
                        confirmation_details = f"{asset_name or 'Unregistered marker'} (ID {asset_id})"
                        confirmation_color = (0, 255, 0)
                        confirmation_time = now

                # Recent action overlay near the marker
                if asset_id in last_action_display:
                    a, t = last_action_display[asset_id]
                    if now - t < DISPLAY_TIME:
                        color = (0, 0, 255) if a == ACTION_REMOVED else (0, 255, 0)
                        cv2.putText(
                            frame, a, (cx, cy + 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 3,
                        )

        # Update presence state for any markers that weren't seen this frame.
        if mode == MODE_TOGGLE:
            for tracked_id in presence.known_asset_ids():
                if tracked_id not in seen_this_frame:
                    presence.observe_missed(tracked_id)

        # Top banner
        if now - banner_time < 2:
            color = (0, 0, 255) if banner_text == "OUT" else (0, 255, 0)
            _draw_banner(frame, banner_text, color)

        # Bottom confirmation panel
        if now - confirmation_time < confirmation_seconds:
            _draw_confirmation(frame, confirmation_title, confirmation_details, confirmation_color)

        cv2.putText(
            frame, f"Checked out: {items_checked_out}",
            (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 3,
        )

        cv2.imshow("Workshop Asset Tracker", frame)
        if cv2.waitKey(1) & 0xFF == 27:
            break

    if cap is not None:
        try:
            cap.release()
        except Exception:
            pass
    cv2.destroyAllWindows()
