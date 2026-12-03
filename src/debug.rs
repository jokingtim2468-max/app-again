//! Debug captures. When a run stops on an error or a safety check, the picture
//! and the numbers behind the stop are saved in
//! `<data dir>/debug/<YYYY-MM-DD_HH-MM-SS>_<reason>/`, so the cause can be
//! looked at later. Only the newest `KEEP` capture folders are kept.
use std::fmt::Write as _;
use std::fs;
use std::io;
use std::path::{Path, PathBuf};

use chrono::NaiveDateTime;
use image::{GrayImage, RgbImage};

use crate::player::Capture;
use crate::route::Gray;

/// How many capture folders are kept. The oldest are deleted first.
pub const KEEP: usize = 20;

/// Length of the timestamp part, "YYYY-MM-DD_HH-MM-SS".
const STAMP_LEN: usize = 19;

/// The folder name for a capture: local time, then the reason slug.
pub fn folder_name(when: NaiveDateTime, reason: &str) -> String {
    format!("{}_{reason}", when.format("%Y-%m-%d_%H-%M-%S"))
}

/// True when `name` is a folder this module made: the timestamp, an
/// underscore, then a reason of lower-case letters, digits and dashes. Pruning
/// only touches these, so a folder the user made is never deleted.
pub fn is_capture_folder(name: &str) -> bool {
    let b = name.as_bytes();
    if b.len() <= STAMP_LEN + 1 || b[STAMP_LEN] != b'_' {
        return false;
    }
    let stamp_ok = b[..STAMP_LEN].iter().enumerate().all(|(i, c)| match i {
        4 | 7 | 13 | 16 => *c == b'-',
        10 => *c == b'_',
        _ => c.is_ascii_digit(),
    });
    stamp_ok && b[STAMP_LEN + 1..].iter().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || *c == b'-')
}

/// Deletes the oldest capture folders in `dir` so that at most `keep` remain.
/// Returns how many were deleted. A missing `dir` is not an error.
pub fn prune(dir: &Path, keep: usize) -> io::Result<usize> {
    let entries = match fs::read_dir(dir) {
        Ok(entries) => entries,
        Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(0),
        Err(e) => return Err(e),
    };
    let mut names: Vec<String> = entries
        .filter_map(|e| e.ok())
        .filter(|e| e.path().is_dir())
        .map(|e| e.file_name().to_string_lossy().into_owned())
        .filter(|n| is_capture_folder(n))
        .collect();
    // The names start with the time, so sorting puts the oldest first.
    names.sort();
    let extra = names.len().saturating_sub(keep);
    for name in &names[..extra] {
        fs::remove_dir_all(dir.join(name))?;
    }
    Ok(extra)
}

/// A folder path under `dir` that does not exist yet: `base`, or `base-2`,
/// `base-3`, and so on when a capture with the same second and reason exists.
fn unique_dir(dir: &Path, base: &str) -> PathBuf {
    let first = dir.join(base);
    if !first.exists() {
        return first;
    }
    (2..)
        .map(|n| dir.join(format!("{base}-{n}")))
        .find(|p| !p.exists())
        .unwrap_or(first)
}

/// The text of info.txt: why the run stopped, where, the scores, the settings
/// it ran with, and the app version and branch.
pub fn info_text(capture: &Capture, when: NaiveDateTime, settings: &str) -> String {
    let mut s = String::new();
    let _ = writeln!(s, "Saved: {}", when.format("%Y-%m-%d %H:%M:%S"));
    let _ = writeln!(s, "Reason: {}", capture.reason);
    let _ = writeln!(s, "Message: {}", capture.message);
    let _ = writeln!(s, "Point: {}", capture.point.as_deref().unwrap_or("none"));
    let _ = writeln!(s, "Version: {}", env!("CARGO_PKG_VERSION"));
    let _ = writeln!(s, "Branch: {}", crate::updater::current_branch());
    let _ = writeln!(s, "Scores:");
    if capture.scores.is_empty() {
        let _ = writeln!(s, "  none");
    }
    for line in &capture.scores {
        let _ = writeln!(s, "  {line}");
    }
    let _ = writeln!(s, "Settings:");
    let _ = writeln!(s, "{settings}");
    s
}

/// Writes one capture to a new folder under `debug_dir`, then prunes the old
/// ones. Returns the folder's path. `settings` is the settings as JSON text.
pub fn save(debug_dir: &Path, when: NaiveDateTime, capture: &Capture, settings: &str) -> io::Result<PathBuf> {
    fs::create_dir_all(debug_dir)?;
    let folder = unique_dir(debug_dir, &folder_name(when, capture.reason));
    fs::create_dir(&folder)?;
    if let Some(frame) = &capture.frame {
        save_rgb(frame, &folder.join("frame.png"))?;
    }
    if let Some(reference) = &capture.reference {
        save_gray(reference, &folder.join("reference.png"))?;
    }
    fs::write(folder.join("info.txt"), info_text(capture, when, settings))?;
    prune(debug_dir, KEEP)?;
    Ok(folder)
}

fn save_rgb(img: &RgbImage, path: &Path) -> io::Result<()> {
    img.save(path).map_err(io::Error::other)
}

fn save_gray(g: &Gray, path: &Path) -> io::Result<()> {
    match GrayImage::from_raw(g.w, g.h, g.px.clone()) {
        Some(img) => img.save(path).map_err(io::Error::other),
        None => Err(io::Error::other("the saved view has the wrong size")),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::NaiveDate;

    fn when(h: u32, m: u32, s: u32) -> NaiveDateTime {
        NaiveDate::from_ymd_opt(2026, 12, 3).unwrap().and_hms_opt(h, m, s).unwrap()
    }

    /// A fresh, empty scratch folder for one test.
    fn temp(name: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("remouse-debug-test-{}-{name}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    fn capture(reason: &'static str) -> Capture {
        Capture {
            reason,
            message: "Lost at T1".to_string(),
            point: Some("T1".to_string()),
            scores: vec!["View score 0.412".to_string()],
            frame: None,
            reference: None,
        }
    }

    #[test]
    fn folder_name_is_time_then_reason() {
        assert_eq!(folder_name(when(14, 5, 9), "lost"), "2026-12-03_14-05-09_lost");
        assert_eq!(folder_name(when(0, 0, 0), "no-bag-title"), "2026-12-03_00-00-00_no-bag-title");
    }

    #[test]
    fn only_folders_this_module_made_are_capture_folders() {
        assert!(is_capture_folder("2026-12-03_14-05-09_lost"));
        assert!(is_capture_folder("2026-12-03_14-05-09_window-missing-2"));
        assert!(!is_capture_folder("2026-12-03_14-05-09_"), "a reason is needed");
        assert!(!is_capture_folder("2026-12-03 14-05-09_lost"), "the stamp must match");
        assert!(!is_capture_folder("keep-me"));
        assert!(!is_capture_folder("2026-12-03_14-05-09_Lost"), "reasons are lower case");
    }

    #[test]
    fn prune_keeps_the_newest_and_leaves_other_folders_alone() {
        let dir = temp("prune");
        for s in 0..25 {
            fs::create_dir_all(dir.join(folder_name(when(10, 0, s), "lost"))).unwrap();
        }
        fs::create_dir_all(dir.join("keep-me")).unwrap();

        let deleted = prune(&dir, KEEP).unwrap();

        assert_eq!(deleted, 5);
        assert!(!dir.join(folder_name(when(10, 0, 0), "lost")).exists(), "oldest is deleted");
        assert!(dir.join(folder_name(when(10, 0, 5), "lost")).exists(), "the 20 newest stay");
        assert!(dir.join(folder_name(when(10, 0, 24), "lost")).exists());
        assert!(dir.join("keep-me").exists(), "a folder the module did not make stays");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn prune_on_a_missing_folder_is_not_an_error() {
        let dir = temp("prune-missing").join("nothing-here");
        assert_eq!(prune(&dir, KEEP).unwrap(), 0);
    }

    #[test]
    fn save_writes_info_and_no_pictures_when_there_are_none() {
        let dir = temp("save-plain");
        let folder = save(&dir, when(9, 30, 1), &capture("lost"), "{\"x\": 1}").unwrap();

        assert_eq!(folder.file_name().unwrap(), "2026-12-03_09-30-01_lost");
        assert!(!folder.join("frame.png").exists());
        assert!(!folder.join("reference.png").exists());
        let info = fs::read_to_string(folder.join("info.txt")).unwrap();
        assert!(info.contains("Reason: lost"));
        assert!(info.contains("Point: T1"));
        assert!(info.contains("View score 0.412"));
        assert!(info.contains("{\"x\": 1}"));
        assert!(info.contains(&format!("Version: {}", env!("CARGO_PKG_VERSION"))));
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn save_writes_frame_and_reference_pictures() {
        let dir = temp("save-pictures");
        let mut c = capture("safety");
        c.frame = Some(RgbImage::new(8, 6));
        c.reference = Some(Gray { w: 4, h: 2, px: vec![7; 8] });
        let folder = save(&dir, when(12, 0, 0), &c, "{}").unwrap();

        let frame = image::open(folder.join("frame.png")).unwrap();
        assert_eq!((frame.width(), frame.height()), (8, 6));
        let reference = image::open(folder.join("reference.png")).unwrap();
        assert_eq!((reference.width(), reference.height()), (4, 2));
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn two_captures_in_the_same_second_get_separate_folders() {
        let dir = temp("save-twice");
        let a = save(&dir, when(8, 0, 0), &capture("lost"), "{}").unwrap();
        let b = save(&dir, when(8, 0, 0), &capture("lost"), "{}").unwrap();

        assert_ne!(a, b);
        assert_eq!(b.file_name().unwrap(), "2026-12-03_08-00-00_lost-2");
        assert!(a.join("info.txt").exists() && b.join("info.txt").exists());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn saving_prunes_to_the_newest_twenty() {
        let dir = temp("save-prune");
        for s in 0..21 {
            save(&dir, when(7, 0, s), &capture("lost"), "{}").unwrap();
        }
        let left = fs::read_dir(&dir).unwrap().count();
        assert_eq!(left, KEEP);
        assert!(!dir.join(folder_name(when(7, 0, 0), "lost")).exists());
        let _ = fs::remove_dir_all(&dir);
    }
}
