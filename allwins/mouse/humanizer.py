"""
Humanized mouse movement with Bezier curves and jitter.
Outputs raw Win32 SendInput on Windows, uinput on Linux.
"""
import math
import random
import time
import platform

IS_WINDOWS = platform.system() == "Windows"

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", ctypes.c_long),
            ("dy", ctypes.c_long),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
        ]

    class INPUT(ctypes.Structure):
        class _INPUT(ctypes.Union):
            _fields_ = [("mi", MOUSEINPUT)]
        _anonymous_ = ("_input",)
        _fields_ = [("type", wintypes.DWORD), ("_input", _INPUT)]

    MOUSEEVENTF_MOVE = 0x0001
    INPUT_MOUSE = 0

    def _send_raw_mouse(dx: int, dy: int):
        inp = INPUT(type=INPUT_MOUSE)
        inp.mi.dx = dx
        inp.mi.dy = dy
        inp.mi.dwFlags = MOUSEEVENTF_MOVE
        ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

else:
    # Linux: try uinput, fall back to xdotool via subprocess
    try:
        import uinput
        _uinput_device = uinput.Device([uinput.REL_X, uinput.REL_Y])

        def _send_raw_mouse(dx: int, dy: int):
            _uinput_device.emit(uinput.REL_X, dx)
            _uinput_device.emit(uinput.REL_Y, dy)
    except Exception:
        import subprocess

        def _send_raw_mouse(dx: int, dy: int):
            subprocess.run(
                ["xdotool", "mousemove_relative", "--", str(dx), str(dy)],
                capture_output=True,
            )


def _bezier(t: float, p0, p1, p2, p3) -> tuple:
    """Cubic Bezier interpolation."""
    u = 1 - t
    x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
    y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
    return x, y


def move_mouse_humanized(
    dx_total: float,
    dy_total: float,
    humanization: float = 0.5,
    smoothing: int = 8,
):
    """
    Move mouse by (dx_total, dy_total) pixels using humanized Bezier motion.

    Args:
        dx_total: X delta in pixels
        dy_total: Y delta in pixels
        humanization: 0.0 = robotic straight line, 1.0 = max wobble/jitter
        smoothing: number of sub-steps (higher = smoother but slower)
    """
    if abs(dx_total) < 0.5 and abs(dy_total) < 0.5:
        return

    # Clamp large sudden jumps (anti-snap protection)
    max_step = 80
    dist = math.sqrt(dx_total**2 + dy_total**2)
    if dist > max_step:
        scale = max_step / dist
        dx_total *= scale
        dy_total *= scale

    # Control points for Bezier curve with humanization jitter
    jitter = humanization * 15.0
    p0 = (0.0, 0.0)
    p3 = (dx_total, dy_total)
    p1 = (
        dx_total * 0.25 + random.uniform(-jitter, jitter),
        dy_total * 0.25 + random.uniform(-jitter, jitter),
    )
    p2 = (
        dx_total * 0.75 + random.uniform(-jitter, jitter),
        dy_total * 0.75 + random.uniform(-jitter, jitter),
    )

    steps = max(2, smoothing)
    prev_x, prev_y = 0.0, 0.0
    accumulated_x, accumulated_y = 0.0, 0.0

    for i in range(1, steps + 1):
        t = i / steps
        cx, cy = _bezier(t, p0, p1, p2, p3)
        step_dx = cx - prev_x
        step_dy = cy - prev_y
        prev_x, prev_y = cx, cy

        # Sub-pixel accumulation to avoid rounding drift
        accumulated_x += step_dx
        accumulated_y += step_dy
        int_dx = int(accumulated_x)
        int_dy = int(accumulated_y)
        accumulated_x -= int_dx
        accumulated_y -= int_dy

        if int_dx != 0 or int_dy != 0:
            _send_raw_mouse(int_dx, int_dy)

        # Micro-delay between steps
        if humanization > 0.1 and i < steps:
            delay = (humanization * 0.003) + random.uniform(0, humanization * 0.002)
            time.sleep(delay)

    # Flush any remaining sub-pixel accumulation
    final_dx = int(round(accumulated_x))
    final_dy = int(round(accumulated_y))
    if final_dx != 0 or final_dy != 0:
        _send_raw_mouse(final_dx, final_dy)
