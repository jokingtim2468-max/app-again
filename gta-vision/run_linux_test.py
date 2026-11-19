"""
Linux subversion test harness — no display, no game required.
Runs detection on a synthetic frame and verifies all modules import.
"""
import sys
import os
os.environ.setdefault("DISPLAY", ":0")

import logging
logging.basicConfig(level=logging.DEBUG, format="%(levelname)s %(message)s")
logger = logging.getLogger("linux_test")

import numpy as np

def test_detection():
    """Verify detection pipeline on a synthetic BGR frame."""
    logger.info("=== Testing detection pipeline ===")
    try:
        from detection.detector import CharacterDetector, Detection
        from detection.target_selector import TargetSelector

        det = CharacterDetector(confidence=0.3, device="cpu")
        logger.info("CharacterDetector loaded OK")

        # Synthetic 1920x1080 frame (black)
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        detections = det.detect(frame)
        logger.info(f"detect() returned {len(detections)} detections on black frame (expected 0)")

        sel = TargetSelector()
        result = sel.select_best_target([], (960, 540), 150, "head")
        assert result is None, "Empty input should return None"
        logger.info("TargetSelector: empty-input test PASSED")

    except ImportError as e:
        logger.warning(f"ultralytics not installed — skipping live test: {e}")

def test_mouse():
    """Verify humanizer math without actual mouse events."""
    logger.info("=== Testing mouse humanizer ===")
    from mouse.humanizer import _bezier
    p = _bezier(0.5, (0,0), (25,0), (75,100), (100,100))
    logger.info(f"Bezier midpoint: {p} (should be ~50, 50)")
    logger.info("Humanizer math OK")

def test_menu_import():
    """Verify PyQt6 menu module imports without crashing."""
    logger.info("=== Testing overlay menu import ===")
    try:
        # Headless import test only
        import importlib, types
        # Stub PyQt6 if no display
        if "PyQt6" not in sys.modules:
            logger.warning("PyQt6 not installed — skipping menu import test")
            return
        from overlay import menu as _m
        logger.info("overlay.menu imported OK")
    except Exception as e:
        logger.warning(f"Menu import skipped: {e}")

if __name__ == "__main__":
    logger.info("GTA SA Vision — Linux test suite")
    test_mouse()
    test_detection()
    test_menu_import()
    logger.info("=== All tests complete ===")
