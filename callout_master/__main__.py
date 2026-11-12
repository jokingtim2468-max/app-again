from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import webbrowser
from pathlib import Path

from . import __version__, diagnostics, updater
from .config import Config, default_data_dir
from .monitor import Monitor

UPDATE_LAUNCHED = 10  # exit code telling the app window an installer is taking over


def _exit_with(pid: int) -> None:
    """Wait for process `pid` to end, then stop this one. Never signals the other process."""
    import time
    if sys.platform == "win32":
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE only
        if handle:
            k32.WaitForSingleObject(handle, 0xFFFFFFFF)
            os._exit(0)
        os._exit(0)  # it is already gone
    while True:
        if not os.path.exists(f"/proc/{pid}"):
            os._exit(0)
        time.sleep(2)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="callout-engine", description="Meme coin momentum callouts")
    p.add_argument("command", nargs="?", default="serve", choices=["serve", "run", "once", "stats", "update", "backtest", "decisions"],
                   help="serve = monitor + app page (default), run = console only, once = single scan, "
                        "stats = callout track record, update = install a newer release if there is one")
    p.add_argument("--data-dir", type=Path, default=default_data_dir())
    p.add_argument("--port", type=int, help="serve: port for the app page")
    p.add_argument("--open", action="store_true", help="serve: open the page in your browser")
    p.add_argument("--exit-with-parent", action="store_true", help="serve: stop when stdin closes")
    p.add_argument("--parent-pid", type=int, help="serve: stop when this process (the app window) ends")
    p.add_argument("--relaunch", action="store_true", help="update: start the app again afterwards")
    p.add_argument("--refresh", action="store_true", help="backtest: download fresh charts")
    p.add_argument("--version", action="version", version=__version__)
    args = p.parse_args(argv)

    args.data_dir.mkdir(parents=True, exist_ok=True)
    diagnostics.setup_logging(args.data_dir)
    sys.excepthook = lambda *exc: diagnostics.log.critical("crashed", exc_info=exc)
    cfg = Config.load(args.data_dir)

    if args.command == "backtest":
        from . import backtest
        _, _, text = backtest.main(args.data_dir / "backtest", refresh=args.refresh)
        print(text)
        return 0
    if args.command == "decisions":
        from . import decisions
        print(decisions.summary(decisions.load(args.data_dir / "logs")))
        return 0
    if args.command == "update":
        return UPDATE_LAUNCHED if cfg.auto_update and updater.check_and_update(args.relaunch) else 0

    monitor = Monitor(cfg, args.data_dir)
    if args.command == "stats":
        print(json.dumps(monitor.tracker.stats(), indent=2))
        return 0
    if args.command == "once":
        sent = monitor.poll()
        print(f"Scanned {len(monitor.watch)} tokens, {len(sent)} alerts.")
        return 0

    if args.command == "serve":
        from .server import make_server
        server = make_server(monitor, args.port or cfg.port)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_address[1]}/"
        print(f"Callout Master {__version__} - open {url}", flush=True)
        if args.parent_pid:  # the app window: when it goes away, so do we
            threading.Thread(target=_exit_with, args=(args.parent_pid,), daemon=True).start()
        elif args.exit_with_parent and sys.stdin is not None:
            threading.Thread(target=lambda: (sys.stdin.buffer.read(), os._exit(0)), daemon=True).start()
        if args.open:
            webbrowser.open(url)
    try:
        monitor.run_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
