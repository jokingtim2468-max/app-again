"""
app_launcher.py — Window enumeration and app attachment for the overlay.

Enumerates visible application windows, provides search/filter,
and tracks the target window's position for overlay attachment.

Cross-platform: Win32 EnumWindows on Windows, wmctrl/xdotool on Linux (X11).

Notes:
- Windows: rectangles are physical pixels only when the host process is
  DPI-aware. This module does not change DPI awareness; the host application
  should set it before it creates windows.
- Linux: enumeration needs `wmctrl` and tracking needs `xdotool`, both on X11.
  Wayland sessions are not supported. Tracking runs one or two subprocesses per
  poll, so the real rate is lower than the requested rate on a loaded system.
- Run this file directly for a debugging listing of visible windows.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import NamedTuple, Optional

log = logging.getLogger(__name__)

__all__ = [
    "WindowInfo",
    "WindowTracker",
    "attach_overlay",
    "list_windows",
    "search_windows",
]

IS_WINDOWS = sys.platform == "win32"
IS_LINUX = sys.platform.startswith("linux")

Rect = tuple[int, int, int, int]  # (x, y, width, height), screen coordinates

_CMD_TIMEOUT_S = 2.0
_MAX_CONSECUTIVE_POLL_ERRORS = 10

# Resolved once at import so each poll does not search PATH again.
_WMCTRL = shutil.which("wmctrl") if IS_LINUX else None
_XDOTOOL = shutil.which("xdotool") if IS_LINUX else None

_warned_keys: set[str] = set()


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int          # Window handle (Windows) or X11 window ID (Linux)
    title: str         # Window title
    exe_name: str      # Process executable name (e.g. "chrome.exe"); may be empty
    pid: int           # Process ID (0 if unknown)
    rect: Rect         # (x, y, width, height)


class _WindowState(NamedTuple):
    alive: bool
    rect: Optional[Rect]
    foreground: bool
    minimized: bool
    monitor: Optional[int]  # HMONITOR on Windows; None where unavailable


def _warn_once(key: str, message: str, *args: object) -> None:
    if key not in _warned_keys:
        _warned_keys.add(key)
        log.warning(message, *args)


# ---------------------------------------------------------------------------
# Windows backend (Win32 via ctypes)
# ---------------------------------------------------------------------------

_WIN_READY = False

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    _GWL_EXSTYLE = -20
    _WS_EX_TOOLWINDOW = 0x00000080
    _DWMWA_CLOAKED = 14
    _PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    _MONITOR_DEFAULTTONEAREST = 2
    _DESKTOP_CLASSES = frozenset({"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"})

    class _RECT(ctypes.Structure):
        _fields_ = [
            ("left", wintypes.LONG),
            ("top", wintypes.LONG),
            ("right", wintypes.LONG),
            ("bottom", wintypes.LONG),
        ]

    _EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, wintypes.LPARAM)

    def _bind(func, argtypes, restype):
        func.argtypes = argtypes
        func.restype = restype
        return func

    try:
        _user32 = ctypes.WinDLL("user32", use_last_error=True)
        _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        _HWND = ctypes.c_void_p
        _BUF = ctypes.c_void_p  # accepts ctypes character buffers

        _EnumWindows = _bind(_user32.EnumWindows, [_EnumWindowsProc, wintypes.LPARAM], wintypes.BOOL)
        _IsWindow = _bind(_user32.IsWindow, [_HWND], wintypes.BOOL)
        _IsWindowVisible = _bind(_user32.IsWindowVisible, [_HWND], wintypes.BOOL)
        _IsIconic = _bind(_user32.IsIconic, [_HWND], wintypes.BOOL)
        _GetWindowTextLengthW = _bind(_user32.GetWindowTextLengthW, [_HWND], ctypes.c_int)
        _GetWindowTextW = _bind(_user32.GetWindowTextW, [_HWND, _BUF, ctypes.c_int], ctypes.c_int)
        _GetClassNameW = _bind(_user32.GetClassNameW, [_HWND, _BUF, ctypes.c_int], ctypes.c_int)
        _GetWindowRect = _bind(_user32.GetWindowRect, [_HWND, ctypes.POINTER(_RECT)], wintypes.BOOL)
        _GetWindowThreadProcessId = _bind(
            _user32.GetWindowThreadProcessId, [_HWND, ctypes.POINTER(wintypes.DWORD)], wintypes.DWORD
        )
        _GetForegroundWindow = _bind(_user32.GetForegroundWindow, [], _HWND)
        _GetDesktopWindow = _bind(_user32.GetDesktopWindow, [], _HWND)
        _GetShellWindow = _bind(_user32.GetShellWindow, [], _HWND)
        _MonitorFromWindow = _bind(_user32.MonitorFromWindow, [_HWND, wintypes.DWORD], ctypes.c_void_p)

        if hasattr(_user32, "GetWindowLongPtrW"):
            _GetWindowLong = _bind(_user32.GetWindowLongPtrW, [_HWND, ctypes.c_int], ctypes.c_ssize_t)
        else:  # 32-bit Windows
            _GetWindowLong = _bind(_user32.GetWindowLongW, [_HWND, ctypes.c_int], ctypes.c_long)

        _OpenProcess = _bind(
            _kernel32.OpenProcess, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], ctypes.c_void_p
        )
        _QueryFullProcessImageNameW = _bind(
            _kernel32.QueryFullProcessImageNameW,
            [ctypes.c_void_p, wintypes.DWORD, _BUF, ctypes.POINTER(wintypes.DWORD)],
            wintypes.BOOL,
        )
        _CloseHandle = _bind(_kernel32.CloseHandle, [ctypes.c_void_p], wintypes.BOOL)

        # DWM is optional: without it, cloaked (hidden UWP) windows are not filtered.
        try:
            _dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
            _DwmGetWindowAttribute = _bind(
                _dwmapi.DwmGetWindowAttribute,
                [_HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD],
                ctypes.c_long,
            )
        except (OSError, AttributeError):
            log.debug("dwmapi unavailable; cloaked windows will not be filtered")
            _DwmGetWindowAttribute = None

        _WIN_READY = True
    except (OSError, AttributeError) as exc:
        log.error("Win32 API setup failed; window support disabled: %s", exc)

    def _win_title(hwnd: int) -> str:
        length = _GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        _GetWindowTextW(hwnd, buf, length + 1)
        return buf.value

    def _win_class(hwnd: int) -> str:
        buf = ctypes.create_unicode_buffer(256)
        return buf.value if _GetClassNameW(hwnd, buf, 256) else ""

    def _win_rect(hwnd: int) -> Optional[Rect]:
        r = _RECT()
        if not _GetWindowRect(hwnd, ctypes.byref(r)):
            return None
        return (r.left, r.top, r.right - r.left, r.bottom - r.top)

    def _win_pid(hwnd: int) -> int:
        pid = wintypes.DWORD(0)
        _GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)

    def _win_is_cloaked(hwnd: int) -> bool:
        if _DwmGetWindowAttribute is None:
            return False
        cloaked = ctypes.c_int(0)
        hr = _DwmGetWindowAttribute(hwnd, _DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
        return hr == 0 and cloaked.value != 0

    def _win_exe_name(pid: int) -> str:
        if pid <= 0:
            return ""
        handle = _OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            # Elevated or protected processes refuse even limited queries.
            log.debug("OpenProcess failed for pid %d (error %d)", pid, ctypes.get_last_error())
            return ""
        try:
            size = wintypes.DWORD(32768)
            buf = ctypes.create_unicode_buffer(size.value)
            if not _QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                return ""
            return os.path.basename(buf.value)
        finally:
            _CloseHandle(handle)

    def _list_windows_win32(
        excl_hwnds: set[int], excl_pids: set[int], include_minimized: bool
    ) -> list[WindowInfo]:
        results: list[WindowInfo] = []
        desktop = _GetDesktopWindow() or 0
        shell = _GetShellWindow() or 0

        def _visit(hwnd, _lparam) -> bool:
            # Must always return True: an exception escaping into EnumWindows is fatal.
            try:
                h = int(hwnd or 0)
                if not h or h in (desktop, shell) or h in excl_hwnds:
                    return True
                if not _IsWindowVisible(h):
                    return True
                if not include_minimized and _IsIconic(h):
                    return True
                if _win_class(h) in _DESKTOP_CLASSES:
                    return True
                if _GetWindowLong(h, _GWL_EXSTYLE) & _WS_EX_TOOLWINDOW:
                    return True
                if _win_is_cloaked(h):
                    return True
                title = _win_title(h)
                if not title.strip():
                    return True
                pid = _win_pid(h)
                if pid in excl_pids:
                    return True
                rect = _win_rect(h)
                if rect is None or rect[2] <= 0 or rect[3] <= 0:
                    return True
                results.append(
                    WindowInfo(hwnd=h, title=title, exe_name=_win_exe_name(pid), pid=pid, rect=rect)
                )
            except Exception:
                log.debug("skipping window %r after error", hwnd, exc_info=True)
            return True

        callback = _EnumWindowsProc(_visit)  # keep a reference alive for the call
        if not _EnumWindows(callback, 0):
            err = ctypes.get_last_error()
            if err:
                log.warning("EnumWindows failed (Win32 error %d)", err)
        return results

    def _win_state(hwnd: int) -> _WindowState:
        if not _IsWindow(hwnd):
            return _WindowState(False, None, False, False, None)
        minimized = bool(_IsIconic(hwnd))
        rect = _win_rect(hwnd)
        foreground = (_GetForegroundWindow() or 0) == hwnd
        monitor = _MonitorFromWindow(hwnd, _MONITOR_DEFAULTTONEAREST)
        return _WindowState(True, rect, foreground, minimized, int(monitor) if monitor else None)


# ---------------------------------------------------------------------------
# Linux backend (wmctrl for listing, xdotool for tracking)
# ---------------------------------------------------------------------------

def _run(cmd: list[str]) -> Optional[subprocess.CompletedProcess]:
    """Run a command; return None if it cannot run or times out."""
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=_CMD_TIMEOUT_S, check=False
        )
    except FileNotFoundError:
        log.warning("command not found: %s", cmd[0])
    except subprocess.TimeoutExpired:
        log.warning("command timed out after %.1fs: %s", _CMD_TIMEOUT_S, " ".join(cmd))
    except OSError as exc:
        log.warning("command failed to start (%s): %s", exc, " ".join(cmd))
    return None


def _parse_wmctrl_geometry(text: str) -> list[tuple[int, int, Rect, str]]:
    """
    Parse `wmctrl -lpG` output into (hwnd, pid, rect, title) tuples.

    Columns: ID DESKTOP PID X Y W H HOST TITLE. The title may contain spaces,
    so the line is split at most 8 times.
    """
    rows: list[tuple[int, int, Rect, str]] = []
    for line in text.splitlines():
        parts = line.split(None, 8)
        if len(parts) < 8:
            log.debug("skipping unparsable wmctrl line: %r", line)
            continue
        try:
            hwnd = int(parts[0], 16)
            pid = int(parts[2])
            x, y, w, h = (int(p) for p in parts[3:7])
        except ValueError:
            log.debug("skipping wmctrl line with bad numbers: %r", line)
            continue
        title = parts[8].strip() if len(parts) > 8 else ""
        rows.append((hwnd, pid, (x, y, w, h), title))
    return rows


def _linux_exe_name(pid: int) -> str:
    if pid <= 0:
        return ""
    try:
        return os.path.basename(os.readlink(f"/proc/{pid}/exe"))
    except OSError:
        pass
    try:
        with open(f"/proc/{pid}/comm", encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def _list_windows_linux(
    excl_hwnds: set[int], excl_pids: set[int], include_minimized: bool
) -> list[WindowInfo]:
    # include_minimized is accepted for API parity; wmctrl does not report minimized state.
    if not os.environ.get("DISPLAY"):
        _warn_once("display", "No X11 DISPLAY set; window enumeration is unavailable (Wayland unsupported).")
        return []
    if _WMCTRL is None:
        _warn_once("wmctrl", "wmctrl not found; window enumeration is unavailable. Install it with your package manager.")
        return []

    proc = _run([_WMCTRL, "-lpG"])
    if proc is None:
        return []
    if proc.returncode != 0:
        log.warning("wmctrl exited with %d: %s", proc.returncode, proc.stderr.strip())
        return []

    results: list[WindowInfo] = []
    for hwnd, pid, rect, title in _parse_wmctrl_geometry(proc.stdout):
        if hwnd in excl_hwnds or pid in excl_pids:
            continue
        if not title.strip():
            continue
        if rect[2] <= 0 or rect[3] <= 0:
            continue
        results.append(WindowInfo(hwnd=hwnd, title=title, exe_name=_linux_exe_name(pid), pid=pid, rect=rect))
    return results


def _x11_state(wid: int) -> _WindowState:
    geo = _run([_XDOTOOL, "getwindowgeometry", "--shell", str(wid)]) if _XDOTOOL else None
    if geo is None or geo.returncode != 0:
        return _WindowState(False, None, False, False, None)

    values: dict[str, str] = {}
    for line in geo.stdout.splitlines():
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip()
    try:
        rect: Optional[Rect] = (
            int(values["X"]), int(values["Y"]), int(values["WIDTH"]), int(values["HEIGHT"])
        )
    except (KeyError, ValueError):
        rect = None

    active = _run([_XDOTOOL, "getactivewindow"]) if _XDOTOOL else None
    foreground = bool(
        active is not None
        and active.returncode == 0
        and active.stdout.strip().isdigit()
        and int(active.stdout.strip()) == wid
    )
    return _WindowState(True, rect, foreground, False, None)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def list_windows(
    *,
    exclude_hwnds: Iterable[int] = (),
    exclude_pids: Optional[Iterable[int]] = None,
    include_minimized: bool = False,
) -> list[WindowInfo]:
    """
    Return visible, titled, top-level application windows.

    Filters out: empty titles, invisible windows, tool windows, the desktop and
    shell windows, cloaked UWP windows, and windows in ``exclude_hwnds``.
    ``exclude_pids`` defaults to this process, so the overlay's own windows are
    not listed. Pass an explicit set to change that.

    Returns an empty list (with a logged warning) if enumeration is unavailable.
    """
    excl_h = {int(h) for h in exclude_hwnds}
    excl_p = {os.getpid()} if exclude_pids is None else {int(p) for p in exclude_pids}

    try:
        if IS_WINDOWS:
            if not _WIN_READY:
                return []
            windows = _list_windows_win32(excl_h, excl_p, include_minimized)
        elif IS_LINUX:
            windows = _list_windows_linux(excl_h, excl_p, include_minimized)
        else:
            _warn_once("platform", "Unsupported platform for window enumeration: %s", sys.platform)
            return []
    except Exception:
        log.exception("window enumeration failed")
        return []

    log.debug("enumerated %d windows", len(windows))
    return windows


def search_windows(query: str, windows: Optional[Iterable[WindowInfo]] = None) -> list[WindowInfo]:
    """
    Return windows whose title or executable name starts with ``query``.

    Case-insensitive. The executable matches with or without its extension, so
    "chrome" matches "chrome.exe". An empty query returns every window.
    ``windows`` defaults to a fresh ``list_windows()`` call.
    """
    pool = list(windows) if windows is not None else list_windows()
    needle = (query or "").strip().casefold()
    if not needle:
        return pool

    matches: list[WindowInfo] = []
    for win in pool:
        title = win.title.casefold()
        exe = win.exe_name.casefold()
        stem = os.path.splitext(exe)[0]
        if title.startswith(needle) or exe.startswith(needle) or stem.startswith(needle):
            matches.append(win)
    return matches


class WindowTracker:
    """
    Tracks a target window's position, size, focus and monitor for overlay attachment.

    Polls at ``poll_hz`` (default 30 Hz) on a daemon thread. Readers get values
    under a lock, so they may call the properties from any thread.

    When the window moves to a different monitor, ``on_monitor_change(old, new)``
    is called from the poll thread. Keep it fast and hand off to the UI thread.
    The tracker stops itself when the window closes; ``is_alive`` then becomes False.
    """

    def __init__(
        self,
        hwnd: int,
        *,
        poll_hz: float = 30.0,
        on_monitor_change: Optional[Callable[[Optional[int], Optional[int]], None]] = None,
    ) -> None:
        if poll_hz <= 0:
            raise ValueError("poll_hz must be positive")
        self._hwnd = int(hwnd)
        self._interval = 1.0 / poll_hz
        self._on_monitor_change = on_monitor_change
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._rect: Rect = (0, 0, 0, 0)
        self._is_alive = False
        self._is_foreground = False
        self._is_minimized = False
        self._monitor: Optional[int] = None

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> "WindowTracker":
        """Begin tracking. Raises LookupError if the window does not exist."""
        if self._thread is not None and self._thread.is_alive():
            return self
        if not IS_WINDOWS and _XDOTOOL is None:
            raise RuntimeError("xdotool is required for window tracking on Linux")
        if IS_WINDOWS and not _WIN_READY:
            raise RuntimeError("Win32 API is unavailable; cannot track windows")

        state = _query_state(self._hwnd)
        if not state.alive:
            raise LookupError(f"window {self._hwnd:#x} does not exist")
        self._apply(state)

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run, name=f"WindowTracker-{self._hwnd:#x}", daemon=True
        )
        self._thread.start()
        log.info("tracking window %#x at %s", self._hwnd, self.rect)
        return self

    def stop(self) -> None:
        self._stop_event.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        self._thread = None

    def __enter__(self) -> "WindowTracker":
        return self.start()

    def __exit__(self, *exc: object) -> None:
        self.stop()

    # -- properties --------------------------------------------------------

    @property
    def hwnd(self) -> int:
        return self._hwnd

    @property
    def rect(self) -> Rect:
        """(x, y, width, height) in screen coordinates; last known good value."""
        with self._lock:
            return self._rect

    @property
    def is_foreground(self) -> bool:
        with self._lock:
            return self._is_foreground

    @property
    def is_alive(self) -> bool:
        with self._lock:
            return self._is_alive

    @property
    def is_minimized(self) -> bool:
        with self._lock:
            return self._is_minimized

    @property
    def monitor(self) -> Optional[int]:
        """Monitor handle the window is on (Windows only; None elsewhere)."""
        with self._lock:
            return self._monitor

    # -- internals ---------------------------------------------------------

    def _apply(self, state: _WindowState) -> None:
        callback_args: Optional[tuple[Optional[int], Optional[int]]] = None
        with self._lock:
            previous_monitor = self._monitor
            self._is_alive = state.alive
            self._is_foreground = state.alive and state.foreground
            self._is_minimized = state.minimized
            # A minimized Windows window reports off-screen coordinates; keep the last good rect.
            if state.rect is not None and not state.minimized:
                self._rect = state.rect
            if state.monitor is not None:
                self._monitor = state.monitor
                if previous_monitor is not None and previous_monitor != state.monitor:
                    callback_args = (previous_monitor, state.monitor)

        if callback_args is not None:
            log.info("window %#x moved to another monitor", self._hwnd)
            if self._on_monitor_change is not None:
                try:
                    self._on_monitor_change(*callback_args)
                except Exception:
                    log.exception("on_monitor_change callback failed")

    def _run(self) -> None:
        errors = 0
        while not self._stop_event.wait(self._interval):
            try:
                state = _query_state(self._hwnd)
                errors = 0
            except Exception:
                errors += 1
                log.exception("window poll failed for %#x (%d in a row)", self._hwnd, errors)
                if errors >= _MAX_CONSECUTIVE_POLL_ERRORS:
                    log.error("giving up on window %#x after repeated poll errors", self._hwnd)
                    self._apply(_WindowState(False, None, False, False, None))
                    return
                continue

            self._apply(state)
            if not state.alive:
                log.info("target window %#x closed; tracker stopped", self._hwnd)
                return


def _query_state(hwnd: int) -> _WindowState:
    if IS_WINDOWS:
        return _win_state(hwnd)
    if IS_LINUX:
        return _x11_state(hwnd)
    return _WindowState(False, None, False, False, None)


def attach_overlay(
    target: WindowInfo | int,
    *,
    poll_hz: float = 30.0,
    on_monitor_change: Optional[Callable[[Optional[int], Optional[int]], None]] = None,
) -> WindowTracker:
    """Start tracking ``target`` (a WindowInfo or raw handle) and return the running tracker."""
    hwnd = target.hwnd if isinstance(target, WindowInfo) else int(target)
    return WindowTracker(hwnd, poll_hz=poll_hz, on_monitor_change=on_monitor_change).start()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    all_windows = list_windows()
    for w in all_windows:
        print(f"[{w.hwnd}] {w.exe_name}: {w.title}")

    if all_windows:
        try:
            query = input("Search: ")
        except EOFError:
            query = ""
        for w in search_windows(query, all_windows):
            print(f"  -> {w.exe_name}: {w.title}")
