//! Discord mute / deafen. Discord's local RPC voice scopes are restricted to apps Discord has
//! approved, so we drive the user's own Discord keybinds (Toggle Mute / Toggle Deafen) and keep
//! track of the state ourselves. A "re-sync" button fixes drift if they toggle inside Discord.
use serde::{Deserialize, Serialize};

#[derive(Clone, Serialize, Deserialize, Debug, Default)]
#[serde(default)]
pub struct VoiceState { pub muted: bool, pub deafened: bool }

impl VoiceState {
    pub fn toggle_mute(&mut self) {
        if self.deafened { self.deafened = false; self.muted = false; send_combo('D'); }
        else { self.muted = !self.muted; send_combo('M'); }
        log::info!("voice: muted={} deafened={}", self.muted, self.deafened);
    }
    pub fn toggle_deafen(&mut self) {
        self.deafened = !self.deafened;
        send_combo('D');
        log::info!("voice: muted={} deafened={}", self.muted, self.deafened);
    }
}

/// Presses Ctrl+Shift+<key> once, matching the Discord keybinds the user sets up.
/// Sent like AutoHotkey does: real scan codes and a short delay between events, which
/// Discord's keybind hook needs to register synthetic presses.
#[cfg(windows)]
fn send_combo(key: char) {
    std::thread::spawn(move || unsafe {
        use windows::Win32::UI::Input::KeyboardAndMouse::*;
        let ev = |vk: VIRTUAL_KEY, up: bool| {
            let scan = MapVirtualKeyW(vk.0 as u32, MAPVK_VK_TO_VSC) as u16;
            let flags = if up { KEYEVENTF_KEYUP } else { KEYBD_EVENT_FLAGS(0) };
            INPUT { r#type: INPUT_KEYBOARD, Anonymous: INPUT_0 { ki: KEYBDINPUT { wVk: vk, wScan: scan, dwFlags: flags, time: 0, dwExtraInfo: 0 } } }
        };
        let vk = VIRTUAL_KEY(key as u16);
        for (k, up) in [(VK_LCONTROL, false), (VK_LSHIFT, false), (vk, false), (vk, true), (VK_LSHIFT, true), (VK_LCONTROL, true)] {
            let n = SendInput(&[ev(k, up)], std::mem::size_of::<INPUT>() as i32);
            if n == 0 { log::warn!("SendInput blocked (key {key})"); }
            std::thread::sleep(std::time::Duration::from_millis(25));
        }
        log::info!("sent Ctrl+Shift+{key}");
    });
}
#[cfg(not(windows))]
fn send_combo(key: char) { log::info!("(would press Ctrl+Shift+{key} on Windows)"); }
