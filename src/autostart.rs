//! Start-with-OS entries and opening folders in the file manager.
use std::path::Path;
use std::process::Command;

#[cfg(windows)]
const APP_ENTRY: &str = "ReMouseHarvest";
#[cfg(target_os = "linux")]
const DESKTOP_FILE: &str = "remouse-harvest.desktop";
#[cfg(target_os = "macos")]
const PLIST_FILE: &str = "com.remouseharvest.app.plist";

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

    fn file() -> Result<std::path::PathBuf, String> {
        let base = dirs::config_dir().ok_or("Couldn't find your config folder")?;
        Ok(base.join("autostart").join(DESKTOP_FILE))
    }

    pub fn set(enabled: bool, exe: &Path) -> Result<(), String> {
        let path = file()?;
        if enabled {
            let text = format!(
                "[Desktop Entry]\nType=Application\nName=ReMouse Harvest\nExec=\"{}\"\nX-GNOME-Autostart-enabled=true\n",
                exe.display()
            );
            crate::config::write_atomic(&path, text.as_bytes())
        } else {
            match std::fs::remove_file(&path) {
                Ok(()) => Ok(()),
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),
                Err(e) => Err(format!("Couldn't remove {} ({e})", path.display())),
            }
        }
    }
}

#[cfg(target_os = "macos")]
mod platform {
    use super::*;

    fn file() -> Result<std::path::PathBuf, String> {
        let home = dirs::home_dir().ok_or("Couldn't find your home folder")?;
        Ok(home.join("Library").join("LaunchAgents").join(PLIST_FILE))
    }

    fn xml_escape(s: &str) -> String {
        s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;")
    }

    pub fn set(enabled: bool, exe: &Path) -> Result<(), String> {
        let path = file()?;
        if enabled {
            let text = format!(
                "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n<plist version=\"1.0\">\n<dict>\n  <key>Label</key>\n  <string>com.remouseharvest.app</string>\n  <key>ProgramArguments</key>\n  <array>\n    <string>{}</string>\n  </array>\n  <key>RunAtLoad</key>\n  <true/>\n</dict>\n</plist>\n",
                xml_escape(&exe.display().to_string())
            );
            crate::config::write_atomic(&path, text.as_bytes())
        } else {
            match std::fs::remove_file(&path) {
                Ok(()) => Ok(()),
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),
                Err(e) => Err(format!("Couldn't remove {} ({e})", path.display())),
            }
        }
    }
}
