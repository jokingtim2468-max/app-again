//! Bakes in the app version (from version.json), the git branch the build comes from
//! (used by the auto-updater) and, on Windows, the .exe icon.
use std::process::Command;

fn main() {
    println!("cargo:rerun-if-changed=version.json");
    println!("cargo:rerun-if-changed=assets/icon.ico");
    println!("cargo:rerun-if-env-changed=STRECHER_BRANCH");

    let json = std::fs::read_to_string("version.json").expect("version.json missing");
    let version = json
        .split("\"version\"")
        .nth(1)
        .and_then(|s| s.split('"').nth(1))
        .expect("no version in version.json")
        .to_string();
    println!("cargo:rustc-env=APP_VERSION={version}");

    let branch = std::env::var("STRECHER_BRANCH")
        .ok()
        .filter(|b| !b.is_empty())
        .or_else(|| {
            let out = Command::new("git").args(["rev-parse", "--abbrev-ref", "HEAD"]).output().ok()?;
            let b = String::from_utf8(out.stdout).ok()?.trim().to_string();
            (out.status.success() && !b.is_empty() && b != "HEAD").then_some(b)
        })
        .unwrap_or_else(|| "main".into());
    println!("cargo:rustc-env=STRECHER_BRANCH={branch}");

    // Embed the icon in the .exe (only when building on Windows for Windows).
    #[cfg(windows)]
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows")
        && std::path::Path::new("assets/icon.ico").exists()
    {
        let mut res = winresource::WindowsResource::new();
        res.set_icon("assets/icon.ico");
        res.set("ProductName", "Strecher");
        res.set("FileDescription", "Strecher");
        if let Err(e) = res.compile() {
            println!("cargo:warning=icon not embedded: {e}");
        }
    }
}
