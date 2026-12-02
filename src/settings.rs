//! Settings, named configs and paths. JSON, written atomically.
use crate::body::Creature;
use crate::train::TrainConfig;
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::path::{Path, PathBuf};

#[allow(dead_code)]
pub const APP: &str = "GaitForge";

pub fn data_dir() -> PathBuf {
    #[cfg(target_os = "windows")]
    let base = std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or_else(std::env::temp_dir).join(APP);
    #[cfg(target_os = "macos")]
    let base = std::env::var_os("HOME").map(PathBuf::from).unwrap_or_else(std::env::temp_dir).join("Library/Application Support").join(APP);
    #[cfg(not(any(target_os = "windows", target_os = "macos")))]
    let base = std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".config")))
        .unwrap_or_else(std::env::temp_dir)
        .join("gaitforge");
    base
}
pub fn configs_dir() -> PathBuf {
    data_dir().join("configs")
}
pub fn models_dir() -> PathBuf {
    data_dir().join("models")
}
pub fn log_dir() -> PathBuf {
    data_dir().join("logs")
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Hotkeys {
    pub toggle_training: String,
    pub reset_watch: String,
    pub toggle_log: String,
}
impl Default for Hotkeys {
    fn default() -> Self {
        Self { toggle_training: "F5".into(), reset_watch: "R".into(), toggle_log: "L".into() }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Settings {
    pub check_updates: bool,
    pub start_with_os: bool,
    pub pinned_config: Option<String>,
    pub hotkeys: Hotkeys,
    pub show_log: bool,
}
impl Default for Settings {
    fn default() -> Self {
        Self { check_updates: true, start_with_os: false, pinned_config: None, hotkeys: Hotkeys::default(), show_log: false }
    }
}

/// A named config: a creature plus its training settings.
#[derive(Clone, Debug, Serialize, Deserialize, Default)]
#[serde(default)]
pub struct NamedConfig {
    pub creature: Creature,
    pub train: TrainConfig,
}

pub fn write_atomic(path: &Path, data: &[u8]) -> std::io::Result<()> {
    if let Some(p) = path.parent() {
        std::fs::create_dir_all(p)?;
    }
    let tmp = path.with_extension("tmp");
    std::fs::write(&tmp, data)?;
    std::fs::rename(&tmp, path)
}

pub fn save_json<T: Serialize>(path: &Path, v: &T) -> Result<(), String> {
    let s = serde_json::to_vec_pretty(v).map_err(|e| e.to_string())?;
    write_atomic(path, &s).map_err(|e| format!("Could not save {}: {e}", path.display()))
}

pub fn load_json<T: DeserializeOwned>(path: &Path) -> Result<T, String> {
    let s = std::fs::read(path).map_err(|e| format!("Could not read {}: {e}", path.display()))?;
    serde_json::from_slice(&s).map_err(|e| format!("{} is not a valid file: {e}", path.display()))
}

impl Settings {
    pub fn path() -> PathBuf {
        data_dir().join("settings.json")
    }
    pub fn load() -> Self {
        load_json(&Self::path()).unwrap_or_default()
    }
    pub fn save(&self) {
        if let Err(e) = save_json(&Self::path(), self) {
            crate::logging::error(&e);
        }
    }
}

pub fn sanitize_name(s: &str) -> String {
    let n: String = s.chars().map(|c| if c.is_alphanumeric() || c == '-' || c == '_' || c == ' ' { c } else { '_' }).collect();
    let n = n.trim().to_string();
    if n.is_empty() { "unnamed".into() } else { n }
}

pub fn list_json(dir: &Path) -> Vec<String> {
    let mut v: Vec<String> = std::fs::read_dir(dir)
        .map(|r| {
            r.filter_map(|e| e.ok())
                .filter_map(|e| e.path().file_stem().filter(|_| e.path().extension().is_some_and(|x| x == "json")).map(|s| s.to_string_lossy().to_string()))
                .collect()
        })
        .unwrap_or_default();
    v.sort();
    v
}

pub fn open_folder(dir: &Path) {
    let _ = std::fs::create_dir_all(dir);
    #[cfg(target_os = "windows")]
    let r = std::process::Command::new("explorer").arg(dir).spawn();
    #[cfg(target_os = "macos")]
    let r = std::process::Command::new("open").arg(dir).spawn();
    #[cfg(not(any(target_os = "windows", target_os = "macos")))]
    let r = std::process::Command::new("xdg-open").arg(dir).spawn();
    if let Err(e) = r {
        crate::logging::error(&format!("Could not open folder {}: {e}", dir.display()));
    }
}

/// Start with the OS: HKCU Run (Windows), LaunchAgent (macOS), autostart .desktop (Linux).
pub fn set_autostart(on: bool) -> Result<(), String> {
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    #[cfg(target_os = "windows")]
    {
        let args: Vec<String> = if on {
            vec!["add".into(), r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run".into(), "/v".into(), APP.into(), "/t".into(), "REG_SZ".into(), "/d".into(), format!("\"{}\"", exe.display()), "/f".into()]
        } else {
            vec!["delete".into(), r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run".into(), "/v".into(), APP.into(), "/f".into()]
        };
        let st = std::process::Command::new("reg").args(&args).status().map_err(|e| e.to_string())?;
        if !st.success() && on {
            return Err("Windows refused to add the startup entry.".into());
        }
        Ok(())
    }
    #[cfg(target_os = "macos")]
    {
        let p = PathBuf::from(std::env::var("HOME").unwrap_or_default()).join("Library/LaunchAgents/com.gaitforge.app.plist");
        if on {
            let plist = format!(r#"<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict><key>Label</key><string>com.gaitforge.app</string><key>ProgramArguments</key><array><string>{}</string></array><key>RunAtLoad</key><true/></dict></plist>"#, exe.display());
            write_atomic(&p, plist.as_bytes()).map_err(|e| e.to_string())
        } else {
            let _ = std::fs::remove_file(p);
            Ok(())
        }
    }
    #[cfg(not(any(target_os = "windows", target_os = "macos")))]
    {
        let p = PathBuf::from(std::env::var("HOME").unwrap_or_default()).join(".config/autostart/gaitforge.desktop");
        if on {
            let d = format!("[Desktop Entry]\nType=Application\nName=GaitForge\nExec=\"{}\"\nX-GNOME-Autostart-enabled=true\n", exe.display());
            write_atomic(&p, d.as_bytes()).map_err(|e| e.to_string())
        } else {
            let _ = std::fs::remove_file(p);
            Ok(())
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn atomic_roundtrip_and_defaults() {
        let dir = std::env::temp_dir().join(format!("gf-set-{}", std::process::id()));
        let p = dir.join("s.json");
        let s = Settings { check_updates: false, ..Default::default() };
        save_json(&p, &s).unwrap();
        let l: Settings = load_json(&p).unwrap();
        assert_eq!(l, s);
        std::fs::write(&p, r#"{"show_log":true}"#).unwrap();
        let l: Settings = load_json(&p).unwrap();
        assert!(l.show_log && l.check_updates);
        assert_eq!(list_json(&dir), vec!["s".to_string()]);
        let _ = std::fs::remove_dir_all(dir);
    }
    #[test]
    fn names_are_sanitized() {
        assert_eq!(sanitize_name("../evil/x"), "___evil_x");
        assert_eq!(sanitize_name("  "), "unnamed");
    }
}
