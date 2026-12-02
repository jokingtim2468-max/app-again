//! Auto-updater: reads version.json from the build branch, downloads the release asset.
use std::sync::{Arc, Mutex};

pub const VERSION: &str = env!("CARGO_PKG_VERSION");
pub const BRANCH: &str = env!("GAITFORGE_BRANCH");
pub const REPO: &str = "jokingtim2468-max/app-again";

/// Release tag rule — MUST match .github/workflows/build.yml.
/// main -> vX.Y.Z, other branches -> vX.Y.Z-<branch with / replaced by ->.
pub fn release_tag(version: &str, branch: &str) -> String {
    if branch == "main" { format!("v{version}") } else { format!("v{version}-{}", branch.replace('/', "-")) }
}

pub fn asset_name() -> &'static str {
    if cfg!(target_os = "windows") {
        "GaitForge-Setup-windows.exe"
    } else if cfg!(target_os = "macos") {
        "GaitForge-macos.dmg"
    } else {
        "GaitForge-linux.tar.gz"
    }
}

/// Parse "1.2.3" into a comparable tuple; junk parses as zeros.
pub fn parse_version(s: &str) -> (u32, u32, u32) {
    let mut it = s.trim().trim_start_matches('v').split(['.', '-']).map(|p| p.parse::<u32>().unwrap_or(0));
    (it.next().unwrap_or(0), it.next().unwrap_or(0), it.next().unwrap_or(0))
}

pub fn is_newer(remote: &str, local: &str) -> bool {
    parse_version(remote) > parse_version(local)
}

#[derive(Clone, Debug, Default, PartialEq)]
pub enum UpdateState {
    #[default]
    Idle,
    Checking,
    UpToDate,
    Available(String),
    Downloading(f32),
    Failed(String),
}

pub type Shared = Arc<Mutex<UpdateState>>;

fn agent() -> ureq::Agent {
    ureq::Agent::config_builder().timeout_global(Some(std::time::Duration::from_secs(30))).build().into()
}

pub fn check(state: Shared) {
    *state.lock().unwrap() = UpdateState::Checking;
    std::thread::spawn(move || {
        let url = format!("https://raw.githubusercontent.com/{REPO}/{BRANCH}/version.json");
        crate::logging::info(&format!("Checking for updates at {url}"));
        let r = agent().get(&url).call().map_err(|e| e.to_string()).and_then(|mut r| r.body_mut().read_to_string().map_err(|e| e.to_string()));
        let new = match r {
            Ok(body) => match serde_json::from_str::<serde_json::Value>(&body) {
                Ok(v) => {
                    let remote = v["version"].as_str().unwrap_or("0.0.0").to_string();
                    if is_newer(&remote, VERSION) { UpdateState::Available(remote) } else { UpdateState::UpToDate }
                }
                Err(e) => UpdateState::Failed(format!("The update file was not readable ({e}). Try again later.")),
            },
            Err(e) if e.contains("404") => UpdateState::Failed(format!("No update information was found for branch '{BRANCH}'. The branch may not be pushed yet, or the repository is private.")),
            Err(e) => UpdateState::Failed(format!("Could not reach GitHub ({e}). Check your internet connection.")),
        };
        crate::logging::info(&format!("Update check result: {new:?}"));
        *state.lock().unwrap() = new;
    });
}

/// Download the installer for `remote` and launch it; returns via state. On success the app exits.
pub fn download_and_install(state: Shared, remote: String) {
    *state.lock().unwrap() = UpdateState::Downloading(0.0);
    std::thread::spawn(move || {
        let res = (|| -> Result<(), String> {
            let tag = release_tag(&remote, BRANCH);
            let url = format!("https://github.com/{REPO}/releases/download/{tag}/{}", asset_name());
            crate::logging::info(&format!("Downloading update from {url}"));
            let mut resp = agent().get(&url).call().map_err(|e| format!("Download failed ({e})."))?;
            let total: f32 = resp.headers().get("content-length").and_then(|v| v.to_str().ok()?.parse().ok()).unwrap_or(0.0);
            let mut reader = resp.body_mut().as_reader();
            let dir = std::env::temp_dir().join("gaitforge-update");
            std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
            let path = dir.join(asset_name());
            let mut f = std::fs::File::create(&path).map_err(|e| e.to_string())?;
            let mut buf = vec![0u8; 64 * 1024];
            let mut got = 0f32;
            loop {
                use std::io::{Read, Write};
                let n = reader.read(&mut buf).map_err(|e| e.to_string())?;
                if n == 0 {
                    break;
                }
                f.write_all(&buf[..n]).map_err(|e| e.to_string())?;
                got += n as f32;
                if total > 0.0 {
                    *state.lock().unwrap() = UpdateState::Downloading(got / total);
                }
            }
            drop(f);
            crate::logging::info(&format!("Update downloaded to {}", path.display()));
            launch_installer(&path)?;
            crate::logging::info("Installer launched, exiting for update");
            std::process::exit(0);
        })();
        if let Err(e) = res {
            crate::logging::error(&format!("Update failed: {e}"));
            *state.lock().unwrap() = UpdateState::Failed(format!("{e} You can download it manually from the GitHub releases page."));
        }
    });
}

fn launch_installer(path: &std::path::Path) -> Result<(), String> {
    #[cfg(target_os = "windows")]
    let r = std::process::Command::new(path).args(["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]).spawn();
    #[cfg(target_os = "macos")]
    let r = std::process::Command::new("open").arg(path).spawn();
    #[cfg(not(any(target_os = "windows", target_os = "macos")))]
    let r = {
        let dir = path.parent().unwrap().join("x");
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
        let st = std::process::Command::new("tar").arg("xzf").arg(path).arg("-C").arg(&dir).status().map_err(|e| e.to_string())?;
        if !st.success() {
            return Err("Could not unpack the update.".into());
        }
        std::process::Command::new("sh").arg(dir.join("GaitForge/install.sh")).spawn()
    };
    r.map(|_| ()).map_err(|e| format!("Could not start the installer ({e})."))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn tag_rule() {
        assert_eq!(release_tag("1.2.3", "main"), "v1.2.3");
        assert_eq!(release_tag("1.2.3", "vibe-coded/x-y"), "v1.2.3-vibe-coded-x-y");
    }
    #[test]
    fn versions() {
        assert!(is_newer("0.2.0", "0.1.9"));
        assert!(is_newer("1.0.0", "0.9.9"));
        assert!(!is_newer("0.1.0", "0.1.0"));
        assert!(!is_newer("garbage", "0.1.0"));
        assert_eq!(parse_version("v1.2.3-beta"), (1, 2, 3));
    }
}
