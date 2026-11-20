//! The window: loading screen, then settings (dropdowns), monitors at the bottom, log.
use std::sync::{Arc, Mutex};
use std::time::Duration;

use eframe::egui::{self, Color32, RichText, Rounding, Stroke, Vec2};

use crate::config::{ApplyMode, Config, Scaling};
use crate::brightness::{Bright, BrightStatus};
use crate::engine::{Engine, Status};
use crate::logx::{self, Level};
use crate::{lerror, linfo, lwarn, updater};

// Gray / black / white palette
const BG: Color32 = Color32::from_rgb(0x0A, 0x0A, 0x0A);
const PANEL: Color32 = Color32::from_rgb(0x14, 0x14, 0x14);
const FIELD: Color32 = Color32::from_rgb(0x1C, 0x1C, 0x1C);
const HOVER: Color32 = Color32::from_rgb(0x2A, 0x2A, 0x2A);
const EDGE: Color32 = Color32::from_rgb(0x2E, 0x2E, 0x2E);
const MUTED: Color32 = Color32::from_rgb(0x8C, 0x8C, 0x8C);
const TEXT: Color32 = Color32::from_rgb(0xE8, 0xE8, 0xE8);
const WHITE: Color32 = Color32::WHITE;

const MAIN: Vec2 = Vec2::new(640.0, 780.0);

const PRESETS: &[(u32, u32, &str)] = &[
    (1440, 1080, "4:3"),
    (1280, 960, "4:3"),
    (1024, 768, "4:3"),
    (1280, 1024, "5:4"),
    (1680, 1050, "16:10"),
    (1920, 1080, "16:9 (normal)"),
];
const RATES: &[u32] = &[0, 60, 75, 100, 120, 144, 165, 240];

/// Shared between the loading thread and the UI.
#[derive(Default)]
pub struct Loading {
    pub progress: f32,
    pub text: String,
    pub done: Option<(Arc<Engine>, Arc<Bright>, Option<updater::Update>)>,
}

enum UpdateState {
    None,
    Available(updater::Update),
    Downloading(f32),
    Failed(String),
}

pub struct App {
    loading: Arc<Mutex<Loading>>,
    engine: Option<Arc<Engine>>,
    cfg: Config,
    logo: egui::TextureHandle,
    custom: bool,
    game_text: String,
    programs: Vec<String>,
    log_lines: Vec<(Level, String)>,
    log_version: u64,
    update: Arc<Mutex<UpdateState>>,
    switched: bool,
    tab: Tab,
    bright: Option<Arc<Bright>>,
    tray: Option<crate::tray::Tray>,
    start_minimized_now: bool,
    cfg_seen: u64,
    start_with_os: bool,
    capturing: Option<u8>,
    renaming: Option<String>,
    custom_game: bool,
    settings_msg: String,
    aim: Option<crate::sens::AimTest>,
    dpi_test: Option<crate::sens::DpiTest>,
    dpi_cm: f32,
    other_sens: f64,
    other_cm: f64,
    perf_states: Vec<crate::perf::TweakState>,
    perf_msg: Arc<Mutex<String>>,
    perf_restart: Arc<std::sync::atomic::AtomicBool>,
    perf_busy: Arc<std::sync::atomic::AtomicBool>,
    perf_refresh: Arc<std::sync::atomic::AtomicBool>,
    restart_pending: bool,
    apps: Arc<Mutex<Option<Vec<crate::perf::AppUse>>>>,
    temp_msg: Arc<Mutex<String>>,
    cfg_name: String,
    cfg_selected: Option<String>,
    cfg_msg: String,
}

#[derive(Clone, Copy, PartialEq)]
enum Tab {
    Resolution,
    Brightness,
    Color,
    Sensitivity,
    Performance,
    Config,
    Settings,
}

fn load_logo(ctx: &egui::Context) -> egui::TextureHandle {
    let img = image::load_from_memory(include_bytes!("../assets/icon.png")).expect("icon.png").to_rgba8();
    let size = [img.width() as usize, img.height() as usize];
    let color = egui::ColorImage::from_rgba_unmultiplied(size, img.as_raw());
    ctx.load_texture("logo", color, egui::TextureOptions::LINEAR)
}

fn style(ctx: &egui::Context) {
    let mut v = egui::Visuals::dark();
    v.panel_fill = BG;
    v.window_fill = PANEL;
    v.extreme_bg_color = FIELD;
    v.faint_bg_color = PANEL;
    v.override_text_color = Some(TEXT);
    v.window_stroke = Stroke::new(1.0_f32, EDGE);
    v.selection.bg_fill = Color32::from_gray(0x8C);
    v.selection.stroke = Stroke::new(1.0_f32, WHITE);
    v.hyperlink_color = WHITE;
    v.handle_shape = egui::style::HandleShape::Rect { aspect_ratio: 1.0 }; // square knob, no curves
    v.slider_trailing_fill = true;
    let r = Rounding::same(3.0);
    for (w, fill, line) in [
        (&mut v.widgets.noninteractive, PANEL, EDGE),
        (&mut v.widgets.inactive, FIELD, EDGE),
        (&mut v.widgets.hovered, HOVER, MUTED),
        (&mut v.widgets.active, Color32::from_gray(0x3A), WHITE),
        (&mut v.widgets.open, HOVER, MUTED),
    ] {
        w.bg_fill = fill;
        w.weak_bg_fill = fill;
        w.bg_stroke = Stroke::new(1.0_f32, line);
        w.rounding = r;
        w.fg_stroke.color = TEXT;
    }
    v.widgets.noninteractive.fg_stroke.color = MUTED;
    ctx.set_visuals(v);
    ctx.style_mut(|s| {
        s.spacing.item_spacing = Vec2::new(8.0, 8.0);
        s.spacing.button_padding = Vec2::new(14.0, 6.0);
        s.spacing.interact_size.y = 28.0;
        s.text_styles.insert(egui::TextStyle::Body, egui::FontId::proportional(14.0));
        s.text_styles.insert(egui::TextStyle::Button, egui::FontId::proportional(14.0));
        s.text_styles.insert(egui::TextStyle::Heading, egui::FontId::proportional(20.0));
    });
}

impl App {
    pub fn new(cc: &eframe::CreationContext<'_>, loading: Arc<Mutex<Loading>>, minimized: bool) -> Self {
        style(&cc.egui_ctx);
        App {
            loading,
            engine: None,
            cfg: Config::default(),
            logo: load_logo(&cc.egui_ctx),
            custom: false,
            game_text: String::new(),
            programs: vec![],
            log_lines: vec![],
            log_version: u64::MAX,
            update: Arc::new(Mutex::new(UpdateState::None)),
            switched: false,
            tab: Tab::Resolution,
            bright: None,
            tray: crate::tray::Tray::create(cc),
            start_minimized_now: minimized,
            cfg_seen: 0,
            start_with_os: false,
            capturing: None,
            renaming: None,
            custom_game: false,
            settings_msg: String::new(),
            aim: None,
            dpi_test: None,
            dpi_cm: 10.0,
            other_sens: 1.0,
            other_cm: 30.0,
            perf_states: vec![],
            perf_msg: Default::default(),
            perf_restart: Default::default(),
            perf_busy: Default::default(),
            perf_refresh: Default::default(),
            restart_pending: false,
            apps: Default::default(),
            temp_msg: Default::default(),
            cfg_name: String::new(),
            cfg_selected: None,
            cfg_msg: String::new(),
        }
    }

    fn save(&mut self) {
        if let Some(e) = &self.engine {
            *e.cfg.lock().unwrap() = self.cfg.clone();
        }
        self.cfg.save();
    }

    /// If the stretch is on, re-apply it so a changed setting takes effect right away.
    fn reapply(&self) {
        if let Some(e) = self.engine.clone() {
            if e.is_applied() {
                std::thread::spawn(move || {
                    e.revert();
                    e.apply();
                });
            }
        }
    }

    fn splash(&self, ctx: &egui::Context) {
        let (p, text) = {
            let l = self.loading.lock().unwrap();
            (l.progress, l.text.clone())
        };
        egui::CentralPanel::default().frame(egui::Frame::none().fill(Color32::BLACK)).show(ctx, |ui| {
            let r = ui.max_rect();
            let painter = ui.painter();
            painter.rect_stroke(r.shrink(0.5), 0.0, Stroke::new(1.0_f32, EDGE));
            let logo = egui::Rect::from_center_size(egui::pos2(r.center().x, r.top() + 110.0), Vec2::splat(140.0));
            painter.image(self.logo.id(), logo, egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)), WHITE);
            let bar = egui::Rect::from_min_size(egui::pos2(r.left() + 70.0, r.top() + 205.0), Vec2::new(r.width() - 140.0, 6.0));
            painter.rect_filled(bar, 0.0, Color32::from_gray(0x26));
            let mut fill = bar;
            fill.set_width(bar.width() * p.clamp(0.02, 1.0));
            painter.rect_filled(fill, 0.0, WHITE);
            painter.text(egui::pos2(r.center().x, r.top() + 232.0), egui::Align2::CENTER_CENTER, text,
                egui::FontId::proportional(13.0), MUTED);
            painter.text(egui::pos2(r.right() - 12.0, r.bottom() - 12.0), egui::Align2::RIGHT_BOTTOM,
                format!("v{}", updater::VERSION), egui::FontId::proportional(11.0), Color32::from_gray(0x5A));
        });
    }

    fn switch_to_main(&mut self, ctx: &egui::Context) {
        let done = self.loading.lock().unwrap().done.take();
        let Some((engine, bright, update)) = done else { return };
        self.cfg = engine.cfg.lock().unwrap().clone();
        self.custom = !PRESETS.iter().any(|(w, h, _)| *w == self.cfg.width && *h == self.cfg.height);
        self.game_text = self.cfg.game_exes.join(", ");
        if let Some(u) = update {
            *self.update.lock().unwrap() = UpdateState::Available(u);
        }
        let c = ctx.clone();
        engine.set_notify(Box::new(move || c.request_repaint()));
        self.engine = Some(engine);
        let c2 = ctx.clone();
        bright.start(move || c2.request_repaint());
        self.bright = Some(bright);
        self.start_with_os = crate::autostart::is_enabled();
        if self.start_minimized_now && self.cfg.start_minimized {
            match &self.tray {
                Some(t) => t.hide(),
                None => ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(true)),
            }
        }
        ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(true));
        ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(MAIN));
        if let Some(screen) = ctx.input(|i| i.viewport().monitor_size) {
            let pos = ((screen - MAIN) / 2.0).max(Vec2::ZERO);
            ctx.send_viewport_cmd(egui::ViewportCommand::OuterPosition(pos.to_pos2()));
        }
        self.switched = true;
    }

    fn header(&self, ui: &mut egui::Ui, st: &Status, bst: &BrightStatus) {
        ui.horizontal(|ui| {
            ui.add(egui::Image::new(&self.logo).fit_to_exact_size(Vec2::splat(40.0)));
            ui.vertical(|ui| {
                ui.add_space(2.0);
                ui.label(RichText::new("Strecher").heading().color(WHITE));
                let who = if st.focused_exe.is_empty() { "nothing".to_string() } else { st.focused_exe.clone() };
                let line = match self.cfg.mode {
                    ApplyMode::Auto if st.game_focused => format!("Game in focus: {who}"),
                    ApplyMode::Auto => format!("Waiting for the game (in focus: {who})"),
                    ApplyMode::Running if st.game_running => "Game running".to_string(),
                    ApplyMode::Running => format!("Waiting for the game to start (in focus: {who})"),
                    ApplyMode::Manual => "Manual mode".to_string(),
                };
                ui.label(RichText::new(line).size(12.0).color(MUTED));
            });
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                let (text, fill, fg) = match self.tab {
                    Tab::Resolution if !st.applied.is_empty() => (format!("On  {}\u{00d7}{}", self.cfg.width, self.cfg.height), WHITE, Color32::BLACK),
                    Tab::Brightness if bst.applied => (format!("Boost {:.0}%", bst.level * 100.0), WHITE, Color32::BLACK),
                    Tab::Brightness if bst.recording.is_some() => ("Recording".to_string(), WHITE, Color32::BLACK),
                    Tab::Color if bst.color_on => (format!("{} {:.0}%", self.cfg.color_preset.name(), self.cfg.color_intensity * 100.0), WHITE, Color32::BLACK),
                    _ => ("Off".to_string(), FIELD, MUTED),
                };
                ui.label(RichText::new(format!(" {text} ")).monospace().size(13.0).color(fg).background_color(fill));
            });
        });
    }

    fn update_banner(&mut self, ui: &mut egui::Ui) {
        let state = std::mem::replace(&mut *self.update.lock().unwrap(), UpdateState::None);
        let mut next = None;
        match &state {
            UpdateState::None => {}
            UpdateState::Available(u) => {
                let u = u.clone();
                banner(ui, &format!("Version {} is out.", u.version), |ui| {
                    if ui.button("Install update").clicked() {
                        next = Some(UpdateState::Downloading(0.0));
                        let st = Arc::clone(&self.update);
                        let ctx = ui.ctx().clone();
                        std::thread::spawn(move || {
                            let s2 = Arc::clone(&st);
                            let c2 = ctx.clone();
                            let res = updater::download(&u, move |f| {
                                *s2.lock().unwrap() = UpdateState::Downloading(f);
                                c2.request_repaint();
                            })
                            .and_then(|p| updater::install(&p));
                            match res {
                                Ok(true) => ctx.send_viewport_cmd(egui::ViewportCommand::Close),
                                Ok(false) => *st.lock().unwrap() = UpdateState::Failed("Downloaded. See the log.".into()),
                                Err(e) => {
                                    lerror!("Update failed: {e}");
                                    *st.lock().unwrap() = UpdateState::Failed(e);
                                }
                            }
                            ctx.request_repaint();
                        });
                    }
                });
            }
            UpdateState::Downloading(f) => banner(ui, &format!("Downloading update: {:.0}%", f * 100.0), |_| {}),
            UpdateState::Failed(e) => banner(ui, &format!("Update didn't install: {e}"), |_| {}),
        }
        let mut guard = self.update.lock().unwrap();
        if matches!(*guard, UpdateState::None) {
            *guard = next.unwrap_or(state);
        }
    }

    fn settings(&mut self, ui: &mut egui::Ui, engine: &Arc<Engine>) {
        let mut changed = false;
        let mut needs_reapply = false;
        egui::Grid::new("settings").num_columns(2).spacing([14.0, 12.0]).show(ui, |ui| {
            // Resolution
            ui.label(RichText::new("Resolution").color(MUTED));
            let current = if self.custom {
                "Custom".to_string()
            } else {
                PRESETS.iter().find(|(w, h, _)| *w == self.cfg.width && *h == self.cfg.height)
                    .map(|(w, h, a)| format!("{w} \u{00d7} {h}   {a}")).unwrap_or_else(|| "Custom".into())
            };
            egui::ComboBox::from_id_salt("res").width(260.0).selected_text(current).show_ui(ui, |ui| {
                for (w, h, a) in PRESETS {
                    let sel = !self.custom && self.cfg.width == *w && self.cfg.height == *h;
                    if ui.selectable_label(sel, format!("{w} \u{00d7} {h}   {a}")).clicked() {
                        self.custom = false;
                        self.cfg.width = *w;
                        self.cfg.height = *h;
                        changed = true;
                        needs_reapply = true;
                    }
                }
                if ui.selectable_label(self.custom, "Custom").clicked() {
                    self.custom = true;
                }
            });
            ui.end_row();

            if self.custom {
                ui.label(RichText::new("Custom size").color(MUTED));
                ui.horizontal(|ui| {
                    let a = ui.add(egui::DragValue::new(&mut self.cfg.width).range(320..=16384).speed(4));
                    ui.label("\u{00d7}");
                    let b = ui.add(egui::DragValue::new(&mut self.cfg.height).range(200..=16384).speed(4));
                    if a.drag_stopped() || a.lost_focus() || b.drag_stopped() || b.lost_focus() {
                        changed = true;
                        needs_reapply = true;
                    }
                });
                ui.end_row();
            }

            // Refresh rate
            ui.label(RichText::new("Refresh rate").color(MUTED));
            let rate_text = |r: u32| if r == 0 { "Keep current".to_string() } else { format!("{r} Hz") };
            egui::ComboBox::from_id_salt("hz").width(260.0).selected_text(rate_text(self.cfg.refresh)).show_ui(ui, |ui| {
                for r in RATES {
                    if ui.selectable_label(self.cfg.refresh == *r, rate_text(*r)).clicked() {
                        self.cfg.refresh = *r;
                        changed = true;
                        needs_reapply = true;
                    }
                }
            });
            ui.end_row();

            // Scaling
            ui.label(RichText::new("Scaling").color(MUTED));
            egui::ComboBox::from_id_salt("scale").width(260.0).selected_text(self.cfg.scaling.label()).show_ui(ui, |ui| {
                for s in Scaling::ALL {
                    if ui.selectable_label(self.cfg.scaling == s, s.label()).clicked() {
                        self.cfg.scaling = s;
                        changed = true;
                        needs_reapply = true;
                    }
                }
            });
            ui.end_row();

            // When
            ui.label(RichText::new("Turn on").color(MUTED));
            egui::ComboBox::from_id_salt("mode").width(260.0).selected_text(self.cfg.mode.label()).show_ui(ui, |ui| {
                for m in [ApplyMode::Auto, ApplyMode::Running, ApplyMode::Manual] {
                    if ui.selectable_label(self.cfg.mode == m, m.label()).clicked() {
                        self.cfg.mode = m;
                        changed = true;
                    }
                }
            });
            ui.end_row();

            // Game: pick from popular games (auto-detected when running) or type a program name.
            let detected = engine.status().detected;
            let known = crate::games::name_for(&self.cfg.game_exes);
            let is_custom = self.custom_game || known.is_none();
            ui.label(RichText::new("Game").color(MUTED));
            let current = match (is_custom, known) {
                (false, Some(n)) => n.to_string(),
                _ if self.cfg.game_exes.is_empty() => "Choose a game".to_string(),
                _ => "Custom program".to_string(),
            };
            egui::ComboBox::from_id_salt("game").width(260.0).height(400.0).selected_text(current).show_ui(ui, |ui| {
                let mut list: Vec<&str> = detected.clone();
                list.extend(crate::games::KNOWN.iter().map(|(n, _, _)| *n).filter(|n| !detected.contains(n)));
                for name in list {
                    let label = if detected.contains(&name) { format!("{name}   (running)") } else { name.to_string() };
                    if ui.selectable_label(!is_custom && known == Some(name), label).clicked() {
                        self.cfg.game_exes = crate::games::patterns(name);
                        self.game_text = self.cfg.game_exes.join(", ");
                        self.custom_game = false;
                        linfo!("Game set to {name}");
                        changed = true;
                    }
                }
                ui.separator();
                if ui.selectable_label(is_custom, "Custom program name").clicked() {
                    self.custom_game = true;
                }
            });
            ui.end_row();

            if is_custom {
                ui.label(RichText::new("Program name").color(MUTED));
                ui.horizontal(|ui| {
                    let r = ui.add(egui::TextEdit::singleline(&mut self.game_text).desired_width(150.0).hint_text("part of the .exe name"));
                    if r.lost_focus() {
                        let names: Vec<String> = self.game_text.split(',').map(|s| s.trim().to_string()).filter(|s| !s.is_empty()).collect();
                        if names != self.cfg.game_exes {
                            linfo!("Game programs: {}", names.join(", "));
                            self.cfg.game_exes = names;
                            changed = true;
                        }
                    }
                    let resp = egui::ComboBox::from_id_salt("pick").width(100.0).selected_text("Running apps").show_ui(ui, |ui| {
                        if self.programs.is_empty() {
                            ui.label(RichText::new("Start the game, then reopen this list").color(MUTED));
                        }
                        for p in self.programs.clone() {
                            if ui.selectable_label(false, &p).clicked() {
                                let name = p.trim_end_matches(".exe").trim_end_matches(".EXE").to_string();
                                self.game_text = name.clone();
                                self.cfg.game_exes = vec![name];
                                changed = true;
                            }
                        }
                    });
                    if resp.response.clicked() {
                        self.programs = crate::focus::window_programs();
                        self.programs.sort_by_key(|p| p.to_lowercase());
                    }
                });
                ui.end_row();
            }
        });
        // Auto-identify: a known game is running but this profile is set to something else.
        if let Some(found) = engine.status().detected.iter().find(|n| crate::games::name_for(&self.cfg.game_exes) != Some(**n)) {
            let found = *found;
            ui.horizontal(|ui| {
                ui.label(RichText::new(format!("{found} is running.")).size(12.0).color(TEXT));
                if ui.small_button(format!("Use {found}")).clicked() {
                    self.cfg.game_exes = crate::games::patterns(found);
                    self.game_text = self.cfg.game_exes.join(", ");
                    self.custom_game = false;
                    linfo!("Game set to {found} (detected)");
                    changed = true;
                }
            });
        }
        if !engine.backend_note.is_empty() && self.cfg.scaling == Scaling::Stretch {
            ui.label(RichText::new(&engine.backend_note).size(12.0).color(MUTED));
        }
        if changed {
            self.save();
        }
        if needs_reapply {
            linfo!("Resolution {}\u{00d7}{}, {:?}, refresh {}", self.cfg.width, self.cfg.height, self.cfg.scaling, self.cfg.refresh);
            self.reapply();
        }
    }

    fn actions(&mut self, ui: &mut egui::Ui, engine: &Arc<Engine>, st: &Status) {
        ui.horizontal(|ui| {
            let on = !st.applied.is_empty();
            let apply = egui::Button::new(RichText::new("Apply now").color(if on { MUTED } else { Color32::BLACK }))
                .fill(if on { FIELD } else { WHITE });
            if ui.add_enabled(!on, apply).clicked() {
                let e = Arc::clone(engine);
                std::thread::spawn(move || e.apply());
            }
            if ui.add_enabled(on, egui::Button::new("Revert")).clicked() {
                let e = Arc::clone(engine);
                std::thread::spawn(move || e.revert());
            }
            if cfg!(windows) {
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    ui.label(RichText::new("Ctrl+Alt+F9 toggle   Ctrl+Alt+F10 revert").size(11.0).color(MUTED));
                });
            }
        });
        if !st.last_error.is_empty() {
            egui::Frame::none().fill(Color32::from_gray(0x24)).stroke(Stroke::new(1.0_f32, Color32::from_gray(0x60)))
                .rounding(3.0).inner_margin(8.0).show(ui, |ui| {
                    ui.label(RichText::new(format!("Couldn't change the screen. {}", st.last_error)).color(WHITE).size(12.0));
                });
        }
    }

    fn monitors(&mut self, ui: &mut egui::Ui, engine: &Arc<Engine>, st: &Status) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("Monitors").color(WHITE).strong());
            ui.label(RichText::new("Tick one or both. None ticked uses the main monitor.").size(12.0).color(MUTED));
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                if ui.small_button("Rescan").clicked() {
                    let e = Arc::clone(engine);
                    std::thread::spawn(move || e.refresh_monitors());
                }
            });
        });
        if st.monitors.is_empty() {
            ui.label(RichText::new("No monitors found.").color(MUTED));
        }
        let mut changed = false;
        for m in &st.monitors {
            let mut on = self.cfg.monitors.contains(&m.id);
            ui.horizontal(|ui| {
                let label = if m.primary { format!("{}  (main)", m.name) } else { m.name.clone() };
                if ui.checkbox(&mut on, label).changed() {
                    self.cfg.monitors.retain(|id| id != &m.id);
                    if on {
                        self.cfg.monitors.push(m.id.clone());
                    }
                    changed = true;
                }
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    let mark = if st.applied.contains_key(&m.id) { "  stretched" } else { "" };
                    ui.label(RichText::new(format!("{}{mark}", m.native)).monospace().size(12.0).color(MUTED));
                });
            });
        }
        if changed {
            linfo!("Monitors to change: {}", if self.cfg.monitors.is_empty() { "main".into() } else { self.cfg.monitors.join(", ") });
            self.save();
        }
    }

    fn log_panel(&mut self, ui: &mut egui::Ui) {
        let v = logx::version();
        if v != self.log_version {
            self.log_version = v;
            self.log_lines = logx::recent();
        }
        egui::CollapsingHeader::new(RichText::new("Log").color(MUTED)).id_salt("log").show(ui, |ui| {
            egui::ScrollArea::vertical().max_height(120.0).stick_to_bottom(true).auto_shrink([false, true]).show(ui, |ui| {
                for (lvl, line) in &self.log_lines {
                    let c = match lvl {
                        Level::Error => WHITE,
                        Level::Warn => Color32::from_gray(0xC0),
                        _ => MUTED,
                    };
                    ui.label(RichText::new(line).monospace().size(11.0).color(c));
                }
            });
            ui.horizontal(|ui| {
                if ui.small_button("Open log folder").clicked() {
                    if let Some(p) = logx::path().and_then(|p| p.parent().map(|d| d.to_path_buf())) {
                        open_path(&p);
                    }
                }
                if ui.small_button("Check for updates").clicked() {
                    let st = Arc::clone(&self.update);
                    let branch = self.cfg.update_branch.clone();
                    let ctx = ui.ctx().clone();
                    std::thread::spawn(move || {
                        match updater::check(&branch) {
                            Some(u) => *st.lock().unwrap() = UpdateState::Available(u),
                            None => linfo!("You have the latest version."),
                        }
                        ctx.request_repaint();
                    });
                }
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    ui.label(RichText::new(format!("v{}", updater::VERSION)).size(11.0).color(Color32::from_gray(0x5A)));
                });
            });
        });
    }
}


impl App {
    fn tabs(&mut self, ui: &mut egui::Ui) {
        let (rect, _) = ui.allocate_exact_size(Vec2::new(ui.available_width(), 38.0), egui::Sense::hover());
        ui.painter().hline(rect.x_range(), rect.bottom() - 0.5, Stroke::new(1.0_f32, EDGE));
        let mut x = rect.left();
        for (t, name) in [(Tab::Resolution, "Resolution"), (Tab::Brightness, "Brightness"), (Tab::Color, "Color"), (Tab::Sensitivity, "Sensitivity"), (Tab::Performance, "Performance"), (Tab::Config, "Config"), (Tab::Settings, "Settings")] {
            let galley = ui.painter().layout_no_wrap(name.to_string(), egui::FontId::proportional(14.0), TEXT);
            let w = galley.size().x + 22.0;
            let r = egui::Rect::from_min_size(egui::pos2(x, rect.top()), Vec2::new(w, rect.height()));
            let resp = ui.interact(r, ui.id().with(name), egui::Sense::click());
            let active = self.tab == t;
            let color = if active { WHITE } else if resp.hovered() { TEXT } else { MUTED };
            ui.painter().text(r.center(), egui::Align2::CENTER_CENTER, name, egui::FontId::proportional(14.0), color);
            if active {
                ui.painter().hline(r.x_range(), r.bottom() - 1.0, Stroke::new(2.0_f32, WHITE));
            }
            if resp.clicked() {
                self.tab = t;
            }
            x += w;
        }
    }

    fn brightness(&mut self, ui: &mut egui::Ui, b: &Arc<Bright>, bst: &BrightStatus) {
        if !bst.supported {
            ui.label(RichText::new("Brightness control isn't available on this system yet.").color(MUTED));
            return;
        }
        // On/off
        let ready = bst.baseline_saved && bst.darkest.is_some() && bst.brightest.is_some();
        ui.horizontal(|ui| {
            if switch(ui, &mut self.cfg.bright_enabled).changed() {
                linfo!("Dark-area brightening {}", if self.cfg.bright_enabled { "on" } else { "off" });
                self.save();
            }
            ui.label("Brighten dark areas while the game is in focus");
        });
        if self.cfg.bright_enabled && !ready {
            ui.label(RichText::new("Run the calibration below first.").size(12.0).color(MUTED));
        }

        // Live meter
        card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new("Scene brightness right now").color(WHITE));
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    let v = bst.luma.map(|l| format!("{l:.2}")).unwrap_or_else(|| "--".into());
                    ui.label(RichText::new(v).monospace().size(13.0).color(MUTED));
                });
            });
            let (rect, _) = ui.allocate_exact_size(Vec2::new(ui.available_width(), 10.0), egui::Sense::hover());
            let p = ui.painter();
            p.rect_filled(rect, 0.0, FIELD);
            p.rect_stroke(rect, 0.0, Stroke::new(1.0_f32, EDGE));
            if let Some(l) = bst.luma {
                let mut f = rect;
                f.set_width(rect.width() * l.clamp(0.0, 1.0));
                p.rect_filled(f, 0.0, MUTED);
            }
            for e in [&bst.darkest, &bst.brightest].into_iter().flatten() {
                let x = rect.left() + rect.width() * e.luma.clamp(0.0, 1.0);
                p.vline(x, rect.top() - 4.0..=rect.bottom() + 4.0, Stroke::new(2.0_f32, WHITE));
            }
            ui.horizontal(|ui| {
                let d = bst.darkest.as_ref().map(|e| format!("darkest {:.2}", e.luma)).unwrap_or_else(|| "darkest: not recorded".into());
                let br = bst.brightest.as_ref().map(|e| format!("brightest {:.2}", e.luma)).unwrap_or_else(|| "brightest: not recorded".into());
                ui.label(RichText::new(d).monospace().size(11.0).color(MUTED));
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    ui.label(RichText::new(br).monospace().size(11.0).color(MUTED));
                });
            });
            if bst.luma == Some(0.0) {
                ui.label(RichText::new("Reading 0.00 in game? Set the game to Borderless so Windows can see its picture.").size(11.0).color(MUTED));
            }
        });

        // Calibration
        card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new("Calibration").color(WHITE));
                if let Some(d) = &bst.darkest {
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        ui.label(RichText::new(format!("Last run {}", d.recorded)).size(12.0).color(MUTED));
                    });
                }
            });
            step(ui, 1, bst.baseline_saved, "Save my normal screen settings",
                "Saved to baseline.json. Strecher returns here whenever the scene is bright.");
            step(ui, 2, bst.darkest.is_some(), "Record the darkest and brightest areas",
                &format!("Play for {} s and visit somewhere dark and somewhere bright. Saved to darkest.json and brightest.json.", self.cfg.calib_seconds));
            if let Some(rec) = &bst.recording {
                let el = rec.started.map(|t| t.elapsed().as_secs_f32()).unwrap_or(0.0);
                let frac = (el / rec.seconds.max(1) as f32).clamp(0.0, 1.0);
                let (rect, _) = ui.allocate_exact_size(Vec2::new(ui.available_width(), 6.0), egui::Sense::hover());
                ui.painter().rect_filled(rect, 0.0, Color32::from_gray(0x26));
                let mut f = rect;
                f.set_width(rect.width() * frac);
                ui.painter().rect_filled(f, 0.0, WHITE);
                let hint = if self.engine.as_ref().map(|e| e.status().game_focused).unwrap_or(false) {
                    format!("Recording the game: {} samples, {:.0} s left", rec.samples, (rec.seconds as f32 - el).max(0.0))
                } else {
                    "Switch to the game. Only game frames are recorded.".to_string()
                };
                ui.label(RichText::new(hint).size(12.0).color(MUTED));
                if ui.button("Finish now").clicked() {
                    b.finish_recording();
                }
                ui.ctx().request_repaint_after(Duration::from_millis(250));
            } else {
                ui.horizontal(|ui| {
                    let label = if ready { "Recalibrate" } else { "Start calibration" };
                    if ui.button(label).clicked() {
                        let b2 = Arc::clone(b);
                        let secs = self.cfg.calib_seconds;
                        std::thread::spawn(move || match b2.save_baseline() {
                            Ok(()) => b2.start_recording(secs),
                            Err(e) => lerror!("Calibration: {e}"),
                        });
                    }
                    if ui.add_enabled(bst.baseline_saved, egui::Button::new("Restore normal now")).clicked() {
                        let b2 = Arc::clone(b);
                        std::thread::spawn(move || b2.restore());
                    }
                });
            }
        });

        // Strength slider + preview
        card(ui, |ui| {
            ui.label(RichText::new("Dark-area brightness").color(WHITE));
            ui.horizontal(|ui| {
                ui.spacing_mut().slider_width = ui.available_width() - 60.0;
                let mut pct = (self.cfg.bright_strength * 100.0).round();
                let r = ui.add(egui::Slider::new(&mut pct, 0.0..=100.0).show_value(false));
                ui.label(RichText::new(format!("{pct:.0}%")).monospace().size(13.0));
                if r.changed() {
                    self.cfg.bright_strength = pct / 100.0;
                    if let Some(e) = &self.engine {
                        e.cfg.lock().unwrap().bright_strength = self.cfg.bright_strength;
                    }
                }
                if r.drag_stopped() || r.lost_focus() {
                    self.save();
                }
            });
            ui.label(RichText::new("How bright the darkest scenes get. In between, Strecher blends smoothly; bright scenes use your normal settings.").size(12.0).color(MUTED));
            let preview = ui.add_enabled(bst.baseline_saved, egui::Button::new("Hold to preview").sense(egui::Sense::drag()));
            let held = preview.is_pointer_button_down_on();
            b.set_preview(held);
            if held {
                ui.ctx().request_repaint_after(Duration::from_millis(100));
            }
        });
        if !bst.last_error.is_empty() {
            egui::Frame::none().fill(Color32::from_gray(0x24)).stroke(Stroke::new(1.0_f32, Color32::from_gray(0x60)))
                .rounding(3.0).inner_margin(8.0).show(ui, |ui| {
                    ui.label(RichText::new(&bst.last_error).color(WHITE).size(12.0));
                });
        }
    }
}


impl App {
    /// Profile picker shown above the Resolution and Brightness sections.
    fn profile_row(&mut self, ui: &mut egui::Ui, engine: &Arc<Engine>) {
        ui.horizontal(|ui| {
            // Same label column width as the settings grid below, so the dropdowns line up.
            let w = ui.fonts(|f| f.layout_no_wrap("Refresh rate".into(), egui::FontId::proportional(14.0), MUTED).size().x);
            ui.allocate_ui_with_layout(Vec2::new(w, 28.0), egui::Layout::left_to_right(egui::Align::Center), |ui| {
                ui.set_min_width(w);
                ui.label(RichText::new("Profile").color(MUTED));
            });
            ui.add_space(6.0);
            if let Some(name) = self.renaming.as_mut() {
                let r = ui.add(egui::TextEdit::singleline(name).desired_width(170.0));
                r.request_focus();
                let done = ui.button("Save name").clicked() || ui.input(|i| i.key_pressed(egui::Key::Enter));
                let cancel = ui.button("Cancel").clicked() || ui.input(|i| i.key_pressed(egui::Key::Escape));
                if done {
                    let new = name.trim().to_string();
                    let old = self.cfg.active_profile.clone();
                    if !new.is_empty() && new != old && !self.cfg.profiles.iter().any(|p| p.name == new) {
                        if let Some(p) = self.cfg.profiles.iter_mut().find(|p| p.name == old) {
                            p.name = new.clone();
                        }
                        self.cfg.active_profile = new.clone();
                        linfo!("Renamed profile \"{old}\" to \"{new}\"");
                        self.save();
                    }
                    self.renaming = None;
                } else if cancel {
                    self.renaming = None;
                }
                return;
            }
            let mut pick = None;
            egui::ComboBox::from_id_salt("profile").width(140.0).selected_text(self.cfg.active_profile.clone()).show_ui(ui, |ui| {
                for p in &self.cfg.profiles {
                    let games = p.game_exes.join(", ");
                    if ui.selectable_label(p.name == self.cfg.active_profile, format!("{}   ({games})", p.name)).clicked() {
                        pick = Some(p.clone());
                    }
                }
            });
            if let Some(p) = pick {
                if p.name != self.cfg.active_profile {
                    self.cfg.sync_active();
                    self.cfg.load_profile(&p);
                    self.custom = !PRESETS.iter().any(|(w, h, _)| *w == self.cfg.width && *h == self.cfg.height);
                    self.game_text = self.cfg.game_exes.join(", ");
                    linfo!("Profile \"{}\" selected", p.name);
                    self.save();
                    self.reapply();
                }
            }
            if ui.button("New").clicked() {
                self.cfg.sync_active();
                let name = self.cfg.unique_name("New profile");
                let mut p = self.cfg.snapshot(&name);
                p.game_exes = vec![];
                self.cfg.profiles.push(p.clone());
                self.cfg.load_profile(&p);
                self.game_text.clear();
                self.renaming = Some(name.clone());
                linfo!("Created profile \"{name}\" from the current settings. Set its game below.");
                self.save();
            }
            if ui.button("Rename").clicked() {
                self.renaming = Some(self.cfg.active_profile.clone());
            }
            let can_delete = self.cfg.profiles.len() > 1;
            if ui.add_enabled(can_delete, egui::Button::new("Delete")).on_disabled_hover_text("You need at least one profile").clicked() {
                let gone = self.cfg.active_profile.clone();
                self.cfg.profiles.retain(|p| p.name != gone);
                let first = self.cfg.profiles[0].clone();
                self.cfg.load_profile(&first);
                self.custom = !PRESETS.iter().any(|(w, h, _)| *w == self.cfg.width && *h == self.cfg.height);
                self.game_text = self.cfg.game_exes.join(", ");
                linfo!("Deleted profile \"{gone}\"");
                self.save();
                self.reapply();
            }
        });
        let _ = engine;
    }

    fn settings_tab(&mut self, ui: &mut egui::Ui, engine: &Arc<Engine>, bright: &Arc<Bright>) {
        let os = if cfg!(windows) { "Windows" } else if cfg!(target_os = "macos") { "macOS" } else { "the computer" };
        card(ui, |ui| {
            ui.label(RichText::new("Startup").color(WHITE));
            ui.horizontal(|ui| {
                let mut on = self.start_with_os;
                if switch(ui, &mut on).changed() {
                    match crate::autostart::set(on) {
                        Ok(()) => self.start_with_os = on,
                        Err(e) => {
                            lerror!("Startup setting: {e}");
                            self.settings_msg = e;
                        }
                    }
                }
                ui.label(format!("Start Strecher with {os}"));
            });
            let tray = self.tray.is_some();
            ui.horizontal(|ui| {
                if switch(ui, &mut self.cfg.start_minimized).changed() {
                    self.save();
                }
                ui.label(if tray { "When started with the computer, go straight to the tray" } else { "When started with the computer, start minimized" });
            });
            if tray {
                ui.horizontal(|ui| {
                    if switch(ui, &mut self.cfg.close_to_tray).changed() {
                        self.save();
                    }
                    ui.label("Close button keeps Strecher running in the tray");
                });
                ui.label(RichText::new("Click the tray icon to open Strecher again. Use Quit in its menu to exit.").size(12.0).color(MUTED));
            }
        });

        card(ui, |ui| {
            ui.label(RichText::new("Profiles").color(WHITE));
            ui.horizontal(|ui| {
                if switch(ui, &mut self.cfg.auto_profiles).changed() {
                    self.save();
                }
                ui.label("Switch to a game's profile when that game is in focus");
            });
            ui.label(RichText::new(format!("{} {}. Manage them with the Profile row on the Resolution and Brightness tabs.", self.cfg.profiles.len(), if self.cfg.profiles.len() == 1 { "profile" } else { "profiles" })).size(12.0).color(MUTED));
        });

        card(ui, |ui| {
            ui.label(RichText::new("Hotkeys").color(WHITE));
            if !cfg!(windows) {
                ui.label(RichText::new("Hotkeys work on Windows only.").size(12.0).color(MUTED));
            }
            let mut changed = false;
            for (slot, label) in [(1u8, "Turn the stretch on or off"), (2u8, "Put everything back to normal")] {
                ui.horizontal(|ui| {
                    ui.label(RichText::new(label).color(MUTED));
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        let current = if slot == 1 { self.cfg.hotkey_toggle.clone() } else { self.cfg.hotkey_revert.clone() };
                        let text = if self.capturing == Some(slot) { "Press the new keys...".to_string() } else { current };
                        if ui.add(egui::Button::new(RichText::new(text).monospace()).min_size(Vec2::new(170.0, 28.0))).clicked() {
                            self.capturing = Some(slot);
                        }
                    });
                });
            }
            if let Some(slot) = self.capturing {
                let pressed = ui.input(|i| {
                    i.events.iter().find_map(|e| match e {
                        egui::Event::Key { key, pressed: true, modifiers, .. } => Some((*key, *modifiers)),
                        _ => None,
                    })
                });
                if let Some((key, m)) = pressed {
                    if key == egui::Key::Escape {
                        self.capturing = None;
                    } else if crate::hotkeys::key_code(key.name()).is_some() {
                        let mut parts = vec![];
                        if m.ctrl || m.command { parts.push("Ctrl"); }
                        if m.alt { parts.push("Alt"); }
                        if m.shift { parts.push("Shift"); }
                        let combo = format!("{}{}{}", parts.join("+"), if parts.is_empty() { "" } else { "+" }, key.name());
                        if slot == 1 { self.cfg.hotkey_toggle = combo.clone(); } else { self.cfg.hotkey_revert = combo.clone(); }
                        linfo!("Hotkey set to {combo}");
                        self.capturing = None;
                        changed = true;
                    }
                }
                ui.label(RichText::new("Press a key with Ctrl, Alt or Shift (F1-F24, A-Z, 0-9). Esc cancels.").size(12.0).color(MUTED));
            }
            if changed {
                self.save();
                crate::hotkeys::start(Arc::clone(engine), Arc::clone(bright));
            }
        });

        card(ui, |ui| {
            ui.label(RichText::new("Updates").color(WHITE));
            ui.horizontal(|ui| {
                if switch(ui, &mut self.cfg.auto_check_updates).changed() {
                    self.save();
                }
                ui.label("Check for updates when Strecher starts");
            });
            ui.horizontal(|ui| {
                if ui.button("Check now").clicked() {
                    let st = Arc::clone(&self.update);
                    let branch = self.cfg.update_branch.clone();
                    let ctx = ui.ctx().clone();
                    std::thread::spawn(move || {
                        match updater::check(&branch) {
                            Some(u) => *st.lock().unwrap() = UpdateState::Available(u),
                            None => linfo!("You have the latest version."),
                        }
                        ctx.request_repaint();
                    });
                }
                let branch = if self.cfg.update_branch.is_empty() { updater::BUILD_BRANCH } else { &self.cfg.update_branch };
                ui.label(RichText::new(format!("v{}  from {branch}", updater::VERSION)).monospace().size(12.0).color(MUTED));
            });
        });

        card(ui, |ui| {
            ui.label(RichText::new("Logs").color(WHITE));
            ui.horizontal(|ui| {
                if ui.button("Open log folder").clicked() {
                    if let Some(p) = logx::path().and_then(|p| p.parent().map(|d| d.to_path_buf())) {
                        open_path(&p);
                    }
                }
                if let Some(p) = logx::path() {
                    ui.label(RichText::new(p.display().to_string()).monospace().size(11.0).color(MUTED));
                }
            });
        });
        if !self.settings_msg.is_empty() {
            ui.label(RichText::new(&self.settings_msg).color(WHITE).size(12.0));
        }
    }
}

impl App {
    /// Real DPI used for all maths: measured if available, otherwise what you typed.
    fn eff_dpi(&self) -> f32 {
        if self.cfg.measured_dpi > 0.0 { self.cfg.measured_dpi } else { self.cfg.mouse_dpi as f32 }
    }

    fn sensitivity(&mut self, ui: &mut egui::Ui) {
        use crate::sens;
        // ---- Your mouse
        card(ui, |ui| {
            ui.label(RichText::new("Your mouse").color(WHITE));
            ui.horizontal(|ui| {
                ui.label(RichText::new("DPI in your mouse software").color(MUTED));
                if ui.add(egui::DragValue::new(&mut self.cfg.mouse_dpi).range(100..=32000).speed(10)).changed() {
                    self.cfg.measured_dpi = 0.0; // a new DPI needs a new measurement
                    self.save();
                }
            });
            if self.cfg.measured_dpi > 0.0 {
                let diff = (self.cfg.measured_dpi / self.cfg.mouse_dpi as f32 - 1.0) * 100.0;
                ui.label(RichText::new(format!("Measured real DPI: {:.0}  ({:+.1}% from {})", self.cfg.measured_dpi, diff, self.cfg.mouse_dpi)).monospace().size(13.0));
            }
            match self.dpi_test.clone() {
                None => {
                    if ui.button("Measure real DPI").clicked() {
                        self.dpi_test = Some(sens::DpiTest::default());
                    }
                    ui.label(RichText::new("Mice are often a few percent off their advertised DPI. A ruler test fixes that so every number below is exact.").size(12.0).color(MUTED));
                }
                Some(mut t) => {
                    ui.horizontal(|ui| {
                        ui.label(RichText::new("Slide distance").color(MUTED));
                        ui.add(egui::DragValue::new(&mut self.dpi_cm).range(5.0..=40.0).speed(0.5).suffix(" cm"));
                    });
                    ui.label(RichText::new(format!(
                        "Put the mouse against a ruler at 0. Hold the left button anywhere in this box, slide exactly {:.0} cm in a straight line, then let go.", self.dpi_cm)).size(12.0));
                    let (rect, resp) = ui.allocate_exact_size(Vec2::new(ui.available_width(), 70.0), egui::Sense::click_and_drag());
                    ui.painter().rect_filled(rect, 0.0, FIELD);
                    ui.painter().rect_stroke(rect, 0.0, Stroke::new(1.0_f32, if t.holding { WHITE } else { EDGE }));
                    let (raw, down) = ui.input(|i| {
                        let mut d = Vec2::ZERO;
                        let mut seen = false;
                        for e in &i.events {
                            if let egui::Event::MouseMoved(v) = e { d += *v; seen = true; }
                        }
                        (seen.then_some(d), i.pointer.primary_down())
                    });
                    if resp.drag_started() {
                        t = sens::DpiTest { holding: true, ..Default::default() };
                    }
                    if t.holding {
                        if let Some(d) = raw {
                            t.counts_x += d.x as f64;
                            t.counts_y += d.y as f64;
                        }
                        if !down {
                            t.holding = false;
                            t.done = true;
                        }
                        ui.ctx().request_repaint();
                    }
                    let msg = if t.holding { format!("Measuring... {:.0} counts", t.counts()) }
                        else if t.done { format!("{:.0} counts over {:.0} cm", t.counts(), self.dpi_cm) }
                        else { "Hold the left button here and slide".to_string() };
                    ui.painter().text(rect.center(), egui::Align2::CENTER_CENTER, msg, egui::FontId::monospace(13.0), TEXT);
                    let mut keep = true;
                    if t.done {
                        let dpi = sens::measured_dpi(t.counts(), self.dpi_cm as f64) as f32;
                        if t.counts() < 50.0 {
                            ui.label(RichText::new("No raw mouse movement was received. Try again, holding the button inside the box.").size(12.0));
                        } else {
                            ui.label(RichText::new(format!("Real DPI: {dpi:.0}")).monospace().size(15.0).color(WHITE));
                        }
                        ui.horizontal(|ui| {
                            if t.counts() >= 50.0 && ui.button("Use this").clicked() {
                                self.cfg.measured_dpi = dpi;
                                linfo!("Measured real DPI {dpi:.0} (set to {})", self.cfg.mouse_dpi);
                                self.save();
                                keep = false;
                            }
                            if ui.button("Try again").clicked() {
                                t = sens::DpiTest::default();
                            }
                            if ui.button("Cancel").clicked() {
                                keep = false;
                            }
                        });
                    }
                    self.dpi_test = keep.then_some(t);
                }
            }
        });

        // ---- Aim test
        card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new("Aim test").color(WHITE));
                if self.cfg.best_cm360 > 0.0 {
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        ui.label(RichText::new(format!("Your best: {:.1} cm per 360", self.cfg.best_cm360)).monospace().size(13.0));
                    });
                }
            });
            ui.label(RichText::new(format!(
                "About 3 minutes, full screen. Flick to {} targets per round and click them, at {} different speeds. Strecher scores time, missed clicks and overshooting, then picks the speed you aim best at. Esc stops.",
                sens::TARGETS_PER_ROUND, sens::AimTest::new().total_rounds())).size(12.0).color(MUTED));
            ui.horizontal(|ui| {
                if ui.add(egui::Button::new(RichText::new("Start aim test").color(Color32::BLACK)).fill(WHITE)).clicked() {
                    self.aim = Some(sens::AimTest::new());
                    let ctx = ui.ctx();
                    ctx.send_viewport_cmd(egui::ViewportCommand::Fullscreen(true));
                    ctx.send_viewport_cmd(egui::ViewportCommand::CursorGrab(egui::CursorGrab::Confined));
                    ctx.send_viewport_cmd(egui::ViewportCommand::CursorVisible(false));
                    linfo!("Aim test started at {:.0} DPI", self.eff_dpi());
                }
                ui.label(RichText::new("or set it yourself:").size(12.0).color(MUTED));
                if ui.add(egui::DragValue::new(&mut self.cfg.best_cm360).range(0.0..=120.0).speed(0.2).suffix(" cm/360")).changed() {
                    self.save();
                }
            });
        });

        // ---- Per game
        card(ui, |ui| {
            ui.label(RichText::new("In-game sensitivity").color(WHITE));
            let dpi = self.eff_dpi() as f64;
            let cm = self.cfg.best_cm360 as f64;
            if cm <= 0.0 {
                ui.label(RichText::new("Run the aim test (or set cm/360) to see your sensitivity for each game.").size(12.0).color(MUTED));
            } else {
                ui.label(RichText::new(format!("{cm:.1} cm per 360 at {dpi:.0} DPI. Type these into each game's mouse settings.")).size(12.0).color(MUTED));
                egui::Grid::new("sens-table").num_columns(2).spacing([24.0, 6.0]).show(ui, |ui| {
                    for (name, _, yaw) in crate::games::KNOWN {
                        if let Some(y) = yaw {
                            ui.label(*name);
                            let v = sens::sens_for(cm, dpi, *y);
                            let txt = if *name == "Fortnite" { format!("{v:.2}%") } else { format!("{v:.3}") };
                            ui.label(RichText::new(txt).monospace().color(WHITE));
                            ui.end_row();
                        }
                    }
                });
                ui.label(RichText::new("Roblox: only for games that use Roblox's default camera; many Roblox games set their own. Rainbow Six Siege assumes the default multiplier (0.02).").size(11.0).color(MUTED));
            }
        });

        // ---- Other games
        card(ui, |ui| {
            ui.label(RichText::new("Other games (ROB RUN, PUBG, Tarkov and more)").color(WHITE));
            ui.label(RichText::new("These games don't publish their formula, so measure once: in the game, slide the mouse along a ruler until you turn exactly one full circle, and note how many cm it took.").size(12.0).color(MUTED));
            egui::Grid::new("other-game").num_columns(2).spacing([14.0, 8.0]).show(ui, |ui| {
                ui.label(RichText::new("Your current in-game sensitivity").color(MUTED));
                ui.add(egui::DragValue::new(&mut self.other_sens).range(0.0001..=1000.0).speed(0.01));
                ui.end_row();
                ui.label(RichText::new("cm it took for a full circle").color(MUTED));
                ui.add(egui::DragValue::new(&mut self.other_cm).range(1.0..=300.0).speed(0.2).suffix(" cm"));
                ui.end_row();
            });
            if self.cfg.best_cm360 > 0.0 {
                let v = sens::rescale(self.other_sens, self.other_cm, self.cfg.best_cm360 as f64);
                ui.label(RichText::new(format!("Set it to {v:.3}")).monospace().size(15.0).color(WHITE));
            }
        });
    }

    /// Full-screen aim test.
    fn aim_view(&mut self, ctx: &egui::Context) {
        use crate::sens::{Phase, TARGETS_PER_ROUND, TARGET_HALF_DEG};
        let dpi = self.eff_dpi();
        let mut finish = false;
        let mut cancel = false;
        let (raw, clicked, esc, ptr_delta) = ctx.input(|i| {
            let mut d = Vec2::ZERO;
            let mut seen = false;
            for e in &i.events {
                if let egui::Event::MouseMoved(v) = e { d += *v; seen = true; }
            }
            (seen.then_some(d), i.pointer.primary_pressed(), i.key_pressed(egui::Key::Escape), i.pointer.delta())
        });
        if let Some(t) = self.aim.as_mut() {
            match raw {
                Some(d) => { t.raw_seen = true; t.look(d.x, d.y, dpi); }
                // No raw input on this system: fall back to cursor movement (less exact).
                None if !t.raw_seen => t.look(ptr_delta.x, ptr_delta.y, dpi),
                None => {}
            }
            if esc { cancel = true; }
            if clicked && t.click() { finish = true; }
        }
        let Some(t) = self.aim.as_ref() else { return };
        egui::CentralPanel::default().frame(egui::Frame::none().fill(BG)).show(ctx, |ui| {
            let r = ui.max_rect();
            let p = ui.painter();
            let c = r.center();
            let f = (r.width() / 2.0) / (103f32.to_radians() / 2.0).tan();
            let project = |yaw: f32, pitch: f32| -> Option<egui::Pos2> {
                let dy = (yaw - t.yaw).to_radians();
                if dy.abs() > 1.4 { return None; }
                let dp = (pitch - t.pitch).to_radians();
                Some(egui::pos2(c.x + f * dy.tan(), c.y - f * dp.tan() / dy.cos()))
            };
            // Reference grid so turning is visible.
            let base = (t.yaw / 15.0).floor() as i32;
            for k in (base - 6)..=(base + 6) {
                if let (Some(a), Some(b)) = (project(k as f32 * 15.0, -40.0), project(k as f32 * 15.0, 40.0)) {
                    p.line_segment([a, b], Stroke::new(1.0_f32, Color32::from_gray(0x1F)));
                }
            }
            for pitch in [-30.0f32, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0] {
                let y = c.y - f * (pitch - t.pitch).to_radians().tan();
                p.hline(r.x_range(), y, Stroke::new(1.0_f32, Color32::from_gray(if pitch == 0.0 { 0x2A } else { 0x18 })));
            }
            let target_info = t.results.last().filter(|_| t.phase == Phase::Playing)
                .map(|r| format!("Target {} of {}", r.times.len() + 1, TARGETS_PER_ROUND)).unwrap_or_default();
            let hud = format!("Round {} of {}    {:.0} cm per 360    {target_info}    Esc stops", t.round + 1, t.total_rounds(), t.cm360());
            p.text(egui::pos2(r.left() + 20.0, r.top() + 16.0), egui::Align2::LEFT_TOP, hud, egui::FontId::monospace(14.0), MUTED);
            match t.phase {
                Phase::Ready => {
                    let msg = if t.round == 0 { "Click to start.  Flick to each white square and click it." } else { "Round done.  Click when ready for the next speed." };
                    p.text(c, egui::Align2::CENTER_CENTER, msg, egui::FontId::proportional(20.0), WHITE);
                }
                Phase::Playing => {
                    let half = f * TARGET_HALF_DEG.to_radians().tan();
                    match project(t.target.0, t.target.1).filter(|pos| r.expand(half).contains(*pos)) {
                        Some(pos) => { p.rect_filled(egui::Rect::from_center_size(pos, Vec2::splat(half * 2.0)), 0.0, WHITE); }
                        None => {
                            // Off screen: a small triangle at the edge pointing to it.
                            let off_x = (t.target.0 - t.yaw).abs() > (t.target.1 - t.pitch).abs();
                            if off_x {
                                let dir = if t.target.0 > t.yaw { 1.0 } else { -1.0 };
                                let x = if dir > 0.0 { r.right() - 24.0 } else { r.left() + 24.0 };
                                p.add(egui::Shape::convex_polygon(vec![egui::pos2(x + dir * 12.0, c.y), egui::pos2(x, c.y - 12.0), egui::pos2(x, c.y + 12.0)], WHITE, Stroke::NONE));
                            } else {
                                let dir = if t.target.1 > t.pitch { -1.0 } else { 1.0 };
                                let y = if dir < 0.0 { r.top() + 44.0 } else { r.bottom() - 24.0 };
                                p.add(egui::Shape::convex_polygon(vec![egui::pos2(c.x, y + dir * 12.0), egui::pos2(c.x - 12.0, y), egui::pos2(c.x + 12.0, y)], WHITE, Stroke::NONE));
                            }
                        }
                    }
                    let col = if t.on_target() { Color32::BLACK } else { WHITE };
                    p.line_segment([egui::pos2(c.x - 8.0, c.y), egui::pos2(c.x + 8.0, c.y)], Stroke::new(2.0_f32, col));
                    p.line_segment([egui::pos2(c.x, c.y - 8.0), egui::pos2(c.x, c.y + 8.0)], Stroke::new(2.0_f32, col));
                }
                Phase::Done => {}
            }
        });
        ctx.request_repaint();
        if finish || cancel {
            ctx.send_viewport_cmd(egui::ViewportCommand::CursorGrab(egui::CursorGrab::None));
            ctx.send_viewport_cmd(egui::ViewportCommand::CursorVisible(true));
            ctx.send_viewport_cmd(egui::ViewportCommand::Fullscreen(false));
            if let Some(t) = self.aim.take() {
                if finish {
                    let best = t.best_cm();
                    let rounds: Vec<String> = t.results.iter().map(|r| format!("{:.0}cm={:.3}", r.cm360, r.score())).collect();
                    linfo!("Aim test done: best {best:.1} cm/360 ({})", rounds.join(", "));
                    if !t.raw_seen {
                        lwarn!("Raw mouse input wasn't available; the test used cursor movement, which Windows pointer settings can skew.");
                    }
                    self.cfg.best_cm360 = best;
                    self.save();
                } else {
                    linfo!("Aim test stopped");
                }
            }
        }
    }
}


impl App {
    fn color_tab(&mut self, ui: &mut egui::Ui, bst: &BrightStatus) {
        use crate::color::ColorPreset;
        if !bst.supported {
            ui.label(RichText::new("Color control isn't available on this system yet.").color(MUTED));
            return;
        }
        let mut changed = false;
        card(ui, |ui| {
            ui.label(RichText::new("Look").color(WHITE));
            let w = (ui.available_width() - 8.0) / 2.0;
            for row in ColorPreset::ALL.chunks(2) {
                ui.horizontal(|ui| {
                    for p in row {
                        let on = self.cfg.color_preset == *p;
                        let (rect, resp) = ui.allocate_exact_size(Vec2::new(w, 50.0), egui::Sense::click());
                        let fill = if on { WHITE } else if resp.hovered() { HOVER } else { FIELD };
                        ui.painter().rect_filled(rect, 3.0, fill);
                        ui.painter().rect_stroke(rect, 3.0, Stroke::new(1.0_f32, if on { WHITE } else { EDGE }));
                        let (fg, sub) = if on { (Color32::BLACK, Color32::from_gray(0x40)) } else { (TEXT, MUTED) };
                        let mut name = p.name().to_string();
                        if *p == ColorPreset::Vivid { name.push_str("  (recommended)"); }
                        ui.painter().text(rect.left_top() + Vec2::new(10.0, 9.0), egui::Align2::LEFT_TOP, name, egui::FontId::proportional(14.0), fg);
                        ui.painter().text(rect.left_top() + Vec2::new(10.0, 29.0), egui::Align2::LEFT_TOP, p.blurb(), egui::FontId::proportional(11.0), sub);
                        if resp.clicked() && !on {
                            self.cfg.color_preset = *p;
                            linfo!("Color look: {}", p.name());
                            changed = true;
                        }
                    }
                });
            }
        });
        card(ui, |ui| {
            ui.label(RichText::new("Intensity").color(WHITE));
            ui.horizontal(|ui| {
                ui.spacing_mut().slider_width = ui.available_width() - 60.0;
                let mut pct = (self.cfg.color_intensity * 100.0).round();
                let r = ui.add_enabled(self.cfg.color_preset != ColorPreset::Off, egui::Slider::new(&mut pct, 0.0..=100.0).show_value(false));
                ui.label(RichText::new(format!("{pct:.0}%")).monospace().size(13.0));
                if r.changed() {
                    self.cfg.color_intensity = pct / 100.0;
                    if let Some(e) = &self.engine {
                        e.cfg.lock().unwrap().color_intensity = self.cfg.color_intensity;
                    }
                }
                if r.drag_stopped() || r.lost_focus() {
                    changed = true;
                }
            });
            ui.label(RichText::new("Everything else is automatic. It turns on with the same rule as the stretch (see Turn on in Resolution) and goes back to normal when you leave the game.").size(12.0).color(MUTED));
        });
        let status = if bst.vibrance_available {
            "Saturation: NVIDIA Digital Vibrance, the same setting as NVIDIA Control Panel."
        } else if cfg!(windows) {
            "No NVIDIA driver found: you get contrast and tone, but stronger saturation needs an NVIDIA card. (AMD: use Saturation in AMD Software.)"
        } else {
            "Saturation needs the NVIDIA driver on Windows; this system gets contrast and tone only."
        };
        ui.label(RichText::new(status).size(12.0).color(if bst.vibrance_available { TEXT } else { MUTED }));
        if !bst.last_error.is_empty() {
            ui.label(RichText::new(&bst.last_error).size(12.0).color(WHITE));
        }
        if changed {
            self.save();
        }
    }
}

impl App {
    fn performance(&mut self, ui: &mut egui::Ui) {
        use crate::perf;
        let win = cfg!(windows);
        // ---- While gaming
        card(ui, |ui| {
            ui.label(RichText::new("While gaming (automatic)").color(WHITE));
            let mut changed = false;
            ui.horizontal(|ui| {
                changed |= switch(ui, &mut self.cfg.perf_power).changed();
                ui.label("High performance power plan");
            });
            ui.horizontal(|ui| {
                changed |= switch(ui, &mut self.cfg.perf_priority).changed();
                ui.label("High CPU priority for the game");
            });
            if changed {
                self.save();
            }
            let st = perf::BOOST.get().map(|b| b.status()).unwrap_or_default();
            let line = if !win {
                "These work on Windows.".to_string()
            } else if st.active {
                format!("On now.  Power plan: {}.  Game priority: {}.", if st.power.is_empty() { "unchanged" } else { &st.power }, if st.priority.is_empty() { "unchanged" } else { &st.priority })
            } else {
                "Turns on with the same rule as the stretch, and everything goes back to normal when you leave the game.".to_string()
            };
            ui.label(RichText::new(line).size(12.0).color(if st.active { TEXT } else { MUTED }));
        });

        // ---- Optimize this PC
        if self.perf_states.is_empty() {
            self.perf_states = perf::tweak_states();
        }
        card(ui, |ui| {
            ui.label(RichText::new("Optimize this PC for gaming").color(WHITE));
            if !win {
                ui.label(RichText::new("These are Windows settings.").size(12.0).color(MUTED));
                return;
            }
            for t in perf::TWEAKS {
                let done = self.perf_states.iter().any(|s| s.id == t.id && s.done);
                ui.horizontal_top(|ui| {
                    let (r, _) = ui.allocate_exact_size(Vec2::splat(16.0), egui::Sense::hover());
                    if done {
                        ui.painter().rect_filled(r.shrink(1.0), 0.0, WHITE);
                    } else {
                        ui.painter().rect_stroke(r.shrink(1.5), 0.0, Stroke::new(1.0_f32, MUTED));
                    }
                    ui.vertical(|ui| {
                        ui.spacing_mut().item_spacing.y = 2.0;
                        let mut title = t.title.to_string();
                        if t.admin { title.push_str("   admin"); }
                        if t.restart { title.push_str("   restart"); }
                        ui.label(RichText::new(title).size(13.0).color(if done { TEXT } else { WHITE }));
                        ui.label(RichText::new(t.why).size(11.0).color(MUTED));
                    });
                });
            }
            let busy = self.perf_busy.load(std::sync::atomic::Ordering::Relaxed);
            let any_backup = self.perf_states.iter().any(|s| s.backed_up);
            let all_done = self.perf_states.iter().all(|s| s.done);
            ui.horizontal(|ui| {
                let label = if all_done { "Everything is optimized" } else { "Optimize my PC" };
                if ui.add_enabled(!busy && !all_done, egui::Button::new(RichText::new(label).color(Color32::BLACK)).fill(WHITE)).clicked() {
                    self.perf_job(|| perf::optimize_pc().map(|(applied, restart)| {
                        let msg = if applied.is_empty() { "Nothing to change.".to_string() } else { format!("Done: {}.", applied.join(", ")) };
                        (msg, restart)
                    }));
                }
                if ui.add_enabled(!busy && any_backup, egui::Button::new("Undo all")).clicked() {
                    self.perf_job(|| perf::undo_all().map(|(n, restart)| (format!("Put back {n} settings."), restart)));
                }
            });
            let msg = self.perf_msg.lock().unwrap().clone();
            if !msg.is_empty() {
                ui.label(RichText::new(msg).size(12.0));
            }
            if self.perf_restart.load(std::sync::atomic::Ordering::Relaxed) {
                ui.horizontal(|ui| {
                    ui.label(RichText::new("Some changes finish after a restart.").size(12.0).color(WHITE));
                    if self.restart_pending {
                        if ui.button("Cancel restart").clicked() {
                            perf::cancel_restart();
                            self.restart_pending = false;
                        }
                    } else if ui.button("Restart now").clicked() {
                        match perf::restart_pc() {
                            Ok(()) => self.restart_pending = true,
                            Err(e) => *self.perf_msg.lock().unwrap() = e,
                        }
                    }
                });
                if self.restart_pending {
                    ui.label(RichText::new("Restarting in 15 seconds. Save anything you have open.").size(12.0).color(WHITE));
                } else {
                    ui.label(RichText::new("Or just restart later; nothing breaks in the meantime.").size(11.0).color(MUTED));
                }
            }
            ui.label(RichText::new("Every change is backed up first. Undo all puts your original settings back.").size(11.0).color(MUTED));
        });

        // ---- Background apps
        card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new("Background apps").color(WHITE));
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if ui.button("Scan").clicked() {
                        let out = Arc::clone(&self.apps);
                        let games = self.cfg.game_exes.clone();
                        let ctx = ui.ctx().clone();
                        std::thread::spawn(move || {
                            *out.lock().unwrap() = Some(perf::heavy_apps(&games));
                            ctx.request_repaint();
                        });
                    }
                });
            });
            let apps = self.apps.lock().unwrap().clone();
            match apps {
                None => { ui.label(RichText::new("Scan to see which apps use the most memory and CPU. You choose what to close; Strecher never closes anything on its own.").size(12.0).color(MUTED)); }
                Some(list) if list.is_empty() => { ui.label(RichText::new("Nothing heavy is running.").size(12.0).color(MUTED)); }
                Some(list) => {
                    egui::Grid::new("apps").num_columns(4).spacing([16.0, 6.0]).show(ui, |ui| {
                        for a in &list {
                            ui.label(&a.name);
                            ui.label(RichText::new(format!("{:.0} MB", a.mem_mb)).monospace().size(12.0).color(MUTED));
                            ui.label(RichText::new(format!("{:.1}% CPU", a.cpu)).monospace().size(12.0).color(MUTED));
                            if ui.small_button("Close").clicked() {
                                let n = a.name.clone();
                                std::thread::spawn(move || perf::close_app(&n));
                                if let Some(v) = self.apps.lock().unwrap().as_mut() {
                                    v.retain(|x| x.name != a.name);
                                }
                            }
                            ui.end_row();
                        }
                    });
                    ui.label(RichText::new("Close asks the app to exit normally, like clicking its X, so it can save first.").size(11.0).color(MUTED));
                }
            }
        });

        // ---- Temp files
        card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new("Temporary files").color(WHITE));
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if ui.button("Clean up").clicked() {
                        let msg = Arc::clone(&self.temp_msg);
                        let ctx = ui.ctx().clone();
                        std::thread::spawn(move || {
                            let freed = perf::clean_temp();
                            *msg.lock().unwrap() = format!("Freed {:.1} MB.", freed as f64 / 1e6);
                            ctx.request_repaint();
                        });
                    }
                });
            });
            let m = self.temp_msg.lock().unwrap().clone();
            ui.label(RichText::new(if m.is_empty() { "Deletes temporary files older than a day. Files in use are skipped.".to_string() } else { m }).size(12.0).color(MUTED));
        });
    }

    /// Runs a PC-settings job in the background; the result shows under the buttons.
    fn perf_job(&mut self, job: impl FnOnce() -> Result<(String, bool), String> + Send + 'static) {
        let (msg, restart, busy) = (Arc::clone(&self.perf_msg), Arc::clone(&self.perf_restart), Arc::clone(&self.perf_busy));
        busy.store(true, std::sync::atomic::Ordering::Relaxed);
        *msg.lock().unwrap() = "Working... (Windows may ask for administrator permission)".into();
        let done = Arc::clone(&self.perf_refresh);
        std::thread::spawn(move || {
            match job() {
                Ok((m, r)) => {
                    *msg.lock().unwrap() = m;
                    if r {
                        restart.store(true, std::sync::atomic::Ordering::Relaxed);
                    }
                }
                Err(e) => *msg.lock().unwrap() = e,
            }
            busy.store(false, std::sync::atomic::Ordering::Relaxed);
            done.store(true, std::sync::atomic::Ordering::Relaxed);
        });
    }

    fn configs_tab(&mut self, ui: &mut egui::Ui) {
        use crate::configs;
        card(ui, |ui| {
            ui.label(RichText::new("Save current settings").color(WHITE));
            ui.horizontal(|ui| {
                let r = ui.add(egui::TextEdit::singleline(&mut self.cfg_name).desired_width(260.0).hint_text("Name, e.g. ROB RUN ranked"));
                let enter = r.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter));
                if (ui.add_enabled(!self.cfg_name.trim().is_empty(), egui::Button::new(RichText::new("Save").color(Color32::BLACK)).fill(WHITE)).clicked() || enter)
                    && !self.cfg_name.trim().is_empty()
                {
                    let replaced = configs::exists(&self.cfg_name);
                    match configs::save(&self.cfg_name, &self.cfg) {
                        Ok(n) => {
                            self.cfg_msg = format!("{} \"{n}\".", if replaced { "Updated" } else { "Saved" });
                            self.cfg_selected = Some(n);
                        }
                        Err(e) => self.cfg_msg = format!("Couldn't save: {e}"),
                    }
                }
            });
            ui.label(RichText::new("Saves everything: resolution, brightness, color, sensitivity, performance and profiles. Saved configs only change when you press Save.").size(11.0).color(MUTED));
        });

        let list = configs::list();
        let pinned = configs::autoload();
        card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new("Saved configs").color(WHITE));
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if ui.small_button("Open folder").clicked() {
                        open_path(&configs::dir());
                    }
                });
            });
            if list.is_empty() {
                ui.label(RichText::new("No saved configs yet.").size(12.0).color(MUTED));
            }
            for name in &list {
                let selected = self.cfg_selected.as_deref() == Some(name.as_str());
                let is_pinned = pinned.as_deref() == Some(name.as_str());
                let (rect, resp) = ui.allocate_exact_size(Vec2::new(ui.available_width(), 34.0), egui::Sense::click());
                let fill = if selected { WHITE } else if resp.hovered() { HOVER } else { FIELD };
                ui.painter().rect_filled(rect, 3.0, fill);
                ui.painter().rect_stroke(rect, 3.0, Stroke::new(1.0_f32, if selected { WHITE } else { EDGE }));
                let fg = if selected { Color32::BLACK } else { TEXT };
                ui.painter().text(rect.left_center() + Vec2::new(12.0, 0.0), egui::Align2::LEFT_CENTER, name, egui::FontId::proportional(14.0), fg);
                if is_pinned {
                    ui.painter().text(rect.right_center() - Vec2::new(12.0, 0.0), egui::Align2::RIGHT_CENTER, "auto-loads at start", egui::FontId::proportional(11.0), if selected { Color32::from_gray(0x40) } else { MUTED });
                }
                if resp.clicked() {
                    // Clicking loads the config and shows it. Nothing is written back to it.
                    match configs::load(name) {
                        Ok(c) => {
                            self.cfg = c;
                            self.custom = !PRESETS.iter().any(|(w, h, _)| *w == self.cfg.width && *h == self.cfg.height);
                            self.game_text = self.cfg.game_exes.join(", ");
                            self.cfg_selected = Some(name.clone());
                            self.cfg_name = name.clone();
                            self.cfg_msg = format!("Loaded \"{name}\".");
                            linfo!("Loaded config \"{name}\"");
                            self.save(); // live settings only; the saved config file is untouched
                            self.reapply();
                        }
                        Err(e) => self.cfg_msg = format!("Couldn't load \"{name}\": {e}"),
                    }
                }
            }
            ui.add_space(4.0);
            ui.horizontal(|ui| {
                let sel = self.cfg_selected.clone().filter(|s| list.contains(s));
                let sel_pinned = sel.is_some() && sel == pinned;
                let label = if sel_pinned { "Stop auto-loading" } else { "Auto-load this config" };
                if ui.add_enabled(sel.is_some(), egui::Button::new(label)).on_disabled_hover_text("Click a config first").clicked() {
                    if sel_pinned {
                        configs::set_autoload(None);
                        self.cfg_msg = "Auto-load is off.".into();
                    } else if let Some(n) = &sel {
                        configs::set_autoload(Some(n));
                        self.cfg_msg = format!("\"{n}\" will load every time Strecher starts.");
                    }
                }
                if ui.add_enabled(sel.is_some(), egui::Button::new("Delete")).clicked() {
                    if let Some(n) = &sel {
                        configs::delete(n);
                        self.cfg_msg = format!("Deleted \"{n}\".");
                        self.cfg_selected = None;
                    }
                }
            });
            ui.label(RichText::new("To share a config, send its file from the folder. To use one you got, put it in the folder and it shows up here.").size(11.0).color(MUTED));
        });
        if !self.cfg_msg.is_empty() {
            ui.label(RichText::new(&self.cfg_msg).size(12.0).color(WHITE));
        }
    }
}

fn card(ui: &mut egui::Ui, add: impl FnOnce(&mut egui::Ui)) {
    egui::Frame::none().fill(PANEL).stroke(Stroke::new(1.0_f32, EDGE)).rounding(3.0).inner_margin(12.0).show(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.spacing_mut().item_spacing.y = 10.0;
        add(ui);
    });
    ui.add_space(4.0);
}

fn step(ui: &mut egui::Ui, n: u32, done: bool, title: &str, detail: &str) {
    ui.horizontal_top(|ui| {
        let (r, _) = ui.allocate_exact_size(Vec2::splat(20.0), egui::Sense::hover());
        if done {
            ui.painter().rect_filled(r, 0.0, WHITE);
        } else {
            ui.painter().rect_stroke(r.shrink(0.5), 0.0, Stroke::new(1.0_f32, MUTED));
        }
        ui.painter().text(r.center(), egui::Align2::CENTER_CENTER, n.to_string(), egui::FontId::monospace(11.0), if done { Color32::BLACK } else { MUTED });
        ui.vertical(|ui| {
            ui.spacing_mut().item_spacing.y = 3.0;
            ui.label(RichText::new(title).size(13.0));
            ui.label(RichText::new(detail).size(12.0).color(MUTED));
        });
    });
}

/// Square on/off switch (black knob on white when on).
fn switch(ui: &mut egui::Ui, on: &mut bool) -> egui::Response {
    let (r, mut resp) = ui.allocate_exact_size(Vec2::new(34.0, 18.0), egui::Sense::click());
    if resp.clicked() {
        *on = !*on;
        resp.mark_changed();
    }
    let p = ui.painter();
    if *on {
        p.rect_filled(r, 0.0, WHITE);
        p.rect_filled(egui::Rect::from_min_size(egui::pos2(r.right() - 16.0, r.top() + 2.0), Vec2::splat(14.0)), 0.0, Color32::BLACK);
    } else {
        p.rect_filled(r, 0.0, FIELD);
        p.rect_stroke(r.shrink(0.5), 0.0, Stroke::new(1.0_f32, if resp.hovered() { TEXT } else { MUTED }));
        p.rect_filled(egui::Rect::from_min_size(egui::pos2(r.left() + 2.0, r.top() + 2.0), Vec2::splat(14.0)), 0.0, MUTED);
    }
    resp
}

fn banner(ui: &mut egui::Ui, text: &str, add: impl FnOnce(&mut egui::Ui)) {
    egui::Frame::none().fill(FIELD).stroke(Stroke::new(1.0_f32, MUTED)).rounding(3.0).inner_margin(8.0).show(ui, |ui| {
        ui.horizontal(|ui| {
            ui.label(RichText::new(text).color(WHITE));
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), add);
        });
    });
}

fn open_path(p: &std::path::Path) {
    let cmd = if cfg!(windows) { "explorer" } else if cfg!(target_os = "macos") { "open" } else { "xdg-open" };
    if let Err(e) = std::process::Command::new(cmd).arg(p).spawn() {
        lerror!("Could not open {}: {e}", p.display());
    }
}

impl eframe::App for App {
    fn clear_color(&self, _v: &egui::Visuals) -> [f32; 4] {
        [0.0, 0.0, 0.0, 1.0]
    }

    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        if !self.switched {
            if self.loading.lock().unwrap().done.is_some() {
                self.switch_to_main(ctx);
            } else {
                self.splash(ctx);
                ctx.request_repaint_after(Duration::from_millis(30));
                return;
            }
        }
        let Some(engine) = self.engine.clone() else { return };
        // The engine switched profile (game came into focus): reload the settings shown.
        if engine.cfg_version() != self.cfg_seen {
            self.cfg_seen = engine.cfg_version();
            self.cfg = engine.cfg.lock().unwrap().clone();
            self.custom = !PRESETS.iter().any(|(w, h, _)| *w == self.cfg.width && *h == self.cfg.height);
            self.game_text = self.cfg.game_exes.join(", ");
        }
        // Close button keeps Strecher running in the tray (Quit in the tray menu really exits).
        if ctx.input(|i| i.viewport().close_requested()) {
            if let Some(t) = &self.tray {
                if self.cfg.close_to_tray && !t.quitting.load(std::sync::atomic::Ordering::Relaxed) {
                    ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
                    t.hide();
                }
            }
        }
        let st = engine.status();
        let bright = self.bright.clone();
        let bst = bright.as_ref().map(|b| b.status()).unwrap_or_default();

        // The aim test takes over the whole (fullscreen) window.
        if self.aim.is_some() {
            self.aim_view(ctx);
            return;
        }
        if matches!(self.tab, Tab::Resolution | Tab::Brightness | Tab::Color) {
        egui::TopBottomPanel::bottom("monitors")
            .frame(egui::Frame::none().fill(PANEL).stroke(Stroke::new(1.0_f32, EDGE)).inner_margin(egui::Margin::symmetric(18.0, 12.0)))
            .show(ctx, |ui| self.monitors(ui, &engine, &st));
        }

        egui::CentralPanel::default()
            .frame(egui::Frame::none().fill(BG).inner_margin(egui::Margin::symmetric(18.0, 14.0)))
            .show(ctx, |ui| {
                egui::ScrollArea::vertical().auto_shrink([false, false]).show(ui, |ui| {
                    self.header(ui, &st, &bst);
                    ui.add_space(4.0);
                    self.update_banner(ui);
                    self.tabs(ui);
                    ui.add_space(6.0);
                    if matches!(self.tab, Tab::Resolution | Tab::Brightness | Tab::Color) {
                        self.profile_row(ui, &engine);
                        ui.add_space(4.0);
                    }
                    match self.tab {
                        Tab::Resolution => {
                            self.settings(ui, &engine);
                            ui.add_space(10.0);
                            self.actions(ui, &engine, &st);
                        }
                        Tab::Brightness => {
                            if let Some(b) = bright.clone() {
                                self.brightness(ui, &b, &bst);
                            }
                        }
                        Tab::Color => self.color_tab(ui, &bst),
                        Tab::Sensitivity => self.sensitivity(ui),
                        Tab::Performance => {
                            if self.perf_refresh.swap(false, std::sync::atomic::Ordering::Relaxed) {
                                self.perf_states.clear(); // re-read after a job
                            }
                            self.performance(ui);
                        }
                        Tab::Config => self.configs_tab(ui),
                        Tab::Settings => {
                            if let Some(b) = bright.clone() {
                                self.settings_tab(ui, &engine, &b);
                            }
                        }
                    }
                    ui.add_space(10.0);
                    self.log_panel(ui);
                });
            });

        // Idle cheaply: the engine wakes the UI on changes; this is only a fallback.
        ctx.request_repaint_after(Duration::from_secs(2));
    }

    fn on_exit(&mut self, _gl: Option<&eframe::glow::Context>) {
        self.cfg.save();
        if let Some(b) = &self.bright {
            b.shutdown();
        }
        if let Some(e) = &self.engine {
            e.shutdown();
        }
    }
}
