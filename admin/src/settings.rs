//! Where the app keeps its files, and the small settings file. Settings hold
//! nothing secret: no password, no tokens, no keys.
use std::fs;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

/// Per-user data folder. Windows: %LOCALAPPDATA%\Greenhouse Admin,
/// macOS: ~/Library/Application Support/Greenhouse Admin,
/// Linux: ~/.config/greenhouse-admin.
#[derive(Debug, Clone)]
pub struct Paths {
    pub root: PathBuf,
}

impl Paths {
    pub fn new(root: PathBuf) -> Self {
        Self { root }
    }

    pub fn default_root() -> Self {
        let root = if cfg!(windows) {
            dirs::data_local_dir().map(|d| d.join("Greenhouse Admin"))
        } else if cfg!(target_os = "macos") {
            dirs::data_dir().map(|d| d.join("Greenhouse Admin"))
        } else {
            dirs::config_dir().map(|d| d.join("greenhouse-admin"))
        };
        Self::new(root.unwrap_or_else(|| PathBuf::from(".greenhouse-admin")))
    }

    pub fn settings_file(&self) -> PathBuf {
        self.root.join("settings.json")
    }

    pub fn logs_dir(&self) -> PathBuf {
        self.root.join("logs")
    }

    pub fn lock_file(&self) -> PathBuf {
        self.root.join("app.lock")
    }

    pub fn focus_file(&self) -> PathBuf {
        self.root.join("focus.req")
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Settings {
    /// Pre-fills the email field. Never the password.
    pub last_email: String,
    pub check_updates_on_start: bool,
    pub show_log_panel: bool,
    /// macOS only: the app makes its own desktop shortcut once, on first run.
    pub desktop_shortcut_made: bool,
}

impl Default for Settings {
    fn default() -> Self {
        Self { last_email: String::new(), check_updates_on_start: true, show_log_panel: false, desktop_shortcut_made: false }
    }
}

/// Loads the settings. A missing file gives the defaults silently; a damaged
/// file gives the defaults plus a warning for the status line.
pub fn load_settings(paths: &Paths) -> (Settings, Option<String>) {
    match fs::read_to_string(paths.settings_file()) {
        Ok(text) => match serde_json::from_str::<Settings>(&text) {
            Ok(s) => (s, None),
            Err(e) => (Settings::default(), Some(format!("Settings file was damaged and has been reset ({e})."))),
        },
        Err(_) => (Settings::default(), None),
    }
}

pub fn save_settings(paths: &Paths, settings: &Settings) -> Result<(), String> {
    let text = serde_json::to_string_pretty(settings).map_err(|e| e.to_string())?;
    write_atomic(&paths.settings_file(), text.as_bytes())
}

/// Writes to a temp file next to `path`, then renames it over `path`, so a
/// crash mid-write never leaves a half-written file behind.
pub fn write_atomic(path: &Path, data: &[u8]) -> Result<(), String> {
    use std::io::Write;
    if let Some(dir) = path.parent() {
        fs::create_dir_all(dir).map_err(|e| format!("Couldn't create {} ({e})", dir.display()))?;
    }
    let mut tmp_name = path.file_name().unwrap_or_default().to_os_string();
    tmp_name.push(".tmp");
    let tmp = path.with_file_name(tmp_name);
    let result = (|| -> std::io::Result<()> {
        let mut f = fs::File::create(&tmp)?;
        f.write_all(data)?;
        f.sync_all()?;
        fs::rename(&tmp, path)
    })();
    if result.is_err() {
        let _ = fs::remove_file(&tmp);
    }
    result.map_err(|e| format!("Couldn't save {} ({e})", path.display()))
}

#[cfg(test)]
pub fn test_dir(tag: &str) -> PathBuf {
    let nanos = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_nanos()).unwrap_or(0);
    let dir = std::env::temp_dir().join(format!("greenhouse-admin-tests-{}-{tag}-{nanos}", std::process::id()));
    fs::create_dir_all(&dir).unwrap();
    dir
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn missing_file_gives_defaults_without_warning() {
        let paths = Paths::new(test_dir("settings-missing"));
        let (s, warning) = load_settings(&paths);
        assert_eq!(s, Settings::default());
        assert!(warning.is_none());
    }

    #[test]
    fn missing_and_unknown_fields_fall_back_to_defaults() {
        let paths = Paths::new(test_dir("settings-partial"));
        fs::create_dir_all(&paths.root).unwrap();
        fs::write(paths.settings_file(), r#"{"last_email":"owner@example.com","from_the_future":42}"#).unwrap();
        let (s, warning) = load_settings(&paths);
        assert!(warning.is_none());
        assert_eq!(s.last_email, "owner@example.com");
        assert!(s.check_updates_on_start, "missing bool takes its default");
        assert!(!s.show_log_panel);
    }

    #[test]
    fn damaged_file_resets_with_a_warning() {
        let paths = Paths::new(test_dir("settings-bad"));
        fs::create_dir_all(&paths.root).unwrap();
        fs::write(paths.settings_file(), "{ not json").unwrap();
        let (s, warning) = load_settings(&paths);
        assert_eq!(s, Settings::default());
        assert!(warning.unwrap().contains("damaged"));
    }

    #[test]
    fn save_then_load_round_trips_and_leaves_no_temp_file() {
        let paths = Paths::new(test_dir("settings-rt"));
        let s = Settings { last_email: "a@b.c".into(), check_updates_on_start: false, show_log_panel: true, desktop_shortcut_made: true };
        save_settings(&paths, &s).unwrap();
        save_settings(&paths, &s).unwrap(); // second write replaces the first
        assert_eq!(load_settings(&paths).0, s);
        let leftovers: Vec<_> = fs::read_dir(&paths.root).unwrap().flatten().map(|e| e.file_name()).collect();
        assert!(leftovers.iter().all(|n| !n.to_string_lossy().ends_with(".tmp")), "{leftovers:?}");
    }

    #[test]
    fn atomic_write_replaces_existing_content() {
        let dir = test_dir("atomic");
        let path = dir.join("thing.json");
        fs::write(&path, "old").unwrap();
        write_atomic(&path, b"new").unwrap();
        assert_eq!(fs::read_to_string(&path).unwrap(), "new");
    }

    #[test]
    fn settings_file_never_holds_secrets() {
        let text = serde_json::to_string(&Settings::default()).unwrap();
        assert!(!text.contains("password") && !text.contains("token"));
    }
}
