//! This PC's id ("hwid"): a stable per-machine value, hashed before it leaves
//! the PC. The raw id is read, hashed and dropped; it is never stored or logged.
use sha2::{Digest, Sha256};

/// Prefix mixed into the hash, so the same raw id gives a different value here.
const SALT: &str = "greenhouse:";

/// SHA-256 hex of the salt and the raw id. Never the raw id itself.
pub fn hash_machine_id(raw: &str) -> String {
    let mut h = Sha256::new();
    h.update(SALT.as_bytes());
    h.update(raw.trim().as_bytes());
    h.finalize().iter().map(|b| format!("{b:02x}")).collect()
}

/// The hashed id of this PC.
pub fn hwid() -> Result<String, String> {
    raw_machine_id().map(|raw| hash_machine_id(&raw))
}

/// Parses `/etc/machine-id` (or the same format elsewhere): one line, not empty.
pub fn parse_machine_id(text: &str) -> Option<String> {
    let t = text.trim();
    (!t.is_empty()).then(|| t.to_string())
}

#[cfg_attr(not(target_os = "macos"), allow(dead_code))]
/// Finds `IOPlatformUUID` in the output of `ioreg -rd1 -c IOPlatformExpertDevice`.
/// The line looks like: `"IOPlatformUUID" = "XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX"`.
pub fn parse_ioreg_uuid(text: &str) -> Option<String> {
    text.lines().find(|l| l.contains("IOPlatformUUID")).and_then(|line| {
        let value = line.split('=').nth(1)?.trim().trim_matches('"').trim();
        (!value.is_empty()).then(|| value.to_string())
    })
}

#[cfg(windows)]
fn raw_machine_id() -> Result<String, String> {
    use windows_sys::Win32::Foundation::ERROR_SUCCESS;
    use windows_sys::Win32::System::Registry::{
        RegCloseKey, RegOpenKeyExW, RegQueryValueExW, HKEY, HKEY_LOCAL_MACHINE, KEY_READ, KEY_WOW64_64KEY,
    };

    fn wide(s: &str) -> Vec<u16> {
        s.encode_utf16().chain(std::iter::once(0)).collect()
    }

    let subkey = wide("SOFTWARE\\Microsoft\\Cryptography");
    let name = wide("MachineGuid");
    let mut key: HKEY = 0;
    // SAFETY: the buffers outlive the calls, and the key is closed on every path below.
    unsafe {
        if RegOpenKeyExW(HKEY_LOCAL_MACHINE, subkey.as_ptr(), 0, KEY_READ | KEY_WOW64_64KEY, &mut key) != ERROR_SUCCESS {
            return Err("this PC's machine id could not be opened".to_string());
        }
        let mut buf = vec![0u16; 256];
        let mut bytes = (buf.len() * 2) as u32;
        let status = RegQueryValueExW(
            key,
            name.as_ptr(),
            std::ptr::null(),
            std::ptr::null_mut(),
            buf.as_mut_ptr() as *mut u8,
            &mut bytes,
        );
        RegCloseKey(key);
        if status != ERROR_SUCCESS {
            return Err("this PC's machine id could not be read".to_string());
        }
        let units = (bytes as usize / 2).min(buf.len());
        let text = String::from_utf16_lossy(&buf[..units]);
        parse_machine_id(text.trim_end_matches('\0')).ok_or_else(|| "this PC's machine id is empty".to_string())
    }
}

#[cfg(target_os = "macos")]
fn raw_machine_id() -> Result<String, String> {
    let out = std::process::Command::new("ioreg")
        .args(["-rd1", "-c", "IOPlatformExpertDevice"])
        .output()
        .map_err(|e| format!("this PC's machine id could not be read ({e})"))?;
    parse_ioreg_uuid(&String::from_utf8_lossy(&out.stdout)).ok_or_else(|| "this PC's machine id is missing".to_string())
}

#[cfg(not(any(windows, target_os = "macos")))]
fn raw_machine_id() -> Result<String, String> {
    for path in ["/etc/machine-id", "/var/lib/dbus/machine-id"] {
        if let Ok(text) = std::fs::read_to_string(path) {
            if let Some(id) = parse_machine_id(&text) {
                return Ok(id);
            }
        }
    }
    Err("this PC has no machine id (/etc/machine-id)".to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hashing_is_salted_sha256_hex_and_never_the_raw_id() {
        let h = hash_machine_id("test-id");
        assert_eq!(h.len(), 64);
        assert!(h.chars().all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase()));
        assert!(!h.contains("test-id"));
        // sha256("greenhouse:test-id"), computed with sha256sum.
        assert_eq!(h, "afb52b4c09024239d48c3f2a7aca2cbc70a0d87b431f2902f027e1df98b3e114");
    }

    #[test]
    fn hashing_is_stable_and_separates_machines() {
        assert_eq!(hash_machine_id("abc"), hash_machine_id(" abc\n"), "surrounding whitespace is ignored");
        assert_ne!(hash_machine_id("abc"), hash_machine_id("abd"));
    }

    #[test]
    fn machine_id_file_parses_one_line() {
        assert_eq!(parse_machine_id("4f0c9d1e2b3a4c5d\n"), Some("4f0c9d1e2b3a4c5d".to_string()));
        assert_eq!(parse_machine_id("  \n"), None);
    }

    #[test]
    fn ioreg_output_gives_the_platform_uuid() {
        let sample = "+-o Root  <class IORegistryEntry, id 0x100000100>\n  +-o J314sAP  <class IOPlatformExpertDevice>\n    {\n      \"IOPlatformSerialNumber\" = \"C02ABCDEF\"\n      \"IOPlatformUUID\" = \"4D1B8F6E-2C3A-5B7D-9E0F-1A2B3C4D5E6F\"\n    }\n";
        assert_eq!(parse_ioreg_uuid(sample), Some("4D1B8F6E-2C3A-5B7D-9E0F-1A2B3C4D5E6F".to_string()));
        assert_eq!(parse_ioreg_uuid("nothing useful here"), None);
        assert_eq!(parse_ioreg_uuid("\"IOPlatformUUID\" = \"\""), None);
    }
}
