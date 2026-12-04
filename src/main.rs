//! Greenhouse: record a route once, then replay it to harvest and
//! deposit in a game the app cannot modify.
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]

mod account;
mod titlebar;
mod appkey;
mod autostart;
mod configsync;
mod beta;
mod capture;
mod config;
mod debug;
mod input;
mod hwid;
mod instance;
mod kit;
mod licence;
mod keys;
mod logging;
mod nav;
mod overlay;
mod server;
mod player;
mod recorder;
mod route;
mod stats;
mod ui;
mod ui_account;
mod updater;
mod vision;

use std::collections::VecDeque;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::mpsc::{self, Receiver};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant};

use eframe::egui;

use config::{HotkeyKind, NamedConfig, Paths, Settings};
use input::{Hub, Msg};
use instance::Acquire;
use player::{Aim, End, Options, Plan, Report};
use route::PointKind;

pub const APP_NAME: &str = "Greenhouse";
pub const WINDOW_SIZE: [f32; 2] = [720.0, 520.0];
pub const BOOT_SIZE: [f32; 2] = [420.0, 260.0];
/// The loading screen stays up at least this long.
const BOOT_MIN: Duration = Duration::from_millis(1200);
const BOOT_STAGE_MIN: Duration = Duration::from_millis(200);
const UPDATE_WAIT: Duration = Duration::from_secs(8);
/// How often the Run tab checks for the game window.
const GAME_POLL: Duration = Duration::from_secs(2);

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
    /// The view check in progress (drives the point dots).
    pub aim: Option<Aim>,
    /// Why the run is paused, while it is (the pause key, or ROB RUN not in front).
    pub paused: Option<String>,
    /// The debug folder of the last capture, for "Open debug folder".
    pub debug_folder: Option<std::path::PathBuf>,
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

/// What the game-window poll last found. Shown on the Run tab.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum GameStatus {
    Checking,
    /// The client area's width and height in pixels.
    Found(u32, u32),
    NotFound,
    /// This system cannot find game windows.
    Unsupported,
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
    pub setup_saved: bool,
    pub game: Arc<Mutex<GameStatus>>,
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
    overlay: overlay::Overlay,
    version: &'static str,
    /// The Test tools' results and their worker thread.
    pub test: beta::TestState,
    /// True while the safe detection window is open.
    pub detection_open: bool,
    /// Bags clicked this session, by rarity, and the same kept for life (saved in settings).
    pub bags_session: Arc<Mutex<stats::Tally>>,
    pub bags_lifetime: Arc<Mutex<stats::Tally>>,
    /// Run time before the run going now, in seconds, and when that run began.
    pub run_secs: f64,
    pub run_since: Option<Instant>,
    /// The account: sign-in, the licence and the detection kit (see account.rs).
    pub account: account::Account,
    /// What the sign-in screens have typed.
    pub gate: ui_account::Form,
    /// The config whose Delete was clicked, waiting for "Yes, delete".
    pub confirm_delete: Option<String>,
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
        let game = Arc::new(Mutex::new(GameStatus::Checking));
        spawn_game_poll(hub.clone(), game.clone());
        let wake_hub = hub.clone();
        let account = account::spawn(paths.clone(), Arc::new(move || wake_hub.repaint()));
        let gate = ui_account::Form::new(settings.account_email.clone());
        let bags_lifetime = Arc::new(Mutex::new(settings.lifetime.clone()));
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
            setup_saved: false,
            game,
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
            test: beta::TestState::default(),
            detection_open: false,
            bags_session: Arc::new(Mutex::new(stats::Tally::default())),
            bags_lifetime,
            run_secs: 0.0,
            run_since: None,
            account,
            gate,
            confirm_delete: None,
            settings_warning,
            _instance: instance,
            overlay: overlay::Overlay::new(),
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
        ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(false));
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
            Msg::Marked(kind) => self.overlay.flash(player::point_name(kind)),
            Msg::Start => self.start_run("F-key"),
            Msg::Stop => {
                if self.hub.playing.load(Ordering::SeqCst) {
                    log::info!("Stop requested by hotkey");
                    self.notice = "Stopping…".to_string();
                }
            }
            Msg::RecordingStarted => self.config_message = None,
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
            Msg::Notice(text) => {
                log::info!("{text}");
                self.notice = text;
            }
            Msg::InputError(text) => self.input_error = Some(text),
        }
    }

    // ----- actions --------------------------------------------------------

    pub fn start_run(&mut self, source: &str) {
        self.start_with(source, None);
    }

    /// Starts a run. `walk` is None for a normal run; `Some(to)` walks from Home
    /// to the route index `to` (None: just the Home check) and stops there. A
    /// walk harvests, deposits and regrows nothing.
    fn start_with(&mut self, source: &str, walk: Option<Option<usize>>) {
        if self.hub.playing.load(Ordering::SeqCst) {
            self.notice = "A run is already going.".to_string();
            return;
        }
        let Some(kit) = self.account.kit.clone() else {
            self.notice = "Sign in to use the macro.".to_string();
            log::warn!("Start ({source}) ignored: not signed in");
            return;
        };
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
        if cfg!(windows) && capture::find_game_window().is_none() {
            log::warn!("Start ({source}) ignored: ROB RUN.exe is not open");
            self.notice = player::GAME_NOT_OPEN.to_string();
            return;
        }
        let s = &self.settings;
        let walking = walk.is_some();
        let plan = Plan {
            route: match walk {
                None => loaded.config.route.clone(),
                Some(to) => player::walk_route(&loaded.config.route, to),
            },
            opts: Options {
                table_wait_ms: s.table_wait_ms,
                regrow_wait_ms: s.regrow_wait_secs * 1000,
                harvest_key: s.hotkeys.harvest,
                click_button: s.click_button.index(),
                close_key: s.close_key,
                anti_afk: s.anti_afk,
                anti_afk_every_ms: s.anti_afk_every_mins * 60_000,
                visual_correction: s.visual_correction,
                seed: run_seed(),
                stop_after_cycles: s.stop_after_cycles,
                stop_after_hours: s.stop_after_hours,
                walk_only: walking,
                kit,
            },
        };
        log::info!("Run started ({source}): config '{}', {} segments", loaded.name, plan.route.segments.len());
        self.hub.stop.store(false, Ordering::SeqCst);
        self.hub.pause.store(false, Ordering::SeqCst);
        // Captures are saved on the replay thread, next to the settings they ran with.
        let debug_dir = self.paths.debug_dir();
        let settings_json = serde_json::to_string_pretty(&self.settings).unwrap_or_default();
        self.hub.playing.store(true, Ordering::SeqCst);
        self.ran_once = true;
        self.close_run_clock();
        self.run_since = Some(Instant::now());
        {
            let mut r = self.run.lock().unwrap_or_else(|p| p.into_inner());
            *r = RunStatus {
                running: true,
                state: "Starting…".to_string(),
                step: "Starting…".to_string(),
                ..RunStatus::default()
            };
        }
        self.notice = if walking {
            "Walking to the chosen point. Nothing is harvested.".to_string()
        } else {
            "Run started.".to_string()
        };
        // A walk is one pass to the point; a run goes until it is stopped.
        let max_cycles = if walking { Some(1) } else { None };

        let hub = self.hub.clone();
        let run = self.run.clone();
        let session = self.bags_session.clone();
        let lifetime = self.bags_lifetime.clone();
        let spawned = std::thread::Builder::new().name("replay".into()).spawn(move || {
            let result = match player::EnigoOutput::new() {
                Ok(mut out) => {
                    let mut report = |r: Report| {
                        if let Report::Capture(c) = &r {
                            save_capture(&run, &debug_dir, &settings_json, c);
                        }
                        apply_report(&run, &session, &lifetime, &r);
                        hub.repaint();
                    };
                    player::run_paused(&plan, &mut out, &hub.stop, &hub.pause, max_cycles, &mut report)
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
        let config = NamedConfig { route };
        match config::save_config(&self.paths, &name, &config) {
            Ok(()) => {
                log::info!("Config '{name}' saved");
                self.account.config_saved(&name);
                self.config_message = Some(format!("Saved \"{name}\"."));
                self.notice = format!("Saved \"{name}\".");
                self.set_loaded(name, config);
                self.hub.lock().recorder.discard();
                self.setup_saved = true;
                self.refresh_configs();
            }
            Err(e) => {
                log::error!("Config not saved: {e}");
                self.config_message = Some(format!("Not saved: {e}"));
            }
        }
    }

    /// Deletes a config here, and online when the account can reach the server.
    pub fn delete_config(&mut self, name: &str) {
        self.confirm_delete = None;
        if let Err(e) = config::delete_config(&self.paths, name) {
            log::error!("{e}");
            self.notice = e;
            return;
        }
        log::info!("Config '{name}' deleted");
        if self.loaded.as_ref().is_some_and(|l| l.name == name) {
            self.loaded = None;
        }
        if self.settings.pinned_config.as_deref() == Some(name) {
            self.settings.pinned_config = None;
        }
        self.account.config_deleted(name);
        self.refresh_configs();
        self.notice = format!("Deleted \"{name}\".");
    }

    /// Acts on what the account worker reported.
    fn handle_effect(&mut self, effect: account::Effect) {
        match effect {
            account::Effect::SignedInAs(email) => self.settings.account_email = Some(email),
            account::Effect::StopRun(message) => {
                if self.hub.playing.load(Ordering::SeqCst) {
                    log::warn!("Stopping the run: the session ended");
                    self.stop_run("licence");
                }
                if !message.is_empty() {
                    self.notice = message;
                }
            }
            account::Effect::ConfigsChanged => {
                self.refresh_configs();
                if self.loaded.is_none() {
                    if let Some(name) = self.settings.pinned_config.clone() {
                        self.load_named(&name);
                    }
                }
            }
            account::Effect::Note(text) => self.notice = text,
        }
    }

    pub fn discard_recording(&mut self) {
        log::info!("Recording discarded by user");
        self.hub.lock().recorder.discard();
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

    /// The point picked on the Test tab: its label and its route index
    /// (None is Home). Falls back to Home when the pick is out of range.
    pub fn picked_point(&self) -> Option<(String, Option<usize>)> {
        let loaded = self.loaded.as_ref()?;
        let points = player::route_points(&loaded.config.route);
        let idx = self.test.point.min(points.len().saturating_sub(1));
        points.into_iter().nth(idx)
    }

    /// One view check against the saved view of the picked point. No input.
    fn test_point_check(&mut self) {
        let Some((label, to)) = self.picked_point() else {
            self.notice = "Load a config first.".to_string();
            return;
        };
        let Some(loaded) = self.loaded.as_ref() else {
            return;
        };
        let snapshot = match to {
            Some(i) => loaded.config.route.segments.get(i).and_then(|s| s.snapshot.clone()),
            None => loaded
                .config
                .route
                .segments
                .last()
                .filter(|s| s.to == PointKind::HomeReturn)
                .and_then(|s| s.snapshot.clone()),
        };
        match snapshot {
            Some(saved) => {
                log::info!("Test: point check at {label}");
                self.test.start_check(label, saved);
            }
            None => self.notice = format!("No view was saved for {label}. Record the route again to save one."),
        }
    }

    fn apply_action(&mut self, action: ui::Action) {
        use ui::Action as A;
        match action {
            A::StartRun => self.start_run("button"),
            A::StopRun => self.stop_run("button"),
            A::PauseRun => {
                log::info!("User paused the run");
                self.hub.pause.store(true, Ordering::SeqCst);
            }
            A::ResumeRun => {
                log::info!("User resumed the run");
                self.hub.pause.store(false, Ordering::SeqCst);
            }
            A::OpenDebugFolder => {
                let folder = self.run.lock().unwrap_or_else(|p| p.into_inner()).debug_folder.clone();
                let dir = folder.unwrap_or_else(|| self.paths.debug_dir());
                let _ = std::fs::create_dir_all(&dir);
                log::info!("User opened the debug folder");
                if let Err(e) = autostart::open_folder(&dir) {
                    log::error!("{e}");
                    self.notice = e;
                }
            }
            A::TestDetection => {
                log::info!("User ran the safe detection test");
                let Some(kit) = self.account.kit.clone() else {
                    self.notice = "Sign in to use the macro.".to_string();
                    return;
                };
                self.detection_open = true;
                self.test.start_detection(kit);
            }
            A::AccountSignOut => {
                log::info!("User signed out");
                self.account.sign_out();
            }
            A::AskDelete(name) => self.confirm_delete = Some(name),
            A::CancelDelete => self.confirm_delete = None,
            A::DeleteConfig(name) => self.delete_config(&name),
            A::TestPointCheck => self.test_point_check(),
            A::WalkToPoint => {
                let Some((label, to)) = self.picked_point() else {
                    self.notice = "Load a config first.".to_string();
                    return;
                };
                log::info!("User asked to walk to {label}");
                self.start_with("walk", Some(to));
            }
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
            A::SetTab(t) => self.tab = t,
        }
    }

    /// Copies the lifetime totals into settings (they are saved with them), and
    /// closes the run clock once a run has ended.
    fn fold_stats(&mut self) {
        let life = self.bags_lifetime.lock().unwrap_or_else(|p| p.into_inner()).clone();
        if life != self.settings.lifetime {
            self.settings.lifetime = life;
        }
        let running = self.run.lock().unwrap_or_else(|p| p.into_inner()).running;
        if !running {
            self.close_run_clock();
        }
    }

    /// Adds the time of the run that began last to the session's run time.
    fn close_run_clock(&mut self) {
        if let Some(since) = self.run_since.take() {
            self.run_secs += since.elapsed().as_secs_f64();
        }
    }

    /// Run time this session in seconds, including the run going now.
    pub fn session_secs(&self) -> f64 {
        self.run_secs + self.run_since.map(|t| t.elapsed().as_secs_f64()).unwrap_or(0.0)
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

fn apply_report(
    run: &Arc<Mutex<RunStatus>>,
    session: &Arc<Mutex<stats::Tally>>,
    lifetime: &Arc<Mutex<stats::Tally>>,
    report: &Report,
) {
    if let Report::Bag { rarity } = report {
        let (name, value) = match rarity {
            Some(r) => (r.name.as_str(), r.value),
            None => (stats::UNKNOWN, 0),
        };
        session.lock().unwrap_or_else(|p| p.into_inner()).record(name, value);
        lifetime.lock().unwrap_or_else(|p| p.into_inner()).record(name, value);
    }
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
        Report::Bag { .. } => {}
        Report::Note(s) => {
            log::info!("Run note: {s}");
            r.note = Some(s.clone());
        }
        Report::Aim(a) => r.aim = a.clone(),
        Report::Paused(p) => r.paused = p.clone(),
        // Saved by save_capture before this runs.
        Report::Capture(_) => {}
    }
}

/// Saves a capture to the debug folder and records where it went, so the
/// error banner can open it. A failed save is logged; it never stops the run.
fn save_capture(run: &Arc<Mutex<RunStatus>>, debug_dir: &std::path::Path, settings_json: &str, capture: &player::Capture) {
    match debug::save(debug_dir, chrono::Local::now().naive_local(), capture, settings_json) {
        Ok(folder) => {
            log::info!("Debug capture saved to {}", folder.display());
            run.lock().unwrap_or_else(|p| p.into_inner()).debug_folder = Some(folder);
        }
        Err(e) => log::error!("Couldn't save the debug capture: {e}"),
    }
}

/// Seed for the anti-AFK walks, from the clock, so each run walks differently.
fn run_seed() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_nanos() as u64)
        .unwrap_or(0x5EED)
}

fn finish_run(hub: &Hub, run: &Arc<Mutex<RunStatus>>, result: Result<End, String>) {
    hub.playing.store(false, Ordering::SeqCst);
    let mut r = run.lock().unwrap_or_else(|p| p.into_inner());
    r.running = false;
    r.aim = None;
    r.paused = None;
    match result {
        Ok(End::Stopped) => {
            log::info!("Run stopped");
            r.state = "Stopped.".to_string();
        }
        Ok(End::Finished) => {
            log::info!("Run finished");
            r.state = "Finished.".to_string();
        }
        Ok(End::LimitReached(limit)) => {
            log::info!("Run stopped at a limit: {limit:?}");
            r.state = limit.message();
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

/// Checks for the game window every GAME_POLL and tells the UI when the answer
/// changes. The thread runs for the life of the app.
fn spawn_game_poll(hub: Arc<Hub>, status: Arc<Mutex<GameStatus>>) {
    let spawned = std::thread::Builder::new().name("game-poll".into()).spawn(move || loop {
        let now = if cfg!(windows) {
            match capture::find_game_window() {
                Some(w) => GameStatus::Found(w.size.0, w.size.1),
                None => GameStatus::NotFound,
            }
        } else {
            GameStatus::Unsupported
        };
        let changed = {
            let mut s = status.lock().unwrap_or_else(|p| p.into_inner());
            let changed = *s != now;
            *s = now;
            changed
        };
        if changed {
            hub.repaint();
        }
        std::thread::sleep(GAME_POLL);
    });
    if let Err(e) = spawned {
        log::error!("Game window check not started: {e}");
    }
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
    /// Fully transparent, so the point-marker overlay (a see-through window that
    /// shares this setting) shows only its dots instead of darkening the screen.
    /// The main window paints its own background with its panels.
    fn clear_color(&self, _visuals: &egui::Visuals) -> [f32; 4] {
        [0.0, 0.0, 0.0, 0.0]
    }

    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        // Messages from the input listener.
        while let Ok(msg) = self.rx.try_recv() {
            self.handle_msg(msg);
        }
        for effect in self.account.poll() {
            self.handle_effect(effect);
        }
        self.poll_update();
        if self.test.poll() {
            ctx.request_repaint();
        }
        self.test.ensure_texture(ctx);
        if self.test.busy {
            ctx.request_repaint_after(Duration::from_millis(100));
        }
        // The loading screen runs first and is the only thing drawn until ready.
        if !self.boot.ready {
            if !self.boot.centred && ctx.input(|i| i.viewport().monitor_size).is_some() {
                centre(ctx, BOOT_SIZE);
                self.boot.centred = true;
            }
            self.boot_step(ctx);
            if !self.boot.ready {
                ui::draw_boot(ctx, self.boot.stage, self.version, self.settings.account_email.is_some());
                ctx.request_repaint_after(Duration::from_millis(30));
                return;
            }
            ctx.request_repaint();
        }

        // Changing a hotkey: take the key from our own window too, so it works
        // even if the system-wide keyboard hook delivers nothing. Whichever path
        // sees the key first clears hub.rebind; the other then does nothing.
        if self.rebind_ui.is_some() {
            let pressed = ctx.input(|i| {
                i.events.iter().find_map(|e| match e {
                    egui::Event::Key { key, pressed: true, repeat: false, .. } => Some(*key),
                    _ => None,
                })
            });
            if let Some(key) = pressed {
                let waiting = self.hub.lock().rebind.take();
                if let Some(kind) = waiting {
                    match keys::from_egui(key) {
                        Some(keys::VK_ESCAPE) => self.handle_msg(input::Msg::RebindCancelled),
                        Some(code) => self.handle_msg(input::Msg::Rebound(kind, code)),
                        None => {
                            self.hub.lock().rebind = Some(kind);
                            self.rebind_error = Some(format!("{key:?} can't be used as a hotkey. Pick another key."));
                        }
                    }
                }
            }
        }

        // Our own title bar replaces the Windows one.
        let bar = ui::title_style();
        titlebar::show(ctx, "Greenhouse", &bar, |u, r| ui::logo(ctx, u.painter(), r.center(), r.width()));
        titlebar::resize_grip(ctx, &bar);

        // Until an account is signed in with a licence and a kit, only the sign-in gate is shown.
        if !self.account.is_ready() {
            self.sync_settings();
            ui_account::draw_gate(self, ctx);
            if let Some(rect) = ctx.input(|i| i.viewport().outer_rect) {
                self.window_pos = Some([rect.min.x, rect.min.y]);
            }
            let busy = self.account.busy.is_some();
            if busy {
                ctx.request_repaint_after(Duration::from_millis(100));
            }
            return;
        }

        self.fold_stats();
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

        // Point dots over the game window. The window exists only while a dot
        // is showing, and it is redrawn only then.
        if self.settings.show_point_markers {
            let aim = self.run.lock().ok().and_then(|r| r.aim.clone());
            if self.overlay.show(ctx, aim.as_ref()) {
                ctx.request_repaint_after(Duration::from_millis(33));
            }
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
        account::logout_now();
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
        account::logout_now();
        eprintln!("{APP_NAME} crashed: {info}");
        std::process::exit(1);
    }));
}

fn main() {
    let paths = Paths::default_root();
    // The ReMouse Harvest folder (0.6.0) is copied to the Greenhouse folder on first start.
    let migration = Paths::legacy_root().map(|old| (config::migrate_legacy(&old, &paths.root), old));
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
    match migration {
        Some((Ok(config::Migration::Copied(n)), old)) => {
            log::info!("Copied {n} files from the old ReMouse Harvest folder {}", old.display());
        }
        Some((Err(e), _)) => log::error!("Could not move the old ReMouse Harvest data: {e}"),
        _ => {}
    }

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
    if settings.start_with_os {
        // Rewrites the startup entry under the Greenhouse name (and its path), and removes the 0.6.0 one.
        if let Err(e) = autostart::set_enabled(true) {
            log::warn!("Start with OS could not be updated to Greenhouse: {e}");
        }
    }
    let (tx, rx) = mpsc::channel();
    let hub = Arc::new(Hub::new(settings.hotkeys, tx));
    let _ = PANIC_STOP.set(hub.stop.clone());

    let mut viewport = egui::ViewportBuilder::default()
        .with_title(APP_NAME)
        .with_inner_size(BOOT_SIZE)
        .with_decorations(false)
        // Needed for the point-marker overlay: it shares this window's graphics
        // setup, and only a transparent-capable setup lets it be see-through.
        // The main window still paints a solid background with its panels.
        .with_transparent(true)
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
