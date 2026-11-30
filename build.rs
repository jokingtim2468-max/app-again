fn main() {
    println!("cargo:rerun-if-env-changed=BUILD_BRANCH");
    println!("cargo:rerun-if-changed=.git/HEAD");
    let branch = std::env::var("BUILD_BRANCH").ok().filter(|b| !b.is_empty()).or_else(|| {
        let out = std::process::Command::new("git").args(["rev-parse", "--abbrev-ref", "HEAD"]).output().ok()?;
        Some(String::from_utf8_lossy(&out.stdout).trim().to_string()).filter(|b| !b.is_empty())
    });
    println!("cargo:rustc-env=BUILD_BRANCH={}", branch.unwrap_or_else(|| "main".into()));

    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows") {
        let mut res = winresource::WindowsResource::new();
        res.set_icon("assets/icon.ico");
        if let Err(e) = res.compile() {
            println!("cargo:warning=icon not embedded: {e}");
        }
    }
}
