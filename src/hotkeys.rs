#![cfg_attr(not(windows), allow(dead_code))]
//! Global hotkeys (Windows). Defaults: Ctrl+Alt+F9 toggles the stretch, Ctrl+Alt+F10 reverts
//! everything (resolution and brightness). Both can be changed in the Settings tab.
use std::sync::Arc;

use crate::brightness::Bright;
use crate::engine::Engine;

pub const MOD_ALT: u32 = 0x1;
pub const MOD_CONTROL: u32 = 0x2;
pub const MOD_SHIFT: u32 = 0x4;

/// "Ctrl+Alt+F9" -> (modifiers, virtual-key code). Keys: F1-F24, A-Z, 0-9.
pub fn parse(s: &str) -> Option<(u32, u32)> {
    let mut mods = 0;
    let mut vk = None;
    for part in s.split('+').map(|p| p.trim().to_ascii_uppercase()) {
        match part.as_str() {
            "CTRL" | "CONTROL" => mods |= MOD_CONTROL,
            "ALT" => mods |= MOD_ALT,
            "SHIFT" => mods |= MOD_SHIFT,
            k => vk = Some(key_code(k)?),
        }
    }
    vk.map(|v| (mods, v))
}

pub fn key_code(k: &str) -> Option<u32> {
    if let Some(n) = k.strip_prefix('F').and_then(|n| n.parse::<u32>().ok()) {
        return (1..=24).contains(&n).then(|| 0x6F + n);
    }
    let mut chars = k.chars();
    match (chars.next(), chars.next()) {
        (Some(c), None) if c.is_ascii_alphanumeric() => Some(c.to_ascii_uppercase() as u32),
        _ => None,
    }
}

#[cfg(windows)]
mod imp {
    use super::*;
    use std::sync::atomic::{AtomicU32, Ordering};

    static THREAD: AtomicU32 = AtomicU32::new(0);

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
        fn PostThreadMessageW(tid: u32, msg: u32, w: usize, l: isize) -> i32;
        fn UnregisterHotKey(hwnd: isize, id: i32) -> i32;
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn GetCurrentThreadId() -> u32;
    }
    const MOD_NOREPEAT: u32 = 0x4000;
    const WM_HOTKEY: u32 = 0x0312;
    const WM_QUIT: u32 = 0x0012;

    /// (Re)registers the hotkeys from the current settings.
    pub fn start(engine: Arc<Engine>, bright: Arc<Bright>) {
        stop();
        let (toggle, revert) = {
            let c = engine.cfg.lock().unwrap();
            (c.hotkey_toggle.clone(), c.hotkey_revert.clone())
        };
        std::thread::Builder::new()
            .name("hotkeys".into())
            .spawn(move || unsafe {
                THREAD.store(GetCurrentThreadId(), Ordering::SeqCst);
                for (id, text) in [(1, &toggle), (2, &revert)] {
                    match parse(text) {
                        Some((m, vk)) if RegisterHotKey(0, id, m | MOD_NOREPEAT, vk) != 0 => crate::linfo!("Hotkey {text} ready"),
                        Some(_) => crate::lwarn!("Hotkey {text} is already used by another program"),
                        None => crate::lwarn!("Hotkey \"{text}\" isn't valid"),
                    }
                }
                let mut msg: Msg = std::mem::zeroed();
                while GetMessageW(&mut msg, 0, 0, 0) > 0 {
                    if msg.message == WM_HOTKEY {
                        let (e, b) = (Arc::clone(&engine), Arc::clone(&bright));
                        let id = msg.wparam;
                        std::thread::spawn(move || {
                            if id == 1 {
                                e.toggle();
                            } else {
                                e.revert();
                                b.restore();
                            }
                        });
                    }
                }
                UnregisterHotKey(0, 1);
                UnregisterHotKey(0, 2);
            })
            .ok();
    }

    pub fn stop() {
        let tid = THREAD.swap(0, Ordering::SeqCst);
        if tid != 0 {
            unsafe { PostThreadMessageW(tid, WM_QUIT, 0, 0) };
            std::thread::sleep(std::time::Duration::from_millis(50));
        }
    }
}

#[cfg(not(windows))]
mod imp {
    use super::*;
    pub fn start(_engine: Arc<Engine>, _bright: Arc<Bright>) {}
    #[allow(dead_code)]
    pub fn stop() {}
}

pub use imp::start;

#[cfg(test)]
mod tests {
    #[test]
    fn parsing() {
        assert_eq!(super::parse("Ctrl+Alt+F9"), Some((0x2 | 0x1, 0x78)));
        assert_eq!(super::parse("shift+k"), Some((0x4, 'K' as u32)));
        assert_eq!(super::parse("Ctrl+Alt"), None);
        assert_eq!(super::parse("Ctrl+F25"), None);
    }
}
