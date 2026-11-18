"""
ml_detector.py — YOLOv8n person detection with appearance re-ranking.

Pipeline:
  1. BGRA frame → RGB, letterboxed to 640×640
  2. YOLOv8n ONNX inference on CPU (ONNX Runtime, no ultralytics)
  3. Keep class 0 (person) anchors with score > 0.25
  4. Non-max suppression (IoU 0.45)
  5. For each person box, compare its HSV histogram against histograms
     built from the reference character images in training_data/
  6. Blend the YOLO score with the appearance similarity; boxes whose
     similarity clears MATCH_THRESHOLD are labelled "enemy"
  7. Map boxes back to absolute screen coordinates using `region`

The model is downloaded on first load() to models/yolov8n.onnx.
"""

import logging
import ssl
import time
import urllib.request
from pathlib import Path

import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None  # Checked at load()

try:
    import onnxruntime as ort
except ImportError:
    ort = None  # Checked at load()

from vision import BaseDetector, Detection

logger = logging.getLogger(__name__)

# ============================================================ paths / model
ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL_PATH = ROOT / "models" / "yolov8n.onnx"
PT_URL = "https://github.com/ultralytics/assets/releases/download/v8.2.0/yolov8n.pt"
CA_BUNDLE = Path("/root/.ccr/ca-bundle.crt")
MIN_MODEL_BYTES = 1_000_000  # guards against saving an HTML/"Not Found" body

TRAINING_DIR = ROOT / "training_data"
REFERENCE_IMAGES = ["front.webp", "right_side.webp", "back.png", "left_side.webp"]

# ============================================================ tuning
INPUT_SIZE = 640
PERSON_CLASS_ID = 0          # COCO "person"
CONF_THRESHOLD = 0.25        # person score floor
NMS_IOU_THRESHOLD = 0.45

# Appearance re-ranking. Histogram similarity is in [0, 1].
# Values are untuned starting points; calibrate against real gameplay frames.
APPEARANCE_WEIGHT = 0.3      # share of the final score from appearance
MATCH_THRESHOLD = 0.35       # similarity at/above this is labelled "enemy"
HIST_BINS = (18, 8)          # H, S bins
REF_CROP_FRAC = 0.6          # keep the central 60% of each image/box (less background)
MIN_BOX_PX = 8               # ignore boxes smaller than this after mapping back


# ============================================================ helpers
def _fetch(url: str, dest: Path) -> None:
    """Download a file. Uses HTTPS_PROXY and the proxy CA bundle when present."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if CA_BUNDLE.exists():
        ctx = ssl.create_default_context(cafile=str(CA_BUNDLE))
    else:
        ctx = ssl.create_default_context()

    tmp = dest.with_name(dest.name + ".part")
    logger.info("Downloading %s → %s", url, dest)
    req = urllib.request.Request(url, headers={"User-Agent": "nevermiss-ml-detector"})
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=120) as resp, open(tmp, "wb") as f:
            while True:
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                f.write(chunk)
        if tmp.stat().st_size < MIN_MODEL_BYTES:
            raise RuntimeError(f"download too small ({tmp.stat().st_size} bytes)")
        tmp.replace(dest)
    finally:
        if tmp.exists():
            tmp.unlink()
    logger.info("Downloaded (%.1f MB)", dest.stat().st_size / 1e6)


def _ensure_onnx(onnx_path: Path) -> None:
    """Get the ONNX model: download .pt and export if needed."""
    if onnx_path.exists():
        return
    onnx_path.parent.mkdir(parents=True, exist_ok=True)
    pt_path = onnx_path.with_suffix(".pt")
    if not pt_path.exists():
        _fetch(PT_URL, pt_path)
    logger.info("Exporting %s → ONNX …", pt_path.name)
    try:
        from ultralytics import YOLO
        model = YOLO(str(pt_path))
        model.export(format="onnx", imgsz=INPUT_SIZE, simplify=True)
        exported = pt_path.with_suffix(".onnx")
        if exported != onnx_path:
            exported.rename(onnx_path)
    except ImportError:
        raise RuntimeError(
            "ultralytics is needed for one-time ONNX export — "
            "run: pip install ultralytics"
        )
    finally:
        if pt_path.exists():
            pt_path.unlink()
    logger.info("ONNX model ready (%.1f MB)", onnx_path.stat().st_size / 1e6)


def _central_crop(img: np.ndarray, frac: float = REF_CROP_FRAC) -> np.ndarray:
    h, w = img.shape[:2]
    dh, dw = int(h * (1 - frac) / 2), int(w * (1 - frac) / 2)
    crop = img[dh:h - dh, dw:w - dw]
    return crop if crop.size else img


def _hsv_hist(bgr: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, list(HIST_BINS), [0, 180, 0, 256])
    cv2.normalize(hist, hist, 0.0, 1.0, cv2.NORM_MINMAX)
    return hist


def _load_reference_histograms() -> list[np.ndarray]:
    hists: list[np.ndarray] = []
    for name in REFERENCE_IMAGES:
        path = TRAINING_DIR / name
        img = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if img is None:
            logger.warning("Reference image unreadable, skipped: %s", path)
            continue
        hists.append(_hsv_hist(_central_crop(img)))
    return hists


# ============================================================ detector
class MLDetector(BaseDetector):
    """YOLOv8n person detector, re-ranked by reference-image colour histograms."""

    def __init__(self):
        self._session = None
        self._input_name: str | None = None
        self._ref_hists: list[np.ndarray] = []

    # ---------------------------------------------------------- load
    def load(self, model_path: str | None = None) -> None:
        if self._session is not None and model_path is None:
            return  # already loaded (app.py loads once for fallback, VisionEngine loads again)

        if cv2 is None:
            raise RuntimeError("opencv is required for MLDetector — pip install opencv-python-headless")
        if ort is None:
            raise RuntimeError("onnxruntime is required for MLDetector — pip install onnxruntime")

        path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
        _ensure_onnx(path)

        self._session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self._input_name = self._session.get_inputs()[0].name

        self._ref_hists = _load_reference_histograms()
        if self._ref_hists:
            logger.info("MLDetector: %d reference histograms loaded", len(self._ref_hists))
        else:
            logger.warning("MLDetector: no reference images; appearance re-ranking disabled")

        logger.info("MLDetector loaded — YOLOv8n ONNX on CPUExecutionProvider (%s)", path.name)

    # ---------------------------------------------------------- helpers
    @staticmethod
    def _letterbox(rgb: np.ndarray) -> tuple[np.ndarray, float, int, int]:
        """Resize keeping aspect ratio, pad to INPUT_SIZE. Returns blob, scale, pad_x, pad_y."""
        h, w = rgb.shape[:2]
        scale = min(INPUT_SIZE / w, INPUT_SIZE / h)
        nw, nh = int(round(w * scale)), int(round(h * scale))
        resized = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
        canvas = np.full((INPUT_SIZE, INPUT_SIZE, 3), 114, dtype=np.uint8)
        pad_x, pad_y = (INPUT_SIZE - nw) // 2, (INPUT_SIZE - nh) // 2
        canvas[pad_y:pad_y + nh, pad_x:pad_x + nw] = resized
        blob = canvas.transpose(2, 0, 1)[None].astype(np.float32) * (1.0 / 255.0)
        return blob, scale, pad_x, pad_y

    def _appearance(self, frame_bgr: np.ndarray, x1: int, y1: int, x2: int, y2: int) -> float:
        """Best correlation between this box's histogram and any reference view, clamped to [0, 1]."""
        if not self._ref_hists:
            return 0.0
        crop = frame_bgr[y1:y2, x1:x2]
        if crop.size == 0:
            return 0.0
        hist = _hsv_hist(_central_crop(crop))
        best = max(cv2.compareHist(hist, ref, cv2.HISTCMP_CORREL) for ref in self._ref_hists)
        return float(min(max(best, 0.0), 1.0))

    # ---------------------------------------------------------- detect
    def detect(
        self,
        frame_bgra: np.ndarray,
        region: tuple[int, int, int, int],
    ) -> list[Detection]:
        if self._session is None or frame_bgra.size == 0:
            return []

        t0 = time.perf_counter()
        left, top, _, _ = region
        fh, fw = frame_bgra.shape[:2]

        rgb = cv2.cvtColor(frame_bgra, cv2.COLOR_BGRA2RGB)
        blob, scale, pad_x, pad_y = self._letterbox(rgb)

        # Output (1, 84, 8400): 4 box coords + 80 class scores per anchor
        out = self._session.run(None, {self._input_name: blob})[0]
        preds = out[0].T  # (8400, 84)

        person_scores = preds[:, 4 + PERSON_CLASS_ID]
        keep = person_scores > CONF_THRESHOLD
        if not keep.any():
            return []
        preds = preds[keep]
        scores = person_scores[keep]

        # xywh (model input space) → xyxy
        cx, cy, bw, bh = preds[:, 0], preds[:, 1], preds[:, 2], preds[:, 3]
        boxes_xywh = np.stack([cx - bw / 2, cy - bh / 2, bw, bh], axis=1)

        idx = cv2.dnn.NMSBoxes(
            boxes_xywh.tolist(), scores.tolist(), CONF_THRESHOLD, NMS_IOU_THRESHOLD,
        )
        idx = np.asarray(idx).reshape(-1)
        if idx.size == 0:
            return []

        # Map back to frame pixels: undo padding, then undo scale
        bx = boxes_xywh[idx]
        x1 = (bx[:, 0] - pad_x) / scale
        y1 = (bx[:, 1] - pad_y) / scale
        x2 = (bx[:, 0] + bx[:, 2] - pad_x) / scale
        y2 = (bx[:, 1] + bx[:, 3] - pad_y) / scale
        x1 = np.clip(x1, 0, fw); x2 = np.clip(x2, 0, fw)
        y1 = np.clip(y1, 0, fh); y2 = np.clip(y2, 0, fh)

        frame_bgr = cv2.cvtColor(frame_bgra, cv2.COLOR_BGRA2BGR)
        detections: list[Detection] = []
        for i, yolo_conf in enumerate(scores[idx]):
            ix1, iy1, ix2, iy2 = int(x1[i]), int(y1[i]), int(x2[i]), int(y2[i])
            bw_px, bh_px = ix2 - ix1, iy2 - iy1
            if bw_px < MIN_BOX_PX or bh_px < MIN_BOX_PX:
                continue

            sim = self._appearance(frame_bgr, ix1, iy1, ix2, iy2)
            confidence = (1.0 - APPEARANCE_WEIGHT) * float(yolo_conf) + APPEARANCE_WEIGHT * sim
            is_character = sim >= MATCH_THRESHOLD

            detections.append(Detection(
                x=left + (ix1 + ix2) // 2,
                y=top + (iy1 + iy2) // 2,
                w=bw_px,
                h=bh_px,
                confidence=round(confidence, 4),
                label="enemy" if is_character else "person",
            ))

        # Best blended score first: input_exec targets detections[0]
        detections.sort(key=lambda d: d.confidence, reverse=True)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        logger.debug("MLDetector: %d person boxes, %.1f ms", len(detections), elapsed_ms)
        return detections
