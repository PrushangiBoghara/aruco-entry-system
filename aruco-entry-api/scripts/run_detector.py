import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.detector import MODE_ROI, MODE_TOGGLE, run_detector


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run the Workshop Asset Tracker ArUco detector",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--camera-index", type=int, default=0,
        help="Webcam index",
    )
    parser.add_argument(
        "--mode", choices=[MODE_ROI, MODE_TOGGLE], default=MODE_TOGGLE,
        help="Detection mode: 'toggle' = full-frame in/out alternation, 'roi' = zone crossing",
    )
    parser.add_argument(
        "--confirm-frames", type=int, default=5,
        help="Consecutive frames a marker must be detected before logging an event "
             "(at 30fps: 5 frames ≈ 167ms). Higher = fewer false positives, slower response.",
    )
    parser.add_argument(
        "--lose-frames", type=int, default=15,
        help="Consecutive missing frames required to reset presence (at 30fps: 15 ≈ 500ms). "
             "Lower = quicker rearm, more sensitive to brief occlusion.",
    )
    parser.add_argument(
        "--cooldown", type=float, default=3.0,
        help="Minimum seconds between events for the same marker.",
    )
    parser.add_argument(
        "--min-pixels", type=int, default=40,
        help="Minimum marker side length in pixels. Detections below this are rejected as noise.",
    )
    parser.add_argument(
        "--confirm-seconds", type=float, default=2.0,
        help="Seconds to display the bottom confirmation panel after an event fires.",
    )
    args = parser.parse_args()

    run_detector(
        camera_index=args.camera_index,
        mode=args.mode,
        confirm_frames=args.confirm_frames,
        lose_frames=args.lose_frames,
        cooldown_seconds=args.cooldown,
        min_marker_pixels=args.min_pixels,
        confirmation_seconds=args.confirm_seconds,
    )
