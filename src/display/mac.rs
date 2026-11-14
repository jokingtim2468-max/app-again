//! macOS: CoreGraphics display modes. macOS has no stretch scaling, so a 4:3 mode on a wide
//! panel gets side bars, and only modes the display lists can be used.
use std::collections::HashMap;
use std::ffi::c_void;

use super::{Backend, Mode, Monitor};
use crate::config::Scaling;

type Ref = *const c_void;

#[link(name = "CoreGraphics", kind = "framework")]
extern "C" {
    fn CGGetActiveDisplayList(max: u32, ids: *mut u32, count: *mut u32) -> i32;
    fn CGMainDisplayID() -> u32;
    fn CGDisplayCopyDisplayMode(id: u32) -> Ref;
    fn CGDisplayCopyAllDisplayModes(id: u32, opts: Ref) -> Ref;
    fn CGDisplayModeGetWidth(m: Ref) -> usize;
    fn CGDisplayModeGetHeight(m: Ref) -> usize;
    fn CGDisplayModeGetRefreshRate(m: Ref) -> f64;
    fn CGDisplaySetDisplayMode(id: u32, m: Ref, opts: Ref) -> i32;
    fn CGDisplayModeRelease(m: Ref);
    fn CGRestorePermanentDisplayConfiguration();
}

#[link(name = "CoreFoundation", kind = "framework")]
extern "C" {
    fn CFArrayGetCount(a: Ref) -> isize;
    fn CFArrayGetValueAtIndex(a: Ref, i: isize) -> Ref;
    fn CFRelease(r: Ref);
}

fn mode_of(m: Ref) -> Mode {
    unsafe {
        Mode {
            width: CGDisplayModeGetWidth(m) as u32,
            height: CGDisplayModeGetHeight(m) as u32,
            refresh: CGDisplayModeGetRefreshRate(m).round() as u32,
        }
    }
}

#[derive(Default)]
pub struct MacBackend {
    /// display id -> retained original CGDisplayModeRef (stored as usize so the backend is Send)
    original: HashMap<u32, usize>,
}

impl Backend for MacBackend {
    fn name(&self) -> &'static str {
        "macOS"
    }

    fn note(&self) -> String {
        "macOS cannot stretch: other aspect ratios show side bars. Only listed modes work.".into()
    }

    fn list(&mut self) -> Result<Vec<Monitor>, String> {
        let mut ids = [0u32; 16];
        let mut n = 0u32;
        unsafe { CGGetActiveDisplayList(16, ids.as_mut_ptr(), &mut n) };
        let main = unsafe { CGMainDisplayID() };
        let mut out = Vec::new();
        for &id in &ids[..n as usize] {
            unsafe {
                let cur = CGDisplayCopyDisplayMode(id);
                let current = mode_of(cur);
                CGDisplayModeRelease(cur);
                let arr = CGDisplayCopyAllDisplayModes(id, std::ptr::null());
                let mut modes: Vec<Mode> = Vec::new();
                for i in 0..CFArrayGetCount(arr) {
                    let m = mode_of(CFArrayGetValueAtIndex(arr, i));
                    if !modes.contains(&m) {
                        modes.push(m);
                    }
                }
                CFRelease(arr);
                out.push(Monitor { id: id.to_string(), name: format!("Display {id}"), primary: id == main, current, native: current, modes });
            }
        }
        Ok(out)
    }

    fn apply(&mut self, monitor: &Monitor, mode: Mode, _scaling: Scaling) -> Result<(), String> {
        let id: u32 = monitor.id.parse().map_err(|_| "bad display id")?;
        unsafe {
            self.original.entry(id).or_insert_with(|| CGDisplayCopyDisplayMode(id) as usize);
            let arr = CGDisplayCopyAllDisplayModes(id, std::ptr::null());
            let mut pick: Ref = std::ptr::null();
            for i in 0..CFArrayGetCount(arr) {
                let r = CFArrayGetValueAtIndex(arr, i);
                let m = mode_of(r);
                if m.width == mode.width && m.height == mode.height && (mode.refresh == 0 || m.refresh == mode.refresh) {
                    pick = r;
                    break;
                }
            }
            let result = if pick.is_null() {
                Err(format!("{}\u{00d7}{} is not offered by this display", mode.width, mode.height))
            } else {
                match CGDisplaySetDisplayMode(id, pick, std::ptr::null()) {
                    0 => Ok(()),
                    e => Err(format!("CoreGraphics error {e}")),
                }
            };
            CFRelease(arr);
            result
        }
    }

    fn revert(&mut self, id: &str, _native: Option<Mode>) -> Result<(), String> {
        let id: u32 = id.parse().map_err(|_| "bad display id")?;
        unsafe {
            match self.original.remove(&id) {
                Some(r) => {
                    CGDisplaySetDisplayMode(id, r as Ref, std::ptr::null());
                    CGDisplayModeRelease(r as Ref);
                }
                None => CGRestorePermanentDisplayConfiguration(),
            }
        }
        Ok(())
    }
}
