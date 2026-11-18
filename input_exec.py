"""
input_exec.py — Input execution pipeline.

Reads tracking vectors from the vision engine and moves the cursor
using Windows ctypes SendInput.  Supports hold and toggle activation
modes driven by the configured keybind.

On non-Windows platforms, the module exposes the same API but logs
instead of moving the mouse — so you can develop/test on Linux/macOS.
"""

import ctypes
import ctypes.wintypes
import logging
import sys
import threading
import time

from motion_sim import HumanMotionSim

logger = logging.getLogger(__name__)

IS_WINDOWS = sys.platform == "win32"

# ------------------------------------------------------------- Win32 structs
if IS_WINDOWS:
    MOUSEEVENTF_MOVE = 0x0001

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", ctypes.wintypes.LONG),
            ("dy", ctypes.wintypes.LONG),
            ("mouseData", ctypes.wintypes.DWORD),
            ("dwFlags", ctypes.wintypes.DWORD),
            ("time", ctypes.wintypes.DWORD),
            ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
        ]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [
            ("type", ctypes.wintypes.DWORD),
            ("union", INPUT_UNION),
        ]

    INPUT_MOUSE = 0
    SendInput = ctypes.windll.user32.SendInput
    GetCursorPos = ctypes.windll.user32.GetCursorPos

    def _get_cursor() -> tuple[int, int]:
        pt = ctypes.wintypes.POINT()
        GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y

    def _move_relative(dx: int, dy: int) -> None:
        mi = MOUSEINPUT(
            dx=dx, dy=dy, mouseData=0,
            dwFlags=MOUSEEVENTF_MOVE, time=0,
            dwExtraInfo=ctypes.pointer(ctypes.c_ulong(0)),
        )
        inp = INPUT(type=INPUT_MOUSE, union=INPUT_UNION(mi=mi))
        SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))

else:
    def _get_cursor() -> tuple[int, int]:
        return 0, 0

    def _move_relative(dx: int, dy: int) -> None:
        logger.debug("move_relative(dx=%d, dy=%d) [stub — not Windows]", dx, dy)


# --------------------------------------------------------------- key mapping
# Maps our config key names → virtual-key codes (Windows) for state polling.
VK_MAP: dict[str, int] = {
    "MOUSE 1": 0x01,       # VK_LBUTTON
    "MOUSE 2": 0x02,       # VK_RBUTTON
    "MOUSE 3": 0x04,       # VK_MBUTTON
    "MOUSE 4": 0x05,       # VK_XBUTTON1
    "MOUSE 5": 0x06,       # VK_XBUTTON2
    "SHIFT":   0x10,
    "SHIFTLEFT": 0xA0,
    "SHIFTRIGHT": 0xA1,
    "CONTROL": 0x11,
    "ALT":     0x12,
    "CAPSLOCK": 0x14,
}
# A..Z, 0..9
for c in range(65, 91):
    VK_MAP[chr(c)] = c
for c in range(48, 58):
    VK_MAP[str(c - 48)] = c
# F1..F12
for i in range(1, 13):
    VK_MAP[f"F{i}"] = 0x6F + i


def _is_key_down(key_name: str) -> bool:
    """Check if the configured key is currently held."""
    if not IS_WINDOWS:
        return False
    vk = VK_MAP.get(key_name.upper())
    if vk is None:
        return False
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


# -------------------------------------------------------------- input engine
class InputEngine:
    """
    Reads the latest tracking vector from VisionEngine and applies
    cursor adjustments via SendInput at a configurable pull strength.
    """

    def __init__(self, vision_engine, config_getter):
        """
        Parameters
        ----------
        vision_engine : VisionEngine
            Source of tracking targets.
        config_getter : callable
            Returns the active profile dict each tick.
        """
        self._vision = vision_engine
        self._config = config_getter
        self._thread: threading.Thread | None = None
        self._running = threading.Event()
        self._toggled = False          # for toggle mode
        self._motion = HumanMotionSim()

    def start(self) -> None:
        self._running.set()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="input-loop")
        self._thread.start()
        logger.info("Input engine started")

    def stop(self) -> None:
        self._running.clear()
        if self._thread:
            self._thread.join(timeout=2.0)
        logger.info("Input engine stopped")

    # ------------------------------------------------------------- loop
    def _loop(self) -> None:
        prev_key_state = False

        while self._running.is_set():
            cfg = self._config()
            enabled = cfg.get("enabled", False)
            key_name = cfg.get("toggle_key", "MOUSE 2")
            mode = cfg.get("toggle_mode", "hold")
            strength = float(cfg.get("pull_strength", 0.55))

            key_down = _is_key_down(key_name)

            # Activation logic
            if mode == "hold":
                active = enabled and key_down
            else:  # toggle
                if key_down and not prev_key_state:
                    self._toggled = not self._toggled
                active = enabled and self._toggled
            prev_key_state = key_down

            if active:
                result = self._vision.latest_result
                if result.detections:
                    target = result.detections[0]  # closest / highest conf
                    cx, cy = _get_cursor()
                    dx = target.x - cx
                    dy = target.y - cy

                    # Apply pull strength (0..1 lerp factor)
                    raw_dx = dx * strength
                    raw_dy = dy * strength

                    # Run through human motion simulation
                    move_x, move_y = self._motion.process(
                        raw_dx, raw_dy, cx, cy, cfg
                    )

                    if move_x != 0 or move_y != 0:
                        _move_relative(move_x, move_y)
                else:
                    # No target — still apply idle hand noise for realism
                    intensity = float(cfg.get("humanize_intensity", 0.6))
                    if intensity > 0:
                        cx, cy = _get_cursor()
                        idle_dx, idle_dy = self._motion.process(
                            0, 0, cx, cy, cfg
                        )
                        if idle_dx != 0 or idle_dy != 0:
                            _move_relative(idle_dx, idle_dy)

            time.sleep(1.0 / 240.0)   # ~240 Hz tick
