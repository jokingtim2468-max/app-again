"""
fov_overlay.py — Transparent fullscreen FOV circle overlay.

Draws a crosshair + FOV radius circle on a transparent, click-through
window that sits on top of everything. Updates from config in real time.
"""

import logging
import sys

IS_WINDOWS = sys.platform == "win32"

try:
    from PyQt6.QtCore import Qt, QTimer, QRect, QPoint
    from PyQt6.QtGui import QPainter, QPen, QColor, QBrush
    from PyQt6.QtWidgets import QWidget, QApplication

    HAS_QT = True
except ImportError:
    HAS_QT = False
    QWidget = object

if IS_WINDOWS:
    import ctypes

log = logging.getLogger("fov_overlay")


def hex_to_qcolor(hex_str: str, alpha: int = 255) -> "QColor":
    hex_str = hex_str.lstrip("#")
    r = int(hex_str[0:2], 16)
    g = int(hex_str[2:4], 16)
    b = int(hex_str[4:6], 16)
    return QColor(r, g, b, alpha)


class FovOverlayWindow(QWidget):
    """
    Transparent, click-through fullscreen window that draws only
    the FOV circle and crosshair. Hidden from Alt+Tab.
    """

    REFRESH_MS = 33  # ~30fps repaint, plenty for a static circle

    def __init__(self, config_getter):
        if not HAS_QT:
            raise RuntimeError("PyQt6 required for FovOverlayWindow")

        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        super().__init__(None, flags)

        self._config = config_getter
        self._styled = False

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setWindowTitle("NeverMiss FOV")

        # Refresh timer — repaints when config changes
        self._timer = QTimer(self)
        self._timer.setInterval(self.REFRESH_MS)
        self._timer.timeout.connect(self._tick)

        self._last_cfg_hash = None

    def start(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            log.warning("No primary screen found")
            return
        geo = screen.geometry()
        self.setGeometry(geo)
        self._make_click_through()
        self.show()
        self._timer.start()
        log.info("FOV overlay started (%dx%d)", geo.width(), geo.height())

    def stop(self):
        self._timer.stop()
        self.hide()

    def _make_click_through(self):
        if IS_WINDOWS and not self._styled:
            self.show()  # need a valid HWND
            hwnd = int(self.winId())
            user32 = ctypes.windll.user32
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x80000
            WS_EX_TRANSPARENT = 0x20
            WS_EX_TOOLWINDOW = 0x80
            WS_EX_APPWINDOW = 0x40000
            WS_EX_TOPMOST = 0x8

            get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
            set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)

            style = get_long(hwnd, GWL_EXSTYLE)
            style = style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_TOPMOST
            style = style & ~WS_EX_APPWINDOW
            set_long(hwnd, GWL_EXSTYLE, style)
            self._styled = True

    def _tick(self):
        cfg = self._config()
        show = cfg.get("show_fov", True)
        enabled = cfg.get("enabled", False)

        if show:
            if not self.isVisible():
                self.show()
                self.raise_()
            self.update()
        elif self.isVisible():
            self.hide()

    def paintEvent(self, event):
        cfg = self._config()
        if not cfg.get("show_fov", True):
            return

        fov_radius = int(cfg.get("fov_radius", 320))
        fov_color = cfg.get("fov_color", "#9D7BEA")
        fov_opacity = float(cfg.get("fov_opacity", 0.25))
        cross_size = 8

        w = self.width()
        h = self.height()
        cx = w // 2
        cy = h // 2

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Semi-transparent fill
        fill_alpha = int(fov_opacity * 0.15 * 255)
        fill_color = hex_to_qcolor(fov_color, fill_alpha)
        painter.setBrush(QBrush(fill_color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPoint(cx, cy), fov_radius, fov_radius)

        # Ring outline
        ring_color = hex_to_qcolor(fov_color, int(255 * 0.8))
        pen = QPen(ring_color, 2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPoint(cx, cy), fov_radius, fov_radius)

        # Crosshair
        painter.drawLine(cx - cross_size, cy, cx + cross_size, cy)
        painter.drawLine(cx, cy - cross_size, cx, cy + cross_size)

        # Center dot
        painter.setBrush(QBrush(ring_color))
        painter.drawEllipse(QPoint(cx, cy), 2, 2)

        painter.end()
