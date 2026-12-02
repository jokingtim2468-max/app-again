//! Self-update support.
//!
//! `check()` reads `version.json` from the branch this binary was built from
//! and compares it with the running version. `download_and_install()` fetches
//! the matching release asset and hands it to the OS installer. The caller is
//! expected to exit the app once it returns `Ok(())`.

use std::io::{Read, Write};
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::Arc;
use std::time::Duration;

const REPO: &str = "jokingtim2468-max/app-again";
const VERSION_TIMEOUT: Duration = Duration::from_secs(10);

pub struct UpdateInfo {
    pub version: String,
    pub url: String,
}

/// Branch this binary was built from (set by build.rs via APP_BRANCH).
pub fn current_branch() -> &'static str {
    env!("APP_BRANCH")
}

/// Name of the GitHub release tag for a version built from a branch.
/// Must match the rule used in .github/workflows/build.yml.
pub fn release_tag(version: &str, branch: &str) -> String {
    if branch == "main" {
        format!("v{version}")
    } else {
        format!("v{version}-{}", branch.replace('/', "-"))
    }
}

/// Installer asset uploaded to the release for a given OS name
/// (as in `std::env::consts::OS`).
fn asset_name_for(os: &str) -> Option<&'static str> {
    match os {
        "windows" => Some("ReMouseHarvest-Setup.exe"),
        "macos" => Some("ReMouseHarvest.dmg"),
        "linux" => Some("remouse-harvest-linux.tar.gz"),
        _ => None,
    }
}

fn asset_name() -> Result<&'static str, String> {
    asset_name_for(std::env::consts::OS)
        .ok_or_else(|| format!("no installer published for {}", std::env::consts::OS))
}

/// True when `remote` is a strictly newer semver than `local`.
/// Anything that does not parse as semver is treated as "not newer".
fn is_newer(remote: &str, local: &str) -> bool {
    let parse = |s: &str| semver::Version::parse(s.trim().trim_start_matches('v')).ok();
    match (parse(remote), parse(local)) {
        (Some(r), Some(l)) => r > l,
        _ => false,
    }
}

/// Looks for a newer version on this branch. `Ok(None)` means up to date.
pub fn check() -> Result<Option<UpdateInfo>, String> {
    let branch = current_branch();
    let version_url =
        format!("https://raw.githubusercontent.com/{REPO}/{branch}/version.json");
    log::info!("update check: {version_url}");

    let body = ureq::get(&version_url)
        .timeout(VERSION_TIMEOUT)
        .call()
        .map_err(|e| format!("version check failed: {e}"))?
        .into_string()
        .map_err(|e| format!("version check read failed: {e}"))?;

    let json: serde_json::Value =
        serde_json::from_str(&body).map_err(|e| format!("bad version.json: {e}"))?;
    let remote = json
        .get("version")
        .and_then(|v| v.as_str())
        .ok_or("version.json has no \"version\" field")?;

    let local = env!("CARGO_PKG_VERSION");
    if !is_newer(remote, local) {
        log::info!("up to date (local {local}, remote {remote})");
        return Ok(None);
    }

    let tag = release_tag(remote, branch);
    let asset = asset_name()?;
    let url = format!("https://github.com/{REPO}/releases/download/{tag}/{asset}");
    log::info!("update available: {remote} at {url}");
    Ok(Some(UpdateInfo {
        version: remote.to_string(),
        url,
    }))
}

/// Downloads the installer for `info` and starts it. `progress` is updated
/// from 0 to 1000 while downloading. On `Ok(())` the installer or install
/// script is running and the caller should exit the app.
pub fn download_and_install(
    info: &UpdateInfo,
    progress: Arc<AtomicU32>,
) -> Result<(), String> {
    let asset = asset_name()?;
    let dir = std::env::temp_dir().join(format!("remouse-update-{}", std::process::id()));
    std::fs::create_dir_all(&dir).map_err(|e| format!("cannot create temp dir: {e}"))?;
    let file_path = dir.join(asset);

    log::info!("downloading {} to {}", info.url, file_path.display());
    progress.store(0, Ordering::Relaxed);
    download(&info.url, &file_path, &progress)?;
    progress.store(1000, Ordering::Relaxed);

    match std::env::consts::OS {
        "windows" => {
            log::info!("starting silent installer");
            std::process::Command::new(&file_path)
                .args(["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"])
                .spawn()
                .map_err(|e| format!("cannot start installer: {e}"))?;
        }
        "macos" => {
            log::info!("opening disk image");
            std::process::Command::new("open")
                .arg(&file_path)
                .spawn()
                .map_err(|e| format!("cannot open disk image: {e}"))?;
        }
        "linux" => {
            let extract_dir = dir.join("extract");
            std::fs::create_dir_all(&extract_dir)
                .map_err(|e| format!("cannot create extract dir: {e}"))?;
            let status = std::process::Command::new("tar")
                .arg("-xzf")
                .arg(&file_path)
                .arg("-C")
                .arg(&extract_dir)
                .status()
                .map_err(|e| format!("cannot run tar: {e}"))?;
            if !status.success() {
                return Err(format!("tar failed with {status}"));
            }
            let script = extract_dir.join("install.sh");
            if !script.is_file() {
                return Err("update archive has no install.sh".to_string());
            }
            log::info!("running {}", script.display());
            std::process::Command::new("sh")
                .arg(&script)
                .current_dir(&extract_dir)
                .spawn()
                .map_err(|e| format!("cannot start install.sh: {e}"))?;
        }
        other => return Err(format!("self-update not supported on {other}")),
    }
    Ok(())
}

fn download(url: &str, dest: &std::path::Path, progress: &AtomicU32) -> Result<(), String> {
    let agent = ureq::AgentBuilder::new()
        .timeout_connect(Duration::from_secs(15))
        .timeout_read(Duration::from_secs(30))
        .build();
    let resp = agent
        .get(url)
        .call()
        .map_err(|e| {
            log::error!("download failed: {e}");
            format!("download failed: {e}")
        })?;
    let total: Option<u64> = resp
        .header("Content-Length")
        .and_then(|s| s.trim().parse().ok());

    let mut reader = resp.into_reader();
    let mut file =
        std::fs::File::create(dest).map_err(|e| format!("cannot create download file: {e}"))?;
    let mut buf = vec![0u8; 64 * 1024];
    let mut done: u64 = 0;
    loop {
        let n = reader
            .read(&mut buf)
            .map_err(|e| format!("download interrupted: {e}"))?;
        if n == 0 {
            break;
        }
        file.write_all(&buf[..n])
            .map_err(|e| format!("cannot write download: {e}"))?;
        done += n as u64;
        if let Some(total) = total.filter(|t| *t > 0) {
            let permille = (done.saturating_mul(1000) / total).min(1000) as u32;
            progress.store(permille, Ordering::Relaxed);
        }
    }
    file.flush().map_err(|e| format!("cannot flush download: {e}"))?;
    if let Some(total) = total {
        if done != total {
            return Err(format!("download incomplete: {done} of {total} bytes"));
        }
    }
    log::info!("downloaded {done} bytes");
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn release_tag_main_has_no_suffix() {
        assert_eq!(release_tag("0.1.0", "main"), "v0.1.0");
    }

    #[test]
    fn release_tag_branch_replaces_slashes() {
        assert_eq!(
            release_tag("0.1.0", "vibe-coded/awesome-pasteur-jkw6z3"),
            "v0.1.0-vibe-coded-awesome-pasteur-jkw6z3"
        );
    }

    #[test]
    fn newer_versions_compare_as_semver() {
        assert!(is_newer("0.2.0", "0.1.0"));
        assert!(is_newer("0.10.0", "0.9.0"));
        assert!(is_newer("v1.0.0", "0.9.9"));
        assert!(!is_newer("0.1.0", "0.1.0"));
        assert!(!is_newer("0.0.9", "0.1.0"));
        // A pre-release is older than the release it precedes.
        assert!(!is_newer("0.2.0-beta.1", "0.2.0"));
    }

    #[test]
    fn invalid_versions_are_never_newer() {
        assert!(!is_newer("garbage", "0.1.0"));
        assert!(!is_newer("", "0.1.0"));
        assert!(!is_newer("0.2.0", "garbage"));
        assert!(!is_newer("1.2", "0.1.0"));
    }

    #[test]
    fn asset_name_per_os() {
        assert_eq!(asset_name_for("windows"), Some("ReMouseHarvest-Setup.exe"));
        assert_eq!(asset_name_for("macos"), Some("ReMouseHarvest.dmg"));
        assert_eq!(asset_name_for("linux"), Some("remouse-harvest-linux.tar.gz"));
        assert_eq!(asset_name_for("freebsd"), None);
    }

    #[test]
    fn branch_is_embedded() {
        assert!(!current_branch().is_empty());
    }
}
