import time
from shapely.geometry import Point, Polygon

ACTION_REMOVED = "REMOVED"
ACTION_RETURNED = "RETURNED"


def build_polygon(points: list[list[float]], width: int, height: int) -> Polygon:
    pts = [(int(p[0] * width), int(p[1] * height)) for p in points]
    return Polygon(pts)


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
