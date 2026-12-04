//! Screen and game-window capture. The app only looks at the game window and
//! copies its pixels with GDI; it never reads or writes the game's memory.
//! Other systems have no capture here, so `find_game_window` finds nothing
//! and `screen_rect` returns None.
use image::RgbImage;

/// The game's executable file name, matched without regard to case.
#[cfg(any(windows, test))]
pub const GAME_EXE: &str = "ROB RUN.exe";

/// A visible, non-minimised game window. `origin` is the screen position of
/// its client area's top-left corner; `size` is the client area in pixels.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct GameWindow {
    pub origin: (i32, i32),
    pub size: (u32, u32),
}

impl GameWindow {
    /// A pretend 1280x720 game at the top-left, for GREENHOUSE_TEST_OVERLAY.
    pub fn test_stand_in() -> GameWindow {
        GameWindow { origin: (0, 0), size: (1280, 720) }
    }
}

/// True when `path` (a full path or a bare file name) names the game's
/// executable. Only the file name is compared, so `ROB RUN.exe.bak` and
/// `ROBRUN.exe` do not match.
#[cfg(any(windows, test))]
pub fn is_game_exe(path: &str) -> bool {
    let name = path.rsplit(['\\', '/']).next().unwrap_or(path);
    name.eq_ignore_ascii_case(GAME_EXE)
}

/// Path of the executable that owns `pid`, when it can be read.
#[cfg(windows)]
fn image_path(pid: u32) -> Option<String> {
    use windows_sys::Win32::Foundation::CloseHandle;
    use windows_sys::Win32::System::Threading::{
        OpenProcess, QueryFullProcessImageNameW, PROCESS_QUERY_LIMITED_INFORMATION,
    };
    // SAFETY: the process handle is opened for querying, used only here, and
    // closed before returning. The buffer is passed with its length.
    unsafe {
        let process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid);
        if process == 0 {
            return None;
        }
        let mut buf = vec![0u16; 1024];
        let mut len = buf.len() as u32;
        let ok = QueryFullProcessImageNameW(process, 0, buf.as_mut_ptr(), &mut len) != 0;
        CloseHandle(process);
        if !ok {
            return None;
        }
        Some(String::from_utf16_lossy(&buf[..len as usize]))
    }
}

/// True when ROB RUN.exe owns the foreground window. Input is only sent to the
/// game while this is true (see `player::Output::game_focused`).
#[cfg(windows)]
pub fn game_focused() -> bool {
    use windows_sys::Win32::UI::WindowsAndMessaging::{GetForegroundWindow, GetWindowThreadProcessId};
    // SAFETY: GetForegroundWindow takes no arguments. GetWindowThreadProcessId
    // only writes the process id into the local `pid`.
    unsafe {
        let hwnd = GetForegroundWindow();
        if hwnd == 0 {
            return false;
        }
        let mut pid = 0u32;
        GetWindowThreadProcessId(hwnd, &mut pid);
        pid != 0 && image_path(pid).is_some_and(|p| is_game_exe(&p))
    }
}

/// Other systems never find the game, so input is never held back for focus.
#[cfg(not(windows))]
pub fn game_focused() -> bool {
    true
}

/// Finds the game's window: a visible, non-minimised top-level window owned
/// by a process whose executable is `GAME_EXE`. None when there is none, or
/// on systems without Windows.
#[cfg(windows)]
pub fn find_game_window() -> Option<GameWindow> {
    use windows_sys::Win32::Foundation::{BOOL, HWND, LPARAM, POINT, RECT};
    use windows_sys::Win32::Graphics::Gdi::ClientToScreen;
    use windows_sys::Win32::UI::WindowsAndMessaging::{
        EnumWindows, GetClientRect, GetWindowThreadProcessId, IsIconic, IsWindowVisible,
    };

    struct Search {
        found: Option<GameWindow>,
    }

    unsafe extern "system" fn visit(hwnd: HWND, lparam: LPARAM) -> BOOL {
        // SAFETY: `lparam` is the `&mut Search` passed to EnumWindows below,
        // which outlives the enumeration.
        let search = &mut *(lparam as *mut Search);
        if IsWindowVisible(hwnd) == 0 || IsIconic(hwnd) != 0 {
            return 1;
        }
        let mut pid = 0u32;
        GetWindowThreadProcessId(hwnd, &mut pid);
        if pid == 0 || !image_path(pid).is_some_and(|p| is_game_exe(&p)) {
            return 1;
        }
        let mut rect = RECT { left: 0, top: 0, right: 0, bottom: 0 };
        if GetClientRect(hwnd, &mut rect) == 0 {
            return 1;
        }
        let (w, h) = ((rect.right - rect.left).max(0) as u32, (rect.bottom - rect.top).max(0) as u32);
        if w == 0 || h == 0 {
            return 1;
        }
        let mut origin = POINT { x: 0, y: 0 };
        if ClientToScreen(hwnd, &mut origin) == 0 {
            return 1;
        }
        search.found = Some(GameWindow { origin: (origin.x, origin.y), size: (w, h) });
        0
    }

    let mut search = Search { found: None };
    // SAFETY: `visit` only reads the window handle and writes into `search`,
    // which lives until EnumWindows returns.
    unsafe {
        EnumWindows(Some(visit), &mut search as *mut Search as LPARAM);
    }
    search.found
}

/// Not available on this system: always None.
#[cfg(not(windows))]
pub fn find_game_window() -> Option<GameWindow> {
    None
}

/// Copies the screen rectangle (x, y, w, h) into an RGB image. None when the
/// rectangle is empty or the copy fails.
#[cfg(windows)]
pub fn screen_rect(x: i32, y: i32, w: u32, h: u32) -> Option<RgbImage> {
    use std::ffi::c_void;
    use windows_sys::Win32::Graphics::Gdi::{
        BitBlt, CreateCompatibleBitmap, CreateCompatibleDC, DeleteDC, DeleteObject, GetDC, GetDIBits, ReleaseDC,
        SelectObject, BITMAPINFO, BITMAPINFOHEADER, BI_RGB, DIB_RGB_COLORS, SRCCOPY,
    };

    if w == 0 || h == 0 || w > i32::MAX as u32 || h > i32::MAX as u32 {
        return None;
    }
    let (wi, hi) = (w as i32, h as i32);
    // SAFETY: every GDI object created here is released before returning.
    // GetDIBits writes exactly w * h * 4 bytes into `bgra`, which is that size.
    unsafe {
        let screen = GetDC(0);
        if screen == 0 {
            return None;
        }
        let mem = CreateCompatibleDC(screen);
        let bitmap = CreateCompatibleBitmap(screen, wi, hi);
        let old = SelectObject(mem, bitmap);
        let copied = BitBlt(mem, 0, 0, wi, hi, screen, x, y, SRCCOPY) != 0;

        let mut info: BITMAPINFO = std::mem::zeroed();
        info.bmiHeader = BITMAPINFOHEADER {
            biSize: std::mem::size_of::<BITMAPINFOHEADER>() as u32,
            biWidth: wi,
            // Negative height: rows come top-down.
            biHeight: -hi,
            biPlanes: 1,
            biBitCount: 32,
            biCompression: BI_RGB,
            biSizeImage: 0,
            biXPelsPerMeter: 0,
            biYPelsPerMeter: 0,
            biClrUsed: 0,
            biClrImportant: 0,
        };
        let mut bgra = vec![0u8; (w as usize) * (h as usize) * 4];
        let lines = GetDIBits(mem, bitmap, 0, h, bgra.as_mut_ptr() as *mut c_void, &mut info, DIB_RGB_COLORS);

        SelectObject(mem, old);
        DeleteObject(bitmap);
        DeleteDC(mem);
        ReleaseDC(0, screen);

        if !copied || lines == 0 {
            return None;
        }
        let mut rgb = Vec::with_capacity((w as usize) * (h as usize) * 3);
        for px in bgra.chunks_exact(4) {
            rgb.extend_from_slice(&[px[2], px[1], px[0]]);
        }
        RgbImage::from_raw(w, h, rgb)
    }
}

/// Not available on this system: always None.
#[cfg(not(windows))]
pub fn screen_rect(_x: i32, _y: i32, _w: u32, _h: u32) -> Option<RgbImage> {
    None
}

/// The game window's view right now, as a snapshot for visual correction.
/// None when the window is not visible or cannot be copied.
pub fn grab_snapshot() -> Option<crate::route::Snapshot> {
    let w = find_game_window()?;
    let img = screen_rect(w.origin.0, w.origin.1, w.size.0, w.size.1)?;
    Some(crate::nav::snapshot_of(&img))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn full_windows_path_matches() {
        assert!(is_game_exe("C:\\Games\\ROB RUN.exe"));
    }

    #[test]
    fn file_name_matches_in_any_case() {
        assert!(is_game_exe("rob run.exe"));
    }

    #[test]
    fn backup_copy_does_not_match() {
        assert!(!is_game_exe("ROB RUN.exe.bak"));
    }

    #[test]
    fn name_without_the_space_does_not_match() {
        assert!(!is_game_exe("ROBRUN.exe"));
    }

    #[test]
    fn forward_slash_paths_match() {
        assert!(is_game_exe("/games/ROB RUN.exe"));
    }

    #[test]
    fn a_folder_named_like_the_game_does_not_match() {
        assert!(!is_game_exe("C:\\ROB RUN.exe\\readme.txt"));
    }
}
