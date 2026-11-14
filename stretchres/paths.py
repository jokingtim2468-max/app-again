"""Per-user folders for config, state and logs."""
import os
import sys

from . import APP_NAME


def data_dir():
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        path = os.path.join(base, APP_NAME)
    elif sys.platform == "darwin":
        path = os.path.expanduser(f"~/Library/Application Support/{APP_NAME}")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        path = os.path.join(base, APP_NAME.lower())
    os.makedirs(path, exist_ok=True)
    return path


def log_dir():
    if sys.platform == "darwin":
        path = os.path.expanduser(f"~/Library/Logs/{APP_NAME}")
    elif sys.platform == "win32":
        path = os.path.join(data_dir(), "logs")
    else:
        base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
        path = os.path.join(base, APP_NAME.lower(), "logs")
    os.makedirs(path, exist_ok=True)
    return path


def config_file():
    return os.path.join(data_dir(), "config.json")


def applied_state_file():
    return os.path.join(data_dir(), "applied_state.json")
