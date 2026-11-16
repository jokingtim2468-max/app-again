//! Applies and reverts the stretched resolution, and in Auto mode watches the focused window.
//! Every changed monitor is written to a state file before the change, so after a crash the
//! next launch puts the monitors back.
use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use crate::config::{ApplyMode, Config};
use crate::display::{Backend, Mode, Monitor};
use crate::{focus, ldebug, lerror, linfo, lwarn};

#[derive(Default, Clone)]
pub struct Status {
    pub monitors: Vec<Monitor>,
    pub applied: BTreeMap<String, Mode>,
    pub last_error: String,
    pub focused_exe: String,
    pub game_focused: bool,
    /// The active profile's game is running (checked every ~2 s)
    pub game_running: bool,
    /// Known games running right now (for auto-detect in the UI)
    pub detected: Vec<&'static str>,
}

pub struct Engine {
    backend: Mutex<Box<dyn Backend>>,
    status: Mutex<Status>,
    pub cfg: Arc<Mutex<Config>>,
    state_file: PathBuf,
    stop: AtomicBool,
    lost_since: Mutex<Option<Instant>>,
    notify: Mutex<Option<Box<dyn Fn() + Send>>>,
    /// Bumped when the engine changes the settings itself (profile switch), so the UI reloads them.
    cfg_version: AtomicU64,
    #[allow(dead_code)]
    pub backend_name: &'static str,
    pub backend_note: String,
}

impl Engine {
    pub fn new(backend: Box<dyn Backend>, cfg: Arc<Mutex<Config>>, state_file: PathBuf) -> Arc<Engine> {
        Arc::new(Engine {
            backend_name: backend.name(),
            backend_note: backend.note(),
            backend: Mutex::new(backend),
            status: Mutex::new(Status::default()),
            cfg,
            state_file,
            stop: AtomicBool::new(false),
            lost_since: Mutex::new(None),
            notify: Mutex::new(None),
            cfg_version: AtomicU64::new(0),
        })
    }

    /// Called whenever something the UI shows has changed (used to wake the UI).
    pub fn set_notify(&self, f: Box<dyn Fn() + Send>) {
        *self.notify.lock().unwrap() = Some(f);
    }

    fn changed(&self) {
        if let Some(f) = self.notify.lock().unwrap().as_ref() {
            f();
        }
    }

    pub fn status(&self) -> Status {
        self.status.lock().unwrap().clone()
    }

    pub fn is_applied(&self) -> bool {
        !self.status.lock().unwrap().applied.is_empty()
    }

    pub fn refresh_monitors(&self) {
        let list = self.backend.lock().unwrap().list();
        let mut st = self.status.lock().unwrap();
        match list {
            Ok(m) => {
                let desc: Vec<String> = m.iter().map(|m| format!("{} {} (saved {})", m.name, m.current, m.native)).collect();
                linfo!("Monitors: {}", if desc.is_empty() { "none".into() } else { desc.join("; ") });
                st.monitors = m;
            }
            Err(e) => {
                lerror!("Could not list monitors: {e}");
                st.monitors.clear();
            }
        }
        drop(st);
        self.changed();
    }

    pub fn targets(&self, cfg: &Config) -> Vec<Monitor> {
        let st = self.status.lock().unwrap();
        let chosen: Vec<Monitor> = st.monitors.iter().filter(|m| cfg.monitors.contains(&m.id)).cloned().collect();
        if chosen.is_empty() {
            st.monitors.iter().filter(|m| m.primary).take(1).cloned().collect()
        } else {
            chosen
        }
    }

    fn save_state(&self, applied: &BTreeMap<String, Mode>) {
        if applied.is_empty() {
            let _ = std::fs::remove_file(&self.state_file);
        } else if let Ok(s) = serde_json::to_string(applied) {
            let _ = std::fs::write(&self.state_file, s);
        }
    }

    /// Puts back monitors a crashed run left changed. Returns true if anything was restored.
    pub fn recover(&self) -> bool {
        let Ok(text) = std::fs::read_to_string(&self.state_file) else { return false };
        let data: BTreeMap<String, Mode> = serde_json::from_str(&text).unwrap_or_default();
        let mut be = self.backend.lock().unwrap();
        for (id, native) in &data {
            match be.revert(id, Some(*native)) {
                Ok(()) => lwarn!("Restored {id} after an unclean exit"),
                Err(e) => lerror!("Could not restore {id}: {e}"),
            }
        }
        let _ = std::fs::remove_file(&self.state_file);
        !data.is_empty()
    }

    pub fn apply(&self) -> bool {
        let cfg = self.cfg.lock().unwrap().clone();
        let mode = Mode { width: cfg.width, height: cfg.height, refresh: cfg.refresh };
        let targets = self.targets(&cfg);
        let mut be = self.backend.lock().unwrap(); // serialises apply/revert
        let mut errors = Vec::new();
        for mon in targets {
            let mut applied = self.status.lock().unwrap().applied.clone();
            if applied.contains_key(&mon.id) {
                continue;
            }
            applied.insert(mon.id.clone(), mon.native);
            self.save_state(&applied); // written BEFORE the change, for crash recovery
            match be.apply(&mon, mode, cfg.scaling) {
                Ok(()) => {
                    linfo!("Applied {mode} ({:?}) to {}", cfg.scaling, mon.name);
                    self.status.lock().unwrap().applied = applied;
                }
                Err(e) => {
                    lerror!("Apply failed: {e}");
                    errors.push(e);
                    self.save_state(&self.status.lock().unwrap().applied);
                }
            }
        }
        drop(be);
        if errors.is_empty() && self.targets(&cfg).is_empty() {
            errors.push("No monitor found to change.".into());
        }
        self.status.lock().unwrap().last_error = errors.join("  ");
        self.changed();
        errors.is_empty()
    }

    pub fn revert(&self) -> bool {
        let mut be = self.backend.lock().unwrap();
        let applied = self.status.lock().unwrap().applied.clone();
        let mut errors = Vec::new();
        for (id, native) in applied {
            match be.revert(&id, Some(native)) {
                Ok(()) => {
                    linfo!("Reverted {id}");
                    self.status.lock().unwrap().applied.remove(&id);
                }
                Err(e) => {
                    lerror!("Revert failed: {e}");
                    errors.push(e);
                }
            }
        }
        drop(be);
        let mut st = self.status.lock().unwrap();
        self.save_state(&st.applied);
        st.last_error = errors.join("  ");
        drop(st);
        self.changed();
        errors.is_empty()
    }

    #[cfg_attr(not(windows), allow(dead_code))]
    pub fn toggle(&self) {
        if self.is_applied() {
            self.revert();
        } else {
            self.apply();
        }
    }

    /// One watcher step, given the focused program's name.
    pub fn cfg_version(&self) -> u64 {
        self.cfg_version.load(Ordering::Relaxed)
    }

    /// If another profile's game just came into focus, make that profile active.
    fn switch_profile_for(&self, exe: &str) {
        let mut cfg = self.cfg.lock().unwrap();
        if !cfg.auto_profiles {
            return;
        }
        let Some(p) = cfg.profiles.iter().find(|p| p.name != cfg.active_profile && focus::matches(exe, &p.game_exes)).cloned() else {
            return;
        };
        cfg.sync_active();
        cfg.load_profile(&p);
        if !cfg!(test) {
            cfg.save();
        }
        drop(cfg);
        linfo!("Switched to profile \"{}\" ({exe} in focus)", p.name);
        self.cfg_version.fetch_add(1, Ordering::Relaxed);
        if self.is_applied() {
            self.revert(); // re-applied below with the new profile's settings
        }
        self.changed();
    }

    #[cfg(test)]
    pub fn tick(&self, exe: String) {
        self.tick_with(exe, None);
    }

    /// One watcher step. `procs` is the running-program list when it was refreshed this step.
    pub fn tick_with(&self, exe: String, procs: Option<&[String]>) {
        if !exe.is_empty() {
            self.switch_profile_for(&exe);
        }
        let cfg = self.cfg.lock().unwrap().clone();
        let focused = focus::matches(&exe, &cfg.game_exes);
        let running = {
            let mut st = self.status.lock().unwrap();
            let mut changed = st.focused_exe != exe || st.game_focused != focused;
            if let Some(p) = procs {
                let r = crate::games::is_running(p, &cfg.game_exes) || focused;
                let d = crate::games::detect(p);
                changed |= r != st.game_running || d != st.detected;
                st.game_running = r;
                st.detected = d;
            } else if focused && !st.game_running {
                st.game_running = true;
                changed = true;
            }
            if changed {
                ldebug!("Focused: {} (game focused: {focused}, running: {})", if exe.is_empty() { "-" } else { &exe }, st.game_running);
                st.focused_exe = exe.clone();
                st.game_focused = focused;
            }
            let r = st.game_running;
            drop(st);
            if changed {
                self.changed();
            }
            r
        };
        let want = match cfg.mode {
            ApplyMode::Auto => focused,
            ApplyMode::Running => running,
            ApplyMode::Manual => {
                *self.lost_since.lock().unwrap() = None;
                return;
            }
        };
        let mut lost = self.lost_since.lock().unwrap();
        if want {
            *lost = None;
            drop(lost);
            if !self.is_applied() {
                match cfg.mode {
                    ApplyMode::Running => linfo!("Game running, turning stretch on"),
                    _ => linfo!("Game in focus ({exe}), turning stretch on"),
                }
                self.apply();
            }
        } else if self.is_applied() {
            // Grace period, so a quick alt-tab (or a game restarting) doesn't flicker the monitor.
            let now = Instant::now();
            match *lost {
                None => *lost = Some(now),
                Some(t) if now.duration_since(t) >= Duration::from_millis(cfg.revert_delay_ms) => {
                    *lost = None;
                    drop(lost);
                    match cfg.mode {
                        ApplyMode::Running => linfo!("Game closed, turning stretch off"),
                        _ => linfo!("Game lost focus (now {}), turning stretch off", if exe.is_empty() { "desktop" } else { &exe }),
                    }
                    self.revert();
                }
                _ => {}
            }
        }
    }

    pub fn start_watcher(self: &Arc<Self>) {
        let me = Arc::clone(self);
        std::thread::Builder::new()
            .name("focus-watcher".into())
            .spawn(move || {
                linfo!("Focus watcher started");
                let mut n = 0u32;
                while !me.stop.load(Ordering::Relaxed) {
                    // The running-program list is only refreshed every 5th step (~2 s): cheap enough.
                    let procs = (n % 5 == 0).then(crate::games::running);
                    me.tick_with(focus::foreground_exe(), procs.as_deref());
                    n = n.wrapping_add(1);
                    std::thread::sleep(Duration::from_millis(400));
                }
            })
            .expect("spawn watcher");
    }

    pub fn shutdown(&self) {
        self.stop.store(true, Ordering::Relaxed);
        if self.is_applied() {
            linfo!("Closing: putting monitors back");
            self.revert();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config::Scaling;

    #[derive(Clone, Default)]
    struct Calls(Arc<Mutex<Vec<String>>>);

    struct Fake(Calls);
    impl Backend for Fake {
        fn name(&self) -> &'static str {
            "fake"
        }
        fn list(&mut self) -> Result<Vec<Monitor>, String> {
            let m = |id: &str, p, w, h| Monitor {
                id: id.into(), name: id.into(), primary: p,
                current: Mode { width: w, height: h, refresh: 60 }, native: Mode { width: w, height: h, refresh: 60 }, modes: vec![],
            };
            Ok(vec![m("A", true, 1920, 1080), m("B", false, 2560, 1440)])
        }
        fn apply(&mut self, mon: &Monitor, mode: Mode, s: Scaling) -> Result<(), String> {
            self.0 .0.lock().unwrap().push(format!("apply {} {}x{} {s:?}", mon.id, mode.width, mode.height));
            Ok(())
        }
        fn revert(&mut self, id: &str, _: Option<Mode>) -> Result<(), String> {
            self.0 .0.lock().unwrap().push(format!("revert {id}"));
            Ok(())
        }
    }

    fn make(cfg: Config, tag: &str) -> (Arc<Engine>, Calls) {
        let calls = Calls::default();
        let file = std::env::temp_dir().join(format!("strecher-test-{tag}-{}.json", std::process::id()));
        let _ = std::fs::remove_file(&file);
        let e = Engine::new(Box::new(Fake(calls.clone())), Arc::new(Mutex::new(cfg)), file);
        e.refresh_monitors();
        (e, calls)
    }

    fn log(c: &Calls) -> Vec<String> {
        c.0.lock().unwrap().clone()
    }

    #[test]
    fn primary_by_default() {
        let (e, c) = make(Config { mode: ApplyMode::Manual, ..Default::default() }, "primary");
        assert!(e.apply());
        assert_eq!(log(&c), vec!["apply A 1440x1080 Stretch"]);
        assert!(e.revert());
        assert!(!e.is_applied());
    }

    #[test]
    fn both_monitors() {
        let cfg = Config { mode: ApplyMode::Manual, monitors: vec!["A".into(), "B".into()], ..Default::default() };
        let (e, c) = make(cfg, "both");
        e.apply();
        assert_eq!(log(&c).len(), 2);
        e.revert();
        assert_eq!(log(&c).iter().filter(|l| l.starts_with("revert")).count(), 2);
    }

    #[test]
    fn auto_on_focus_then_off_after_delay() {
        let (e, c) = make(Config { revert_delay_ms: 50, ..Default::default() }, "auto");
        e.tick("RobRun-Win64-Shipping.exe".into());
        assert!(e.is_applied());
        e.tick("explorer.exe".into());
        assert!(e.is_applied(), "waits for the grace period");
        std::thread::sleep(Duration::from_millis(70));
        e.tick("explorer.exe".into());
        assert!(!e.is_applied());
        assert_eq!(log(&c).len(), 2);
    }

    #[test]
    fn quick_alt_tab_no_flicker() {
        let (e, c) = make(Config { revert_delay_ms: 500, ..Default::default() }, "alttab");
        e.tick("robrun.exe".into());
        e.tick("discord.exe".into());
        e.tick("robrun.exe".into());
        assert_eq!(log(&c), vec!["apply A 1440x1080 Stretch"]);
    }

    #[test]
    fn manual_ignores_focus() {
        let (e, c) = make(Config { mode: ApplyMode::Manual, ..Default::default() }, "manual");
        e.tick("robrun.exe".into());
        assert!(log(&c).is_empty());
    }

    #[test]
    fn auto_switches_profile_by_game() {
        let mut cfg = Config { revert_delay_ms: 50, ..Default::default() };
        cfg.ensure_profiles();
        let mut other = cfg.snapshot("Other");
        other.game_exes = vec!["othergame".into()];
        other.width = 1024;
        other.height = 768;
        cfg.profiles.push(other);
        let (e, c) = make(cfg, "profiles");
        e.tick("RobRun.exe".into());
        e.tick("OtherGame.exe".into());
        assert_eq!(e.cfg.lock().unwrap().active_profile, "Other");
        assert_eq!(e.cfg_version(), 1);
        assert_eq!(log(&c), vec!["apply A 1440x1080 Stretch", "revert A", "apply A 1024x768 Stretch"]);
    }

    #[test]
    fn running_mode_ignores_focus() {
        let (e, c) = make(Config { mode: ApplyMode::Running, revert_delay_ms: 50, ..Default::default() }, "running");
        let procs = |v: &[&str]| v.iter().map(|s| s.to_string()).collect::<Vec<_>>();
        e.tick_with("explorer.exe".into(), Some(&procs(&["explorer.exe", "robrun.exe"])));
        assert!(e.is_applied(), "on while the game runs, even unfocused");
        e.tick_with("discord.exe".into(), Some(&procs(&["explorer.exe"])));
        std::thread::sleep(Duration::from_millis(70));
        e.tick_with("discord.exe".into(), Some(&procs(&["explorer.exe"])));
        assert!(!e.is_applied(), "off once the game closes");
        assert_eq!(log(&c).len(), 2);
    }

    #[test]
    fn crash_recovery() {
        let (e, _) = make(Config { mode: ApplyMode::Manual, ..Default::default() }, "crash");
        e.apply();
        let file = e.state_file.clone();
        // A fresh engine on the same state file, as after a crash
        let calls = Calls::default();
        let e2 = Engine::new(Box::new(Fake(calls.clone())), Arc::new(Mutex::new(Config::default())), file);
        assert!(e2.recover());
        assert_eq!(log(&calls), vec!["revert A"]);
        assert!(!e2.recover());
    }
}
