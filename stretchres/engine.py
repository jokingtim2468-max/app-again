"""Applies / reverts the stretched resolution, and in Auto mode watches which window is focused.

Safety: every monitor we change is written to applied_state.json before the change, so if the
app crashes the next launch puts the monitors back.
"""
import json
import logging
import os
import threading
import time

from . import focus
from .display import DisplayError, Mode
from .paths import applied_state_file

log = logging.getLogger("stretchres.engine")


class Engine:
    def __init__(self, backend, cfg, on_change=None):
        self.backend = backend
        self.cfg = cfg
        self.on_change = on_change or (lambda: None)
        self.monitors = []
        self.applied = {}          # monitor id -> native Mode
        self.last_error = ""
        self.focused_exe = ""
        self.game_focused = False
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread = None
        self._lost_since = None

    # ---------- monitors ----------
    def refresh_monitors(self):
        try:
            self.monitors = self.backend.list_monitors()
            log.info("Monitors: %s", "; ".join(f"{m.label} {m.current} (saved {m.native})" for m in self.monitors) or "none")
        except Exception as e:
            log.error("Could not list monitors: %s", e)
            self.monitors = []
        return self.monitors

    def targets(self):
        ids = set(self.cfg.monitors)
        chosen = [m for m in self.monitors if m.id in ids]
        if not chosen:
            chosen = [m for m in self.monitors if m.primary][:1]
        return chosen

    # ---------- crash recovery ----------
    def _save_state(self):
        data = {mid: [m.width, m.height, m.refresh] for mid, m in self.applied.items()}
        path = applied_state_file()
        if data:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
        elif os.path.exists(path):
            os.remove(path)

    def recover(self):
        path = applied_state_file()
        if not os.path.exists(path):
            return False
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
        for mid, (w, h, r) in data.items():
            try:
                self.backend.revert(mid, Mode(w, h, r))
                log.warning("Restored %s after an unclean exit", mid)
            except Exception as e:
                log.error("Could not restore %s: %s", mid, e)
        try:
            os.remove(path)
        except OSError:
            pass
        return bool(data)

    # ---------- apply / revert ----------
    @property
    def is_applied(self):
        return bool(self.applied)

    def apply(self):
        with self._lock:
            mode = Mode(int(self.cfg.width), int(self.cfg.height), int(self.cfg.refresh or 0))
            errors = []
            for mon in self.targets():
                if mon.id in self.applied:
                    continue
                self.applied[mon.id] = mon.native
                self._save_state()
                try:
                    self.backend.apply(mon, mode, self.cfg.scaling)
                except (DisplayError, OSError) as e:
                    self.applied.pop(mon.id, None)
                    self._save_state()
                    errors.append(str(e))
                    log.error("Apply failed: %s", e)
            self.last_error = " | ".join(errors)
            self.on_change()
            return not errors

    def revert(self):
        with self._lock:
            errors = []
            for mid, native in list(self.applied.items()):
                try:
                    self.backend.revert(mid, native)
                    self.applied.pop(mid, None)
                except (DisplayError, OSError) as e:
                    errors.append(str(e))
                    log.error("Revert failed: %s", e)
            self._save_state()
            self.last_error = " | ".join(errors)
            self.on_change()
            return not errors

    def toggle(self):
        return self.revert() if self.is_applied else self.apply()

    # ---------- auto mode watcher ----------
    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="focus-watcher", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _loop(self):
        log.info("Focus watcher started")
        while not self._stop.is_set():
            try:
                self._tick()
            except Exception:
                log.exception("Watcher error")
            self._stop.wait(0.4)

    def _tick(self):
        exe = focus.foreground_exe()
        focused = focus.matches(exe, self.cfg.game_exes)
        changed = exe != self.focused_exe or focused != self.game_focused
        self.focused_exe, self.game_focused = exe, focused
        if changed:
            log.debug("Focused: %s (game=%s)", exe or "-", focused)
            self.on_change()
        if self.cfg.mode != "auto":
            self._lost_since = None
            return
        if focused:
            self._lost_since = None
            if not self.is_applied:
                log.info("Game focused (%s) - applying stretched resolution", exe)
                self.apply()
        elif self.is_applied:
            # Alt-tab grace period so quick switches don't flicker the monitor
            now = time.monotonic()
            if self._lost_since is None:
                self._lost_since = now
            elif (now - self._lost_since) * 1000 >= self.cfg.revert_delay_ms:
                log.info("Game lost focus (now %s) - reverting", exe or "desktop")
                self._lost_since = None
                self.revert()
