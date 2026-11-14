//! Auto-updater. Works like the install command: uses the user's own `git` to check the
//! branch head, pulls the source into a persistent folder, builds it, builds the installer
//! and runs it silently. No GitHub API, no account access needed beyond what git already has.
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::{Arc, Mutex};

pub const REPO: &str = "jokingtim2468-max/app-again";
pub const BRANCH: &str = "vibe-coded/funny-bardeen-d37kek";
const BUILT_SHA: &str = env!("QOL_GIT_SHA");

#[derive(Clone, Debug)]
pub enum UpdateState { Checking, UpToDate, Working { step: String, progress: f32 }, Installing(String), Failed(String) }

pub fn spawn(state: Arc<Mutex<UpdateState>>) {
    std::thread::Builder::new().name("updater".into()).spawn(move || {
        if let Err(e) = run(&state) { log::warn!("update failed: {e:#}"); *state.lock().unwrap() = UpdateState::Failed(e.to_string()); }
    }).expect("spawn updater");
}

fn cmd(program: &str) -> Command {
    let mut c = Command::new(program);
    #[cfg(windows)]
    { use std::os::windows::process::CommandExt; c.creation_flags(0x0800_0000); } // CREATE_NO_WINDOW
    c
}

fn run_ok(c: &mut Command, what: &str) -> anyhow::Result<String> {
    let out = c.output().map_err(|e| anyhow::anyhow!("{what}: couldn't start ({e}). Is it installed?"))?;
    let text = format!("{}{}", String::from_utf8_lossy(&out.stdout), String::from_utf8_lossy(&out.stderr));
    if !out.status.success() {
        log::error!("{what} failed:\n{text}");
        let last = text.lines().rev().find(|l| !l.trim().is_empty()).unwrap_or("").trim().to_string();
        anyhow::bail!("{what} failed: {last}");
    }
    Ok(text)
}

fn repo_url() -> String { format!("https://github.com/{REPO}.git") }

pub fn remote_head() -> anyhow::Result<String> {
    let out = run_ok(cmd("git").args(["ls-remote", &repo_url(), &format!("refs/heads/{BRANCH}")]), "git ls-remote")?;
    out.split_whitespace().next().filter(|s| s.len() >= 40).map(str::to_string).ok_or_else(|| anyhow::anyhow!("branch {BRANCH} not found"))
}

fn src_dir() -> PathBuf { crate::config::data_dir().join("src") }

fn run(state: &Arc<Mutex<UpdateState>>) -> anyhow::Result<()> {
    let set = |step: &str, progress: f32| *state.lock().unwrap() = UpdateState::Working { step: step.into(), progress };
    let head = remote_head()?;
    log::info!("update check: built {} / branch head {}", short(BUILT_SHA), short(&head));
    if head == BUILT_SHA { *state.lock().unwrap() = UpdateState::UpToDate; return Ok(()); }

    let dir = src_dir();
    set("Downloading the latest code", 0.1);
    if dir.join(".git").exists() {
        run_ok(cmd("git").arg("-C").arg(&dir).args(["fetch", "--depth", "1", "origin", BRANCH]), "git fetch")?;
        run_ok(cmd("git").arg("-C").arg(&dir).args(["reset", "--hard", "FETCH_HEAD"]), "git reset")?;
    } else {
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(dir.parent().unwrap())?;
        run_ok(cmd("git").args(["clone", "--depth", "1", "-b", BRANCH, &repo_url()]).arg(&dir), "git clone")?;
    }
    set("Building the update (first time takes a few minutes)", 0.35);
    run_ok(cmd("cargo").args(["build", "--release"]).current_dir(&dir), "cargo build")?;
    set("Packaging the installer", 0.85);
    let ver = std::fs::read_to_string(dir.join("Cargo.toml")).ok()
        .and_then(|t| t.lines().find(|l| l.starts_with("version")).and_then(|l| l.split('"').nth(1)).map(str::to_string))
        .unwrap_or_else(|| env!("CARGO_PKG_VERSION").into());
    *state.lock().unwrap() = UpdateState::Installing(ver.clone());
    install(&dir, &ver)?;
    log::info!("installer launched for v{ver} ({}); exiting", short(&head));
    std::thread::sleep(std::time::Duration::from_millis(400));
    std::process::exit(0);
}

fn short(s: &str) -> &str { &s[..s.len().min(7)] }

fn find_iscc() -> Option<PathBuf> {
    let mut c = vec![];
    for var in ["ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"] {
        if let Ok(base) = std::env::var(var) {
            c.push(Path::new(&base).join("Inno Setup 6").join("ISCC.exe"));
            c.push(Path::new(&base).join("Programs").join("Inno Setup 6").join("ISCC.exe"));
        }
    }
    c.into_iter().find(|p| p.exists())
}

fn install(dir: &Path, ver: &str) -> anyhow::Result<()> {
    if cfg!(windows) {
        let iscc = find_iscc().ok_or_else(|| anyhow::anyhow!("Inno Setup not found (winget install JRSoftware.InnoSetup)"))?;
        run_ok(cmd(iscc.to_str().unwrap()).arg("packaging\\windows\\qol-overlay.iss").env("APP_VERSION", ver).current_dir(dir), "installer build")?;
        // silent install closes this app and relaunches the new one ([Run] entry)
        Command::new(dir.join("dist").join("QOL-Overlay-Setup.exe")).args(["/SILENT", "/CLOSEAPPLICATIONS", "/NORESTART"]).spawn()?;
    } else if cfg!(target_os = "macos") {
        run_ok(cmd("bash").arg("packaging/macos/build-dmg.sh").env("APP_VERSION", ver).current_dir(dir), "dmg build")?;
        let script = "set -e; M=$(hdiutil attach -nobrowse dist/QOL-Overlay.dmg | tail -1 | awk -F'\\t' '{print $NF}'); rm -rf \"/Applications/QOL Overlay.app\"; cp -R \"$M/QOL Overlay.app\" /Applications/; hdiutil detach \"$M\"; open \"/Applications/QOL Overlay.app\"";
        Command::new("sh").args(["-c", &format!("sleep 1; {script}")]).current_dir(dir).spawn()?;
    } else {
        let pk = dir.join("packaging/linux");
        std::fs::copy(dir.join("target/release/qol-overlay"), pk.join("qol-overlay"))?;
        let _ = std::fs::remove_dir_all(pk.join("assets"));
        run_ok(cmd("cp").arg("-R").arg(dir.join("assets")).arg(pk.join("assets")), "copy assets")?;
        Command::new("bash").arg(pk.join("install.sh")).current_dir(&pk).spawn()?;
    }
    Ok(())
}
