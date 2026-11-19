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

    def select_best_target(
        self,
        detections: Sequence[Detection],
        screen_center: Tuple[float, float],
        fov_radius: float,
        bone: str = "head",
    ) -> Optional[Detection]:
        """Return the detection whose aim point is nearest ``screen_center`` within ``fov_radius``.

        Returns None when there are no detections, the FOV radius is not positive,
        or no aim point falls inside the FOV.
        """
        self._validate_bone(bone)
        if not detections or fov_radius <= 0:
            return None

        cx, cy = float(screen_center[0]), float(screen_center[1])
        best: Optional[Detection] = None
        best_distance = math.inf

        for det in detections:
            ax, ay = self.get_aim_point(det, bone)
            distance = math.hypot(ax - cx, ay - cy)
            if distance <= fov_radius and distance < best_distance:
                best = det
                best_distance = distance

        return best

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
