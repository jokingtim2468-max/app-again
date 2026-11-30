use crate::util::log;
use std::io::{Read, Write};
use std::path::PathBuf;
use std::sync::{Arc, Mutex};

pub const REPO: &str = "jokingtim2468-max/app-again";
pub const VERSION: &str = env!("CARGO_PKG_VERSION");
pub const BRANCH: &str = env!("BUILD_BRANCH");

#[derive(Clone, Debug, PartialEq)]
pub enum UpdateState {
    Idle,
    Checking,
    UpToDate,
    Available(String),
    Downloading(f32),
    Failed(String),
}

/// main -> vX.Y.Z, any other branch -> vX.Y.Z-<branch with / replaced by ->
pub fn release_tag(version: &str, branch: &str) -> String {
    if branch == "main" {
        format!("v{version}")
    } else {
        format!("v{version}-{}", branch.replace('/', "-"))
    }
}

pub fn is_newer(remote: &str, local: &str) -> bool {
    let parse = |s: &str| -> Vec<u64> { s.trim().trim_start_matches('v').split('.').map(|p| p.parse().unwrap_or(0)).collect() };
    parse(remote) > parse(local)
}

pub fn asset_name() -> &'static str {
    if cfg!(windows) {
        "RouletteTracker-Setup.exe"
    } else if cfg!(target_os = "macos") {
        "RouletteTracker.dmg"
    } else {
        "RouletteTracker-linux.tar.gz"
    }
}

pub fn check(state: Arc<Mutex<UpdateState>>, ctx: eframe::egui::Context) {
    *state.lock().unwrap() = UpdateState::Checking;
    std::thread::spawn(move || {
        let url = format!("https://raw.githubusercontent.com/{REPO}/{BRANCH}/version.json");
        log(&format!("Update check: {url}"));
        let res = (|| -> Result<String, String> {
            let body = ureq::get(&url).call().map_err(|e| e.to_string())?.body_mut().read_to_string().map_err(|e| e.to_string())?;
            let v: serde_json::Value = serde_json::from_str(&body).map_err(|e| e.to_string())?;
            v["version"].as_str().map(str::to_string).ok_or_else(|| "version.json has no version field".into())
        })();
        let new = match res {
            Ok(remote) if is_newer(&remote, VERSION) => {
                log(&format!("Update available: {remote}"));
                UpdateState::Available(remote)
            }
            Ok(_) => {
                log("App is up to date");
                UpdateState::UpToDate
            }
            Err(e) => {
                log(&format!("ERROR update check failed: {e}"));
                if e.contains("404") {
                    UpdateState::Failed(format!("No update has been published for branch {BRANCH} yet."))
                } else {
                    UpdateState::Failed(format!("Could not check for updates ({e}). Check your internet connection and try again."))
                }
            }
        };
        *state.lock().unwrap() = new;
        ctx.request_repaint();
    });
}

pub fn download_and_install(state: Arc<Mutex<UpdateState>>, version: String, ctx: eframe::egui::Context) {
    *state.lock().unwrap() = UpdateState::Downloading(0.0);
    std::thread::spawn(move || {
        let tag = release_tag(&version, BRANCH);
        let url = format!("https://github.com/{REPO}/releases/download/{tag}/{}", asset_name());
        log(&format!("Downloading update {url}"));
        let res = (|| -> Result<PathBuf, String> {
            let mut resp = ureq::get(&url).call().map_err(|e| e.to_string())?;
            let total: f32 = resp.headers().get("content-length").and_then(|v| v.to_str().ok()?.parse().ok()).unwrap_or(0.0);
            let path = std::env::temp_dir().join(asset_name());
            let mut f = std::fs::File::create(&path).map_err(|e| e.to_string())?;
            let mut r = resp.body_mut().with_config().limit(500 * 1024 * 1024).reader();
            let (mut buf, mut done) = (vec![0u8; 64 * 1024], 0f32);
            loop {
                let n = r.read(&mut buf).map_err(|e| e.to_string())?;
                if n == 0 {
                    break;
                }
                f.write_all(&buf[..n]).map_err(|e| e.to_string())?;
                done += n as f32;
                if total > 0.0 {
                    *state.lock().unwrap() = UpdateState::Downloading(done / total);
                    ctx.request_repaint();
                }
            }
            Ok(path)
        })();
        match res.and_then(|p| launch_installer(&p)) {
            Ok(()) => {
                log("Installer started, exiting for update");
                std::process::exit(0);
            }
            Err(e) => {
                log(&format!("ERROR update failed: {e}"));
                *state.lock().unwrap() = UpdateState::Failed(format!("Update failed ({e}). You can download it manually from the GitHub releases page."));
                ctx.request_repaint();
            }
        }
    });
}

fn launch_installer(path: &std::path::Path) -> Result<(), String> {
    use std::process::Command;
    let r = if cfg!(windows) {
        Command::new(path).args(["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]).spawn()
    } else if cfg!(target_os = "macos") {
        Command::new("open").arg(path).spawn()
    } else {
        let dir = std::env::temp_dir().join("roulette-tracker-update");
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
        let ok = Command::new("tar").arg("-xzf").arg(path).arg("-C").arg(&dir).status().map_err(|e| e.to_string())?;
        if !ok.success() {
            return Err("could not unpack the update".into());
        }
        Command::new("bash").arg(dir.join("RouletteTracker/install.sh")).spawn()
    };
    r.map(|_| ()).map_err(|e| e.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tags_follow_branch_rule() {
        assert_eq!(release_tag("1.2.3", "main"), "v1.2.3");
        assert_eq!(release_tag("1.2.3", "vibe-coded/x-y"), "v1.2.3-vibe-coded-x-y");
    }

    #[test]
    fn version_compare() {
        assert!(is_newer("1.0.10", "1.0.9"));
        assert!(!is_newer("1.0.0", "1.0.0"));
        assert!(!is_newer("0.9.9", "1.0.0"));
    }
}
