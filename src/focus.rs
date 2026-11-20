//! Which program owns the focused window, and which programs have windows open (for the picker).

pub fn matches(exe: &str, patterns: &[String]) -> bool {
    let exe = exe.to_lowercase();
    !exe.is_empty() && patterns.iter().map(|p| p.trim().to_lowercase()).any(|p| !p.is_empty() && exe.contains(&p))
}

#[cfg(windows)]
mod imp {
    #[link(name = "user32")]
    extern "system" {
        fn GetForegroundWindow() -> isize;
        fn GetWindowThreadProcessId(hwnd: isize, pid: *mut u32) -> u32;
        fn EnumWindows(cb: extern "system" fn(isize, isize) -> i32, lparam: isize) -> i32;
        fn IsWindowVisible(hwnd: isize) -> i32;
        fn GetWindowTextLengthW(hwnd: isize) -> i32;
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn OpenProcess(access: u32, inherit: i32, pid: u32) -> isize;
        fn QueryFullProcessImageNameW(h: isize, flags: u32, buf: *mut u16, size: *mut u32) -> i32;
        fn CloseHandle(h: isize) -> i32;
    }
    const PROCESS_QUERY_LIMITED_INFORMATION: u32 = 0x1000;

    fn exe_of(hwnd: isize) -> String {
        unsafe {
            let mut pid = 0u32;
            GetWindowThreadProcessId(hwnd, &mut pid);
            if pid == 0 {
                return String::new();
            }
            let h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid);
            if h == 0 {
                return String::new();
            }
            let mut buf = [0u16; 1024];
            let mut size = buf.len() as u32;
            let ok = QueryFullProcessImageNameW(h, 0, buf.as_mut_ptr(), &mut size);
            CloseHandle(h);
            if ok == 0 {
                return String::new();
            }
            let path = String::from_utf16_lossy(&buf[..size as usize]);
            path.rsplit('\\').next().unwrap_or("").to_string()
        }
    }

    pub fn foreground_exe() -> String {
        let hwnd = unsafe { GetForegroundWindow() };
        if hwnd == 0 { String::new() } else { exe_of(hwnd) }
    }

    /// Process id of the focused window (0 if none).
    pub fn foreground_pid() -> u32 {
        unsafe {
            let hwnd = GetForegroundWindow();
            let mut pid = 0u32;
            if hwnd != 0 {
                GetWindowThreadProcessId(hwnd, &mut pid);
            }
            pid
        }
    }

    extern "system" fn collect(hwnd: isize, lparam: isize) -> i32 {
        // SAFETY: lparam is the &mut Vec passed by window_programs below, valid for the call.
        let list = unsafe { &mut *(lparam as *mut Vec<String>) };
        unsafe {
            if IsWindowVisible(hwnd) != 0 && GetWindowTextLengthW(hwnd) > 0 {
                let exe = exe_of(hwnd);
                if !exe.is_empty() && !list.contains(&exe) {
                    list.push(exe);
                }
            }
        }
        1
    }

    pub fn window_programs() -> Vec<String> {
        let mut list: Vec<String> = Vec::new();
        unsafe { EnumWindows(collect, &mut list as *mut Vec<String> as isize) };
        list
    }
}

#[cfg(target_os = "linux")]
mod imp {
    use std::process::Command;

    fn xprop(args: &[&str]) -> String {
        Command::new("xprop").args(args).output().map(|o| String::from_utf8_lossy(&o.stdout).into_owned()).unwrap_or_default()
    }

    fn exe_of_pid(pid: &str) -> String {
        std::fs::read_link(format!("/proc/{pid}/exe"))
            .ok()
            .and_then(|p| p.file_name().map(|f| f.to_string_lossy().into_owned()))
            .or_else(|| std::fs::read_to_string(format!("/proc/{pid}/comm")).ok().map(|s| s.trim().to_string()))
            .unwrap_or_default()
    }

    fn pid_of(wid: &str) -> Option<String> {
        let pid = xprop(&["-id", wid, "_NET_WM_PID"]);
        let pid = pid.split_whitespace().last()?.to_string();
        pid.chars().all(|c| c.is_ascii_digit()).then_some(pid)
    }

    pub fn foreground_exe() -> String {
        let line = xprop(&["-root", "_NET_ACTIVE_WINDOW"]);
        let Some(wid) = line.split_whitespace().last() else { return String::new() };
        if !wid.starts_with("0x") || u64::from_str_radix(&wid[2..], 16).unwrap_or(0) == 0 {
            return String::new();
        }
        pid_of(wid).map(|p| exe_of_pid(&p)).unwrap_or_default()
    }

    pub fn window_programs() -> Vec<String> {
        let out = xprop(&["-root", "_NET_CLIENT_LIST"]);
        let ids = out.split('#').nth(1).unwrap_or("");
        let mut list = Vec::new();
        for wid in ids.split(',').map(str::trim).filter(|w| !w.is_empty()) {
            if let Some(exe) = pid_of(wid).map(|p| exe_of_pid(&p)) {
                if !exe.is_empty() && !list.contains(&exe) {
                    list.push(exe);
                }
            }
        }
        list
    }
}

#[cfg(target_os = "macos")]
mod imp {
    use std::process::Command;

    fn osa(script: &str) -> String {
        Command::new("osascript").args(["-e", script]).output().map(|o| String::from_utf8_lossy(&o.stdout).trim().to_string()).unwrap_or_default()
    }

    pub fn foreground_exe() -> String {
        osa("tell application \"System Events\" to get name of first application process whose frontmost is true")
    }

    pub fn window_programs() -> Vec<String> {
        osa("tell application \"System Events\" to get name of every application process whose background only is false")
            .split(',')
            .map(|s| s.trim().to_string())
            .filter(|s| !s.is_empty())
            .collect()
    }
}

pub use imp::{foreground_exe, window_programs};
#[cfg(windows)]
pub use imp::foreground_pid;

#[cfg(test)]
mod tests {
    #[test]
    fn matching() {
        let p = vec!["robrun".to_string(), " ".to_string()];
        assert!(super::matches("RobRun-Win64-Shipping.exe", &p));
        assert!(!super::matches("explorer.exe", &p));
        assert!(!super::matches("", &p));
    }
}
