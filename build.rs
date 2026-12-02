fn main() {
    let branch = std::env::var("GAITFORGE_BRANCH").ok().filter(|s| !s.is_empty()).unwrap_or_else(|| {
        std::process::Command::new("git")
            .args(["rev-parse", "--abbrev-ref", "HEAD"])
            .output()
            .ok()
            .and_then(|o| String::from_utf8(o.stdout).ok())
            .map(|s| s.trim().to_string())
            .filter(|s| !s.is_empty() && s != "HEAD")
            .unwrap_or_else(|| "main".into())
    });
    println!("cargo:rustc-env=GAITFORGE_BRANCH={branch}");
    println!("cargo:rerun-if-env-changed=GAITFORGE_BRANCH");
    println!("cargo:rerun-if-changed=.git/HEAD");
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows") {
        let mut res = winresource::WindowsResource::new();
        res.set_icon("assets/icon.ico");
        if let Err(e) = res.compile() {
            println!("cargo:warning=Could not embed Windows icon: {e}");
        }
    }
}
