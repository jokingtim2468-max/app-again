"""
Logitech G Pro mouse integration.
Tries Logitech GHUB LUA bridge first, falls back to raw Win32/uinput.
"""
import platform
import ctypes
import logging
from mouse.humanizer import move_mouse_humanized

logger = logging.getLogger("gta_vision.mouse")

IS_WINDOWS = platform.system() == "Windows"

# Attempt Logitech GHUB bridge (logitech_ghub Python package)
_logitech_available = False
if IS_WINDOWS:
    try:
        import logitech_ghub as logi
        logi.mouse_move(0, 0, True)  # test call
        _logitech_available = True
        logger.info("Logitech GHUB driver active — using hardware mouse injection")
    except Exception:
        logger.info("Logitech GHUB not found — falling back to Win32 SendInput")


def move(
    dx: float,
    dy: float,
    humanization: float = 0.5,
    smoothing: int = 8,
    use_logitech: bool = True,
):
    """
    Move mouse by relative (dx, dy).
    Prefers Logitech driver injection when available.
    Falls back to humanized Win32/uinput path.
    """
    if abs(dx) < 0.3 and abs(dy) < 0.3:
        return

    if use_logitech and _logitech_available:
        try:
            import logitech_ghub as logi
            logi.mouse_move(int(round(dx)), int(round(dy)), True)
            return
        except Exception as e:
            logger.warning(f"Logitech move failed: {e}, falling back")

    # Humanized fallback
    move_mouse_humanized(dx, dy, humanization=humanization, smoothing=smoothing)
