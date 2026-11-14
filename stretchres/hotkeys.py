"""Global hotkeys (Windows): Ctrl+Alt+F9 toggle stretch, Ctrl+Alt+F10 emergency revert."""
import logging
import sys
import threading

log = logging.getLogger("stretchres.hotkeys")

MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x1, 0x2, 0x4000
VK_F9, VK_F10 = 0x78, 0x79
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012


class Hotkeys:
    def __init__(self, on_toggle, on_revert):
        self.on_toggle, self.on_revert = on_toggle, on_revert
        self._tid = None
        self._thread = None

    def start(self):
        if sys.platform != "win32":
            return False
        self._thread = threading.Thread(target=self._run, name="hotkeys", daemon=True)
        self._thread.start()
        return True

    def _run(self):
        import ctypes
        from ctypes import wintypes
        u32, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
        self._tid = k32.GetCurrentThreadId()
        ok1 = u32.RegisterHotKey(None, 1, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, VK_F9)
        ok2 = u32.RegisterHotKey(None, 2, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, VK_F10)
        log.info("Hotkeys registered: Ctrl+Alt+F9=%s Ctrl+Alt+F10=%s", bool(ok1), bool(ok2))
        msg = wintypes.MSG()
        while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                try:
                    (self.on_toggle if msg.wParam == 1 else self.on_revert)()
                except Exception:
                    log.exception("Hotkey handler failed")
        u32.UnregisterHotKey(None, 1)
        u32.UnregisterHotKey(None, 2)

    def stop(self):
        if self._tid and sys.platform == "win32":
            import ctypes
            ctypes.WinDLL("user32").PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
