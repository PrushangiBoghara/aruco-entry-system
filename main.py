import cv2
import cv2.aruco as aruco
import numpy as np
import time
import winsound
from shapely.geometry import Point, Polygon
from config import load_config
from database import log_event


# 🔹 Convert ROI to polygon
def get_polygon(roi_points, width, height):
    pts = []
    for p in roi_points:
        x = int(p[0] * width)
        y = int(p[1] * height)
        pts.append((x, y))
    return Polygon(pts)


# 🔹 Draw ROI
def draw_roi(frame, roi_points):
    h, w, _ = frame.shape
    pts = []

    for point in roi_points:
        x = int(point[0] * w)
        y = int(point[1] * h)
        pts.append([x, y])

    pts = np.array(pts, dtype=np.int32).reshape((-1, 1, 2))
    cv2.polylines(frame, [pts], True, (0, 255, 0), 2)


# 🔹 Draw ID label
def draw_label(frame, cx, cy, marker_id):
    text = f"ID: {marker_id}"
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)

    cv2.rectangle(frame,
                  (cx, cy - th - 10),
                  (cx + tw, cy),
                  (0, 0, 0), -1)

    cv2.putText(frame, text,
                (cx, cy - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (255, 255, 255),
                2)


def draw_banner(frame, text, color):
    h, w, _ = frame.shape
    cv2.rectangle(frame, (0, 0), (w, 80), (0, 0, 0), -1)

    cv2.putText(frame,
                text,
                (w // 3, 50),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.5,
                color,
                4)



def main():
    config = load_config()
    cam = config[0]

    cap = cv2.VideoCapture(0)

    # 🔹 ArUco Setup
    aruco_dict = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
    parameters = aruco.DetectorParameters()
    detector = aruco.ArucoDetector(aruco_dict, parameters)

    tracker = {}
    last_seen = {}
    last_position = {}
    last_action_display = {}

    id_state = {}  # 🔥 NEW: stores last action per marker

    COOLDOWN = 2
    MIN_DISTANCE = 30
    DISPLAY_TIME = 2

    people_inside = 0
    banner_text = ""
    banner_time = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        h, w, _ = frame.shape

        # 🔹 ROI setup
        roi_polygons = {}
        for roi in cam["rois"]:
            roi_name = roi["roi_name"]
            polygon = get_polygon(roi["points"], w, h)
            roi_polygons[roi_name] = polygon
            draw_roi(frame, roi["points"])

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = detector.detectMarkers(gray)

        if ids is not None:
            aruco.drawDetectedMarkers(frame, corners, ids)

            for i in range(len(ids)):
                c = corners[i][0]

                cx = int(c[:, 0].mean())
                cy = int(c[:, 1].mean())

                marker_id = int(ids[i][0])
                point = Point(cx, cy)

                # 🔹 Movement filter
                if marker_id in last_position:
                    prev_cx, prev_cy = last_position[marker_id]
                    dist = ((cx - prev_cx) ** 2 + (cy - prev_cy) ** 2) ** 0.5

                    if dist < MIN_DISTANCE:
                        draw_label(frame, cx, cy, marker_id)
                        cv2.circle(frame, (cx, cy), 5, (255, 0, 0), -1)
                        continue

                last_position[marker_id] = (cx, cy)

                # 🔹 Find ROI
                current_roi = None
                for roi_name, polygon in roi_polygons.items():
                    if polygon.contains(point):
                        current_roi = roi_name
                        break

                current_time = time.time()

                if marker_id not in tracker:
                    tracker[marker_id] = current_roi
                    last_seen[marker_id] = current_time

                else:
                    prev_roi = tracker[marker_id]

                    # 🔹 Cooldown
                    if current_time - last_seen.get(marker_id, 0) < COOLDOWN:
                        draw_label(frame, cx, cy, marker_id)
                        cv2.circle(frame, (cx, cy), 5, (255, 0, 0), -1)
                        continue

                    # 🔥 MAIN LOGIC
                    if prev_roi != current_roi and current_roi is not None:

                        # ===== IN =====
                        if prev_roi == "1" and current_roi == "2":

                            if id_state.get(marker_id) == "IN":
                                continue  # ❌ block duplicate IN

                            action = "IN"
                            print(f"✅ Marker {marker_id} → IN")

                            log_event(marker_id, action)
                            id_state[marker_id] = "IN"

                            last_action_display[marker_id] = (action, time.time())

                            people_inside += 1
                            banner_text = "ENTRY"
                            banner_time = time.time()
                            winsound.Beep(1000, 200)

                        # ===== OUT =====
                        elif prev_roi == "2" and current_roi == "1":

                            if id_state.get(marker_id) == "OUT":
                                continue  # ❌ block duplicate OUT

                            action = "OUT"
                            print(f"❌ Marker {marker_id} → OUT")

                            log_event(marker_id, action)
                            id_state[marker_id] = "OUT"

                            last_action_display[marker_id] = (action, time.time())

                            people_inside = max(0, people_inside - 1)
                            banner_text = "EXIT"
                            banner_time = time.time()
                            winsound.Beep(500, 200)

                        tracker[marker_id] = current_roi
                        last_seen[marker_id] = current_time

                # 🔹 Draw visuals
                draw_label(frame, cx, cy, marker_id)
                cv2.circle(frame, (cx, cy), 5, (255, 0, 0), -1)

                # 🔹 Show IN/OUT text
                if marker_id in last_action_display:
                    action, t = last_action_display[marker_id]
                    if time.time() - t < DISPLAY_TIME:
                        cv2.putText(frame,
                                    action,
                                    (cx, cy + 30),
                                    cv2.FONT_HERSHEY_SIMPLEX,
                                    0.9,
                                    (0, 255, 0) if action == "IN" else (0, 0, 255),
                                    3)

        # 🔹 Banner display
        if time.time() - banner_time < 2:
            color = (0, 255, 0) if banner_text == "ENTRY" else (0, 0, 255)
            draw_banner(frame, banner_text, color)

        # 🔹 People count
        cv2.putText(frame,
                    f"Inside: {people_inside}",
                    (20, h - 20),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    (255, 255, 0),
                    3)

        cv2.imshow("Tracking System", frame)

        if cv2.waitKey(1) & 0xFF == 27:
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()