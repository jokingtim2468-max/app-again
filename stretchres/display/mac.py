"""macOS backend using CoreGraphics. macOS has no stretch scaling: a 4:3 mode on a 16:9 panel
is shown with side bars, and only modes the display reports can be used."""
import ctypes
import ctypes.util
import logging

from . import Backend, DisplayError, Mode, Monitor

log = logging.getLogger("stretchres.display.mac")

_cg = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreGraphics")
                              or "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
_cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation")
                              or "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
VP = ctypes.c_void_p
_cg.CGGetActiveDisplayList.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_uint32)]
_cg.CGMainDisplayID.restype = ctypes.c_uint32
_cg.CGDisplayCopyDisplayMode.argtypes = [ctypes.c_uint32]
_cg.CGDisplayCopyDisplayMode.restype = VP
_cg.CGDisplayCopyAllDisplayModes.argtypes = [ctypes.c_uint32, VP]
_cg.CGDisplayCopyAllDisplayModes.restype = VP
for fn in ("CGDisplayModeGetWidth", "CGDisplayModeGetHeight"):
    getattr(_cg, fn).argtypes = [VP]
    getattr(_cg, fn).restype = ctypes.c_size_t
_cg.CGDisplayModeGetRefreshRate.argtypes = [VP]
_cg.CGDisplayModeGetRefreshRate.restype = ctypes.c_double
_cg.CGDisplaySetDisplayMode.argtypes = [ctypes.c_uint32, VP, VP]
_cg.CGDisplaySetDisplayMode.restype = ctypes.c_int32
_cg.CGDisplayModeRelease.argtypes = [VP]
_cf.CFArrayGetCount.argtypes = [VP]
_cf.CFArrayGetCount.restype = ctypes.c_long
_cf.CFArrayGetValueAtIndex.argtypes = [VP, ctypes.c_long]
_cf.CFArrayGetValueAtIndex.restype = VP
_cf.CFRelease.argtypes = [VP]


def _mode_of(ref):
    return Mode(int(_cg.CGDisplayModeGetWidth(ref)), int(_cg.CGDisplayModeGetHeight(ref)),
                int(round(_cg.CGDisplayModeGetRefreshRate(ref))))


class MacBackend(Backend):
    name = "macOS"
    can_stretch = False
    note = "macOS cannot stretch: non-native aspect ratios show side bars. Only listed modes work."

    def __init__(self):
        self._original = {}  # display id -> retained CGDisplayModeRef

    def _ids(self):
        ids = (ctypes.c_uint32 * 16)()
        n = ctypes.c_uint32()
        _cg.CGGetActiveDisplayList(16, ids, ctypes.byref(n))
        return list(ids[: n.value])

    def list_monitors(self):
        main = _cg.CGMainDisplayID()
        out = []
        for did in self._ids():
            cur = _cg.CGDisplayCopyDisplayMode(did)
            current = _mode_of(cur)
            _cg.CGDisplayModeRelease(cur)
            arr = _cg.CGDisplayCopyAllDisplayModes(did, None)
            modes, seen = [], set()
            for i in range(_cf.CFArrayGetCount(arr)):
                m = _mode_of(_cf.CFArrayGetValueAtIndex(arr, i))
                if (m.width, m.height, m.refresh) not in seen:
                    seen.add((m.width, m.height, m.refresh))
                    modes.append(m)
            _cf.CFRelease(arr)
            modes.sort(key=lambda m: (-m.width * m.height, -m.refresh))
            out.append(Monitor(id=str(did), name=f"Display {did}", primary=(did == main),
                               current=current, native=current, modes=modes))
        return out

    def apply(self, monitor, mode, scaling):
        did = int(monitor.id)
        if did not in self._original:
            self._original[did] = _cg.CGDisplayCopyDisplayMode(did)
        arr = _cg.CGDisplayCopyAllDisplayModes(did, None)
        try:
            pick = None
            for i in range(_cf.CFArrayGetCount(arr)):
                ref = _cf.CFArrayGetValueAtIndex(arr, i)
                m = _mode_of(ref)
                if m.width == mode.width and m.height == mode.height and (not mode.refresh or m.refresh == mode.refresh):
                    pick = ref
                    break
            if pick is None:
                raise DisplayError(f"{mode.width}x{mode.height} is not offered by this display")
            err = _cg.CGDisplaySetDisplayMode(did, pick, None)
            if err:
                raise DisplayError(f"CoreGraphics error {err}")
        finally:
            _cf.CFRelease(arr)
        log.info("Applied %s to display %s", mode, did)

    def revert(self, monitor_id, original=None):
        did = int(monitor_id)
        ref = self._original.pop(did, None)
        if ref:
            _cg.CGDisplaySetDisplayMode(did, ref, None)
            _cg.CGDisplayModeRelease(ref)
        else:
            _cg.CGRestorePermanentDisplayConfiguration()
        log.info("Reverted display %s", did)
