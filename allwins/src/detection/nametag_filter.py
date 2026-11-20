"""
Classifies detections as enemy or teammate by scanning the name tag
color in a strip above each character's head.

Color rules (GTA SA multiplayer):
  Enemy   → red name, white name
  Teammate→ blue name/dot, orange dot, purple dot  → skip
  Unknown → no tag found → treat as enemy (default to targeting)
"""
from __future__ import annotations

import cv2
import numpy as np

# HSV ranges -----------------------------------------------------------------
# Red wraps around 0°/180° in OpenCV HSV
_RED_L1  = np.array([0,   130, 100], np.uint8)
_RED_H1  = np.array([10,  255, 255], np.uint8)
_RED_L2  = np.array([165, 130, 100], np.uint8)
_RED_H2  = np.array([180, 255, 255], np.uint8)

_WHITE_L = np.array([0,   0,   185], np.uint8)
_WHITE_H = np.array([180, 40,  255], np.uint8)

_BLUE_L  = np.array([100, 100, 100], np.uint8)
_BLUE_H  = np.array([130, 255, 255], np.uint8)

_ORANGE_L = np.array([10,  150, 150], np.uint8)
_ORANGE_H = np.array([25,  255, 255], np.uint8)

_PURPLE_L = np.array([130, 80,  80],  np.uint8)
_PURPLE_H = np.array([160, 255, 255], np.uint8)

# minimum pixels of a color to count as a real tag
_MIN_TAG_PX   = 12
_MIN_TEAM_PX  = 8   # dots are smaller; lower threshold


class NametagFilter:
    """
    Call `classify(frame, detection)` to get "enemy", "teammate", or "unknown".
    "unknown" is treated as enemy so no target is ever silently skipped
    when a tag is off-screen or obscured.
    """

    def classify(self, frame: np.ndarray, detection) -> str:
        """Return 'enemy', 'teammate', or 'unknown'."""
        roi = self._get_roi(frame, detection)
        if roi is None or roi.size == 0:
            return "unknown"

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

        # --- teammate check first (don't shoot friendlies) -----------------
        team_px = (
            cv2.countNonZero(cv2.inRange(hsv, _BLUE_L,   _BLUE_H))
          + cv2.countNonZero(cv2.inRange(hsv, _ORANGE_L, _ORANGE_H))
          + cv2.countNonZero(cv2.inRange(hsv, _PURPLE_L, _PURPLE_H))
        )
        if team_px >= _MIN_TEAM_PX:
            return "teammate"

        # --- enemy check ---------------------------------------------------
        enemy_px = (
            cv2.countNonZero(cv2.inRange(hsv, _RED_L1,  _RED_H1))
          + cv2.countNonZero(cv2.inRange(hsv, _RED_L2,  _RED_H2))
          + cv2.countNonZero(cv2.inRange(hsv, _WHITE_L, _WHITE_H))
        )
        if enemy_px >= _MIN_TAG_PX:
            return "enemy"

        return "unknown"

    def is_teammate(self, frame: np.ndarray, detection) -> bool:
        return self.classify(frame, detection) == "teammate"

    # -----------------------------------------------------------------------
    def _get_roi(self, frame: np.ndarray, detection) -> np.ndarray | None:
        """
        Return the BGR strip directly above the character's head.
        Strip is 55 px tall and 130 px wide, sitting just above head_y.
        """
        fh, fw = frame.shape[:2]
        hx = int(detection.head_x)
        hy = int(detection.head_y)

        half_w = 65
        strip_h = 55
        gap     = 4   # px between head and bottom of strip

        x1 = max(0, hx - half_w)
        x2 = min(fw, hx + half_w)
        y2 = max(0, hy - gap)
        y1 = max(0, y2 - strip_h)

        if x2 <= x1 or y2 <= y1:
            return None
        return frame[y1:y2, x1:x2]
