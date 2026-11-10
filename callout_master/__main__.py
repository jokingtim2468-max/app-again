from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, updater
from .config import Config, default_data_dir
from .monitor import Monitor


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="callout-master", description="Meme coin momentum callouts")
    p.add_argument("command", nargs="?", default="run", choices=["run", "once", "stats"],
                   help="run = monitor forever (default), once = single scan, stats = callout track record")
    p.add_argument("--data-dir", type=Path, default=default_data_dir())
    p.add_argument("--version", action="version", version=__version__)
    args = p.parse_args(argv)

    args.data_dir.mkdir(parents=True, exist_ok=True)
    cfg = Config.load(args.data_dir)
    monitor = Monitor(cfg, args.data_dir)

    if args.command == "stats":
        print(json.dumps(monitor.tracker.stats(), indent=2))
        return 0
    if args.command == "once":
        sent = monitor.poll()
        print(f"Scanned {len(monitor.watch)} tokens, {len(sent)} alerts.")
        return 0

    print(f"Callout Master {__version__} - settings: {args.data_dir / 'config.json'}")
    if cfg.auto_update and updater.check_and_update():
        return 0
    try:
        monitor.run_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
