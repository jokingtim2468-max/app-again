//! Windows: ChangeDisplaySettingsExW with GPU stretch scaling (DMDFO_STRETCH).
//! Changes skip CDS_UPDATEREGISTRY, so they are temporary: revert, sign-out or reboot restores
//! the resolution saved in Windows settings.
use std::ffi::c_void;

use super::{Backend, Mode, Monitor};
use crate::config::Scaling;

#[repr(C)]
#[derive(Clone, Copy)]
#[allow(non_snake_case)]
struct DEVMODEW {
    dmDeviceName: [u16; 32],
    dmSpecVersion: u16,
    dmDriverVersion: u16,
    dmSize: u16,
    dmDriverExtra: u16,
    dmFields: u32,
    dmPositionX: i32,
    dmPositionY: i32,
    dmDisplayOrientation: u32,
    dmDisplayFixedOutput: u32,
    dmColor: i16,
    dmDuplex: i16,
    dmYResolution: i16,
    dmTTOption: i16,
    dmCollate: i16,
    dmFormName: [u16; 32],
    dmLogPixels: u16,
    dmBitsPerPel: u32,
    dmPelsWidth: u32,
    dmPelsHeight: u32,
    dmDisplayFlags: u32,
    dmDisplayFrequency: u32,
    dmICMMethod: u32,
    dmICMIntent: u32,
    dmMediaType: u32,
    dmDitherType: u32,
    dmReserved1: u32,
    dmReserved2: u32,
    dmPanningWidth: u32,
    dmPanningHeight: u32,
}

#[repr(C)]
#[allow(non_snake_case)]
struct DISPLAY_DEVICEW {
    cb: u32,
    DeviceName: [u16; 32],
    DeviceString: [u16; 128],
    StateFlags: u32,
    DeviceID: [u16; 128],
    DeviceKey: [u16; 128],
}

#[link(name = "user32")]
extern "system" {
    fn EnumDisplayDevicesW(device: *const u16, idx: u32, dd: *mut DISPLAY_DEVICEW, flags: u32) -> i32;
    fn EnumDisplaySettingsW(device: *const u16, mode: u32, dm: *mut DEVMODEW) -> i32;
    fn ChangeDisplaySettingsExW(device: *const u16, dm: *const DEVMODEW, hwnd: isize, flags: u32, lparam: *const c_void) -> i32;
}

const ENUM_CURRENT_SETTINGS: u32 = 0xFFFF_FFFF;
const ENUM_REGISTRY_SETTINGS: u32 = 0xFFFF_FFFE;
const ATTACHED_TO_DESKTOP: u32 = 0x1;
const PRIMARY_DEVICE: u32 = 0x4;
const DM_PELSWIDTH: u32 = 0x0008_0000;
const DM_PELSHEIGHT: u32 = 0x0010_0000;
const DM_DISPLAYFREQUENCY: u32 = 0x0040_0000;
const DM_DISPLAYFIXEDOUTPUT: u32 = 0x2000_0000;
const CDS_TEST: u32 = 0x2;

fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(Some(0)).collect()
}

fn from_wide(buf: &[u16]) -> String {
    let end = buf.iter().position(|&c| c == 0).unwrap_or(buf.len());
    String::from_utf16_lossy(&buf[..end])
}

fn disp_change(code: i32) -> &'static str {
    match code {
        0 => "OK",
        1 => "a restart is required",
        -1 => "the display driver failed the mode",
        -2 => "the monitor or GPU does not support that resolution",
        -3 => "settings could not be written",
        -4 | -5 => "Windows rejected the request",
        -6 => "the display is part of a DualView",
        _ => "unknown error",
    }
}

fn settings(dev: &[u16], index: u32) -> Option<DEVMODEW> {
    // SAFETY: zeroed DEVMODEW is a valid all-integers struct; dmSize tells Windows the version.
    let mut dm: DEVMODEW = unsafe { std::mem::zeroed() };
    dm.dmSize = std::mem::size_of::<DEVMODEW>() as u16;
    let ok = unsafe { EnumDisplaySettingsW(dev.as_ptr(), index, &mut dm) };
    (ok != 0).then_some(dm)
}

fn mode_of(dm: &DEVMODEW) -> Mode {
    Mode { width: dm.dmPelsWidth, height: dm.dmPelsHeight, refresh: dm.dmDisplayFrequency }
}

pub struct WinBackend;

impl WinBackend {
    pub fn new() -> Self {
        WinBackend
    }
}

impl Backend for WinBackend {
    fn name(&self) -> &'static str {
        "Windows"
    }

    fn note(&self) -> String {
        "Still seeing black bars? In NVIDIA Control Panel, AMD Software or Intel Graphics, set scaling to \
         Full-screen and perform scaling on the GPU."
            .into()
    }

    fn list(&mut self) -> Result<Vec<Monitor>, String> {
        let mut out = Vec::new();
        let mut i = 0;
        loop {
            // SAFETY: plain C struct, cb set before the call.
            let mut dd: DISPLAY_DEVICEW = unsafe { std::mem::zeroed() };
            dd.cb = std::mem::size_of::<DISPLAY_DEVICEW>() as u32;
            if unsafe { EnumDisplayDevicesW(std::ptr::null(), i, &mut dd, 0) } == 0 {
                break;
            }
            i += 1;
            if dd.StateFlags & ATTACHED_TO_DESKTOP == 0 {
                continue;
            }
            let dev = dd.DeviceName;
            let id = from_wide(&dev);
            let mut friendly = from_wide(&dd.DeviceString);
            let mut mon: DISPLAY_DEVICEW = unsafe { std::mem::zeroed() };
            mon.cb = std::mem::size_of::<DISPLAY_DEVICEW>() as u32;
            if unsafe { EnumDisplayDevicesW(dev.as_ptr(), 0, &mut mon, 0) } != 0 {
                let n = from_wide(&mon.DeviceString);
                if !n.is_empty() {
                    friendly = n;
                }
            }
            let Some(cur) = settings(&dev, ENUM_CURRENT_SETTINGS) else { continue };
            let reg = settings(&dev, ENUM_REGISTRY_SETTINGS).unwrap_or(cur);
            let mut modes: Vec<Mode> = Vec::new();
            let mut j = 0;
            while let Some(dm) = settings(&dev, j) {
                j += 1;
                let m = mode_of(&dm);
                if dm.dmBitsPerPel >= 24 && !modes.contains(&m) {
                    modes.push(m);
                }
            }
            modes.sort_by_key(|m| std::cmp::Reverse((m.width * m.height, m.refresh)));
            let number = id.trim_start_matches("\\\\.\\DISPLAY").to_string();
            out.push(Monitor {
                name: format!("{number}: {friendly}"),
                id,
                primary: dd.StateFlags & PRIMARY_DEVICE != 0,
                current: mode_of(&cur),
                native: mode_of(&reg),
                modes,
            });
        }
        Ok(out)
    }

    fn apply(&mut self, monitor: &Monitor, mode: Mode, scaling: Scaling) -> Result<(), String> {
        let dev = wide(&monitor.id);
        let mut dm = settings(&dev, ENUM_CURRENT_SETTINGS).ok_or("cannot read the monitor's settings")?;
        dm.dmPelsWidth = mode.width;
        dm.dmPelsHeight = mode.height;
        dm.dmFields = DM_PELSWIDTH | DM_PELSHEIGHT | DM_DISPLAYFIXEDOUTPUT;
        dm.dmDisplayFixedOutput = match scaling {
            Scaling::Stretch => 1,
            Scaling::Aspect => 0,
            Scaling::Center => 2,
        };
        if mode.refresh > 0 {
            dm.dmDisplayFrequency = mode.refresh;
            dm.dmFields |= DM_DISPLAYFREQUENCY;
        }
        let call = |dm: &DEVMODEW, flags| unsafe { ChangeDisplaySettingsExW(dev.as_ptr(), dm, 0, flags, std::ptr::null()) };
        let mut r = call(&dm, CDS_TEST);
        if r != 0 && mode.refresh > 0 {
            dm.dmFields &= !DM_DISPLAYFREQUENCY; // let Windows pick the refresh rate
            r = call(&dm, CDS_TEST);
        }
        if r != 0 {
            return Err(format!(
                "{}\u{00d7}{} on {}: {}. Add it as a custom resolution in your GPU control panel.",
                mode.width, mode.height, monitor.name, disp_change(r)
            ));
        }
        let r = call(&dm, 0);
        if r != 0 {
            return Err(format!("Switching {} failed: {}", monitor.name, disp_change(r)));
        }
        Ok(())
    }

    fn revert(&mut self, id: &str, _native: Option<Mode>) -> Result<(), String> {
        let dev = wide(id);
        // A null DEVMODE restores the mode saved in Windows display settings.
        let r = unsafe { ChangeDisplaySettingsExW(dev.as_ptr(), std::ptr::null(), 0, 0, std::ptr::null()) };
        if r != 0 {
            return Err(format!("Reverting {id} failed: {}", disp_change(r)));
        }
        Ok(())
    }
}
