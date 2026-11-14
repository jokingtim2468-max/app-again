"""User settings, saved as JSON."""
import json
import logging
import os
from dataclasses import asdict, dataclass, field

from .paths import config_file

log = logging.getLogger("stretchres.config")


@dataclass
class Config:
    # Stretched resolution
    width: int = 1440
    height: int = 1080
    refresh: int = 0            # 0 = keep the monitor's current refresh rate
    scaling: str = "stretch"    # stretch | aspect | center
    # Which monitors to apply to (device ids); empty = primary only
    monitors: list = field(default_factory=list)
    # Mode: "manual" = Apply/Revert buttons, "auto" = only while the game window is focused
    mode: str = "auto"
    game_exes: list = field(default_factory=lambda: ["robrun"])  # substring match on exe name
    revert_delay_ms: int = 1200  # wait this long after the game loses focus before reverting
    # Hotkeys (Windows): Ctrl+Alt+F9 toggle, Ctrl+Alt+F10 emergency revert
    hotkeys: bool = True
    # Updates
    auto_check_updates: bool = True
    update_branch: str = ""     # empty = the branch this build came from

    @classmethod
    def load(cls):
        path = config_file()
        cfg = cls()
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                for k, v in data.items():
                    if hasattr(cfg, k):
                        setattr(cfg, k, v)
            except Exception:
                log.exception("Config file unreadable, using defaults")
        return cfg

    def save(self):
        path = config_file()
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2)
        os.replace(tmp, path)
        log.debug("Config saved")
