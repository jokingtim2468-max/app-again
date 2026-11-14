"""Windows backend: ChangeDisplaySettingsEx with GPU stretch scaling.

Changes are made WITHOUT CDS_UPDATEREGISTRY, so they are temporary: a revert, a sign-out
or a reboot always restores the resolution saved in Windows settings.
"""
import ctypes
import logging
from ctypes import wintypes

from . import Backend, DisplayError, Mode, Monitor

log = logging.getLogger("stretchres.display.win")

user32 = ctypes.WinDLL("user32", use_last_error=True)

ENUM_CURRENT_SETTINGS = 0xFFFFFFFF
ENUM_REGISTRY_SETTINGS = 0xFFFFFFFE
DISPLAY_DEVICE_ATTACHED_TO_DESKTOP = 0x1
DISPLAY_DEVICE_PRIMARY_DEVICE = 0x4

DM_BITSPERPEL = 0x00040000
DM_PELSWIDTH = 0x00080000
DM_PELSHEIGHT = 0x00100000
DM_DISPLAYFREQUENCY = 0x00400000
DM_DISPLAYFIXEDOUTPUT = 0x20000000

DMDFO_DEFAULT, DMDFO_STRETCH, DMDFO_CENTER = 0, 1, 2
SCALING = {"stretch": DMDFO_STRETCH, "aspect": DMDFO_DEFAULT, "center": DMDFO_CENTER}

CDS_TEST = 0x2
DISP_CHANGE = {
    0: "OK", 1: "restart required", -1: "the display driver failed the mode",
    -2: "the monitor/GPU does not support that resolution", -3: "could not write settings",
    -4: "bad flags", -5: "bad parameter", -6: "display is part of a DualView",
}


class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32),
        ("dmSpecVersion", wintypes.WORD), ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD), ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        ("dmPositionX", wintypes.LONG), ("dmPositionY", wintypes.LONG),
        ("dmDisplayOrientation", wintypes.DWORD), ("dmDisplayFixedOutput", wintypes.DWORD),
        ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short), ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short), ("dmCollate", ctypes.c_short),
        ("dmFormName", wintypes.WCHAR * 32),
        ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD), ("dmDisplayFrequency", wintypes.DWORD),
        ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
        ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
        ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD),
    ]


class DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD), ("DeviceName", wintypes.WCHAR * 32),
        ("DeviceString", wintypes.WCHAR * 128), ("StateFlags", wintypes.DWORD),
        ("DeviceID", wintypes.WCHAR * 128), ("DeviceKey", wintypes.WCHAR * 128),
    ]


user32.EnumDisplayDevicesW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DISPLAY_DEVICEW), wintypes.DWORD]
user32.EnumDisplaySettingsW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DEVMODEW)]
user32.ChangeDisplaySettingsExW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(DEVMODEW), wintypes.HWND,
                                            wintypes.DWORD, wintypes.LPVOID]
user32.ChangeDisplaySettingsExW.restype = wintypes.LONG


def set_dpi_aware():
    """So we see real pixel sizes, not DPI-virtualised ones."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def _devmode():
    dm = DEVMODEW()
    dm.dmSize = ctypes.sizeof(DEVMODEW)
    return dm


def _settings(device, index):
    dm = _devmode()
    if not user32.EnumDisplaySettingsW(device, index, ctypes.byref(dm)):
        return None
    return dm


class WindowsBackend(Backend):
    name = "Windows"
    can_stretch = True
    note = ("If you still get black bars, open NVIDIA Control Panel / AMD Software / Intel Graphics, "
            "set scaling to 'Full-screen' and 'Perform scaling on: GPU'.")

    def __init__(self):
        set_dpi_aware()

    def list_monitors(self):
        monitors = []
        i = 0
        while True:
            dd = DISPLAY_DEVICEW()
            dd.cb = ctypes.sizeof(dd)
            if not user32.EnumDisplayDevicesW(None, i, ctypes.byref(dd), 0):
                break
            i += 1
            if not dd.StateFlags & DISPLAY_DEVICE_ATTACHED_TO_DESKTOP:
                continue
            dev = dd.DeviceName
            # Friendly monitor name lives one level down
            mon = DISPLAY_DEVICEW()
            mon.cb = ctypes.sizeof(mon)
            friendly = dd.DeviceString
            if user32.EnumDisplayDevicesW(dev, 0, ctypes.byref(mon), 0) and mon.DeviceString:
                friendly = mon.DeviceString
            cur = _settings(dev, ENUM_CURRENT_SETTINGS)
            reg = _settings(dev, ENUM_REGISTRY_SETTINGS) or cur
            if cur is None:
                continue
            modes, seen, j = [], set(), 0
            while True:
                dm = _settings(dev, j)
                if dm is None:
                    break
                j += 1
                key = (dm.dmPelsWidth, dm.dmPelsHeight, dm.dmDisplayFrequency)
                if key not in seen and dm.dmBitsPerPel >= 24:
                    seen.add(key)
                    modes.append(Mode(*key))
            modes.sort(key=lambda m: (-m.width * m.height, -m.refresh))
            number = dev.replace("\\\\.\\DISPLAY", "")
            monitors.append(Monitor(
                id=dev, name=f"{number}: {friendly}",
                primary=bool(dd.StateFlags & DISPLAY_DEVICE_PRIMARY_DEVICE),
                current=Mode(cur.dmPelsWidth, cur.dmPelsHeight, cur.dmDisplayFrequency),
                native=Mode(reg.dmPelsWidth, reg.dmPelsHeight, reg.dmDisplayFrequency),
                modes=modes,
            ))
        return monitors

    def apply(self, monitor, mode, scaling):
        dm = _settings(monitor.id, ENUM_CURRENT_SETTINGS)
        if dm is None:
            raise DisplayError(f"Cannot read settings for {monitor.label}")
        dm.dmPelsWidth, dm.dmPelsHeight = mode.width, mode.height
        dm.dmFields = DM_PELSWIDTH | DM_PELSHEIGHT | DM_DISPLAYFIXEDOUTPUT
        dm.dmDisplayFixedOutput = SCALING.get(scaling, DMDFO_STRETCH)
        if mode.refresh:
            dm.dmDisplayFrequency = mode.refresh
            dm.dmFields |= DM_DISPLAYFREQUENCY
        r = user32.ChangeDisplaySettingsExW(monitor.id, ctypes.byref(dm), None, CDS_TEST, None)
        if r != 0 and mode.refresh:
            # Try again letting Windows pick the refresh rate
            dm.dmFields &= ~DM_DISPLAYFREQUENCY
            r = user32.ChangeDisplaySettingsExW(monitor.id, ctypes.byref(dm), None, CDS_TEST, None)
        if r != 0:
            raise DisplayError(f"{mode.width}x{mode.height} on {monitor.label}: {DISP_CHANGE.get(r, r)}. "
                               "Add it as a custom resolution in your GPU control panel.")
        r = user32.ChangeDisplaySettingsExW(monitor.id, ctypes.byref(dm), None, 0, None)
        if r != 0:
            raise DisplayError(f"Switching {monitor.label} failed: {DISP_CHANGE.get(r, r)}")
        log.info("Applied %s (%s) to %s", mode, scaling, monitor.label)

    def revert(self, monitor_id, original=None):
        # Passing no DEVMODE restores the mode saved in the registry (Windows display settings)
        r = user32.ChangeDisplaySettingsExW(monitor_id, None, None, 0, None)
        if r != 0:
            raise DisplayError(f"Revert of {monitor_id} failed: {DISP_CHANGE.get(r, r)}")
        log.info("Reverted %s to its saved resolution", monitor_id)
