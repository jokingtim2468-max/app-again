"""
config_manager.py — JSON-backed profile configuration system.

Reads/writes config.json with profile support, keybinds, FOV radius,
pull strength, and active-profile switching.
"""

import json
import os
import copy
import threading
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config.json"

DEFAULT_PROFILE = {
    "toggle_key": "MOUSE 2",
    "toggle_mode": "hold",
    "fov_radius": 320,
    "pull_strength": 0.55,
    "enabled": False,
    # --- Human motion simulation ---
    "humanize_intensity": 0.6,
    "tremor_amount": 0.4,
    "overshoot_amount": 0.15,
    "breathing_amount": 0.3,
    "reaction_jitter": 0.3,
    "fatigue_level": 0.0,
    "smoothing": 0.7,
    # --- Visual overlay settings ---
    "show_box": True,
    "show_skeleton": True,
    "show_fov": True,
    "box_color": "#FF0040",
    "skeleton_color": "#00FF88",
    "fov_color": "#9D7BEA",
    "box_thickness": 2,
    "skeleton_thickness": 2,
    "fov_opacity": 0.25,
}

DEFAULT_CONFIG = {
    "active_profile": "default",
    "profiles": {
        "default": copy.deepcopy(DEFAULT_PROFILE),
    },
}


class ConfigManager:
    """Thread-safe JSON configuration manager with profile support."""

    def __init__(self, path: str | Path | None = None):
        self._path = Path(path) if path else CONFIG_PATH
        self._lock = threading.Lock()
        self._data: dict = {}
        self._load()

    # ------------------------------------------------------------------ disk
    def _load(self):
        """Load config from disk, creating defaults if missing or corrupt."""
        if self._path.exists():
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
                # Ensure required keys exist
                self._data.setdefault("active_profile", "default")
                self._data.setdefault("profiles", {})
                if "default" not in self._data["profiles"]:
                    self._data["profiles"]["default"] = copy.deepcopy(DEFAULT_PROFILE)
                return
            except (json.JSONDecodeError, KeyError):
                pass
        self._data = copy.deepcopy(DEFAULT_CONFIG)
        self._save()

    def _save(self):
        """Persist current state to disk."""
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2)

    # ------------------------------------------------------------ profiles
    @property
    def active_profile_name(self) -> str:
        return self._data["active_profile"]

    @property
    def active_profile(self) -> dict:
        name = self.active_profile_name
        return self._data["profiles"].get(name, copy.deepcopy(DEFAULT_PROFILE))

    def list_profiles(self) -> list[str]:
        with self._lock:
            return list(self._data["profiles"].keys())

    def create_profile(self, name: str) -> bool:
        """Create a new profile from defaults.  Returns False if it already exists."""
        with self._lock:
            if name in self._data["profiles"]:
                return False
            self._data["profiles"][name] = copy.deepcopy(DEFAULT_PROFILE)
            self._save()
            return True

    def delete_profile(self, name: str) -> bool:
        """Delete a profile (cannot delete 'default')."""
        with self._lock:
            if name == "default" or name not in self._data["profiles"]:
                return False
            del self._data["profiles"][name]
            if self._data["active_profile"] == name:
                self._data["active_profile"] = "default"
            self._save()
            return True

    def switch_profile(self, name: str) -> bool:
        with self._lock:
            if name not in self._data["profiles"]:
                return False
            self._data["active_profile"] = name
            self._save()
            return True

    # -------------------------------------------------------- field access
    def get(self, key: str):
        """Get a field from the active profile."""
        with self._lock:
            return self.active_profile.get(key)

    def set(self, key: str, value) -> None:
        """Set a field on the active profile and persist."""
        with self._lock:
            name = self.active_profile_name
            if name not in self._data["profiles"]:
                self._data["profiles"][name] = copy.deepcopy(DEFAULT_PROFILE)
            self._data["profiles"][name][key] = value
            self._save()

    def update_profile(self, updates: dict) -> None:
        """Merge multiple fields into the active profile."""
        with self._lock:
            name = self.active_profile_name
            prof = self._data["profiles"].setdefault(name, copy.deepcopy(DEFAULT_PROFILE))
            prof.update(updates)
            self._save()

    def get_full_state(self) -> dict:
        """Return the full config snapshot for the WebSocket bridge."""
        with self._lock:
            return copy.deepcopy(self._data)

    def reset_profile(self, name: str | None = None) -> None:
        """Reset a profile (or the active one) to defaults."""
        with self._lock:
            target = name or self.active_profile_name
            self._data["profiles"][target] = copy.deepcopy(DEFAULT_PROFILE)
            self._save()
