"""
vision.py — Real-time screen capture and detection loop.

Captures a square region (FOV radius) centered on the viewport using mss,
runs frames through a pluggable detection backend, and outputs target
coordinates as tracking vectors for the input pipeline.
"""

import time
import threading
import logging
from dataclasses import dataclass, field

import numpy as np

try:
    import mss
    import mss.tools
except ImportError:
    mss = None  # Deferred — checked at start()

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------- types
@dataclass
class Detection:
    """A single detected target in screen-space."""
    x: int          # center x (screen coords)
    y: int          # center y (screen coords)
    w: int          # bbox width
    h: int          # bbox height
    confidence: float = 0.0
    label: str = ""


@dataclass
class FrameResult:
    """Output of one capture+detect cycle."""
    detections: list[Detection] = field(default_factory=list)
    frame_time_ms: float = 0.0
    capture_region: tuple[int, int, int, int] = (0, 0, 0, 0)  # left, top, w, h


# -------------------------------------------------------------- base detector
class BaseDetector:
    """
    Abstract detection backend.

    Subclass this and implement `detect(frame_bgra, region)` when you
    integrate a trained model (ONNX, TensorRT, etc.).  The placeholder
    below returns an empty list so the capture loop runs without a model.
    """

    def load(self, model_path: str | None = None) -> None:
        """Load model weights.  Called once at startup."""
        logger.info("BaseDetector.load() — no model loaded (placeholder)")

    def detect(self, frame_bgra: np.ndarray, region: tuple[int, int, int, int]) -> list[Detection]:
        """
        Run inference on a captured frame.

        Parameters
        ----------
        frame_bgra : np.ndarray
            Raw BGRA frame from mss, shape (H, W, 4).
        region : tuple
            (left, top, width, height) of the captured region in screen space.

        Returns
        -------
        list[Detection]
            Detected targets in absolute screen coordinates.
        """
        return []


# ------------------------------------------------------------- vision engine
class VisionEngine:
    """
    High-speed capture → detect loop running on its own thread.

    Usage::

        engine = VisionEngine(config_manager)
        engine.start()
        ...
        result = engine.latest_result  # lock-free read of last frame
        engine.stop()
    """

    def __init__(self, config_getter, detector: BaseDetector | None = None):
        """
        Parameters
        ----------
        config_getter : callable
            Returns the active profile dict.  Called every frame so slider
            changes take effect immediately.
        detector : BaseDetector, optional
            Pluggable detection backend.  Defaults to the no-op placeholder.
        """
        self._config = config_getter
        self._detector = detector or BaseDetector()
        self._thread: threading.Thread | None = None
        self._running = threading.Event()
        self._result_lock = threading.Lock()
        self._latest: FrameResult = FrameResult()
        self._fps: float = 0.0

    # ---------------------------------------------------------- public API
    def start(self) -> None:
        if mss is None:
            raise RuntimeError("mss is not installed — run `pip install mss`")
        self._detector.load()
        self._running.set()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="vision-loop")
        self._thread.start()
        logger.info("Vision engine started")

    def stop(self) -> None:
        self._running.clear()
        if self._thread:
            self._thread.join(timeout=2.0)
        logger.info("Vision engine stopped")

    @property
    def latest_result(self) -> FrameResult:
        with self._result_lock:
            return self._latest

    @property
    def fps(self) -> float:
        return self._fps

    # -------------------------------------------------------- capture loop
    def _loop(self) -> None:
        with mss.mss() as sct:
            monitor = sct.monitors[0]  # virtual screen (all monitors)
            screen_w = monitor["width"]
            screen_h = monitor["height"]

            while self._running.is_set():
                t0 = time.perf_counter()
                cfg = self._config()

                fov = int(cfg.get("fov_radius", 320))
                half = fov // 2

                # Center of viewport (primary monitor center)
                cx = screen_w // 2
                cy = screen_h // 2

                left = max(cx - half, 0)
                top = max(cy - half, 0)
                right = min(cx + half, screen_w)
                bottom = min(cy + half, screen_h)
                region = {"left": left, "top": top, "width": right - left, "height": bottom - top}

                # Capture
                shot = sct.grab(region)
                frame = np.asarray(shot)  # BGRA uint8

                # Detect
                abs_region = (left, top, right - left, bottom - top)
                detections = self._detector.detect(frame, abs_region)

                elapsed = (time.perf_counter() - t0) * 1000.0
                self._fps = 1000.0 / max(elapsed, 0.01)

                result = FrameResult(
                    detections=detections,
                    frame_time_ms=elapsed,
                    capture_region=abs_region,
                )
                with self._result_lock:
                    self._latest = result

                # Yield to avoid pegging a core at 100 %
                sleep_target = max(0.0, (1.0 / 240.0) - elapsed / 1000.0)
                time.sleep(sleep_target)
