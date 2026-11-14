"""Which program owns the focused window, and a list of programs with windows (for the picker)."""
import logging
import os
import subprocess
import sys

log = logging.getLogger("stretchres.focus")

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _u32 = ctypes.WinDLL("user32")
    _k32 = ctypes.WinDLL("kernel32")
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]
    _u32.GetForegroundWindow.restype = wintypes.HWND
    _u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _exe_of_hwnd(hwnd):
        pid = wintypes.DWORD()
        _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return ""
        h = _k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return os.path.basename(buf.value)
        finally:
            _k32.CloseHandle(h)
        return ""

    def foreground_exe():
        hwnd = _u32.GetForegroundWindow()
        return _exe_of_hwnd(hwnd) if hwnd else ""

    def window_programs():
        found = {}

        def cb(hwnd, _):
            if _u32.IsWindowVisible(hwnd) and _u32.GetWindowTextLengthW(hwnd) > 0:
                exe = _exe_of_hwnd(hwnd)
                if exe:
                    buf = ctypes.create_unicode_buffer(256)
                    _u32.GetWindowTextW(hwnd, buf, 256)
                    found.setdefault(exe, buf.value)
            return True

        _u32.EnumWindows(_EnumProc(cb), 0)
        return sorted(found.items(), key=lambda kv: kv[0].lower())

elif sys.platform == "darwin":
    def foreground_exe():
        try:
            out = subprocess.run(["osascript", "-e", 'tell application "System Events" to get name of '
                                  'first application process whose frontmost is true'],
                                 capture_output=True, text=True, timeout=3)
            return out.stdout.strip()
        except Exception:
            return ""

    def window_programs():
        try:
            out = subprocess.run(["osascript", "-e", 'tell application "System Events" to get name of '
                                  'every application process whose background only is false'],
                                 capture_output=True, text=True, timeout=5)
            return [(n.strip(), "") for n in out.stdout.split(",") if n.strip()]
        except Exception:
            return []

else:
    def _xprop(*args):
        out = subprocess.run(["xprop", *args], capture_output=True, text=True, timeout=2)
        return out.stdout

    def _exe_of_pid(pid):
        try:
            return os.path.basename(os.readlink(f"/proc/{pid}/exe"))
        except OSError:
            try:
                with open(f"/proc/{pid}/comm") as f:
                    return f.read().strip()
            except OSError:
                return ""

    def foreground_exe():
        try:
            line = _xprop("-root", "_NET_ACTIVE_WINDOW")
            wid = line.strip().split()[-1]
            if not wid.startswith("0x") or int(wid, 16) == 0:
                return ""
            pid_line = _xprop("-id", wid, "_NET_WM_PID")
            pid = pid_line.strip().split()[-1]
            return _exe_of_pid(pid) if pid.isdigit() else ""
        except Exception:
            return ""

    def window_programs():
        try:
            ids = _xprop("-root", "_NET_CLIENT_LIST").split("#")[-1]
            found = {}
            for wid in [w.strip() for w in ids.split(",") if w.strip()]:
                pid = _xprop("-id", wid, "_NET_WM_PID").strip().split()[-1]
                if pid.isdigit():
                    exe = _exe_of_pid(pid)
                    if exe:
                        found.setdefault(exe, "")
            return sorted(found.items())
        except Exception:
            return []


def matches(exe, patterns):
    exe = (exe or "").lower()
    return bool(exe) and any(p.strip().lower() in exe for p in patterns if p.strip())
