//! Config tab: named snapshots of all settings, saved only when you press Save (no autosave),
//! plus one pinned "auto-load" config that is applied every time Strecher starts.
//! Files live in <data dir>/configs/<name>.json, so they can be backed up or shared.
use std::path::PathBuf;

use crate::config::Config;

pub fn dir() -> PathBuf {
    let d = crate::paths::data_dir().join("configs");
    let _ = std::fs::create_dir_all(&d);
    d
}

/// A file-safe version of a config name.
pub fn file_name(name: &str) -> String {
    let s: String = name.trim().chars().map(|c| if c.is_alphanumeric() || " -_().".contains(c) { c } else { '_' }).collect();
    let s = s.trim().trim_matches('.').to_string();
    if s.is_empty() { "config".into() } else { s }
}

pub fn list() -> Vec<String> {
    let mut v: Vec<String> = std::fs::read_dir(dir())
        .map(|rd| {
            rd.flatten()
                .filter_map(|e| {
                    let p = e.path();
                    if p.extension().and_then(|x| x.to_str()) == Some("json") { p.file_stem().map(|s| s.to_string_lossy().into_owned()) } else { None }
                })
                .collect()
        })
        .unwrap_or_default();
    v.sort_by_key(|n| n.to_lowercase());
    v
}

pub fn exists(name: &str) -> bool {
    dir().join(format!("{}.json", file_name(name))).exists()
}

pub fn save(name: &str, cfg: &Config) -> Result<String, String> {
    let n = file_name(name);
    let mut c = cfg.clone();
    c.sync_active();
    let s = serde_json::to_string_pretty(&c).map_err(|e| e.to_string())?;
    std::fs::write(dir().join(format!("{n}.json")), s).map_err(|e| e.to_string())?;
    crate::linfo!("Saved config \"{n}\"");
    Ok(n)
}

pub fn load(name: &str) -> Result<Config, String> {
    let text = std::fs::read_to_string(dir().join(format!("{}.json", file_name(name)))).map_err(|e| e.to_string())?;
    let mut c: Config = serde_json::from_str(&text).map_err(|e| format!("not a valid Strecher config ({e})"))?;
    c.ensure_profiles();
    Ok(c)
}

pub fn delete(name: &str) {
    let _ = std::fs::remove_file(dir().join(format!("{}.json", file_name(name))));
    if autoload().as_deref() == Some(name) {
        set_autoload(None);
    }
    crate::linfo!("Deleted config \"{name}\"");
}

pub fn autoload() -> Option<String> {
    let n = std::fs::read_to_string(dir().join("autoload.txt")).ok()?.trim().to_string();
    (!n.is_empty() && exists(&n)).then_some(n)
}

pub fn set_autoload(name: Option<&str>) {
    let f = dir().join("autoload.txt");
    match name {
        Some(n) => {
            let _ = std::fs::write(f, file_name(n));
            crate::linfo!("Config \"{n}\" will auto-load at start");
        }
        None => {
            let _ = std::fs::remove_file(f);
            crate::linfo!("Auto-load turned off");
        }
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn names_are_file_safe() {
        assert_eq!(super::file_name("ROB RUN / ranked:1"), "ROB RUN _ ranked_1");
        assert_eq!(super::file_name("  ..  "), "config");
        assert_eq!(super::file_name("Apex (stretched)"), "Apex (stretched)");
    }
}
