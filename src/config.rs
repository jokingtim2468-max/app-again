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
    /// Only while the game window is in focus (desktop stays normal when you alt-tab)
    Auto,
    /// Whenever the game is running, focused or not
    Running,
    Manual,
}

impl ApplyMode {
    pub fn label(self) -> &'static str {
        match self {
            ApplyMode::Auto => "Only while the game is in focus",
            ApplyMode::Running => "Whenever the game is running",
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
    /// Saved setups per game. The fields above are always the active profile's live values.
    pub profiles: Vec<Profile>,
    pub active_profile: String,
    /// Switch to a profile when its game comes into focus
    pub auto_profiles: bool,
    /// Settings tab
    pub start_minimized: bool,
    pub close_to_tray: bool,
    pub hotkey_toggle: String,
    pub hotkey_revert: String,
    /// Color tab
    pub color_preset: crate::color::ColorPreset,
    pub color_intensity: f32,
    /// Performance tab: while gaming, use the High performance power plan
    pub perf_power: bool,
    /// Performance tab: while gaming, give the game high CPU priority
    pub perf_priority: bool,
    /// Performance tab: while gaming, CPU at full boost (min state 100%, boost mode Aggressive)
    pub perf_cpu: bool,
    /// First-run setup finished or skipped
    pub setup_done: bool,
    /// Saved config to load the moment the game starts ("" = keep current settings)
    pub launch_config: String,
}

/// One saved setup: which game it is for, plus its resolution and brightness settings.
#[derive(Serialize, Deserialize, Clone, Debug, PartialEq)]
#[serde(default)]
pub struct Profile {
    pub name: String,
    pub game_exes: Vec<String>,
    pub width: u32,
    pub height: u32,
    pub refresh: u32,
    pub scaling: Scaling,
    pub mode: ApplyMode,
    pub bright_enabled: bool,
    pub bright_strength: f32,
    pub color_preset: crate::color::ColorPreset,
    pub color_intensity: f32,
}

impl Default for Profile {
    fn default() -> Self {
        Config::default().snapshot("ROB RUN")
    }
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
            game_exes: vec!["robrun".into(), "rob run".into()], // ROB RUN.exe has a space
            revert_delay_ms: 1200,
            hotkeys: true,
            auto_check_updates: true,
            update_branch: String::new(),
            bright_enabled: false,
            bright_strength: 0.7,
            calib_seconds: 60,
            profiles: vec![],
            active_profile: String::new(),
            auto_profiles: true,
            start_minimized: true,
            close_to_tray: true,
            hotkey_toggle: "Ctrl+Alt+F9".into(),
            hotkey_revert: "Ctrl+Alt+F10".into(),
            color_preset: crate::color::ColorPreset::Off,
            color_intensity: 0.5,
            perf_power: true,
            perf_priority: true,
            perf_cpu: true,
            setup_done: false,
            launch_config: String::new(),
        }
    }
}

impl Config {
    /// The current live settings as a profile.
    pub fn snapshot(&self, name: &str) -> Profile {
        Profile {
            name: name.to_string(),
            game_exes: self.game_exes.clone(),
            width: self.width,
            height: self.height,
            refresh: self.refresh,
            scaling: self.scaling,
            mode: self.mode,
            bright_enabled: self.bright_enabled,
            bright_strength: self.bright_strength,
            color_preset: self.color_preset,
            color_intensity: self.color_intensity,
        }
    }

    /// Make `p` the live settings.
    pub fn load_profile(&mut self, p: &Profile) {
        self.game_exes = p.game_exes.clone();
        self.width = p.width;
        self.height = p.height;
        self.refresh = p.refresh;
        self.scaling = p.scaling;
        self.mode = p.mode;
        self.bright_enabled = p.bright_enabled;
        self.bright_strength = p.bright_strength;
        self.color_preset = p.color_preset;
        self.color_intensity = p.color_intensity;
        self.active_profile = p.name.clone();
    }

    /// Copy the live settings back into the active profile.
    pub fn sync_active(&mut self) {
        let snap = self.snapshot(&self.active_profile);
        if let Some(p) = self.profiles.iter_mut().find(|p| p.name == snap.name) {
            *p = snap;
        }
    }

    /// First run (or a 1.x config): turn the current settings into a "ROB RUN" profile.
    pub fn ensure_profiles(&mut self) {
        use crate::color::ColorPreset;
        let only_vivid = |p: ColorPreset| if p == ColorPreset::Off { p } else { ColorPreset::Vivid };
        self.color_preset = only_vivid(self.color_preset);
        // Older settings only knew "robrun"; the real program is "ROB RUN.exe" (with a space).
        let fix_rob = |g: &mut Vec<String>| {
            if g.len() == 1 && g[0].eq_ignore_ascii_case("robrun") {
                g.push("rob run".into());
            }
        };
        fix_rob(&mut self.game_exes);
        for p in &mut self.profiles {
            fix_rob(&mut p.game_exes);
        }
        for p in &mut self.profiles {
            p.color_preset = only_vivid(p.color_preset);
        }
        if self.profiles.is_empty() {
            let name = if self.active_profile.is_empty() { "ROB RUN".to_string() } else { self.active_profile.clone() };
            self.profiles.push(self.snapshot(&name));
            self.active_profile = name;
        }
        if !self.profiles.iter().any(|p| p.name == self.active_profile) {
            let first = self.profiles[0].clone();
            self.load_profile(&first);
        }
    }

    /// A name not used by any profile yet.
    pub fn unique_name(&self, base: &str) -> String {
        let mut name = base.to_string();
        let mut n = 2;
        while self.profiles.iter().any(|p| p.name == name) {
            name = format!("{base} {n}");
            n += 1;
        }
        name
    }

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
        let mut me = self.clone();
        me.sync_active();
        let path = config_file();
        let tmp = path.with_extension("json.tmp");
        let result = serde_json::to_string_pretty(&me)
            .map_err(|e| e.to_string())
            .and_then(|s| std::fs::write(&tmp, s).map_err(|e| e.to_string()))
            .and_then(|_| std::fs::rename(&tmp, &path).map_err(|e| e.to_string()));
        if let Err(e) = result {
            crate::lerror!("Could not save settings: {e}");
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn profiles_round_trip() {
        let mut c = Config::default();
        c.ensure_profiles();
        assert_eq!(c.active_profile, "ROB RUN");
        c.width = 1280;
        c.sync_active();
        let mut other = c.snapshot(&c.unique_name("ROB RUN"));
        other.width = 1024;
        other.game_exes = vec!["othergame".into()];
        assert_eq!(other.name, "ROB RUN 2");
        c.profiles.push(other.clone());
        c.load_profile(&other);
        assert_eq!((c.width, c.active_profile.as_str()), (1024, "ROB RUN 2"));
        let rob = c.profiles[0].clone();
        c.load_profile(&rob);
        assert_eq!(c.width, 1280);
    }

    #[test]
    fn old_config_gets_a_profile() {
        let old = r#"{"width":1280,"height":960,"game_exes":["robrun"]}"#;
        let mut c: Config = serde_json::from_str(old).unwrap();
        c.ensure_profiles();
        assert_eq!(c.profiles.len(), 1);
        assert_eq!(c.profiles[0].width, 1280);
    }
}
