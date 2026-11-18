"""
overlay_host.py — Native overlay window that hosts the HUD settings panel.

Shows/hides on a configurable hotkey (default: Right Shift).
Hidden from Alt+Tab and taskbar using tool window flags.
Embeds menu/menu.html via QWebEngineView.

Usage:
    python overlay_host.py                    # start hidden, hotkey toggles it
    python overlay_host.py --show             # start visible
    python overlay_host.py --attach "Title"   # dock beside a window whose title contains "Title"
    python overlay_host.py --set-hotkey F8    # store menu_hotkey in the active profile and exit

Hotkey:
    The name comes from config.json -> active profile -> "menu_hotkey" (default "RShift").
    Windows polls GetAsyncKeyState; Linux polls key state maintained by a pynput listener
    (needs an X11 session, or XWayland). The poll loop runs at 60 Hz and fires on key-down
    edges only, so holding the key does not flicker the overlay.

Closing:
    Escape, the header close button, or the hotkey again hides the overlay.
    The app only exits from the system tray menu ("Quit") or Ctrl+C in the terminal.
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
IS_LINUX = sys.platform.startswith("linux")

ROOT = Path(__file__).resolve().parent
MENU_HTML = ROOT / "menu" / "menu.html"
DEFAULT_HOTKEY = "RShift"

log = logging.getLogger("overlay_host")

# Chromium refuses to start as root unless --no-sandbox is passed. This has to be
# set before QtWebEngine initialises, so it lives at module level.
if IS_LINUX and hasattr(os, "geteuid") and os.geteuid() == 0:
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")

if IS_WINDOWS:
    import ctypes
    import ctypes.wintypes

try:
    from PyQt6.QtCore import (
        QEasingCurve,
        QEvent,
        QObject,
        QPoint,
        QPropertyAnimation,
        QRect,
        Qt,
        QTimer,
        QUrl,
        pyqtSignal,
    )
    from PyQt6.QtGui import QColor
    from PyQt6.QtWidgets import (
        QApplication,
        QFrame,
        QHBoxLayout,
        QLabel,
        QMenu,
        QPushButton,
        QStyle,
        QSystemTrayIcon,
        QVBoxLayout,
        QWidget,
    )
    from PyQt6.QtWebEngineWidgets import QWebEngineView

    HAS_QT = True
    _QT_IMPORT_ERROR: Exception | None = None
except ImportError as exc:  # PyQt6 or PyQt6-WebEngine missing
    HAS_QT = False
    _QT_IMPORT_ERROR = exc
    # Placeholders so the class bodies below still define; main() prints the install hint.
    QObject = QFrame = QWidget = object  # type: ignore[misc,assignment]

    def pyqtSignal(*_args, **_kwargs):  # type: ignore[no-redef]
        return None

try:
    from config_manager import ConfigManager
except ImportError as exc:  # pragma: no cover - config_manager.py ships with the repo
    ConfigManager = None  # type: ignore[assignment]
    _CONFIG_IMPORT_ERROR = exc


# ---------------------------------------------------------------------------
# Hotkey tables
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class HotkeySpec:
    name: str
    win_vk: int                 # Windows virtual-key code
    linux_tokens: tuple[str, ...]  # pynput Key.<name> or single character, lowercased


# Names are matched case-insensitively. Aliases mirror input_exec.py ("SHIFTRIGHT").
_NAMED_KEYS: dict[str, tuple[int, tuple[str, ...]]] = {
    "RSHIFT": (0xA1, ("shift_r",)),
    "SHIFTRIGHT": (0xA1, ("shift_r",)),
    "LSHIFT": (0xA0, ("shift_l",)),
    "SHIFTLEFT": (0xA0, ("shift_l",)),
    "RCTRL": (0xA3, ("ctrl_r",)),
    "LCTRL": (0xA2, ("ctrl_l",)),
    "RALT": (0xA5, ("alt_r", "alt_gr")),
    "LALT": (0xA4, ("alt_l",)),
    "ESCAPE": (0x1B, ("esc",)),
    "ESC": (0x1B, ("esc",)),
    "TAB": (0x09, ("tab",)),
    "SPACE": (0x20, ("space",)),
    "INSERT": (0x2D, ("insert",)),
    "DELETE": (0x2E, ("delete",)),
    "HOME": (0x24, ("home",)),
    "END": (0x23, ("end",)),
    "PAGEUP": (0x21, ("page_up",)),
    "PAGEDOWN": (0x22, ("page_down",)),
}


# Display names written to config.json (so --set-hotkey stores "RShift", not "RSHIFT").
_PRETTY = {
    "RSHIFT": "RShift", "SHIFTRIGHT": "RShift",
    "LSHIFT": "LShift", "SHIFTLEFT": "LShift",
    "RCTRL": "RCtrl", "LCTRL": "LCtrl", "RALT": "RAlt", "LALT": "LAlt",
    "ESCAPE": "Escape", "ESC": "Escape",
    "PAGEUP": "PageUp", "PAGEDOWN": "PageDown",
}


def _build_hotkey_table() -> dict[str, HotkeySpec]:
    table: dict[str, HotkeySpec] = {}
    for name, (vk, tokens) in _NAMED_KEYS.items():
        table[name] = HotkeySpec(name=_PRETTY.get(name, name.capitalize()), win_vk=vk, linux_tokens=tokens)
    for i in range(1, 13):
        table[f"F{i}"] = HotkeySpec(f"F{i}", 0x6F + i, (f"f{i}",))
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        table[c] = HotkeySpec(c, ord(c), (c.lower(),))
    for d in "0123456789":
        table[d] = HotkeySpec(d, ord(d), (d,))
    return table


HOTKEYS: dict[str, HotkeySpec] = _build_hotkey_table()
ESCAPE_SPEC = HOTKEYS["ESCAPE"]


def resolve_hotkey(name: str | None) -> HotkeySpec | None:
    """Map a config name such as 'RShift' or 'F8' to a spec. None if unknown."""
    if not name:
        return None
    return HOTKEYS.get(name.strip().upper())


# ---------------------------------------------------------------------------
# Key state readers
# ---------------------------------------------------------------------------

class _WinKeyState:
    """Windows: poll GetAsyncKeyState. Works without a window having focus."""

    def __init__(self) -> None:
        self._get_state = ctypes.windll.user32.GetAsyncKeyState

    def is_down(self, spec: HotkeySpec) -> bool:
        return bool(self._get_state(spec.win_vk) & 0x8000)

    def close(self) -> None:
        pass


class _PynputKeyState:
    """Linux: a pynput listener keeps the set of held keys, read at 60 Hz by the poller."""

    def __init__(self) -> None:
        from pynput import keyboard  # raises if no X display is available

        self._keyboard = keyboard
        self._held: set[str] = set()
        self._lock = threading.Lock()
        self._listener = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self._listener.daemon = True
        self._listener.start()

    def _token(self, key) -> str:
        if isinstance(key, self._keyboard.Key):
            return key.name
        char = getattr(key, "char", None)
        if char:
            return char.lower()
        return f"vk{getattr(key, 'vk', None)}"

    def _on_press(self, key) -> None:
        with self._lock:
            self._held.add(self._token(key))

    def _on_release(self, key) -> None:
        with self._lock:
            self._held.discard(self._token(key))

    def is_down(self, spec: HotkeySpec) -> bool:
        with self._lock:
            return any(tok in self._held for tok in spec.linux_tokens)

    def close(self) -> None:
        self._listener.stop()


# ---------------------------------------------------------------------------
# Hotkey poller (background thread) -> Qt signals (main thread)
# ---------------------------------------------------------------------------

class HotkeySignals(QObject):
    toggle = pyqtSignal()
    escape = pyqtSignal()


class HotkeyController:
    POLL_HZ = 60
    CONFIG_RELOAD_S = 2.0

    def __init__(self, config: "ConfigManager", signals: HotkeySignals) -> None:
        self._config = config
        self._signals = signals
        self._reader = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._spec: HotkeySpec | None = None
        self._warned_name: str | None = None

    # -- lifecycle
    def start(self) -> bool:
        try:
            self._reader = _WinKeyState() if IS_WINDOWS else _PynputKeyState()
        except Exception as exc:
            log.error(
                "Hotkey input unavailable (%s). The overlay can still be shown from the tray menu.",
                exc,
            )
            if IS_LINUX:
                log.error("On Linux the hotkey needs an X11 session (or XWayland) and the pynput package.")
            return False
        self._thread = threading.Thread(target=self._run, name="hotkey-poll", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        if self._reader is not None:
            try:
                self._reader.close()
            except Exception:  # pragma: no cover - best effort on shutdown
                log.debug("Error closing key reader", exc_info=True)

    # -- config
    def _load_spec(self) -> HotkeySpec | None:
        raw = self._config.get("menu_hotkey") or DEFAULT_HOTKEY
        spec = resolve_hotkey(raw)
        if spec is None:
            if raw != self._warned_name:
                log.warning("Unknown menu_hotkey %r; falling back to %s", raw, DEFAULT_HOTKEY)
                self._warned_name = raw
            spec = HOTKEYS[DEFAULT_HOTKEY.upper()]
        elif self._spec is None or spec.name != self._spec.name:
            log.info("Menu hotkey: %s", spec.name)
        return spec

    # -- poll loop
    def _run(self) -> None:
        interval = 1.0 / self.POLL_HZ
        prev_toggle = False
        prev_escape = False
        next_reload = 0.0

        while not self._stop.is_set():
            now = time.monotonic()
            if now >= next_reload:
                new_spec = self._load_spec()
                if self._spec is None or new_spec.name != self._spec.name:
                    prev_toggle = False  # avoid a phantom edge when the key changes
                self._spec = new_spec
                next_reload = now + self.CONFIG_RELOAD_S

            try:
                down = self._reader.is_down(self._spec)
                if down and not prev_toggle:
                    self._signals.toggle.emit()
                prev_toggle = down

                esc = self._reader.is_down(ESCAPE_SPEC)
                if esc and not prev_escape:
                    self._signals.escape.emit()
                prev_escape = esc
            except Exception:
                log.exception("Key poll failed; retrying")

            self._stop.wait(interval)


# ---------------------------------------------------------------------------
# Attach: find a target window and dock the overlay beside it
# ---------------------------------------------------------------------------

class TargetWindowLocator:
    """Returns (x, y, w, h) of the first visible window whose title contains the fragment."""

    def __init__(self) -> None:
        self._warned = False

    def find(self, fragment: str) -> tuple[int, int, int, int] | None:
        if IS_WINDOWS:
            return self._find_windows(fragment)
        if IS_LINUX:
            return self._find_xdotool(fragment)
        return None

    def _find_windows(self, fragment: str) -> tuple[int, int, int, int] | None:
        user32 = ctypes.windll.user32
        needle = fragment.lower()
        found: list[tuple[int, int, int, int]] = []

        EnumProc = ctypes.WINFUNCTYPE(ctypes.wintypes.BOOL, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

        def _cb(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length == 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            if needle in buf.value.lower():
                rect = ctypes.wintypes.RECT()
                if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    found.append((rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top))
                    return False  # stop enumerating
            return True

        callback = EnumProc(_cb)  # keep a reference alive for the synchronous call
        user32.EnumWindows(callback, 0)
        return found[0] if found else None

    def _find_xdotool(self, fragment: str) -> tuple[int, int, int, int] | None:
        try:
            out = subprocess.run(
                ["xdotool", "search", "--onlyvisible", "--name", re.escape(fragment)],
                capture_output=True, text=True, timeout=1.0,
            ).stdout.split()
            if not out:
                return None
            geo = subprocess.run(
                ["xdotool", "getwindowgeometry", "--shell", out[-1]],
                capture_output=True, text=True, timeout=1.0,
            ).stdout
        except FileNotFoundError:
            if not self._warned:
                log.error("--attach on Linux needs xdotool (apt install xdotool)")
                self._warned = True
            return None
        except subprocess.TimeoutExpired:
            return None

        vals = dict(line.split("=", 1) for line in geo.splitlines() if "=" in line)
        try:
            return (int(vals["X"]), int(vals["Y"]), int(vals["WIDTH"]), int(vals["HEIGHT"]))
        except (KeyError, ValueError):
            return None


# ---------------------------------------------------------------------------
# Overlay window
# ---------------------------------------------------------------------------

_QSS = """
#root {
    background: rgba(10, 13, 16, 236);
    border: 1px solid rgba(50, 64, 78, 150);
    border-radius: 16px;
}
#header {
    background: rgba(16, 20, 26, 200);
    border-top-left-radius: 16px;
    border-top-right-radius: 16px;
    border-bottom: 1px solid rgba(50, 64, 78, 120);
}
#title {
    color: #a8b2bc;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#hdr {
    background: transparent;
    color: #a8b2bc;
    border: none;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 13px;
    min-width: 22px;
}
QPushButton#hdr:hover { background: rgba(255, 255, 255, 22); color: #e2e6ea; }
QPushButton#hdr:checked { color: #3dd8c5; }
QPushButton#close:hover { color: #f87171; }
"""


class DragHeader(QFrame):
    """Top 40px bar. Dragging it moves the whole window."""

    def __init__(self, window: "OverlayWindow") -> None:
        super().__init__(window)
        self._window = window
        self._grab: QPoint | None = None
        self.setObjectName("header")
        self.setFixedHeight(OverlayWindow.HEADER_H)

    def mousePressEvent(self, event):  # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            self._grab = event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._grab is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._window.move(event.globalPosition().toPoint() - self._grab)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._grab = None
        super().mouseReleaseEvent(event)


class OverlayWindow(QWidget):
    PANEL_W = 420
    PANEL_H = 700
    HEADER_H = 40
    MARGIN = 16
    DOCK_GAP = 8
    FADE_IN_MS = 150
    FADE_OUT_MS = 100
    ATTACH_POLL_MS = 500

    def __init__(self, config: "ConfigManager", menu_url: QUrl) -> None:
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        super().__init__(None, flags)
        self._config = config
        self._pinned = True          # pinned: stays open when focus moves elsewhere
        self._collapsed = False
        self._hide_pending = False
        self._attach_title: str | None = None
        self._attach_warned = False
        self._last_target_rect: tuple[int, int, int, int] | None = None
        self._locator = TargetWindowLocator()
        self._styled_native = False
        self._was_active = False

        self.setWindowTitle("HUD Settings")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(_QSS)

        # --- layout: root frame -> header + web view
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        root = QFrame(self)
        root.setObjectName("root")
        outer.addWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self._header = DragHeader(self)
        hl = QHBoxLayout(self._header)
        hl.setContentsMargins(14, 0, 8, 0)
        hl.setSpacing(4)

        title = QLabel("HUD Settings")
        title.setObjectName("title")
        hl.addWidget(title)
        hl.addStretch(1)

        self._pin_btn = QPushButton("Pinned")
        self._pin_btn.setObjectName("hdr")
        self._pin_btn.setCheckable(True)
        self._pin_btn.setChecked(True)
        self._pin_btn.setToolTip("Pinned: stays open when you click elsewhere. Unpinned: hides on focus loss.")
        self._pin_btn.toggled.connect(self._on_pin_toggled)
        hl.addWidget(self._pin_btn)

        self._collapse_btn = QPushButton("–")  # en dash as minimize glyph
        self._collapse_btn.setObjectName("hdr")
        self._collapse_btn.setToolTip("Collapse to the title bar")
        self._collapse_btn.clicked.connect(self._toggle_collapsed)
        hl.addWidget(self._collapse_btn)

        self._close_btn = QPushButton("×")  # multiplication sign
        self._close_btn.setObjectName("hdr close")
        self._close_btn.setToolTip("Hide (the app keeps running)")
        self._close_btn.clicked.connect(self.hide_overlay)
        hl.addWidget(self._close_btn)

        root_layout.addWidget(self._header)

        self._web = QWebEngineView(root)
        self._web.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self._web.load(menu_url)
        root_layout.addWidget(self._web, 1)

        # --- fade animation
        self._anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._on_anim_finished)

        # --- attach tracking timer
        self._attach_timer = QTimer(self)
        self._attach_timer.setInterval(self.ATTACH_POLL_MS)
        self._attach_timer.timeout.connect(self._sync_attach)

        self.setWindowOpacity(0.0)
        self.setFixedSize(self.PANEL_W, self._panel_height())
        self.hide()
        log.info("Overlay window created (menu: %s)", menu_url.toLocalFile())

    # ------------------------------------------------------------ geometry
    def _panel_height(self) -> int:
        return self.HEADER_H if self._collapsed else self.PANEL_H

    def _available_geometry(self) -> QRect:
        screen = self.screen() or QApplication.primaryScreen()
        return screen.availableGeometry()

    def _move_to(self, x: int, y: int) -> None:
        self.setFixedSize(self.PANEL_W, self._panel_height())
        avail = self._available_geometry()
        x = max(avail.left(), min(x, avail.right() - self.PANEL_W + 1))
        y = max(avail.top(), min(y, avail.bottom() - self._panel_height() + 1))
        self.move(x, y)

    def _position_default(self) -> None:
        """Right edge of the available screen, vertically centred."""
        avail = self._available_geometry()
        height = min(self.PANEL_H, avail.height() - 2 * self.MARGIN)
        self.setFixedSize(self.PANEL_W, height if not self._collapsed else self.HEADER_H)
        x = avail.right() - self.PANEL_W - self.MARGIN + 1
        y = avail.top() + (avail.height() - self._panel_height()) // 2
        self._move_to(x, y)

    def _toggle_collapsed(self) -> None:
        # Keep the top edge where it is; only the height changes.
        top = self.y()
        self._collapsed = not self._collapsed
        self._web.setVisible(not self._collapsed)
        self._collapse_btn.setText("+" if self._collapsed else "–")
        self._collapse_btn.setToolTip("Expand" if self._collapsed else "Collapse to the title bar")
        self._move_to(self.x(), top)

    # --------------------------------------------------------- pin/focus
    def _on_pin_toggled(self, checked: bool) -> None:
        self._pinned = checked
        self._pin_btn.setText("Pinned" if checked else "Pin")
        log.info("Overlay %s", "pinned" if checked else "unpinned (hides on focus loss)")

    def changeEvent(self, event):  # noqa: N802
        if event.type() == QEvent.Type.ActivationChange and self.isVisible():
            if self.isActiveWindow():
                self._was_active = True
            elif self._was_active and not self._pinned:
                # Only after we have been active once, so a window the OS refused to
                # activate on show does not vanish straight away.
                self._was_active = False
                self.hide_overlay()
        super().changeEvent(event)

    # ---------------------------------------------------------- show/hide
    def _apply_tool_style_windows(self) -> None:
        """Windows only: make sure the native window is not in Alt+Tab or the taskbar."""
        if not IS_WINDOWS or self._styled_native:
            return
        user32 = ctypes.windll.user32
        hwnd = int(self.winId())
        GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = -20, 0x80, 0x40000
        get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
        set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
        style = get_long(hwnd, GWL_EXSTYLE)
        set_long(hwnd, GWL_EXSTYLE, (style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)
        self._styled_native = True

    def show_overlay(self) -> None:
        self._hide_pending = False
        self._anim.stop()
        if not self.isVisible():
            self._position_default_if_unattached()
            self.setWindowOpacity(0.0)
            self._apply_tool_style_windows()
            self.show()
            self.raise_()
            self.activateWindow()
        self._animate_to(1.0, self.FADE_IN_MS)
        log.debug("Overlay shown")

    def hide_overlay(self) -> None:
        if not self.isVisible() or self._hide_pending:
            return
        self._hide_pending = True
        self._animate_to(0.0, self.FADE_OUT_MS)
        log.debug("Overlay hiding")

    def toggle_overlay(self) -> None:
        if self.isVisible() and not self._hide_pending:
            self.hide_overlay()
        else:
            self.show_overlay()

    def on_escape(self) -> None:
        if self.isVisible() and not self._hide_pending:
            self.hide_overlay()

    def _animate_to(self, target: float, duration_ms: int) -> None:
        self._anim.stop()
        self._anim.setDuration(duration_ms)
        self._anim.setStartValue(self.windowOpacity())
        self._anim.setEndValue(target)
        self._anim.start()

    def _on_anim_finished(self) -> None:
        if self._hide_pending:
            self._hide_pending = False
            self.hide()
            self.setWindowOpacity(0.0)

    # ------------------------------------------------------------- attach
    def attach_to_title(self, fragment: str) -> None:
        self._attach_title = fragment
        self._last_target_rect = None
        self._attach_warned = False
        self._sync_attach()
        self._attach_timer.start()
        log.info("Attaching overlay to window titled %r", fragment)

    def _position_default_if_unattached(self) -> None:
        if self._attach_title is None or self._last_target_rect is None:
            self._position_default()

    def _sync_attach(self) -> None:
        if self._attach_title is None:
            return
        rect = self._locator.find(self._attach_title)
        if rect is None:
            if self._last_target_rect is not None:
                log.info("Attach target %r gone; overlay keeps its last position", self._attach_title)
                self._last_target_rect = None
            return
        if rect == self._last_target_rect:
            return  # target has not moved; leave any manual drag alone
        self._last_target_rect = rect
        tx, ty, tw, th = rect
        x = tx + tw + self.DOCK_GAP
        y = ty + (th - self._panel_height()) // 2
        if x + self.PANEL_W > self._available_geometry().right():
            x = tx - self.PANEL_W - self.DOCK_GAP  # no room on the right: dock to the left
        self._move_to(x, y)
        log.debug("Docked overlay beside target at %s", (x, y))


# ---------------------------------------------------------------------------
# System tray (the only way to quit besides Ctrl+C)
# ---------------------------------------------------------------------------

def build_tray(app: "QApplication", overlay: OverlayWindow) -> "QSystemTrayIcon | None":
    if not QSystemTrayIcon.isSystemTrayAvailable():
        log.warning("No system tray available; use the hotkey and Ctrl+C in the terminal to quit")
        return None
    icon = app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
    tray = QSystemTrayIcon(icon)
    tray.setToolTip("HUD Settings")
    menu = QMenu()
    menu.addAction("Show / Hide", overlay.toggle_overlay)
    menu.addSeparator()
    menu.addAction("Quit", app.quit)
    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: overlay.toggle_overlay()
        if reason == QSystemTrayIcon.ActivationReason.Trigger
        else None
    )
    tray.show()
    return tray


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="HUD settings overlay host")
    p.add_argument("--show", action="store_true", help="start visible instead of hidden")
    p.add_argument("--attach", metavar="TITLE", help="dock beside a window whose title contains TITLE")
    p.add_argument("--set-hotkey", metavar="NAME", help="store menu_hotkey in the active profile and exit")
    p.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    return p.parse_args(argv)


def _install_sigint_handler(app: "QApplication") -> "QTimer":
    """Qt's event loop blocks Python signal handling; a no-op timer lets Ctrl+C through."""
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    tick = QTimer()
    tick.start(200)
    tick.timeout.connect(lambda: None)
    return tick


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if ConfigManager is None:
        log.error("config_manager.py could not be imported: %s", _CONFIG_IMPORT_ERROR)
        return 1

    config = ConfigManager()

    if args.set_hotkey is not None:
        spec = resolve_hotkey(args.set_hotkey)
        if spec is None:
            log.error("Unknown hotkey %r. Examples: RShift, LCtrl, F8, A", args.set_hotkey)
            return 2
        config.set("menu_hotkey", spec.name)
        log.info("menu_hotkey set to %s in profile %r", spec.name, config.active_profile_name)
        return 0

    if not HAS_QT:
        print(
            "error: PyQt6 with WebEngine is required but could not be imported "
            f"({_QT_IMPORT_ERROR}).\n"
            "Install it with:\n"
            "    pip install PyQt6 PyQt6-WebEngine\n"
            "or install everything from requirements.txt:\n"
            "    pip install -r requirements.txt",
            file=sys.stderr,
        )
        return 1

    if not MENU_HTML.exists():
        log.error("Menu page not found: %s", MENU_HTML)
        return 1

    app = QApplication(sys.argv[:1])
    app.setApplicationName("HUD Settings")
    app.setQuitOnLastWindowClosed(False)  # hiding the overlay must not quit the app

    overlay = OverlayWindow(config, QUrl.fromLocalFile(str(MENU_HTML)))

    attach_title = args.attach or config.get("attach_title")
    if attach_title:
        overlay.attach_to_title(str(attach_title))

    signals = HotkeySignals()
    signals.toggle.connect(overlay.toggle_overlay)
    signals.escape.connect(overlay.on_escape)

    hotkeys = HotkeyController(config, signals)
    hotkeys.start()
    app.aboutToQuit.connect(hotkeys.stop)

    tray = build_tray(app, overlay)  # keep a reference alive for the event loop
    sigint_tick = _install_sigint_handler(app)  # keep a reference alive for the event loop

    if args.show:
        overlay.show_overlay()

    log.info("Running. Hotkey toggles the overlay; Escape hides it; quit from tray or Ctrl+C.")
    return app.exec()  # hotkeys.stop() runs on aboutToQuit


if __name__ == "__main__":
    sys.exit(main())
