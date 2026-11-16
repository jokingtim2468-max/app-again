//! "Start with Windows" (and the macOS / Linux equivalents). Strecher is started with
//! `--minimized` so it goes straight to the tray.
#[cfg(not(windows))]
use std::path::PathBuf;
#[cfg(windows)]
use std::process::Command;

fn exe() -> Option<String> {
    std::env::current_exe().ok().map(|p| p.to_string_lossy().into_owned())
}

#[cfg(windows)]
const RUN_KEY: &str = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run";

#[cfg(windows)]
fn reg(args: &[&str]) -> bool {
    use std::os::windows::process::CommandExt;
    Command::new("reg").args(args).creation_flags(0x0800_0000).output().map(|o| o.status.success()).unwrap_or(false)
}

#[cfg(target_os = "linux")]
fn desktop_file() -> PathBuf {
    dirs::config_dir().unwrap_or_default().join("autostart/strecher.desktop")
}

#[cfg(target_os = "macos")]
fn plist() -> PathBuf {
    dirs::home_dir().unwrap_or_default().join("Library/LaunchAgents/com.jokingtim.strecher.plist")
}

pub fn is_enabled() -> bool {
    #[cfg(windows)]
    return reg(&["query", RUN_KEY, "/v", "Strecher"]);
    #[cfg(target_os = "linux")]
    return desktop_file().exists();
    #[cfg(target_os = "macos")]
    return plist().exists();
}

pub fn set(on: bool) -> Result<(), String> {
    let exe = exe().ok_or("can't find Strecher's own path")?;
    #[cfg(windows)]
    {
        let ok = if on {
            reg(&["add", RUN_KEY, "/v", "Strecher", "/t", "REG_SZ", "/d", &format!("\"{exe}\" --minimized"), "/f"])
        } else {
            reg(&["delete", RUN_KEY, "/v", "Strecher", "/f"])
        };
        if !ok {
            return Err("Windows refused the startup setting".into());
        }
    }
    #[cfg(target_os = "linux")]
    {
        let f = desktop_file();
        if on {
            std::fs::create_dir_all(f.parent().unwrap()).map_err(|e| e.to_string())?;
            std::fs::write(&f, format!("[Desktop Entry]\nType=Application\nName=Strecher\nExec=\"{exe}\" --minimized\nX-GNOME-Autostart-enabled=true\n"))
                .map_err(|e| e.to_string())?;
        } else {
            let _ = std::fs::remove_file(&f);
        }
    }
    #[cfg(target_os = "macos")]
    {
        let f = plist();
        if on {
            std::fs::create_dir_all(f.parent().unwrap()).map_err(|e| e.to_string())?;
            std::fs::write(&f, format!(
                "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n<plist version=\"1.0\"><dict><key>Label</key><string>com.jokingtim.strecher</string><key>ProgramArguments</key><array><string>{exe}</string><string>--minimized</string></array><key>RunAtLoad</key><true/></dict></plist>\n"
            )).map_err(|e| e.to_string())?;
        } else {
            let _ = std::fs::remove_file(&f);
        }
    }
    crate::linfo!("Start with the computer: {}", if on { "on" } else { "off" });
    Ok(())
}
