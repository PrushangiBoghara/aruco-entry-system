import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.detector import run_detector


if __name__ == "__main__":
    run_detector()
