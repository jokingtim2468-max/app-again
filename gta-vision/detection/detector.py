"""YOLOv8 person detection and debug overlay drawing for NPC targeting.

Only COCO class 0 ("person") is requested from the model. GTA San Andreas NPCs
are rendered as people, so this is the class that maps to them.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import cv2
import numpy as np

try:
    import torch
except ImportError:  # torch is pulled in by ultralytics; keep CPU-only fallback
    torch = None

try:
    from ultralytics import YOLO
except ImportError:
    YOLO = None

log = logging.getLogger(__name__)

PERSON_CLASS_ID = 0
HEAD_FRACTION = 0.15  # top 15% of the bounding box is treated as the head

# OpenCV uses BGR.
COLOR_RED = (0, 0, 255)
COLOR_CYAN = (255, 255, 0)
COLOR_WHITE = (255, 255, 255)
FONT = cv2.FONT_HERSHEY_SIMPLEX


@dataclass
class Detection:
    """A single detected character, in frame pixel coordinates."""

    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float
    center_x: float
    center_y: float
    head_x: float
    head_y: float
    width: float
    height: float

    @classmethod
    def from_bbox(cls, x1: float, y1: float, x2: float, y2: float, confidence: float) -> "Detection":
        """Build a Detection from corner coordinates, deriving centre and head points."""
        width = x2 - x1
        height = y2 - y1
        center_x = x1 + width / 2.0
        center_y = y1 + height / 2.0
        # Head = centre of the top HEAD_FRACTION band of the box.
        head_x = center_x
        head_y = y1 + height * HEAD_FRACTION / 2.0
        return cls(
            x1=x1,
            y1=y1,
            x2=x2,
            y2=y2,
            confidence=confidence,
            center_x=center_x,
            center_y=center_y,
            head_x=head_x,
            head_y=head_y,
            width=width,
            height=height,
        )


def resolve_device(requested: Optional[str], force_cpu: bool = False) -> str:
    """Choose the inference device.

    ``'cpu'``, ``'auto'`` and ``None`` mean "use CUDA if it is available,
    otherwise CPU". Any other value (for example ``'cuda:1'``) is used as given,
    falling back to CPU with a warning if CUDA is not present.
    ``force_cpu=True`` always returns ``'cpu'``.
    """
    if force_cpu:
        return "cpu"

    cuda_available = torch is not None and torch.cuda.is_available()
    if requested in (None, "cpu", "auto"):
        return "cuda:0" if cuda_available else "cpu"

    if str(requested).startswith("cuda") and not cuda_available:
        log.warning("Requested device %r but CUDA is unavailable; using CPU", requested)
        return "cpu"
    return str(requested)


class CharacterDetector:
    """Detects people in BGR frames with a YOLOv8 model and draws debug overlays."""

    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        confidence: float = 0.4,
        device: str = "cpu",
        force_cpu: bool = False,
    ) -> None:
        if YOLO is None:
            raise ImportError("ultralytics is required for CharacterDetector: pip install ultralytics")

        self.model_path = model_path
        self._confidence = self._validate_confidence(confidence)
        self.device = resolve_device(device, force_cpu=force_cpu)
        self.model = YOLO(model_path)
        log.info("CharacterDetector loaded %s on %s", model_path, self.device)

    @property
    def confidence(self) -> float:
        """Current minimum confidence; detections must exceed this value."""
        return self._confidence

    def set_confidence(self, val: float) -> None:
        """Set the minimum confidence threshold (exclusive), in the range [0, 1]."""
        self._confidence = self._validate_confidence(val)

    @staticmethod
    def _validate_confidence(val: float) -> float:
        value = float(val)
        if not 0.0 <= value <= 1.0:
            raise ValueError(f"confidence must be between 0 and 1, got {value}")
        return value

    def detect(self, frame: np.ndarray) -> List[Detection]:
        """Return person detections whose confidence is strictly above the threshold."""
        if frame is None or frame.size == 0:
            return []

        results = self.model.predict(
            frame,
            classes=[PERSON_CLASS_ID],
            conf=self._confidence,
            device=self.device,
            verbose=False,
        )

        detections: List[Detection] = []
        threshold = self._confidence
        for result in results:
            boxes = result.boxes
            if boxes is None or len(boxes) == 0:
                continue
            xyxy = boxes.xyxy.cpu().numpy()
            confs = boxes.conf.cpu().numpy()
            for (x1, y1, x2, y2), conf in zip(xyxy, confs):
                if float(conf) > threshold:
                    detections.append(
                        Detection.from_bbox(float(x1), float(y1), float(x2), float(y2), float(conf))
                    )
        return detections

    def draw_boxes(
        self,
        frame: np.ndarray,
        detections: Sequence[Detection],
        fov_center: Tuple[float, float],
        fov_radius: float,
    ) -> np.ndarray:
        """Draw debug overlays onto ``frame`` in place and return it.

        Draws the FOV circle (semi-transparent white), a red box and an
        "NPC NN%" label per detection, and a cyan dot at each head point.
        """
        self._draw_fov(frame, fov_center, fov_radius)

        for det in detections:
            x1, y1 = int(det.x1), int(det.y1)
            x2, y2 = int(det.x2), int(det.y2)
            cv2.rectangle(frame, (x1, y1), (x2, y2), COLOR_RED, 2)

            label = f"NPC {det.confidence * 100:.0f}%"
            (text_w, text_h), baseline = cv2.getTextSize(label, FONT, 0.5, 1)
            # Place the label above the box; inside the box if there is no room.
            if y1 - text_h - baseline - 4 >= 0:
                bg_top = y1 - text_h - baseline - 4
            else:
                bg_top = y1
            bg_bottom = bg_top + text_h + baseline + 4
            cv2.rectangle(frame, (x1, bg_top), (x1 + text_w + 6, bg_bottom), COLOR_RED, -1)
            cv2.putText(
                frame,
                label,
                (x1 + 3, bg_bottom - baseline - 2),
                FONT,
                0.5,
                COLOR_WHITE,
                1,
                cv2.LINE_AA,
            )

            cv2.circle(frame, (int(det.head_x), int(det.head_y)), 4, COLOR_CYAN, -1)

        return frame

    @staticmethod
    def _draw_fov(frame: np.ndarray, center: Tuple[float, float], radius: float) -> None:
        """Draw a semi-transparent white FOV ring, blending only inside its bounding square."""
        if radius <= 0:
            return
        h, w = frame.shape[:2]
        cx, cy = int(center[0]), int(center[1])
        r = int(radius)

        x0, y0 = max(0, cx - r - 2), max(0, cy - r - 2)
        x1, y1 = min(w, cx + r + 3), min(h, cy + r + 3)
        if x0 >= x1 or y0 >= y1:
            return

        roi = frame[y0:y1, x0:x1]  # view into frame
        overlay = roi.copy()
        cv2.circle(overlay, (cx - x0, cy - y0), r, COLOR_WHITE, 2, lineType=cv2.LINE_AA)
        # Only the ring differs between overlay and roi, so only the ring is blended.
        cv2.addWeighted(overlay, 0.6, roi, 0.4, 0, dst=roi)
