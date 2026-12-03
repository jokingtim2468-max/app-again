//! Start-with-OS entries and opening folders in the file manager.
//!
//! The entry is named Greenhouse. An entry left by ReMouse Harvest (0.6.0 and
//! earlier) is removed whenever this module sets or clears the entry, so a
//! user never gets two startup entries.
use std::path::Path;
use std::process::Command;

#[cfg(windows)]
const APP_ENTRY: &str = "Greenhouse";
#[cfg(windows)]
const LEGACY_APP_ENTRY: &str = "ReMouseHarvest";
#[cfg(target_os = "linux")]
const DESKTOP_FILE: &str = "greenhouse.desktop";
#[cfg(target_os = "linux")]
const LEGACY_DESKTOP_FILE: &str = "remouse-harvest.desktop";
#[cfg(target_os = "macos")]
const PLIST_FILE: &str = "com.greenhouse.app.plist";
#[cfg(target_os = "macos")]
const LEGACY_PLIST_FILE: &str = "com.remouseharvest.app.plist";

/// Adds or removes the start-with-OS entry for the running executable.
pub fn set_enabled(enabled: bool) -> Result<(), String> {
    let exe = std::env::current_exe().map_err(|e| format!("Couldn't find the app file ({e})"))?;
    platform::set(enabled, &exe)
}

/// Opens a folder in the system file manager.
pub fn open_folder(path: &Path) -> Result<(), String> {
    std::fs::create_dir_all(path).map_err(|e| format!("Couldn't create {} ({e})", path.display()))?;
    let (program, args): (&str, Vec<&str>) = if cfg!(windows) {
        ("explorer", vec![])
    } else if cfg!(target_os = "macos") {
        ("open", vec![])
    } else {
        ("xdg-open", vec![])
    };
    Command::new(program)
        .args(args)
        .arg(path)
        .spawn()
        .map(|_| ())
        .map_err(|e| format!("Couldn't open {} ({e})", path.display()))
}

#[cfg(windows)]
mod platform {
    use super::*;

    const RUN_KEY: &str = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run";

    pub fn set(enabled: bool, exe: &Path) -> Result<(), String> {
        let status = if enabled {
            Command::new("reg")
                .args(["add", RUN_KEY, "/v", APP_ENTRY, "/t", "REG_SZ", "/d"])
                .arg(exe)
                .arg("/f")
                .status()
        } else {
            Command::new("reg").args(["delete", RUN_KEY, "/v", APP_ENTRY, "/f"]).status()
        };
        // The 0.6.0 entry is replaced, not kept beside the new one. It may not exist.
        let _ = Command::new("reg").args(["delete", RUN_KEY, "/v", LEGACY_APP_ENTRY, "/f"]).status();
        match status {
            Ok(s) if s.success() => Ok(()),
            // Removing an entry that is not there is not an error.
            Ok(_) if !enabled => Ok(()),
            Ok(s) => Err(format!("Windows refused to change the startup entry (exit {s})")),
            Err(e) => Err(format!("Couldn't run reg.exe to change the startup entry ({e})")),
        }
    }
}

#[cfg(target_os = "linux")]
mod platform {
    use super::*;

    fn dir() -> Result<std::path::PathBuf, String> {
        let base = dirs::config_dir().ok_or("Couldn't find your config folder")?;
        Ok(base.join("autostart"))
    }

    fn remove_if_present(path: &Path) -> Result<(), String> {
        match std::fs::remove_file(path) {
            Ok(()) => Ok(()),
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),
            Err(e) => Err(format!("Couldn't remove {} ({e})", path.display())),
        }
    }

    pub fn set(enabled: bool, exe: &Path) -> Result<(), String> {
        let dir = dir()?;
        let path = dir.join(DESKTOP_FILE);
        // The 0.6.0 entry is replaced, not kept beside the new one.
        remove_if_present(&dir.join(LEGACY_DESKTOP_FILE))?;
        if enabled {
            let text = format!(
                "[Desktop Entry]\nType=Application\nName=Greenhouse\nExec=\"{}\"\nX-GNOME-Autostart-enabled=true\n",
                exe.display()
            );
            crate::config::write_atomic(&path, text.as_bytes())
        } else {
            remove_if_present(&path)
        }
    }
}

#[cfg(target_os = "macos")]
mod platform {
    use super::*;

    fn dir() -> Result<std::path::PathBuf, String> {
        let home = dirs::home_dir().ok_or("Couldn't find your home folder")?;
        Ok(home.join("Library").join("LaunchAgents"))
    }

    fn remove_if_present(path: &Path) -> Result<(), String> {
        match std::fs::remove_file(path) {
            Ok(()) => Ok(()),
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),
            Err(e) => Err(format!("Couldn't remove {} ({e})", path.display())),
        }
    }

    fn xml_escape(s: &str) -> String {
        s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;")
    }

    pub fn set(enabled: bool, exe: &Path) -> Result<(), String> {
        let dir = dir()?;
        let path = dir.join(PLIST_FILE);
        // The 0.6.0 agent is replaced, not kept beside the new one.
        remove_if_present(&dir.join(LEGACY_PLIST_FILE))?;
        if enabled {
            let text = format!(
                "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n<plist version=\"1.0\">\n<dict>\n  <key>Label</key>\n  <string>com.greenhouse.app</string>\n  <key>ProgramArguments</key>\n  <array>\n    <string>{}</string>\n  </array>\n  <key>RunAtLoad</key>\n  <true/>\n</dict>\n</plist>\n",
                xml_escape(&exe.display().to_string())
            );
            crate::config::write_atomic(&path, text.as_bytes())
        } else {
            remove_if_present(&path)
        }
    }
}
