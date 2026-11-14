//! The window: loading screen, then settings (dropdowns), monitors at the bottom, log.
use std::sync::{Arc, Mutex};
use std::time::Duration;

use eframe::egui::{self, Color32, RichText, Rounding, Stroke, Vec2};

use crate::config::{ApplyMode, Config, Scaling};
use crate::engine::{Engine, Status};
use crate::logx::{self, Level};
use crate::{lerror, linfo, updater};

// Gray / black / white palette
const BG: Color32 = Color32::from_rgb(0x0A, 0x0A, 0x0A);
const PANEL: Color32 = Color32::from_rgb(0x14, 0x14, 0x14);
const FIELD: Color32 = Color32::from_rgb(0x1C, 0x1C, 0x1C);
const HOVER: Color32 = Color32::from_rgb(0x2A, 0x2A, 0x2A);
const EDGE: Color32 = Color32::from_rgb(0x2E, 0x2E, 0x2E);
const MUTED: Color32 = Color32::from_rgb(0x8C, 0x8C, 0x8C);
const TEXT: Color32 = Color32::from_rgb(0xE8, 0xE8, 0xE8);
const WHITE: Color32 = Color32::WHITE;

const MAIN: Vec2 = Vec2::new(500.0, 640.0);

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
    pub done: Option<(Arc<Engine>, Option<updater::Update>)>,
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
    v.selection.bg_fill = Color32::from_gray(0x55);
    v.selection.stroke = Stroke::new(1.0_f32, WHITE);
    v.hyperlink_color = WHITE;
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
    pub fn new(cc: &eframe::CreationContext<'_>, loading: Arc<Mutex<Loading>>) -> Self {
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
        let Some((engine, update)) = done else { return };
        self.cfg = engine.cfg.lock().unwrap().clone();
        self.custom = !PRESETS.iter().any(|(w, h, _)| *w == self.cfg.width && *h == self.cfg.height);
        self.game_text = self.cfg.game_exes.join(", ");
        if let Some(u) = update {
            *self.update.lock().unwrap() = UpdateState::Available(u);
        }
        let c = ctx.clone();
        engine.set_notify(Box::new(move || c.request_repaint()));
        self.engine = Some(engine);
        ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(true));
        ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(MAIN));
        if let Some(screen) = ctx.input(|i| i.viewport().monitor_size) {
            let pos = ((screen - MAIN) / 2.0).max(Vec2::ZERO);
            ctx.send_viewport_cmd(egui::ViewportCommand::OuterPosition(pos.to_pos2()));
        }
        self.switched = true;
    }

    fn header(&self, ui: &mut egui::Ui, st: &Status) {
        ui.horizontal(|ui| {
            ui.add(egui::Image::new(&self.logo).fit_to_exact_size(Vec2::splat(40.0)));
            ui.vertical(|ui| {
                ui.add_space(2.0);
                ui.label(RichText::new("Strecher").heading().color(WHITE));
                let who = if st.focused_exe.is_empty() { "nothing".to_string() } else { st.focused_exe.clone() };
                let line = match self.cfg.mode {
                    ApplyMode::Auto if st.game_focused => format!("Game in focus: {who}"),
                    ApplyMode::Auto => format!("Waiting for the game (in focus: {who})"),
                    ApplyMode::Manual => "Manual mode".to_string(),
                };
                ui.label(RichText::new(line).size(12.0).color(MUTED));
            });
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                let (text, fill, fg) = if st.applied.is_empty() {
                    ("Off".to_string(), FIELD, MUTED)
                } else {
                    (format!("On  {}\u{00d7}{}", self.cfg.width, self.cfg.height), WHITE, Color32::BLACK)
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
                for m in [ApplyMode::Auto, ApplyMode::Manual] {
                    if ui.selectable_label(self.cfg.mode == m, m.label()).clicked() {
                        self.cfg.mode = m;
                        changed = true;
                    }
                }
            });
            ui.end_row();

            if self.cfg.mode == ApplyMode::Auto {
                ui.label(RichText::new("Game").color(MUTED));
                ui.horizontal(|ui| {
                    let r = ui.add(egui::TextEdit::singleline(&mut self.game_text).desired_width(150.0).hint_text("robrun"));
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
        let st = engine.status();

        egui::TopBottomPanel::bottom("monitors")
            .frame(egui::Frame::none().fill(PANEL).stroke(Stroke::new(1.0_f32, EDGE)).inner_margin(egui::Margin::symmetric(18.0, 12.0)))
            .show(ctx, |ui| self.monitors(ui, &engine, &st));

        egui::CentralPanel::default()
            .frame(egui::Frame::none().fill(BG).inner_margin(egui::Margin::symmetric(18.0, 14.0)))
            .show(ctx, |ui| {
                egui::ScrollArea::vertical().auto_shrink([false, false]).show(ui, |ui| {
                    self.header(ui, &st);
                    ui.add_space(4.0);
                    self.update_banner(ui);
                    ui.separator();
                    ui.add_space(4.0);
                    self.settings(ui, &engine);
                    ui.add_space(10.0);
                    self.actions(ui, &engine, &st);
                    ui.add_space(10.0);
                    self.log_panel(ui);
                });
            });

        // Idle cheaply: the engine wakes the UI on changes; this is only a fallback.
        ctx.request_repaint_after(Duration::from_secs(2));
    }

    fn on_exit(&mut self, _gl: Option<&eframe::glow::Context>) {
        self.cfg.save();
        if let Some(e) = &self.engine {
            e.shutdown();
        }
    }
}
