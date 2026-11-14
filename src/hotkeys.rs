//! Global hotkeys on Windows: Ctrl+Alt+F9 toggles, Ctrl+Alt+F10 reverts.
use std::sync::Arc;

use crate::engine::Engine;

#[cfg(windows)]
pub fn start(engine: Arc<Engine>) {
    #[repr(C)]
    struct Msg {
        hwnd: isize,
        message: u32,
        wparam: usize,
        lparam: isize,
        time: u32,
        pt: [i32; 2],
    }
    #[link(name = "user32")]
    extern "system" {
        fn RegisterHotKey(hwnd: isize, id: i32, mods: u32, vk: u32) -> i32;
        fn GetMessageW(msg: *mut Msg, hwnd: isize, min: u32, max: u32) -> i32;
    }
    const MOD_ALT: u32 = 0x1;
    const MOD_CONTROL: u32 = 0x2;
    const MOD_NOREPEAT: u32 = 0x4000;
    const WM_HOTKEY: u32 = 0x0312;

    std::thread::Builder::new()
        .name("hotkeys".into())
        .spawn(move || unsafe {
            let a = RegisterHotKey(0, 1, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x78) != 0; // F9
            let b = RegisterHotKey(0, 2, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x79) != 0; // F10
            crate::linfo!("Hotkeys: Ctrl+Alt+F9 {} / Ctrl+Alt+F10 {}", if a { "on" } else { "taken" }, if b { "on" } else { "taken" });
            let mut msg: Msg = std::mem::zeroed();
            while GetMessageW(&mut msg, 0, 0, 0) > 0 {
                if msg.message == WM_HOTKEY {
                    let e = Arc::clone(&engine);
                    let id = msg.wparam;
                    std::thread::spawn(move || if id == 1 { e.toggle() } else { e.revert(); });
                }
            }
        })
        .ok();
}

#[cfg(not(windows))]
pub fn start(_engine: Arc<Engine>) {}
