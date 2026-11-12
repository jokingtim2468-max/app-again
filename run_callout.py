"""Entry point for the packaged engine (callout-engine.exe).

The Windows build has no console window at all (PyInstaller --windowed), so print() would fail:
send output nowhere when there is no console."""
import os
import sys

for name in ("stdout", "stderr"):
    if getattr(sys, name) is None:
        setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))

from callout_master.__main__ import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
