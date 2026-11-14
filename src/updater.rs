//! Auto-updater: reads Cargo.toml version from the release branch, downloads the matching
//! release asset and runs the installer for the current OS.
use std::io::Read;
use std::sync::{Arc, Mutex};

pub const REPO: &str = "jokingtim2468-max/app-again";
pub const BRANCH: &str = "vibe-coded/funny-bardeen-d37kek";

#[derive(Clone, Debug)]
pub enum UpdateState { Checking, UpToDate, Downloading { version: String, progress: f32 }, Installing(String), Failed(String) }

pub fn spawn(state: Arc<Mutex<UpdateState>>) {
    std::thread::Builder::new().name("updater".into()).spawn(move || {
        let r = run(&state);
        if let Err(e) = r { log::warn!("update check failed: {e:#}"); *state.lock().unwrap() = UpdateState::Failed(e.to_string()); }
    }).expect("spawn updater");
}

fn asset_name() -> &'static str {
    if cfg!(windows) { "QOL-Overlay-Setup.exe" } else if cfg!(target_os = "macos") { "QOL-Overlay.dmg" } else { "qol-overlay-linux-x86_64.tar.gz" }
}

pub fn latest_version() -> anyhow::Result<semver::Version> {
    // GitHub contents API (raw.githubusercontent.com 404s for this branch name)
    let url = format!("https://api.github.com/repos/{REPO}/contents/Cargo.toml?ref={BRANCH}");
    let body = ureq::get(&url)
        .set("Accept", "application/vnd.github.raw")
        .set("User-Agent", "qol-overlay-updater")
        .timeout(std::time::Duration::from_secs(8))
        .call()?.into_string()?;
    let line = body.lines().find(|l| l.trim_start().starts_with("version")).ok_or_else(|| anyhow::anyhow!("no version in Cargo.toml"))?;
    let v = line.split('"').nth(1).ok_or_else(|| anyhow::anyhow!("bad version line"))?;
    Ok(semver::Version::parse(v)?)
}

fn run(state: &Arc<Mutex<UpdateState>>) -> anyhow::Result<()> {
    let current = semver::Version::parse(env!("CARGO_PKG_VERSION"))?;
    let latest = latest_version()?;
    log::info!("update check: current {current}, branch {BRANCH} has {latest}");
    if latest <= current { *state.lock().unwrap() = UpdateState::UpToDate; return Ok(()); }
    let ver = latest.to_string();
    let url = format!("https://github.com/{REPO}/releases/download/v{ver}/{}", asset_name());
    log::info!("downloading update {url}");
    let resp = match ureq::get(&url).set("User-Agent", "qol-overlay-updater").call() {
        Ok(r) => r,
        Err(ureq::Error::Status(404, _)) => anyhow::bail!("v{ver} is out, but its installer hasn't been published yet (GitHub Actions builds it). Try again later."),
        Err(e) => return Err(e.into()),
    };
    let total: f32 = resp.header("Content-Length").and_then(|s| s.parse().ok()).unwrap_or(0.0);
    let mut reader = resp.into_reader();
    let mut data = Vec::new();
    let mut buf = [0u8; 64 * 1024];
    loop {
        let n = reader.read(&mut buf)?;
        if n == 0 { break; }
        data.extend_from_slice(&buf[..n]);
        let progress = if total > 0.0 { data.len() as f32 / total } else { 0.5 };
        *state.lock().unwrap() = UpdateState::Downloading { version: ver.clone(), progress };
    }
    let dir = std::env::temp_dir().join("qol-overlay-update");
    std::fs::create_dir_all(&dir)?;
    let file = dir.join(asset_name());
    std::fs::write(&file, &data)?;
    *state.lock().unwrap() = UpdateState::Installing(ver.clone());
    install(&file, &dir)?;
    log::info!("installer launched for v{ver}; exiting");
    std::thread::sleep(std::time::Duration::from_millis(400));
    std::process::exit(0);
}

fn install(file: &std::path::Path, dir: &std::path::Path) -> anyhow::Result<()> {
    use std::process::Command;
    if cfg!(windows) {
        // Inno Setup: silent, close running instance, relaunch via [Run] entry
        Command::new(file).args(["/SILENT", "/CLOSEAPPLICATIONS", "/NORESTART"]).spawn()?;
    } else if cfg!(target_os = "macos") {
        let script = format!("set -e; M=$(hdiutil attach -nobrowse \"{}\" | tail -1 | awk -F'\\t' '{{print $NF}}'); rm -rf \"/Applications/QOL Overlay.app\"; cp -R \"$M/QOL Overlay.app\" /Applications/; hdiutil detach \"$M\"; open \"/Applications/QOL Overlay.app\"", file.display());
        Command::new("sh").args(["-c", &format!("sleep 1; {script}")]).spawn()?;
    } else {
        let status = Command::new("tar").arg("xzf").arg(file).arg("-C").arg(dir).status()?;
        anyhow::ensure!(status.success(), "tar failed");
        Command::new("bash").arg(dir.join("qol-overlay/install.sh")).current_dir(dir.join("qol-overlay")).spawn()?;
    }
    Ok(())
}
