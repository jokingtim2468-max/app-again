"""Choose the aim target from a set of detections."""

from __future__ import annotations

import math
from typing import Optional, Sequence, Tuple

from .detector import Detection

VALID_BONES = ("head", "chest", "auto")


class TargetSelector:
    """Selects the closest detection to the crosshair that lies inside the FOV.

    Distance and the FOV check are both measured to the aim point of the
    chosen bone, because that is where the aim will actually land.
    """

    def __init__(self):
        self._realistic_idx: int = 0

    def select_best_target(
        self,
        detections: Sequence[Detection],
        screen_center: Tuple[float, float],
        fov_radius: float,
        bone: str = "head",
        aim_mode: str = "head",
    ) -> Optional[Detection]:
        """Return the best target within fov_radius of screen_center.

        aim_mode='head'    — always returns the nearest target in FOV.
        aim_mode='realistic' — cycles through all in-FOV targets per call,
                               simulating natural shot-to-shot target rotation.
        Returns None when nothing is in FOV or inputs are invalid.
        """
        self._validate_bone(bone)
        if not detections or fov_radius <= 0:
            return None

        cx, cy = float(screen_center[0]), float(screen_center[1])

        # Collect all detections whose aim point falls inside the FOV.
        in_fov = []
        for det in detections:
            ax, ay = self.get_aim_point(det, bone)
            if math.hypot(ax - cx, ay - cy) <= fov_radius:
                in_fov.append(det)

        if not in_fov:
            return None

        # Sort by distance so "closest" is deterministic.
        in_fov.sort(key=lambda d: math.hypot(
            self.get_aim_point(d, bone)[0] - cx,
            self.get_aim_point(d, bone)[1] - cy,
        ))

        if aim_mode == "realistic":
            # Wrap index to available targets; advance each call.
            idx = self._realistic_idx % len(in_fov)
            self._realistic_idx += 1
            return in_fov[idx]

        # Default: closest target.
        return in_fov[0]

    def reset_realistic_index(self) -> None:
        """Reset the realistic-mode rotation counter (call on deactivation)."""
        self._realistic_idx = 0

    def get_aim_point(self, detection: Detection, bone: str = "head") -> Tuple[float, float]:
        """Return the ``(x, y)`` aim point for ``bone``.

        ``'head'`` and ``'auto'`` return the head point; ``'chest'`` returns the box centre.
        """
        bone = self._validate_bone(bone)
        if bone == "chest":
            return detection.center_x, detection.center_y
        return detection.head_x, detection.head_y

    @staticmethod
    def _validate_bone(bone: str) -> str:
        if bone not in VALID_BONES:
            raise ValueError(f"bone must be one of {VALID_BONES}, got {bone!r}")
        return bone
