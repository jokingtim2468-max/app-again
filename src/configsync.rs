//! Online configs: the sync record kept beside the local configs folder, and the
//! rules that decide what to write, upload, keep or delete when the server and
//! this PC disagree. The network calls live in account.rs.
//!
//! The record is `<data folder>/online_configs.json`, outside `configs/`, so it
//! is never listed as a config. Each config has an entry:
//! - `base`: the server's `updated_at` this PC last synced with,
//! - `dirty`: a change here that the server has not got yet (sent at next sign-in),
//! - `pending_delete`: deleted here, and the delete still has to reach the server.
use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::config::{self, NamedConfig, Paths};

/// Longest config name the app keeps (the same limit as the Setup tab).
const MAX_NAME: usize = 60;

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Entry {
    pub base: Option<String>,
    pub dirty: bool,
    pub pending_delete: bool,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct SyncState {
    pub configs: BTreeMap<String, Entry>,
}

impl SyncState {
    pub fn file(paths: &Paths) -> std::path::PathBuf {
        paths.root.join("online_configs.json")
    }

    /// Missing or damaged: starts empty, and a damaged file is logged and kept.
    pub fn load(paths: &Paths) -> SyncState {
        match std::fs::read_to_string(Self::file(paths)) {
            Ok(text) => serde_json::from_str(&text).unwrap_or_else(|e| {
                log::warn!("Online config record could not be read ({e}); starting it again");
                SyncState::default()
            }),
            Err(_) => SyncState::default(),
        }
    }

    pub fn save(&self, paths: &Paths) -> Result<(), String> {
        let text = serde_json::to_string_pretty(self).map_err(|e| e.to_string())?;
        config::write_atomic(&Self::file(paths), text.as_bytes())
    }

    pub fn entry(&mut self, name: &str) -> &mut Entry {
        self.configs.entry(name.to_string()).or_default()
    }
}

/// The name for a config that was changed on two PCs at once: "<name> (this PC)",
/// then "<name> (this PC 2)" and so on if that is taken too. The name is cut so
/// the whole thing still fits the 60-character limit.
pub fn conflict_name(name: &str, taken: impl Fn(&str) -> bool) -> String {
    let mut n = 1;
    loop {
        let suffix = if n == 1 { " (this PC)".to_string() } else { format!(" (this PC {n})") };
        let room = MAX_NAME.saturating_sub(suffix.chars().count());
        let stem: String = name.chars().take(room).collect();
        let candidate = format!("{}{}", stem.trim_end(), suffix);
        if !taken(&candidate) {
            return candidate;
        }
        n += 1;
    }
}

/// True for a name that is safe to use as a file name (the server's names are checked too).
pub fn usable_name(name: &str) -> bool {
    !name.is_empty()
        && name.chars().count() <= MAX_NAME
        && !name.contains(['/', '\\'])
        && !name.contains("..")
        && !name.chars().any(|c| c.is_control())
}

/// What the local copy of a config is compared with, before a sync decision.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Local {
    Missing,
    Same,
    Different,
}

/// What to do with one config the server has.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Decision {
    /// Write the server copy here.
    TakeServer,
    /// Keep this PC's copy and upload it (it changed here, the server did not).
    UploadLocal,
    /// Both changed: keep the server copy under its name, this PC's copy under a conflict name.
    Conflict,
}

/// The sync rule for one config that the server has.
pub fn decide(local: Local, entry: Option<&Entry>, server_updated_at: &str) -> Decision {
    match local {
        Local::Missing | Local::Same => Decision::TakeServer,
        Local::Different => match entry {
            Some(e) if e.dirty && e.base.as_deref() == Some(server_updated_at) => Decision::UploadLocal,
            Some(e) if !e.dirty => Decision::TakeServer,
            _ => Decision::Conflict,
        },
    }
}

/// How the local copy of `name` compares with `server`.
pub fn local_state(paths: &Paths, name: &str, server: &NamedConfig) -> Local {
    if !paths.config_file(name).exists() {
        return Local::Missing;
    }
    match config::load_config(paths, name) {
        Ok(local) if &local == server => Local::Same,
        _ => Local::Different,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config::test_dir;

    fn entry(base: Option<&str>, dirty: bool) -> Entry {
        Entry { base: base.map(str::to_string), dirty, pending_delete: false }
    }

    #[test]
    fn conflict_names_say_this_pc_and_never_collide() {
        assert_eq!(conflict_name("Main farm", |_| false), "Main farm (this PC)");
        let taken = |n: &str| n == "Main farm (this PC)";
        assert_eq!(conflict_name("Main farm", taken), "Main farm (this PC 2)");
        let all_taken = |n: &str| n == "Main farm (this PC)" || n == "Main farm (this PC 2)";
        assert_eq!(conflict_name("Main farm", all_taken), "Main farm (this PC 3)");
    }

    #[test]
    fn a_long_name_is_cut_so_the_conflict_name_still_fits() {
        let long = "x".repeat(60);
        let n = conflict_name(&long, |_| false);
        assert!(n.chars().count() <= MAX_NAME, "{n}");
        assert!(n.ends_with(" (this PC)"));
    }

    #[test]
    fn server_names_must_be_safe_file_names() {
        assert!(usable_name("Main farm"));
        assert!(!usable_name(""));
        assert!(!usable_name("../evil"));
        assert!(!usable_name("a/b"));
        assert!(!usable_name("a\\b"));
        assert!(!usable_name("tab\there"));
        assert!(!usable_name(&"y".repeat(61)));
    }

    #[test]
    fn a_missing_local_copy_or_the_same_copy_takes_the_server_one() {
        assert_eq!(decide(Local::Missing, None, "t1"), Decision::TakeServer);
        assert_eq!(decide(Local::Same, Some(&entry(Some("t0"), true)), "t1"), Decision::TakeServer);
    }

    #[test]
    fn an_unchanged_local_copy_is_replaced_by_the_newer_server_copy() {
        assert_eq!(decide(Local::Different, Some(&entry(Some("t0"), false)), "t1"), Decision::TakeServer);
    }

    #[test]
    fn a_local_change_the_server_has_not_moved_past_is_uploaded() {
        assert_eq!(decide(Local::Different, Some(&entry(Some("t1"), true)), "t1"), Decision::UploadLocal);
    }

    #[test]
    fn changes_on_both_sides_are_a_conflict() {
        assert_eq!(decide(Local::Different, Some(&entry(Some("t0"), true)), "t1"), Decision::Conflict);
        assert_eq!(decide(Local::Different, Some(&entry(None, true)), "t1"), Decision::Conflict, "made offline, same name");
        assert_eq!(decide(Local::Different, None, "t1"), Decision::Conflict, "a file this app never synced");
    }

    #[test]
    fn the_sync_record_round_trips_and_stays_out_of_the_configs_folder() {
        let paths = Paths::new(test_dir("sync-record"));
        let mut s = SyncState::default();
        s.entry("Main farm").base = Some("2026-12-03T10:00:00Z".into());
        s.entry("Main farm").dirty = true;
        s.entry("Old one").pending_delete = true;
        s.save(&paths).unwrap();
        assert_eq!(SyncState::load(&paths), s);
        assert!(!SyncState::file(&paths).starts_with(paths.configs_dir()));
        assert!(config::list_configs(&paths).is_empty(), "the record is not a config");
    }

    #[test]
    fn a_damaged_record_starts_empty_instead_of_failing() {
        let paths = Paths::new(test_dir("sync-bad"));
        std::fs::create_dir_all(&paths.root).unwrap();
        std::fs::write(SyncState::file(&paths), "{ nope").unwrap();
        assert_eq!(SyncState::load(&paths), SyncState::default());
    }
}
