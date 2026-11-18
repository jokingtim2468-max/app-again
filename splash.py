"""
splash.py — frameless loading screen for NeverMiss.

Drawn entirely with QPainter (no image files). Fades in on show, animates the
progress bar toward each new value, and fades out when finish() is called.

Usage:
    splash = SplashScreen()
    splash.fadeIn()
    splash.setStatus("Loading config...")
    splash.setProgress(40)          # 0..100, the bar animates to the value
    splash.finish("Ready")          # fills to 100, then fades out and emits finished
"""

from __future__ import annotations

from PyQt6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PyQt6.QtWidgets import QApplication, QWidget

BG_COLOR = QColor("#0a0d10")
ACCENT = QColor("#3dd8c5")
TEXT_DIM = QColor(138, 154, 166)
TRACK_COLOR = QColor(255, 255, 255, 22)
BORDER_COLOR = QColor(61, 216, 197, 46)

TITLE_FAMILY = "Sora"          # used when installed; otherwise the platform sans-serif


def _font(preferred: str | None, point_size: int, weight: QFont.Weight) -> QFont:
    """Preferred family if installed, else the platform's sans-serif font."""
    font = QFont()
    try:
        if preferred and preferred in QFontDatabase.families():
            font = QFont(preferred)
    except Exception:  # font database unavailable on some platforms: keep the default
        pass
    font.setStyleHint(QFont.StyleHint.SansSerif)
    font.setPointSize(point_size)
    font.setWeight(weight)
    return font


class SplashScreen(QWidget):
    """Frameless, centred, always-on-top loading card."""

    finished = pyqtSignal()    # emitted after the fade-out completes

    WIDTH = 420
    HEIGHT = 168
    RADIUS = 16
    PAD = 32
    BAR_Y = 84
    BAR_H = 6
    FADE_IN_MS = 350
    FADE_OUT_MS = 300
    FILL_MS = 350
    SHIMMER_TICK_MS = 33

    def __init__(self, title: str = "NeverMiss") -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(self.WIDTH, self.HEIGHT)

        self._title = title
        self._status = "Initializing..."
        self._shown_pct = 0.0          # value currently drawn (animated)
        self._shimmer_phase = 0.0      # 0..1, moves a highlight across the fill
        self._fading_out = False

        self._title_font = _font(TITLE_FAMILY, 20, QFont.Weight.DemiBold)
        self._status_font = _font(None, 10, QFont.Weight.Normal)

        self._fill_anim = QVariantAnimation(self)
        self._fill_anim.setDuration(self.FILL_MS)
        self._fill_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fill_anim.valueChanged.connect(self._on_fill_value)

        self._opacity_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._opacity_anim.finished.connect(self._on_opacity_finished)

        self._shimmer = QTimer(self)
        self._shimmer.setInterval(self.SHIMMER_TICK_MS)
        self._shimmer.timeout.connect(self._on_shimmer_tick)

        self.setWindowOpacity(0.0)

    # ------------------------------------------------------------ public API
    def setProgress(self, percent: float) -> None:
        """Animate the bar to ``percent`` (clamped to 0..100)."""
        target = max(0.0, min(100.0, float(percent)))
        self._fill_anim.stop()
        self._fill_anim.setStartValue(float(self._shown_pct))
        self._fill_anim.setEndValue(target)
        self._fill_anim.start()

    def setStatus(self, text: str) -> None:
        self._status = str(text)
        self.update()

    def fadeIn(self) -> None:
        self._fading_out = False
        self._center_on_screen()
        self.setWindowOpacity(0.0)
        self.show()
        self._shimmer.start()
        self._animate_opacity(1.0, self.FADE_IN_MS)

    def fadeOut(self) -> None:
        if self._fading_out:
            return
        self._fading_out = True
        self._animate_opacity(0.0, self.FADE_OUT_MS)

    def finish(self, status: str = "Ready") -> None:
        """Show the final status, fill the bar, then fade out."""
        self.setStatus(status)
        self.setProgress(100)
        QTimer.singleShot(450, self.fadeOut)

    # ------------------------------------------------------------ internals
    def _animate_opacity(self, target: float, duration_ms: int) -> None:
        self._opacity_anim.stop()
        self._opacity_anim.setDuration(duration_ms)
        self._opacity_anim.setStartValue(self.windowOpacity())
        self._opacity_anim.setEndValue(target)
        self._opacity_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._opacity_anim.start()

    def _on_opacity_finished(self) -> None:
        if self._fading_out:
            self._shimmer.stop()
            self.close()
            self.finished.emit()

    def _on_fill_value(self, value) -> None:
        self._shown_pct = float(value)
        self.update()

    def _on_shimmer_tick(self) -> None:
        self._shimmer_phase = (self._shimmer_phase + 0.012) % 1.0
        self.update()

    def _center_on_screen(self) -> None:
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(
            geo.center().x() - self.width() // 2,
            geo.center().y() - self.height() // 2,
        )

    # -------------------------------------------------------------- painting
    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt override)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        w, h = float(self.width()), float(self.height())
        card = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        path = QPainterPath()
        path.addRoundedRect(card, self.RADIUS, self.RADIUS)

        painter.fillPath(path, BG_COLOR)
        painter.setPen(QPen(BORDER_COLOR, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        pad = self.PAD
        text_w = w - 2 * pad

        # Title
        painter.setFont(self._title_font)
        painter.setPen(ACCENT)
        painter.drawText(
            QRectF(pad, 26, text_w, 34),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            self._title,
        )

        # Progress track
        bar = QRectF(pad, self.BAR_Y, text_w, self.BAR_H)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(TRACK_COLOR)
        painter.drawRoundedRect(bar, self.BAR_H / 2, self.BAR_H / 2)

        # Progress fill with a moving shimmer
        fill_w = bar.width() * (self._shown_pct / 100.0)
        if fill_w > 0.5:
            fill = QRectF(bar.left(), bar.top(), fill_w, bar.height())
            grad = QLinearGradient(fill.topLeft(), fill.topRight())
            grad.setColorAt(0.0, QColor(ACCENT.red(), ACCENT.green(), ACCENT.blue(), 170))
            grad.setColorAt(1.0, ACCENT)
            painter.setBrush(grad)
            painter.drawRoundedRect(fill, self.BAR_H / 2, self.BAR_H / 2)

            painter.save()
            clip = QPainterPath()
            clip.addRoundedRect(fill, self.BAR_H / 2, self.BAR_H / 2)
            painter.setClipPath(clip)
            band_w = 70.0
            band_x = fill.left() - band_w + self._shimmer_phase * (fill.width() + band_w)
            band = QLinearGradient(band_x, 0, band_x + band_w, 0)
            band.setColorAt(0.0, QColor(255, 255, 255, 0))
            band.setColorAt(0.5, QColor(255, 255, 255, 80))
            band.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setBrush(band)
            painter.drawRect(QRectF(band_x, bar.top(), band_w, bar.height()))
            painter.restore()

        # Status line and percentage
        painter.setFont(self._status_font)
        painter.setPen(TEXT_DIM)
        status_rect = QRectF(pad, self.BAR_Y + 18, text_w - 48, 20)
        painter.drawText(
            status_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            self._status,
        )
        painter.drawText(
            QRectF(pad + text_w - 48, self.BAR_Y + 18, 48, 20),
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            f"{int(round(self._shown_pct))}%",
        )

        painter.end()
