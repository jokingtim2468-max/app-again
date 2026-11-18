"""
nl_logger.py — centralized logging for NeverLose.

Writes logs to:
  1. Console (stderr)
  2. A rotating file inside ~/Desktop/NeverLose_Logs/

Call setup_logging() once at startup. Every module then uses the standard
logging module as usual (logging.getLogger(__name__)).
"""

from __future__ import annotations

import logging
import os
import platform
import sys
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_NAME = "NeverLose"
LOG_DIR_NAME = f"{APP_NAME}_Logs"
MAX_BYTES = 5 * 1024 * 1024  # 5 MB per file
BACKUP_COUNT = 5


def _log_dir() -> Path:
    """Return ~/Desktop/NeverLose_Logs/, creating it if needed."""
    desktop = Path.home() / "Desktop"
    if not desktop.exists():
        desktop = Path.home()
    d = desktop / LOG_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def setup_logging(*, verbose: bool = False) -> Path:
    """Configure root logger with console + rotating file handlers.

    Returns the path to the current log file.
    """
    level = logging.DEBUG if verbose else logging.INFO
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)-7s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    log_dir = _log_dir()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = log_dir / f"neverlose_{stamp}.log"

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    # console
    ch = logging.StreamHandler(sys.stderr)
    ch.setLevel(level)
    ch.setFormatter(fmt)
    root.addHandler(ch)

    # file
    fh = RotatingFileHandler(
        str(log_file), maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    log = logging.getLogger("nl_logger")
    log.info("NeverLose v%s starting", _version())
    log.info("Log file: %s", log_file)
    log.info("Platform: %s %s", platform.system(), platform.release())
    log.info("Python: %s", sys.version.split()[0])

    return log_file


def _version() -> str:
    try:
        v = (Path(__file__).resolve().parent / "VERSION").read_text().strip()[:12]
        return v or "dev"
    except Exception:
        return "dev"
