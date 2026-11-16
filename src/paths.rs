//! Per-user folders. STRECHER_HOME overrides everything (used for testing).
use std::path::PathBuf;

fn home_override() -> Option<PathBuf> {
    std::env::var_os("STRECHER_HOME").map(PathBuf::from)
}

pub fn data_dir() -> PathBuf {
    let p = home_override().unwrap_or_else(|| {
        if cfg!(target_os = "linux") {
            dirs::config_dir().unwrap_or_else(std::env::temp_dir).join("strecher")
        } else {
            // Windows: %LOCALAPPDATA%\Strecher, macOS: ~/Library/Application Support/Strecher
            dirs::data_local_dir().unwrap_or_else(std::env::temp_dir).join("Strecher")
        }
    });
    let _ = std::fs::create_dir_all(&p);
    p
}

pub fn log_dir() -> PathBuf {
    if let Some(h) = home_override() {
        return h.join("logs");
    }
    if cfg!(target_os = "macos") {
        dirs::home_dir().unwrap_or_default().join("Library/Logs/Strecher")
    } else if cfg!(target_os = "linux") {
        dirs::state_dir().unwrap_or_else(std::env::temp_dir).join("strecher/logs")
    } else {
        data_dir().join("logs")
    }
}

pub fn config_file() -> PathBuf {
    data_dir().join("config.json")
}

pub fn applied_state_file() -> PathBuf {
    data_dir().join("applied_state.json")
}

/// Brightness calibration files: baseline.json, darkest.json, brightest.json
pub fn brightness_dir() -> PathBuf {
    let p = data_dir().join("brightness");
    let _ = std::fs::create_dir_all(&p);
    p
}
