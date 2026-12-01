use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::collections::VecDeque;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock};

pub const APP_NAME: &str = "RouletteTracker";

pub fn data_dir() -> PathBuf {
    let base = if cfg!(windows) {
        std::env::var_os("LOCALAPPDATA").map(PathBuf::from)
    } else if cfg!(target_os = "macos") {
        std::env::var_os("HOME").map(|h| PathBuf::from(h).join("Library/Application Support"))
    } else {
        std::env::var_os("XDG_CONFIG_HOME")
            .map(PathBuf::from)
            .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".config")))
    };
    let name = if cfg!(any(windows, target_os = "macos")) { APP_NAME } else { "roulette-tracker" };
    let dir = base.unwrap_or_else(std::env::temp_dir).join(name);
    let _ = fs::create_dir_all(&dir);
    dir
}

pub fn log_dir() -> PathBuf {
    let d = data_dir().join("logs");
    let _ = fs::create_dir_all(&d);
    d
}

pub fn configs_dir() -> PathBuf {
    let d = data_dir().join("configs");
    let _ = fs::create_dir_all(&d);
    d
}

pub fn write_atomic(path: &Path, bytes: &[u8]) -> std::io::Result<()> {
    let tmp = path.with_extension("tmp");
    fs::write(&tmp, bytes)?;
    fs::rename(&tmp, path)
}

pub fn save_json<T: Serialize>(path: &Path, v: &T) -> std::io::Result<()> {
    let s = serde_json::to_vec_pretty(v).map_err(std::io::Error::other)?;
    write_atomic(path, &s)
}

pub fn load_json<T: DeserializeOwned + Default>(path: &Path) -> T {
    fs::read(path).ok().and_then(|b| serde_json::from_slice(&b).ok()).unwrap_or_default()
}

#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq)]
pub struct Region {
    pub x: u32,
    pub y: u32,
    pub w: u32,
    pub h: u32,
}

impl Default for Region {
    fn default() -> Self {
        Region { x: 100, y: 100, w: 120, h: 80 }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Settings {
    pub monitor: usize,
    pub region: Region,
    pub auto_add: bool,
    pub require_badge: bool,
    pub lobby: String,
    pub show_overlay: bool,
    pub watch_on_start: bool,
    pub check_updates: bool,
    pub start_with_os: bool,
    pub hotkey_watch: String,
    pub hotkey_undo: String,
    pub practice_each_side: usize,
    pub practice_backup: bool,
    pub chip_value: f64,
    pub start_balance: f64,
    pub pinned_config: Option<String>,
}

impl Default for Settings {
    fn default() -> Self {
        Settings {
            monitor: 0,
            region: Region::default(),
            auto_add: true,
            require_badge: true,
            lobby: "Lobby 1".into(),
            show_overlay: true,
            watch_on_start: false,
            check_updates: true,
            start_with_os: false,
            hotkey_watch: "F8".into(),
            hotkey_undo: "F9".into(),
            practice_each_side: 2,
            practice_backup: true,
            chip_value: 10_000.0,
            start_balance: 0.0,
            pinned_config: None,
        }
    }
}

impl Settings {
    pub fn path() -> PathBuf {
        data_dir().join("settings.json")
    }
    pub fn load() -> Self {
        load_json(&Self::path())
    }
    pub fn save(&self) {
        if let Err(e) = save_json(&Self::path(), self) {
            log(&format!("ERROR could not save settings: {e}"));
        }
    }
}

pub fn list_configs() -> Vec<String> {
    let mut v: Vec<String> = fs::read_dir(configs_dir())
        .map(|r| {
            r.flatten()
                .filter_map(|e| {
                    let p = e.path();
                    if p.extension()? != "json" { return None; }
                    Some(p.file_stem()?.to_string_lossy().into_owned())
                })
                .collect()
        })
        .unwrap_or_default();
    v.sort();
    v
}

pub fn sanitize_name(name: &str) -> String {
    name.chars()
        .filter(|c| c.is_alphanumeric() || matches!(c, ' ' | '-' | '_'))
        .collect::<String>()
        .trim()
        .to_string()
}

// ---------- logging ----------

const LOG_MAX: u64 = 1024 * 1024;
const LOG_KEEP: usize = 5;

static MEM_LOG: OnceLock<Mutex<VecDeque<String>>> = OnceLock::new();
static FILE_LOCK: Mutex<()> = Mutex::new(());

pub fn mem_log() -> &'static Mutex<VecDeque<String>> {
    MEM_LOG.get_or_init(|| Mutex::new(VecDeque::new()))
}

pub fn log(msg: &str) {
    let line = format!("{} {}", chrono::Local::now().format("%Y-%m-%d %H:%M:%S"), msg);
    if let Ok(mut m) = mem_log().lock() {
        m.push_back(line.clone());
        while m.len() > 500 {
            m.pop_front();
        }
    }
    let _g = FILE_LOCK.lock();
    let dir = log_dir();
    rotate(&dir);
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(dir.join("app.log")) {
        let _ = writeln!(f, "{line}");
    }
}

fn rotate(dir: &Path) {
    let cur = dir.join("app.log");
    if fs::metadata(&cur).map(|m| m.len() < LOG_MAX).unwrap_or(true) {
        return;
    }
    let _ = fs::remove_file(dir.join(format!("app.{}.log", LOG_KEEP - 1)));
    for i in (1..LOG_KEEP - 1).rev() {
        let _ = fs::rename(dir.join(format!("app.{i}.log")), dir.join(format!("app.{}.log", i + 1)));
    }
    let _ = fs::rename(&cur, dir.join("app.1.log"));
}

pub fn open_folder(p: &Path) {
    let cmd = if cfg!(windows) { "explorer" } else if cfg!(target_os = "macos") { "open" } else { "xdg-open" };
    log(&format!("Open folder {}", p.display()));
    if let Err(e) = std::process::Command::new(cmd).arg(p).spawn() {
        log(&format!("ERROR could not open folder: {e}"));
    }
}

/// Register or remove the app from OS startup (current user only).
pub fn set_start_with_os(on: bool) {
    let exe = std::env::current_exe().unwrap_or_default();
    #[cfg(windows)]
    {
        let args: Vec<String> = if on {
            vec!["add".into(), r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run".into(), "/v".into(), APP_NAME.into(), "/t".into(), "REG_SZ".into(), "/d".into(), format!("\"{}\"", exe.display()), "/f".into()]
        } else {
            vec!["delete".into(), r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run".into(), "/v".into(), APP_NAME.into(), "/f".into()]
        };
        let _ = std::process::Command::new("reg").args(args).status();
    }
    #[cfg(target_os = "linux")]
    {
        let dir = std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".config/autostart")).unwrap_or_default();
        let f = dir.join("roulette-tracker.desktop");
        if on {
            let _ = fs::create_dir_all(&dir);
            let _ = fs::write(&f, format!("[Desktop Entry]\nType=Application\nName=Roulette Tracker\nExec=\"{}\"\n", exe.display()));
        } else {
            let _ = fs::remove_file(f);
        }
    }
    #[cfg(target_os = "macos")]
    {
        let f = std::env::var_os("HOME").map(|h| PathBuf::from(h).join("Library/LaunchAgents/com.roulettetracker.app.plist")).unwrap_or_default();
        if on {
            let _ = fs::write(&f, format!(r#"<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict><key>Label</key><string>com.roulettetracker.app</string><key>ProgramArguments</key><array><string>{}</string></array><key>RunAtLoad</key><true/></dict></plist>"#, exe.display()));
        } else {
            let _ = fs::remove_file(f);
        }
    }
    log(&format!("Start with OS set to {on}"));
}

/// macOS DMG installs have no installer step, so the app adds its own desktop shortcut once.
pub fn macos_first_run_shortcut() {
    #[cfg(target_os = "macos")]
    {
        let flag = data_dir().join("shortcut.done");
        if flag.exists() {
            return;
        }
        if let (Ok(exe), Some(home)) = (std::env::current_exe(), std::env::var_os("HOME")) {
            if let Some(app) = exe.ancestors().find(|p| p.extension().is_some_and(|e| e == "app")) {
                let link = PathBuf::from(home).join("Desktop/Roulette Tracker");
                match std::os::unix::fs::symlink(app, &link) {
                    Ok(()) => log("Created desktop shortcut"),
                    Err(e) => log(&format!("ERROR could not create desktop shortcut: {e}")),
                }
            }
        }
        let _ = fs::write(flag, b"1");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn old_settings_load_with_defaults() {
        let s: Settings = serde_json::from_str(r#"{"interval_ms": 500}"#).unwrap();
        assert!(s.require_badge);
        assert_eq!(s.hotkey_watch, "F8");
    }

    #[test]
    fn atomic_write_roundtrip() {
        let p = std::env::temp_dir().join(format!("rt_test_{}.json", std::process::id()));
        save_json(&p, &Settings::default()).unwrap();
        let s: Settings = load_json(&p);
        assert_eq!(s, Settings::default());
        let _ = fs::remove_file(p);
    }

    #[test]
    fn names_are_sanitized() {
        assert_eq!(sanitize_name(" ../Casino A!* "), "Casino A");
    }
}
