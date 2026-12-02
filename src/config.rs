//! Settings and named configs, stored as JSON in the per-user data folder.
//! Every struct is `#[serde(default)]`, so missing fields load as defaults
//! and unknown fields are ignored. Writes go to a `.tmp` file that is then
//! renamed over the real file.
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

use crate::keys;
use crate::route::Route;
use crate::vision::{self, Grid, Template};

/// Where everything lives. `root` is the data folder; tests use a temp folder.
#[derive(Clone, Debug, PartialEq)]
pub struct Paths {
    pub root: PathBuf,
}

impl Paths {
    pub fn new(root: PathBuf) -> Self {
        Self { root }
    }

    /// Windows: %LOCALAPPDATA%\ReMouseHarvest. macOS: ~/Library/Application
    /// Support/ReMouseHarvest. Linux: ~/.config/remouse-harvest.
    pub fn default_root() -> Self {
        let root = if cfg!(windows) {
            dirs::data_local_dir().map(|d| d.join("ReMouseHarvest"))
        } else if cfg!(target_os = "macos") {
            dirs::data_dir().map(|d| d.join("ReMouseHarvest"))
        } else {
            dirs::config_dir().map(|d| d.join("remouse-harvest"))
        };
        Self::new(root.unwrap_or_else(|| PathBuf::from(".remouse-harvest")))
    }

    pub fn settings_file(&self) -> PathBuf {
        self.root.join("settings.json")
    }

    pub fn configs_dir(&self) -> PathBuf {
        self.root.join("configs")
    }

    pub fn config_file(&self, name: &str) -> PathBuf {
        self.configs_dir().join(format!("{name}.json"))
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

/// Mouse button used for the inventory click.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum ClickButton {
    Left,
    Right,
    Middle,
    Back,
    #[default]
    Forward,
}

impl ClickButton {
    pub const ALL: [ClickButton; 5] =
        [ClickButton::Left, ClickButton::Right, ClickButton::Middle, ClickButton::Back, ClickButton::Forward];

    /// Index used by `route::InputEvent::ButtonDown` and `player::Output::button`.
    pub fn index(self) -> u8 {
        match self {
            ClickButton::Left => 0,
            ClickButton::Right => 1,
            ClickButton::Middle => 2,
            ClickButton::Back => 3,
            ClickButton::Forward => 4,
        }
    }

    pub fn label(self) -> &'static str {
        match self {
            ClickButton::Left => "Left",
            ClickButton::Right => "Right",
            ClickButton::Middle => "Middle",
            ClickButton::Back => "Mouse Back (X1)",
            ClickButton::Forward => "Mouse Forward (X2)",
        }
    }
}

/// Key codes (see `keys`) for each hotkey.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default)]
pub struct Hotkeys {
    pub record: u32,
    pub mark: u32,
    pub start: u32,
    pub stop: u32,
    pub harvest: u32,
    pub slot: u32,
    pub teach: u32,
}

impl Default for Hotkeys {
    fn default() -> Self {
        Self {
            record: keys::VK_OEM_MINUS,
            mark: keys::VK_F,
            start: keys::VK_F6,
            stop: keys::VK_F8,
            harvest: keys::VK_E,
            slot: keys::VK_F7,
            teach: keys::VK_F9,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HotkeyKind {
    Record,
    Mark,
    Start,
    Stop,
    Harvest,
    Slot,
    Teach,
}

impl HotkeyKind {
    pub const ALL: [HotkeyKind; 7] = [
        HotkeyKind::Record,
        HotkeyKind::Mark,
        HotkeyKind::Start,
        HotkeyKind::Stop,
        HotkeyKind::Harvest,
        HotkeyKind::Slot,
        HotkeyKind::Teach,
    ];

    pub fn label(self) -> &'static str {
        match self {
            HotkeyKind::Record => "Record a new route",
            HotkeyKind::Mark => "Mark a point (Home, tables, Deposit)",
            HotkeyKind::Start => "Start the run",
            HotkeyKind::Stop => "Stop the run",
            HotkeyKind::Harvest => "Harvest key used in the game",
            HotkeyKind::Slot => "Record an inventory slot, or set a bag grid corner",
            HotkeyKind::Teach => "Teach a harvested plant bag",
        }
    }

    pub fn get(self, h: &Hotkeys) -> u32 {
        match self {
            HotkeyKind::Record => h.record,
            HotkeyKind::Mark => h.mark,
            HotkeyKind::Start => h.start,
            HotkeyKind::Stop => h.stop,
            HotkeyKind::Harvest => h.harvest,
            HotkeyKind::Slot => h.slot,
            HotkeyKind::Teach => h.teach,
        }
    }

    pub fn set(self, h: &mut Hotkeys, code: u32) {
        match self {
            HotkeyKind::Record => h.record = code,
            HotkeyKind::Mark => h.mark = code,
            HotkeyKind::Start => h.start = code,
            HotkeyKind::Stop => h.stop = code,
            HotkeyKind::Harvest => h.harvest = code,
            HotkeyKind::Slot => h.slot = code,
            HotkeyKind::Teach => h.teach = code,
        }
    }
}

/// Keys the app itself needs (Esc cancels, Enter ends the tables) cannot be
/// bound to a hotkey, and two hotkeys cannot share a key.
pub fn check_hotkey(h: &Hotkeys, kind: HotkeyKind, code: u32) -> Result<(), String> {
    if code == keys::VK_ESCAPE || code == keys::VK_RETURN {
        return Err(format!("{} is used by recording (cancel / tables done). Pick another key.", keys::name(code)));
    }
    for other in HotkeyKind::ALL {
        if other != kind && other.get(h) == code {
            return Err(format!("{} is already used for \"{}\".", keys::name(code), other.label()));
        }
    }
    Ok(())
}

/// Last window position, in screen points.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct WindowPos {
    pub x: f32,
    pub y: f32,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Settings {
    pub hotkeys: Hotkeys,
    pub table_wait_ms: u64,
    pub regrow_wait_secs: u64,
    pub click_button: ClickButton,
    pub color_filter: bool,
    pub tolerance: u8,
    pub pinned_config: Option<String>,
    pub start_with_os: bool,
    pub last_window: Option<WindowPos>,
    /// Tap a small A/D nudge during the regrow wait, so the character does
    /// not look idle. Off by default.
    pub anti_afk: bool,
    /// Seconds between nudges while `anti_afk` is on.
    pub anti_afk_every_secs: u64,
    /// Bag scan: how closely a cell must match a plant template (0..=1).
    pub match_threshold: f32,
    /// Key that closes the safe after a bag scan (a key code, see `keys`).
    pub close_key: u32,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            hotkeys: Hotkeys::default(),
            table_wait_ms: 5500,
            regrow_wait_secs: 600,
            click_button: ClickButton::default(),
            color_filter: false,
            tolerance: 30,
            pinned_config: None,
            start_with_os: false,
            last_window: None,
            anti_afk: false,
            anti_afk_every_secs: 90,
            match_threshold: vision::DEFAULT_THRESHOLD,
            close_key: keys::VK_ESCAPE,
        }
    }
}

/// An inventory slot: where to click, and optionally the colour sampled at
/// record time for the colour check.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default)]
pub struct Slot {
    pub x: i32,
    pub y: i32,
    pub reference: Option<[u8; 3]>,
}

/// Contents of configs/<name>.json. Configs saved before the bag scan have
/// no `bag_grid` or `templates`; they keep clicking the inventory slots.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct NamedConfig {
    pub route: Route,
    pub inventory_slots: Vec<Slot>,
    pub bag_grid: Option<Grid>,
    pub templates: Vec<Template>,
}

/// Writes `data` to `path` through `path.tmp`, then renames it into place.
pub fn write_atomic(path: &Path, data: &[u8]) -> Result<(), String> {
    let describe = |e: std::io::Error| format!("couldn't write {} ({e})", path.display());
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|e| format!("couldn't create {} ({e})", parent.display()))?;
    }
    let mut name = path.file_name().unwrap_or_default().to_os_string();
    name.push(".tmp");
    let tmp = path.with_file_name(name);
    {
        let mut f = fs::File::create(&tmp).map_err(describe)?;
        f.write_all(data).map_err(describe)?;
        f.sync_all().map_err(describe)?;
    }
    fs::rename(&tmp, path).map_err(describe)
}

/// Reads settings. A missing file gives defaults silently; an unreadable
/// file gives defaults plus a warning for the log.
pub fn load_settings(paths: &Paths) -> (Settings, Option<String>) {
    let path = paths.settings_file();
    match fs::read_to_string(&path) {
        Ok(text) => match serde_json::from_str::<Settings>(&text) {
            Ok(s) => (s, None),
            Err(e) => (
                Settings::default(),
                Some(format!("Settings file could not be read ({e}). Default settings are used; the file is kept.")),
            ),
        },
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => (Settings::default(), None),
        Err(e) => (Settings::default(), Some(format!("Settings file could not be opened ({e}). Default settings are used."))),
    }
}

pub fn save_settings(paths: &Paths, settings: &Settings) -> Result<(), String> {
    let text = serde_json::to_string_pretty(settings).map_err(|e| e.to_string())?;
    write_atomic(&paths.settings_file(), text.as_bytes())
}

/// Turns user input into a safe config name: letters, digits, spaces, `-`
/// and `_`, 1 to 60 characters.
pub fn sanitize_name(input: &str) -> Result<String, String> {
    let name = input.trim();
    if name.is_empty() {
        return Err("Type a name for the config first.".to_string());
    }
    if name.chars().count() > 60 {
        return Err("Config names can be at most 60 characters.".to_string());
    }
    if !name.chars().all(|c| c.is_alphanumeric() || c == ' ' || c == '-' || c == '_') {
        return Err("Use only letters, numbers, spaces, '-' or '_' in a config name.".to_string());
    }
    Ok(name.to_string())
}

pub fn load_config(paths: &Paths, name: &str) -> Result<NamedConfig, String> {
    let path = paths.config_file(name);
    let text = fs::read_to_string(&path)
        .map_err(|e| format!("Couldn't read config \"{name}\" ({e}). Check that {} exists.", path.display()))?;
    serde_json::from_str(&text).map_err(|e| format!("Config \"{name}\" is damaged ({e}). It was not changed."))
}

pub fn save_config(paths: &Paths, name: &str, config: &NamedConfig) -> Result<(), String> {
    let text = serde_json::to_string_pretty(config).map_err(|e| e.to_string())?;
    write_atomic(&paths.config_file(name), text.as_bytes())
}

/// Names of saved configs, sorted case-insensitively.
pub fn list_configs(paths: &Paths) -> Vec<String> {
    let Ok(entries) = fs::read_dir(paths.configs_dir()) else {
        return Vec::new();
    };
    let mut names: Vec<String> = entries
        .filter_map(|e| e.ok())
        .map(|e| e.path())
        .filter(|p| p.extension().is_some_and(|x| x == "json"))
        .filter_map(|p| p.file_stem().map(|s| s.to_string_lossy().into_owned()))
        .collect();
    names.sort_by_key(|n| n.to_lowercase());
    names
}

#[cfg(test)]
pub fn test_dir(tag: &str) -> PathBuf {
    use std::time::{SystemTime, UNIX_EPOCH};
    let nanos = SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_nanos()).unwrap_or(0);
    let dir = std::env::temp_dir().join(format!("remouse-test-{tag}-{}-{nanos}", std::process::id()));
    fs::create_dir_all(&dir).expect("create test dir");
    dir
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::route::{InputEvent, PointKind, Segment, TimedEvent};

    #[test]
    fn settings_round_trip() {
        let paths = Paths::new(test_dir("settings-rt"));
        let mut s = Settings::default();
        s.table_wait_ms = 6000;
        s.regrow_wait_secs = 120;
        s.click_button = ClickButton::Right;
        s.color_filter = true;
        s.tolerance = 12;
        s.pinned_config = Some("Main farm".into());
        s.start_with_os = true;
        s.last_window = Some(WindowPos { x: 10.0, y: 20.0 });
        s.hotkeys.start = 0x70;
        s.anti_afk = true;
        s.anti_afk_every_secs = 120;
        s.match_threshold = 0.72;
        s.close_key = keys::VK_TAB;
        save_settings(&paths, &s).unwrap();
        let (loaded, warning) = load_settings(&paths);
        assert_eq!(loaded, s);
        assert!(warning.is_none());
        assert!(!paths.settings_file().with_file_name("settings.json.tmp").exists());
    }

    #[test]
    fn settings_missing_and_unknown_fields_load() {
        let paths = Paths::new(test_dir("settings-partial"));
        assert_eq!(load_settings(&paths).0, Settings::default());
        fs::create_dir_all(&paths.root).unwrap();
        fs::write(
            paths.settings_file(),
            r#"{ "table_wait_ms": 7000, "future_option": [1,2,3], "hotkeys": { "stop": 119 } }"#,
        )
        .unwrap();
        let (s, warning) = load_settings(&paths);
        assert!(warning.is_none());
        assert_eq!(s.table_wait_ms, 7000);
        assert_eq!(s.hotkeys.stop, 119);
        assert_eq!(s.hotkeys.start, keys::VK_F6, "missing hotkey fields keep their default");
        assert_eq!(s.regrow_wait_secs, 600);
    }

    #[test]
    fn damaged_settings_fall_back_with_warning() {
        let paths = Paths::new(test_dir("settings-bad"));
        fs::create_dir_all(&paths.root).unwrap();
        fs::write(paths.settings_file(), "{ not json").unwrap();
        let (s, warning) = load_settings(&paths);
        assert_eq!(s, Settings::default());
        assert!(warning.unwrap().contains("could not be read"));
    }

    #[test]
    fn named_config_round_trip_and_partial_load() {
        let paths = Paths::new(test_dir("config-rt"));
        let cfg = NamedConfig {
            route: Route {
                segments: vec![Segment {
                    to: PointKind::Table(1),
                    events: vec![TimedEvent { t_ms: 5, ev: InputEvent::KeyDown(0x57) }],
                    end_ms: 900,
                }],
            },
            inventory_slots: vec![Slot { x: 10, y: 20, reference: Some([1, 2, 3]) }, Slot { x: 30, y: 40, reference: None }],
            bag_grid: Some(Grid { left: 574, top: 115, pitch_x: 76.0, pitch_y: 76.0, cols: 6, rows: 9 }),
            templates: vec![Template { w: 2, h: 2, gray: vec![0, 10, 20, 30] }],
        };
        save_config(&paths, "Main farm", &cfg).unwrap();
        assert_eq!(load_config(&paths, "Main farm").unwrap(), cfg);
        assert_eq!(list_configs(&paths), vec!["Main farm".to_string()]);

        fs::write(paths.config_file("old"), r#"{ "inventory_slots": [{"x": 1, "y": 2, "extra": true}], "mystery": 1 }"#).unwrap();
        let old = load_config(&paths, "old").unwrap();
        assert!(old.route.segments.is_empty());
        assert_eq!(old.inventory_slots, vec![Slot { x: 1, y: 2, reference: None }]);
        assert_eq!(old.bag_grid, None, "a config without a bag scan keeps the slot behaviour");
        assert!(old.templates.is_empty());
    }

    #[test]
    fn damaged_config_is_an_error_not_a_panic() {
        let paths = Paths::new(test_dir("config-bad"));
        fs::create_dir_all(paths.configs_dir()).unwrap();
        fs::write(paths.config_file("broken"), "[1,2").unwrap();
        let err = load_config(&paths, "broken").unwrap_err();
        assert!(err.contains("damaged"));
        assert!(load_config(&paths, "missing").unwrap_err().contains("Couldn't read"));
    }

    #[test]
    fn config_names_are_sanitized() {
        assert_eq!(sanitize_name("  Main farm-2 "), Ok("Main farm-2".to_string()));
        assert!(sanitize_name("   ").is_err());
        assert!(sanitize_name("../evil").is_err());
        assert!(sanitize_name("a/b").is_err());
        assert!(sanitize_name(&"x".repeat(61)).is_err());
    }

    #[test]
    fn list_configs_ignores_other_files() {
        let paths = Paths::new(test_dir("config-list"));
        let cfg = NamedConfig::default();
        save_config(&paths, "beta", &cfg).unwrap();
        save_config(&paths, "Alpha", &cfg).unwrap();
        fs::write(paths.configs_dir().join("notes.txt"), "x").unwrap();
        assert_eq!(list_configs(&paths), vec!["Alpha".to_string(), "beta".to_string()]);
    }

    #[test]
    fn click_button_index_matches_player_order() {
        assert_eq!(ClickButton::Left.index(), 0);
        assert_eq!(ClickButton::Forward.index(), 4);
        assert_eq!(ClickButton::default(), ClickButton::Forward);
    }

    #[test]
    fn hotkey_validation() {
        let h = Hotkeys::default();
        assert!(check_hotkey(&h, HotkeyKind::Stop, keys::VK_ESCAPE).is_err());
        assert!(check_hotkey(&h, HotkeyKind::Mark, keys::VK_RETURN).is_err());
        assert!(check_hotkey(&h, HotkeyKind::Mark, keys::VK_F6).is_err(), "F6 is Start");
        assert!(check_hotkey(&h, HotkeyKind::Mark, 0x51).is_ok(), "Q is free");
        assert!(check_hotkey(&h, HotkeyKind::Stop, keys::VK_F8).is_ok(), "rebinding to own key is fine");
        assert!(check_hotkey(&h, HotkeyKind::Mark, keys::VK_F9).is_err(), "F9 is Teach");
        assert!(check_hotkey(&h, HotkeyKind::Slot, keys::VK_F9).is_err(), "F9 is Teach");
    }

    #[test]
    fn settings_from_before_the_bag_scan_keep_their_values() {
        let paths = Paths::new(test_dir("settings-v1"));
        fs::create_dir_all(&paths.root).unwrap();
        fs::write(paths.settings_file(), r#"{ "table_wait_ms": 6100, "hotkeys": { "stop": 119, "harvest": 69, "slot": 118, "mark": 70, "record": 189, "start": 117 } }"#).unwrap();
        let (s, warning) = load_settings(&paths);
        assert!(warning.is_none());
        assert_eq!(s.table_wait_ms, 6100);
        assert!(!s.anti_afk);
        assert_eq!(s.anti_afk_every_secs, 90);
        assert_eq!(s.match_threshold, vision::DEFAULT_THRESHOLD);
        assert_eq!(s.close_key, keys::VK_ESCAPE);
        assert_eq!(s.hotkeys.teach, keys::VK_F9, "missing teach hotkey gets its default");
    }
}
