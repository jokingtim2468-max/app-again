"""First-run desktop shortcut on macOS (the Windows installer and Linux install.sh make their own)."""
import logging
import os
import sys

from . import FROZEN

log = logging.getLogger("stretchres.shortcuts")


def ensure_desktop_shortcut():
    if not (FROZEN and sys.platform == "darwin"):
        return
    exe = os.path.abspath(sys.executable)
    marker = ".app/Contents/MacOS"
    if marker not in exe:
        return
    bundle = exe.split(marker)[0] + ".app"
    link = os.path.expanduser("~/Desktop/StretchRes.app")
    if os.path.lexists(link):
        return
    try:
        os.symlink(bundle, link)
        log.info("Created desktop shortcut %s -> %s", link, bundle)
    except OSError as e:
        log.warning("Could not create desktop shortcut: %s", e)
