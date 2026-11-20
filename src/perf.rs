#![cfg_attr(not(windows), allow(dead_code))]
//! Performance tab.
//!
//! 1. While gaming (automatic): the High performance power plan and high CPU priority for the
//!    game, put back when you leave the game. Same "Turn on" rule as the stretch.
//! 2. "Optimize this PC for gaming": well-known Windows settings, each backed up first and
//!    listed, with Undo all. Some need administrator rights (one Windows prompt) or a restart.
//! 3. Background apps: shows the heaviest apps; you choose what to close.
//! 4. Temporary files cleanup.
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use serde::{Deserialize, Serialize};

use crate::engine::Engine;
#[cfg(windows)]
use crate::lerror;
use crate::{linfo, lwarn};

fn data(name: &str) -> PathBuf {
    crate::paths::data_dir().join(name)
}

// ---------------------------------------------------------------- PC tweaks
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Val {
    Dword(u32),
    Sz(&'static str),
    /// A `key=value;` pair inside a REG_SZ list (other pairs are kept)
    SzPair(&'static str, &'static str),
}

pub struct Entry {
    pub key: &'static str,
    pub name: &'static str,
    pub val: Val,
}

pub struct Tweak {
    pub id: &'static str,
    pub title: &'static str,
    pub why: &'static str,
    pub admin: bool,
    pub restart: bool,
    pub entries: &'static [Entry],
}

pub const TWEAKS: &[Tweak] = &[
    Tweak {
        id: "game_mode",
        title: "Game Mode on",
        why: "Windows gives the game priority and pauses updates while you play.",
        admin: false,
        restart: false,
        entries: &[Entry { key: r"HKCU\Software\Microsoft\GameBar", name: "AutoGameModeEnabled", val: Val::Dword(1) }],
    },
    Tweak {
        id: "game_dvr_off",
        title: "Background game recording off",
        why: "Stops Xbox Game Bar from constantly recording in the background (costs FPS).",
        admin: false,
        restart: false,
        entries: &[
            Entry { key: r"HKCU\System\GameConfigStore", name: "GameDVR_Enabled", val: Val::Dword(0) },
            Entry { key: r"HKCU\Software\Microsoft\Windows\CurrentVersion\GameDVR", name: "AppCaptureEnabled", val: Val::Dword(0) },
        ],
    },
    Tweak {
        id: "windowed_opt",
        title: "Optimizations for windowed games",
        why: "Borderless games get the lower input lag of fullscreen (Windows 11 setting).",
        admin: false,
        restart: false,
        entries: &[Entry {
            key: r"HKCU\Software\Microsoft\DirectX\UserGpuPreferences",
            name: "DirectXUserGlobalSettings",
            val: Val::SzPair("SwapEffectUpgradeEnable", "1"),
        }],
    },
    Tweak {
        id: "mouse_accel_off",
        title: "Mouse acceleration off",
        why: "Turns off \"Enhance pointer precision\" so the same hand movement always moves the same distance.",
        admin: false,
        restart: false,
        entries: &[
            Entry { key: r"HKCU\Control Panel\Mouse", name: "MouseSpeed", val: Val::Sz("0") },
            Entry { key: r"HKCU\Control Panel\Mouse", name: "MouseThreshold1", val: Val::Sz("0") },
            Entry { key: r"HKCU\Control Panel\Mouse", name: "MouseThreshold2", val: Val::Sz("0") },
        ],
    },
    Tweak {
        id: "sticky_keys_off",
        title: "Sticky Keys pop-up off",
        why: "Pressing Shift five times no longer pulls you out of the game.",
        admin: false,
        restart: false,
        entries: &[Entry { key: r"HKCU\Control Panel\Accessibility\StickyKeys", name: "Flags", val: Val::Sz("506") }],
    },
    Tweak {
        id: "hags",
        title: "Hardware-accelerated GPU scheduling",
        why: "Lets the graphics card manage its own memory, which can lower latency. Needs admin and a restart.",
        admin: true,
        restart: true,
        entries: &[Entry { key: r"HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers", name: "HwSchMode", val: Val::Dword(2) }],
    },
];

/// (type, data) as `reg query` prints them, or None if the value doesn't exist.
type Saved = Option<(String, String)>;

#[derive(Serialize, Deserialize, Default)]
struct Backup {
    /// tweak id -> [(key, name, original)]
    tweaks: BTreeMap<String, Vec<(String, String, Saved)>>,
}

/// Merges `k=v;` into a `a=b;c=d;` list, keeping the other pairs.
pub fn merge_pair(existing: &str, k: &str, v: &str) -> String {
    let mut parts: Vec<String> = existing.split(';').map(str::trim).filter(|p| !p.is_empty() && !p.starts_with(&format!("{k}="))).map(String::from).collect();
    parts.push(format!("{k}={v}"));
    parts.join(";") + ";"
}

/// Parses one value out of `reg query KEY /v NAME` output.
pub fn parse_reg_query(out: &str, name: &str) -> Saved {
    for line in out.lines() {
        let t = line.trim_start();
        if let Some(rest) = t.strip_prefix(name) {
            let mut it = rest.split_whitespace();
            let ty = it.next()?.to_string();
            if !ty.starts_with("REG_") {
                continue;
            }
            let data = rest.trim_start().strip_prefix(&ty).map(|d| d.trim().to_string()).unwrap_or_default();
            return Some((ty, data));
        }
    }
    None
}

#[cfg(windows)]
mod reg {
    use super::Saved;
    use std::os::windows::process::CommandExt;
    use std::process::Command;

    const NO_WINDOW: u32 = 0x0800_0000;

    pub fn run(args: &[&str]) -> Result<String, String> {
        let out = Command::new("reg").args(args).creation_flags(NO_WINDOW).output().map_err(|e| e.to_string())?;
        if out.status.success() {
            Ok(String::from_utf8_lossy(&out.stdout).into_owned())
        } else {
            Err(String::from_utf8_lossy(&out.stderr).trim().to_string())
        }
    }

    pub fn read(key: &str, name: &str) -> Saved {
        run(&["query", key, "/v", name]).ok().and_then(|o| super::parse_reg_query(&o, name))
    }

    /// The `reg` arguments that set a value.
    pub fn add_args(key: &str, name: &str, ty: &str, data: &str) -> Vec<String> {
        // reg.exe wants DWORDs in decimal or 0x hex; `reg query` prints 0x hex, which works as-is.
        vec!["add".into(), key.into(), "/v".into(), name.into(), "/t".into(), ty.into(), "/d".into(), data.into(), "/f".into()]
    }

    pub fn delete_args(key: &str, name: &str) -> Vec<String> {
        vec!["delete".into(), key.into(), "/v".into(), name.into(), "/f".into()]
    }

    /// Runs several `reg` commands with administrator rights (one Windows prompt).
    pub fn run_elevated(cmds: &[Vec<String>]) -> Result<(), String> {
        let script = super::data("elevated.cmd");
        let mut body = String::from("@echo off\r\n");
        for c in cmds {
            let quoted: Vec<String> = c.iter().map(|a| format!("\"{}\"", a.replace('"', "\"\""))).collect();
            body.push_str(&format!("reg {}\r\n", quoted.join(" ")));
        }
        std::fs::write(&script, body).map_err(|e| e.to_string())?;
        let ps = format!(
            "$p = Start-Process -FilePath cmd.exe -ArgumentList '/c \"{}\"' -Verb RunAs -WindowStyle Hidden -Wait -PassThru; exit $p.ExitCode",
            script.display()
        );
        let out = Command::new("powershell").args(["-NoProfile", "-Command", &ps]).creation_flags(NO_WINDOW).output().map_err(|e| e.to_string())?;
        let _ = std::fs::remove_file(&script);
        if out.status.success() { Ok(()) } else { Err("Administrator permission was not given".into()) }
    }

    /// Makes mouse changes take effect without signing out.
    pub fn apply_mouse_now() {
        #[link(name = "user32")]
        extern "system" {
            fn SystemParametersInfoW(action: u32, param: u32, pv: *mut core::ffi::c_void, win_ini: u32) -> i32;
        }
        let num = |n: &str| super::reg::read(r"HKCU\Control Panel\Mouse", n).and_then(|(_, d)| d.parse::<i32>().ok()).unwrap_or(0);
        let mut v = [num("MouseThreshold1"), num("MouseThreshold2"), num("MouseSpeed")];
        unsafe { SystemParametersInfoW(0x0004, 0, v.as_mut_ptr().cast(), 0x3) }; // SPI_SETMOUSE
    }
}

/// Target (type, data) for an entry, given what's there now.
fn target(e: &Entry, current: &Saved) -> (String, String) {
    match e.val {
        Val::Dword(n) => ("REG_DWORD".into(), n.to_string()),
        Val::Sz(s) => ("REG_SZ".into(), s.into()),
        Val::SzPair(k, v) => ("REG_SZ".into(), merge_pair(current.as_ref().map(|(_, d)| d.as_str()).unwrap_or(""), k, v)),
    }
}

/// True if the current value already matches the tweak.
fn entry_ok(e: &Entry, current: &Saved) -> bool {
    let Some((_, data)) = current else { return false };
    match e.val {
        Val::Dword(n) => data.trim_start_matches("0x").parse::<u32>().ok().or_else(|| u32::from_str_radix(data.trim_start_matches("0x"), 16).ok()) == Some(n)
            || u32::from_str_radix(data.trim_start_matches("0x"), 16).ok() == Some(n),
        Val::Sz(s) => data == s,
        Val::SzPair(k, v) => data.split(';').any(|p| p.trim() == format!("{k}={v}")),
    }
}

#[derive(Clone, Debug, Default)]
pub struct TweakState {
    pub id: &'static str,
    pub done: bool,
    pub backed_up: bool,
}

pub fn tweak_states() -> Vec<TweakState> {
    let backup: Backup = load_backup();
    TWEAKS
        .iter()
        .map(|t| TweakState {
            id: t.id,
            done: cfg!(windows) && t.entries.iter().all(|e| entry_ok(e, &read_value(e))),
            backed_up: backup.tweaks.contains_key(t.id),
        })
        .collect()
}

fn read_value(_e: &Entry) -> Saved {
    #[cfg(windows)]
    return reg::read(_e.key, _e.name);
    #[cfg(not(windows))]
    return None;
}

fn load_backup() -> Backup {
    std::fs::read_to_string(data("pc_tweaks_backup.json")).ok().and_then(|s| serde_json::from_str(&s).ok()).unwrap_or_default()
}

fn save_backup(b: &Backup) {
    if let Ok(s) = serde_json::to_string_pretty(b) {
        let _ = std::fs::write(data("pc_tweaks_backup.json"), s);
    }
}

/// Applies every tweak that isn't set yet. Returns (applied titles, restart needed).
pub fn optimize_pc() -> Result<(Vec<&'static str>, bool), String> {
    #[cfg(not(windows))]
    return Err("PC optimization is for Windows".into());
    #[cfg(windows)]
    {
        let mut backup = load_backup();
        let (mut applied, mut restart) = (vec![], false);
        let mut admin_cmds: Vec<Vec<String>> = vec![];
        let mut admin_titles = vec![];
        for t in TWEAKS {
            let current: Vec<Saved> = t.entries.iter().map(read_value).collect();
            if t.entries.iter().zip(&current).all(|(e, c)| entry_ok(e, c)) {
                continue;
            }
            // Back up the originals once (re-running never overwrites the first backup).
            backup.tweaks.entry(t.id.to_string()).or_insert_with(|| {
                t.entries.iter().zip(&current).map(|(e, c)| (e.key.to_string(), e.name.to_string(), c.clone())).collect()
            });
            save_backup(&backup);
            let cmds: Vec<Vec<String>> = t.entries.iter().zip(&current).map(|(e, c)| {
                let (ty, d) = target(e, c);
                reg::add_args(e.key, e.name, &ty, &d)
            }).collect();
            if t.admin {
                admin_cmds.extend(cmds);
                admin_titles.push(t);
            } else {
                for c in &cmds {
                    let refs: Vec<&str> = c.iter().map(String::as_str).collect();
                    reg::run(&refs).map_err(|e| format!("{}: {e}", t.title))?;
                }
                if t.id == "mouse_accel_off" {
                    reg::apply_mouse_now();
                }
                linfo!("Optimized: {}", t.title);
                applied.push(t.title);
                restart |= t.restart;
            }
        }
        if !admin_cmds.is_empty() {
            match reg::run_elevated(&admin_cmds) {
                Ok(()) => {
                    for t in admin_titles {
                        linfo!("Optimized: {} (administrator)", t.title);
                        applied.push(t.title);
                        restart |= t.restart;
                    }
                }
                Err(e) => lwarn!("Skipped the administrator settings: {e}"),
            }
        }
        Ok((applied, restart))
    }
}

/// Puts back every value from the backup. Returns (restored count, restart needed).
pub fn undo_all() -> Result<(usize, bool), String> {
    #[cfg(not(windows))]
    return Err("PC optimization is for Windows".into());
    #[cfg(windows)]
    {
        let backup = load_backup();
        let (mut n, mut restart) = (0, false);
        let mut admin_cmds = vec![];
        for (id, vals) in &backup.tweaks {
            let Some(t) = TWEAKS.iter().find(|t| t.id == id) else { continue };
            let cmds: Vec<Vec<String>> = vals.iter().map(|(k, name, saved)| match saved {
                Some((ty, d)) => reg::add_args(k, name, ty, d),
                None => reg::delete_args(k, name),
            }).collect();
            if t.admin {
                admin_cmds.extend(cmds);
            } else {
                for c in &cmds {
                    let refs: Vec<&str> = c.iter().map(String::as_str).collect();
                    if let Err(e) = reg::run(&refs) {
                        lerror!("Undo {}: {e}", t.title);
                    }
                }
            }
            if t.id == "mouse_accel_off" {
                reg::apply_mouse_now();
            }
            n += 1;
            restart |= t.restart;
        }
        if !admin_cmds.is_empty() {
            reg::run_elevated(&admin_cmds)?;
        }
        let _ = std::fs::remove_file(data("pc_tweaks_backup.json"));
        linfo!("Undid {n} PC optimizations");
        Ok((n, restart))
    }
}

/// Restart Windows in 15 s (can be cancelled with `cancel_restart`).
pub fn restart_pc() -> Result<(), String> {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        std::process::Command::new("shutdown")
            .args(["/r", "/t", "15", "/c", "Strecher: restarting to finish gaming optimizations"])
            .creation_flags(0x0800_0000)
            .status()
            .map_err(|e| e.to_string())?;
        linfo!("Restart scheduled in 15 seconds");
        return Ok(());
    }
    #[cfg(not(windows))]
    Err("Restart from Strecher is for Windows".into())
}

pub fn cancel_restart() {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        let _ = std::process::Command::new("shutdown").arg("/a").creation_flags(0x0800_0000).status();
        linfo!("Restart cancelled");
    }
}

// ---------------------------------------------------------------- temp files
/// Deletes files older than `max_age` under `dir` (skips anything in use). Returns bytes freed.
pub fn clean_dir(dir: &Path, max_age: Duration) -> u64 {
    let mut freed = 0;
    let Ok(rd) = std::fs::read_dir(dir) else { return 0 };
    for e in rd.flatten() {
        let p = e.path();
        let Ok(md) = std::fs::symlink_metadata(&p) else { continue };
        if md.file_type().is_symlink() {
            continue; // never follow links out of the temp folder
        }
        let old = md.modified().ok().and_then(|m| m.elapsed().ok()).map(|a| a >= max_age).unwrap_or(false);
        if md.is_dir() {
            freed += clean_dir(&p, max_age);
            let _ = std::fs::remove_dir(&p); // only succeeds when empty
        } else if old && std::fs::remove_file(&p).is_ok() {
            freed += md.len();
        }
    }
    freed
}

pub fn clean_temp() -> u64 {
    let freed = clean_dir(&std::env::temp_dir(), Duration::from_secs(24 * 3600));
    linfo!("Cleaned temporary files: {:.1} MB freed", freed as f64 / 1e6);
    freed
}

// ---------------------------------------------------------------- background apps
#[derive(Clone, Debug)]
pub struct AppUse {
    #[allow(dead_code)]
    pub pid: u32,
    pub name: String,
    pub mem_mb: f64,
    pub cpu: f32,
}

const KEEP: &[&str] = &[
    "system", "registry", "smss", "csrss", "wininit", "winlogon", "services", "lsass", "svchost", "dwm", "explorer",
    "fontdrvhost", "memory compression", "msmpeng", "securityhealthservice", "audiodg", "ctfmon", "sihost", "taskhostw",
    "runtimebroker", "searchhost", "startmenuexperiencehost", "textinputhost", "conhost", "strecher", "steam", "steamwebhelper",
    "easyanticheat", "beservice", "vgc", "systemd", "xorg", "xwayland", "gnome-shell", "kwin", "init",
];

/// The heaviest apps right now (takes about half a second to measure CPU).
pub fn heavy_apps(game_exes: &[String]) -> Vec<AppUse> {
    use sysinfo::{ProcessRefreshKind, ProcessesToUpdate, System};
    let mut sys = System::new();
    let kind = ProcessRefreshKind::new().with_cpu().with_memory();
    sys.refresh_processes_specifics(ProcessesToUpdate::All, true, kind);
    std::thread::sleep(Duration::from_millis(500));
    sys.refresh_processes_specifics(ProcessesToUpdate::All, true, kind);
    let cores = sys.cpus().len().max(1) as f32;
    let mut by_name: BTreeMap<String, AppUse> = BTreeMap::new();
    for (pid, p) in sys.processes() {
        if p.thread_kind().is_some() {
            continue; // Linux lists threads too; only real apps count
        }
        let name = p.name().to_string_lossy().to_string();
        let base = name.to_lowercase().trim_end_matches(".exe").to_string();
        if KEEP.iter().any(|k| base == *k) || crate::focus::matches(&name, game_exes) || pid.as_u32() == std::process::id() {
            continue;
        }
        let e = by_name.entry(base.clone()).or_insert(AppUse { pid: pid.as_u32(), name: name.clone(), mem_mb: 0.0, cpu: 0.0 });
        e.mem_mb += p.memory() as f64 / 1_048_576.0;
        e.cpu += p.cpu_usage() / cores;
    }
    let mut v: Vec<AppUse> = by_name.into_values().filter(|a| a.mem_mb > 50.0 || a.cpu > 1.0).collect();
    v.sort_by(|a, b| (b.mem_mb + b.cpu as f64 * 40.0).total_cmp(&(a.mem_mb + a.cpu as f64 * 40.0)));
    v.truncate(8);
    v
}

/// Asks every copy of an app to close (like clicking its X, so it can save first).
pub fn close_app(name: &str) {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        let _ = std::process::Command::new("taskkill").args(["/IM", name]).creation_flags(0x0800_0000).status();
    }
    #[cfg(not(windows))]
    {
        use sysinfo::{ProcessRefreshKind, ProcessesToUpdate, Signal, System};
        let mut sys = System::new();
        sys.refresh_processes_specifics(ProcessesToUpdate::All, true, ProcessRefreshKind::new());
        for p in sys.processes().values().filter(|p| p.name().to_string_lossy() == name) {
            let _ = p.kill_with(Signal::Term);
        }
    }
    linfo!("Asked {name} to close");
}

/// The AC setting index from `powercfg /query` output (second-to-last 0x number; the last is DC).
pub fn parse_ac_index(out: &str) -> Option<u32> {
    let hex: Vec<u32> = out.split_whitespace().filter_map(|w| w.strip_prefix("0x")).filter_map(|h| u32::from_str_radix(h, 16).ok()).collect();
    (hex.len() >= 2).then(|| hex[hex.len() - 2])
}

// ---------------------------------------------------------------- while gaming
#[derive(Clone, Debug, Default)]
pub struct BoostStatus {
    pub active: bool,
    pub power: String,
    pub priority: String,
    pub cpu: String,
}

#[derive(Serialize, Deserialize, Default)]
struct BoostSaved {
    scheme: Option<String>,
    /// (plan GUID, min processor state %, boost mode) before full CPU boost
    #[serde(default)]
    cpu: Option<(String, u32, u32)>,
}

/// The running booster, for the UI.
pub static BOOST: std::sync::OnceLock<Arc<Boost>> = std::sync::OnceLock::new();

pub struct Boost {
    res: Arc<Engine>,
    status: Mutex<BoostStatus>,
    saved_scheme: Mutex<Option<String>>,
    boosted_pid: Mutex<Option<u32>>,
    saved_cpu: Mutex<Option<(String, u32, u32)>>,
    stop: AtomicBool,
}

#[cfg(windows)]
mod win {
    use std::os::windows::process::CommandExt;
    use std::process::Command;

    pub fn active_scheme() -> Option<String> {
        let out = Command::new("powercfg").arg("/getactivescheme").creation_flags(0x0800_0000).output().ok()?;
        let s = String::from_utf8_lossy(&out.stdout);
        s.split_whitespace().find(|w| w.len() == 36 && w.matches('-').count() == 4).map(String::from)
    }

    /// AC value of a processor power setting (e.g. PROCTHROTTLEMIN, PERFBOOSTMODE) in a plan.
    /// The output is localized, so take the AC index: the second-to-last hex number printed.
    pub fn cpu_value(scheme: &str, setting: &str) -> Option<u32> {
        let out = Command::new("powercfg").args(["/query", scheme, "SUB_PROCESSOR", setting]).creation_flags(0x0800_0000).output().ok()?;
        super::parse_ac_index(&String::from_utf8_lossy(&out.stdout))
    }

    pub fn set_cpu_value(scheme: &str, setting: &str, v: u32) -> bool {
        Command::new("powercfg").args(["/setacvalueindex", scheme, "SUB_PROCESSOR", setting, &v.to_string()]).creation_flags(0x0800_0000).status().map(|s| s.success()).unwrap_or(false)
    }

    pub fn set_scheme(guid: &str) -> bool {
        Command::new("powercfg").args(["/setactive", guid]).creation_flags(0x0800_0000).status().map(|s| s.success()).unwrap_or(false)
    }

    #[link(name = "kernel32")]
    extern "system" {
        fn OpenProcess(access: u32, inherit: i32, pid: u32) -> isize;
        fn SetPriorityClass(h: isize, class: u32) -> i32;
        fn CloseHandle(h: isize) -> i32;
    }

    /// High = 0x80, Normal = 0x20. Returns false if Windows (or the game's anti-cheat) refuses.
    pub fn set_priority(pid: u32, class: u32) -> bool {
        unsafe {
            let h = OpenProcess(0x0200, 0, pid); // PROCESS_SET_INFORMATION
            if h == 0 {
                return false;
            }
            let ok = SetPriorityClass(h, class) != 0;
            CloseHandle(h);
            ok
        }
    }
}

impl Boost {
    pub fn new(res: Arc<Engine>) -> Arc<Boost> {
        Arc::new(Boost { res, status: Mutex::new(BoostStatus::default()), saved_scheme: Mutex::new(None), boosted_pid: Mutex::new(None), saved_cpu: Mutex::new(None), stop: AtomicBool::new(false) })
    }

    pub fn status(&self) -> BoostStatus {
        self.status.lock().unwrap().clone()
    }

    /// A crash while boosted: put the power plan back.
    pub fn recover(&self) {
        let saved: Option<BoostSaved> = std::fs::read_to_string(data("power_plan_backup.json")).ok().and_then(|s| serde_json::from_str(&s).ok());
        if let Some(b) = saved {
            #[cfg(windows)]
            if let Some((plan, min, boost)) = &b.cpu {
                lwarn!("A previous run left full CPU boost on; putting your CPU settings back.");
                win::set_cpu_value(plan, "PROCTHROTTLEMIN", *min);
                win::set_cpu_value(plan, "PERFBOOSTMODE", *boost);
                win::set_scheme(plan);
            }
            if let Some(_g) = &b.scheme {
                lwarn!("A previous run left the High performance power plan on; putting your plan back.");
                #[cfg(windows)]
                win::set_scheme(_g);
            }
            let _ = &b;
        }
        let _ = std::fs::remove_file(data("power_plan_backup.json"));
    }

    fn tick(&self) {
        let cfg = self.res.cfg.lock().unwrap().clone();
        let st = self.res.status();
        let gaming = match cfg.mode {
            crate::config::ApplyMode::Auto => st.game_focused,
            crate::config::ApplyMode::Running => st.game_running,
            crate::config::ApplyMode::Manual => st.game_focused,
        };
        let want = gaming && (cfg.perf_power || cfg.perf_priority || cfg.perf_cpu);
        let was = self.status.lock().unwrap().active;
        if want && !was {
            self.start_boost(cfg.perf_power, cfg.perf_priority, cfg.perf_cpu);
        } else if !want && was {
            self.end_boost();
        }
    }

    fn write_backup(&self) {
        let b = BoostSaved { scheme: self.saved_scheme.lock().unwrap().clone(), cpu: self.saved_cpu.lock().unwrap().clone() };
        if b.scheme.is_none() && b.cpu.is_none() {
            let _ = std::fs::remove_file(data("power_plan_backup.json"));
        } else {
            let _ = std::fs::write(data("power_plan_backup.json"), serde_json::to_string(&b).unwrap_or_default());
        }
    }

    fn start_boost(&self, power: bool, priority: bool, cpu: bool) {
        let mut s = BoostStatus { active: true, ..Default::default() };
        #[cfg(windows)]
        {
            const HIGH_PERFORMANCE: &str = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c";
            if power {
                match win::active_scheme() {
                    Some(cur) if cur.eq_ignore_ascii_case(HIGH_PERFORMANCE) => s.power = "Already on High performance".into(),
                    Some(cur) => {
                        *self.saved_scheme.lock().unwrap() = Some(cur.clone());
                        self.write_backup(); // saved BEFORE changing, for crash recovery
                        if win::set_scheme(HIGH_PERFORMANCE) {
                            s.power = "High performance".into();
                        } else {
                            *self.saved_scheme.lock().unwrap() = None;
                            self.write_backup();
                            s.power = "High performance plan isn't available on this PC".into();
                        }
                    }
                    None => s.power = "Couldn't read the power plan".into(),
                }
            }
            if cpu {
                // Full boost: CPU never parks at low speed (min 100%) and boosts eagerly (Aggressive = 2).
                match (win::active_scheme(), ) {
                    (Some(plan),) => {
                        let min = win::cpu_value(&plan, "PROCTHROTTLEMIN");
                        let boost = win::cpu_value(&plan, "PERFBOOSTMODE");
                        match (min, boost) {
                            (Some(m), Some(b)) if m == 100 && b == 2 => s.cpu = "Already at full boost".into(),
                            (Some(m), Some(b)) => {
                                *self.saved_cpu.lock().unwrap() = Some((plan.clone(), m, b));
                                self.write_backup();
                                let ok = win::set_cpu_value(&plan, "PROCTHROTTLEMIN", 100) & win::set_cpu_value(&plan, "PERFBOOSTMODE", 2);
                                win::set_scheme(&plan); // re-activate so the new values take effect
                                s.cpu = if ok { "Full boost".into() } else { "Windows refused the CPU setting".into() };
                            }
                            _ => s.cpu = "Couldn't read the CPU power settings".into(),
                        }
                    }
                    _ => s.cpu = "Couldn't read the power plan".into(),
                }
            }
            if priority {
                let pid = crate::focus::foreground_pid();
                if pid != 0 && win::set_priority(pid, 0x80) {
                    *self.boosted_pid.lock().unwrap() = Some(pid);
                    s.priority = "High".into();
                } else {
                    s.priority = "Not allowed by this game".into();
                }
            }
        }
        #[cfg(not(windows))]
        {
            let _ = (power, priority, cpu);
            s.power = "Windows only".into();
            s.cpu = "Windows only".into();
            s.priority = "Windows only".into();
        }
        let show = |v: &String| if v.is_empty() { "off".to_string() } else { v.clone() };
        linfo!("Gaming boost on (power: {}, CPU: {}, priority: {})", show(&s.power), show(&s.cpu), show(&s.priority));
        *self.status.lock().unwrap() = s;
    }

    fn end_boost(&self) {
        #[cfg(windows)]
        {
            // CPU values first (on the plan they were changed in), then the plan itself.
            if let Some((plan, min, boost)) = self.saved_cpu.lock().unwrap().take() {
                win::set_cpu_value(&plan, "PROCTHROTTLEMIN", min);
                win::set_cpu_value(&plan, "PERFBOOSTMODE", boost);
                win::set_scheme(&plan);
            }
            if let Some(g) = self.saved_scheme.lock().unwrap().take() {
                win::set_scheme(&g);
            }
            if let Some(pid) = self.boosted_pid.lock().unwrap().take() {
                win::set_priority(pid, 0x20);
            }
        }
        let _ = std::fs::remove_file(data("power_plan_backup.json"));
        *self.status.lock().unwrap() = BoostStatus::default();
        linfo!("Gaming boost off; power plan and priority back to normal");
    }

    pub fn start(self: &Arc<Self>) {
        let me = Arc::clone(self);
        std::thread::Builder::new()
            .name("perf-boost".into())
            .spawn(move || {
                while !me.stop.load(Ordering::Relaxed) {
                    me.tick();
                    std::thread::sleep(Duration::from_millis(1000));
                }
            })
            .expect("spawn perf");
    }

    pub fn shutdown(&self) {
        self.stop.store(true, Ordering::Relaxed);
        if self.status.lock().unwrap().active {
            self.end_boost();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_ac_index_from_any_language() {
        let en = "    Current AC Power Setting Index: 0x00000005\r\n    Current DC Power Setting Index: 0x00000001\r\n";
        assert_eq!(parse_ac_index(en), Some(5));
        let de = "Possible Settings: 0x00000000 ... \n Index der aktuellen Wechselstromeinstellung: 0x00000064\n Index der aktuellen Gleichstromeinstellung: 0x00000005";
        assert_eq!(parse_ac_index(de), Some(100));
    }

    #[test]
    fn pair_merge_keeps_other_settings() {
        assert_eq!(merge_pair("", "SwapEffectUpgradeEnable", "1"), "SwapEffectUpgradeEnable=1;");
        assert_eq!(merge_pair("VRROptimizeEnable=0;SwapEffectUpgradeEnable=0;", "SwapEffectUpgradeEnable", "1"), "VRROptimizeEnable=0;SwapEffectUpgradeEnable=1;");
    }

    #[test]
    fn parses_reg_output() {
        let out = "\r\nHKEY_CURRENT_USER\\Control Panel\\Mouse\r\n    MouseSpeed    REG_SZ    1\r\n\r\n";
        assert_eq!(parse_reg_query(out, "MouseSpeed"), Some(("REG_SZ".into(), "1".into())));
        let dw = "    HwSchMode    REG_DWORD    0x2\r\n";
        assert_eq!(parse_reg_query(dw, "HwSchMode"), Some(("REG_DWORD".into(), "0x2".into())));
        let e = Entry { key: "", name: "HwSchMode", val: Val::Dword(2) };
        assert!(entry_ok(&e, &parse_reg_query(dw, "HwSchMode")));
        let sz = "    DirectXUserGlobalSettings    REG_SZ    VRROptimizeEnable=0;SwapEffectUpgradeEnable=1;\r\n";
        let e = Entry { key: "", name: "DirectXUserGlobalSettings", val: Val::SzPair("SwapEffectUpgradeEnable", "1") };
        assert!(entry_ok(&e, &parse_reg_query(sz, "DirectXUserGlobalSettings")));
    }

    #[test]
    fn temp_cleaner_only_removes_old_files() {
        let dir = std::env::temp_dir().join(format!("strecher-clean-test-{}", std::process::id()));
        std::fs::create_dir_all(dir.join("sub")).unwrap();
        std::fs::write(dir.join("new.txt"), b"keep me").unwrap();
        std::fs::write(dir.join("sub/new2.txt"), b"keep me too").unwrap();
        assert_eq!(clean_dir(&dir, Duration::from_secs(3600)), 0, "recent files stay");
        assert!(dir.join("new.txt").exists() && dir.join("sub/new2.txt").exists());
        let freed = clean_dir(&dir, Duration::from_secs(0));
        assert!(freed >= 18, "old files go: {freed}");
        assert!(!dir.join("sub").exists(), "emptied folders go");
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn lists_some_apps() {
        let apps = heavy_apps(&[]);
        assert!(apps.len() <= 8);
    }
}
