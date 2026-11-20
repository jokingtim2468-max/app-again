"""
AllWins — main entry point.
Runs screen capture + detection in a background thread,
renders boxes in a transparent overlay, and handles aim via mouse.
"""
import sys
import math
import logging
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

# Qt imports for the box-draw overlay
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt6.QtGui import QPainter, QColor, QPen, QFont

from overlay.menu import ControlMenu
from mouse.logitech_mouse import move
from mouse.key_listener import ActivationListener

LOG_DIR = Path(__file__).resolve().parent / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOG_PATH = LOG_DIR / "allwins.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("allwins")

FT_MODEL_PATH = Path(__file__).resolve().parent / "models" / "allwins_ft.pt"


# ─────────────────────────────────────────────── detection bridge
class DetectionBridge(QObject):
    detections_updated = pyqtSignal(list)  # list of Detection objects
    status_changed     = pyqtSignal(str)
    log_message        = pyqtSignal(str)


class DetectionThread(threading.Thread):
    def __init__(self, bridge: DetectionBridge, menu: ControlMenu, sel_ref: list, model_path: str):
        super().__init__(daemon=True)
        self.bridge = bridge
        self.menu = menu
        self._stop_event = threading.Event()
        self._sel_ref = sel_ref  # shared list; we append the TargetSelector once created
        self._model_path = model_path
        self._detector = None
        self._online_learn = False

    def set_online_learn(self, state: bool) -> None:
        self._online_learn = state
        if self._detector is not None:
            self._detector.set_online_learn(state)

    def run(self):
        try:
            from detection.screen_capture import ScreenCapture
            from detection.detector import CharacterDetector
            from detection.target_selector import TargetSelector
        except ImportError as e:
            self.bridge.log_message.emit(f"[ERROR] Import failed: {e}")
            logger.error(f"Detection import error: {e}")
            return

        from detection.nametag_filter import NametagFilter
        cap = ScreenCapture()
        det = CharacterDetector(model_path=self._model_path, online_learn=self._online_learn)
        self._detector = det
        sel = TargetSelector()
        ntf = NametagFilter()
        self._sel_ref.append(sel)   # let key listener call reset_realistic_index()
        sw, sh = cap.get_screen_size()
        screen_center = (sw // 2, sh // 2)

        self.bridge.log_message.emit("[INFO] Detection thread started")
        logger.info("Detection thread started")

        while not self._stop_event.is_set():
            if not self.menu.is_running():
                time.sleep(0.05)
                continue

            try:
                frame = cap.capture()
                fov   = self.menu.get_fov()
                raw   = det.detect(frame)

                # Tag each detection: skip teammates, keep enemies/unknown
                tagged = []
                for d in raw:
                    label = ntf.classify(frame, d)
                    d.nametag = label          # attach label for overlay coloring
                    tagged.append(d)

                enemies = [d for d in tagged if d.nametag != "teammate"]

                self.bridge.detections_updated.emit(tagged)   # overlay shows all (color-coded)

                if enemies:
                    self.bridge.status_changed.emit("active" if not self.menu.is_active() else "locked")

                    if self.menu.is_active():
                        bone     = self.menu.get_target_bone()
                        aim_mode = self.menu.get_aim_mode()
                        target = sel.select_best_target(
                            enemies, screen_center, fov, bone,
                            aim_mode=aim_mode,
                        )
                        if target:
                            ax, ay = sel.get_aim_point(target, bone)
                            dx = ax - screen_center[0]
                            dy = ay - screen_center[1]
                            dist = math.sqrt(dx**2 + dy**2)
                            if dist > 2.0:
                                move(
                                    dx, dy,
                                    humanization=self.menu.get_humanization(),
                                    smoothing=self.menu.get_smoothing(),
                                )
                            self.bridge.status_changed.emit("locked")
                else:
                    self.bridge.status_changed.emit("inactive")

            except Exception as e:
                logger.warning(f"Detection loop error: {e}")

            time.sleep(0.016)  # ~60 fps cap

    def stop(self):
        self._stop_event.set()


# ─────────────────────────────────────────────── box overlay window
class BoxOverlay(QWidget):
    """
    Fullscreen transparent overlay that draws bounding boxes.
    Click-through so the game is still playable.
    """
    def __init__(self):
        super().__init__()
        self._detections = []
        self._fov = 150
        self._setup_window()

    def _setup_window(self):
        screen = QApplication.primaryScreen().geometry()
        self.setGeometry(screen)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.WindowTransparentForInput |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

    def update_fov(self, fov: int):
        self._fov = fov
        self.update()

    def update_detections(self, detections, fov: int):
        self._detections = detections
        self._fov = fov
        self.update()

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx = self.width()  // 2
        cy = self.height() // 2

        # FOV circle — always visible, purple
        fov_pen = QPen(QColor(160, 50, 255, 200))
        fov_pen.setWidth(2)
        painter.setPen(fov_pen)
        r = self._fov
        painter.drawEllipse(cx - r, cy - r, r * 2, r * 2)

        if not self._detections:
            painter.end()
            return

        label_font = QFont("Consolas", 8)
        painter.setFont(label_font)

        # color palette per tag
        _colors = {
            "enemy":    QColor(231, 76,  60,  220),   # red
            "unknown":  QColor(231, 76,  60,  220),   # red (treat unknown as enemy)
            "teammate": QColor(50,  120, 255, 160),   # blue (dimmed — shouldn't be aimed at)
        }
        _head_colors = {
            "enemy":    QColor(0,   229, 255, 220),   # teal
            "unknown":  QColor(0,   229, 255, 220),
            "teammate": QColor(50,  180, 255, 160),
        }

        for d in self._detections:
            tag   = getattr(d, 'nametag', 'unknown')
            col   = _colors.get(tag,      _colors["unknown"])
            hcol  = _head_colors.get(tag, _head_colors["unknown"])

            box_pen = QPen(col)
            box_pen.setWidth(2)
            painter.setPen(box_pen)
            painter.drawRect(int(d.x1), int(d.y1),
                             int(d.width), int(d.height))

            # Label
            label = f"{'TEAM' if tag == 'teammate' else 'NPC'} {d.confidence:.0%}"
            painter.setPen(QPen(col))
            painter.drawText(int(d.x1) + 2, int(d.y1) - 4, label)

            # Head dot
            head_pen = QPen(hcol)
            head_pen.setWidth(3)
            painter.setPen(head_pen)
            painter.drawEllipse(int(d.head_x) - 3, int(d.head_y) - 3, 6, 6)

        painter.end()


# ─────────────────────────────────────────────── entry point
def main():
    import os
    os.makedirs("logs", exist_ok=True)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    menu = ControlMenu()
    overlay = BoxOverlay()
    bridge = DetectionBridge()

    _sel_ref: list = []  # DetectionThread appends TargetSelector once created

    model_path = str(FT_MODEL_PATH) if FT_MODEL_PATH.exists() else "yolov8n.pt"
    det_thread = DetectionThread(bridge, menu, _sel_ref, model_path)
    menu.learn_toggled.connect(det_thread.set_online_learn)

    # Keep overlay FOV in sync with slider in real time
    menu._fov_slider.slider.valueChanged.connect(overlay.update_fov)

    # Wire signals
    def on_detections(dets):
        overlay.update_detections(dets, menu.get_fov())
        menu.update_target_count(len(dets))

    bridge.detections_updated.connect(on_detections)
    bridge.status_changed.connect(menu.update_status)
    bridge.log_message.connect(menu.add_log)

    def on_activation(active: bool):
        if not active:
            menu.update_status("inactive")

    menu.activation_changed.connect(on_activation)

    # Start/stop detection thread on main button
    _thread_started = [False]

    def check_running():
        if menu.is_running() and not _thread_started[0]:
            det_thread.start()
            _thread_started[0] = True
            overlay.show()
            menu.add_log("[INFO] Detection started")
        elif not menu.is_running():
            overlay.hide()

    timer = QTimer()
    timer.timeout.connect(check_running)
    timer.start(500)

    # ── Activation key listener ────────────────────────────────────────
    # Hooks into OS input so the bound key fires even when the game has focus.

    def _key_press():
        if not menu.is_running():
            return
        if menu.get_mode() == "hold":
            menu.set_hold_active(True)
        else:  # toggle
            currently = menu.is_active()
            menu.set_toggle_active(not currently)
            if currently and _sel_ref:
                _sel_ref[0].reset_realistic_index()

    def _key_release():
        if menu.get_mode() == "hold":
            menu.set_hold_active(False)
            if _sel_ref:
                _sel_ref[0].reset_realistic_index()

    listener = ActivationListener(on_press=_key_press, on_release=_key_release)
    listener.set_bound_key(menu.get_bound_key())
    listener.start()

    # Keep listener in sync when the user rebinds the key
    _orig_on_main = menu._on_main_toggle

    def _update_listener_key():
        listener.set_bound_key(menu.get_bound_key())

    # Patch keyPressEvent to also refresh listener after rebind
    _orig_key_press = menu.keyPressEvent

    def _patched_key_press(event):
        _orig_key_press(event)
        listener.set_bound_key(menu.get_bound_key())

    menu.keyPressEvent = _patched_key_press

    if not listener.is_available():
        menu.add_log("[WARN] pynput missing — install it: pip install pynput")

    menu.show()
    menu.add_log(f"[INFO] AllWins ready — {datetime.now().strftime('%H:%M:%S')}")

    # Auto-start detection immediately on launch
    menu._on_main_toggle()
    menu.add_log("[INFO] Detection auto-started")

    logger.info("Application started")
    ret = app.exec()
    det_thread.stop()
    logger.info("Application exited")
    sys.exit(ret)


if __name__ == "__main__":
    main()
