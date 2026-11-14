"""Logging: rotating file on disk plus an in-memory buffer the Logs tab shows."""
import collections
import logging
import logging.handlers
import os
import sys
import threading

from . import APP_NAME, __version__, BUILD_BRANCH
from .paths import log_dir

log = logging.getLogger("stretchres")
_FMT = "%(asctime)s  %(levelname)-7s  %(name)s: %(message)s"


class MemoryHandler(logging.Handler):
    def __init__(self, capacity=2000):
        super().__init__()
        self.lines = collections.deque(maxlen=capacity)
        self.listeners = []
        self.setFormatter(logging.Formatter(_FMT, "%H:%M:%S"))

    def emit(self, record):
        try:
            line = self.format(record)
        except Exception:
            return
        self.lines.append((record.levelno, line))
        for cb in list(self.listeners):
            try:
                cb(record.levelno, line)
            except Exception:
                pass


memory = MemoryHandler()


def setup():
    root = logging.getLogger("stretchres")
    if root.handlers:
        return os.path.join(log_dir(), "stretchres.log")
    root.setLevel(logging.DEBUG)
    path = os.path.join(log_dir(), "stretchres.log")
    fh = logging.handlers.RotatingFileHandler(path, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    fh.setFormatter(logging.Formatter(_FMT))
    fh.setLevel(logging.DEBUG)
    root.addHandler(fh)
    memory.setLevel(logging.INFO)
    root.addHandler(memory)
    if sys.stderr is not None:
        sh = logging.StreamHandler()
        sh.setFormatter(logging.Formatter(_FMT, "%H:%M:%S"))
        sh.setLevel(logging.INFO)
        root.addHandler(sh)

    def excepthook(exc_type, exc, tb):
        root.critical("Uncaught exception", exc_info=(exc_type, exc, tb))

    def thread_hook(args):
        root.critical("Uncaught exception in thread %s", args.thread.name if args.thread else "?",
                      exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    sys.excepthook = excepthook
    threading.excepthook = thread_hook
    root.info("%s %s starting (branch %s, %s, Python %s)", APP_NAME, __version__, BUILD_BRANCH,
              sys.platform, sys.version.split()[0])
    return path
