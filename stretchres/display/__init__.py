"""Platform display backends. get_backend() returns the one for this OS."""
import sys
from dataclasses import dataclass, field


@dataclass
class Mode:
    width: int
    height: int
    refresh: int = 0

    def __str__(self):
        hz = f" @ {self.refresh} Hz" if self.refresh else ""
        return f"{self.width}x{self.height}{hz}"


@dataclass
class Monitor:
    id: str               # backend-specific device id (e.g. \\.\DISPLAY1, HDMI-1, CGDirectDisplayID)
    name: str             # friendly name
    primary: bool
    current: Mode
    native: Mode          # mode saved in the OS settings (what we revert to)
    modes: list = field(default_factory=list)  # list[Mode]

    @property
    def label(self):
        p = "  (primary)" if self.primary else ""
        return f"{self.name}{p}"


class DisplayError(Exception):
    pass


class Backend:
    name = "none"
    can_stretch = False   # True if the OS/GPU can be asked to stretch instead of letterbox
    note = ""

    def list_monitors(self):
        raise NotImplementedError

    def apply(self, monitor, mode, scaling):
        """Switch `monitor` to `mode`. scaling: stretch | aspect | center."""
        raise NotImplementedError

    def revert(self, monitor_id, original=None):
        """Put the monitor back to its saved (native) mode."""
        raise NotImplementedError


def get_backend():
    if sys.platform == "win32":
        from .windows import WindowsBackend
        return WindowsBackend()
    if sys.platform == "darwin":
        from .mac import MacBackend
        return MacBackend()
    from .linux import LinuxBackend
    return LinuxBackend()
