//! Small OS-specific helpers: open a folder, and the macOS desktop shortcut
//! made on first run (the DMG only offers drag-to-Applications).
use std::path::{Path, PathBuf};

pub fn open_folder(path: &Path) -> Result<(), String> {
    let cmd = if cfg!(windows) {
        "explorer"
    } else if cfg!(target_os = "macos") {
        "open"
    } else {
        "xdg-open"
    };
    std::process::Command::new(cmd).arg(path).spawn().map(|_| ()).map_err(|e| format!("Couldn't open {} ({e})", path.display()))
}

/// The `.app` bundle this executable runs from, if any.
#[cfg(target_os = "macos")]
fn bundle_path() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    exe.ancestors().find(|p| p.extension().map(|e| e == "app").unwrap_or(false)).map(Path::to_path_buf)
}

/// Creates ~/Desktop/Greenhouse Admin.app pointing at the installed bundle.
/// Only when the app runs from /Applications or ~/Applications (not from the disk image).
#[cfg(target_os = "macos")]
pub fn ensure_desktop_shortcut() -> Result<Option<PathBuf>, String> {
    let Some(bundle) = bundle_path() else { return Ok(None) };
    let home = dirs::home_dir().ok_or("no home folder")?;
    let installed = bundle.starts_with("/Applications") || bundle.starts_with(home.join("Applications"));
    if !installed {
        return Ok(None);
    }
    let link = home.join("Desktop").join("Greenhouse Admin.app");
    if link.exists() {
        return Ok(None);
    }
    std::os::unix::fs::symlink(&bundle, &link).map_err(|e| format!("Couldn't create the desktop shortcut ({e})"))?;
    Ok(Some(link))
}

#[cfg(not(target_os = "macos"))]
pub fn ensure_desktop_shortcut() -> Result<Option<PathBuf>, String> {
    Ok(None)
}
