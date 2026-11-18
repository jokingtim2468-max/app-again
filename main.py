"""
main.py — unified entry point for NeverMiss.

Startup sequence:
  1. Splash screen fades in (splash.py).
  2. Auto-update check against GitHub (updater.py). Silent on network errors.
     If an update is found the user is asked "Update available. Install now?".
  3. Config is loaded and the backend (app.py: WebSocket + HTTP servers) starts
     on a background asyncio loop.
  4. The overlay (overlay_host.py) is created on the main thread and its hotkey is armed.
  5. The splash fades out.

Shutdown: tray "Quit", Ctrl+C, or SIGTERM. The backend loop is cancelled and the
vision and input engines are stopped.

Usage:
    python main.py                  # overlay hidden until the hotkey is pressed
    python main.py --show           # start with the overlay visible
    python main.py --attach "Game"  # dock beside a window (see overlay_host.py)
    python main.py --no-vision      # backend without screen capture
    python main.py --no-update      # skip the update check
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import socket
import sys
import threading
import time
from pathlib import Path

# overlay_host must be imported before QApplication is created: it sets the
# Chromium sandbox flag for root and binds the Qt modules.
import overlay_host
from fov_overlay import FovOverlayWindow

if not overlay_host.HAS_QT:
    sys.stderr.write(
        "error: PyQt6 with WebEngine is required but could not be imported "
        f"({overlay_host._QT_IMPORT_ERROR}).\n"
        "Install everything with: pip install -r requirements.txt\n"
    )
    raise SystemExit(1)

from PyQt6.QtCore import QObject, QTimer, QUrl, pyqtSignal  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from nl_logger import setup_logging  # noqa: E402
from splash import SplashScreen  # noqa: E402
from updater import AutoUpdater, UpdateInfo, ask_install  # noqa: E402
from fov_overlay import FovOverlayWindow  # noqa: E402
from fov_overlay import FovOverlayWindow  # noqa: E402

ROOT = Path(__file__).resolve().parent
WS_PORT = 8767      # matches app.py
HTTP_PORT = 8765    # matches app.py
BACKEND_START_TIMEOUT_S = 10.0
MIN_SPLASH_MS = 1200  # keep the splash on screen long enough to read

log = logging.getLogger("main")


class _NoBrowser:
    """Stands in for the webbrowser module: the overlay replaces the browser menu."""

    @staticmethod
    def open(*_args, **_kwargs) -> bool:
        return False


def _port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.2):
            return True
    except OSError:
        return False


# ============================================================ background startup
class _Bridge(QObject):
    """Signals from the startup thread to the Qt main thread (queued connections)."""

    progress = pyqtSignal(float, str)
    ask_update = pyqtSignal(object)      # UpdateInfo
    restart_requested = pyqtSignal()
    backend_ready = pyqtSignal(str)      # warning text, empty when all is well


class _Startup(threading.Thread):
    """Runs the slow steps off the GUI thread: update check, config, backend."""

    def __init__(self, bridge: _Bridge, args: argparse.Namespace) -> None:
        super().__init__(name="hud-startup", daemon=True)
        self.bridge = bridge
        self.args = args
        self.updater = AutoUpdater()
        self.warning = ""
        self._answer = False
        self._answer_event = threading.Event()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task | None = None
        self._backend_thread: threading.Thread | None = None

    # The GUI thread answers the update dialog through this.
    def set_update_answer(self, accepted: bool) -> None:
        self._answer = accepted
        self._answer_event.set()

    def run(self) -> None:
        try:
            self.bridge.progress.emit(5.0, "Initializing...")
            if not self.args.no_update and self._maybe_update():
                return  # restart requested; the GUI thread exits

            self.bridge.progress.emit(25.0, "Loading config...")
            self._load_config()

            self.bridge.progress.emit(45.0, "Starting backend...")
            self._start_backend()
        except Exception:
            log.exception("Startup failed")
            self.warning = self.warning or "Startup error, see log"
        self.bridge.progress.emit(85.0, "Starting overlay...")
        self.bridge.backend_ready.emit(self.warning)

    # -------------------------------------------------------------- steps
    def _maybe_update(self) -> bool:
        """Returns True when an update was installed and the app must restart."""
        self.bridge.progress.emit(12.0, "Checking for updates...")
        info: UpdateInfo | None = self.updater.check_for_updates()
        if info is None:
            return False

        self._answer_event.clear()
        self.bridge.ask_update.emit(info)
        self._answer_event.wait()
        if not self._answer:
            log.info("Update %s postponed by user", info.remote[:7])
            return False

        self.bridge.progress.emit(18.0, "Installing update...")
        if not self.updater.download_and_install(info):
            self.warning = "Update failed; running current version"
            return False

        self.bridge.restart_requested.emit()
        return True

    def _load_config(self) -> None:
        try:
            from config_manager import ConfigManager

            ConfigManager()  # validates config.json before the backend reads it
        except Exception as exc:
            log.exception("Config load failed")
            self.warning = f"Config error: {exc}"

    def _start_backend(self) -> None:
        try:
            import app as backend  # app.py: WebSocket + HTTP servers
        except Exception as exc:
            log.exception("Backend import failed")
            self.warning = f"Backend unavailable: {exc}"
            return

        backend.webbrowser = _NoBrowser  # do not open a browser tab; the overlay is the UI
        backend_args = argparse.Namespace(no_vision=self.args.no_vision)

        def runner() -> None:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            self._loop = loop
            task = loop.create_task(backend._main(backend_args))
            self._task = task
            try:
                loop.run_until_complete(task)
            except asyncio.CancelledError:
                pass
            except Exception:
                log.exception("Backend stopped with an error")
            finally:
                for engine in (getattr(backend, "input_eng", None), getattr(backend, "vision", None)):
                    if engine is not None:
                        try:
                            engine.stop()
                        except Exception:
                            log.exception("Engine stop failed")
                loop.close()

        self._backend_thread = threading.Thread(target=runner, name="hud-backend", daemon=True)
        self._backend_thread.start()

        deadline = time.monotonic() + BACKEND_START_TIMEOUT_S
        while time.monotonic() < deadline:
            if not self._backend_thread.is_alive():
                self.warning = "Backend stopped during startup"
                return
            if _port_open(WS_PORT) and _port_open(HTTP_PORT):
                return
            time.sleep(0.1)
        self.warning = "Backend slow to start"

    # ---------------------------------------------------------- shutdown
    def stop_backend(self, timeout: float = 3.0) -> None:
        loop, task = self._loop, self._task
        if loop is not None and task is not None and not loop.is_closed():
            try:
                loop.call_soon_threadsafe(task.cancel)
            except RuntimeError:  # loop already closed
                pass
        if self._backend_thread is not None:
            self._backend_thread.join(timeout)


# ============================================================ GUI controller
class _Hud(QObject):
    """Owns the splash, the overlay and the startup thread. Lives on the GUI thread."""

    def __init__(self, app: QApplication, args: argparse.Namespace) -> None:
        super().__init__()
        self.app = app
        self.args = args
        self.splash = SplashScreen()
        self.overlay = None
        self.hotkeys = None
        self._signals = None
        self._tray = None
        self._sigint_tick = None
        self._started_at = time.monotonic()
        self._overlay_built = False

        self.bridge = _Bridge()
        self.bridge.progress.connect(self._on_progress)
        self.bridge.ask_update.connect(self._on_ask_update)
        self.bridge.restart_requested.connect(self._on_restart_requested)
        self.bridge.backend_ready.connect(self._on_backend_ready)

        self.startup = _Startup(self.bridge, args)

    def start(self) -> None:
        self.splash.setStatus("Initializing...")
        self.splash.setProgress(0)
        self.splash.fadeIn()
        self.startup.start()

    # ----------------------------------------------------- startup slots
    def _on_progress(self, percent: float, text: str) -> None:
        self.splash.setProgress(percent)
        self.splash.setStatus(text)

    def _on_ask_update(self, info: UpdateInfo) -> None:
        accepted = ask_install(info, parent=None)
        self.startup.set_update_answer(accepted)

    def _on_restart_requested(self) -> None:
        log.info("Restarting after update")
        self.startup.updater.restart()
        self.app.quit()

    def _on_backend_ready(self, warning: str) -> None:
        if not self._overlay_built:
            try:
                self._build_overlay()
            except Exception as exc:
                log.exception("Overlay failed to start")
                warning = warning or f"Overlay failed: {exc}"

        status = warning or "Ready"
        elapsed_ms = (time.monotonic() - self._started_at) * 1000.0
        delay_ms = max(0, int(MIN_SPLASH_MS - elapsed_ms))
        QTimer.singleShot(delay_ms, lambda: self.splash.finish(status))

        if self._overlay_built and self.args.show:
            self.overlay.show_overlay()

    # ------------------------------------------------------ overlay build
    def _build_overlay(self) -> None:
        """Same wiring as overlay_host.main(), on the QApplication that already exists."""
        import app as backend
        config = backend.config
        self.overlay = overlay_host.OverlayWindow(
            config, QUrl.fromLocalFile(str(overlay_host.MENU_HTML))
        )

        attach_title = self.args.attach or config.get("attach_title")
        if attach_title:
            self.overlay.attach_to_title(str(attach_title))

        self._signals = overlay_host.HotkeySignals()
        self._signals.toggle.connect(self.overlay.toggle_overlay)
        self._signals.escape.connect(self.overlay.on_escape)

        self.hotkeys = overlay_host.HotkeyController(config, self._signals)
        self.hotkeys.start()

        self._tray = overlay_host.build_tray(self.app, self.overlay)

        # FOV circle overlay (transparent, click-through, always-on-top)
        self._fov_overlay = FovOverlayWindow(lambda: config.active_profile)
        self._fov_overlay.start()

        self._overlay_built = True
        log.info("Overlay ready. Hotkey toggles it; Escape hides it; quit from tray or Ctrl+C.")

    # ------------------------------------------------------------ shutdown
    def shutdown(self) -> None:
        if self.hotkeys is not None:
            self.hotkeys.stop()
        if self.overlay is not None:
            self.overlay.shutdown()
        if hasattr(self, '_fov_overlay'):
            self._fov_overlay.stop()
        self.startup.stop_backend()
        log.info("Shut down")


def _install_signal_handlers(app: QApplication) -> QTimer:
    """Route Ctrl+C and SIGTERM to a clean app.quit().

    Qt's event loop blocks Python signal handlers, so a no-op timer keeps them running.
    """
    def _quit(*_args) -> None:
        app.quit()

    signal.signal(signal.SIGINT, _quit)
    try:
        signal.signal(signal.SIGTERM, _quit)
    except (AttributeError, ValueError):  # not available on this platform
        pass
    tick = QTimer()
    tick.start(200)
    tick.timeout.connect(lambda: None)
    return tick


# ================================================================== main
def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="NeverMiss: splash, backend and overlay")
    parser.add_argument("--show", action="store_true", help="start with the overlay visible")
    parser.add_argument("--attach", metavar="TITLE", help="dock beside a window whose title or exe name starts with TITLE")
    parser.add_argument("--no-vision", action="store_true", help="backend without screen capture")
    parser.add_argument("--no-update", action="store_true", help="skip the startup update check")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    return parser.parse_args(argv)


_instance_lock_sock = None

def main(argv: list[str] | None = None) -> int:
    global _instance_lock_sock
    args = _parse_args(argv)
    log_file = setup_logging(verbose=args.verbose)
    log.info("Log file: %s", log_file)

    # Single instance lock — prevent opening two copies
    try:
        _instance_lock_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _instance_lock_sock.bind(("127.0.0.1", 18921))
        _instance_lock_sock.listen(1)
    except OSError:
        print("NeverMiss is already running.")
        return 0

    if overlay_host.ConfigManager is None:
        log.error("config_manager.py could not be imported: %s", overlay_host._CONFIG_IMPORT_ERROR)
        return 1
    if not overlay_host.MENU_HTML.exists():
        log.error("Menu page not found: %s", overlay_host.MENU_HTML)
        return 1

    app = QApplication(sys.argv[:1])
    app.setApplicationName("NeverMiss")
    app.setQuitOnLastWindowClosed(False)  # closing the splash or hiding the overlay must not quit

    sigint_tick = _install_signal_handlers(app)
    hud = _Hud(app, args)
    app.aboutToQuit.connect(hud.shutdown)
    hud._sigint_tick = sigint_tick  # keep the timer alive for the whole event loop
    hud.start()

    code = app.exec()
    return code


if __name__ == "__main__":
    sys.exit(main())
