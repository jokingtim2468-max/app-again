//! App state, the event loop and the frame layout. Screens and tabs are drawn
//! in screens.rs; every network call goes through the worker.
use std::collections::VecDeque;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::mpsc::{Receiver, Sender};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use eframe::egui::{self, Context, Frame, Margin, RichText, Stroke};
use serde_json::json;

use crate::api::Ban;
use crate::instance::Instance;
use crate::keys::{ActivityEvent, Key, StatusFilter};
use crate::session::{idle_lock_due, IDLE_LOCK};
use crate::settings::{self, Paths, Settings};
use crate::ui::{self, hex, Kind, BG, EDGE, LEAF, MUTED, PANEL, RED};
use crate::updater::UpdateInfo;
use crate::worker::{Event, Job};

pub const BOOT_STAGES: [&str; 5] = ["Starting up", "Opening the log", "Loading settings", "Checking for updates", "Ready"];
const BOOT_MIN: Duration = Duration::from_millis(1200);
const BOOT_STAGE_MIN: Duration = Duration::from_millis(200);
const UPDATE_WAIT: Duration = Duration::from_secs(8);
pub const KEYS_REFRESH: Duration = Duration::from_secs(30);
pub const SIGNED_OUT_NOTE: &str = "Signed out after 15 minutes without input. Sign in to continue.";

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Screen {
    Boot,
    SignIn,
    Enroll,
    Code,
    Claim,
    Main,
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Tab {
    Keys,
    Create,
    Activity,
    Bans,
    Settings,
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Tier {
    Day,
    Month,
    Lifetime,
}

impl Tier {
    pub fn api_name(self) -> &'static str {
        match self {
            Tier::Day => "day",
            Tier::Month => "month",
            Tier::Lifetime => "lifetime",
        }
    }
}

pub enum Dialog {
    Confirm { title: String, body: String, label: String, danger: bool, job: Option<Job> },
    AddDays { key: String, text: String },
    EditNote { key: String, text: String },
    /// Delete every key in the list (from "Select" mode).
    DeleteMany { keys: Vec<String> },
}

pub struct EnrollInfo {
    pub secret: String,
    pub qr: Option<egui::TextureHandle>,
}

/// A message in the status line. `error` turns it red.
pub struct Notice {
    pub text: String,
    pub error: bool,
}

pub struct App {
    pub paths: Paths,
    pub settings: Settings,
    pub ring: Arc<Mutex<VecDeque<String>>>,
    pub log_path: PathBuf,
    pub jobs: Sender<Job>,
    pub events: Receiver<Event>,
    pub focus: Arc<AtomicBool>,
    pub _instance: Option<Instance>,

    pub screen: Screen,
    pub boot_started: Instant,
    pub boot_stage: usize,
    pub boot_stage_started: Instant,
    pub update_done: bool,
    pub update_status: String,
    pub update_info: Option<UpdateInfo>,
    pub progress: Arc<AtomicU32>,
    pub installing: bool,

    pub busy: bool,
    pub email: String,
    pub password: String,
    pub show_password: bool,
    pub code: String,
    pub setup_code: String,
    pub error: Option<String>,
    pub notice: Option<Notice>,
    pub enroll: Option<EnrollInfo>,
    pub account: String,

    pub tab: Tab,
    pub keys: Vec<Key>,
    pub keys_loaded: bool,
    pub keys_busy: bool,
    pub keys_error: Option<String>,
    pub keys_requested_at: Option<Instant>,
    pub filter: String,
    /// "Select" mode on the Keys tab: tick boxes show and Delete lives there.
    pub selecting: bool,
    pub selected: std::collections::BTreeSet<String>,
    pub status_filter: StatusFilter,

    pub activity: Vec<ActivityEvent>,
    pub activity_busy: bool,
    pub activity_error: Option<String>,

    pub bans: Vec<Ban>,
    pub bans_busy: bool,
    pub bans_error: Option<String>,

    pub new_tier: Tier,
    pub new_count: String,
    pub new_note: String,
    pub created: Vec<String>,
    pub create_busy: bool,
    pub create_error: Option<String>,

    pub dialog: Option<Dialog>,
    pub last_input: Instant,
}

impl App {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        ctx: &Context,
        paths: Paths,
        ring: Arc<Mutex<VecDeque<String>>>,
        log_path: PathBuf,
        settings: Settings,
        settings_warning: Option<String>,
        instance: Option<Instance>,
        focus: Arc<AtomicBool>,
    ) -> Self {
        let (jobs, events) = crate::worker::spawn(ctx.clone());
        let now = Instant::now();
        let update_done = !settings.check_updates_on_start;
        let progress = Arc::new(AtomicU32::new(0));
        let mut app = Self {
            paths,
            settings: settings.clone(),
            ring,
            log_path,
            jobs,
            events,
            focus,
            _instance: instance,
            screen: Screen::Boot,
            boot_started: now,
            boot_stage: 0,
            boot_stage_started: now,
            update_done,
            update_status: String::new(),
            update_info: None,
            progress,
            installing: false,
            busy: false,
            email: settings.last_email.clone(),
            password: String::new(),
            show_password: false,
            code: String::new(),
            setup_code: String::new(),
            error: None,
            notice: settings_warning.map(|t| Notice { text: t, error: true }),
            enroll: None,
            account: String::new(),
            tab: Tab::Keys,
            keys: Vec::new(),
            keys_loaded: false,
            keys_busy: false,
            keys_error: None,
            keys_requested_at: None,
            filter: String::new(),
            selecting: false,
            selected: Default::default(),
            status_filter: StatusFilter::All,
            activity: Vec::new(),
            activity_busy: false,
            activity_error: None,
            bans: Vec::new(),
            bans_busy: false,
            bans_error: None,
            new_tier: Tier::Month,
            new_count: "1".into(),
            new_note: String::new(),
            created: Vec::new(),
            create_busy: false,
            create_error: None,
            dialog: None,
            last_input: now,
        };
        if !crate::sign::has_key() {
            log::error!("{}", crate::sign::MISSING_KEY_MESSAGE);
        }
        if settings.check_updates_on_start {
            app.update_status = "Checking for updates…".into();
            let _ = app.jobs.send(Job::CheckUpdate);
        }
        app
    }

    pub fn signed_in(&self) -> bool {
        !matches!(self.screen, Screen::Boot | Screen::SignIn | Screen::Enroll | Screen::Code | Screen::Claim)
    }

    pub fn notify(&mut self, text: impl Into<String>, error: bool) {
        self.notice = Some(Notice { text: text.into(), error });
    }

    /// Changes screen and resizes the window to fit it.
    pub fn goto(&mut self, ctx: &Context, screen: Screen) {
        self.screen = screen;
        let (w, h, min) = match screen {
            Screen::Boot => (420.0, 300.0, None),
            Screen::SignIn | Screen::Code | Screen::Claim => (460.0, 540.0, None),
            Screen::Enroll => (480.0, 700.0, None),
            Screen::Main => (1080.0, 720.0, Some((900.0, 600.0))),
        };
        ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(false));
        ctx.send_viewport_cmd(egui::ViewportCommand::Resizable(screen != Screen::Boot));
        ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(egui::vec2(w, h)));
        if let Some((mw, mh)) = min {
            ctx.send_viewport_cmd(egui::ViewportCommand::MinInnerSize(egui::vec2(mw, mh)));
        }
    }

    /// Forgets everything the owner could see: keys, activity, bans, dialogs, fields.
    pub fn clear_session_view(&mut self) {
        self.keys.clear();
        self.keys_loaded = false;
        self.keys_busy = false;
        self.keys_requested_at = None;
        self.activity.clear();
        self.bans.clear();
        self.created.clear();
        self.dialog = None;
        self.enroll = None;
        self.password.clear();
        self.code.clear();
        self.setup_code.clear();
        self.busy = false;
        self.error = None;
        self.account.clear();
    }

    /// Ends the session: server logout (in the worker), tokens wiped, back to sign-in.
    pub fn lock(&mut self, ctx: &Context, message: Option<&str>) {
        let _ = self.jobs.send(Job::SignOut);
        self.clear_session_view();
        self.goto(ctx, Screen::SignIn);
        match message {
            Some(m) => self.notify(m, false),
            None => self.notice = None,
        }
    }

    pub fn request_keys(&mut self) {
        if self.keys_busy {
            return;
        }
        self.keys_busy = true;
        self.keys_requested_at = Some(Instant::now());
        self.admin("list", json!({}), "Keys refreshed");
    }

    pub fn request_activity(&mut self) {
        if self.activity_busy {
            return;
        }
        self.activity_busy = true;
        self.admin("events", json!({"limit": 200}), "Activity refreshed");
    }

    pub fn request_bans(&mut self) {
        if self.bans_busy {
            return;
        }
        self.bans_busy = true;
        self.admin("bans", json!({}), "Bans refreshed");
    }

    pub fn admin(&mut self, action: &'static str, args: serde_json::Value, label: &str) {
        let job = Job::Admin { action, args, label: label.to_string() };
        self.apply_locally(&job);
        let _ = self.jobs.send(job);
    }

    pub fn set_tab(&mut self, tab: Tab) {
        self.tab = tab;
        match tab {
            Tab::Keys if !self.keys_loaded => self.request_keys(),
            Tab::Activity if self.activity.is_empty() => self.request_activity(),
            Tab::Bans if self.bans.is_empty() => self.request_bans(),
            _ => {}
        }
    }

    fn on_event(&mut self, ctx: &Context, ev: Event) {
        match ev {
            Event::UpdateChecked(res) => {
                self.update_done = true;
                match res {
                    Ok(Some(info)) => {
                        self.update_status = format!("Version {} is available.", info.version);
                        self.update_info = Some(info);
                    }
                    Ok(None) => {
                        self.update_status = "You have the latest version.".into();
                    }
                    Err(e) => {
                        log::warn!("update check failed: {e}");
                        self.update_status = "Couldn't check for updates. Try again later.".into();
                    }
                }
            }
            Event::UpdateInstalled(res) => {
                self.installing = false;
                match res {
                    Ok(()) => {
                        self.notify("The installer is running. Greenhouse Admin will close now.", false);
                        ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                    }
                    Err(e) => {
                        self.update_status = format!("The update did not start: {e}");
                    }
                }
            }
            Event::NeedCode { email } => {
                self.busy = false;
                self.error = None;
                self.account = email;
                self.code.clear();
                self.goto(ctx, Screen::Code);
            }
            Event::NeedEnroll { email, uri, secret } => {
                self.busy = false;
                self.error = None;
                self.account = email;
                let qr = crate::qr::qr_image(&uri).map(|img| ctx.load_texture("totp_qr", img, egui::TextureOptions::NEAREST));
                self.enroll = Some(EnrollInfo { secret, qr });
                self.code.clear();
                self.goto(ctx, Screen::Enroll);
            }
            Event::Ready { email } => {
                self.busy = false;
                self.error = None;
                self.password.clear();
                self.code.clear();
                self.setup_code.clear();
                self.enroll = None;
                self.account = email.clone();
                if self.settings.last_email != email {
                    self.settings.last_email = email;
                    self.save_settings();
                }
                self.tab = Tab::Keys;
                self.goto(ctx, Screen::Main);
                self.notify("Signed in.", false);
                self.request_keys();
            }
            Event::NotAdmin { email } => {
                self.busy = false;
                self.error = None;
                self.account = email;
                self.goto(ctx, Screen::Claim);
            }
            Event::Failed(msg) => {
                self.busy = false;
                self.error = Some(msg);
            }
            Event::SessionEnded(msg) => {
                self.lock(ctx, Some(&msg));
            }
            Event::SignedOut => {}
            Event::Keys(res) => {
                self.keys_busy = false;
                self.keys_loaded = true;
                match res {
                    Ok(v) => {
                        self.keys = v;
                        self.keys_error = None;
                    }
                    Err(e) => self.keys_error = Some(e),
                }
            }
            Event::Activity(res) => {
                self.activity_busy = false;
                match res {
                    Ok(v) => {
                        self.activity = v;
                        self.activity_error = None;
                    }
                    Err(e) => self.activity_error = Some(e),
                }
            }
            Event::Bans(res) => {
                self.bans_busy = false;
                match res {
                    Ok(v) => {
                        self.bans = v;
                        self.bans_error = None;
                    }
                    Err(e) => self.bans_error = Some(e),
                }
            }
            Event::Created(res) => {
                self.create_busy = false;
                match res {
                    Ok(v) => {
                        self.created = v.into_iter().map(|k| k.key).collect();
                        self.create_error = None;
                        self.notify(format!("Created {} key(s).", self.created.len()), false);
                        self.request_keys();
                    }
                    Err(e) => self.create_error = Some(e),
                }
            }
            Event::Action { label, result } => match result {
                Ok(msg) => {
                    let text = if msg.is_empty() || msg == "Done." { label } else { msg };
                    self.notify(text, false);
                    self.request_keys();
                    if self.tab == Tab::Bans {
                        self.request_bans();
                    }
                }
                Err(e) => self.notify(e, true),
            },
        }
    }

    pub fn save_settings(&mut self) {
        if let Err(e) = settings::save_settings(&self.paths, &self.settings) {
            log::error!("could not save settings: {e}");
        }
    }

    fn boot_next(&mut self) {
        self.boot_stage += 1;
        self.boot_stage_started = Instant::now();
    }

    fn finish_boot(&mut self, ctx: &Context) {
        if !self.settings.desktop_shortcut_made {
            match crate::platform::ensure_desktop_shortcut() {
                Ok(Some(link)) => {
                    log::info!("desktop shortcut created at {}", link.display());
                    self.settings.desktop_shortcut_made = true;
                    self.save_settings();
                }
                Ok(None) => {} // not in /Applications yet; tried again on a later start
                Err(e) => log::warn!("{e}"),
            }
        }
        if crate::api::OWNER_MODE {
            log::info!("Owner mode: opening the dashboard without sign-in");
            self.account = "Owner".into();
            self.goto(ctx, Screen::Main);
        } else {
            self.goto(ctx, Screen::SignIn);
        }
    }

    fn boot_step(&mut self, ctx: &Context) {
        let now = Instant::now();
        let stage_age = now.duration_since(self.boot_stage_started);
        match self.boot_stage {
            0..=2 => {
                if stage_age >= BOOT_STAGE_MIN {
                    self.boot_next();
                }
            }
            3 => {
                if stage_age >= BOOT_STAGE_MIN && (self.update_done || stage_age >= UPDATE_WAIT) {
                    self.boot_next();
                }
            }
            _ => {
                if now.duration_since(self.boot_started) >= BOOT_MIN {
                    self.finish_boot(ctx);
                }
            }
        }
    }

    fn draw_log_panel(&self, ui: &mut egui::Ui) {
        let lines: Vec<String> = self.ring.lock().map(|r| r.iter().cloned().collect()).unwrap_or_default();
        egui::ScrollArea::vertical().stick_to_bottom(true).auto_shrink([false, false]).show(ui, |ui| {
            for line in lines {
                ui.label(RichText::new(line).monospace().size(12.0).color(hex(MUTED)));
            }
        });
    }

    fn draw_header(&mut self, ctx: &Context) {
        let mut next_tab = None;
        let mut sign_out = false;
        egui::TopBottomPanel::top("header")
            .show_separator_line(false)
            .frame(Frame::none().fill(hex(PANEL)).inner_margin(Margin::symmetric(16.0, 10.0)))
            .show(ctx, |ui| {
                let r = ui.max_rect();
                ui.painter().hline(r.x_range(), r.bottom() + 9.5_f32, Stroke::new(1.0_f32, hex(EDGE)));
                ui.horizontal(|ui| {
                    let (spot, _) = ui.allocate_exact_size(egui::vec2(26.0, 26.0), egui::Sense::hover());
                    ui::logo(ctx, ui.painter(), spot.center(), 26.0);
                    ui.label(RichText::new("Greenhouse Admin").strong().size(16.0));
                    ui.add_space(12.0);
                    for (t, label) in [(Tab::Keys, "Keys"), (Tab::Create, "Create keys"), (Tab::Activity, "Activity"), (Tab::Bans, "Bans"), (Tab::Settings, "Settings")] {
                        if ui::tab(ui, label, self.tab == t).clicked() {
                            next_tab = Some(t);
                        }
                    }
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        if !crate::api::OWNER_MODE && ui::button(ui, "Sign out", Kind::Ghost, true).clicked() {
                            sign_out = true;
                        }
                        if !self.account.is_empty() {
                            ui.label(ui::muted(self.account.clone()));
                        }
                    });
                });
            });
        if sign_out {
            self.lock(ctx, Some("You are signed out."));
        } else if let Some(t) = next_tab {
            self.set_tab(t);
        }
    }

    fn draw_status_and_log(&mut self, ctx: &Context) {
        egui::TopBottomPanel::bottom("status")
            .show_separator_line(false)
            .frame(Frame::none().fill(hex(PANEL)).inner_margin(Margin::symmetric(16.0, 6.0)))
            .show(ctx, |ui| {
                ui.horizontal(|ui| {
                    match &self.notice {
                        Some(n) => {
                            let colour = if n.error { RED } else { LEAF };
                            ui.label(RichText::new(&n.text).color(hex(colour)));
                        }
                        None => {
                            ui.label(ui::muted(""));
                        }
                    }
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        let label = if self.settings.show_log_panel { "Hide log" } else { "Show log" };
                        if ui::button(ui, label, Kind::Ghost, true).clicked() {
                            self.settings.show_log_panel = !self.settings.show_log_panel;
                            self.save_settings();
                        }
                    });
                });
            });
        if self.settings.show_log_panel {
            egui::TopBottomPanel::bottom("log")
                .resizable(true)
                .default_height(180.0)
                .frame(Frame::none().fill(hex(BG)).inner_margin(Margin::symmetric(16.0, 8.0)))
                .show(ctx, |ui| self.draw_log_panel(ui));
        }
    }

    /// Shows the result of a key action straight away instead of waiting for
    /// the server and a full refresh. The refresh after the answer corrects it.
    fn apply_locally(&mut self, job: &Job) {
        let Job::Admin { action, args, .. } = job else { return };
        let Some(key) = args.get("key").and_then(|k| k.as_str()) else { return };
        match *action {
            "delete" => self.keys.retain(|k| k.key != key),
            "revoke" | "restore" => {
                if let Some(k) = self.keys.iter_mut().find(|k| k.key == key) {
                    k.revoked = *action == "revoke";
                }
            }
            "note" => {
                if let Some(k) = self.keys.iter_mut().find(|k| k.key == key) {
                    k.note = args.get("note").and_then(|n| n.as_str()).unwrap_or_default().to_string();
                }
            }
            _ => {}
        }
    }

    fn draw_dialog(&mut self, ctx: &Context) {
        let Some(mut dialog) = self.dialog.take() else { return };
        let mut close = false;
        let mut send: Option<Job> = None;
        match &mut dialog {
            Dialog::Confirm { title, body, label, danger, job } => {
                ui::modal(ctx, "confirm", 380.0, |ui| {
                    ui.label(RichText::new(title.as_str()).strong().size(17.0));
                    ui.add_space(6.0);
                    ui.label(ui::muted(body.as_str()));
                    ui.add_space(16.0);
                    ui.horizontal(|ui| {
                        let kind = if *danger { Kind::Danger } else { Kind::Primary };
                        if ui::button(ui, label.as_str(), kind, true).clicked() {
                            send = job.take();
                            close = true;
                        }
                        if ui::button(ui, "Cancel", Kind::Secondary, true).clicked() {
                            close = true;
                        }
                    });
                });
            }
            Dialog::DeleteMany { keys } => {
                let n = keys.len();
                ui::modal(ctx, "deletemany", 400.0, |ui| {
                    let title = if n == 1 { "Delete 1 key?".to_string() } else { format!("Delete {n} keys?") };
                    ui.label(RichText::new(title).strong().size(17.0));
                    ui.add_space(6.0);
                    ui.label(ui::muted("They are removed for good and stop working at once. This cannot be undone."));
                    ui.add_space(16.0);
                    ui.horizontal(|ui| {
                        let label = if n == 1 { "Delete 1 key".to_string() } else { format!("Delete {n} keys") };
                        if ui::button(ui, &label, Kind::Danger, true).clicked() {
                            for k in keys.iter() {
                                let job = Job::Admin { action: "delete", args: json!({"key": k}), label: format!("Deleted {n} key(s)") };
                                self.apply_locally(&job);
                                let _ = self.jobs.send(job);
                            }
                            self.selected.clear();
                            self.selecting = false;
                            close = true;
                        }
                        if ui::button(ui, "Cancel", Kind::Secondary, true).clicked() {
                            close = true;
                        }
                    });
                });
            }
            Dialog::AddDays { key, text } => {
                ui::modal(ctx, "adddays", 380.0, |ui| {
                    ui.label(RichText::new("Add days").strong().size(17.0));
                    ui.add_space(4.0);
                    ui.label(ui::muted(format!("Adds time to {}.", crate::keys::mask_key(key))));
                    ui.add_space(10.0);
                    let field = ui::text_input(ui, text, "Days (1 to 3650)", false, true, 340.0);
                    // Ready to type as soon as the box opens.
                    if ui.memory(|m| m.focused().is_none()) {
                        field.request_focus();
                    }
                    ui.add_space(12.0);
                    let days = text.trim().parse::<i64>().ok().filter(|d| (1..=3650).contains(d));
                    ui.horizontal(|ui| {
                        if ui::button(ui, "Add days", Kind::Primary, days.is_some()).clicked() {
                            if let Some(d) = days {
                                send = Some(Job::Admin { action: "extend", args: json!({"key": key, "days": d}), label: format!("Added {d} day(s)") });
                                close = true;
                            }
                        }
                        if ui::button(ui, "Cancel", Kind::Secondary, true).clicked() {
                            close = true;
                        }
                    });
                });
            }
            Dialog::EditNote { key, text } => {
                ui::modal(ctx, "editnote", 380.0, |ui| {
                    ui.label(RichText::new("Edit note").strong().size(17.0));
                    ui.add_space(4.0);
                    ui.label(ui::muted(format!("Note for {}. Only you see it.", crate::keys::mask_key(key))));
                    ui.add_space(10.0);
                    let field = ui::text_input(ui, text, "Note", false, false, 340.0);
                    // Ready to type as soon as the box opens.
                    if ui.memory(|m| m.focused().is_none()) {
                        field.request_focus();
                    }
                    ui.add_space(12.0);
                    ui.horizontal(|ui| {
                        if ui::button(ui, "Save note", Kind::Primary, true).clicked() {
                            send = Some(Job::Admin { action: "note", args: json!({"key": key, "note": text.trim()}), label: "Note saved".into() });
                            close = true;
                        }
                        if ui::button(ui, "Cancel", Kind::Secondary, true).clicked() {
                            close = true;
                        }
                    });
                });
            }
        }
        if let Some(j) = send {
            self.apply_locally(&j);
            let _ = self.jobs.send(j);
        }
        if !close {
            self.dialog = Some(dialog);
        }
    }

    fn save_on_exit(&mut self) {
        let _ = self.jobs.send(Job::SignOut);
        // Wait briefly for the server-side logout so the session ends on close.
        let deadline = Instant::now() + Duration::from_secs(3);
        while Instant::now() < deadline {
            match self.events.recv_timeout(Duration::from_millis(100)) {
                Ok(Event::SignedOut) => break,
                Ok(_) => continue,
                Err(_) => continue,
            }
        }
    }
}

impl eframe::App for App {
    fn update(&mut self, ctx: &Context, _frame: &mut eframe::Frame) {
        if self.focus.swap(false, Ordering::Relaxed) {
            ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
        }
        while let Ok(ev) = self.events.try_recv() {
            self.on_event(ctx, ev);
        }

        if self.screen == Screen::Boot {
            self.boot_step(ctx);
            if self.screen == Screen::Boot {
                let frac = (self.boot_stage as f32 + 0.5) / (BOOT_STAGES.len() - 1) as f32;
                ui::draw_boot(ctx, self.boot_stage, &BOOT_STAGES, frac, env!("CARGO_PKG_VERSION"));
                ctx.request_repaint_after(Duration::from_millis(33));
                return;
            }
        }

        if ctx.input(|i| !i.events.is_empty()) {
            self.last_input = Instant::now();
        }
        if !crate::api::OWNER_MODE && self.signed_in() && idle_lock_due(self.last_input, Instant::now(), IDLE_LOCK) {
            self.lock(ctx, Some(SIGNED_OUT_NOTE));
        }
        if self.screen == Screen::Main && self.tab == Tab::Keys && !self.keys_busy {
            let due = self.keys_requested_at.map(|t| t.elapsed() >= KEYS_REFRESH).unwrap_or(true);
            if due {
                self.request_keys();
            }
        }

        let bar = ui::title_style();
        crate::titlebar::show(ctx, "Greenhouse Admin", &bar, |u, r| ui::logo(ctx, u.painter(), r.center(), r.width()));
        crate::titlebar::resize_grip(ctx, &bar);

        self.draw_status_and_log(ctx);
        if self.screen == Screen::Main {
            self.draw_header(ctx);
        }

        let is_main = self.screen == Screen::Main;
        egui::CentralPanel::default()
            .frame(Frame::none().fill(hex(BG)).inner_margin(Margin::same(if is_main { 16.0 } else { 0.0 })))
            .show(ctx, |ui| {
                if is_main {
                    crate::screens::main_tabs(self, ctx, ui);
                } else {
                    crate::screens::auth(self, ctx, ui);
                }
            });

        self.draw_dialog(ctx);

        if self.signed_in() {
            ctx.request_repaint_after(Duration::from_secs(1));
        }
    }

    fn on_exit(&mut self, _gl: Option<&eframe::glow::Context>) {
        self.save_on_exit();
    }
}

