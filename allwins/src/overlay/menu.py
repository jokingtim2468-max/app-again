"""
AllWins — standalone control panel (PyQt6).
Completely separate from the game window.
"""
import sys
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSlider, QRadioButton, QButtonGroup,
    QTextEdit, QFrame, QSizePolicy,
)
from PyQt6.QtCore import Qt, QPoint, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QColor, QPalette, QIcon

DARK_BG   = "#1a1a2e"
PANEL_BG  = "#16213e"
ACCENT    = "#e94560"
TEXT      = "#eaeaea"
DIM_TEXT  = "#888"
GREEN     = "#00c853"
TEAL      = "#00c8a0"
YELLOW    = "#ffd600"
RED       = "#ff1744"
BORDER    = "#0f3460"


def _style_slider(slider: QSlider):
    slider.setStyleSheet(f"""
        QSlider::groove:horizontal {{
            background: {BORDER}; height: 4px; border-radius: 2px;
        }}
        QSlider::handle:horizontal {{
            background: {ACCENT}; width: 14px; height: 14px;
            margin: -5px 0; border-radius: 7px;
        }}
        QSlider::sub-page:horizontal {{
            background: {ACCENT}; border-radius: 2px;
        }}
    """)


class StatusBar(QLabel):
    def __init__(self):
        super().__init__("● INACTIVE")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
        self.set_inactive()

    def set_active(self):
        self.setText("● ACTIVE")
        self.setStyleSheet(f"color: {GREEN}; background: #0d2b1a; "
                           f"border: 1px solid {GREEN}; border-radius: 4px; padding: 4px;")

    def set_inactive(self):
        self.setText("● INACTIVE")
        self.setStyleSheet(f"color: {RED}; background: #2b0d0d; "
                           f"border: 1px solid {RED}; border-radius: 4px; padding: 4px;")

    def set_locked(self):
        self.setText("◉ TARGET LOCKED")
        self.setStyleSheet(f"color: {YELLOW}; background: #2b2200; "
                           f"border: 1px solid {YELLOW}; border-radius: 4px; padding: 4px;")


class SliderRow(QWidget):
    def __init__(self, label: str, lo: int, hi: int, default: int, suffix: str = ""):
        super().__init__()
        self._suffix = suffix
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        header = QHBoxLayout()
        self._title = QLabel(label)
        self._title.setStyleSheet(f"color: {DIM_TEXT}; font-size: 10px;")
        self._value_lbl = QLabel(f"{default}{suffix}")
        self._value_lbl.setStyleSheet(f"color: {ACCENT}; font-size: 10px; font-weight: bold;")
        header.addWidget(self._title)
        header.addStretch()
        header.addWidget(self._value_lbl)
        layout.addLayout(header)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(lo, hi)
        self.slider.setValue(default)
        self.slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.slider.setTickInterval(max(1, (hi - lo) // 10))
        _style_slider(self.slider)
        self.slider.valueChanged.connect(self._on_change)
        layout.addWidget(self.slider)

    def _on_change(self, v):
        self._value_lbl.setText(f"{v}{self._suffix}")

    def value(self) -> int:
        return self.slider.value()


class ControlMenu(QWidget):
    activation_changed = pyqtSignal(bool)
    learn_toggled = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self._drag_pos = QPoint()
        self._hold_active = False
        self._toggle_active = False
        self._setup_window()
        self._build_ui()
        self._load_config()

    # ------------------------------------------------------------------ window
    def _setup_window(self):
        self.setWindowTitle("AllWins")
        self.setFixedSize(320, 600)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowOpacity(0.93)

    # ------------------------------------------------------------------ drag
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # Main container
        container = QFrame()
        container.setObjectName("container")
        container.setStyleSheet(f"""
            QFrame#container {{
                background: {DARK_BG};
                border: 1px solid {BORDER};
                border-radius: 8px;
            }}
        """)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(14, 10, 14, 14)
        layout.setSpacing(10)

        # Title bar
        title_row = QHBoxLayout()
        title_lbl = QLabel("⊕  AllWins")
        title_lbl.setStyleSheet(f"color: {ACCENT}; font-size: 13px; font-weight: bold; font-family: Consolas;")
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(22, 22)
        close_btn.setStyleSheet(f"color: {DIM_TEXT}; background: transparent; border: none; font-size: 12px;")
        close_btn.clicked.connect(self.close)
        title_row.addWidget(title_lbl)
        title_row.addStretch()
        title_row.addWidget(close_btn)
        layout.addLayout(title_row)

        self._divider(layout)

        # Status
        self._status_bar = StatusBar()
        layout.addWidget(self._status_bar)

        # Activation
        act_lbl = QLabel("ACTIVATION KEY")
        act_lbl.setStyleSheet(f"color: {DIM_TEXT}; font-size: 9px; letter-spacing: 1px;")
        layout.addWidget(act_lbl)

        # Keybind picker row
        keybind_row = QHBoxLayout()
        self._keybind_hint = QLabel("PRESS TO REBIND")
        self._keybind_hint.setStyleSheet(f"color: {DIM_TEXT}; font-size: 9px; letter-spacing: 1px;")
        self._keybind_pill = QPushButton("RMB")
        self._keybind_pill.setFixedSize(60, 24)
        self._keybind_pill.setStyleSheet(
            f"QPushButton {{ background: rgba(233,69,96,0.15); border: 1px solid rgba(233,69,96,0.35); "
            f"border-radius: 3px; color: {ACCENT}; font-weight: bold; font-size: 10px; }}"
            f"QPushButton:hover {{ background: rgba(233,69,96,0.25); }}"
        )
        self._keybind_pill.clicked.connect(self._start_rebind)
        self._bound_key = "RMB"
        self._listening = False
        keybind_row.addWidget(self._keybind_hint)
        keybind_row.addStretch()
        keybind_row.addWidget(self._keybind_pill)
        layout.addLayout(keybind_row)

        # Mode hint
        self._mode_hint = QLabel("Hold key to aim · release to stop")
        self._mode_hint.setStyleSheet(f"color: {DIM_TEXT}; font-size: 9px; font-family: Consolas; qproperty-alignment: AlignCenter;")
        layout.addWidget(self._mode_hint)

        # Hold / Toggle mode buttons
        btn_row = QHBoxLayout()
        self._hold_mode_btn   = QPushButton("HOLD")
        self._toggle_mode_btn = QPushButton("TOGGLE")
        self._hold_mode_btn.setFixedHeight(32)
        self._toggle_mode_btn.setFixedHeight(32)
        self._hold_mode_btn.setStyleSheet(self._btn_style(True))
        self._toggle_mode_btn.setStyleSheet(self._btn_style(False))
        self._hold_mode_btn.clicked.connect(lambda: self._set_mode("hold"))
        self._toggle_mode_btn.clicked.connect(lambda: self._set_mode("toggle"))
        self._mode = "hold"
        btn_row.addWidget(self._hold_mode_btn)
        btn_row.addWidget(self._toggle_mode_btn)
        layout.addLayout(btn_row)

        self._divider(layout)

        # Sliders
        self._fov_slider  = SliderRow("FOV RADIUS", 10, 300, 150, " px")
        self._hum_slider  = SliderRow("HUMANIZATION", 0, 100, 50, "%")
        self._smo_slider  = SliderRow("SMOOTHING", 1, 20, 8, "")
        layout.addWidget(self._fov_slider)
        layout.addWidget(self._hum_slider)
        layout.addWidget(self._smo_slider)

        self._divider(layout)

        # Target bone
        aim_lbl = QLabel("AIM MODE")
        aim_lbl.setStyleSheet(f"color: {DIM_TEXT}; font-size: 9px; letter-spacing: 1px;")
        layout.addWidget(aim_lbl)

        self._aim_group = QButtonGroup(self)
        aim_options = [
            ("Head — Closest", "head", "Locks onto the head of the nearest NPC within FOV"),
            ("Realistic",      "realistic", "Alternates targets each shot to simulate natural recoil & spread"),
        ]
        for label, value, desc in aim_options:
            rb = QRadioButton(label)
            rb.setProperty("aimValue", value)
            rb.setToolTip(desc)
            rb.setStyleSheet(f"color: {TEXT}; font-size: 12px; font-weight: bold;")
            self._aim_group.addButton(rb)
            layout.addWidget(rb)
            desc_lbl = QLabel(desc)
            desc_lbl.setStyleSheet(f"color: {DIM_TEXT}; font-size: 9px; padding-left: 20px; font-family: Consolas;")
            desc_lbl.setWordWrap(True)
            layout.addWidget(desc_lbl)
            if value == "head":
                rb.setChecked(True)

        self._divider(layout)

        # Detection counter
        det_row = QHBoxLayout()
        det_lbl = QLabel("TARGETS DETECTED")
        det_lbl.setStyleSheet(f"color: {DIM_TEXT}; font-size: 10px;")
        self._target_count = QLabel("0")
        self._target_count.setStyleSheet(f"color: {ACCENT}; font-weight: bold; font-size: 14px;")
        det_row.addWidget(det_lbl)
        det_row.addStretch()
        det_row.addWidget(self._target_count)
        layout.addLayout(det_row)

        self._divider(layout)

        # Online learning
        self._learn_btn = QPushButton("Learning: OFF")
        self._learn_btn.setCheckable(True)
        self._learn_btn.setFixedHeight(32)
        self._learn_btn.setStyleSheet(self._learn_btn_style(False))
        self._learn_btn.toggled.connect(self._on_learn_toggled)
        layout.addWidget(self._learn_btn)

        self._divider(layout)

        # Log
        log_lbl = QLabel("LOG")
        log_lbl.setStyleSheet(f"color: {DIM_TEXT}; font-size: 9px; letter-spacing: 1px;")
        layout.addWidget(log_lbl)
        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setFixedHeight(80)
        self._log.setStyleSheet(f"""
            QTextEdit {{
                background: {PANEL_BG}; color: {DIM_TEXT};
                border: 1px solid {BORDER}; border-radius: 4px;
                font-family: Consolas; font-size: 9px;
            }}
        """)
        layout.addWidget(self._log)

        self._divider(layout)

        # Start/Stop
        self._main_btn = QPushButton("▶  START")
        self._main_btn.setFixedHeight(38)
        self._main_btn.setStyleSheet(self._main_btn_style(False))
        self._main_btn.clicked.connect(self._on_main_toggle)
        self._running = False
        layout.addWidget(self._main_btn)

        outer.addWidget(container)

        # Wire auto-save to every control change
        self._fov_slider.slider.valueChanged.connect(self._save_config)
        self._hum_slider.slider.valueChanged.connect(self._save_config)
        self._smo_slider.slider.valueChanged.connect(self._save_config)
        for btn in self._aim_group.buttons():
            btn.toggled.connect(self._save_config)

    # ------------------------------------------------------------------ helpers
    def _divider(self, layout):
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet(f"color: {BORDER};")
        layout.addWidget(line)

    def _btn_style(self, active: bool) -> str:
        bg = ACCENT if active else PANEL_BG
        col = "#fff" if active else DIM_TEXT
        return (f"QPushButton {{ background: {bg}; color: {col}; border: 1px solid {BORDER}; "
                f"border-radius: 4px; font-weight: bold; font-size: 11px; }}"
                f"QPushButton:hover {{ border-color: {ACCENT}; color: {TEXT}; }}")

    def _learn_btn_style(self, on: bool) -> str:
        bg = TEAL if on else DARK_BG
        return (f"QPushButton {{ background: {bg}; color: {TEXT}; border: 1px solid {BORDER}; "
                f"border-radius: 4px; font-weight: bold; font-size: 11px; }}"
                f"QPushButton:hover {{ border-color: {ACCENT}; }}")

    def _on_learn_toggled(self, on: bool):
        self._learn_btn.setText("Learning: ON" if on else "Learning: OFF")
        self._learn_btn.setStyleSheet(self._learn_btn_style(on))
        self.learn_toggled.emit(on)

    def _main_btn_style(self, running: bool) -> str:
        bg = RED if running else GREEN
        return (f"QPushButton {{ background: {bg}; color: #fff; border: none; "
                f"border-radius: 5px; font-weight: bold; font-size: 12px; }}"
                f"QPushButton:hover {{ opacity: 0.85; }}")

    # ------------------------------------------------------------------ config
    def _load_config(self):
        try:
            import sys, os
            sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
            from config import load as _load
            cfg = _load()
            self._fov_slider.slider.setValue(cfg.get("fov", 150))
            self._hum_slider.slider.setValue(cfg.get("humanization", 50))
            self._smo_slider.slider.setValue(cfg.get("smoothing", 8))
            self._set_mode(cfg.get("mode", "hold"))
            bound = cfg.get("keybind", "RMB")
            self._bound_key = bound
            self._keybind_pill.setText(bound)
            aim = cfg.get("aim_mode", "head")
            for btn in self._aim_group.buttons():
                if btn.property("aimValue") == aim:
                    btn.setChecked(True)
                    break
        except Exception as e:
            self.add_log(f"[WARN] Config load: {e}")

    def _save_config(self, *_):
        try:
            import sys, os
            sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
            from config import save as _save
            _save({
                "fov":          self._fov_slider.value(),
                "humanization": self._hum_slider.value(),
                "smoothing":    self._smo_slider.value(),
                "aim_mode":     self.get_aim_mode(),   # "head" or "realistic"
                "keybind":      self._bound_key,
                "mode":         self._mode,
                "auto_start":   True,
            })
        except Exception:
            pass  # non-fatal

    # ------------------------------------------------------------------ slots
    def _set_mode(self, mode: str):
        self._mode = mode
        self._hold_mode_btn.setStyleSheet(self._btn_style(mode == "hold"))
        self._toggle_mode_btn.setStyleSheet(self._btn_style(mode == "toggle"))
        self._mode_hint.setText(
            "Hold key to aim · release to stop" if mode == "hold"
            else "Press key to aim · press again to stop"
        )
        # Reset active state on mode switch
        self._toggle_active = False
        self._hold_active = False
        self.activation_changed.emit(False)
        self._save_config()

    def _start_rebind(self):
        """Flash the pill and grab the next key/mouse press."""
        self._listening = True
        self._keybind_pill.setText("...")
        self._keybind_hint.setText("PRESS A KEY OR BUTTON")
        # Actual key capture is handled by keyPressEvent / mousePressEvent

    def keyPressEvent(self, event):
        if self._listening:
            key_name = event.text().upper() or event.key()
            from PyQt6.QtCore import Qt as _Qt
            special = {
                _Qt.Key.Key_Space: "SPACE", _Qt.Key.Key_Control: "CTRL",
                _Qt.Key.Key_Shift: "SHIFT", _Qt.Key.Key_Alt: "ALT",
                _Qt.Key.Key_Tab: "TAB", _Qt.Key.Key_Return: "ENTER",
                _Qt.Key.Key_Escape: "ESC",
            }
            name = special.get(event.key(), event.text().upper() or f"KEY{event.key()}")
            self._bound_key = name
            self._keybind_pill.setText(name)
            self._keybind_hint.setText("PRESS TO REBIND")
            self._listening = False
            self.add_log(f"[KEY] Bound to {name}")
            self._save_config()
        else:
            super().keyPressEvent(event)

    def _on_main_toggle(self):
        self._running = not self._running
        self._main_btn.setText("■  STOP" if self._running else "▶  START")
        self._main_btn.setStyleSheet(self._main_btn_style(self._running))
        if not self._running:
            self.update_status("inactive")

    # ------------------------------------------------------------------ public API
    def get_fov(self) -> int:
        return self._fov_slider.value()

    def get_humanization(self) -> float:
        return self._hum_slider.value() / 100.0

    def get_smoothing(self) -> int:
        return self._smo_slider.value()

    def get_target_bone(self) -> str:
        """Return 'head' — aim point is always the head."""
        return "head"

    def get_aim_mode(self) -> str:
        """Return 'head' or 'realistic' based on the selected radio."""
        btn = self._aim_group.checkedButton()
        return btn.property("aimValue") if btn else "head"

    def set_hold_active(self, active: bool) -> None:
        self._hold_active = active
        self.activation_changed.emit(active)

    def set_toggle_active(self, active: bool) -> None:
        self._toggle_active = active
        self.activation_changed.emit(active)

    def get_mode(self) -> str:
        return self._mode

    def get_bound_key(self) -> str:
        return self._bound_key

    def is_active(self) -> bool:
        return self._toggle_active or self._hold_active

    def is_running(self) -> bool:
        return self._running

    def update_status(self, status: str):
        {"active": self._status_bar.set_active,
         "inactive": self._status_bar.set_inactive,
         "locked": self._status_bar.set_locked}.get(status, self._status_bar.set_inactive)()

    def update_target_count(self, n: int):
        self._target_count.setText(str(n))

    def add_log(self, msg: str):
        self._log.append(msg)
        sb = self._log.verticalScrollBar()
        sb.setValue(sb.maximum())
        # Keep max 20 lines
        doc = self._log.document()
        while doc.blockCount() > 20:
            cursor = self._log.textCursor()
            cursor.movePosition(cursor.MoveOperation.Start)
            cursor.select(cursor.SelectionType.BlockUnderCursor)
            cursor.removeSelectedText()
            cursor.deleteChar()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = ControlMenu()
    w.show()
    w.add_log("[INFO] AllWins started")
    sys.exit(app.exec())
