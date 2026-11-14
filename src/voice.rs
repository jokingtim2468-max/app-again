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
#[cfg(windows)]
fn send_combo(key: char) {
    use windows::Win32::UI::Input::KeyboardAndMouse::*;
    let k = |vk: VIRTUAL_KEY, up: bool| INPUT { r#type: INPUT_KEYBOARD, Anonymous: INPUT_0 { ki: KEYBDINPUT { wVk: vk, wScan: 0, dwFlags: if up { KEYEVENTF_KEYUP } else { KEYBD_EVENT_FLAGS(0) }, time: 0, dwExtraInfo: 0 } } };
    let vk = VIRTUAL_KEY(key as u16);
    let seq = [k(VK_CONTROL, false), k(VK_SHIFT, false), k(vk, false), k(vk, true), k(VK_SHIFT, true), k(VK_CONTROL, true)];
    unsafe { SendInput(&seq, std::mem::size_of::<INPUT>() as i32); }
}
#[cfg(not(windows))]
fn send_combo(key: char) { log::info!("(would press Ctrl+Shift+{key} on Windows)"); }
