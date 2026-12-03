#![cfg_attr(windows, windows_subsystem = "windows")]

mod offline;
mod updater;

use roulette_tracker::{predict, recog, stats, util, video_import};

use eframe::egui::{self, Color32, RichText, Vec2};
use recog::{Detector, Fingerprint, Templates};
use stats::{Spin, Verdict};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
use updater::UpdateState;
use util::{log, Region, Settings};

const LOGO: &[u8] = include_bytes!("../assets/icon-256.png");
const GOLD: Color32 = Color32::from_rgb(201, 162, 39);
const EMERALD: Color32 = Color32::from_rgb(22, 163, 74);
const RED: Color32 = Color32::from_rgb(200, 30, 45);
const BLACK: Color32 = Color32::from_rgb(30, 30, 36);
const PANEL: Color32 = Color32::from_rgb(20, 24, 30);

fn main() -> eframe::Result {
    if offline::run_cli() {
        return Ok(());
    }
    std::panic::set_hook(Box::new(|info| {
        log(&format!("CRASH {info}"));
    }));

    let lock_path = util::data_dir().join("app.lock");
    let lock_file = std::fs::OpenOptions::new().create(true).truncate(false).write(true).open(&lock_path).ok();
    if let Some(f) = &lock_file {
        if f.try_lock().is_err() {
            let _ = std::fs::write(util::data_dir().join("show.flag"), b"1");
            log("Second launch: asked the running window to come to the front");
            return Ok(());
        }
    }

    log(&format!("Start v{} branch {} on {} {}", updater::VERSION, updater::BRANCH, std::env::consts::OS, std::env::consts::ARCH));

    let icon = image::load_from_memory(LOGO).ok().map(|i| {
        let i = i.to_rgba8();
        egui::IconData { width: i.width(), height: i.height(), rgba: i.into_raw() }
    });
    let mut viewport = egui::ViewportBuilder::default()
        .with_title("Roulette Tracker")
        .with_inner_size([460.0, 330.0])
        .with_decorations(false)
        .with_resizable(false);
    if let Some(icon) = icon {
        viewport = viewport.with_icon(icon);
    }
    let options = eframe::NativeOptions { viewport, centered: true, ..Default::default() };
    let res = eframe::run_native("Roulette Tracker", options, Box::new(|cc| Ok(Box::new(App::new(cc)))));
    drop(lock_file);
    log("Exit");
    res
}

// ---------------- screen watcher ----------------

type Thumb = (usize, usize, Vec<u8>);

/// How often the background watcher looks at the area. Cheap: only the small area is captured.
const CHECK_EVERY: Duration = Duration::from_millis(150);

/// After a result is recorded, screens seen within this time (winners list, board clearing)
/// belong to the same round and are skipped. Rob Run rounds take about 10-15 s.
/// Height of the two top panels on the Tracker tab, fixed so the number grid stays put.
const PANEL_H: f32 = 290.0;

const ROUND_QUIET: Duration = Duration::from_secs(6);

struct Seen {
    fp: Fingerprint,
    thumb: Thumb,
    at: Instant,
    /// Seconds into an imported video (None for the live screen).
    video_t: Option<f64>,
}

#[derive(Default)]
struct Watch {
    watching: bool,
    monitor: usize,
    region: Region,
    require_badge: bool,
    preview: Option<Thumb>,
    events: Vec<Seen>,
    ignored: u32,
    error: Option<String>,
}

fn spawn_watcher(shared: Arc<Mutex<Watch>>, ctx: egui::Context) {
    std::thread::spawn(move || {
        let mut det = Detector::default();
        loop {
            let (watching, mon, reg, require_badge) = {
                let w = shared.lock().unwrap();
                (w.watching, w.monitor, w.region, w.require_badge)
            };
            if !watching {
                det = Detector::default();
                std::thread::sleep(Duration::from_millis(200));
                continue;
            }
            match capture_region(mon, reg) {
                Ok((w, h, px)) => {
                    let ev = det.feed(recog::fingerprint(&px, w, h));
                    let mut s = shared.lock().unwrap();
                    if let Some(fp) = ev {
                        if !require_badge || recog::looks_like_result(&px, w, h) {
                            s.events.push(Seen { fp, thumb: (w, h, px.clone()), at: Instant::now(), video_t: None });
                        } else {
                            s.ignored += 1;
                        }
                    }
                    s.preview = Some((w, h, px));
                    s.error = None;
                }
                Err(e) => {
                    let mut s = shared.lock().unwrap();
                    if s.error.is_none() {
                        log(&format!("ERROR screen capture: {e}"));
                    }
                    s.error = Some(e);
                }
            }
            ctx.request_repaint();
            std::thread::sleep(CHECK_EVERY);
        }
    });
}

fn monitors() -> Vec<xcap::Monitor> {
    xcap::Monitor::all().unwrap_or_default()
}

fn capture_region(mon: usize, r: Region) -> Result<(usize, usize, Vec<u8>), String> {
    let mons = monitors();
    let m = mons.get(mon).or(mons.first()).ok_or("No screen found")?;
    let (mw, mh) = (m.width().unwrap_or(0), m.height().unwrap_or(0));
    if r.w == 0 || r.h == 0 || r.x + r.w > mw || r.y + r.h > mh {
        return Err(format!("The watch area is outside the screen ({mw}x{mh}). Pick the area again."));
    }
    let img = m.capture_region(r.x, r.y, r.w, r.h).map_err(|e| format!("Could not capture the screen: {e}"))?;
    Ok((img.width() as usize, img.height() as usize, img.into_raw()))
}

fn capture_full(mon: usize) -> Result<(usize, usize, Vec<u8>), String> {
    let mons = monitors();
    let m = mons.get(mon).or(mons.first()).ok_or("No screen found")?;
    let img = m.capture_image().map_err(|e| format!("Could not capture the screen: {e}"))?;
    Ok((img.width() as usize, img.height() as usize, img.into_raw()))
}

// ---------------- app ----------------

#[derive(PartialEq, Clone, Copy)]
enum Tab {
    Tracker,
    Video,
    Stats,
    Settings,
}

struct Picker {
    tex: egui::TextureHandle,
    size: (usize, usize),
    drag_start: Option<egui::Pos2>,
    rect: Option<egui::Rect>,
}

/// A game algorithm the app has seen lock in, saved so it is recognised the moment it returns.
#[derive(Clone, Debug, serde::Serialize, serde::Deserialize, Default)]
#[serde(default)]
struct Profile {
    name: String,
    signature: String,
    kind: String,
    created: String,
}

/// Recent spins a profile is checked against, and how many it must get right to be active.
const PROFILE_WINDOW: usize = 6;
const PROFILE_MIN_HITS: usize = 3;

/// State of the Import video tab.
struct VideoUi {
    job: Arc<Mutex<video_import::Job>>,
    path: String,
    info: Option<(f64, u32, u32)>,
    frame: Option<egui::TextureHandle>,
    region: Region,
    drag_from: Option<egui::Pos2>,
    speed: f64,
    base: Instant,
    taken: usize,
    error: Option<String>,
    recent: Option<Vec<video_import::Recording>>,
}

impl Default for VideoUi {
    fn default() -> Self {
        VideoUi {
            job: Arc::new(Mutex::new(video_import::Job::default())),
            path: String::new(),
            info: None,
            frame: None,
            region: Region::default(),
            drag_from: None,
            speed: 1.0,
            base: Instant::now(),
            taken: 0,
            error: None,
            recent: None,
        }
    }
}

struct App {
    loading: Option<(Instant, usize)>,
    logo: egui::TextureHandle,
    tab: Tab,
    settings: Settings,
    history: Vec<Spin>,
    templates: Templates,
    guess: Vec<u8>,
    pred: predict::Prediction,
    new_lobby: String,
    pending: std::collections::VecDeque<Seen>,
    pending_tex: Option<egui::TextureHandle>,
    quiet_until: Option<Instant>,
    video: VideoUi,
    profiles: Vec<Profile>,
    /// Index into `profiles` with (hits, tries) over the recent spins.
    active_profile: Option<(usize, usize, usize)>,
    asked: bool,
    last_seen: Option<String>,
    watch: Arc<Mutex<Watch>>,
    preview_tex: Option<egui::TextureHandle>,
    picker: Option<Picker>,
    update: Arc<Mutex<UpdateState>>,
    config_name: String,
    confirm_clear: bool,
    rebinding: Option<u8>,
    last_flag_check: Instant,
    recenter: u8,
    /// Spins in `history` before this app session started, for the "this session" total.
    session_start: usize,
}

const STAGES: [&str; 5] = [
    "Loading settings",
    "Loading spin history",
    "Loading learned numbers",
    "Checking screen access",
    "Checking for updates",
];

impl App {
    fn new(cc: &eframe::CreationContext) -> Self {
        let mut visuals = egui::Visuals::dark();
        visuals.panel_fill = PANEL;
        visuals.selection.bg_fill = EMERALD;
        cc.egui_ctx.set_visuals(visuals);
        let img = image::load_from_memory(LOGO).unwrap().to_rgba8();
        let logo = cc.egui_ctx.load_texture(
            "logo",
            egui::ColorImage::from_rgba_unmultiplied([img.width() as usize, img.height() as usize], &img),
            egui::TextureOptions::LINEAR,
        );
        let watch = Arc::new(Mutex::new(Watch::default()));
        spawn_watcher(watch.clone(), cc.egui_ctx.clone());
        App {
            loading: Some((Instant::now(), 0)),
            logo,
            tab: Tab::Tracker,
            settings: Settings::default(),
            history: Vec::new(),
            templates: Templates::default(),
            guess: Vec::new(),
            pred: predict::run(&[]),
            new_lobby: String::new(),
            pending: Default::default(),
            pending_tex: None,
            quiet_until: None,
            video: VideoUi::default(),
            profiles: Vec::new(),
            active_profile: None,
            asked: false,
            last_seen: None,
            watch,
            preview_tex: None,
            picker: None,
            update: Arc::new(Mutex::new(UpdateState::Idle)),
            config_name: String::new(),
            confirm_clear: false,
            rebinding: None,
            last_flag_check: Instant::now(),
            recenter: 0,
            session_start: 0,
        }
    }

    fn history_path() -> std::path::PathBuf {
        util::data_dir().join("history.json")
    }
    fn templates_path() -> std::path::PathBuf {
        util::data_dir().join("templates.json")
    }

    fn save_data(&self) {
        if let Err(e) = util::save_json(&Self::history_path(), &self.history) {
            log(&format!("ERROR could not save history: {e}"));
        }
        if let Err(e) = util::save_json(&Self::templates_path(), &self.templates) {
            log(&format!("ERROR could not save learned numbers: {e}"));
        }
    }

    fn run_stage(&mut self, stage: usize, ctx: &egui::Context) {
        match stage {
            0 => {
                util::macos_first_run_shortcut();
                self.settings = Settings::load();
                if !stats::CHIPS.contains(&self.settings.chip_value) {
                    let v = self.settings.chip_value;
                    self.settings.chip_value = stats::CHIPS.into_iter().min_by(|a, b| (a - v).abs().total_cmp(&(b - v).abs())).unwrap_or(1_000.0);
                }
                if let Some(name) = self.settings.pinned_config.clone() {
                    let p = util::configs_dir().join(format!("{name}.json"));
                    if p.exists() {
                        let mut s: Settings = util::load_json(&p);
                        s.pinned_config = Some(name.clone());
                        self.settings = s;
                        log(&format!("Loaded pinned config '{name}'"));
                    }
                }
            }
            1 => {
                self.history = util::load_json(&Self::history_path());
                self.session_start = self.history.len();
            }
            2 => {
                self.templates = util::load_json(&Self::templates_path());
                self.profiles = util::load_json(&util::data_dir().join("profiles.json"));
            }
            3 => {
                let n = monitors().len();
                log(&format!("Screens found: {n}"));
            }
            _ => {
                if self.settings.check_updates {
                    updater::check(self.update.clone(), ctx.clone());
                }
                self.refresh();
                self.sync_watch();
                if self.settings.watch_on_start {
                    self.set_watching(true);
                }
                log(&format!("Loaded {} spins, {} learned numbers", self.history.len(), self.templates.known_numbers()));
            }
        }
    }

    fn sync_watch(&self) {
        let mut w = self.watch.lock().unwrap();
        w.monitor = self.settings.monitor;
        w.region = self.settings.region;
        w.require_badge = self.settings.require_badge;
    }

    fn watching(&self) -> bool {
        self.watch.lock().unwrap().watching
    }

    fn set_watching(&mut self, on: bool) {
        self.sync_watch();
        self.watch.lock().unwrap().watching = on;
        log(if on { "Started watching the screen" } else { "Stopped watching the screen" });
    }

    fn lobby_spins(&self) -> Vec<Spin> {
        self.history.iter().filter(|s| s.lobby == self.settings.lobby).cloned().collect()
    }

    fn lobbies(&self) -> Vec<String> {
        let mut v: Vec<String> = self.history.iter().map(|s| s.lobby.clone()).collect();
        v.push(self.settings.lobby.clone());
        v.sort();
        v.dedup();
        v
    }

    fn save_profiles(&self) {
        if let Err(e) = util::save_json(&util::data_dir().join("profiles.json"), &self.profiles) {
            log(&format!("ERROR could not save profiles: {e}"));
        }
    }

    fn refresh(&mut self) {
        let nums: Vec<u8> = self.lobby_spins().iter().map(|s| s.number).collect();
        let was = self.pred.calibrated;
        self.pred = predict::run(&nums);

        // Save a newly locked-in algorithm as a profile.
        if let (true, Some(sig), Some(best)) = (self.pred.calibrated, self.pred.signature.clone(), self.pred.best.clone()) {
            if !self.profiles.iter().any(|p| predict::same_algorithm(&p.signature, &sig)) {
                let name = format!("Profile {}", (b'A' + (self.profiles.len() % 26) as u8) as char);
                log(&format!("New profile saved: {name} = {} ({sig})", best.kind.label()));
                self.profiles.push(Profile { name, signature: sig, kind: best.kind.label().into(), created: chrono::Local::now().format("%Y-%m-%d %H:%M").to_string() });
                self.save_profiles();
            }
        }

        // Which saved profile fits the latest spins best, if any fits well enough.
        let prev = self.active_profile.map(|a| a.0);
        self.active_profile = self
            .profiles
            .iter()
            .enumerate()
            .filter_map(|(i, p)| {
                // Best of the last 3..=6 spins, so three exact fits in a row is enough.
                (PROFILE_MIN_HITS..=PROFILE_WINDOW)
                    .map(|k| predict::signature_fit(&p.signature, &nums, k))
                    .filter(|&(h, t)| h >= PROFILE_MIN_HITS && h * 10 >= t * 6)
                    .max_by_key(|&(h, t)| (h * 100 / t.max(1), h))
                    .map(|(h, t)| (i, h, t))
            })
            .max_by_key(|&(_, h, t)| (h, usize::MAX - t));
        if self.active_profile.map(|a| a.0) != prev {
            match self.active_profile {
                Some((i, h, t)) => log(&format!("{} detected ({h} of the last {t} spins fit)", self.profiles[i].name)),
                None if prev.is_some() => log("Profile no longer fits the latest spins"),
                None => {}
            }
        }

        // An active profile predicts straight away; the other picks become its backups.
        if let Some((i, h, t)) = self.active_profile {
            if let Some(top) = predict::signature_predict(&self.profiles[i].signature, &nums) {
                let chance = predict::wilson_low(h, t).max(predict::LUCK_TOP1);
                let mut picks = vec![top];
                let mut chances = vec![chance];
                let rest = 1.0 - chance;
                for (n, c) in self.pred.picks.iter().zip(&self.pred.pick_chances) {
                    if *n != top && picks.len() < 5 {
                        picks.push(*n);
                        chances.push(c * rest);
                    }
                }
                self.pred.picks = picks;
                self.pred.pick_chances = chances;
                for p in self.pred.probs.iter_mut() {
                    *p *= rest;
                }
                self.pred.probs[top as usize] = chance;
            }
        }
        self.guess = self.pred.picks.first().map(|&n| vec![n]).unwrap_or_default();
        if self.pred.calibrated && !was {
            let kind = self.pred.best.as_ref().map(|b| b.kind.label()).unwrap_or_default();
            log(&format!("Calibrated on {}: {kind} ({:?})", self.settings.lobby, self.pred.signature));
            log(&self.algorithm_message());
        }
    }

    /// Compares this lobby's detected algorithm with every other calibrated lobby.
    fn algorithm_message(&self) -> String {
        let Some(sig) = self.pred.signature.clone() else {
            return String::new();
        };
        let (mut same, mut different) = (Vec::new(), Vec::new());
        for lobby in self.lobbies().into_iter().filter(|l| *l != self.settings.lobby) {
            let nums: Vec<u8> = self.history.iter().filter(|s| s.lobby == lobby).map(|s| s.number).collect();
            if let Some(other) = predict::run(&nums).signature {
                if predict::same_algorithm(&sig, &other) { same.push(lobby) } else { different.push(lobby) }
            }
        }
        if !same.is_empty() {
            format!("Same algorithm detected as {}", same.join(", "))
        } else if !different.is_empty() {
            format!("New algorithm: different from {}", different.join(", "))
        } else {
            "First algorithm found. Switch lobbies to compare.".into()
        }
    }

    fn switch_lobby(&mut self, name: String) {
        if name.is_empty() || name == self.settings.lobby {
            return;
        }
        log(&format!("Switched to lobby '{name}'"));
        self.settings.lobby = name;
        self.settings.save();
        self.refresh();
    }

    fn add_spin(&mut self, n: u8, source: &str) {
        self.add_spin_at(n, source, None);
    }

    fn add_spin_at(&mut self, n: u8, source: &str, video_t: Option<f64>) {
        let time = match video_t {
            Some(t) => format!("video {:02}:{:02}:{:02}", (t as u64) / 3600, (t as u64) / 60 % 60, (t as u64) % 60),
            None => chrono::Local::now().format("%H:%M:%S").to_string(),
        };
        let bet = stats::practice_bet(&self.pred.picks, self.settings.practice_each_side, self.settings.practice_backup);
        let outside = if self.pred.picks.is_empty() { String::new() } else { stats::best_outside(&self.pred.probs).0.label() };
        let spin = Spin { number: n, lobby: self.settings.lobby.clone(), predicted: self.guess.clone(), time, bet, outside };
        let hit = spin.predicted.contains(&n);
        log(&format!("Spin {n} ({source}){}", if spin.predicted.is_empty() { String::new() } else { format!(" guess {:?} -> {}", spin.predicted, if hit { "HIT" } else { "miss" }) }));
        self.history.push(spin);
        self.refresh();
        self.save_data();
    }

    fn undo(&mut self) {
        let lobby = self.settings.lobby.clone();
        if let Some(i) = self.history.iter().rposition(|s| s.lobby == lobby) {
            let s = self.history.remove(i);
            log(&format!("Undo spin {}", s.number));
            self.refresh();
            self.save_data();
        }
    }

    fn handle_events(&mut self) {
        let events: Vec<Seen> = std::mem::take(&mut self.watch.lock().unwrap().events);
        if events.is_empty() {
            return;
        }
        let waiting = !self.pending.is_empty();
        self.pending.extend(events);
        if waiting {
            return;
        }
        self.drain_recognised();
    }

    /// Add queued screen results in order until one needs the user to say which number it is.
    fn drain_recognised(&mut self) {
        while let Some(seen) = self.pending.front() {
            let same_round = self.quiet_until.is_some_and(|q| seen.at < q);
            if same_round || self.templates.is_ignored(&seen.fp) {
                self.pending.pop_front();
                self.watch.lock().unwrap().ignored += 1;
                continue;
            }
            match self.templates.classify(&seen.fp).filter(|_| self.settings.auto_add) {
                Some((n, d)) => {
                    let seen = self.pending.pop_front().unwrap();
                    let (fp, vt) = (seen.fp, seen.video_t);
                    self.quiet_until = Some(seen.at + ROUND_QUIET);
                    self.pending_tex = None;
                    self.last_seen = Some(format!("Read {n} from the screen (match {:.0}%)", (1.0 - d / 0.3).clamp(0.0, 1.0) * 100.0));
                    self.templates.add(n, fp);
                    self.add_spin_at(n, if vt.is_some() { "video" } else { "screen" }, vt);
                }
                None => {
                    if !self.asked {
                        log("New result on screen that I don't recognise yet, asking which number it is");
                        self.asked = true;
                    }
                    return;
                }
            }
        }
    }

    fn label_pending(&mut self, n: u8) {
        if let Some(seen) = self.pending.pop_front() {
            self.pending_tex = None;
            self.quiet_until = Some(seen.at + ROUND_QUIET);
            self.templates.add(n, seen.fp);
            log(&format!("Learned what {n} looks like"));
            self.last_seen = Some(format!("Learned {n}"));
            self.asked = false;
            self.add_spin_at(n, "labelled", seen.video_t);
            self.drain_recognised();
        }
    }

    fn save_config(&mut self) {
        let name = util::sanitize_name(&self.config_name);
        if name.is_empty() {
            return;
        }
        let p = util::configs_dir().join(format!("{name}.json"));
        match util::save_json(&p, &self.settings) {
            Ok(()) => log(&format!("Saved config '{name}'")),
            Err(e) => log(&format!("ERROR could not save config '{name}': {e}")),
        }
    }

    fn load_config(&mut self, name: &str) {
        let pinned = self.settings.pinned_config.clone();
        let mut s: Settings = util::load_json(&util::configs_dir().join(format!("{name}.json")));
        s.pinned_config = pinned;
        self.settings = s;
        self.settings.save();
        self.sync_watch();
        log(&format!("Loaded config '{name}'"));
    }

    fn hotkeys(&mut self, ctx: &egui::Context) {
        if let Some(slot) = self.rebinding {
            let key = ctx.input(|i| {
                i.events.iter().find_map(|e| match e {
                    egui::Event::Key { key, pressed: true, .. } => Some(*key),
                    _ => None,
                })
            });
            if let Some(k) = key {
                let name = k.name().to_string();
                if slot == 0 { self.settings.hotkey_watch = name.clone() } else { self.settings.hotkey_undo = name.clone() }
                self.settings.save();
                log(&format!("Hotkey {} set to {name}", if slot == 0 { "watch" } else { "undo" }));
                self.rebinding = None;
            }
            return;
        }
        let pressed = |name: &str| egui::Key::from_name(name).is_some_and(|k| ctx.input(|i| i.key_pressed(k)));
        if pressed(&self.settings.hotkey_watch.clone()) {
            let on = !self.watching();
            self.set_watching(on);
        }
        if pressed(&self.settings.hotkey_undo.clone()) {
            self.undo();
        }
    }

    fn check_show_flag(&mut self, ctx: &egui::Context) {
        if self.last_flag_check.elapsed() < Duration::from_millis(500) {
            return;
        }
        self.last_flag_check = Instant::now();
        let f = util::data_dir().join("show.flag");
        if f.exists() {
            let _ = std::fs::remove_file(f);
            ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
            ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
            log("Brought window to front for a second launch");
        }
    }

    // ---------- UI ----------

    fn ui_loading(&mut self, ui: &mut egui::Ui) {
        let (start, stage) = self.loading.unwrap();
        if stage < STAGES.len() {
            self.run_stage(stage, ui.ctx());
            self.loading = Some((start, stage + 1));
        }
        let progress = (start.elapsed().as_secs_f32() / 1.2).min((stage + 1) as f32 / STAGES.len() as f32).min(1.0);
        egui::CentralPanel::default().frame(egui::Frame::new().fill(PANEL).stroke(egui::Stroke::new(1.0, GOLD))).show(ui, |ui| {
            ui.vertical_centered(|ui| {
                ui.add_space(28.0);
                ui.add(egui::Image::new(&self.logo).fit_to_exact_size(Vec2::splat(140.0)));
                ui.add_space(10.0);
                ui.label(RichText::new("Roulette Tracker").size(22.0).strong().color(GOLD));
                ui.add_space(12.0);
                ui.add(egui::ProgressBar::new(progress).desired_width(340.0).fill(EMERALD));
                ui.label(RichText::new(STAGES[stage.min(STAGES.len() - 1)]).color(Color32::GRAY));
            });
            let r = ui.max_rect();
            ui.painter().text(r.right_bottom() - Vec2::new(8.0, 6.0), egui::Align2::RIGHT_BOTTOM, format!("v{}", updater::VERSION), egui::FontId::monospace(11.0), Color32::GRAY);
        });
        if stage >= STAGES.len() && start.elapsed() >= Duration::from_millis(1200) {
            self.loading = None;
            let ctx = ui.ctx();
            ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(true));
            ctx.send_viewport_cmd(egui::ViewportCommand::Resizable(true));
            ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(Vec2::new(980.0, 720.0)));
            self.recenter = 3;
            log("Startup finished");
        } else {
            ui.ctx().request_repaint_after(Duration::from_millis(30));
        }
    }

    fn number_button(ui: &mut egui::Ui, n: u8, size: f32, highlight: bool) -> egui::Response {
        let fill = match stats::color(n) {
            stats::Color::Red => RED,
            stats::Color::Black => BLACK,
            stats::Color::Green => EMERALD,
        };
        let b = egui::Button::new(RichText::new(n.to_string()).monospace().strong().color(Color32::WHITE))
            .fill(fill)
            .min_size(Vec2::splat(size));
        let b = if highlight { b.stroke(egui::Stroke::new(2.5, GOLD)) } else { b };
        ui.add(b)
    }

    /// Classic table layout: 0 on the left, then 3 rows of 12. Returns the clicked number.
    fn number_table(ui: &mut egui::Ui, highlight: &[u8]) -> Option<u8> {
        let mut clicked = None;
        ui.horizontal(|ui| {
            if Self::number_button(ui, 0, 34.0, highlight.contains(&0)).clicked() {
                clicked = Some(0);
            }
            ui.vertical(|ui| {
                for row in 0..3u8 {
                    ui.horizontal(|ui| {
                        for col in 0..12u8 {
                            let n = col * 3 + (3 - row);
                            if Self::number_button(ui, n, 34.0, highlight.contains(&n)).clicked() {
                                clicked = Some(n);
                            }
                        }
                    });
                }
            });
        });
        clicked
    }

    fn ui_tracker(&mut self, ui: &mut egui::Ui) {
        let spins = self.lobby_spins();
        let a = stats::analyze(&spins);
        ui.horizontal(|ui| {
            ui.label(RichText::new("LOBBY").small().color(GOLD));
            let mut pick: Option<String> = None;
            egui::ComboBox::from_id_salt("lobby").selected_text(&self.settings.lobby).show_ui(ui, |ui| {
                for l in self.lobbies() {
                    let n = self.history.iter().filter(|s| s.lobby == l).count();
                    if ui.selectable_label(l == self.settings.lobby, format!("{l}  ({n} spins)")).clicked() {
                        pick = Some(l);
                    }
                }
            });
            ui.add(egui::TextEdit::singleline(&mut self.new_lobby).hint_text("new lobby name").desired_width(140.0));
            if ui.button("Start new lobby").on_hover_text("Each lobby keeps its own spins and is calibrated separately").clicked() {
                pick = Some(util::sanitize_name(&self.new_lobby));
                self.new_lobby.clear();
            }
            if ui.checkbox(&mut self.settings.show_overlay, "Always-on-top prediction box").changed() {
                self.settings.save();
                log(&format!("Prediction box {}", if self.settings.show_overlay { "shown" } else { "hidden" }));
            }
            if let Some(l) = pick {
                self.switch_lobby(l);
            }
        });
        ui.add_space(4.0);
        let watching = self.watching();
        let err = self.watch.lock().unwrap().error.clone();

        ui.horizontal(|ui| {
            let label = if watching { "Stop watching" } else { "Start watching screen" };
            let btn = egui::Button::new(RichText::new(label).strong()).fill(if watching { RED } else { EMERALD }).min_size(Vec2::new(190.0, 32.0));
            if ui.add(btn).on_hover_text(format!("Hotkey: {}", self.settings.hotkey_watch)).clicked() {
                self.set_watching(!watching);
            }
            if ui.button("Pick watch area…").on_hover_text("Take a screenshot and drag a box around where the winning number appears").clicked() {
                match capture_full(self.settings.monitor) {
                    Ok((w, h, px)) => {
                        let tex = ui.ctx().load_texture("pick", egui::ColorImage::from_rgba_unmultiplied([w, h], &px), egui::TextureOptions::LINEAR);
                        self.picker = Some(Picker { tex, size: (w, h), drag_start: None, rect: None });
                        log("Opened watch-area picker");
                    }
                    Err(e) => {
                        log(&format!("ERROR {e}"));
                        self.last_seen = Some(e);
                    }
                }
            }
            if ui.button("Undo last").on_hover_text(format!("Hotkey: {}", self.settings.hotkey_undo)).clicked() {
                self.undo();
            }
            if let Some(s) = &self.last_seen {
                ui.label(RichText::new(s).color(Color32::LIGHT_GRAY));
            }
        });
        if let Some(e) = err {
            ui.colored_label(Color32::from_rgb(255, 120, 120), e);
        }
        ui.add_space(6.0);

        ui.columns(2, |cols| {
            let ui = &mut cols[0];
            ui.group(|ui| {
                ui.set_min_height(PANEL_H);
                ui.set_max_height(PANEL_H);
                ui.label(RichText::new("WATCH AREA").small().color(GOLD));
                let preview = self.watch.lock().unwrap().preview.take();
                if let Some((w, h, px)) = preview {
                    let img = egui::ColorImage::from_rgba_unmultiplied([w, h], &px);
                    match &mut self.preview_tex {
                        Some(t) => t.set(img, egui::TextureOptions::LINEAR),
                        None => self.preview_tex = Some(ui.ctx().load_texture("preview", img, egui::TextureOptions::LINEAR)),
                    }
                }
                match &self.preview_tex {
                    Some(t) => {
                        ui.add(egui::Image::new(t).max_size(Vec2::new(300.0, 140.0)));
                    }
                    None => {
                        ui.label("Press \"Start watching\" to see the area here.");
                    }
                }
                let r = self.settings.region;
                let ignored = self.watch.lock().unwrap().ignored;
                ui.label(RichText::new(format!("x {} y {}  {}×{}  ·  {} numbers learned  ·  {ignored} non-result screens skipped", r.x, r.y, r.w, r.h, self.templates.known_numbers())).small().monospace());
            });
            let ui = &mut cols[1];
            ui.group(|ui| {
                // Fixed height with its own scroll bar, so the number grid below never moves.
                ui.set_min_height(PANEL_H);
                ui.set_max_height(PANEL_H);
                egui::ScrollArea::vertical().id_salt("prediction").max_height(PANEL_H).auto_shrink([false, false]).show(ui, |ui| {
                    ui.label(RichText::new("PREDICTION").small().color(GOLD));
                    self.ui_prediction(ui, 56.0);
                    ui.separator();
                    self.ui_practice(ui);
                    let msg = self.algorithm_message();
                    if !msg.is_empty() {
                        ui.colored_label(if msg.starts_with("Same") { EMERALD } else { GOLD }, RichText::new(msg).strong());
                    }
                });
            });
        });

        ui.add_space(6.0);
        if !self.pending.is_empty() {
            self.ui_pending(ui);
        } else {
            ui.label(RichText::new("ADD A RESULT BY HAND").small().color(GOLD));
            if let Some(n) = Self::number_table(ui, &self.guess.clone()) {
                self.add_spin(n, "manual");
            }
        }

        ui.add_space(6.0);
        ui.label(RichText::new(format!("RECENT SPINS  ·  top pick hit {}/{} ({:.1}%, luck alone ≈ 2.7%)", a.guess_hits, a.guesses, pct(a.guess_hits, a.guesses))).small().color(GOLD));
        egui::ScrollArea::horizontal().show(ui, |ui| {
            ui.horizontal(|ui| {
                for s in spins.iter().rev().take(40) {
                    let hit = s.predicted.contains(&s.number);
                    Self::number_button(ui, s.number, 28.0, hit).on_hover_text(format!("{}  guess {:?}{}", s.time, s.predicted, if hit { "  HIT" } else { "" }));
                }
            });
        });
    }

    /// "Which number is it?" for the oldest result the app could not read yet.
    fn ui_pending(&mut self, ui: &mut egui::Ui) {
            ui.group(|ui| {
                ui.label(RichText::new(format!("New result on screen — which number is it? I'll remember it next time. ({} waiting)", self.pending.len())).strong().color(GOLD));
                if self.pending_tex.is_none() {
                    if let Some((w, h, px)) = self.pending.front().map(|p| &p.thumb) {
                        let img = egui::ColorImage::from_rgba_unmultiplied([*w, *h], px);
                        self.pending_tex = Some(ui.ctx().load_texture("pending", img, egui::TextureOptions::LINEAR));
                    }
                }
                if let Some(t) = &self.pending_tex {
                    ui.horizontal(|ui| {
                        ui.label("What I saw:");
                        ui.add(egui::Image::new(t).max_size(Vec2::new(260.0, 90.0)));
                    });
                }
                if let Some(n) = Self::number_table(ui, &[]) {
                    self.label_pending(n);
                }
                if ui.button("Not a result — ignore screens like this").clicked() {
                    if let Some(seen) = self.pending.pop_front() {
                        self.templates.add_ignored(seen.fp);
                        self.save_data();
                    }
                    self.pending_tex = None;
                    self.asked = false;
                    log("Skipped an unrecognised screen change");
                    self.drain_recognised();
                }
            });
    }

    fn load_video(&mut self, ctx: &egui::Context) {
        let path = std::path::PathBuf::from(self.video.path.trim().trim_matches('"'));
        self.video.info = None;
        self.video.frame = None;
        self.video.error = None;
        let res = video_import::probe(&path).and_then(|(dur, w, h)| {
            let px = video_import::frame_at(&path, (dur / 2.0).min(10.0), w, h)?;
            Ok((dur, w, h, px))
        });
        match res {
            Ok((dur, w, h, px)) => {
                let img = egui::ColorImage::from_rgba_unmultiplied([w as usize, h as usize], &px);
                self.video.frame = Some(ctx.load_texture("video-frame", img, egui::TextureOptions::LINEAR));
                self.video.info = Some((dur, w, h));
                self.video.region = video_import::top_middle(w, h);
                log(&format!("Loaded video {} ({dur:.0}s, {w}x{h})", path.display()));
            }
            Err(e) => {
                log(&format!("ERROR loading video {}: {e}", path.display()));
                self.video.error = Some(e);
            }
        }
    }

    fn start_video_scan(&mut self, ctx: &egui::Context) {
        let Some((dur, _, _)) = self.video.info else { return };
        let path = std::path::PathBuf::from(self.video.path.trim().trim_matches('"'));
        let name = path.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_else(|| "video".into());
        if self.watching() {
            self.set_watching(false);
        }
        self.switch_lobby(format!("Video: {}", util::sanitize_name(&name)));
        self.video.base = Instant::now();
        self.video.taken = 0;
        self.quiet_until = None;
        log(&format!("Extract & train from {} at {}x speed", path.display(), self.video.speed));
        video_import::scan(path, self.video.region, dur, self.video.job.clone(), ctx.clone());
    }

    /// Moves newly found video banners into the same queue the live screen uses, with their
    /// video time converted to real time so the same-round skip works at any playback speed.
    fn take_video_found(&mut self) {
        let new: Vec<Seen> = {
            let j = self.video.job.lock().unwrap();
            j.found[self.video.taken.min(j.found.len())..]
                .iter()
                .map(|f| Seen {
                    fp: f.fp.clone(),
                    thumb: f.thumb.clone(),
                    at: self.video.base + Duration::from_secs_f64(f.at * self.video.speed),
                    video_t: Some(f.at),
                })
                .collect()
        };
        if new.is_empty() {
            return;
        }
        self.video.taken += new.len();
        let waiting = !self.pending.is_empty();
        self.pending.extend(new);
        if !waiting {
            self.drain_recognised();
        }
    }

    fn ui_video(&mut self, ui: &mut egui::Ui) {
        let ctx = ui.ctx().clone();
        let status = self.video.job.lock().unwrap().status.clone();
        ui.heading("Import a recorded video");
        ui.label("The app finds every result banner in the video, asks you once for each number it has not seen, then records all the spins in a lobby named after the video so the predictor trains on them.");
        ui.add_space(6.0);

        if video_import::ffmpeg().is_none() {
            ui.group(|ui| {
                ui.label(RichText::new("ffmpeg is needed to read video files.").strong());
                match video_import::download_url() {
                    Some(_) => {
                        if ui.button("Download ffmpeg (about 100 MB, one time)").clicked() {
                            video_import::download_ffmpeg(self.video.job.clone(), ctx.clone());
                        }
                    }
                    None => {
                        ui.label("Install it with your package manager, for example: sudo apt install ffmpeg");
                    }
                }
                if let video_import::Status::Downloading(p) = status {
                    ui.add(egui::ProgressBar::new(p).text("Downloading ffmpeg…"));
                }
            });
            if let video_import::Status::Failed(e) = &status {
                ui.colored_label(Color32::from_rgb(255, 120, 120), e);
            }
            return;
        }

        if self.video.recent.is_none() {
            self.video.recent = Some(video_import::recent_videos(12));
        }
        ui.horizontal(|ui| {
            ui.label(RichText::new("RECENT RECORDINGS (Captures, Screen Recordings, Videos)").small().color(GOLD));
            if ui.small_button("Refresh").clicked() {
                self.video.recent = Some(video_import::recent_videos(12));
                log("Refreshed recent recordings");
            }
            if ui.small_button("Open Captures folder").clicked() {
                let dirs = video_import::capture_dirs();
                let d = dirs.iter().find(|d| d.ends_with("Captures")).or(dirs.first()).cloned();
                match d {
                    Some(d) => util::open_folder(&d),
                    None => self.video.error = Some("No Videos or Captures folder found. Paste the video's path below instead.".into()),
                }
            }
        });
        let mut pick: Option<String> = None;
        match self.video.recent.as_deref() {
            Some([]) => {
                ui.label(RichText::new("No videos found in your Captures, Screen Recordings or Videos folders. Drag the file onto this window or paste its path below.").small());
            }
            Some(list) => {
                egui::Grid::new("recent-videos").num_columns(3).spacing([12.0, 2.0]).striped(true).show(ui, |ui| {
                    for r in list {
                        let name = r.path.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
                        if ui.link(&name).on_hover_text(r.path.display().to_string()).clicked() {
                            pick = Some(r.path.display().to_string());
                        }
                        ui.label(RichText::new(format!("{:.0} MB", r.bytes as f64 / 1_048_576.0)).small());
                        let when: chrono::DateTime<chrono::Local> = r.modified.into();
                        ui.label(RichText::new(when.format("%Y-%m-%d %H:%M").to_string()).small());
                        ui.end_row();
                    }
                });
            }
            None => {}
        }
        if let Some(p) = pick {
            log(&format!("Picked recent recording {p}"));
            self.video.path = p;
            self.load_video(&ctx);
        }
        ui.add_space(4.0);
        ui.horizontal(|ui| {
            ui.label("Video file:");
            ui.add(egui::TextEdit::singleline(&mut self.video.path).hint_text("paste the path, or drag a video onto this window").desired_width(420.0));
            if ui.button("Load").clicked() {
                self.load_video(&ctx);
            }
        });
        if let Some(e) = &self.video.error {
            ui.colored_label(Color32::from_rgb(255, 120, 120), e);
        }
        let Some((dur, w, h)) = self.video.info else { return };
        ui.label(RichText::new(format!("{:02}:{:02}:{:02} long · {w}×{h}", (dur as u64) / 3600, (dur as u64) / 60 % 60, (dur as u64) % 60)).small().monospace());

        let scanning = matches!(status, video_import::Status::Scanning(_));
        ui.add_space(4.0);
        ui.label(RichText::new("RESULT AREA").small().color(GOLD));
        ui.label(RichText::new("The gold box starts at the top middle, where Rob Run shows the result. Drag a new box if the result is somewhere else.").small());
        if let Some(tex) = &self.video.frame {
            let scale = (ui.available_width().min(860.0) / w as f32).min(380.0 / h as f32).min(1.0);
            let resp = ui.add(egui::Image::new(tex).fit_to_exact_size(Vec2::new(w as f32 * scale, h as f32 * scale)).sense(if scanning { egui::Sense::hover() } else { egui::Sense::drag() }));
            let to_img = |p: egui::Pos2| ((p - resp.rect.min) / scale).to_pos2();
            if resp.drag_started() {
                self.video.drag_from = resp.interact_pointer_pos().map(to_img);
            }
            if let (Some(a), Some(b)) = (self.video.drag_from, resp.interact_pointer_pos()) {
                if resp.dragged() {
                    let r = egui::Rect::from_two_pos(a, to_img(b)).intersect(egui::Rect::from_min_size(egui::Pos2::ZERO, Vec2::new(w as f32, h as f32)));
                    if r.width() >= 8.0 && r.height() >= 8.0 {
                        self.video.region = Region { x: r.min.x as u32, y: r.min.y as u32, w: r.width() as u32, h: r.height() as u32 };
                    }
                }
            }
            if resp.drag_stopped() {
                log(&format!("Video result area set to {:?}", self.video.region));
            }
            let r = self.video.region;
            let sr = egui::Rect::from_min_size(resp.rect.min + Vec2::new(r.x as f32, r.y as f32) * scale, Vec2::new(r.w as f32, r.h as f32) * scale);
            ui.painter().rect_stroke(sr, 0.0, egui::Stroke::new(2.0, GOLD), egui::StrokeKind::Outside);
        }

        ui.horizontal(|ui| {
            ui.label("Video speed:");
            for (v, l) in [(1.0, "1x"), (1.5, "1.5x"), (2.0, "2x")] {
                ui.add_enabled_ui(!scanning, |ui| ui.selectable_value(&mut self.video.speed, v, l));
            }
            ui.label(RichText::new("(pick 2x if the recording was sped up, so the timings are real)").small());
        });
        ui.add_space(4.0);
        match &status {
            video_import::Status::Scanning(p) => {
                ui.horizontal(|ui| {
                    ui.add(egui::ProgressBar::new(*p).desired_width(400.0).text(format!("Scanning… {:.0}%", p * 100.0)));
                    if ui.button("Stop").clicked() {
                        self.video.job.lock().unwrap().cancel = true;
                    }
                });
            }
            _ => {
                let btn = egui::Button::new(RichText::new("Extract & train").strong()).fill(EMERALD).min_size(Vec2::new(180.0, 30.0));
                if ui.add(btn).clicked() {
                    self.start_video_scan(&ctx);
                }
            }
        }
        let found = self.video.job.lock().unwrap().found.len();
        let spins = self.lobby_spins().len();
        match &status {
            video_import::Status::Done { banners, secs } => {
                ui.colored_label(EMERALD, format!("Done: {banners} result banners in {:.0} min of video. {spins} spins recorded in \"{}\".", secs / 60.0, self.settings.lobby));
            }
            video_import::Status::Failed(e) => {
                ui.colored_label(Color32::from_rgb(255, 120, 120), e);
            }
            video_import::Status::Scanning(_) => {
                ui.label(format!("{found} result banners found so far · {spins} spins recorded"));
            }
            _ => {}
        }
        if !self.pending.is_empty() {
            ui.add_space(6.0);
            self.ui_pending(ui);
        } else if spins >= 3 {
            ui.add_space(6.0);
            ui.label(RichText::new("PREDICTION FOR THIS VIDEO'S LOBBY").small().color(GOLD));
            self.ui_prediction(ui, 48.0);
        }
    }

    fn ui_stats(&mut self, ui: &mut egui::Ui) {
        ui.label(RichText::new("SAVED PROFILES (game algorithms the app has seen lock in)").small().color(GOLD));
        if self.profiles.is_empty() {
            ui.label("None yet. A profile is saved automatically when a pattern locks in.");
        }
        let mut remove = None;
        for (i, p) in self.profiles.iter().enumerate() {
            ui.horizontal(|ui| {
                let active = self.active_profile.is_some_and(|a| a.0 == i);
                ui.label(RichText::new(&p.name).strong().color(if active { EMERALD } else { Color32::WHITE }));
                ui.label(format!("{} · {} · saved {}", p.kind, p.signature.chars().take(40).collect::<String>(), p.created));
                if active {
                    ui.colored_label(EMERALD, "active now");
                }
                if ui.small_button("Delete").clicked() {
                    remove = Some(i);
                }
            });
        }
        if let Some(i) = remove {
            log(&format!("Deleted {}", self.profiles[i].name));
            self.profiles.remove(i);
            self.save_profiles();
            self.refresh();
        }
        ui.add_space(10.0);
        let spins = self.lobby_spins();
        let run = stats::running_net(&self.session_spins());
        if run.len() >= 2 {
            let v = self.settings.chip_value;
            let (lo, hi) = (*run.iter().min().unwrap().min(&0), *run.iter().max().unwrap().max(&0));
            ui.label(RichText::new(format!(
                "THIS SESSION'S PRACTICE MONEY ({} spins) · now {} · best {} · worst {}",
                run.len(),
                stats::money(*run.last().unwrap() as f64 * v),
                stats::money(hi as f64 * v),
                stats::money(lo as f64 * v)
            )).small().color(GOLD));
            let (rect, _) = ui.allocate_exact_size(Vec2::new(ui.available_width(), 140.0), egui::Sense::hover());
            let p = ui.painter_at(rect);
            p.rect_filled(rect, 4.0, Color32::from_gray(28));
            let span = (hi - lo).max(1) as f32;
            let y = |x: i64| rect.bottom() - 6.0 - (rect.height() - 12.0) * (x - lo) as f32 / span;
            p.hline(rect.x_range(), y(0), egui::Stroke::new(1.0, Color32::from_gray(90)));
            let n = run.len() as f32;
            let pts: Vec<egui::Pos2> = run.iter().enumerate().map(|(i, &x)| egui::pos2(rect.left() + rect.width() * i as f32 / (n - 1.0), y(x))).collect();
            let col = if *run.last().unwrap() >= 0 { EMERALD } else { Color32::from_rgb(230, 110, 110) };
            p.add(egui::Shape::line(pts, egui::Stroke::new(2.0, col)));
            ui.add_space(8.0);
        }
        let a = stats::analyze(&spins);
        ui.label(RichText::new(format!("PATTERN DETECTORS · {} (each predicts every recent spin from the spins before it)", self.settings.lobby)).small().color(GOLD));
        egui::Grid::new("detectors").num_columns(2).spacing([24.0, 4.0]).show(ui, |ui| {
            for sc in &self.pred.scores {
                ui.label(sc.kind.label());
                ui.monospace(format!("{}/{} correct  {:.0}%", sc.hits, sc.tries, sc.rate() * 100.0));
                ui.end_row();
            }
        });
        ui.add_space(10.0);
        egui::Grid::new("stats").num_columns(2).spacing([24.0, 6.0]).show(ui, |ui| {
            ui.label("Wheel bias test");
            ui.label(match a.verdict {
                Verdict::Collecting { needed } => format!("needs {needed} more spins"),
                Verdict::Fair => "no bias found".into(),
                Verdict::Biased => "possible bias".into(),
            });
            ui.end_row();
            ui.label("Spins recorded");
            ui.monospace(a.spins.to_string());
            ui.end_row();
            ui.label("Chi-square (36 df)");
            ui.monospace(format!("{:.2}", a.chi2));
            ui.end_row();
            ui.label("p-value (low = less likely fair; unreliable under 185 spins)");
            ui.monospace(format!("{:.4}", a.p_value));
            ui.end_row();
            ui.label("Hottest wheel sector");
            ui.monospace(format!("around {}: {:?}  {:.1}%  ({:+.2}σ)", a.best_center, a.best_sector, a.sector_rate * 100.0, a.sector_z));
            ui.end_row();
            ui.label("Break-even hit rate for 5 numbers");
            ui.monospace(format!("{:.1}%", stats::Analysis::break_even_rate() * 100.0));
            ui.end_row();
            ui.label("Guess hit rate");
            ui.monospace(format!("{}/{}  {:.1}%  (luck ≈ {:.1}%)", a.guess_hits, a.guesses, pct(a.guess_hits, a.guesses), stats::Analysis::expected_guess_rate() * 100.0));
            ui.end_row();
        });
        ui.add_space(10.0);
        ui.label(RichText::new("HITS PER NUMBER, IN WHEEL ORDER").small().color(GOLD));
        let (rect, _) = ui.allocate_exact_size(Vec2::new(ui.available_width(), 200.0), egui::Sense::hover());
        let p = ui.painter_at(rect);
        let max = (*a.counts.iter().max().unwrap_or(&1)).max(1) as f32;
        let bw = rect.width() / stats::POCKETS as f32;
        let exp = a.spins as f32 / stats::POCKETS as f32;
        for (i, &n) in stats::WHEEL_ORDER.iter().enumerate() {
            let c = a.counts[n as usize] as f32;
            let h = (rect.height() - 18.0) * c / max;
            let x0 = rect.left() + i as f32 * bw;
            let col = match stats::color(n) {
                stats::Color::Red => RED,
                stats::Color::Black => Color32::from_gray(110),
                stats::Color::Green => EMERALD,
            };
            p.rect_filled(egui::Rect::from_min_max(egui::pos2(x0 + 1.0, rect.bottom() - 18.0 - h), egui::pos2(x0 + bw - 1.0, rect.bottom() - 18.0)), 1.0, col);
            p.text(egui::pos2(x0 + bw / 2.0, rect.bottom() - 2.0), egui::Align2::CENTER_BOTTOM, n.to_string(), egui::FontId::monospace(9.0), Color32::GRAY);
        }
        if a.spins > 0 {
            let y = rect.bottom() - 18.0 - (rect.height() - 18.0) * exp / max;
            p.hline(rect.x_range(), y, egui::Stroke::new(1.0, GOLD));
        }
        ui.label(RichText::new("Gold line = what a fair wheel would give on average.").small());
        ui.add_space(10.0);
        if self.confirm_clear {
            ui.horizontal(|ui| {
                ui.colored_label(RED, format!("Delete all spins in {}? Learned numbers are kept.", self.settings.lobby));
                if ui.button("Yes, delete").clicked() {
                    let lobby = self.settings.lobby.clone();
                    self.history.retain(|s| s.lobby != lobby);
                    self.refresh();
                    self.save_data();
                    self.confirm_clear = false;
                    log("Cleared spin history");
                }
                if ui.button("Cancel").clicked() {
                    self.confirm_clear = false;
                }
            });
        } else if ui.button("Clear this lobby's spins…").clicked() {
            self.confirm_clear = true;
        }
    }

    fn ui_settings(&mut self, ui: &mut egui::Ui) {
        let before = self.settings.clone();
        ui.heading("Screen");
        let mons = monitors();
        egui::ComboBox::from_label("Screen to watch").selected_text(format!("Screen {}", self.settings.monitor + 1)).show_ui(ui, |ui| {
            for (i, m) in mons.iter().enumerate() {
                ui.selectable_value(&mut self.settings.monitor, i, format!("Screen {} ({}x{})", i + 1, m.width().unwrap_or(0), m.height().unwrap_or(0)));
            }
        });
        ui.horizontal(|ui| {
            let r = &mut self.settings.region;
            ui.label("Area x");
            ui.add(egui::DragValue::new(&mut r.x));
            ui.label("y");
            ui.add(egui::DragValue::new(&mut r.y));
            ui.label("width");
            ui.add(egui::DragValue::new(&mut r.w).range(4..=4000));
            ui.label("height");
            ui.add(egui::DragValue::new(&mut r.h).range(4..=4000));
        });
        ui.checkbox(&mut self.settings.require_badge, "Only count screens that show a result badge (a red, black or green block with a white number)")
            .on_hover_text("Ignores the camera panning, the wheel spinning, the winners screen and the board clearing");
        ui.checkbox(&mut self.settings.auto_add, "Add recognised numbers automatically");
        if ui.button("Forget all learned numbers and ignored screens").clicked() {
            self.templates = Templates::default();
            self.save_data();
            log("Forgot all learned numbers");
        }

        ui.separator();
        ui.heading("Practice betting");
        ui.add(egui::Slider::new(&mut self.settings.practice_each_side, 0..=4).text("wheel neighbours on each side of the top pick"));
        ui.checkbox(&mut self.settings.practice_backup, "Also cover the most likely backup number");
        ui.horizontal(|ui| {
            ui.label("Chip per bet");
            for c in stats::CHIPS {
                ui.selectable_value(&mut self.settings.chip_value, c, stats::money(c).replace(",000", "k"));
            }
            ui.label("· starting balance");
            ui.add(egui::DragValue::new(&mut self.settings.start_balance).range(0.0..=1e12).speed(10000.0).prefix("$"));
        });
        ui.label(RichText::new("Practice bets are only recorded and scored; the app never clicks or bets.").small());

        ui.separator();
        ui.heading("Startup");
        ui.checkbox(&mut self.settings.watch_on_start, "Start watching the screen when the app opens");
        if ui.checkbox(&mut self.settings.start_with_os, "Start with my computer").changed() {
            util::set_start_with_os(self.settings.start_with_os);
        }

        ui.separator();
        ui.heading("Hotkeys (when this window is focused)");
        for (slot, label) in [(0u8, "Start / stop watching"), (1u8, "Undo last spin")] {
            ui.horizontal(|ui| {
                ui.label(label);
                let cur = if slot == 0 { &self.settings.hotkey_watch } else { &self.settings.hotkey_undo };
                let text = if self.rebinding == Some(slot) { "Press a key…".to_string() } else { cur.clone() };
                if ui.button(text).clicked() {
                    self.rebinding = Some(slot);
                }
            });
        }

        ui.separator();
        ui.heading("Saved configs");
        ui.horizontal(|ui| {
            ui.text_edit_singleline(&mut self.config_name).on_hover_text("e.g. the casino site name");
            if ui.button("Save current as").clicked() {
                self.save_config();
            }
            if ui.button("Open configs folder").clicked() {
                util::open_folder(&util::configs_dir());
            }
        });
        for name in util::list_configs() {
            ui.horizontal(|ui| {
                if ui.button(format!("Load {name}")).clicked() {
                    self.load_config(&name);
                }
                let pinned = self.settings.pinned_config.as_deref() == Some(name.as_str());
                if ui.selectable_label(pinned, if pinned { "★ loads at start" } else { "☆ pin" }).clicked() {
                    self.settings.pinned_config = if pinned { None } else { Some(name.clone()) };
                    log(&format!("Pinned config: {:?}", self.settings.pinned_config));
                }
            });
        }

        ui.separator();
        ui.heading("Updates");
        ui.label(format!("Version {}  ·  branch {}", updater::VERSION, updater::BRANCH));
        ui.checkbox(&mut self.settings.check_updates, "Check for updates when the app starts");
        if ui.button("Check now").clicked() {
            updater::check(self.update.clone(), ui.ctx().clone());
        }
        ui.label(match &*self.update.lock().unwrap() {
            UpdateState::Idle => "".into(),
            UpdateState::Checking => "Checking…".into(),
            UpdateState::UpToDate => "You have the latest version.".into(),
            UpdateState::Available(v) => format!("Version {v} is available."),
            UpdateState::Downloading(p) => format!("Downloading {:.0}%", p * 100.0),
            UpdateState::Failed(e) => e.clone(),
        });

        ui.separator();
        ui.horizontal(|ui| {
            if ui.button("Open log folder").clicked() {
                util::open_folder(&util::log_dir());
            }
            if ui.button("Open data folder").clicked() {
                util::open_folder(&util::data_dir());
            }
        });

        if self.settings != before {
            self.settings.save();
            self.sync_watch();
            log("Settings changed");
        }
    }

    /// Bar showing the top pick's chance on the next spin, with luck marked on it.
    fn confidence_meter(ui: &mut egui::Ui, chance: f64, width: f32) {
        let rate = chance as f32;
        let col = if rate >= 0.30 { EMERALD } else if rate >= 2.0 * predict::LUCK_TOP1 as f32 { GOLD } else { Color32::from_rgb(150, 70, 70) };
        let (rect, _) = ui.allocate_exact_size(Vec2::new(width, 10.0), egui::Sense::hover());
        let p = ui.painter();
        p.rect_filled(rect, 3.0, Color32::from_gray(45));
        p.rect_filled(egui::Rect::from_min_size(rect.min, Vec2::new(rect.width() * rate.clamp(0.0, 1.0), rect.height())), 3.0, col);
        let x = rect.left() + rect.width() * predict::LUCK_TOP1 as f32;
        p.vline(x, rect.y_range(), egui::Stroke::new(1.5, Color32::WHITE));
    }

    fn ui_prediction(&self, ui: &mut egui::Ui, size: f32) {
        let n_spins = self.history.iter().filter(|s| s.lobby == self.settings.lobby).count();
        let picks = &self.pred.picks;
        let Some(&top) = picks.first() else {
            ui.label(RichText::new(format!("Collecting… {n_spins} of 3 spins")).strong().color(Color32::LIGHT_GRAY));
            ui.label("Guesses start after 3 spins.");
            return;
        };
        let c = &self.pred.confidence;
        let chance = |i: usize| self.pred.pick_chances.get(i).copied().unwrap_or(0.0);
        ui.horizontal(|ui| {
            ui.vertical(|ui| {
                Self::number_button(ui, top, size, true);
                ui.label(RichText::new(format!("{:.0}%", chance(0) * 100.0)).strong());
            });
            ui.vertical(|ui| {
                ui.label(RichText::new("Backups").small().color(Color32::GRAY));
                ui.horizontal(|ui| {
                    for (i, &n) in picks.iter().enumerate().skip(1) {
                        ui.vertical(|ui| {
                            Self::number_button(ui, n, 30.0, false);
                            ui.label(RichText::new(format!("{:.0}%", chance(i) * 100.0)).small());
                        });
                    }
                });
            });
        });
        ui.horizontal(|ui| {
            ui.label(RichText::new(format!("This spin: {:.0}% sure", chance(0) * 100.0)).strong());
            Self::confidence_meter(ui, chance(0), 160.0);
            ui.label(RichText::new("white line = luck (2.7%)").small().color(Color32::GRAY));
        });
        ui.label(
            RichText::new(format!(
                "Top pick right {} of {} (luck {:.1}%) · in top 5: {} of {} (luck {:.1}%)",
                c.top1, c.tries, predict::LUCK_TOP1 * 100.0, c.top5, c.tries, predict::LUCK_TOP5 * 100.0
            ))
            .small(),
        );
        if let Some((i, h, t)) = self.active_profile {
            let p = &self.profiles[i];
            ui.colored_label(EMERALD, RichText::new(format!("{} detected: {} ({h} of the last {t} spins fit)", p.name, p.kind)).strong());
        }
        match (&self.pred.best, self.pred.calibrated) {
            (_, _) if self.active_profile.is_some() => {}
            (Some(best), true) => {
                ui.colored_label(EMERALD, format!("Pattern found: {} ({} of {} right)", best.kind.label(), best.hits, best.tries));
            }
            _ => {
                ui.label(RichText::new("No pattern found yet: these are best guesses, so expect them to be right only sometimes.").small().color(Color32::GRAY));
            }
        }
    }

    /// Practice betting: what the bet on the next spin would be, and how all of them would have
    /// done at real payouts. Nothing is clicked or wagered.
    /// Chance of every outside bet on the next spin, next to its fair chance.
    fn ui_outside(&self, ui: &mut egui::Ui) {
        if self.pred.picks.is_empty() {
            return;
        }
        ui.label(RichText::new("OUTSIDE BETS · chance next spin (fair)").small().color(GOLD));
        egui::Grid::new("outside").num_columns(6).spacing([10.0, 2.0]).show(ui, |ui| {
            for (i, o) in stats::Outside::ALL.into_iter().enumerate() {
                let c = o.chance(&self.pred.probs);
                let col = if c > o.fair_chance() + 0.02 { EMERALD } else { Color32::LIGHT_GRAY };
                ui.label(RichText::new(format!("{} {:.0}% ({:.0})", o.label(), c * 100.0, o.fair_chance() * 100.0)).small().color(col));
                if i % 6 == 5 {
                    ui.end_row();
                }
            }
        });
    }

    /// This session's spins in the current lobby (since the app opened or "New session").
    fn session_spins(&self) -> Vec<Spin> {
        self.history[self.session_start.min(self.history.len())..].iter().filter(|s| s.lobby == self.settings.lobby).cloned().collect()
    }

    fn session_net(&self) -> f64 {
        self.session_spins().iter().map(stats::spin_net).sum::<i64>() as f64 * self.settings.chip_value
    }

    /// Practice money for this session only, in Rob Run dollars.
    fn ui_money(&self, ui: &mut egui::Ui) -> bool {
        let net = self.session_net();
        let n = self.session_spins().len();
        let mut new_session = false;
        ui.horizontal(|ui| {
            ui.label(RichText::new("THIS SESSION (practice)").small().color(GOLD));
            let col = if net >= 0.0 { EMERALD } else { Color32::from_rgb(230, 110, 110) };
            ui.colored_label(col, RichText::new(stats::money(net)).strong());
            ui.label(RichText::new(format!("· {n} spins · {} chips", stats::money(self.settings.chip_value))).small());
            if self.settings.start_balance > 0.0 {
                ui.label(format!("· balance {}", stats::money(self.settings.start_balance + net)));
            }
            if ui.small_button("New session").clicked() {
                new_session = true;
            }
        });
        new_session
    }

    fn ui_practice(&mut self, ui: &mut egui::Ui) {
        if self.ui_money(ui) {
            self.session_start = self.history.len();
            log("Started a new session");
        }
        self.ui_outside(ui);
        ui.label(RichText::new("PRACTICE BET (nothing is placed)").small().color(GOLD));
        let bet = stats::practice_bet(&self.pred.picks, self.settings.practice_each_side, self.settings.practice_backup);
        if bet.is_empty() {
            ui.label("Starts with the first guess.");
        } else {
            ui.horizontal_wrapped(|ui| {
                ui.label(format!("Next spin, {} chips:", bet.len()));
                for &n in &bet {
                    Self::number_button(ui, n, 24.0, Some(&n) == self.pred.picks.first());
                }
            });
        }
        if !bet.is_empty() {
            let (o, c) = stats::best_outside(&self.pred.probs);
            ui.label(format!("Outside bet: {} ({:.0}% vs {:.0}% fair, pays {} to 1)", o.label(), c * 100.0, o.fair_chance() * 100.0, o.returns() - 1));
        }
        let spins = &self.session_spins();
        let op = stats::outside_summary(spins);
        if op.spins > 0 {
            let col = if op.net() >= 0 { EMERALD } else { Color32::from_rgb(230, 110, 110) };
            ui.colored_label(col, format!("Outside: {} bets · {} wins · net {:+} chips ({:+.1}%)", op.spins, op.hits, op.net(), op.net() as f64 * 100.0 / op.staked.max(1) as f64));
        }
        let p = stats::practice_summary(spins);
        if p.spins > 0 {
            let col = if p.net() >= 0 { EMERALD } else { Color32::from_rgb(230, 110, 110) };
            ui.colored_label(
                col,
                format!(
                    "{} practice bets · {} hits · {} chips staked · net {:+} chips ({:+.1}%)",
                    p.spins,
                    p.hits,
                    p.staked,
                    p.net(),
                    p.net() as f64 * 100.0 / p.staked.max(1) as f64
                ),
            );
            ui.label(RichText::new("A fair wheel averages −2.7% over time; only a result clearly above 0% means the picks have a real edge.").small().color(Color32::GRAY));
        }
    }

    fn ui_overlay(&mut self, ctx: &egui::Context) {
        if !self.settings.show_overlay {
            return;
        }
        let builder = egui::ViewportBuilder::default()
            .with_title("Prediction")
            .with_inner_size([210.0, 210.0])
            .with_always_on_top()
            .with_resizable(false);
        let mut close = false;
        ctx.show_viewport_immediate(egui::ViewportId::from_hash_of("prediction-box"), builder, |ui, _| {
            egui::CentralPanel::default().frame(egui::Frame::new().fill(PANEL).inner_margin(10.0)).show(ui, |ui| {
                ui.vertical_centered(|ui| {
                    let head = match self.active_profile {
                        Some((i, _, _)) => format!("{} detected", self.profiles[i].name),
                        None => self.settings.lobby.clone(),
                    };
                    ui.label(RichText::new(head).small().color(GOLD));
                    match self.pred.picks.first() {
                        Some(&top) => {
                            let chance = |i: usize| self.pred.pick_chances.get(i).copied().unwrap_or(0.0);
                            Self::number_button(ui, top, 52.0, true);
                            ui.horizontal(|ui| {
                                ui.spacing_mut().item_spacing.x = 3.0;
                                for &n in &self.pred.picks[1..] {
                                    Self::number_button(ui, n, 22.0, false);
                                }
                            });
                            Self::confidence_meter(ui, chance(0), 170.0);
                            let c = &self.pred.confidence;
                            ui.label(RichText::new(format!("this spin {:.0}% sure · {}/{} right", chance(0) * 100.0, c.top1, c.tries)).small());
                            let net = self.session_net();
                            let col = if net >= 0.0 { EMERALD } else { Color32::from_rgb(230, 110, 110) };
                            ui.colored_label(col, RichText::new(format!("session {}", stats::money(net))).small().strong());
                        }
                        None => {
                            ui.add_space(14.0);
                            ui.label(RichText::new("Collecting…").size(20.0).color(Color32::LIGHT_GRAY));
                            ui.label(RichText::new(format!("{} of 3 spins", self.history.iter().filter(|s| s.lobby == self.settings.lobby).count())).small());
                        }
                    }
                });
            });
            if ui.ctx().input(|i| i.viewport().close_requested()) {
                close = true;
            }
        });
        if close {
            self.settings.show_overlay = false;
            self.settings.save();
            log("Closed the prediction box");
        }
    }

    fn ui_picker(&mut self, ctx: &egui::Context) {
        let Some(pk) = &mut self.picker else { return };
        let mut done: Option<Option<Region>> = None;
        egui::Window::new("Drag a box around the winning-number display").collapsible(false).default_size([900.0, 560.0]).show(ctx, |ui| {
            ui.horizontal(|ui| {
                if ui.button("Use this area").clicked() {
                    done = Some(pk.rect.map(|r| {
                        let p0 = r.min.max(egui::pos2(0.0, 0.0));
                        let p1 = r.max.min(egui::pos2(pk.size.0 as f32, pk.size.1 as f32));
                        Region { x: p0.x as u32, y: p0.y as u32, w: (p1.x - p0.x).max(4.0) as u32, h: (p1.y - p0.y).max(4.0) as u32 }
                    }));
                }
                if ui.button("Cancel").clicked() {
                    done = Some(None);
                }
            });
            let avail = ui.available_size();
            let scale = (avail.x / pk.size.0 as f32).min(avail.y / pk.size.1 as f32).min(1.0);
            let resp = ui.add(egui::Image::new(&pk.tex).fit_to_exact_size(Vec2::new(pk.size.0 as f32 * scale, pk.size.1 as f32 * scale)).sense(egui::Sense::drag()));
            let to_img = |p: egui::Pos2| ((p - resp.rect.min) / scale).to_pos2();
            if resp.drag_started() {
                pk.drag_start = resp.interact_pointer_pos().map(to_img);
            }
            if let (Some(s), Some(cur)) = (pk.drag_start, resp.interact_pointer_pos()) {
                if resp.dragged() {
                    pk.rect = Some(egui::Rect::from_two_pos(s, to_img(cur)));
                }
            }
            if let Some(r) = pk.rect {
                let sr = egui::Rect::from_min_max(resp.rect.min + r.min.to_vec2() * scale, resp.rect.min + r.max.to_vec2() * scale);
                ui.painter().rect_stroke(sr, 0.0, egui::Stroke::new(2.0, GOLD), egui::StrokeKind::Outside);
            }
        });
        if let Some(res) = done {
            if let Some(r) = res {
                self.settings.region = r;
                self.settings.save();
                self.sync_watch();
                self.preview_tex = None;
                log(&format!("Watch area set to {r:?}"));
            }
            self.picker = None;
        }
    }
}

fn pct(a: usize, b: usize) -> f64 {
    if b == 0 { 0.0 } else { a as f64 * 100.0 / b as f64 }
}

impl eframe::App for App {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        if self.loading.is_some() {
            self.ui_loading(ui);
            return;
        }
        let ctx = ui.ctx().clone();
        if self.recenter > 0 {
            self.recenter -= 1;
            if self.recenter == 0 {
                if let Some(cmd) = egui::ViewportCommand::center_on_screen(&ctx) {
                    ctx.send_viewport_cmd(cmd);
                }
            } else {
                ctx.request_repaint_after(Duration::from_millis(50));
            }
        }
        self.check_show_flag(&ctx);
        self.handle_events();
        self.take_video_found();
        if let Some(p) = ctx.input(|i| i.raw.dropped_files.first().map(|f| f.path().to_path_buf())) {
            self.video.path = p.display().to_string();
            self.tab = Tab::Video;
            self.load_video(&ctx);
        }
        self.hotkeys(&ctx);

        let upd = self.update.lock().unwrap().clone();
        egui::Panel::top("top").show(ui, |ui| {
            ui.horizontal(|ui| {
                ui.add(egui::Image::new(&self.logo).fit_to_exact_size(Vec2::splat(26.0)));
                ui.label(RichText::new("Roulette Tracker").strong().size(17.0).color(GOLD));
                ui.add_space(16.0);
                ui.selectable_value(&mut self.tab, Tab::Tracker, "Tracker");
                ui.selectable_value(&mut self.tab, Tab::Stats, "Stats");
                ui.selectable_value(&mut self.tab, Tab::Video, "Import video");
                ui.selectable_value(&mut self.tab, Tab::Settings, "Settings");
            });
            match upd {
                UpdateState::Available(v) => {
                    ui.horizontal(|ui| {
                        ui.colored_label(EMERALD, format!("Update available: v{v}"));
                        if ui.button("Install update").clicked() {
                            log("User started update");
                            updater::download_and_install(self.update.clone(), v, ctx.clone());
                        }
                    });
                }
                UpdateState::Downloading(p) => {
                    ui.add(egui::ProgressBar::new(p).text("Downloading update…"));
                }
                _ => {}
            }
        });
        egui::Panel::bottom("log").show(ui, |ui| {
            egui::CollapsingHeader::new("Log").show(ui, |ui| {
                egui::ScrollArea::vertical().max_height(140.0).stick_to_bottom(true).show(ui, |ui| {
                    for l in util::mem_log().lock().unwrap().iter() {
                        ui.label(RichText::new(l).monospace().small());
                    }
                });
            });
        });
        egui::CentralPanel::default().show(ui, |ui| {
            egui::ScrollArea::vertical().show(ui, |ui| match self.tab {
                Tab::Tracker => self.ui_tracker(ui),
                Tab::Stats => self.ui_stats(ui),
                Tab::Video => self.ui_video(ui),
                Tab::Settings => self.ui_settings(ui),
            });
        });
        self.ui_picker(&ctx);
        self.ui_overlay(&ctx);
        ctx.request_repaint_after(Duration::from_millis(500));
    }
}
