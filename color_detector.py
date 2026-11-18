"""
color_detector.py — HSV color-based enemy/teammate detection.

Detects targets by their UI indicators:
  • Enemy   → red OR white name tags above their heads
  • Teammate → colored dots (blue, orange, purple) above heads
  • No dot   → treated as enemy (allow lock-on)

Pipeline:
  1. Convert captured BGRA frame → HSV
  2. Mask for red name-tag pixels (enemy indicator)
  3. Mask for white name-tag pixels (enemy indicator)
  4. Mask for teammate dot colors (blue / orange / purple)
  5. Find contours on the combined enemy-tag mask → candidate bounding boxes
  6. For each tag candidate, check the region above it for
     teammate dot colors — if a teammate dot is found, discard
  7. Return remaining candidates as Detection objects

All color ranges are tunable via the thresholds dict so we can
dial them in once real screenshots arrive.
"""

import logging
import math
from dataclasses import dataclass

import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None  # Checked at load()

from vision import BaseDetector, Detection

logger = logging.getLogger(__name__)


# ============================================================
# Color range definitions (HSV)
#
# OpenCV HSV: H 0-179, S 0-255, V 0-255
# These are starting ranges — will be refined with real
# screenshots once the user provides them.
# ============================================================

@dataclass
class HSVRange:
    """A min/max pair for HSV thresholding."""
    h_min: int; s_min: int; v_min: int
    h_max: int; s_max: int; v_max: int

    @property
    def lower(self) -> np.ndarray:
        return np.array([self.h_min, self.s_min, self.v_min], dtype=np.uint8)

    @property
    def upper(self) -> np.ndarray:
        return np.array([self.h_max, self.s_max, self.v_max], dtype=np.uint8)


# ---- Red wraps around 0/180 in HSV, so we need two ranges ----
RED_RANGES = [
    HSVRange(0, 100, 100, 10, 255, 255),     # low-hue red
    HSVRange(165, 100, 100, 179, 255, 255),   # high-hue red
]

# ---- White name-tag range (high V, low S = white/near-white) ----
# Tighter than general white — tags are bright, clean white
WHITE_RANGES = [
    HSVRange(0, 0, 220, 179, 35, 255),   # any hue, very low sat, very high value
]

# White tags need stricter filtering since white appears everywhere
# (collars, buildings, UI elements are also white)
MIN_WHITE_AREA      = 350    # white tags need more area to avoid noise
MAX_WHITE_AREA      = 6000
MIN_WHITE_ASPECT    = 2.5    # must be clearly rectangular/wide
MAX_WHITE_ASPECT    = 10.0

# ---- Teammate dot colors ----
BLUE_RANGE   = HSVRange(95, 120, 100, 130, 255, 255)
ORANGE_RANGE = HSVRange(10, 150, 150, 25, 255, 255)
PURPLE_RANGE = HSVRange(125, 80, 80, 160, 255, 255)

TEAMMATE_RANGES = [BLUE_RANGE, ORANGE_RANGE, PURPLE_RANGE]

# Detection tuning
MIN_RED_AREA        = 60     # min contour area (px²) to count as a name tag
MAX_RED_AREA        = 8000   # max — filters out huge red UI elements
MIN_TAG_ASPECT      = 1.5    # name tags are wider than tall
MAX_TAG_ASPECT      = 12.0
DOT_SEARCH_HEIGHT   = 60     # how many px above the tag to search for a dot
DOT_MIN_AREA        = 15     # minimum dot contour area
DOT_MAX_AREA        = 800    # maximum — dots are small
BODY_OFFSET_BELOW   = 40     # estimated px from tag center to body center


class ColorDetector(BaseDetector):
    """
    HSV color-filter detector that identifies enemies by their
    red name tags and filters out teammates by their colored dots.
    """

    def __init__(self):
        self._loaded = False

    def load(self, model_path: str | None = None) -> None:
        if cv2 is None:
            raise RuntimeError(
                "opencv-python is required for ColorDetector — "
                "run: pip install opencv-python-headless"
            )
        self._loaded = True
        logger.info("ColorDetector loaded — HSV color filtering active")

    def detect(
        self,
        frame_bgra: np.ndarray,
        region: tuple[int, int, int, int],
    ) -> list[Detection]:
        """
        Detect enemies in the captured frame.

        Parameters
        ----------
        frame_bgra : np.ndarray
            Raw BGRA screenshot from mss, shape (H, W, 4).
        region : tuple
            (left, top, width, height) screen-space capture region.

        Returns
        -------
        list[Detection]
            Enemy targets in absolute screen coordinates, sorted by
            distance from frame center (closest first).
        """
        if not self._loaded:
            return []

        left, top, rw, rh = region
        h, w = frame_bgra.shape[:2]

        # Convert BGRA → BGR → HSV
        bgr = cv2.cvtColor(frame_bgra, cv2.COLOR_BGRA2BGR)
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

        # ---- Build red name-tag mask ----
        red_mask = np.zeros((h, w), dtype=np.uint8)
        for rng in RED_RANGES:
            red_mask |= cv2.inRange(hsv, rng.lower, rng.upper)

        # ---- Build white name-tag mask ----
        white_mask = np.zeros((h, w), dtype=np.uint8)
        for rng in WHITE_RANGES:
            white_mask |= cv2.inRange(hsv, rng.lower, rng.upper)

        # Clean up noise
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        red_mask = cv2.morphologyEx(red_mask, cv2.MORPH_OPEN, kernel)
        red_mask = cv2.morphologyEx(red_mask, cv2.MORPH_CLOSE, kernel)
        white_mask = cv2.morphologyEx(white_mask, cv2.MORPH_OPEN, kernel)
        white_mask = cv2.morphologyEx(white_mask, cv2.MORPH_CLOSE, kernel)

        # ---- Build teammate dot mask ----
        team_mask = np.zeros((h, w), dtype=np.uint8)
        for rng in TEAMMATE_RANGES:
            team_mask |= cv2.inRange(hsv, rng.lower, rng.upper)
        team_mask = cv2.morphologyEx(team_mask, cv2.MORPH_OPEN, kernel)

        # ---- Find tag contours (red and white processed separately) ----
        candidates: list[Detection] = []
        frame_cx = w / 2.0
        frame_cy = h / 2.0

        # Process red tag contours
        red_contours, _ = cv2.findContours(
            red_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        for cnt in red_contours:
            det = self._process_tag_contour(
                cnt, MIN_RED_AREA, MAX_RED_AREA, MIN_TAG_ASPECT, MAX_TAG_ASPECT,
                team_mask, left, top, h, w, frame_cx, frame_cy,
            )
            if det:
                candidates.append(det)

        # Process white tag contours (stricter filtering)
        white_contours, _ = cv2.findContours(
            white_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        for cnt in white_contours:
            det = self._process_tag_contour(
                cnt, MIN_WHITE_AREA, MAX_WHITE_AREA,
                MIN_WHITE_ASPECT, MAX_WHITE_ASPECT,
                team_mask, left, top, h, w, frame_cx, frame_cy,
            )
            if det:
                candidates.append(det)

        # Sort by confidence (closest to crosshair first)
        candidates.sort(key=lambda d: d.confidence, reverse=True)
        return candidates

    @staticmethod
    def _process_tag_contour(
        cnt,
        min_area: float, max_area: float,
        min_aspect: float, max_aspect: float,
        team_mask: np.ndarray,
        left: int, top: int,
        h: int, w: int,
        frame_cx: float, frame_cy: float,
    ) -> Detection | None:
        """Check if a contour is a valid enemy name tag."""
        area = cv2.contourArea(cnt)
        if area < min_area or area > max_area:
            return None

        bx, by, bw, bh = cv2.boundingRect(cnt)
        if bh == 0:
            return None

        aspect = bw / bh
        if aspect < min_aspect or aspect > max_aspect:
            return None

        # This looks like a name tag — check for teammate dot above
        tag_cx = bx + bw // 2
        tag_cy = by + bh // 2

        if _has_teammate_dot(team_mask, tag_cx, by, bw, h, w):
            return None  # Teammate — skip

        # Enemy target — estimate body center below the tag
        body_cx = tag_cx
        body_cy = min(tag_cy + BODY_OFFSET_BELOW, h - 1)

        # Convert to absolute screen coords
        abs_x = left + body_cx
        abs_y = top + body_cy

        # Confidence = inverse distance from frame center (closer = higher)
        dist = math.hypot(body_cx - frame_cx, body_cy - frame_cy)
        max_dist = math.hypot(frame_cx, frame_cy)
        confidence = max(0.0, 1.0 - dist / max_dist) if max_dist > 0 else 1.0

        return Detection(
            x=abs_x, y=abs_y,
            w=bw, h=bh + BODY_OFFSET_BELOW,
            confidence=confidence,
            label="enemy",
        )


def _has_teammate_dot(
    team_mask: np.ndarray,
    tag_cx: int,
    tag_top: int,
    tag_w: int,
    frame_h: int,
    frame_w: int,
) -> bool:
    """
    Check the region above a red name tag for teammate-colored dots.

    Searches a box above the tag. If enough teammate-color pixels
    are found in a cluster, this is a teammate.
    """
    # Search region: above the tag, centered on tag center
    search_half_w = max(tag_w, 30)
    search_top  = max(tag_top - DOT_SEARCH_HEIGHT, 0)
    search_bot  = tag_top
    search_left = max(tag_cx - search_half_w, 0)
    search_right = min(tag_cx + search_half_w, frame_w)

    if search_top >= search_bot or search_left >= search_right:
        return False

    roi = team_mask[search_top:search_bot, search_left:search_right]
    if roi.size == 0:
        return False

    # Find contours in the teammate-color ROI
    contours, _ = cv2.findContours(
        roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if DOT_MIN_AREA <= area <= DOT_MAX_AREA:
            return True  # Found a teammate dot

    return False


# ============================================================
# Debug utility — save annotated frame for tuning
# ============================================================

def debug_frame(
    frame_bgra: np.ndarray,
    detections: list[Detection],
    region: tuple[int, int, int, int],
    output_path: str = "debug_frame.png",
) -> None:
    """
    Draw detection boxes on a frame and save for visual debugging.
    Call this manually during tuning sessions.
    """
    if cv2 is None:
        return

    left, top, _, _ = region
    bgr = cv2.cvtColor(frame_bgra, cv2.COLOR_BGRA2BGR)

    for det in detections:
        # Convert absolute → frame-local
        lx = det.x - left - det.w // 2
        ly = det.y - top - det.h // 2
        rx = lx + det.w
        ry = ly + det.h

        color = (0, 0, 255) if det.label == "enemy" else (255, 200, 0)
        cv2.rectangle(bgr, (lx, ly), (rx, ry), color, 2)
        cv2.putText(
            bgr, f"{det.label} {det.confidence:.2f}",
            (lx, ly - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1,
        )

    cv2.imwrite(output_path, bgr)
    logger.info("Debug frame saved → %s", output_path)
