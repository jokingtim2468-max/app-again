"""
overlay_renderer.py — Visual overlay system for detection feedback.

Draws bounding boxes, skeleton wireframes, and FOV circles on frames.
Used both for real-time in-game overlays and the menu preview canvas.

Skeleton keypoints are defined as proportional offsets from a bounding
box — no pose estimation needed, just visual feedback showing
"this target is locked".
"""

import math
import logging
from dataclasses import dataclass

import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None

from vision import Detection

logger = logging.getLogger(__name__)


# ============================================================
# Skeleton definition — proportional keypoints within bbox
# ============================================================
# Each keypoint is (x_ratio, y_ratio) relative to bbox top-left
# where (0,0) = top-left, (1,1) = bottom-right of the detection box

SKELETON_KEYPOINTS = {
    "head":          (0.50, 0.06),
    "neck":          (0.50, 0.14),
    "l_shoulder":    (0.28, 0.18),
    "r_shoulder":    (0.72, 0.18),
    "l_elbow":       (0.18, 0.34),
    "r_elbow":       (0.82, 0.34),
    "l_wrist":       (0.12, 0.48),
    "r_wrist":       (0.88, 0.48),
    "spine":         (0.50, 0.38),
    "pelvis":        (0.50, 0.52),
    "l_hip":         (0.36, 0.52),
    "r_hip":         (0.64, 0.52),
    "l_knee":        (0.34, 0.72),
    "r_knee":        (0.66, 0.72),
    "l_ankle":       (0.32, 0.92),
    "r_ankle":       (0.68, 0.92),
}

# Bone connections: pairs of keypoint names
SKELETON_BONES = [
    # Spine
    ("head", "neck"),
    ("neck", "spine"),
    ("spine", "pelvis"),
    # Shoulders
    ("neck", "l_shoulder"),
    ("neck", "r_shoulder"),
    # Arms
    ("l_shoulder", "l_elbow"),
    ("l_elbow", "l_wrist"),
    ("r_shoulder", "r_elbow"),
    ("r_elbow", "r_wrist"),
    # Hips
    ("pelvis", "l_hip"),
    ("pelvis", "r_hip"),
    # Legs
    ("l_hip", "l_knee"),
    ("l_knee", "l_ankle"),
    ("r_hip", "r_knee"),
    ("r_knee", "r_ankle"),
]


def hex_to_bgr(hex_color: str) -> tuple[int, int, int]:
    """Convert '#RRGGBB' to (B, G, R) for OpenCV."""
    hex_color = hex_color.lstrip("#")
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    return (b, g, r)


def hex_to_rgba_tuple(hex_color: str, alpha: float = 1.0) -> tuple[int, int, int, int]:
    """Convert '#RRGGBB' + alpha to (R, G, B, A) for canvas rendering."""
    hex_color = hex_color.lstrip("#")
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    return (r, g, b, int(alpha * 255))


class OverlayRenderer:
    """
    Renders visual overlays on frames for detection feedback.

    Supports:
      - Bounding box around detected enemies
      - Skeleton wireframe on detected enemies
      - FOV circle around crosshair
    """

    def __init__(self):
        if cv2 is None:
            raise RuntimeError("opencv-python required for OverlayRenderer")

    def draw_overlays(
        self,
        frame_bgr: np.ndarray,
        detections: list[Detection],
        region: tuple[int, int, int, int],
        config: dict,
    ) -> np.ndarray:
        """
        Draw all enabled overlays on a frame copy.

        Parameters
        ----------
        frame_bgr : BGR frame to draw on (will be copied)
        detections : list of Detection objects
        region : (left, top, width, height) capture region
        config : profile config dict with overlay settings

        Returns
        -------
        Annotated BGR frame
        """
        canvas = frame_bgr.copy()
        left, top, rw, rh = region
        h, w = canvas.shape[:2]

        # Draw FOV circle
        if config.get("show_fov", True):
            self._draw_fov(canvas, w, h, config)

        # Draw detection overlays
        for det in detections:
            if det.label != "enemy":
                continue

            # Convert absolute screen coords → frame-local
            # Detection x,y is the body center
            local_cx = det.x - left
            local_cy = det.y - top
            box_x = local_cx - det.w // 2
            box_y = local_cy - det.h // 2

            if config.get("show_box", True):
                self._draw_box(canvas, box_x, box_y, det.w, det.h, config)

            if config.get("show_skeleton", True):
                self._draw_skeleton(canvas, box_x, box_y, det.w, det.h, config)

        return canvas

    def _draw_fov(
        self,
        canvas: np.ndarray,
        w: int, h: int,
        config: dict,
    ) -> None:
        """Draw FOV circle with transparency."""
        cx, cy = w // 2, h // 2
        radius = int(config.get("fov_radius", 320))
        color = hex_to_bgr(config.get("fov_color", "#9D7BEA"))
        opacity = config.get("fov_opacity", 0.25)
        thickness = 2

        # Draw filled circle on overlay for transparency effect
        overlay = canvas.copy()
        cv2.circle(overlay, (cx, cy), radius, color, thickness)

        # Semi-transparent fill
        fill_overlay = canvas.copy()
        cv2.circle(fill_overlay, (cx, cy), radius, color, -1)
        cv2.addWeighted(fill_overlay, opacity * 0.15, canvas, 1 - opacity * 0.15, 0, canvas)

        # Solid ring outline
        cv2.circle(canvas, (cx, cy), radius, color, thickness)

        # Crosshair at center
        cross_size = 8
        cv2.line(canvas, (cx - cross_size, cy), (cx + cross_size, cy), color, 1)
        cv2.line(canvas, (cx, cy - cross_size), (cx, cy + cross_size), color, 1)

    def _draw_box(
        self,
        canvas: np.ndarray,
        x: int, y: int, w: int, h: int,
        config: dict,
    ) -> None:
        """Draw bounding box with corner accents."""
        color = hex_to_bgr(config.get("box_color", "#FF0040"))
        thickness = config.get("box_thickness", 2)

        # Corner accent length (20% of shortest side, min 6px)
        corner_len = max(6, min(w, h) // 5)

        # Top-left corner
        cv2.line(canvas, (x, y), (x + corner_len, y), color, thickness)
        cv2.line(canvas, (x, y), (x, y + corner_len), color, thickness)

        # Top-right corner
        cv2.line(canvas, (x + w, y), (x + w - corner_len, y), color, thickness)
        cv2.line(canvas, (x + w, y), (x + w, y + corner_len), color, thickness)

        # Bottom-left corner
        cv2.line(canvas, (x, y + h), (x + corner_len, y + h), color, thickness)
        cv2.line(canvas, (x, y + h), (x, y + h - corner_len), color, thickness)

        # Bottom-right corner
        cv2.line(canvas, (x + w, y + h), (x + w - corner_len, y + h), color, thickness)
        cv2.line(canvas, (x + w, y + h), (x + w, y + h - corner_len), color, thickness)

        # Thin connecting lines between corners (subtle)
        thin = max(1, thickness - 1)
        cv2.rectangle(canvas, (x, y), (x + w, y + h), color, thin)

        # Label
        label = f"ENEMY  {int(w)}x{int(h)}"
        font_scale = 0.4
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)
        cv2.rectangle(canvas, (x, y - th - 8), (x + tw + 6, y), color, -1)
        cv2.putText(
            canvas, label, (x + 3, y - 4),
            cv2.FONT_HERSHEY_SIMPLEX, font_scale, (0, 0, 0), 1, cv2.LINE_AA,
        )

    def _draw_skeleton(
        self,
        canvas: np.ndarray,
        box_x: int, box_y: int,
        box_w: int, box_h: int,
        config: dict,
    ) -> None:
        """Draw skeleton wireframe within the bounding box."""
        color = hex_to_bgr(config.get("skeleton_color", "#00FF88"))
        thickness = config.get("skeleton_thickness", 2)

        # Calculate absolute keypoint positions
        points = {}
        for name, (rx, ry) in SKELETON_KEYPOINTS.items():
            px = int(box_x + rx * box_w)
            py = int(box_y + ry * box_h)
            points[name] = (px, py)

        # Draw bones
        for a, b in SKELETON_BONES:
            if a in points and b in points:
                cv2.line(canvas, points[a], points[b], color, thickness, cv2.LINE_AA)

        # Draw joints
        joint_radius = max(2, thickness)
        for name, pos in points.items():
            if name == "head":
                # Head gets a circle
                head_r = max(4, int(box_w * 0.08))
                cv2.circle(canvas, pos, head_r, color, thickness, cv2.LINE_AA)
            else:
                cv2.circle(canvas, pos, joint_radius, color, -1, cv2.LINE_AA)


# ============================================================
# Generate preview image for the menu visual editor
# ============================================================

def generate_preview(
    config: dict,
    canvas_w: int = 400,
    canvas_h: int = 340,
) -> np.ndarray:
    """
    Generate a preview frame showing the character model with
    all overlays for the visual editor.

    Returns BGR image.
    """
    if cv2 is None:
        return np.zeros((canvas_h, canvas_w, 3), dtype=np.uint8)

    # Dark background
    canvas = np.full((canvas_h, canvas_w, 3), (18, 16, 22), dtype=np.uint8)

    # Grid lines for depth reference
    grid_color = (35, 30, 45)
    for gx in range(0, canvas_w, 40):
        cv2.line(canvas, (gx, 0), (gx, canvas_h), grid_color, 1)
    for gy in range(0, canvas_h, 40):
        cv2.line(canvas, (0, gy), (canvas_w, gy), grid_color, 1)

    # Draw character silhouette (hazmat suit proportions)
    cx, cy = canvas_w // 2, canvas_h // 2 + 20
    char_h = 180  # character height in px
    char_w = 70

    # Body silhouette (simple filled shape)
    body_color = (60, 55, 45)  # dark olive/hazmat

    # Torso
    torso_pts = np.array([
        [cx - 25, cy - 50],
        [cx + 25, cy - 50],
        [cx + 22, cy + 20],
        [cx - 22, cy + 20],
    ], np.int32)
    cv2.fillPoly(canvas, [torso_pts], body_color)

    # Head
    cv2.circle(canvas, (cx, cy - 65), 18, body_color, -1)

    # Arms
    cv2.line(canvas, (cx - 25, cy - 45), (cx - 40, cy - 10), body_color, 10)
    cv2.line(canvas, (cx + 25, cy - 45), (cx + 40, cy - 10), body_color, 10)

    # Legs
    cv2.line(canvas, (cx - 12, cy + 20), (cx - 16, cy + 70), body_color, 10)
    cv2.line(canvas, (cx + 12, cy + 20), (cx + 16, cy + 70), body_color, 10)

    # Boots
    cv2.rectangle(canvas, (cx - 24, cy + 62), (cx - 8, cy + 76), (40, 35, 30), -1)
    cv2.rectangle(canvas, (cx + 8, cy + 62), (cx + 24, cy + 76), (40, 35, 30), -1)

    # Create a fake Detection for overlay rendering
    det_w = char_w + 20
    det_h = char_h
    det_x = cx
    det_y = cy
    box_x = det_x - det_w // 2
    box_y = det_y - det_h // 2

    renderer = OverlayRenderer()

    # Draw FOV (scaled to preview — ratio of canvas to typical screen)
    if config.get("show_fov", True):
        fov_radius = config.get("fov_radius", 320)
        # Scale: preview canvas represents ~960px of screen width
        scale = canvas_w / 960.0
        scaled_radius = int(fov_radius * scale)
        fov_color = hex_to_bgr(config.get("fov_color", "#9D7BEA"))
        fov_opacity = config.get("fov_opacity", 0.25)

        center = (canvas_w // 2, canvas_h // 2)

        # Transparent fill
        fill_layer = canvas.copy()
        cv2.circle(fill_layer, center, scaled_radius, fov_color, -1)
        cv2.addWeighted(fill_layer, fov_opacity * 0.2, canvas, 1 - fov_opacity * 0.2, 0, canvas)

        # Ring
        cv2.circle(canvas, center, scaled_radius, fov_color, 2, cv2.LINE_AA)

        # Crosshair
        cs = 10
        cv2.line(canvas, (center[0] - cs, center[1]), (center[0] + cs, center[1]), fov_color, 1)
        cv2.line(canvas, (center[0], center[1] - cs), (center[0], center[1] + cs), fov_color, 1)

    # Draw box
    if config.get("show_box", True):
        renderer._draw_box(canvas, box_x, box_y, det_w, det_h, config)

    # Draw skeleton
    if config.get("show_skeleton", True):
        renderer._draw_skeleton(canvas, box_x, box_y, det_w, det_h, config)

    return canvas
