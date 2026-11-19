"""
Global key/mouse-button listener for BestAim activation.
Uses pynput so it captures input even when the game window has focus.
Falls back gracefully if pynput is not installed.
"""
from __future__ import annotations

import logging
from typing import Callable, Optional

logger = logging.getLogger(__name__)

_MOUSE_NAMES = {"LMB", "RMB", "MMB", "MB4", "MB5"}


class ActivationListener:
    """
    Runs two pynput listeners (keyboard + mouse) in daemon threads.
    Calls on_press / on_release when the currently bound key fires.
    Thread-safe: set_bound_key() can be called at any time.
    """

    def __init__(self, on_press: Callable[[], None], on_release: Callable[[], None]):
        self._on_press   = on_press
        self._on_release = on_release
        self._bound      = "RMB"
        self._kb_listener  = None
        self._ms_listener  = None
        self._available    = False

    # ------------------------------------------------------------------ public
    def set_bound_key(self, key_name: str) -> None:
        self._bound = key_name.upper().strip()

    def start(self) -> None:
        try:
            from pynput import keyboard, mouse  # noqa: F401
            self._available = True
        except ImportError:
            logger.warning(
                "pynput not installed — activation key will not work. "
                "Run: pip install pynput"
            )
            return

        self._start_mouse_listener()
        self._start_keyboard_listener()
        logger.info("ActivationListener started (bound: %s)", self._bound)

    def stop(self) -> None:
        for lst in (self._kb_listener, self._ms_listener):
            try:
                if lst is not None:
                    lst.stop()
            except Exception:
                pass

    def is_available(self) -> bool:
        return self._available

    # ------------------------------------------------------------------ mouse
    def _mouse_matches(self, button) -> bool:
        from pynput.mouse import Button
        mapping = {
            "LMB": Button.left,
            "RMB": Button.right,
            "MMB": Button.middle,
        }
        return button == mapping.get(self._bound)

    def _start_mouse_listener(self) -> None:
        from pynput import mouse

        def on_click(x, y, button, pressed):
            if self._bound in _MOUSE_NAMES and self._mouse_matches(button):
                if pressed:
                    self._on_press()
                else:
                    self._on_release()

        self._ms_listener = mouse.Listener(on_click=on_click)
        self._ms_listener.daemon = True
        self._ms_listener.start()

    # ------------------------------------------------------------------ keyboard
    def _start_keyboard_listener(self) -> None:
        from pynput import keyboard

        _SPECIAL: dict = {
            "SPACE":  keyboard.Key.space,
            "CTRL":   keyboard.Key.ctrl,
            "LCTRL":  keyboard.Key.ctrl_l,
            "RCTRL":  keyboard.Key.ctrl_r,
            "SHIFT":  keyboard.Key.shift,
            "LSHIFT": keyboard.Key.shift_l,
            "RSHIFT": keyboard.Key.shift_r,
            "ALT":    keyboard.Key.alt,
            "LALT":   keyboard.Key.alt_l,
            "RALT":   keyboard.Key.alt_r,
            "TAB":    keyboard.Key.tab,
            "ENTER":  keyboard.Key.enter,
            "ESC":    keyboard.Key.esc,
            "BKSP":   keyboard.Key.backspace,
            "↑":      keyboard.Key.up,
            "↓":      keyboard.Key.down,
            "←":      keyboard.Key.left,
            "→":      keyboard.Key.right,
            "F1":  keyboard.Key.f1,  "F2":  keyboard.Key.f2,
            "F3":  keyboard.Key.f3,  "F4":  keyboard.Key.f4,
            "F5":  keyboard.Key.f5,  "F6":  keyboard.Key.f6,
            "F7":  keyboard.Key.f7,  "F8":  keyboard.Key.f8,
            "F9":  keyboard.Key.f9,  "F10": keyboard.Key.f10,
            "F11": keyboard.Key.f11, "F12": keyboard.Key.f12,
        }

        def _matches(key) -> bool:
            bound = self._bound
            if bound in _MOUSE_NAMES:
                return False  # handled by mouse listener
            if bound in _SPECIAL:
                return key == _SPECIAL[bound]
            try:
                return key.char.upper() == bound
            except AttributeError:
                return False

        def on_press(key):
            try:
                if _matches(key):
                    self._on_press()
            except Exception:
                pass

        def on_release(key):
            try:
                if _matches(key):
                    self._on_release()
            except Exception:
                pass

        self._kb_listener = keyboard.Listener(
            on_press=on_press, on_release=on_release,
        )
        self._kb_listener.daemon = True
        self._kb_listener.start()
