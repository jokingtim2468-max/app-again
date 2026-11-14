//! Insert hotkey via RegisterHotKey: the standard Windows API (same as push-to-talk apps),
//! no keyboard hooks and no key-state polling.
use std::sync::atomic::{AtomicBool, Ordering};
pub static PRESSED: AtomicBool = AtomicBool::new(false);

#[cfg(windows)]
pub fn start() {
    std::thread::Builder::new().name("hotkey".into()).spawn(|| unsafe {
        use windows::Win32::UI::Input::KeyboardAndMouse::{RegisterHotKey, MOD_NOREPEAT, VK_INSERT};
        use windows::Win32::UI::WindowsAndMessaging::{GetMessageW, MSG, WM_HOTKEY};
        if let Err(e) = RegisterHotKey(None, 1, MOD_NOREPEAT, VK_INSERT.0 as u32) { log::warn!("Insert hotkey unavailable: {e}"); return; }
        log::info!("hotkey registered: Insert");
        let mut msg = MSG::default();
        while GetMessageW(&mut msg, None, 0, 0).as_bool() {
            if msg.message == WM_HOTKEY { PRESSED.store(true, Ordering::SeqCst); }
        }
    }).ok();
}
#[cfg(not(windows))]
pub fn start() {}

pub fn take() -> bool { PRESSED.swap(false, Ordering::SeqCst) }
