import time

import cv2
import cv2.aruco as aruco
import numpy as np
from shapely.geometry import Point

from . import sound
from .config import load_cameras
from .tracker import AssetTracker, build_polygon, ACTION_REMOVED, ACTION_RETURNED
from ..db import assets as assets_db
from ..db import logs as logs_db


def _draw_roi(frame, roi_points: list[list[float]]) -> None:
    h, w, _ = frame.shape
    pts = np.array(
        [[int(p[0] * w), int(p[1] * h)] for p in roi_points],
        dtype=np.int32,
    ).reshape((-1, 1, 2))
    cv2.polylines(frame, [pts], True, (0, 255, 0), 2)


def _draw_label(frame, cx: int, cy: int, text: str) -> None:
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
    cv2.rectangle(frame, (cx, cy - th - 10), (cx + tw, cy), (0, 0, 0), -1)
    cv2.putText(
        frame, text, (cx, cy - 5),
        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2,
    )


def _draw_banner(frame, text: str, color: tuple[int, int, int]) -> None:
    h, w, _ = frame.shape
    cv2.rectangle(frame, (0, 0), (w, 80), (0, 0, 0), -1)
    cv2.putText(
        frame, text, (w // 3, 50),
        cv2.FONT_HERSHEY_SIMPLEX, 1.5, color, 4,
    )


def run_detector(camera_index: int = 0) -> None:
    cameras = load_cameras()
    cam = cameras[0]

    cap = cv2.VideoCapture(camera_index)

    aruco_dict = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
    parameters = aruco.DetectorParameters()
    detector = aruco.ArucoDetector(aruco_dict, parameters)

    tracker = AssetTracker(cooldown_seconds=2.0, min_pixel_distance=30.0)

    last_action_display: dict[int, tuple[str, float]] = {}
    items_checked_out = 0
    banner_text = ""
    banner_time = 0.0
    DISPLAY_TIME = 2.0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        h, w, _ = frame.shape

        roi_polygons = {}
        for roi in cam["rois"]:
            roi_polygons[roi["roi_name"]] = build_polygon(roi["points"], w, h)
            _draw_roi(frame, roi["points"])

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = detector.detectMarkers(gray)

        if ids is not None:
            aruco.drawDetectedMarkers(frame, corners, ids)

            for i in range(len(ids)):
                c = corners[i][0]
                cx = int(c[:, 0].mean())
                cy = int(c[:, 1].mean())
                asset_id = int(ids[i][0])

                if not tracker.is_settled(asset_id, cx, cy):
                    asset = assets_db.get_asset(asset_id)
                    label = f"{asset['name']}" if asset else f"ID:{asset_id} (?)"
                    _draw_label(frame, cx, cy, label)
                    cv2.circle(frame, (cx, cy), 5, (255, 0, 0), -1)
                    continue

                tracker.record_position(asset_id, cx, cy)

                point = Point(cx, cy)
                current_roi = tracker.find_roi(point, roi_polygons)

                action = tracker.evaluate(asset_id, current_roi)

                asset = assets_db.get_asset(asset_id)
                asset_name = asset["name"] if asset else None
                label = asset_name if asset_name else f"ID:{asset_id} (?)"

                if action == ACTION_REMOVED:
                    print(f"REMOVED: asset {asset_id} ({asset_name or 'unregistered'})")
                    logs_db.log_event(asset_id, ACTION_REMOVED, asset_name)
                    if asset:
                        assets_db.update_status(asset_id, assets_db.STATUS_CHECKED_OUT)
                    last_action_display[asset_id] = (ACTION_REMOVED, time.time())
                    items_checked_out += 1
                    banner_text = "REMOVED"
                    banner_time = time.time()
                    sound.beep_out()

                elif action == ACTION_RETURNED:
                    print(f"RETURNED: asset {asset_id} ({asset_name or 'unregistered'})")
                    logs_db.log_event(asset_id, ACTION_RETURNED, asset_name)
                    if asset:
                        assets_db.update_status(asset_id, assets_db.STATUS_IN_STORAGE)
                    last_action_display[asset_id] = (ACTION_RETURNED, time.time())
                    items_checked_out = max(0, items_checked_out - 1)
                    banner_text = "RETURNED"
                    banner_time = time.time()
                    sound.beep_in()

                _draw_label(frame, cx, cy, label)
                cv2.circle(frame, (cx, cy), 5, (255, 0, 0), -1)

                if asset_id in last_action_display:
                    a, t = last_action_display[asset_id]
                    if time.time() - t < DISPLAY_TIME:
                        color = (0, 0, 255) if a == ACTION_REMOVED else (0, 255, 0)
                        cv2.putText(
                            frame, a, (cx, cy + 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 3,
                        )

        if time.time() - banner_time < 2:
            color = (0, 0, 255) if banner_text == "REMOVED" else (0, 255, 0)
            _draw_banner(frame, banner_text, color)

        cv2.putText(
            frame, f"Checked out: {items_checked_out}",
            (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 3,
        )

        cv2.imshow("Workshop Asset Tracker", frame)
        if cv2.waitKey(1) & 0xFF == 27:
            break

    cap.release()
    cv2.destroyAllWindows()
