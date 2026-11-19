"""
Persistent config for BestAim.
Saves/loads JSON at ~/.bestaim_config.json.
"""
import json
import pathlib
import logging

logger = logging.getLogger(__name__)

CONFIG_PATH = pathlib.Path.home() / ".bestaim_config.json"

DEFAULTS: dict = {
    "fov":           150,
    "humanization":  50,
    "smoothing":     8,
    "aim_mode":      "head",    # "head" | "realistic"
    "keybind":       "RMB",
    "mode":          "hold",    # "hold" | "toggle"
    "auto_start":    True,
}


def load() -> dict:
    """Return config dict merged over defaults."""
    cfg = DEFAULTS.copy()
    try:
        if CONFIG_PATH.exists():
            with CONFIG_PATH.open() as f:
                data = json.load(f)
            if isinstance(data, dict):
                cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
            logger.debug("Config loaded from %s", CONFIG_PATH)
    except Exception as e:
        logger.warning("Config load failed (%s) — using defaults", e)
    return cfg


def save(cfg: dict) -> None:
    """Write cfg to disk; never raises."""
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2))
        logger.debug("Config saved to %s", CONFIG_PATH)
    except Exception as e:
        logger.warning("Config save failed: %s", e)
