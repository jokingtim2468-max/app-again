//! Key codes. The code space is the Windows virtual-key (VK) numbering, so a
//! code is stable across platforms and readable in JSON. Each code maps to
//! an rdev key (what the global listener reports), a display name (for the
//! UI) and, where enigo has a named key, an enigo key (for replay).

/// VK codes used directly by the app.
#[allow(dead_code)] // only used by the non-Windows key map
pub const VK_BACK: u32 = 0x08;
pub const VK_TAB: u32 = 0x09;
pub const VK_RETURN: u32 = 0x0D;
pub const VK_ESCAPE: u32 = 0x1B;
pub const VK_SPACE: u32 = 0x20;
pub const VK_A: u32 = 0x41;
pub const VK_D: u32 = 0x44;
pub const VK_S: u32 = 0x53;
pub const VK_W: u32 = 0x57;
pub const VK_E: u32 = 0x45;
pub const VK_F: u32 = 0x46;
pub const VK_F6: u32 = 0x75;
pub const VK_F7: u32 = 0x76;
pub const VK_F8: u32 = 0x77;
pub const VK_OEM_MINUS: u32 = 0xBD;

pub struct KeyInfo {
    pub code: u32,
    pub name: &'static str,
    pub rdev: rdev::Key,
}

macro_rules! k {
    ($code:expr, $name:expr, $rdev:ident) => {
        KeyInfo { code: $code, name: $name, rdev: rdev::Key::$rdev }
    };
}

static TABLE: &[KeyInfo] = &[
    k!(0x08, "Backspace", Backspace),
    k!(0x09, "Tab", Tab),
    k!(0x0D, "Enter", Return),
    k!(0x13, "Pause", Pause),
    k!(0x14, "Caps Lock", CapsLock),
    k!(0x1B, "Esc", Escape),
    k!(0x20, "Space", Space),
    k!(0x21, "Page Up", PageUp),
    k!(0x22, "Page Down", PageDown),
    k!(0x23, "End", End),
    k!(0x24, "Home", Home),
    k!(0x25, "Left", LeftArrow),
    k!(0x26, "Up", UpArrow),
    k!(0x27, "Right", RightArrow),
    k!(0x28, "Down", DownArrow),
    k!(0x2C, "Print Screen", PrintScreen),
    k!(0x2D, "Insert", Insert),
    k!(0x2E, "Delete", Delete),
    k!(0x30, "0", Num0),
    k!(0x31, "1", Num1),
    k!(0x32, "2", Num2),
    k!(0x33, "3", Num3),
    k!(0x34, "4", Num4),
    k!(0x35, "5", Num5),
    k!(0x36, "6", Num6),
    k!(0x37, "7", Num7),
    k!(0x38, "8", Num8),
    k!(0x39, "9", Num9),
    k!(0x41, "A", KeyA),
    k!(0x42, "B", KeyB),
    k!(0x43, "C", KeyC),
    k!(0x44, "D", KeyD),
    k!(0x45, "E", KeyE),
    k!(0x46, "F", KeyF),
    k!(0x47, "G", KeyG),
    k!(0x48, "H", KeyH),
    k!(0x49, "I", KeyI),
    k!(0x4A, "J", KeyJ),
    k!(0x4B, "K", KeyK),
    k!(0x4C, "L", KeyL),
    k!(0x4D, "M", KeyM),
    k!(0x4E, "N", KeyN),
    k!(0x4F, "O", KeyO),
    k!(0x50, "P", KeyP),
    k!(0x51, "Q", KeyQ),
    k!(0x52, "R", KeyR),
    k!(0x53, "S", KeyS),
    k!(0x54, "T", KeyT),
    k!(0x55, "U", KeyU),
    k!(0x56, "V", KeyV),
    k!(0x57, "W", KeyW),
    k!(0x58, "X", KeyX),
    k!(0x59, "Y", KeyY),
    k!(0x5A, "Z", KeyZ),
    k!(0x5B, "Left Win", MetaLeft),
    k!(0x5C, "Right Win", MetaRight),
    k!(0x60, "Numpad 0", Kp0),
    k!(0x61, "Numpad 1", Kp1),
    k!(0x62, "Numpad 2", Kp2),
    k!(0x63, "Numpad 3", Kp3),
    k!(0x64, "Numpad 4", Kp4),
    k!(0x65, "Numpad 5", Kp5),
    k!(0x66, "Numpad 6", Kp6),
    k!(0x67, "Numpad 7", Kp7),
    k!(0x68, "Numpad 8", Kp8),
    k!(0x69, "Numpad 9", Kp9),
    k!(0x6A, "Numpad *", KpMultiply),
    k!(0x6B, "Numpad +", KpPlus),
    k!(0x6D, "Numpad -", KpMinus),
    k!(0x6E, "Numpad .", KpDelete),
    k!(0x6F, "Numpad /", KpDivide),
    k!(0x70, "F1", F1),
    k!(0x71, "F2", F2),
    k!(0x72, "F3", F3),
    k!(0x73, "F4", F4),
    k!(0x74, "F5", F5),
    k!(0x75, "F6", F6),
    k!(0x76, "F7", F7),
    k!(0x77, "F8", F8),
    k!(0x78, "F9", F9),
    k!(0x79, "F10", F10),
    k!(0x7A, "F11", F11),
    k!(0x7B, "F12", F12),
    k!(0x90, "Num Lock", NumLock),
    k!(0x91, "Scroll Lock", ScrollLock),
    k!(0xA0, "Left Shift", ShiftLeft),
    k!(0xA1, "Right Shift", ShiftRight),
    k!(0xA2, "Left Ctrl", ControlLeft),
    k!(0xA3, "Right Ctrl", ControlRight),
    k!(0xA4, "Left Alt", Alt),
    k!(0xA5, "Right Alt", AltGr),
    k!(0xBA, ";", SemiColon),
    k!(0xBB, "=", Equal),
    k!(0xBC, ",", Comma),
    k!(0xBD, "-", Minus),
    k!(0xBE, ".", Dot),
    k!(0xBF, "/", Slash),
    k!(0xC0, "`", BackQuote),
    k!(0xDB, "[", LeftBracket),
    k!(0xDC, "\\", BackSlash),
    k!(0xDD, "]", RightBracket),
    k!(0xDE, "'", Quote),
    k!(0xE2, "\\ (102)", IntlBackslash),
];

/// Display name for a key code, e.g. "F6" or "Minus" style labels.
pub fn name(code: u32) -> &'static str {
    TABLE.iter().find(|k| k.code == code).map(|k| k.name).unwrap_or("Unknown key")
}

/// Key code for a key reported by rdev. `None` for keys we do not track.
pub fn from_rdev(key: rdev::Key) -> Option<u32> {
    TABLE.iter().find(|k| k.rdev == key).map(|k| k.code)
}

/// Key code for a key pressed while the Greenhouse window has focus. Used for
/// changing hotkeys, so it works even if the system-wide hook gets no keys.
pub fn from_egui(key: eframe::egui::Key) -> Option<u32> {
    use eframe::egui::Key as K;
    let letters = [
        K::A, K::B, K::C, K::D, K::E, K::F, K::G, K::H, K::I, K::J, K::K, K::L, K::M, K::N, K::O, K::P, K::Q, K::R,
        K::S, K::T, K::U, K::V, K::W, K::X, K::Y, K::Z,
    ];
    if let Some(i) = letters.iter().position(|&l| l == key) {
        return Some(0x41 + i as u32);
    }
    let digits = [K::Num0, K::Num1, K::Num2, K::Num3, K::Num4, K::Num5, K::Num6, K::Num7, K::Num8, K::Num9];
    if let Some(i) = digits.iter().position(|&d| d == key) {
        return Some(0x30 + i as u32);
    }
    let fkeys = [K::F1, K::F2, K::F3, K::F4, K::F5, K::F6, K::F7, K::F8, K::F9, K::F10, K::F11, K::F12];
    if let Some(i) = fkeys.iter().position(|&f| f == key) {
        return Some(0x70 + i as u32);
    }
    let code = match key {
        K::Escape => VK_ESCAPE,
        K::Tab => VK_TAB,
        K::Space => VK_SPACE,
        K::Enter => VK_RETURN,
        K::Backspace => VK_BACK,
        K::Insert => 0x2D,
        K::Delete => 0x2E,
        K::Home => 0x24,
        K::End => 0x23,
        K::PageUp => 0x21,
        K::PageDown => 0x22,
        K::ArrowLeft => 0x25,
        K::ArrowUp => 0x26,
        K::ArrowRight => 0x27,
        K::ArrowDown => 0x28,
        K::Minus => VK_OEM_MINUS,
        K::Equals => 0xBB,
        K::Comma => 0xBC,
        K::Period => 0xBE,
        K::Slash => 0xBF,
        K::Semicolon => 0xBA,
        K::Backtick => 0xC0,
        K::OpenBracket => 0xDB,
        K::Backslash => 0xDC,
        K::CloseBracket => 0xDD,
        K::Quote => 0xDE,
        _ => return None,
    };
    Some(code)
}

/// rdev key for a key code (inverse of `from_rdev`).
#[cfg(test)]
pub fn to_rdev(code: u32) -> Option<rdev::Key> {
    TABLE.iter().find(|k| k.code == code).map(|k| k.rdev)
}

/// enigo key for a code. On Windows the code is the virtual-key number, which
/// enigo sends exactly, so every tracked key works. Elsewhere only keys with
/// a portable enigo name (and letters/digits as Unicode) can be replayed;
/// the rest return `None` and are skipped with a log line.
pub fn to_enigo(code: u32) -> Option<enigo::Key> {
    #[cfg(windows)]
    {
        Some(enigo::Key::Other(code))
    }
    #[cfg(not(windows))]
    {
        use enigo::Key as E;
        const FKEYS: [E; 12] = [
            E::F1, E::F2, E::F3, E::F4, E::F5, E::F6, E::F7, E::F8, E::F9, E::F10, E::F11, E::F12,
        ];
        Some(match code {
            0x41..=0x5A => E::Unicode((code as u8 + 0x20) as char),
            0x30..=0x39 => E::Unicode(code as u8 as char),
            0x70..=0x7B => FKEYS[(code - 0x70) as usize],
            VK_BACK => E::Backspace,
            0x09 => E::Tab,
            VK_RETURN => E::Return,
            VK_ESCAPE => E::Escape,
            0x20 => E::Space,
            0x21 => E::PageUp,
            0x22 => E::PageDown,
            0x23 => E::End,
            0x24 => E::Home,
            0x25 => E::LeftArrow,
            0x26 => E::UpArrow,
            0x27 => E::RightArrow,
            0x28 => E::DownArrow,
            0x2D => E::Insert,
            0x2E => E::Delete,
            0x10 | 0xA0 | 0xA1 => E::Shift,
            0xA2 | 0xA3 => E::Control,
            0xA4 | 0xA5 => E::Alt,
            0x5B | 0x5C => E::Meta,
            0x14 => E::CapsLock,
            _ => return None,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn egui_keys_map_to_the_same_codes_as_rdev() {
        use eframe::egui::Key as K;
        assert_eq!(from_egui(K::E), Some(VK_E));
        assert_eq!(from_egui(K::F), Some(VK_F));
        assert_eq!(from_egui(K::F6), Some(VK_F6));
        assert_eq!(from_egui(K::F8), Some(VK_F8));
        assert_eq!(from_egui(K::Minus), Some(VK_OEM_MINUS));
        assert_eq!(from_egui(K::Num5), Some(0x35));
        assert_eq!(from_egui(K::Escape), Some(VK_ESCAPE));
        // Every code it gives is one the rest of the app knows by name.
        for k in [K::A, K::Z, K::Num0, K::F12, K::Space, K::Quote, K::ArrowUp, K::PageDown] {
            assert_ne!(name(from_egui(k).unwrap()), "Unknown key", "{k:?}");
        }
    }

    #[test]
    fn rdev_round_trip_for_every_table_entry() {
        for info in TABLE {
            assert_eq!(from_rdev(info.rdev), Some(info.code), "{}", info.name);
            assert_eq!(to_rdev(info.code), Some(info.rdev), "{}", info.name);
        }
    }

    #[test]
    fn codes_are_unique() {
        let mut codes: Vec<u32> = TABLE.iter().map(|k| k.code).collect();
        codes.sort_unstable();
        let before = codes.len();
        codes.dedup();
        assert_eq!(before, codes.len());
    }

    #[test]
    fn names_for_hotkeys() {
        assert_eq!(name(VK_F), "F");
        assert_eq!(name(VK_F6), "F6");
        assert_eq!(name(VK_OEM_MINUS), "-");
        assert_eq!(name(0xFFFF), "Unknown key");
    }

    #[test]
    fn untracked_rdev_key_has_no_code() {
        assert_eq!(from_rdev(rdev::Key::Function), None);
        assert_eq!(from_rdev(rdev::Key::Unknown(999)), None);
    }

    #[test]
    #[cfg(windows)]
    fn enigo_codes_are_virtual_keys_on_windows() {
        assert_eq!(to_enigo(VK_E), Some(enigo::Key::Other(0x45)));
        assert_eq!(to_enigo(VK_OEM_MINUS), Some(enigo::Key::Other(0xBD)));
    }

    #[test]
    #[cfg(not(windows))]
    fn enigo_portable_keys_elsewhere() {
        assert_eq!(to_enigo(VK_E), Some(enigo::Key::Unicode('e')));
        assert_eq!(to_enigo(0x30), Some(enigo::Key::Unicode('0')));
        assert_eq!(to_enigo(VK_F8), Some(enigo::Key::F8));
        assert_eq!(to_enigo(VK_OEM_MINUS), None, "punctuation is skipped off Windows");
    }
}
