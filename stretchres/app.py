"""App startup: loading screen stages, then the main window. Always reverts the screen on exit."""
import atexit
import logging
import threading
import tkinter as tk

from . import __version__, logsys, shortcuts, updater
from .config import Config
from .display import get_backend
from .engine import Engine
from .hotkeys import Hotkeys

log = logging.getLogger("stretchres.app")


def main():
    log_path = logsys.setup()
    root = tk.Tk()
    root.withdraw()
    from .ui.splash import Splash
    splash = Splash(root, __version__)

    splash.step(0.10, "Loading settings")
    cfg = Config.load()

    splash.step(0.25, "Starting display backend")
    backend = get_backend()
    log.info("Display backend: %s", backend.name)

    window = {}
    engine = Engine(backend, cfg, on_change=lambda: window.get("w") and window["w"].mark_dirty())

    splash.step(0.40, "Restoring monitors from last session")
    if engine.recover():
        log.warning("Monitors were left stretched by a previous run; they have been restored.")

    splash.step(0.55, "Detecting monitors")
    engine.refresh_monitors()

    splash.step(0.70, "Setting up shortcuts")
    shortcuts.ensure_desktop_shortcut()

    update_info = None
    if cfg.auto_check_updates:
        splash.step(0.82, "Checking for updates")
        result = {}
        th = threading.Thread(target=lambda: result.update(info=updater.check(cfg.update_branch)), daemon=True)
        th.start()
        while th.is_alive():
            th.join(0.05)
            root.update()
        update_info = result.get("info")

    splash.step(0.95, "Starting focus watcher")
    engine.start()
    hk = Hotkeys(on_toggle=lambda: threading.Thread(target=engine.toggle, daemon=True).start(),
                 on_revert=lambda: threading.Thread(target=engine.revert, daemon=True).start())
    if cfg.hotkeys:
        hk.start()

    def shutdown():
        if shutdown.done:
            return
        shutdown.done = True
        log.info("Shutting down")
        hk.stop()
        engine.stop()
        if engine.is_applied:
            engine.revert()
    shutdown.done = False
    atexit.register(shutdown)

    splash.step(1.0, "Ready")
    root.after(250, splash.close)
    from .ui.main_window import MainWindow
    window["w"] = MainWindow(root, engine, cfg, log_path, update_info, on_quit=shutdown)
    root.report_callback_exception = lambda *exc: log.error("UI error", exc_info=exc)
    root.after(260, root.deiconify)
    try:
        root.mainloop()
    finally:
        shutdown()
