"""Engine entry for the desktop app (the window itself is the Rust shell in shell/).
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


UPDATE_STARTED = 10


def main() -> None:
    """Engine for the Rust window (shell/). Modes:
      --check-update [--no-relaunch]  exit code 10 if an installer was started
      --serve                         run the local server until killed"""
    d = data_dir()
    logf = open(d / "polybot.log", "a", buffering=1, encoding="utf-8")
    if getattr(sys, "frozen", False):
        sys.stdout = sys.stderr = logf  # no console in the installed app
    from . import activity

    def log(m):
        print(time.strftime("%Y-%m-%d %H:%M:%S"), m, file=logf)
        try:
            os.chdir(d); activity.record("app", m)
        except OSError:
            pass
    from . import updater
    from .version import __version__
    if "--check-update" in sys.argv:
        started = updater.check_and_apply(relaunch="--no-relaunch" not in sys.argv, log=log)
        sys.exit(UPDATE_STARTED if started else 0)
    log(f"engine start {__version__}")
    prepare(d)
    activity.prune()
    if port_open(PORT):
        log("port 8000 already in use; another engine is running"); return
    import uvicorn
    from .server import app
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_config=None)


if __name__ == "__main__":
    main()
