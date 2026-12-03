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
use crate::stats::Tally;

/// Where everything lives. `root` is the data folder; tests use a temp folder.
#[derive(Clone, Debug, PartialEq)]
pub struct Paths {
    pub root: PathBuf,
}

impl Paths {
    pub fn new(root: PathBuf) -> Self {
        Self { root }
    }

    /// Windows: %LOCALAPPDATA%\Greenhouse. macOS: ~/Library/Application
    /// Support/Greenhouse. Linux: ~/.config/greenhouse.
    pub fn default_root() -> Self {
        let root = user_folder(DATA_FOLDER, LINUX_FOLDER);
        Self::new(root.unwrap_or_else(|| PathBuf::from(".greenhouse")))
    }

    /// The folder the app used before the rename to Greenhouse (0.6.0 and
    /// earlier), in the same place as `default_root`.
    pub fn legacy_root() -> Option<PathBuf> {
        user_folder(LEGACY_FOLDER, LEGACY_LINUX_FOLDER)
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
        self.root.join("greenhouse.lock")
    }

    pub fn focus_file(&self) -> PathBuf {
        self.root.join("focus.req")
    }

    /// Debug captures from failed runs (see debug.rs).
    pub fn debug_dir(&self) -> PathBuf {
        self.root.join("debug")
    }
}

/// Per-user data folder name on Windows and macOS (under the OS data folder).
pub const DATA_FOLDER: &str = "Greenhouse";
/// Per-user config folder name on Linux (under ~/.config).
pub const LINUX_FOLDER: &str = "greenhouse";
/// The names used up to 0.6.0 (ReMouse Harvest).
pub const LEGACY_FOLDER: &str = "ReMouseHarvest";
pub const LEGACY_LINUX_FOLDER: &str = "remouse-harvest";
/// Written into the old folder after its contents are copied to the new one.
pub const MOVED_NOTE: &str = "MOVED-TO-GREENHOUSE.txt";
/// Top-level files that are never copied: they belong to a running copy.
const NOT_COPIED: [&str; 3] = ["app.lock", "greenhouse.lock", "focus.req"];

/// The folder called `name_other` on Windows and macOS (under the OS data
/// folder), or `name_linux` on Linux (under the config folder).
fn user_folder(name_other: &str, name_linux: &str) -> Option<PathBuf> {
    if cfg!(windows) {
        dirs::data_local_dir().map(|d| d.join(name_other))
    } else if cfg!(target_os = "macos") {
        dirs::data_dir().map(|d| d.join(name_other))
    } else {
        dirs::config_dir().map(|d| d.join(name_linux))
    }
}

/// What `migrate_legacy` did.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Migration {
    /// Nothing to do: the new folder exists, or there was no old folder.
    NotNeeded,
    /// This many files were copied from the old folder.
    Copied(usize),
}

/// On the first start of Greenhouse, copies the settings, configs, logs and
/// debug captures from the old folder into the new one, when the new folder does
/// not exist yet. The old folder is kept, with a note saying where the data went.
/// A copy that fails part way is removed, so the next start tries again.
pub fn migrate_legacy(old: &Path, new: &Path) -> Result<Migration, String> {
    if new.exists() || !old.is_dir() {
        return Ok(Migration::NotNeeded);
    }
    let mut copied = 0;
    if let Err(e) = copy_tree(old, new, true, &mut copied) {
        let _ = fs::remove_dir_all(new);
        return Err(format!("couldn't copy {} to {} ({e})", old.display(), new.display()));
    }
    let note = format!(
        "Greenhouse keeps its settings, configs, logs and debug captures in {} now.\n\
         This folder was copied there on first start. Greenhouse no longer uses it.\n",
        new.display()
    );
    if let Err(e) = fs::write(old.join(MOVED_NOTE), note) {
        log::warn!("Could not leave the moved-folder note in the old folder ({e})");
    }
    Ok(Migration::Copied(copied))
}

fn copy_tree(src: &Path, dst: &Path, top: bool, copied: &mut usize) -> std::io::Result<()> {
    fs::create_dir_all(dst)?;
    for entry in fs::read_dir(src)? {
        let entry = entry?;
        let name = entry.file_name();
        if top && NOT_COPIED.iter().any(|n| name == *n) {
            continue;
        }
        let from = entry.path();
        let to = dst.join(&name);
        if entry.file_type()?.is_dir() {
            copy_tree(&from, &to, false, copied)?;
        } else {
            fs::copy(&from, &to)?;
            *copied += 1;
        }
    }
    Ok(())
}

/// Mouse button used for the bag clicks.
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
    /// Pauses a running run, and resumes it. Added in 0.5.0; older files
    /// get the default.
    pub pause: u32,
}

impl Default for Hotkeys {
    fn default() -> Self {
        Self {
            record: keys::VK_OEM_MINUS,
            mark: keys::VK_F,
            start: keys::VK_F6,
            stop: keys::VK_F8,
            harvest: keys::VK_E,
            pause: keys::VK_F7,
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
    Pause,
}

impl HotkeyKind {
    pub const ALL: [HotkeyKind; 6] = [
        HotkeyKind::Record,
        HotkeyKind::Mark,
        HotkeyKind::Start,
        HotkeyKind::Stop,
        HotkeyKind::Harvest,
        HotkeyKind::Pause,
    ];

    pub fn label(self) -> &'static str {
        match self {
            HotkeyKind::Record => "Record a new route",
            HotkeyKind::Mark => "Mark a point (Home, tables, Deposit)",
            HotkeyKind::Start => "Start the run",
            HotkeyKind::Stop => "Stop the run",
            HotkeyKind::Harvest => "Harvest key used in the game",
            HotkeyKind::Pause => "Pause or resume the run",
        }
    }

    pub fn get(self, h: &Hotkeys) -> u32 {
        match self {
            HotkeyKind::Record => h.record,
            HotkeyKind::Mark => h.mark,
            HotkeyKind::Start => h.start,
            HotkeyKind::Stop => h.stop,
            HotkeyKind::Harvest => h.harvest,
            HotkeyKind::Pause => h.pause,
        }
    }

    pub fn set(self, h: &mut Hotkeys, code: u32) {
        match self {
            HotkeyKind::Record => h.record = code,
            HotkeyKind::Mark => h.mark = code,
            HotkeyKind::Start => h.start = code,
            HotkeyKind::Stop => h.stop = code,
            HotkeyKind::Harvest => h.harvest = code,
            HotkeyKind::Pause => h.pause = code,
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
    pub pinned_config: Option<String>,
    pub start_with_os: bool,
    pub last_window: Option<WindowPos>,
    /// Short random walk during the regrow wait, so the character does not
    /// look idle. Off by default.
    pub anti_afk: bool,
    /// Minutes between walks while `anti_afk` is on (1 to 30).
    pub anti_afk_every_mins: u64,
    /// Compare the view with the saved one at each point, and correct the
    /// heading and position before acting. On by default.
    pub visual_correction: bool,
    /// Draw dots over the game window as points are marked and corrected.
    pub show_point_markers: bool,
    /// Key that closes the safe after a deposit (a key code, see `keys`).
    pub close_key: u32,
    /// Read from files written before 0.4.0 (seconds between nudges). Turned
    /// into `anti_afk_every_mins` on load and never written back.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub anti_afk_every_secs: Option<u64>,
    /// Stop after this many hours of run time, finishing the current cycle at
    /// Home. 0 means no limit. (Added in 0.5.0.)
    pub stop_after_hours: u64,
    /// Stop after this many cycles, finishing the current one at Home. 0 means
    /// no limit. (Added in 0.5.0.)
    pub stop_after_cycles: u64,
    /// The email of the last account that signed in on this PC. The only
    /// account detail kept: never the password, never a token. (Added in 0.6.0.)
    pub account_email: Option<String>,
    /// Bags clicked into the safe and their value, over the whole life of this
    /// install. Missing in files from before 0.8.0, which load as zero.
    pub lifetime: Tally,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            hotkeys: Hotkeys::default(),
            table_wait_ms: 5500,
            regrow_wait_secs: 600,
            click_button: ClickButton::default(),
            pinned_config: None,
            start_with_os: false,
            last_window: None,
            anti_afk: false,
            anti_afk_every_mins: 5,
            visual_correction: true,
            show_point_markers: true,
            close_key: keys::VK_ESCAPE,
            anti_afk_every_secs: None,
            stop_after_hours: 0,
            stop_after_cycles: 0,
            account_email: None,
            lifetime: Tally::default(),
        }
    }
}

/// Bounds for `anti_afk_every_mins`.
pub const ANTI_AFK_MINS: std::ops::RangeInclusive<u64> = 1..=30;
/// Bounds for the run limits in Settings (0 means off).
pub const STOP_HOURS: std::ops::RangeInclusive<u64> = 0..=72;
pub const STOP_CYCLES: std::ops::RangeInclusive<u64> = 0..=500;

impl Settings {
    /// Brings a loaded file up to date: an old seconds setting becomes minutes,
    /// and out-of-range values are clamped.
    fn migrate(&mut self) {
        if let Some(secs) = self.anti_afk_every_secs.take() {
            self.anti_afk_every_mins = secs / 60;
        }
        self.anti_afk_every_mins = self.anti_afk_every_mins.clamp(*ANTI_AFK_MINS.start(), *ANTI_AFK_MINS.end());
        self.stop_after_hours = self.stop_after_hours.clamp(*STOP_HOURS.start(), *STOP_HOURS.end());
        self.stop_after_cycles = self.stop_after_cycles.clamp(*STOP_CYCLES.start(), *STOP_CYCLES.end());
    }
}

/// Contents of configs/<name>.json. Older files may also hold inventory
/// slots, a bag grid and templates; those fields are ignored and dropped the
/// next time the config is saved.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct NamedConfig {
    pub route: Route,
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
            Ok(mut s) => {
                s.migrate();
                (s, None)
            }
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

/// Deletes a saved config's file. A file that is already gone is not an error.
pub fn delete_config(paths: &Paths, name: &str) -> Result<(), String> {
    match fs::remove_file(paths.config_file(name)) {
        Ok(()) => Ok(()),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(e) => Err(format!("couldn't delete config \"{name}\" ({e})")),
    }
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
        s.pinned_config = Some("Main farm".into());
        s.start_with_os = true;
        s.last_window = Some(WindowPos { x: 10.0, y: 20.0 });
        s.hotkeys.start = 0x70;
        s.anti_afk = true;
        s.anti_afk_every_mins = 3;
        s.visual_correction = false;
        s.show_point_markers = false;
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
                    snapshot: None,
                }],
            },
        };
        save_config(&paths, "Main farm", &cfg).unwrap();
        assert_eq!(load_config(&paths, "Main farm").unwrap(), cfg);
        assert_eq!(list_configs(&paths), vec!["Main farm".to_string()]);

        // A config saved before the bag scan: its extra fields are ignored.
        fs::write(
            paths.config_file("old"),
            r#"{ "inventory_slots": [{"x": 1, "y": 2}], "bag_grid": {"left": 574}, "templates": [], "mystery": 1 }"#,
        )
        .unwrap();
        let old = load_config(&paths, "old").unwrap();
        assert!(old.route.segments.is_empty());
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
        assert!(check_hotkey(&h, HotkeyKind::Mark, 0x78).is_ok(), "F9 is free now that teach is gone");
    }

    #[test]
    fn pause_hotkey_defaults_to_f7_and_older_files_get_it() {
        let paths = Paths::new(test_dir("settings-pause"));
        fs::create_dir_all(&paths.root).unwrap();
        fs::write(paths.settings_file(), r#"{ "hotkeys": { "stop": 119 } }"#).unwrap();
        let (s, _) = load_settings(&paths);
        assert_eq!(s.hotkeys.pause, keys::VK_F7);
        assert!(check_hotkey(&s.hotkeys, HotkeyKind::Mark, keys::VK_F7).is_err(), "F7 belongs to Pause");
        assert!(check_hotkey(&s.hotkeys, HotkeyKind::Pause, keys::VK_F7).is_ok());
        assert_eq!(keys::name(keys::VK_F7), "F7");
    }

    #[test]
    fn limits_default_to_off_and_are_kept_in_range() {
        let paths = Paths::new(test_dir("settings-limits"));
        fs::create_dir_all(&paths.root).unwrap();
        assert_eq!((Settings::default().stop_after_hours, Settings::default().stop_after_cycles), (0, 0));
        fs::write(paths.settings_file(), r#"{ "stop_after_hours": 900, "stop_after_cycles": 7 }"#).unwrap();
        let (s, _) = load_settings(&paths);
        assert_eq!(s.stop_after_hours, 72);
        assert_eq!(s.stop_after_cycles, 7);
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
        assert_eq!(s.anti_afk_every_mins, 5);
        assert!(s.visual_correction, "new switches default on");
        assert!(s.show_point_markers);
        assert_eq!(s.close_key, keys::VK_ESCAPE);
        assert_eq!(s.hotkeys.harvest, 69);
    }

    #[test]
    fn old_anti_afk_seconds_become_minutes_and_are_not_written_back() {
        let paths = Paths::new(test_dir("settings-anti-afk"));
        fs::create_dir_all(&paths.root).unwrap();
        fs::write(paths.settings_file(), r#"{ "anti_afk": true, "anti_afk_every_secs": 240 }"#).unwrap();
        let (s, _) = load_settings(&paths);
        assert_eq!(s.anti_afk_every_mins, 4);
        assert_eq!(s.anti_afk_every_secs, None);
        save_settings(&paths, &s).unwrap();
        let text = fs::read_to_string(paths.settings_file()).unwrap();
        assert!(!text.contains("anti_afk_every_secs"), "{text}");
        assert!(text.contains("anti_afk_every_mins"));
    }

    #[test]
    fn anti_afk_interval_is_kept_in_range() {
        let paths = Paths::new(test_dir("settings-range"));
        fs::create_dir_all(&paths.root).unwrap();
        fs::write(paths.settings_file(), r#"{ "anti_afk_every_mins": 90 }"#).unwrap();
        assert_eq!(load_settings(&paths).0.anti_afk_every_mins, 30);
        fs::write(paths.settings_file(), r#"{ "anti_afk_every_mins": 0 }"#).unwrap();
        assert_eq!(load_settings(&paths).0.anti_afk_every_mins, 1);
        fs::write(paths.settings_file(), r#"{ "anti_afk_every_secs": 30 }"#).unwrap();
        assert_eq!(load_settings(&paths).0.anti_afk_every_mins, 1, "under a minute rounds up to the minimum");
    }

    #[test]
    fn settings_from_before_the_stats_load_with_zero_lifetime_totals() {
        let paths = Paths::new(test_dir("settings-lifetime"));
        fs::create_dir_all(&paths.root).unwrap();
        fs::write(paths.settings_file(), r#"{ "table_wait_ms": 4000, "anti_afk": true }"#).unwrap();
        let (loaded, warning) = load_settings(&paths);
        assert!(warning.is_none(), "an old file is not damaged: {warning:?}");
        assert_eq!(loaded.table_wait_ms, 4000);
        assert_eq!(loaded.lifetime, Tally::default());

        // A save writes the totals, and a load gets them back.
        let mut settings = loaded;
        settings.lifetime.record("Epic", 6000);
        save_settings(&paths, &settings).unwrap();
        assert_eq!(load_settings(&paths).0.lifetime.money, 6000);
    }

    #[test]
    fn the_old_folder_is_copied_to_the_new_one_on_first_start() {
        let base = test_dir("migrate-copy");
        let old = base.join("ReMouseHarvest");
        let new = base.join("Greenhouse");
        fs::create_dir_all(old.join("configs")).unwrap();
        fs::create_dir_all(old.join("debug").join("2026-12-03_14-05-09_lost")).unwrap();
        fs::create_dir_all(old.join("logs")).unwrap();
        fs::write(old.join("settings.json"), r#"{"table_wait_ms": 6100}"#).unwrap();
        fs::write(old.join("configs").join("Main farm.json"), "{}").unwrap();
        fs::write(old.join("debug").join("2026-12-03_14-05-09_lost").join("info.txt"), "why").unwrap();
        fs::write(old.join("logs").join("remouse-harvest.log"), "log").unwrap();
        // Lock and focus files belong to the running copy and are not copied.
        fs::write(old.join("app.lock"), "").unwrap();
        fs::write(old.join("focus.req"), "focus").unwrap();

        let result = migrate_legacy(&old, &new).unwrap();
        // settings, one config, one capture file, one log: four files.
        assert_eq!(result, Migration::Copied(4));
        assert_eq!(fs::read_to_string(new.join("settings.json")).unwrap(), r#"{"table_wait_ms": 6100}"#);
        assert!(new.join("configs").join("Main farm.json").exists());
        assert_eq!(
            fs::read_to_string(new.join("debug").join("2026-12-03_14-05-09_lost").join("info.txt")).unwrap(),
            "why"
        );
        assert!(new.join("logs").join("remouse-harvest.log").exists());
        assert!(!new.join("app.lock").exists());
        assert!(!new.join("focus.req").exists());
        // The old folder stays, with a note saying where the data went.
        assert!(old.join("settings.json").exists());
        let note = fs::read_to_string(old.join(MOVED_NOTE)).unwrap();
        assert!(note.contains(&new.display().to_string()), "{note}");
    }

    #[test]
    fn an_existing_new_folder_is_never_overwritten_or_merged() {
        let base = test_dir("migrate-existing");
        let old = base.join("ReMouseHarvest");
        let new = base.join("Greenhouse");
        fs::create_dir_all(&old).unwrap();
        fs::create_dir_all(&new).unwrap();
        fs::write(old.join("settings.json"), "old").unwrap();
        fs::write(new.join("settings.json"), "new").unwrap();
        assert_eq!(migrate_legacy(&old, &new).unwrap(), Migration::NotNeeded);
        assert_eq!(fs::read_to_string(new.join("settings.json")).unwrap(), "new");
        assert!(!old.join(MOVED_NOTE).exists(), "nothing moved, so no note");
    }

    #[test]
    fn no_old_folder_means_nothing_to_migrate_and_no_new_folder_is_made() {
        let base = test_dir("migrate-none");
        let old = base.join("ReMouseHarvest");
        let new = base.join("Greenhouse");
        assert_eq!(migrate_legacy(&old, &new).unwrap(), Migration::NotNeeded);
        assert!(!new.exists());
    }

    #[test]
    fn the_new_folder_names_are_greenhouse_and_the_old_ones_are_kept_for_migration() {
        assert_eq!(DATA_FOLDER, "Greenhouse");
        assert_eq!(LINUX_FOLDER, "greenhouse");
        assert_eq!(LEGACY_FOLDER, "ReMouseHarvest");
        assert_eq!(LEGACY_LINUX_FOLDER, "remouse-harvest");
    }
}
