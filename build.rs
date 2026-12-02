//! Build script: records the git branch the binary was built from (used by the
//! updater to pick the matching release channel) and embeds the Windows icon.

use std::process::Command;

fn branch_from_git() -> Option<String> {
    let out = Command::new("git")
        .args(["rev-parse", "--abbrev-ref", "HEAD"])
        .output()
        .ok()?;
    if !out.status.success() {
        return None;
    }
    let branch = String::from_utf8(out.stdout).ok()?.trim().to_string();
    // "HEAD" means a detached checkout; there is no branch name to use.
    if branch.is_empty() || branch == "HEAD" {
        None
    } else {
        Some(branch)
    }
}

fn main() {
    println!("cargo:rerun-if-env-changed=APP_BRANCH");
    println!("cargo:rerun-if-changed=.git/HEAD");
    println!("cargo:rerun-if-changed=assets/icon.ico");

    let branch = std::env::var("APP_BRANCH")
        .ok()
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty())
        .or_else(branch_from_git)
        .unwrap_or_else(|| "main".to_string());
    println!("cargo:rustc-env=APP_BRANCH={branch}");

    let target_os = std::env::var("CARGO_CFG_TARGET_OS").unwrap_or_default();
    if target_os == "windows" {
        let mut res = winresource::WindowsResource::new();
        res.set_icon("assets/icon.ico");
        if let Err(e) = res.compile() {
            // Cross-compiling without windres/rc.exe: keep building without the icon.
            println!("cargo:warning=could not embed Windows icon: {e}");
        }
    }
}
