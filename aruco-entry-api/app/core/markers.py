import os
import re

import cv2
import cv2.aruco as aruco
import numpy as np


MARKER_MIN_ID = 0
MARKER_MAX_ID = 49
MARKER_IMAGE_SIZE = 900

API_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARKER_DIR = os.path.join(API_ROOT, "generated_markers")


def sanitize_asset_name(name: str | None) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", (name or "asset").strip()).strip("_")
    return (slug or "asset")[:60].lower()


def marker_filename(asset_id: int, asset_name: str | None) -> str:
    slug = sanitize_asset_name(asset_name)
    return f"asset_{asset_id:02d}_{slug}_aruco_marker.png"


def marker_path(asset_id: int, asset_name: str | None) -> str:
    return os.path.join(MARKER_DIR, marker_filename(asset_id, asset_name))


def ensure_marker_image(asset_id: int, asset_name: str | None, overwrite: bool = False) -> str:
    if asset_id < MARKER_MIN_ID or asset_id > MARKER_MAX_ID:
        raise ValueError(f"ArUco marker ID must be between {MARKER_MIN_ID} and {MARKER_MAX_ID}.")

    os.makedirs(MARKER_DIR, exist_ok=True)
    output_path = marker_path(asset_id, asset_name)
    if os.path.exists(output_path) and not overwrite:
        return output_path

    aruco_dict = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
    marker = aruco.generateImageMarker(aruco_dict, asset_id, MARKER_IMAGE_SIZE)

    label_height = 160
    padding = 60
    canvas = np.full(
        (MARKER_IMAGE_SIZE + label_height + padding * 2, MARKER_IMAGE_SIZE + padding * 2),
        255,
        dtype=np.uint8,
    )
    canvas[padding:padding + MARKER_IMAGE_SIZE, padding:padding + MARKER_IMAGE_SIZE] = marker

    label = f"ID {asset_id:02d}  {asset_name or 'Asset'}"
    label = label[:42]
    y = padding + MARKER_IMAGE_SIZE + 90
    cv2.putText(canvas, label, (padding, y), cv2.FONT_HERSHEY_SIMPLEX, 1.5, 0, 3)

    if not cv2.imwrite(output_path, canvas):
        raise RuntimeError(f"Could not write marker image: {output_path}")

    return output_path
