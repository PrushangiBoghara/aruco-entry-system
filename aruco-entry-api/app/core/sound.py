import sys

try:
    import winsound  # type: ignore
    _HAS_WINSOUND = sys.platform == "win32"
except ImportError:
    _HAS_WINSOUND = False


def beep_in() -> None:
    if _HAS_WINSOUND:
        winsound.Beep(1000, 200)


def beep_out() -> None:
    if _HAS_WINSOUND:
        winsound.Beep(500, 200)
