"""Fast screen capture built on mss.

Frames are returned as contiguous BGR ``numpy.ndarray`` objects, ready for
OpenCV and YOLO. mss delivers BGRA buffers; dropping the alpha channel is a
slice, so no colour conversion or PIL round-trip is needed.

Region coordinates are absolute desktop pixels (the same coordinate space mss
uses), so they work on multi-monitor setups.
"""

from __future__ import annotations

import threading
from typing import Optional, Tuple

import mss
import numpy as np

Region = Tuple[int, int, int, int]  # (x, y, width, height)


class ScreenCapture:
    """Grab frames from the primary monitor or an arbitrary screen region."""

    # mss exposes monitors[0] as the union of all monitors and monitors[1] as
    # the primary display.
    _PRIMARY_MONITOR_INDEX = 1

    def __init__(self) -> None:
        self._sct = mss.mss()
        self._lock = threading.Lock()
        self._monitor = self._sct.monitors[self._PRIMARY_MONITOR_INDEX]

    def __enter__(self) -> "ScreenCapture":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        """Release the underlying mss handle."""
        self._sct.close()

    def get_screen_size(self) -> Tuple[int, int]:
        """Return ``(width, height)`` of the primary monitor."""
        return int(self._monitor["width"]), int(self._monitor["height"])

    def capture(self, region: Optional[Region] = None) -> np.ndarray:
        """Capture ``region`` as a BGR array, or the full primary monitor if None."""
        if region is None:
            return self._grab(self._monitor)
        x, y, w, h = region
        return self.capture_region(x, y, w, h)

    def capture_region(self, x: int, y: int, w: int, h: int) -> np.ndarray:
        """Capture the rectangle at ``(x, y)`` with size ``w`` x ``h`` as BGR."""
        if w <= 0 or h <= 0:
            raise ValueError(f"Region size must be positive, got {w}x{h}")
        return self._grab({"left": int(x), "top": int(y), "width": int(w), "height": int(h)})

    def _grab(self, monitor: dict) -> np.ndarray:
        with self._lock:
            shot = self._sct.grab(monitor)
        bgra = np.asarray(shot)  # (h, w, 4), BGRA
        # Slice off alpha and copy so the array is contiguous for OpenCV/YOLO.
        return np.ascontiguousarray(bgra[:, :, :3])
