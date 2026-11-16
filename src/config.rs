//! User settings, saved as JSON (same file and field names as the 1.x Python version).
use serde::{Deserialize, Serialize};

use crate::paths::config_file;

#[derive(Serialize, Deserialize, Clone, Copy, PartialEq, Eq, Debug)]
#[serde(rename_all = "lowercase")]
pub enum Scaling {
    Stretch,
    Aspect,
    Center,
}

impl Scaling {
    pub const ALL: [Scaling; 3] = [Scaling::Stretch, Scaling::Aspect, Scaling::Center];
    pub fn label(self) -> &'static str {
        match self {
            Scaling::Stretch => "Stretch to fill the screen",
            Scaling::Aspect => "Keep aspect ratio (black bars)",
            Scaling::Center => "Centered, no scaling",
        }
    }
}

#[derive(Serialize, Deserialize, Clone, Copy, PartialEq, Eq, Debug)]
#[serde(rename_all = "lowercase")]
pub enum ApplyMode {
    Auto,
    Manual,
}

impl ApplyMode {
    pub fn label(self) -> &'static str {
        match self {
            ApplyMode::Auto => "Only while the game is in focus",
            ApplyMode::Manual => "Always, until I press Revert",
        }
    }
}

#[derive(Serialize, Deserialize, Clone, Debug)]
#[serde(default)]
pub struct Config {
    pub width: u32,
    pub height: u32,
    /// 0 = keep the monitor's current refresh rate
    pub refresh: u32,
    pub scaling: Scaling,
    /// Monitor ids to change. Empty = primary monitor.
    pub monitors: Vec<String>,
    pub mode: ApplyMode,
    /// Part of the game's program name (case-insensitive)
    pub game_exes: Vec<String>,
    /// Wait this long after the game loses focus before switching back
    pub revert_delay_ms: u64,
    pub hotkeys: bool,
    pub auto_check_updates: bool,
    /// Empty = the branch this build came from
    pub update_branch: String,
    /// Brightness section: brighten dark scenes while the game is in focus
    pub bright_enabled: bool,
    /// 0..1, how bright the darkest scenes get (the slider)
    pub bright_strength: f32,
    /// How long the calibration recording runs
    pub calib_seconds: u64,
}

impl Default for Config {
    fn default() -> Self {
        Config {
            width: 1440,
            height: 1080,
            refresh: 0,
            scaling: Scaling::Stretch,
            monitors: vec![],
            mode: ApplyMode::Auto,
            game_exes: vec!["robrun".into()],
            revert_delay_ms: 1200,
            hotkeys: true,
            auto_check_updates: true,
            update_branch: String::new(),
            bright_enabled: false,
            bright_strength: 0.7,
            calib_seconds: 60,
        }
    }
}

impl Config {
    pub fn load() -> Config {
        let path = config_file();
        match std::fs::read_to_string(&path) {
            Ok(s) => serde_json::from_str(&s).unwrap_or_else(|e| {
                crate::lwarn!("Config file unreadable ({e}), using defaults");
                Config::default()
            }),
            Err(_) => Config::default(),
        }
    }

    pub fn save(&self) {
        let path = config_file();
        let tmp = path.with_extension("json.tmp");
        let result = serde_json::to_string_pretty(self)
            .map_err(|e| e.to_string())
            .and_then(|s| std::fs::write(&tmp, s).map_err(|e| e.to_string()))
            .and_then(|_| std::fs::rename(&tmp, &path).map_err(|e| e.to_string()));
        if let Err(e) = result {
            crate::lerror!("Could not save settings: {e}");
        }
    }
}
