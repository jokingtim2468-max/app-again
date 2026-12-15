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

/// Writes OUT_DIR/app_key.rs. The app key (64 hex characters, from the build's
/// GH_APP_KEY) is stored XOR'd with a random mask made here, so the executable
/// does not hold the key as a plain string. Without a valid key the file says so.
fn write_app_key() {
    use std::fmt::Write as _;
    println!("cargo:rerun-if-env-changed=GH_PERSONAL");
    println!("cargo:rerun-if-env-changed=GH_APP_KEY");
    let out = std::path::PathBuf::from(std::env::var("OUT_DIR").expect("cargo sets OUT_DIR")).join("app_key.rs");
    let key = std::env::var("GH_APP_KEY").ok().map(|s| s.trim().to_string()).filter(|s| !s.is_empty());
    let parsed: Option<[u8; 32]> = key.as_deref().and_then(|hex| {
        if hex.len() != 64 || !hex.bytes().all(|b| b.is_ascii_hexdigit()) {
            return None;
        }
        let mut bytes = [0u8; 32];
        for (i, b) in bytes.iter_mut().enumerate() {
            *b = u8::from_str_radix(&hex[2 * i..2 * i + 2], 16).ok()?;
        }
        Some(bytes)
    });
    if key.is_some() && parsed.is_none() {
        println!("cargo:warning=GH_APP_KEY is set but is not 64 hex characters; this build has no server key");
    }
    let mut src = String::new();
    match parsed {
        Some(bytes) => {
            let mut mask = [0u8; 32];
            getrandom::getrandom(&mut mask).expect("random mask for the app key");
            let masked: Vec<u8> = bytes.iter().zip(mask.iter()).map(|(a, b)| a ^ b).collect();
            let arr = |v: &[u8]| {
                let items: Vec<String> = v.iter().map(|b| format!("0x{b:02x}")).collect();
                format!("[{}]", items.join(", "))
            };
            let _ = writeln!(src, "pub const HAS_APP_KEY: bool = true;");
            let _ = writeln!(src, "pub const APP_KEY_MASKED: [u8; 32] = {};", arr(&masked));
            let _ = writeln!(src, "pub const APP_KEY_MASK: [u8; 32] = {};", arr(&mask));
        }
        None => {
            let _ = writeln!(src, "pub const HAS_APP_KEY: bool = false;");
            let _ = writeln!(src, "pub const APP_KEY_MASKED: [u8; 32] = [0; 32];");
            let _ = writeln!(src, "pub const APP_KEY_MASK: [u8; 32] = [0; 32];");
        }
    }
    std::fs::write(&out, src).expect("write app_key.rs");
}

fn main() {
    write_app_key();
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
