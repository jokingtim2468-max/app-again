//! Auto-update from GitHub: reads version.json on the build's own branch, then downloads the
//! installer from that branch's release (main -> vX.Y.Z, other branches -> vX.Y.Z-<branch>).
use std::io::{Read, Write};
use std::path::PathBuf;
use std::time::Duration;

use crate::{linfo, lwarn};

pub const REPO: &str = "jokingtim2468-max/app-again";
pub const VERSION: &str = env!("APP_VERSION");
pub const BUILD_BRANCH: &str = env!("STRECHER_BRANCH");

#[cfg(windows)]
const ASSET: &str = "Strecher-Setup.exe";
#[cfg(target_os = "macos")]
const ASSET: &str = "Strecher-mac.dmg";
#[cfg(target_os = "linux")]
const ASSET: &str = "Strecher-linux.tar.gz";

#[derive(Clone, Debug)]
pub struct Update {
    pub version: String,
    pub url: String,
}

fn ver(s: &str) -> (u32, u32, u32) {
    let mut it = s.trim_start_matches('v').split('.').map(|p| p.chars().take_while(char::is_ascii_digit).collect::<String>().parse().unwrap_or(0));
    (it.next().unwrap_or(0), it.next().unwrap_or(0), it.next().unwrap_or(0))
}

/// Must match .github/workflows/build.yml.
pub fn release_tag(base: &str, branch: &str) -> String {
    if branch == "main" {
        return base.to_string();
    }
    let safe: String = branch.chars().map(|c| if c.is_ascii_alphanumeric() || c == '.' || c == '-' { c } else { '-' }).collect();
    format!("{base}-{safe}")
}

fn agent() -> ureq::Agent {
    let b = ureq::AgentBuilder::new().timeout_connect(Duration::from_secs(6)).timeout_read(Duration::from_secs(20));
    #[cfg(not(target_os = "linux"))]
    let b = match native_tls::TlsConnector::new() {
        Ok(c) => b.tls_connector(std::sync::Arc::new(c)),
        Err(e) => {
            crate::lerror!("TLS setup failed: {e}");
            b
        }
    };
    b.build()
}

pub fn check(branch: &str) -> Option<Update> {
    let branch = if branch.is_empty() { BUILD_BRANCH } else { branch };
    let url = format!("https://raw.githubusercontent.com/{REPO}/{branch}/version.json");
    let body = match agent().get(&url).set("Cache-Control", "no-cache").call().map(|r| r.into_string()) {
        Ok(Ok(b)) => b,
        Ok(Err(e)) => {
            lwarn!("Update check failed ({url}): {e}");
            return None;
        }
        Err(e) => {
            lwarn!("Update check failed ({url}): {e}");
            return None;
        }
    };
    let info: serde_json::Value = serde_json::from_str(&body).ok()?;
    let remote = info["version"].as_str().unwrap_or("0").to_string();
    linfo!("Update check on {branch}: installed {VERSION}, latest {remote}");
    if ver(&remote) <= ver(VERSION) {
        return None;
    }
    let base = info["tag"].as_str().map(str::to_string).unwrap_or_else(|| format!("v{remote}"));
    let tag = release_tag(&base, branch);
    Some(Update { version: remote, url: format!("https://github.com/{REPO}/releases/download/{tag}/{ASSET}") })
}

pub fn download(update: &Update, progress: impl Fn(f32)) -> Result<PathBuf, String> {
    linfo!("Downloading {}", update.url);
    let resp = agent().get(&update.url).call().map_err(|e| e.to_string())?;
    let total: f32 = resp.header("Content-Length").and_then(|v| v.parse().ok()).unwrap_or(0.0);
    let dir = std::env::temp_dir().join(format!("strecher-update-{}", std::process::id()));
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    let path = dir.join(ASSET);
    let mut file = std::fs::File::create(&path).map_err(|e| e.to_string())?;
    let mut reader = resp.into_reader();
    let mut buf = vec![0u8; 64 * 1024];
    let mut done = 0f32;
    loop {
        let n = reader.read(&mut buf).map_err(|e| e.to_string())?;
        if n == 0 {
            break;
        }
        file.write_all(&buf[..n]).map_err(|e| e.to_string())?;
        done += n as f32;
        if total > 0.0 {
            progress(done / total);
        }
    }
    linfo!("Downloaded {} bytes", done as u64);
    Ok(path)
}

/// Starts the installer. Ok(true) means the app should close now.
pub fn install(path: &std::path::Path) -> Result<bool, String> {
    use std::process::Command;
    if cfg!(debug_assertions) {
        lwarn!("Debug build: not installing (downloaded to {})", path.display());
        return Ok(false);
    }
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        Command::new(path)
            .args(["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"])
            .creation_flags(0x0000_0008 | 0x0000_0200) // DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
            .spawn()
            .map_err(|e| e.to_string())?;
    }
    #[cfg(target_os = "macos")]
    Command::new("open").arg(path).spawn().map_err(|e| e.to_string())?;
    #[cfg(target_os = "linux")]
    {
        let dir = path.parent().unwrap_or(std::path::Path::new("/tmp")).join("unpacked");
        std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
        let ok = Command::new("tar").arg("-xzf").arg(path).arg("-C").arg(&dir).status().map_err(|e| e.to_string())?;
        if !ok.success() {
            return Err("could not unpack the update".into());
        }
        Command::new("bash").arg(dir.join("install.sh")).current_dir(&dir).spawn().map_err(|e| e.to_string())?;
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn tags_and_versions() {
        assert_eq!(release_tag("v2.0.0", "main"), "v2.0.0");
        assert_eq!(release_tag("v2.0.0", "vibe-coded/lucid-thompson-7atkva"), "v2.0.0-vibe-coded-lucid-thompson-7atkva");
        assert!(ver("2.0.10") > ver("2.0.9"));
        assert!(ver("v1.0.0") < ver("2.0.0"));
    }
}
