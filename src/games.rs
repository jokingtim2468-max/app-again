//! Popular games and how to recognise them by program name, plus a list of running programs
//! (used for auto-detect and the "while the game is running" mode). Matching is a
//! case-insensitive "contains" on the program's file name.

/// (display name, program-name patterns)
pub const KNOWN: &[(&str, &[&str])] = &[
    ("ROB RUN", &["robrun", "rob run"]),
    ("Rainbow Six Siege", &["rainbowsix"]),
    ("Rust", &["rustclient"]),
    ("Apex Legends", &["r5apex"]),
    ("Roblox", &["robloxplayerbeta"]),
    ("Fortnite", &["fortniteclient"]),
    ("Valorant", &["valorant-win64-shipping"]),
    ("Counter-Strike 2", &["cs2.exe"]),
    ("Overwatch 2", &["overwatch.exe"]),
    ("Call of Duty", &["cod.exe", "cod24-cod.exe", "modernwarfare.exe"]),
    ("PUBG: Battlegrounds", &["tslgame"]),
    ("Escape from Tarkov", &["escapefromtarkov"]),
    ("Dead by Daylight", &["deadbydaylight"]),
    ("The Finals", &["discovery.exe"]),
    ("Marvel Rivals", &["marvel-win64-shipping"]),
    ("Grand Theft Auto V", &["gta5"]),
    ("Minecraft (Bedrock)", &["minecraft.windows"]),
    ("League of Legends", &["league of legends"]),
    ("Dota 2", &["dota2"]),
    ("Battlefield 2042", &["bf2042"]),
];

/// The known game whose patterns are exactly `exes`, if any.
/// The known game `exes` belongs to (every entry is one of its patterns), if any.
pub fn name_for(exes: &[String]) -> Option<&'static str> {
    if exes.is_empty() {
        return None;
    }
    KNOWN.iter().find(|(_, pats)| exes.iter().all(|e| pats.iter().any(|p| p.eq_ignore_ascii_case(e.trim())))).map(|(n, _)| *n)
}

pub fn patterns(name: &str) -> Vec<String> {
    KNOWN.iter().find(|(n, _)| *n == name).map(|(_, p)| p.iter().map(|s| s.to_string()).collect()).unwrap_or_default()
}

/// Known games that are running right now.
pub fn detect(procs: &[String]) -> Vec<&'static str> {
    KNOWN.iter().filter(|(_, pats)| procs.iter().any(|p| pats.iter().any(|pat| p.contains(pat)))).map(|(n, _)| *n).collect()
}

/// True if any running program matches `exes`.
pub fn is_running(procs: &[String], exes: &[String]) -> bool {
    procs.iter().any(|p| crate::focus::matches(p, exes))
}

/// Lower-case file names of all running programs.
#[cfg(windows)]
pub fn running() -> Vec<String> {
    #[repr(C)]
    #[allow(non_snake_case)]
    struct Entry {
        dwSize: u32,
        cntUsage: u32,
        pid: u32,
        heap: usize,
        module: u32,
        threads: u32,
        parent: u32,
        pri: i32,
        flags: u32,
        exe: [u16; 260],
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn CreateToolhelp32Snapshot(flags: u32, pid: u32) -> isize;
        fn Process32FirstW(h: isize, e: *mut Entry) -> i32;
        fn Process32NextW(h: isize, e: *mut Entry) -> i32;
        fn CloseHandle(h: isize) -> i32;
    }
    let mut out = Vec::new();
    unsafe {
        let snap = CreateToolhelp32Snapshot(0x2, 0); // TH32CS_SNAPPROCESS
        if snap == -1 || snap == 0 {
            return out;
        }
        let mut e: Entry = std::mem::zeroed();
        e.dwSize = std::mem::size_of::<Entry>() as u32;
        let mut ok = Process32FirstW(snap, &mut e);
        while ok != 0 {
            let end = e.exe.iter().position(|&c| c == 0).unwrap_or(e.exe.len());
            out.push(String::from_utf16_lossy(&e.exe[..end]).to_lowercase());
            ok = Process32NextW(snap, &mut e);
        }
        CloseHandle(snap);
    }
    out.sort();
    out.dedup();
    out
}

#[cfg(target_os = "linux")]
pub fn running() -> Vec<String> {
    let mut out: Vec<String> = std::fs::read_dir("/proc")
        .map(|d| {
            d.flatten()
                .filter(|e| e.file_name().to_string_lossy().chars().all(|c| c.is_ascii_digit()))
                .filter_map(|e| {
                    std::fs::read_link(e.path().join("exe"))
                        .ok()
                        .and_then(|p| p.file_name().map(|f| f.to_string_lossy().to_lowercase()))
                        .or_else(|| std::fs::read_to_string(e.path().join("comm")).ok().map(|s| s.trim().to_lowercase()))
                })
                .collect()
        })
        .unwrap_or_default();
    out.sort();
    out.dedup();
    out
}

#[cfg(target_os = "macos")]
pub fn running() -> Vec<String> {
    let out = std::process::Command::new("ps").args(["-axco", "command"]).output().map(|o| String::from_utf8_lossy(&o.stdout).into_owned()).unwrap_or_default();
    let mut v: Vec<String> = out.lines().skip(1).map(|l| l.trim().to_lowercase()).filter(|l| !l.is_empty()).collect();
    v.sort();
    v.dedup();
    v
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn detects_known_games() {
        let procs: Vec<String> = ["explorer.exe", "r5apex.exe", "robloxplayerbeta.exe"].iter().map(|s| s.to_string()).collect();
        assert_eq!(detect(&procs), vec!["Apex Legends", "Roblox"]);
        assert_eq!(name_for(&patterns("Rust")), Some("Rust"));
        assert_eq!(name_for(&["robrun".to_string()]), Some("ROB RUN"), "1.x/2.0 configs");
        assert_eq!(name_for(&["mygame".to_string()]), None);
        assert!(is_running(&procs, &patterns("Apex Legends")));
        assert!(!is_running(&procs, &patterns("Rust")));
    }

    #[test]
    fn lists_this_process() {
        assert!(!running().is_empty());
    }
}
