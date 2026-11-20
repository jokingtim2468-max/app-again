//! Only one Strecher at a time. A second launch brings the running window to the front and exits.
use std::fs::{File, OpenOptions};

/// Holds the lock for as long as the app runs.
pub struct Guard(#[allow(dead_code)] File);

/// Ok(guard) if this is the only copy; Err(()) if another copy already runs.
pub fn acquire() -> Result<Guard, ()> {
    let path = crate::paths::data_dir().join("strecher.lock");
    let file = OpenOptions::new().create(true).truncate(false).write(true).open(&path).map_err(|_| ())?;
    match file.try_lock() {
        Ok(()) => Ok(Guard(file)),
        Err(_) => Err(()),
    }
}

/// Show the already-running window (Windows; elsewhere the window manager handles it).
pub fn focus_existing() {
    #[cfg(windows)]
    unsafe {
        #[link(name = "user32")]
        extern "system" {
            fn FindWindowW(class: *const u16, title: *const u16) -> isize;
            fn ShowWindow(hwnd: isize, cmd: i32) -> i32;
            fn SetForegroundWindow(hwnd: isize) -> i32;
        }
        let title: Vec<u16> = "Strecher".encode_utf16().chain(Some(0)).collect();
        let hwnd = FindWindowW(std::ptr::null(), title.as_ptr());
        if hwnd != 0 {
            ShowWindow(hwnd, 5); // SW_SHOW (it may be hidden in the tray)
            ShowWindow(hwnd, 9); // SW_RESTORE
            SetForegroundWindow(hwnd);
        }
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn second_lock_is_refused() {
        let dir = std::env::temp_dir().join(format!("strecher-lock-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join("x.lock");
        let a = std::fs::OpenOptions::new().create(true).truncate(false).write(true).open(&p).unwrap();
        a.try_lock().unwrap();
        let b = std::fs::OpenOptions::new().create(true).truncate(false).write(true).open(&p).unwrap();
        assert!(b.try_lock().is_err(), "a second copy must not get the lock");
        drop(a);
        assert!(b.try_lock().is_ok(), "lock frees when the first copy exits");
    }
}
