"""Linux (X11) backend using xrandr. This is the test build.

Stretch: keep the monitor's native mode and use `--scale-from WxH`, so the desktop is WxH and
X stretches it to fill the panel (no black bars, nothing shrinks).
Wayland sessions cannot be changed by xrandr; the backend reports that.
"""
import logging
import os
import re
import shutil
import subprocess

from . import Backend, DisplayError, Mode, Monitor

log = logging.getLogger("stretchres.display.linux")

_OUT = re.compile(r"^(\S+) connected( primary)?(?: (\d+)x(\d+)\+\d+\+\d+)?")
_MODE = re.compile(r"^\s+(\d+)x(\d+)i?\s+(.*)$")


def _run(args):
    p = subprocess.run(args, capture_output=True, text=True, timeout=10)
    if p.returncode != 0:
        msg = ((p.stderr or p.stdout).strip() or f"{args[0]} failed").splitlines()[0]
        raise DisplayError(f"xrandr refused the change ({msg}). Your X driver may not support scaling.")
    return p.stdout


class LinuxBackend(Backend):
    name = "Linux (X11 / xrandr)"
    can_stretch = True

    def __init__(self):
        self._native = {}  # output -> (Mode) recorded the first time we see it
        if os.environ.get("XDG_SESSION_TYPE") == "wayland":
            self.note = "Wayland session: xrandr changes only affect X11 apps. Log in with an X11 session."
        if not shutil.which("xrandr"):
            self.note = "xrandr is not installed (sudo apt install x11-xserver-utils)."

    def list_monitors(self):
        if not shutil.which("xrandr"):
            raise DisplayError("xrandr not found")
        text = _run(["xrandr", "--query"])
        monitors, cur = [], None
        for line in text.splitlines():
            m = _OUT.match(line)
            if m:
                cur = Monitor(id=m.group(1), name=m.group(1), primary=bool(m.group(2)),
                              current=Mode(int(m.group(3) or 0), int(m.group(4) or 0)),
                              native=Mode(0, 0), modes=[])
                monitors.append(cur)
                continue
            if not line.startswith(" ") or cur is None:
                if not line.startswith(" "):
                    cur = None
                continue
            mm = _MODE.match(line)
            if not mm:
                continue
            w, h, rest = int(mm.group(1)), int(mm.group(2)), mm.group(3)
            for tok in re.findall(r"\d+(?:\.\d+)?[*+ ]*", rest):
                hz = int(round(float(re.match(r"\d+(?:\.\d+)?", tok).group())))
                cur.modes.append(Mode(w, h, hz))
                if "*" in tok:
                    cur.current = Mode(w, h, hz)
                if "+" in tok and not cur.native.width:
                    cur.native = Mode(w, h, hz)
        for mon in monitors:
            if not mon.native.width:
                mon.native = mon.modes[0] if mon.modes else mon.current
            self._native.setdefault(mon.id, mon.native)
            mon.native = self._native[mon.id]
            if not mon.primary and len(monitors) == 1:
                mon.primary = True
        if monitors and not any(m.primary for m in monitors):
            monitors[0].primary = True
        return monitors

    def apply(self, monitor, mode, scaling):
        native = self._native.get(monitor.id, monitor.native)
        if scaling == "stretch":
            args = ["xrandr", "--output", monitor.id, "--mode", f"{native.width}x{native.height}",
                    "--scale-from", f"{mode.width}x{mode.height}"]
        else:
            # Let the monitor do the scaling: real mode change, must exist in the mode list
            if not any(m.width == mode.width and m.height == mode.height for m in monitor.modes):
                raise DisplayError(f"{mode.width}x{mode.height} is not a mode of {monitor.id}; use Stretch.")
            args = ["xrandr", "--output", monitor.id, "--mode", f"{mode.width}x{mode.height}",
                    "--scale", "1x1"]
        if mode.refresh:
            args += ["--rate", str(mode.refresh)]
        _run(args)
        log.info("Applied %s (%s) to %s", mode, scaling, monitor.id)

    def revert(self, monitor_id, original=None):
        native = original or self._native.get(monitor_id)
        args = ["xrandr", "--output", monitor_id, "--scale", "1x1"]
        if native and native.width:
            args += ["--mode", f"{native.width}x{native.height}"]
            if native.refresh:
                args += ["--rate", str(native.refresh)]
        else:
            args += ["--auto"]
        _run(args)
        log.info("Reverted %s", monitor_id)
