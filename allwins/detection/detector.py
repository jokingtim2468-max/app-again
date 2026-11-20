"""YOLOv8 person and car detection, online fine-tuning and debug overlay drawing.

COCO classes 0 ("person") and 2 ("car") are requested from the model. GTA San
Andreas NPCs are rendered as people and vehicles are rendered as cars.
"""

from __future__ import annotations

import logging
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path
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

TARGET_TYPES = {0: "person", 2: "car"}
TARGET_CLASS_IDS = {name: cls_id for cls_id, name in TARGET_TYPES.items()}
HEAD_FRACTION = 0.15  # top 15% of the bounding box is treated as the head
AUTO_LABEL_CONFIDENCE = 0.75
FINE_TUNE_BATCH_FRAMES = 50
FINE_TUNE_EPOCHS = 10

PACKAGE_DIR = Path(__file__).resolve().parents[1]
TRAINING_DIR = PACKAGE_DIR / "training_data"
IMAGES_DIR = TRAINING_DIR / "images"
LABELS_DIR = TRAINING_DIR / "labels"
MODELS_DIR = PACKAGE_DIR / "models"
FINE_TUNED_WEIGHTS = MODELS_DIR / "allwins_ft.pt"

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
    target_type: str
    aim_point: Tuple[float, float]

    @classmethod
    def from_bbox(
        cls, x1: float, y1: float, x2: float, y2: float, confidence: float, target_type: str
    ) -> "Detection":
        """Build a Detection from corner coordinates, deriving centre, head and aim points."""
        width = x2 - x1
        height = y2 - y1
        center_x = x1 + width / 2.0
        center_y = y1 + height / 2.0
        # Head = centre of the top HEAD_FRACTION band of the box.
        head_x = center_x
        head_y = y1 + height * HEAD_FRACTION / 2.0
        if target_type == "car":
            aim_point = (x1 + width * 0.25, y1 + height * 0.3)
        else:
            aim_point = (center_x, y1 + height * 0.25)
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
            target_type=target_type,
            aim_point=aim_point,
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
    """Detects people and cars in BGR frames with a YOLOv8 model and draws debug overlays."""

    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        confidence: float = 0.4,
        device: str = "cpu",
        force_cpu: bool = False,
        online_learn: bool = False,
    ) -> None:
        if YOLO is None:
            raise ImportError("ultralytics is required for CharacterDetector: pip install ultralytics")

        self.model_path = model_path
        self._confidence = self._validate_confidence(confidence)
        self.device = resolve_device(device, force_cpu=force_cpu)
        self.model = YOLO(model_path)
        self.online_learn = online_learn
        self._new_frames = 0
        self._tuning = False
        log.info("CharacterDetector loaded %s on %s", model_path, self.device)

    def set_online_learn(self, state: bool) -> None:
        """Enable or disable saving auto-labelled frames for online fine-tuning."""
        self.online_learn = bool(state)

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
        """Return person and car detections whose confidence is strictly above the threshold."""
        if frame is None or frame.size == 0:
            return []

        results = self.model.predict(
            frame,
            classes=list(TARGET_TYPES),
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
            clss = boxes.cls.cpu().numpy()
            for (x1, y1, x2, y2), conf, cls_id in zip(xyxy, confs, clss):
                if float(conf) > threshold:
                    detections.append(
                        Detection.from_bbox(
                            float(x1), float(y1), float(x2), float(y2), float(conf),
                            TARGET_TYPES[int(cls_id)],
                        )
                    )

        if self.online_learn and any(d.confidence >= AUTO_LABEL_CONFIDENCE for d in detections):
            self._save_sample(frame, detections)
        return detections

    def _save_sample(self, frame: np.ndarray, detections: Sequence[Detection]) -> None:
        """Save the frame and its YOLO-format labels, then start a fine-tune every batch."""
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        LABELS_DIR.mkdir(parents=True, exist_ok=True)
        stem = str(time.time_ns())
        h, w = frame.shape[:2]
        cv2.imwrite(str(IMAGES_DIR / f"{stem}.jpg"), frame)

        lines = []
        for d in detections:
            cx = (d.x1 + d.x2) / 2.0 / w
            cy = (d.y1 + d.y2) / 2.0 / h
            lines.append(
                f"{TARGET_CLASS_IDS[d.target_type]} {cx:.6f} {cy:.6f} {d.width / w:.6f} {d.height / h:.6f}"
            )
        (LABELS_DIR / f"{stem}.txt").write_text("\n".join(lines) + "\n")

        self._new_frames += 1
        if self._new_frames >= FINE_TUNE_BATCH_FRAMES and not self._tuning:
            self._new_frames = 0
            self._tuning = True
            threading.Thread(target=self._fine_tune, daemon=True).start()

    def _write_data_yaml(self) -> Path:
        data_yaml = TRAINING_DIR / "data.yaml"
        names = "\n".join(f"  {cls_id}: {name}" for cls_id, name in self.model.names.items())
        data_yaml.write_text(f"path: {TRAINING_DIR}\ntrain: images\nval: images\nnames:\n{names}\n")
        return data_yaml

    def _fine_tune(self) -> None:
        try:
            data_yaml = self._write_data_yaml()
            model = YOLO(self.model_path)
            model.train(
                data=str(data_yaml),
                epochs=FINE_TUNE_EPOCHS,
                imgsz=640,
                device=self.device,
                project=str(MODELS_DIR / "runs"),
                name="allwins_ft",
                exist_ok=True,
                verbose=False,
            )
            MODELS_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(model.trainer.best, FINE_TUNED_WEIGHTS)
            self.model = YOLO(str(FINE_TUNED_WEIGHTS))
            self.model_path = str(FINE_TUNED_WEIGHTS)
            log.info("Fine-tuned weights saved to %s and reloaded", FINE_TUNED_WEIGHTS)
        except Exception as e:
            log.warning("Fine-tune failed: %s", e)
        finally:
            self._tuning = False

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
