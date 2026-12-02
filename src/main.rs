//! ReMouse Harvest: record a route once, then replay it to harvest and
//! deposit in a game the app cannot modify.
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]

mod autostart;
mod capture;
mod config;
mod input;
mod instance;
mod keys;
mod logging;
mod pixel;
mod player;
mod recorder;
mod route;
mod ui;
mod updater;
mod vision;

use std::collections::VecDeque;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::mpsc::{self, Receiver};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant};

use eframe::egui;

use config::{HotkeyKind, NamedConfig, Paths, Settings, Slot};
use input::{Hub, Msg};
use instance::Acquire;
use player::{End, Options, Plan, Report};
use vision::{Grid, Template};

pub const APP_NAME: &str = "ReMouse Harvest";
pub const WINDOW_SIZE: [f32; 2] = [720.0, 520.0];
pub const BOOT_SIZE: [f32; 2] = [420.0, 260.0];
/// The loading screen stays up at least this long.
const BOOT_MIN: Duration = Duration::from_millis(1200);
const BOOT_STAGE_MIN: Duration = Duration::from_millis(200);
const UPDATE_WAIT: Duration = Duration::from_secs(8);

/// Set by the panic hook and the stop hotkey path, so a panic can stop replay.
static PANIC_STOP: OnceLock<Arc<AtomicBool>> = OnceLock::new();

/// What the replay thread reports to the UI.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct RunStatus {
    pub running: bool,
    pub state: String,
    pub step: String,
    pub cycle: u32,
    pub deposited: u32,
    pub note: Option<String>,
    pub error: Option<String>,
    /// When the current step began (drives the regrow countdown ring).
    pub step_started: Option<std::time::Instant>,
}

/// The config the Run tab uses.
#[derive(Clone, Debug, PartialEq)]
pub struct Loaded {
    pub name: String,
    pub config: NamedConfig,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Tab {
    Run,
    Setup,
    Settings,
    Log,
}

pub struct UpdateState {
    pub available: Option<updater::UpdateInfo>,
    pub status: String,
    pub checking: bool,
    pub check_rx: Option<Receiver<Result<Option<updater::UpdateInfo>, String>>>,
    pub install_rx: Option<Receiver<(updater::UpdateInfo, Result<(), String>)>>,
    pub installing_version: Option<String>,
    pub progress: Arc<AtomicU32>,
}

/// Bag grid calibration in progress (Setup tab). Corners are set with F7.
#[derive(Clone, Debug, PartialEq)]
pub struct BagCal {
    pub active: bool,
    /// Centre of the top-left cell, once it has been hovered and F7 pressed.
    pub top_left: Option<(i32, i32)>,
    pub cols: u8,
    pub rows: u8,
}

impl Default for BagCal {
    fn default() -> Self {
        Self { active: false, top_left: None, cols: 6, rows: 9 }
    }
}

pub struct Boot {
    pub started: Instant,
    pub stage: usize,
    pub stage_started: Instant,
    pub update_wait_since: Option<Instant>,
    pub ready: bool,
    pub centred: bool,
}

pub const BOOT_STAGES: [&str; 5] = [
    "Loading settings…",
    "Loading pinned config…",
    "Starting input listener…",
    "Checking for updates…",
    "Ready",
];

pub struct App {
    pub paths: Paths,
    pub logs: logging::Ring,
    pub log_path: std::path::PathBuf,
    pub settings: Settings,
    saved: Settings,
    pub hub: Arc<Hub>,
    rx: Receiver<Msg>,
    pub run: Arc<Mutex<RunStatus>>,
    pub tab: Tab,
    pub loaded: Option<Loaded>,
    pub configs: Vec<String>,
    pub show_configs: bool,
    pub setup_slots: Vec<Slot>,
    pub setup_saved: bool,
    /// Bag scan being edited in Setup. For a loaded config it starts as that
    /// config's scan; "Save bag scan" writes it back.
    pub setup_bag_grid: Option<Grid>,
    pub setup_templates: Vec<Template>,
    pub bag_cal: BagCal,
    pub save_name: String,
    pub config_message: Option<String>,
    pub notice: String,
    pub input_error: Option<String>,
    pub rebind_error: Option<String>,
    pub rebind_ui: Option<HotkeyKind>,
    pub autostart_error: Option<String>,
    pub update: UpdateState,
    pub boot: Boot,
    pub window_pos: Option<[f32; 2]>,
    pub ran_once: bool,
    pub settings_warning: Option<String>,
    _instance: Option<instance::Instance>,
    version: &'static str,
}

impl App {
    #[allow(clippy::too_many_arguments)]
    fn new(
        cc: &eframe::CreationContext<'_>,
        paths: Paths,
        logs: logging::Ring,
        log_path: std::path::PathBuf,
        settings: Settings,
        settings_warning: Option<String>,
        hub: Arc<Hub>,
        rx: Receiver<Msg>,
        instance: Option<instance::Instance>,
    ) -> Self {
        let ctx = &cc.egui_ctx;
        ui::apply_theme(ctx);
        hub.set_context(ctx.clone());
        hub.set_hotkeys(settings.hotkeys);
        let now = Instant::now();
        Self {
            paths,
            logs,
            log_path,
            saved: settings.clone(),
            settings,
            hub,
            rx,
            run: Arc::new(Mutex::new(RunStatus::default())),
            tab: Tab::Run,
            loaded: None,
            configs: Vec::new(),
            show_configs: false,
            setup_slots: Vec::new(),
            setup_saved: false,
            setup_bag_grid: None,
            setup_templates: Vec::new(),
            bag_cal: BagCal::default(),
            save_name: String::new(),
            config_message: None,
            notice: String::new(),
            input_error: None,
            rebind_error: None,
            rebind_ui: None,
            autostart_error: None,
            update: UpdateState {
                available: None,
                status: "Not checked yet.".to_string(),
                checking: false,
                check_rx: None,
                install_rx: None,
                installing_version: None,
                progress: Arc::new(AtomicU32::new(0)),
            },
            boot: Boot { started: now, stage: 0, stage_started: now, update_wait_since: None, ready: false, centred: false },
            window_pos: None,
            ran_once: false,
            settings_warning,
            _instance: instance,
            version: env!("CARGO_PKG_VERSION"),
        }
    }

    /// Saves settings now (used on exit and after changes).
    pub fn save_settings_now(&mut self) {
        match config::save_settings(&self.paths, &self.settings) {
            Ok(()) => self.saved = self.settings.clone(),
            Err(e) => {
                log::error!("Settings not saved: {e}");
                self.notice = format!("Settings were not saved: {e}");
            }
        }
    }

    fn refresh_configs(&mut self) {
        self.configs = config::list_configs(&self.paths);
    }

    /// Makes `name` the config the Run tab uses. Its bag scan becomes the
    /// working copy in Setup.
    fn set_loaded(&mut self, name: String, config: NamedConfig) {
        self.setup_bag_grid = config.bag_grid;
        self.setup_templates = config.templates.clone();
        self.loaded = Some(Loaded { name, config });
    }

    // ----- boot --------------------------------------------------------

    /// Runs one loading stage at a time, so each stage is visible.
    fn boot_step(&mut self, ctx: &egui::Context) {
        let now = Instant::now();
        let stage_age = now.duration_since(self.boot.stage_started);
        match self.boot.stage {
            0 => {
                if stage_age >= BOOT_STAGE_MIN {
                    if let Some(w) = self.settings_warning.take() {
                        log::warn!("{w}");
                    }
                    self.boot_next();
                }
            }
            1 => {
                if stage_age >= BOOT_STAGE_MIN {
                    self.refresh_configs();
                    if let Some(name) = self.settings.pinned_config.clone() {
                        match config::load_config(&self.paths, &name) {
                            Ok(config) => {
                                log::info!("Loaded pinned config '{name}'");
                                self.set_loaded(name, config);
                            }
                            Err(e) => {
                                log::error!("Pinned config not loaded: {e}");
                                self.notice = e;
                            }
                        }
                    }
                    self.boot_next();
                }
            }
            2 => {
                if stage_age >= BOOT_STAGE_MIN {
                    input::spawn(self.hub.clone());
                    let focus_ctx = ctx.clone();
                    instance::watch_focus_requests(self.paths.clone(), move || {
                        focus_ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
                        focus_ctx.request_repaint();
                    });
                    self.boot_next();
                }
            }
            3 => {
                if self.boot.update_wait_since.is_none() {
                    self.boot.update_wait_since = Some(now);
                    self.start_update_check();
                }
                let waited = self.boot.update_wait_since.map(|t| now.duration_since(t)).unwrap_or_default();
                let done = self.update.check_rx.is_none() || waited >= UPDATE_WAIT;
                if done && stage_age >= BOOT_STAGE_MIN {
                    self.boot_next();
                }
            }
            _ => {
                if now.duration_since(self.boot.started) >= BOOT_MIN {
                    self.finish_boot(ctx);
                }
            }
        }
    }

    fn boot_next(&mut self) {
        self.boot.stage += 1;
        self.boot.stage_started = Instant::now();
    }

    fn finish_boot(&mut self, ctx: &egui::Context) {
        ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(true));
        ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(WINDOW_SIZE.into()));
        match self.settings.last_window {
            Some(p) => ctx.send_viewport_cmd(egui::ViewportCommand::OuterPosition(egui::pos2(p.x, p.y))),
            None => centre(ctx, WINDOW_SIZE),
        }
        self.boot.ready = true;
        log::info!("Ready");
    }

    // ----- update --------------------------------------------------------

    fn start_update_check(&mut self) {
        if self.update.checking {
            return;
        }
        log::info!("Checking for updates");
        self.update.checking = true;
        self.update.status = "Checking for updates…".to_string();
        let (tx, rx) = mpsc::channel();
        self.update.check_rx = Some(rx);
        let hub = self.hub.clone();
        let spawned = std::thread::Builder::new().name("update-check".into()).spawn(move || {
            let result = updater::check();
            let _ = tx.send(result);
            hub.repaint();
        });
        if let Err(e) = spawned {
            self.update.checking = false;
            self.update.check_rx = None;
            self.update.status = format!("Couldn't check for updates ({e}).");
        }
    }

    fn poll_update(&mut self) {
        if let Some(rx) = &self.update.check_rx {
            if let Ok(result) = rx.try_recv() {
                self.update.check_rx = None;
                self.update.checking = false;
                match result {
                    Ok(Some(info)) => {
                        log::info!("Update available: v{}", info.version);
                        self.update.status = format!("Version {} is available.", info.version);
                        self.update.available = Some(info);
                    }
                    Ok(None) => {
                        log::info!("App is up to date");
                        self.update.status = "You have the latest version.".to_string();
                        self.update.available = None;
                    }
                    Err(e) => {
                        log::warn!("Update check failed: {e}");
                        self.update.status = format!("Couldn't check for updates: {e}");
                    }
                }
            }
        }
        if let Some(rx) = &self.update.install_rx {
            if let Ok((info, result)) = rx.try_recv() {
                self.update.install_rx = None;
                self.update.installing_version = None;
                match result {
                    Ok(()) => {
                        log::info!("Update to v{} is installing; closing so the installer can run", info.version);
                        self.save_settings_now();
                        std::process::exit(0);
                    }
                    Err(e) => {
                        log::error!("Update install failed: {e}");
                        self.update.status = format!("Update failed: {e}");
                        self.update.available = Some(info);
                    }
                }
            }
        }
    }

    fn start_install(&mut self) {
        let Some(info) = self.update.available.take() else {
            return;
        };
        log::info!("User chose to install v{}", info.version);
        self.update.progress.store(0, Ordering::Relaxed);
        self.update.installing_version = Some(info.version.clone());
        self.update.status = format!("Downloading version {}…", info.version);
        let (tx, rx) = mpsc::channel();
        self.update.install_rx = Some(rx);
        let progress = self.update.progress.clone();
        let hub = self.hub.clone();
        let spawned = std::thread::Builder::new().name("update-install".into()).spawn(move || {
            let result = updater::download_and_install(&info, progress);
            let _ = tx.send((info, result));
            hub.repaint();
        });
        if spawned.is_err() {
            self.update.install_rx = None;
            self.update.installing_version = None;
            self.update.status = "Couldn't start the download.".to_string();
        }
    }

    // ----- messages from the input listener -------------------------------

    fn handle_msg(&mut self, msg: Msg) {
        match msg {
            Msg::Start => self.start_run("F-key"),
            Msg::Stop => {
                if self.hub.playing.load(Ordering::SeqCst) {
                    log::info!("Stop requested by hotkey");
                    self.notice = "Stopping…".to_string();
                }
            }
            Msg::RecordingStarted => {
                if !self.setup_slots.is_empty() {
                    log::info!("New recording: {} unsaved inventory slot(s) dropped", self.setup_slots.len());
                }
                self.setup_slots.clear();
                self.config_message = None;
                self.bag_cal.active = false;
            }
            Msg::Rebound(kind, code) => {
                self.rebind_ui = None;
                let mut candidate = self.settings.hotkeys;
                kind.set(&mut candidate, code);
                match config::check_hotkey(&self.settings.hotkeys, kind, code) {
                    Ok(()) => {
                        log::info!("Hotkey '{}' set to {}", kind.label(), keys::name(code));
                        self.settings.hotkeys = candidate;
                        self.rebind_error = None;
                        self.hub.set_hotkeys(candidate);
                    }
                    Err(e) => {
                        log::warn!("Hotkey change refused: {e}");
                        self.rebind_error = Some(e);
                    }
                }
            }
            Msg::RebindCancelled => {
                self.rebind_ui = None;
                log::info!("Hotkey change cancelled");
            }
            Msg::SlotAt(x, y) => self.slot_key_at(x, y),
            Msg::TeachAt(x, y) => self.teach_bag_template(x, y),
            Msg::Notice(text) => {
                log::info!("{text}");
                self.notice = text;
            }
            Msg::InputError(text) => self.input_error = Some(text),
        }
    }

    /// The slot key does two jobs: it sets a bag grid corner while calibrating,
    /// and otherwise records an inventory slot once a route is recorded.
    fn slot_key_at(&mut self, x: i32, y: i32) {
        if self.bag_cal.active {
            self.bag_calibration_corner(x, y);
            return;
        }
        let finished = self.hub.lock().recorder.finished().is_some();
        if finished {
            self.record_slot(x, y);
        } else {
            self.notice = "Record a route first, then hover an inventory slot and press the slot key.".to_string();
        }
    }

    fn bag_calibration_corner(&mut self, x: i32, y: i32) {
        match self.bag_cal.top_left {
            None => {
                self.bag_cal.top_left = Some((x, y));
                self.notice = format!("Top-left bag cell set at {x}, {y}. Now hover the bottom-right bag cell and press F7.");
                log::info!("Bag grid: top-left cell at {x},{y}");
            }
            Some(tl) => {
                let (cols, rows) = (self.bag_cal.cols, self.bag_cal.rows);
                match Grid::from_corners(tl, (x, y), cols, rows) {
                    Ok(grid) => {
                        log::info!(
                            "Bag grid calibrated: {cols} x {rows} cells from {},{} to {x},{y}",
                            tl.0,
                            tl.1
                        );
                        self.notice = format!("Bag grid set: {cols} x {rows} cells. Teach a plant bag next.");
                        self.setup_bag_grid = Some(grid);
                        self.bag_cal = BagCal { cols, rows, ..BagCal::default() };
                    }
                    Err(e) => {
                        log::warn!("Bag grid not set: {e}");
                        self.notice = e;
                        self.bag_cal.top_left = None;
                    }
                }
            }
        }
    }

    /// Teach hotkey: learns the hovered cell's centre as a plant template.
    fn teach_bag_template(&mut self, x: i32, y: i32) {
        let Some(grid) = self.setup_bag_grid else {
            self.notice = "Set the bag grid first (Setup tab, Bag scan).".to_string();
            return;
        };
        if self.setup_templates.len() >= vision::MAX_TEMPLATES {
            self.notice = format!("Up to {} plant templates. Remove one first.", vision::MAX_TEMPLATES);
            return;
        }
        let Some((col, row)) = grid.cell_at(x, y) else {
            self.notice = "Hover over a bag cell, then press the teach key.".to_string();
            return;
        };
        let (bx, by, bw, bh) = grid.bounds();
        let Some(img) = capture::screen_rect(bx, by, bw, bh) else {
            self.notice = "This system cannot capture the screen, so a plant bag cannot be taught here.".to_string();
            log::warn!("Teach skipped: no screen capture");
            return;
        };
        match vision::template_from_cell(&img, (bx, by), &grid, col, row) {
            Some(t) => {
                log::info!("Plant template {} taught from cell {},{}", self.setup_templates.len() + 1, col + 1, row + 1);
                self.setup_templates.push(t);
                self.notice = format!("Plant template {} taught from row {}, column {}.", self.setup_templates.len(), row + 1, col + 1);
            }
            None => self.notice = "That cell is too close to the edge of the screen to read.".to_string(),
        }
    }

    fn save_bag_to_loaded(&mut self) {
        let Some(loaded) = self.loaded.as_mut() else {
            return;
        };
        loaded.config.bag_grid = self.setup_bag_grid;
        loaded.config.templates = self.setup_templates.clone();
        let name = loaded.name.clone();
        match config::save_config(&self.paths, &name, &loaded.config) {
            Ok(()) => {
                log::info!("Bag scan saved to config '{name}'");
                self.notice = format!("Bag scan saved to \"{name}\".");
            }
            Err(e) => {
                log::error!("Bag scan not saved: {e}");
                self.notice = format!("Bag scan not saved: {e}");
            }
        }
    }

    fn record_slot(&mut self, x: i32, y: i32) {
        let reference = pixel::read_pixel(x, y);
        let slot = Slot { x, y, reference };
        let colour = match reference {
            Some([r, g, b]) => format!("colour {r},{g},{b}"),
            None => "colour not readable here".to_string(),
        };
        log::info!("Inventory slot {} recorded at {x},{y} ({colour})", self.setup_slots.len() + 1);
        self.setup_slots.push(slot);
        self.notice = format!("Slot {} recorded at {x}, {y}.", self.setup_slots.len());
    }

    // ----- actions --------------------------------------------------------

    pub fn start_run(&mut self, source: &str) {
        if self.hub.playing.load(Ordering::SeqCst) {
            self.notice = "A run is already going.".to_string();
            return;
        }
        if self.hub.lock().recorder.is_recording() {
            self.notice = "Finish or cancel the recording before starting a run.".to_string();
            return;
        }
        let Some(loaded) = self.loaded.clone() else {
            self.notice = "No config loaded. Click Load config on the Run tab, or record one in Setup.".to_string();
            log::warn!("Start ({source}) ignored: no config loaded");
            return;
        };
        if loaded.config.route.segments.is_empty() {
            self.notice = format!("Config \"{}\" has no route. Record one in Setup.", loaded.name);
            log::warn!("Start ({source}) ignored: config '{}' has no route", loaded.name);
            return;
        }
        let s = &self.settings;
        let plan = Plan {
            route: loaded.config.route.clone(),
            slots: loaded.config.inventory_slots.clone(),
            bag_grid: loaded.config.bag_grid,
            templates: loaded.config.templates.clone(),
            opts: Options {
                table_wait_ms: s.table_wait_ms,
                regrow_wait_ms: s.regrow_wait_secs * 1000,
                harvest_key: s.hotkeys.harvest,
                click_button: s.click_button.index(),
                color_filter: s.color_filter,
                tolerance: s.tolerance,
                match_threshold: s.match_threshold,
                close_key: s.close_key,
                anti_afk: s.anti_afk,
                anti_afk_every_ms: s.anti_afk_every_secs * 1000,
            },
        };
        log::info!(
            "Run started ({source}): config '{}', {} segments, {} slots, bag scan {} ({} template(s))",
            loaded.name,
            plan.route.segments.len(),
            plan.slots.len(),
            if plan.bag_grid.is_some() { "on" } else { "off" },
            plan.templates.len()
        );
        self.hub.stop.store(false, Ordering::SeqCst);
        self.hub.playing.store(true, Ordering::SeqCst);
        self.ran_once = true;
        {
            let mut r = self.run.lock().unwrap_or_else(|p| p.into_inner());
            *r = RunStatus {
                running: true,
                state: "Starting…".to_string(),
                step: "Starting…".to_string(),
                ..RunStatus::default()
            };
        }
        self.notice = "Run started.".to_string();

        let hub = self.hub.clone();
        let run = self.run.clone();
        let spawned = std::thread::Builder::new().name("replay".into()).spawn(move || {
            let result = match player::EnigoOutput::new() {
                Ok(mut out) => {
                    let stop = hub.stop.clone();
                    let mut report = |r: Report| {
                        apply_report(&run, &r);
                        hub.repaint();
                    };
                    player::run(&plan, &mut out, &stop, None, &mut report)
                }
                Err(e) => Err(e),
            };
            finish_run(&hub, &run, result);
        });
        if let Err(e) = spawned {
            self.hub.playing.store(false, Ordering::SeqCst);
            let mut r = self.run.lock().unwrap_or_else(|p| p.into_inner());
            r.running = false;
            r.error = Some(format!("Couldn't start the replay thread ({e})."));
            log::error!("Replay thread not started: {e}");
        }
    }

    pub fn stop_run(&mut self, source: &str) {
        log::info!("Stop requested ({source})");
        self.hub.stop.store(true, Ordering::SeqCst);
        self.notice = "Stopping…".to_string();
    }

    pub fn load_named(&mut self, name: &str) {
        match config::load_config(&self.paths, name) {
            Ok(config) => {
                log::info!("Config '{name}' loaded");
                self.notice = format!("Loaded \"{name}\".");
                self.set_loaded(name.to_string(), config);
            }
            Err(e) => {
                log::error!("{e}");
                self.notice = e;
            }
        }
    }

    pub fn set_pinned(&mut self, name: Option<String>) {
        match &name {
            Some(n) => log::info!("Config '{n}' pinned to load at start"),
            None => log::info!("Pinned config cleared"),
        }
        self.settings.pinned_config = name;
    }

    pub fn save_setup_config(&mut self) {
        let name = match config::sanitize_name(&self.save_name) {
            Ok(n) => n,
            Err(e) => {
                self.config_message = Some(e);
                return;
            }
        };
        let route = match self.hub.lock().recorder.finished().cloned() {
            Some(r) => r,
            None => {
                self.config_message = Some("Record a route first.".to_string());
                return;
            }
        };
        let exists = self.paths.config_file(&name).exists();
        let is_loaded = self.loaded.as_ref().is_some_and(|l| l.name == name);
        if exists && !is_loaded {
            self.config_message = Some(format!(
                "A config named \"{name}\" already exists. Pick another name, or load it first to replace it."
            ));
            return;
        }
        let config = NamedConfig {
            route,
            inventory_slots: self.setup_slots.clone(),
            bag_grid: self.setup_bag_grid,
            templates: self.setup_templates.clone(),
        };
        match config::save_config(&self.paths, &name, &config) {
            Ok(()) => {
                log::info!(
                    "Config '{name}' saved with {} slots and bag scan {}",
                    config.inventory_slots.len(),
                    if config.bag_grid.is_some() { "on" } else { "off" }
                );
                self.config_message = Some(format!("Saved \"{name}\"."));
                self.notice = format!("Saved \"{name}\".");
                self.set_loaded(name, config);
                self.hub.lock().recorder.discard();
                self.setup_slots.clear();
                self.setup_saved = true;
                self.refresh_configs();
            }
            Err(e) => {
                log::error!("Config not saved: {e}");
                self.config_message = Some(format!("Not saved: {e}"));
            }
        }
    }

    pub fn discard_recording(&mut self) {
        log::info!("Recording discarded by user");
        self.hub.lock().recorder.discard();
        self.setup_slots.clear();
        self.config_message = None;
        self.notice = "Recording discarded.".to_string();
    }

    pub fn tables_done(&mut self) {
        log::info!("User pressed Tables done");
        let out = self.hub.lock().recorder.tables_done();
        if let recorder::Output::TablesDone(n) = out {
            self.notice = format!("{n} table(s) marked. Walk to Deposit and press the Mark key.");
        }
    }

    fn apply_action(&mut self, action: ui::Action) {
        use ui::Action as A;
        match action {
            A::StartRun => self.start_run("button"),
            A::StopRun => self.stop_run("button"),
            A::ToggleConfigs => {
                self.show_configs = !self.show_configs;
                self.refresh_configs();
            }
            A::CloseConfigs => self.show_configs = false,
            A::LoadConfig(name) => self.load_named(&name),
            A::PinConfig(name) => self.set_pinned(name),
            A::SaveConfig => self.save_setup_config(),
            A::DiscardRecording => self.discard_recording(),
            A::TablesDone => self.tables_done(),
            A::RemoveSlot(i) => {
                if i < self.setup_slots.len() {
                    self.setup_slots.remove(i);
                    log::info!("Inventory slot {} removed", i + 1);
                }
            }
            A::BeginBagCalibration => {
                log::info!("Bag grid calibration started");
                self.bag_cal.active = true;
                self.bag_cal.top_left = None;
                self.notice = "Hover the centre of the top-left bag cell and press F7.".to_string();
            }
            A::CancelBagCalibration => {
                self.bag_cal.active = false;
                self.bag_cal.top_left = None;
                self.notice = "Bag grid calibration cancelled.".to_string();
            }
            A::RemoveTemplate(i) => {
                if i < self.setup_templates.len() {
                    self.setup_templates.remove(i);
                    log::info!("Plant template {} removed", i + 1);
                }
            }
            A::SaveBagToLoaded => self.save_bag_to_loaded(),
            A::BeginRebind(kind) => {
                log::info!("Waiting for a new key for '{}'", kind.label());
                self.rebind_error = None;
                self.rebind_ui = Some(kind);
                self.hub.lock().rebind = Some(kind);
            }
            A::SetAutostart(on) => {
                log::info!("Start with OS set to {on}");
                match autostart::set_enabled(on) {
                    Ok(()) => {
                        self.autostart_error = None;
                        self.settings.start_with_os = on;
                    }
                    Err(e) => {
                        log::error!("{e}");
                        self.autostart_error = Some(e);
                    }
                }
            }
            A::OpenLogs => {
                log::info!("User opened the log folder");
                if let Err(e) = autostart::open_folder(&self.paths.logs_dir()) {
                    log::error!("{e}");
                    self.notice = e;
                }
            }
            A::OpenConfigs => {
                log::info!("User opened the configs folder");
                if let Err(e) = autostart::open_folder(&self.paths.configs_dir()) {
                    log::error!("{e}");
                    self.notice = e;
                }
            }
            A::CheckUpdates => {
                log::info!("User pressed Check now");
                self.start_update_check();
            }
            A::InstallUpdate => self.start_install(),
            A::SetTab(t) => {
                // Corner presses only count on the Setup tab.
                if t != Tab::Setup {
                    self.bag_cal.active = false;
                }
                self.tab = t;
            }
        }
    }

    /// Writes settings when they changed and pushes hotkeys to the listener.
    fn sync_settings(&mut self) {
        if self.settings != self.saved {
            let hotkeys_changed = self.settings.hotkeys != self.saved.hotkeys;
            if hotkeys_changed {
                self.hub.set_hotkeys(self.settings.hotkeys);
            }
            self.save_settings_now();
        }
    }
}

fn apply_report(run: &Arc<Mutex<RunStatus>>, report: &Report) {
    let mut r = run.lock().unwrap_or_else(|p| p.into_inner());
    match report {
        Report::Step(s) => {
            log::info!("Run step: {s}");
            r.step = s.clone();
            r.step_started = Some(std::time::Instant::now());
        }
        Report::Cycle(n) => {
            log::info!("Run cycle {n}");
            r.cycle = *n;
            r.state = format!("Harvesting, cycle {n}");
        }
        Report::Deposited(n) => {
            r.deposited = *n;
        }
        Report::Note(s) => {
            log::info!("Run note: {s}");
            r.note = Some(s.clone());
        }
    }
}

fn finish_run(hub: &Hub, run: &Arc<Mutex<RunStatus>>, result: Result<End, String>) {
    hub.playing.store(false, Ordering::SeqCst);
    let mut r = run.lock().unwrap_or_else(|p| p.into_inner());
    r.running = false;
    match result {
        Ok(End::Stopped) => {
            log::info!("Run stopped");
            r.state = "Stopped.".to_string();
        }
        Ok(End::Finished) => {
            log::info!("Run finished");
            r.state = "Finished.".to_string();
        }
        Err(e) => {
            log::error!("Run stopped with an error: {e}");
            r.state = "Stopped because of an error.".to_string();
            r.error = Some(e);
        }
    }
    drop(r);
    hub.repaint();
}

/// Centres the window on the monitor when its size is known.
fn centre(ctx: &egui::Context, size: [f32; 2]) {
    if let Some(m) = ctx.input(|i| i.viewport().monitor_size) {
        let x = ((m.x - size[0]) / 2.0).max(0.0);
        let y = ((m.y - size[1]) / 2.0).max(0.0);
        ctx.send_viewport_cmd(egui::ViewportCommand::OuterPosition(egui::pos2(x, y)));
    }
}

impl eframe::App for App {
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        // Messages from the input listener.
        while let Ok(msg) = self.rx.try_recv() {
            self.handle_msg(msg);
        }
        self.poll_update();
        // The loading screen runs first and is the only thing drawn until ready.
        if !self.boot.ready {
            if !self.boot.centred && ctx.input(|i| i.viewport().monitor_size).is_some() {
                centre(ctx, BOOT_SIZE);
                self.boot.centred = true;
            }
            self.boot_step(ctx);
            if !self.boot.ready {
                ui::draw_boot(ctx, self.boot.stage, self.version);
                ctx.request_repaint_after(Duration::from_millis(30));
                return;
            }
            ctx.request_repaint();
        }

        self.sync_settings();
        self.hub.typing.store(ctx.wants_keyboard_input(), Ordering::SeqCst);
        if let Some(rect) = ctx.input(|i| i.viewport().outer_rect) {
            self.window_pos = Some([rect.min.x, rect.min.y]);
        }

        let mut actions = Vec::new();
        ui::draw_main(self, ctx, &mut actions);
        for a in actions {
            self.apply_action(a);
        }

        // Only busy states need regular repaints; otherwise repaint on events.
        let running = self.hub.playing.load(Ordering::SeqCst);
        let recording = self.hub.lock().recorder.is_recording();
        let installing = self.update.install_rx.is_some();
        if running || recording {
            ctx.request_repaint_after(Duration::from_millis(250));
        } else if installing || self.update.check_rx.is_some() {
            ctx.request_repaint_after(Duration::from_millis(100));
        }
    }

    fn on_exit(&mut self, _gl: Option<&eframe::glow::Context>) {
        self.hub.stop.store(true, Ordering::SeqCst);
        player::release_all_held_now();
        if let Some(p) = self.window_pos {
            self.settings.last_window = Some(config::WindowPos { x: p[0], y: p[1] });
        }
        self.save_settings_now();
        log::info!("{APP_NAME} closed");
    }
}

fn window_icon() -> Option<egui::IconData> {
    let bytes = include_bytes!("../assets/icon.png");
    match image::load_from_memory_with_format(bytes, image::ImageFormat::Png) {
        Ok(img) => {
            let rgba = img.to_rgba8();
            let (width, height) = rgba.dimensions();
            Some(egui::IconData { rgba: rgba.into_raw(), width, height })
        }
        Err(e) => {
            log::warn!("Window icon could not be read: {e}");
            None
        }
    }
}

fn install_panic_hook() {
    std::panic::set_hook(Box::new(|info| {
        log::error!("PANIC: {info}");
        if let Some(flag) = PANIC_STOP.get() {
            flag.store(true, Ordering::SeqCst);
        }
        player::release_all_held_now();
        eprintln!("{APP_NAME} crashed: {info}");
        std::process::exit(1);
    }));
}

fn main() {
    let paths = Paths::default_root();
    let (ring, log_path) = match logging::init(&paths.logs_dir()) {
        Ok(v) => v,
        Err(e) => {
            eprintln!("logging unavailable: {e}");
            (Arc::new(Mutex::new(VecDeque::new())), paths.logs_dir().join(logging::LOG_FILE_NAME))
        }
    };
    install_panic_hook();
    log::info!(
        "{APP_NAME} v{} (branch {}) starting on {}",
        env!("CARGO_PKG_VERSION"),
        option_env!("APP_BRANCH").unwrap_or("dev"),
        std::env::consts::OS
    );
    log::info!("Data folder: {}", paths.root.display());

    let instance = match instance::acquire(&paths) {
        Ok(Acquire::First(i)) => Some(i),
        Ok(Acquire::AlreadyRunning) => {
            log::info!("Another copy is already running. Asked it to come to the front.");
            return;
        }
        Err(e) => {
            log::error!("Single-instance check failed, continuing anyway: {e}");
            None
        }
    };

    let (settings, settings_warning) = config::load_settings(&paths);
    let (tx, rx) = mpsc::channel();
    let hub = Arc::new(Hub::new(settings.hotkeys, tx));
    let _ = PANIC_STOP.set(hub.stop.clone());

    let mut viewport = egui::ViewportBuilder::default()
        .with_title(APP_NAME)
        .with_inner_size(BOOT_SIZE)
        .with_decorations(false)
        .with_resizable(false);
    if let Some(icon) = window_icon() {
        viewport = viewport.with_icon(Arc::new(icon));
    }
    let options = eframe::NativeOptions {
        viewport,
        renderer: eframe::Renderer::Glow,
        ..Default::default()
    };

    let result = eframe::run_native(
        APP_NAME,
        options,
        Box::new(move |cc| {
            Ok(Box::new(App::new(cc, paths, ring, log_path, settings, settings_warning, hub, rx, instance)))
        }),
    );
    if let Err(e) = result {
        log::error!("The window could not be opened: {e}");
        eprintln!("{APP_NAME}: the window could not be opened: {e}");
    }
}
