import json
import os

DEFAULT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "config_files", "cameras.json"
)


def load_cameras(path: str | None = None) -> list[dict]:
    path = path or DEFAULT_PATH
    with open(path, "r") as f:
        return json.load(f)
