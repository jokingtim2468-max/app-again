"""Desktop app entry: own window, no console, self-updating.
Data (trade database, logs) lives in %LOCALAPPDATA%\\Polybot so updates never touch it."""
from __future__ import annotations
import os, shutil, socket, sys, threading, time
from pathlib import Path

PORT = 8000


def data_dir() -> Path:
    base = os.getenv("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    d = Path(base) / "Polybot"
    d.mkdir(parents=True, exist_ok=True)
    return d


def bundle_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def prepare(d: Path) -> None:
    """Work from the data dir; frozen strategy params ship with each version and are refreshed."""
    src = bundle_dir() / "params" / "frozen.json"
    (d / "params").mkdir(exist_ok=True)
    if src.exists() and src.resolve() != (d / "params" / "frozen.json").resolve():
        shutil.copyfile(src, d / "params" / "frozen.json")
    os.chdir(d)


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main() -> None:
    d = data_dir()
    logf = open(d / "polybot.log", "a", buffering=1, encoding="utf-8")
    if getattr(sys, "frozen", False):
        sys.stdout = sys.stderr = logf  # windowed apps have no console
    log = lambda m: print(time.strftime("%Y-%m-%d %H:%M:%S"), m, file=logf)
    from . import updater
    from .version import __version__
    log(f"start {__version__}")
    if updater.check_and_apply(relaunch=True, log=log):
        return  # installer replaces files, then reopens the app
    prepare(d)
    url = f"http://127.0.0.1:{PORT}"
    if not port_open(PORT):  # otherwise another copy is already running: just show it
        import uvicorn
        from .server import app
        srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_config=None))
        threading.Thread(target=srv.run, daemon=True).start()
        for _ in range(100):
            if port_open(PORT):
                break
            time.sleep(0.1)
    try:
        import webview
        webview.create_window(f"Polybot {__version__}", url, width=1340, height=920, min_size=(900, 600))
        webview.start()
    except Exception as e:  # no WebView2 runtime: fall back to the browser plus a small control window
        log(f"window fallback: {e!r}")
        import tkinter as tk, webbrowser
        webbrowser.open(url)
        root = tk.Tk(); root.title("Polybot")
        tk.Label(root, text="Polybot is running in your browser.\nClose this window to stop it.", padx=24, pady=16).pack()
        tk.Button(root, text="Open Polybot", command=lambda: webbrowser.open(url)).pack(pady=(0, 16))
        root.mainloop()
    log("closing")
    updater.check_and_apply(relaunch=False, log=log)
    os._exit(0)


if __name__ == "__main__":
    main()
