import time
from dataclasses import dataclass
from shapely.geometry import Point, Polygon

ACTION_REMOVED = "REMOVED"
ACTION_RETURNED = "RETURNED"


def build_polygon(points: list[list[float]], width: int, height: int) -> Polygon:
    pts = [(int(p[0] * width), int(p[1] * height)) for p in points]
    return Polygon(pts)


# ====================================================================
# ROI tracker (zone-crossing mode)
# ====================================================================
class AssetTracker:
    def __init__(self, cooldown_seconds: float = 2.0, min_pixel_distance: float = 30.0):
        self.cooldown = cooldown_seconds
        self.min_distance = min_pixel_distance

        self._roi_history: dict[int, str | None] = {}
        self._last_seen: dict[int, float] = {}
        self._last_position: dict[int, tuple[int, int]] = {}
        self._last_action: dict[int, str] = {}

    def find_roi(self, point: Point, polygons: dict[str, Polygon]) -> str | None:
        for name, poly in polygons.items():
            if poly.contains(point):
                return name
        return None

    def is_settled(self, asset_id: int, cx: int, cy: int) -> bool:
        prev = self._last_position.get(asset_id)
        if prev is None:
            return True
        dist = ((cx - prev[0]) ** 2 + (cy - prev[1]) ** 2) ** 0.5
        return dist >= self.min_distance

    def record_position(self, asset_id: int, cx: int, cy: int) -> None:
        self._last_position[asset_id] = (cx, cy)

    def evaluate(self, asset_id: int, current_roi: str | None) -> str | None:
        now = time.time()
        prev_roi = self._roi_history.get(asset_id)

        if prev_roi is None:
            self._roi_history[asset_id] = current_roi
            self._last_seen[asset_id] = now
            return None

        if now - self._last_seen.get(asset_id, 0) < self.cooldown:
            return None

        if prev_roi == current_roi or current_roi is None:
            return None

        action: str | None = None

        if prev_roi == "1" and current_roi == "2":
            if self._last_action.get(asset_id) != ACTION_REMOVED:
                action = ACTION_REMOVED
        elif prev_roi == "2" and current_roi == "1":
            if self._last_action.get(asset_id) != ACTION_RETURNED:
                action = ACTION_RETURNED

        self._roi_history[asset_id] = current_roi
        self._last_seen[asset_id] = now

        if action:
            self._last_action[asset_id] = action

        return action


# ====================================================================
# PRESENCE tracker (toggle mode) — robust against false positives
# ====================================================================

PRESENCE_ABSENT     = "absent"      # not visible (or never seen) — ready for next event
PRESENCE_CONFIRMING = "confirming"  # seen recently but not yet stable enough to act on
PRESENCE_PRESENT    = "present"     # confirmed; event already fired this presence run


@dataclass
class _Presence:
    state: str = PRESENCE_ABSENT
    consecutive_frames: int = 0
    missing_frames: int = 0
    last_event_at: float = 0.0


class PresenceTracker:
    """
    Per-marker presence tracker with frame-based debouncing.

    Eliminates the three failure modes of naive single-frame detection:
      1. Single-frame false positives (require N consecutive frames before acting)
      2. Brief occlusion losing presence (require M consecutive missing frames to reset)
      3. Rapid duplicate events from continuous presence (must transition through
         ABSENT before the next event can fire) plus a per-marker time cooldown.
    """

    def __init__(
        self,
        confirm_frames: int = 5,
        lose_frames: int = 15,
        cooldown_seconds: float = 3.0,
    ):
        self.confirm_frames = max(1, confirm_frames)
        self.lose_frames = max(1, lose_frames)
        self.cooldown_seconds = max(0.0, cooldown_seconds)
        self._states: dict[int, _Presence] = {}
        self._next_returned: dict[int, bool] = {}

    def observe_seen(self, asset_id: int, now: float) -> str | None:
        """Marker WAS detected this frame. Returns action if new event should fire."""
        s = self._states.setdefault(asset_id, _Presence())
        s.consecutive_frames += 1
        s.missing_frames = 0

        # Already fired during this presence run — wait until marker leaves view
        # for `lose_frames` frames before allowing the next event.
        if s.state == PRESENCE_PRESENT:
            return None

        # Not enough consecutive detections yet to trust this is real
        if s.consecutive_frames < self.confirm_frames:
            s.state = PRESENCE_CONFIRMING
            return None

        s.state = PRESENCE_PRESENT

        # Per-marker time cooldown gate (belt-and-braces with the state machine)
        if now - s.last_event_at < self.cooldown_seconds:
            return None

        s.last_event_at = now
        next_is_returned = self._next_returned.get(asset_id, False)
        action = ACTION_RETURNED if next_is_returned else ACTION_REMOVED
        self._next_returned[asset_id] = not next_is_returned
        return action

    def observe_missed(self, asset_id: int) -> None:
        """Marker was NOT detected this frame. Updates state for absence."""
        s = self._states.get(asset_id)
        if s is None:
            return
        s.missing_frames += 1
        s.consecutive_frames = 0
        if s.missing_frames >= self.lose_frames:
            s.state = PRESENCE_ABSENT
            s.missing_frames = 0

    def progress(self, asset_id: int) -> tuple[str, int, int]:
        """Returns (state, consecutive_frames, confirm_frames) for UI display."""
        s = self._states.get(asset_id)
        if s is None:
            return PRESENCE_ABSENT, 0, self.confirm_frames
        return s.state, s.consecutive_frames, self.confirm_frames

    def known_asset_ids(self) -> list[int]:
        return list(self._states.keys())

    def force_initial_direction(self, asset_id: int, next_is_returned: bool) -> None:
        """
        Optionally seed the initial toggle direction for a marker.
        Call this on startup if you want the first scan of a known-checked-out
        asset to fire RETURNED rather than the default REMOVED.
        """
        self._next_returned[asset_id] = next_is_returned
