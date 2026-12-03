//! Drawing. Widgets return `Action`s instead of changing the app directly, so
//! `App::apply_action` (main.rs) does every change in one place.
use eframe::egui::{self, Color32, Frame, Margin, Painter, Pos2, Rect, RichText, Rounding, Sense, Shape, Stroke, Vec2};
use std::sync::atomic::Ordering;

use crate::beta;
use crate::config::{ClickButton, HotkeyKind, STOP_CYCLES, STOP_HOURS};
use crate::keys;
use crate::player::{self, PointCheck, LOST_SCORE};
use crate::recorder::Stage;
use crate::route::PointKind;
use crate::stats;
use crate::{App, GameStatus, Tab, BOOT_STAGES};

// Grow-room palette: dark potting soil, leaf green for "ready",
// grow-lamp amber for "growing / waiting", clay red for problems.
pub(crate) const BG: u32 = 0x11130F; // soil
pub(crate) const PANEL: u32 = 0x191C16; // level 1 surface
pub(crate) const RAISED: u32 = 0x21251D; // level 2 (hero / modal)
pub(crate) const EDGE: u32 = 0x2C3227;
pub(crate) const HIGHLIGHT: u32 = 0x3A4233; // 1px top edge light on raised surfaces
pub(crate) const TEXT: u32 = 0xECEFE6;
pub(crate) const MUTED: u32 = 0x8F9886;
pub(crate) const EMERALD: u32 = 0x7BD389; // leaf green
pub(crate) const AMBER: u32 = 0xE8A93B; // grow lamp
pub(crate) const RED: u32 = 0xE5604D; // clay
pub(crate) const BUTTON: u32 = 0x252A20;
pub(crate) const BUTTON_HOVER: u32 = 0x2F3529;

pub(crate) fn hex(v: u32) -> Color32 {
    Color32::from_rgb((v >> 16) as u8, (v >> 8) as u8, v as u8)
}

pub(crate) fn muted(text: impl Into<String>) -> RichText {
    RichText::new(text).color(hex(MUTED))
}

/// What a widget wants the app to do. Applied after drawing.
#[derive(Debug, Clone, PartialEq)]
pub enum Action {
    StartRun,
    StopRun,
    ToggleConfigs,
    CloseConfigs,
    LoadConfig(String),
    PinConfig(Option<String>),
    SaveConfig,
    DiscardRecording,
    TablesDone,
    BeginRebind(HotkeyKind),
    SetAutostart(bool),
    OpenLogs,
    OpenConfigs,
    CheckUpdates,
    InstallUpdate,
    SetTab(Tab),
    PauseRun,
    ResumeRun,
    OpenDebugFolder,
    TestDetection,
    TestPointCheck,
    WalkToPoint,
    AccountSignOut,
    /// First click on Delete: asks the user to confirm.
    AskDelete(String),
    CancelDelete,
    DeleteConfig(String),
}

pub fn apply_theme(ctx: &egui::Context) {
    let mut v = egui::Visuals::dark();
    v.panel_fill = hex(PANEL);
    v.window_fill = hex(PANEL);
    v.extreme_bg_color = hex(BG);
    v.faint_bg_color = hex(PANEL);
    v.override_text_color = Some(hex(TEXT));
    v.window_rounding = Rounding::same(14.0);
    v.menu_rounding = Rounding::same(8.0);
    v.window_fill = hex(RAISED);
    v.window_stroke = Stroke::new(1.0_f32, hex(HIGHLIGHT));
    v.window_shadow = egui::epaint::Shadow { offset: Vec2::new(0.0, 12.0), blur: 40.0, spread: 0.0, color: Color32::from_black_alpha(150) };
    v.popup_shadow = egui::epaint::Shadow { offset: Vec2::new(0.0, 6.0), blur: 18.0, spread: 0.0, color: Color32::from_black_alpha(110) };
    v.selection.bg_fill = Color32::from_rgba_unmultiplied(61, 220, 151, 80);
    v.selection.stroke = Stroke::new(1.0_f32, hex(EMERALD));
    let round = Rounding::same(6.0);
    for w in [&mut v.widgets.noninteractive, &mut v.widgets.inactive, &mut v.widgets.hovered, &mut v.widgets.active, &mut v.widgets.open] {
        w.rounding = round;
    }
    v.widgets.noninteractive.bg_stroke = Stroke::new(1.0_f32, hex(EDGE));
    v.widgets.inactive.weak_bg_fill = hex(BUTTON);
    v.widgets.inactive.bg_fill = hex(BUTTON);
    v.widgets.inactive.bg_stroke = Stroke::new(1.0_f32, hex(EDGE));
    v.widgets.hovered.weak_bg_fill = hex(BUTTON_HOVER);
    v.widgets.hovered.bg_fill = hex(BUTTON_HOVER);
    v.widgets.active.weak_bg_fill = hex(EDGE);
    v.widgets.active.bg_fill = hex(EDGE);
    ctx.set_visuals(v);
    ctx.style_mut(|s| {
        s.spacing.item_spacing = Vec2::new(8.0, 8.0);
        s.spacing.button_padding = Vec2::new(12.0, 6.0);
    });
}

/// The app logo (layered green grow plant, assets/icon.png) as a texture,
/// uploaded once and cached in egui's temp memory.
fn logo_texture(ctx: &egui::Context) -> Option<egui::TextureHandle> {
    let id = egui::Id::new("app_logo_texture");
    if let Some(t) = ctx.data(|d| d.get_temp::<egui::TextureHandle>(id)) {
        return Some(t);
    }
    let img = image::load_from_memory(include_bytes!("../assets/icon.png")).ok()?.to_rgba8();
    let size = [img.width() as usize, img.height() as usize];
    let colour = egui::ColorImage::from_rgba_unmultiplied(size, img.as_raw());
    let tex = ctx.load_texture("app_logo", colour, egui::TextureOptions::LINEAR);
    ctx.data_mut(|d| d.insert_temp(id, tex.clone()));
    Some(tex)
}

/// Draw the logo centred at `centre` with the given side length; falls back
/// to the faceted hexagon if the image can't be decoded.
pub(crate) fn logo(ctx: &egui::Context, p: &Painter, centre: Pos2, side: f32) {
    match logo_texture(ctx) {
        Some(t) => {
            let r = Rect::from_center_size(centre, Vec2::splat(side));
            p.image(t.id(), r, Rect::from_min_max(Pos2::ZERO, Pos2::new(1.0, 1.0)), Color32::WHITE);
        }
        None => hexagon(p, centre, side * 0.45, hex(EMERALD)),
    }
}

fn hexagon(p: &Painter, centre: Pos2, radius: f32, fill: Color32) {
    let points = |r: f32| -> Vec<Pos2> {
        (0..6)
            .map(|i| {
                let a = (60.0 * i as f32 - 90.0).to_radians();
                Pos2::new(centre.x + r * a.cos(), centre.y + r * a.sin())
            })
            .collect()
    };
    p.add(Shape::convex_polygon(points(radius), fill, Stroke::NONE));
    p.add(Shape::convex_polygon(points(radius * 0.45), hex(BG), Stroke::NONE));
}

/// A stem plus two angled leaves, height scaled by `grow` (0..1).
/// Leaves are flat faceted triangles, no curves.
fn sprout(p: &Painter, base: Pos2, grow: f32, colour: Color32) {
    let h = 4.0 + 14.0 * grow;
    let top = Pos2::new(base.x, base.y - h);
    p.line_segment([base, top], Stroke::new(2.0_f32, colour));
    let leaf = (3.0 + 6.0 * grow).max(0.0);
    let mid = Pos2::new(base.x, base.y - h * 0.6);
    p.add(Shape::convex_polygon(
        vec![mid, Pos2::new(mid.x - leaf, mid.y - leaf * 0.9), Pos2::new(mid.x - leaf * 0.3, mid.y - leaf * 0.2)],
        colour,
        Stroke::NONE,
    ));
    p.add(Shape::convex_polygon(
        vec![top, Pos2::new(top.x + leaf * 0.3, top.y + leaf * 0.2), Pos2::new(top.x + leaf, top.y - leaf * 0.9)],
        colour,
        Stroke::NONE,
    ));
}

/// Loading screen: logo, title, progress bar, stage text, version.
/// `signing_in` is true when an account email is remembered: the last stage then reads "Signing in…".
pub fn draw_boot(ctx: &egui::Context, stage: usize, version: &str, signing_in: bool) {
    egui::CentralPanel::default().frame(Frame::none().fill(hex(BG))).show(ctx, |ui| {
        let rect = ui.max_rect();
        let p = ui.painter();
        let cx = rect.center().x;
        logo(ctx, p, Pos2::new(cx, rect.top() + 58.0), 84.0);
        p.text(
            Pos2::new(cx, rect.top() + 118.0),
            egui::Align2::CENTER_CENTER,
            "Greenhouse",
            egui::FontId::proportional(20.0),
            hex(TEXT),
        );
        let bar = Rect::from_center_size(Pos2::new(cx, rect.top() + 146.0), Vec2::new(300.0, 6.0));
        p.rect_filled(bar, Rounding::same(3.0), hex(EDGE));
        let frac = (stage as f32 / (BOOT_STAGES.len() - 1) as f32).clamp(0.0, 1.0);
        let filled = Rect::from_min_size(bar.min, Vec2::new(bar.width() * frac, bar.height()));
        p.rect_filled(filled, Rounding::same(3.0), hex(EMERALD));
        // The one motion moment: a sprout grows from the head of the bar.
        sprout(p, Pos2::new(filled.right(), bar.top()), frac, hex(EMERALD));
        p.text(
            Pos2::new(cx, rect.top() + 172.0),
            egui::Align2::CENTER_CENTER,
            boot_label(stage, signing_in),
            egui::FontId::proportional(14.0),
            hex(MUTED),
        );
        p.text(
            Pos2::new(rect.right() - 12.0, rect.bottom() - 10.0),
            egui::Align2::RIGHT_BOTTOM,
            format!("v{version}"),
            egui::FontId::proportional(12.0),
            hex(MUTED),
        );
    });
}

/// The loading text. The last stage is "Signing in…" for a remembered account.
/// It is a label only: nothing signs in until the password is typed.
fn boot_label(stage: usize, signing_in: bool) -> &'static str {
    let last = BOOT_STAGES.len() - 1;
    if signing_in && stage >= last {
        "Signing in…"
    } else {
        BOOT_STAGES[stage.min(last)]
    }
}

/// Full window once loaded: header, banners, tab content, status line.
pub fn draw_main(app: &mut App, ctx: &egui::Context, actions: &mut Vec<Action>) {
    // Floating chrome: translucent "glass" bar with a 1px light edge at the
    // bottom (egui has no backdrop blur, so this is the faked version).
    egui::TopBottomPanel::top("header")
        .show_separator_line(false)
        .frame(
            Frame::none()
                .fill(Color32::from_rgba_unmultiplied(33, 37, 29, 230))
                .inner_margin(Margin::symmetric(16.0, 10.0)),
        )
        .show(ctx, |ui| {
            let r = ui.max_rect();
            ui.painter().hline(r.x_range(), r.bottom() + 9.5, Stroke::new(1.0_f32, hex(HIGHLIGHT)));
            ui.horizontal(|ui| {
                let (spot, _) = ui.allocate_exact_size(Vec2::splat(26.0), Sense::hover());
                logo(ctx, ui.painter(), spot.center(), 26.0);
                ui.label(RichText::new("Greenhouse").strong().size(16.0));
                ui.add_space(16.0);
                for (tab, label) in [(Tab::Run, "Run"), (Tab::Setup, "Setup"), (Tab::Settings, "Settings"), (Tab::Log, "Log")] {
                    let text = RichText::new(label).size(14.0);
                    if ui.selectable_label(app.tab == tab, text).clicked() {
                        actions.push(Action::SetTab(tab));
                    }
                }
            });
            if let Some(err) = &app.input_error {
                banner(ui, RED, err);
            }
            update_banner(app, ui, actions);
        });

    egui::TopBottomPanel::bottom("status")
        .frame(Frame::none().fill(hex(PANEL)).inner_margin(Margin::symmetric(16.0, 6.0)))
        .show(ctx, |ui| {
            let running = app.run.lock().map(|r| r.running).unwrap_or(false);
            let notice = if !running && app.notice == "Stopping…" { "Stopped. Press Start to go again.".to_string() } else { app.notice.clone() };
            ui.label(muted(notice));
        });

    egui::CentralPanel::default()
        .frame(Frame::none().fill(hex(BG)).inner_margin(Margin::same(16.0)))
        .show(ctx, |ui| match app.tab {
            Tab::Run => {
                egui::ScrollArea::vertical()
                    .auto_shrink([false, false])
                    .show(ui, |ui| draw_run(app, ui, actions));
            }
            Tab::Setup => draw_setup(app, ui, actions),
            Tab::Settings => draw_settings(app, ui, actions),
            Tab::Log => draw_log(app, ui, actions),
        });

    if app.show_configs {
        draw_configs(app, ctx, actions);
    }
    draw_detection_window(app, ctx);
}

pub(crate) fn banner(ui: &mut egui::Ui, colour: u32, text: &str) {
    Frame::none()
        .fill(hex(BG))
        .stroke(Stroke::new(1.0_f32, hex(colour)))
        .rounding(Rounding::same(6.0))
        .inner_margin(Margin::symmetric(10.0, 6.0))
        .show(ui, |ui| {
            ui.label(RichText::new(text).color(hex(colour)));
        });
}

fn update_banner(app: &App, ui: &mut egui::Ui, actions: &mut Vec<Action>) {
    if let Some(info) = &app.update.available {
        if app.update.installing_version.is_none() {
            ui.horizontal(|ui| {
                ui.label(RichText::new(format!("Update available: v{}", info.version)).color(hex(AMBER)));
                if ui.button("Install").clicked() {
                    actions.push(Action::InstallUpdate);
                }
            });
        }
    }
    if let Some(v) = &app.update.installing_version {
        ui.label(RichText::new(format!("Installing v{v}…")).color(hex(AMBER)));
        let frac = app.update.progress.load(Ordering::Relaxed) as f32 / 1000.0;
        ui.add(egui::ProgressBar::new(frac.clamp(0.0, 1.0)).desired_width(360.0).show_percentage());
    }
}

/// Level 1 surface: plain content panel, flat, small radius, no border.
pub(crate) fn card(ui: &mut egui::Ui, add: impl FnOnce(&mut egui::Ui)) {
    Frame::none()
        .fill(hex(PANEL))
        .rounding(Rounding::same(6.0))
        .inner_margin(Margin::same(14.0))
        .show(ui, |ui| {
            ui.set_min_width(ui.available_width());
            add(ui);
        });
}

/// Level 2 surface: the one thing that matters on a screen. Raised fill,
/// bigger radius, soft drop shadow and a light top edge.
pub(crate) fn hero(ui: &mut egui::Ui, add: impl FnOnce(&mut egui::Ui)) {
    let resp = Frame::none()
        .fill(hex(RAISED))
        .rounding(Rounding::same(12.0))
        .shadow(egui::epaint::Shadow { offset: Vec2::new(0.0, 6.0), blur: 20.0, spread: 0.0, color: Color32::from_black_alpha(90) })
        .inner_margin(Margin::same(18.0))
        .show(ui, |ui| {
            ui.set_min_width(ui.available_width());
            add(ui);
        });
    let r = resp.response.rect;
    ui.painter().hline((r.left() + 12.0)..=(r.right() - 12.0), r.top() + 0.5, Stroke::new(1.0_f32, hex(HIGHLIGHT)));
}

/// Sentence-case section heading (no tracked ALL-CAPS eyebrows).
pub(crate) fn section(ui: &mut egui::Ui, title: &str) {
    ui.label(RichText::new(title).size(15.0).strong().color(hex(TEXT)));
    ui.add_space(2.0);
}

/// Monospace for numbers/timers/keys so digits don't jitter.
pub(crate) fn mono(text: impl Into<String>) -> RichText {
    RichText::new(text).monospace().size(13.0)
}

/// Where the bot is on the route, from the player's step text.
/// Returns an index into the strip: 0 = Home, 1..=n tables, n+1 Safe, n+2 Home.
fn strip_index(step: &str, tables: usize) -> Option<usize> {
    let s = step.to_lowercase();
    if let Some(rest) = s.strip_prefix("walking to table ").or_else(|| s.strip_prefix("harvesting table ")) {
        return rest.trim().parse::<usize>().ok().map(|i| i.min(tables));
    }
    if s.contains("deposit") {
        return Some(tables + 1);
    }
    if s.contains("back home") || s.contains("regrow") {
        return Some(tables + 2);
    }
    if s.contains("home") {
        return Some(0);
    }
    None
}

/// The live route strip: Home → T1…Tn → Safe → Home, faceted hex nodes.
/// Visited nodes are leaf green, the current one amber, the rest muted.
fn route_strip(ui: &mut egui::Ui, tables: usize, current: Option<usize>) {
    let mut labels = vec!["Home".to_string()];
    labels.extend((1..=tables).map(|i| format!("T{i}")));
    labels.push("Safe".to_string());
    labels.push("Home".to_string());
    let n = labels.len();
    let (rect, _) = ui.allocate_exact_size(Vec2::new(ui.available_width(), 54.0), Sense::hover());
    let p = ui.painter();
    let step = (rect.width() - 40.0) / (n - 1).max(1) as f32;
    let y = rect.top() + 18.0;
    let x = |i: usize| rect.left() + 20.0 + step * i as f32;
    for i in 0..n - 1 {
        let done = current.is_some_and(|c| i < c);
        p.line_segment([Pos2::new(x(i), y), Pos2::new(x(i + 1), y)], Stroke::new(2.0_f32, hex(if done { EMERALD } else { EDGE })));
    }
    for (i, label) in labels.iter().enumerate() {
        let colour = match current {
            Some(c) if i < c => EMERALD,
            Some(c) if i == c => AMBER,
            _ => EDGE,
        };
        let r = if Some(i) == current { 10.0 } else { 8.0 };
        let pts: Vec<Pos2> = (0..6)
            .map(|k| {
                let a = (60.0 * k as f32 - 90.0).to_radians();
                Pos2::new(x(i) + r * a.cos(), y + r * a.sin())
            })
            .collect();
        p.add(Shape::convex_polygon(pts, hex(colour), Stroke::NONE));
        p.text(
            Pos2::new(x(i), y + 22.0),
            egui::Align2::CENTER_CENTER,
            label,
            egui::FontId::proportional(12.0),
            hex(if Some(i) == current { TEXT } else { MUTED }),
        );
    }
}

/// Countdown ring for the regrow wait, drawn as a 36-facet polyline arc.
fn regrow_ring(ui: &mut egui::Ui, elapsed_s: f32, total_s: f32) {
    let (rect, _) = ui.allocate_exact_size(Vec2::splat(64.0), Sense::hover());
    let p = ui.painter();
    let c = rect.center();
    let r = 26.0;
    let facet = |frac: f32| -> Vec<Pos2> {
        let steps = (36.0 * frac).ceil().max(1.0) as usize;
        (0..=steps)
            .map(|k| {
                let a = (-90.0 + 360.0 * frac * k as f32 / steps as f32).to_radians();
                Pos2::new(c.x + r * a.cos(), c.y + r * a.sin())
            })
            .collect()
    };
    p.add(Shape::line(facet(1.0), Stroke::new(5.0_f32, hex(EDGE))));
    let frac = if total_s > 0.0 { (elapsed_s / total_s).clamp(0.0, 1.0) } else { 1.0 };
    if frac > 0.0 {
        p.add(Shape::line(facet(frac), Stroke::new(5.0_f32, hex(AMBER))));
    }
    let left = (total_s - elapsed_s).max(0.0) as u64;
    p.text(c, egui::Align2::CENTER_CENTER, format!("{}:{:02}", left / 60, left % 60), egui::FontId::monospace(12.0), hex(TEXT));
}

pub(crate) fn dot(ui: &mut egui::Ui, colour: u32) {
    let (rect, _) = ui.allocate_exact_size(Vec2::splat(12.0), Sense::hover());
    ui.painter().circle_filled(rect.center(), 5.0, hex(colour));
}

pub(crate) fn primary_button(text: impl Into<String>, fill: u32) -> egui::Button<'static> {
    egui::Button::new(RichText::new(text.into()).strong().color(hex(BG))).fill(hex(fill))
}

fn draw_run(app: &App, ui: &mut egui::Ui, actions: &mut Vec<Action>) {
    let run = app.run.lock().map(|r| r.clone()).unwrap_or_default();
    let h = app.settings.hotkeys;

    let tables = app
        .loaded
        .as_ref()
        .map(|l| l.config.route.segments.iter().filter(|s| matches!(s.to, PointKind::Table(_))).count())
        .unwrap_or(0);

    let (headline, colour) = if run.running && run.paused.is_some() {
        ("Paused".to_string(), AMBER)
    } else if run.running {
        (if run.step.is_empty() { "Starting…".to_string() } else { run.step.clone() }, EMERALD)
    } else if run.error.is_some() {
        ("Stopped: something went wrong".to_string(), RED)
    } else if let Some(l) = &app.loaded {
        (format!("{}: ready to harvest {tables} table{}", l.name, if tables == 1 { "" } else { "s" }), TEXT)
    } else {
        ("No route loaded".to_string(), MUTED)
    };

    if let (false, Some(err)) = (run.running, run.error.as_ref()) {
        card(ui, |ui| {
            ui.label(RichText::new(err.as_str()).color(hex(RED)));
            if let Some(folder) = &run.debug_folder {
                ui.label(muted(format!("Debug capture saved to {}", folder.display())));
            }
            if ui.button("Open debug folder").clicked() {
                actions.push(Action::OpenDebugFolder);
            }
        });
        ui.add_space(10.0);
    }

    hero(ui, |ui| {
        ui.horizontal(|ui| {
            ui.vertical(|ui| {
                ui.label(RichText::new(headline).size(24.0).strong().color(hex(colour)));
                let detail = if run.running && run.paused.is_some() {
                    run.paused.clone().unwrap_or_default()
                } else if run.running {
                    run.state.clone()
                } else if let Some(e) = &run.error {
                    e.clone()
                } else if app.loaded.is_some() {
                    format!("Stand on your Home spot in game, then press {}.", keys::name(h.start))
                } else {
                    format!(
                        "Load a saved route, or go in game, stand on your Home spot and press {} to record one.",
                        keys::name(h.record)
                    )
                };
                ui.add(egui::Label::new(muted(detail)).wrap());
            });
            let waiting = run.running && run.step.to_lowercase().contains("regrow");
            if waiting {
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    let elapsed = run.step_started.map(|t| t.elapsed().as_secs_f32()).unwrap_or(0.0);
                    regrow_ring(ui, elapsed, app.settings.regrow_wait_secs as f32);
                });
            }
        });
        if app.loaded.is_some() {
            ui.add_space(10.0);
            let current = if run.running { strip_index(&run.step, tables) } else { None };
            route_strip(ui, tables, current);
        }
    });
    ui.add_space(10.0);

    card(ui, |ui| {
        ui.horizontal(|ui| {
            let stat = |ui: &mut egui::Ui, label: &str, value: String| {
                ui.vertical(|ui| {
                    ui.label(muted(label).size(12.0));
                    ui.label(mono(value).size(18.0).color(hex(TEXT)));
                });
                ui.add_space(28.0);
            };
            stat(ui, "Cycle", if run.cycle > 0 { run.cycle.to_string() } else { "0".into() });
            stat(ui, "Plants deposited", run.deposited.to_string());
            stat(ui, "Wait per table", format!("{:.1} s", app.settings.table_wait_ms as f64 / 1000.0));
            stat(ui, "Regrow wait", format!("{} min", app.settings.regrow_wait_secs / 60));
        });
        if let Some(note) = &run.note {
            ui.label(muted(format!("Last note: {note}")));
        }
    });
    ui.add_space(8.0);
    bags_card(app, ui);
    ui.add_space(8.0);

    game_line(app, ui);
    ui.add_space(4.0);
    ui.horizontal(|ui| {
        let can_start = !run.running && app.loaded.is_some();
        if ui.add_enabled(can_start, primary_button(format!("Start [{}]", keys::name(h.start)), EMERALD)).clicked() {
            actions.push(Action::StartRun);
        }
        if run.running && run.paused.is_some() {
            if ui.add(primary_button("Resume", EMERALD)).clicked() {
                actions.push(Action::ResumeRun);
            }
        } else if ui.add_enabled(run.running, egui::Button::new(format!("Pause [{}]", keys::name(h.pause)))).clicked() {
            actions.push(Action::PauseRun);
        }
        if ui.add_enabled(run.running, primary_button(format!("Stop [{}]", keys::name(h.stop)), RED)).clicked() {
            actions.push(Action::StopRun);
        }
        if ui.button("Load config").clicked() {
            actions.push(Action::ToggleConfigs);
        }
    });
    ui.add_space(8.0);

    card(ui, |ui| {
        section(ui, "Route");
        match &app.loaded {
            None => {
                ui.label(muted("No route yet. Saved routes appear under Load config."));
            }
            Some(loaded) => {
                let segs = &loaded.config.route.segments;
                if segs.is_empty() {
                    ui.label(muted("This config has no route. Record one in Setup."));
                }
                let tables = segs.iter().filter(|s| matches!(s.to, PointKind::Table(_))).count();
                let inputs: usize = segs.iter().map(|s| s.events.len()).sum();
                ui.label(format!(
                    "{tables} table{} recorded, {inputs} moves and key presses in total.",
                    if tables == 1 { "" } else { "s" }
                ));
                ui.label(muted(format!(
                    "At each deposit, every plant bag in your bag is clicked into the safe with {}.",
                    app.settings.click_button.label()
                )));
            }
        }
    });
}

/// Game window status, refreshed every 2 s by the background poll in main.rs.
/// One number on a stats row: a muted label over a mono value.
fn stat_block(ui: &mut egui::Ui, label: &str, value: String) {
    ui.vertical(|ui| {
        ui.label(muted(label).size(12.0));
        ui.label(mono(value).size(18.0).color(hex(TEXT)));
    });
    ui.add_space(28.0);
}

/// The bags clicked this session by rarity, the money they earned and the money
/// per hour of run time, with the lifetime totals underneath.
fn bags_card(app: &App, ui: &mut egui::Ui) {
    let order: Vec<String> = match &app.account.kit {
        Some(kit) => kit.rarities.iter().map(|r| r.name.clone()).collect(),
        None => Vec::new(),
    };
    let session = app.bags_session.lock().unwrap_or_else(|p| p.into_inner()).clone();
    let life = app.bags_lifetime.lock().unwrap_or_else(|p| p.into_inner()).clone();
    let secs = app.session_secs();
    card(ui, |ui| {
        section(ui, "This session");
        ui.horizontal(|ui| {
            for (name, count) in session.rows(&order) {
                stat_block(ui, &name, count.to_string());
            }
            stat_block(ui, "Money earned", stats::money(session.money));
            stat_block(ui, "Money per hour", stats::money(stats::per_hour(session.money, secs)));
        });
        ui.label(muted(format!(
            "Lifetime: {} bags, {} earned",
            life.total_bags(),
            stats::money(life.money)
        )));
    });
}

fn game_line(app: &App, ui: &mut egui::Ui) {
    let status = app.game.lock().map(|g| *g).unwrap_or(GameStatus::Checking);
    let (text, colour) = match status {
        GameStatus::Found(w, h) => (format!("Game window: found ({w} x {h})"), EMERALD),
        GameStatus::NotFound => ("Game window: not found".to_string(), AMBER),
        GameStatus::Unsupported => ("Game window: needs Windows".to_string(), MUTED),
        GameStatus::Checking => ("Game window: checking…".to_string(), MUTED),
    };
    ui.horizontal(|ui| {
        dot(ui, colour);
        ui.label(RichText::new(text).color(hex(colour)));
    });
}

fn draw_configs(app: &App, ctx: &egui::Context, actions: &mut Vec<Action>) {
    egui::Window::new("Saved configs")
        .collapsible(false)
        .resizable(false)
        .anchor(egui::Align2::CENTER_CENTER, Vec2::ZERO)
        .show(ctx, |ui| {
            if app.configs.is_empty() {
                ui.label(muted("No saved routes yet. Record one in Setup, then save it here by name."));
            }
            let pinned = app.settings.pinned_config.clone();
            for name in &app.configs {
                if app.confirm_delete.as_deref() == Some(name.as_str()) {
                    ui.horizontal(|ui| {
                        ui.label(RichText::new(format!("Delete \"{name}\" here and online?")).color(hex(AMBER)));
                        if ui.button("Yes, delete").clicked() {
                            actions.push(Action::DeleteConfig(name.clone()));
                        }
                        if ui.button("Keep it").clicked() {
                            actions.push(Action::CancelDelete);
                        }
                    });
                    continue;
                }
                ui.horizontal(|ui| {
                    let is_loaded = app.loaded.as_ref().is_some_and(|l| &l.name == name);
                    let label = if is_loaded { RichText::new(name.as_str()).strong() } else { RichText::new(name.as_str()) };
                    ui.label(label);
                    if pinned.as_deref() == Some(name.as_str()) {
                        ui.label(RichText::new("pinned").size(12.0).color(hex(AMBER)));
                    }
                    if ui.button("Load").clicked() {
                        actions.push(Action::LoadConfig(name.clone()));
                        actions.push(Action::CloseConfigs);
                    }
                    if pinned.as_deref() == Some(name.as_str()) {
                        if ui.button("Unpin").clicked() {
                            actions.push(Action::PinConfig(None));
                        }
                    } else if ui.button("Pin").clicked() {
                        actions.push(Action::PinConfig(Some(name.clone())));
                    }
                    if ui.button("Delete").clicked() {
                        actions.push(Action::AskDelete(name.clone()));
                    }
                });
            }
            ui.add_space(6.0);
            ui.horizontal(|ui| {
                if ui.button("Open configs folder").clicked() {
                    actions.push(Action::OpenConfigs);
                }
                if ui.button("Close").clicked() {
                    actions.push(Action::CloseConfigs);
                }
            });
        });
}

fn stage_text(stage: Stage, tables: u8, mark: &str, record: &str) -> String {
    match stage {
        Stage::Idle => format!("Not recording. Press [{record}] to start a new route."),
        Stage::AwaitHome => format!("Stand at Home and press [{mark}]. Esc cancels."),
        Stage::Tables(_) => format!(
            "Recording… Tables marked: {tables} / 6\nPress [{mark}] at each table. Press Enter after the last one. Esc cancels."
        ),
        Stage::AwaitDeposit => format!("Tables done. Walk to Deposit and press [{mark}]. Esc cancels."),
        Stage::AwaitHomeReturn => format!("Walk back Home and press [{mark}] to finish. Esc cancels."),
        Stage::Done => "Route recorded. Save the config to keep it.".to_string(),
    }
}

fn draw_setup(app: &mut App, ui: &mut egui::Ui, actions: &mut Vec<Action>) {
    let h = app.settings.hotkeys;
    let (stage, tables, route_info) = {
        let st = app.hub.lock();
        let rec = &st.recorder;
        let info = rec.finished().map(|r| {
            let events: usize = r.segments.iter().map(|s| s.events.len()).sum();
            let tables = r.segments.iter().filter(|s| matches!(s.to, PointKind::Table(_))).count();
            (tables, events)
        });
        (rec.stage(), rec.tables_marked(), info)
    };
    let recording = !matches!(stage, Stage::Idle | Stage::Done);
    if recording {
        app.setup_saved = false;
    }
    let finished = route_info.is_some();

    // Checklist: done = emerald, the first unfinished step = amber, rest grey.
    let done = [finished || app.setup_saved, app.setup_saved, app.ran_once];
    let labels = ["Record the route".to_string(), "Save as a config".to_string(), "Run it from the Run tab".to_string()];
    let current = done.iter().position(|d| !d);
    card(ui, |ui| {
        ui.label(muted("At the safe, the bot finds your bag and moves every harvested plant bag into the safe by itself."));
        ui.add_space(6.0);
        for (i, label) in labels.iter().enumerate() {
            ui.horizontal(|ui| {
                let colour = if done[i] {
                    EMERALD
                } else if Some(i) == current {
                    AMBER
                } else {
                    MUTED
                };
                dot(ui, colour);
                ui.label(RichText::new(format!("{}. {label}", i + 1)).color(if done[i] || Some(i) == current { hex(TEXT) } else { hex(MUTED) }));
            });
        }
    });
    ui.add_space(8.0);

    card(ui, |ui| {
        let text = stage_text(stage, tables, &keys::name(h.mark), &keys::name(h.record));
        ui.label(RichText::new(text).color(hex(TEXT)));
        if matches!(stage, Stage::Tables(n) if n >= 1) && ui.button("Tables done").clicked() {
            actions.push(Action::TablesDone);
        }
        if recording && ui.button("Discard recording").clicked() {
            actions.push(Action::DiscardRecording);
        }
    });

    if let Some((tables, events)) = route_info {
        ui.add_space(8.0);
        card(ui, |ui| {
            ui.label(muted(format!("Route recorded: Home, {tables} table(s), the safe, back Home ({events} inputs).")));
        });
        ui.add_space(8.0);
        card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.add(egui::TextEdit::singleline(&mut app.save_name).hint_text("Config name").desired_width(220.0));
                if ui.add(primary_button("Save as config", EMERALD)).clicked() {
                    actions.push(Action::SaveConfig);
                }
                if ui.button("Discard").clicked() {
                    actions.push(Action::DiscardRecording);
                }
            });
            if let Some(msg) = &app.config_message {
                ui.label(RichText::new(msg.as_str()).color(hex(AMBER)));
            }
        });
    } else if let Some(msg) = &app.config_message {
        ui.add_space(8.0);
        ui.label(RichText::new(msg.as_str()).color(hex(AMBER)));
    }

    ui.add_space(8.0);
    draw_test_tools(app, ui, actions);
}

/// The Test tools: a safe detection check, a point check and a walk to a point.
/// They only read the game, except the walk, which is a run with walk-only set.
fn draw_test_tools(app: &mut App, ui: &mut egui::Ui, actions: &mut Vec<Action>) {
    let found = matches!(app.game.lock().map(|g| *g).unwrap_or(GameStatus::Checking), GameStatus::Found(..));
    let running = app.run.lock().map(|r| r.running).unwrap_or(false);
    let loaded = app.loaded.is_some();
    let ready = loaded && found && !running;
    let busy = app.test.busy;
    let points = app.loaded.as_ref().map(|l| player::route_points(&l.config.route)).unwrap_or_default();
    if app.test.point >= points.len() {
        app.test.point = 0;
    }

    card(ui, |ui| {
        section(ui, "Test tools");
        ui.label(muted("These look at the game as it is now. The checks don't move your character."));
        ui.add_space(6.0);
        if !loaded {
            ui.label(muted("Load a config to use these tests."));
        } else if running {
            ui.label(muted("Stop the run to use these tests."));
        } else if !found {
            ui.label(RichText::new(player::GAME_NOT_OPEN).color(hex(AMBER)));
        }
        ui.horizontal(|ui| {
            if ui.add_enabled(ready && !busy, egui::Button::new("Test safe detection now")).clicked() {
                actions.push(Action::TestDetection);
            }
            if ui.add_enabled(ready && !busy, egui::Button::new("Test point check")).clicked() {
                actions.push(Action::TestPointCheck);
            }
            if ui.add_enabled(ready && !busy, egui::Button::new("Walk to point")).clicked() {
                actions.push(Action::WalkToPoint);
            }
            ui.label(muted("Point"));
            let current = points.get(app.test.point).map(|p| p.0.clone()).unwrap_or_else(|| "Home".to_string());
            egui::ComboBox::from_id_salt("test_point").selected_text(current).show_ui(ui, |ui| {
                for (i, (name, _)) in points.iter().enumerate() {
                    ui.selectable_value(&mut app.test.point, i, name.as_str());
                }
            });
        });
        ui.add_space(4.0);
        ui.label(muted("Safe detection reads the bag panel once and shows what it sees. Nothing is clicked."));
        ui.label(muted("Point check compares the view now with the saved one and says which way a step would go."));
        ui.label(muted("Walk to point walks from Home to the point, lines the view up, then stops. Nothing is harvested. F8 stops it."));
        if busy {
            ui.add_space(4.0);
            ui.label(muted("Checking the game…"));
        }
        if let Some(e) = &app.test.detection_error {
            ui.label(RichText::new(e.as_str()).color(hex(AMBER)));
        }
        if let Some(e) = &app.test.check_error {
            ui.label(RichText::new(e.as_str()).color(hex(AMBER)));
        }
        if let Some(c) = &app.test.check {
            ui.add_space(4.0);
            point_check_lines(ui, c);
        }
    });
}

/// The result of one point check, in plain words.
fn point_check_lines(ui: &mut egui::Ui, c: &PointCheck) {
    ui.label(RichText::new(format!("Point check at {}", c.label)).strong());
    if let Some(note) = &c.size_note {
        ui.label(RichText::new(note.as_str()).color(hex(AMBER)));
        return;
    }
    match c.heading {
        Some((shift, score)) => {
            ui.label(mono(format!("Heading shift {shift:+.1} px (score {score:.2})")));
        }
        None => {
            ui.label(muted("Heading: the compass could not be read."));
        }
    }
    match c.view {
        Some(v) => {
            ui.label(mono(format!(
                "View dx {:+.1} px, dy {:+.1} px, scale {:.3}, score {:.3} (lost below {LOST_SCORE})",
                v.dx, v.dy, v.scale, v.score
            )));
        }
        None => {
            ui.label(muted("View: too flat to compare."));
        }
    }
    let colour = if c.lost() { AMBER } else { EMERALD };
    ui.label(RichText::new(format!("Would step: {}", c.step.label())).color(hex(colour)));
    if c.lost() {
        ui.label(muted("This view is lost: a real run would stop at this point."));
    }
}

/// The safe detection window: the frame as it was, with the title box in amber,
/// the bag cells in leaf green (plants) or muted (the best score for the rest),
/// and the one-line result.
fn draw_detection_window(app: &mut App, ctx: &egui::Context) {
    if !app.detection_open {
        return;
    }
    let mut open = true;
    egui::Window::new("Safe detection").open(&mut open).resizable(false).show(ctx, |ui| {
        if app.test.busy {
            ui.label(muted("Looking at the game window…"));
            return;
        }
        if let Some(e) = &app.test.detection_error {
            ui.label(RichText::new(e.as_str()).color(hex(AMBER)));
            return;
        }
        let Some(d) = &app.test.detection else {
            ui.label(muted("Press Test safe detection now to look."));
            return;
        };
        detection_picture(ui, d);
        ui.add_space(4.0);
        ui.label(RichText::new(d.inspection.summary()).color(hex(TEXT)));
        if d.inspection.title.is_none() {
            ui.label(muted("Open the safe with your bag on screen, then test again."));
        }
    });
    app.detection_open = open;
}

fn detection_picture(ui: &mut egui::Ui, d: &beta::Detection) {
    let Some(tex) = &d.texture else {
        return;
    };
    let k = d.scale;
    let size = Vec2::new(d.thumb.width() as f32, d.thumb.height() as f32);
    let (rect, _) = ui.allocate_exact_size(size, Sense::hover());
    let painter = ui.painter_at(rect);
    painter.image(
        tex.id(),
        rect,
        Rect::from_min_max(Pos2::new(0.0, 0.0), Pos2::new(1.0, 1.0)),
        Color32::WHITE,
    );
    // Frame pixels to picture pixels.
    let at = |x: f32, y: f32| rect.min + Vec2::new(x * k, y * k);
    if let Some(t) = &d.inspection.title {
        let (tw, th) = d.title_size;
        let r = Rect::from_min_size(at(t.x, t.y), Vec2::new(tw as f32 * t.scale * k, th as f32 * t.scale * k));
        painter.rect_stroke(r, 0.0, Stroke::new(2.0_f32, hex(AMBER)));
    }
    if let Some(grid) = &d.inspection.grid {
        let side = grid.pitch * k * 0.8;
        for cell in &d.inspection.cells {
            let c = at(cell.centre.0 as f32, cell.centre.1 as f32);
            let colour = if cell.plant { EMERALD } else { MUTED };
            painter.rect_stroke(Rect::from_center_size(c, Vec2::splat(side)), 0.0, Stroke::new(1.5_f32, hex(colour)));
            // A plant bag shows the first letter of its rarity above its score
            // (the cells are small at this scale, so the full name would overlap).
            let initial = cell.rarity.and_then(|i| d.rarity_names.get(i)).and_then(|n| n.chars().next());
            let score_at = match initial {
                Some(letter) => {
                    painter.text(
                        c + Vec2::new(0.0, -7.0),
                        egui::Align2::CENTER_CENTER,
                        letter,
                        egui::FontId::monospace(10.0),
                        hex(colour),
                    );
                    c + Vec2::new(0.0, 7.0)
                }
                None => c,
            };
            painter.text(
                score_at,
                egui::Align2::CENTER_CENTER,
                format!("{:.2}", cell.score),
                egui::FontId::monospace(10.0),
                hex(colour),
            );
        }
    }
}

fn hotkey_button_text(app: &App, kind: HotkeyKind) -> String {
    if app.rebind_ui == Some(kind) {
        "Press a key… (Esc cancels)".to_string()
    } else {
        keys::name(kind.get(&app.settings.hotkeys)).to_string()
    }
}

fn draw_settings(app: &mut App, ui: &mut egui::Ui, actions: &mut Vec<Action>) {
    egui::ScrollArea::vertical().auto_shrink([false, false]).show(ui, |ui| {
        crate::ui_account::account_card(app, ui, actions);
        ui.add_space(8.0);

        card(ui, |ui| {
            section(ui, "Hotkeys");
            ui.label(muted("Click a key to change it, then press the new key."));
            egui::Grid::new("hotkeys").num_columns(2).spacing([20.0, 6.0]).show(ui, |ui| {
                for kind in HotkeyKind::ALL {
                    ui.label(kind.label());
                    if ui.button(mono(hotkey_button_text(app, kind))).clicked() {
                        actions.push(Action::BeginRebind(kind));
                    }
                    ui.end_row();
                }
            });
            if let Some(err) = &app.rebind_error {
                ui.label(RichText::new(err.as_str()).color(hex(RED)));
            }
        });
        ui.add_space(8.0);

        card(ui, |ui| {
            section(ui, "Harvest timing");
            egui::Grid::new("run_settings").num_columns(2).spacing([20.0, 8.0]).show(ui, |ui| {
                ui.label("Wait per table");
                let mut secs = app.settings.table_wait_ms as f64 / 1000.0;
                if ui.add(egui::DragValue::new(&mut secs).speed(0.1).range(0.5..=60.0).suffix(" s")).changed() {
                    app.settings.table_wait_ms = (secs * 1000.0).round() as u64;
                }
                ui.end_row();

                ui.label("Regrow wait");
                let mut mins = app.settings.regrow_wait_secs as f64 / 60.0;
                if ui.add(egui::DragValue::new(&mut mins).speed(0.5).range(0.0..=240.0).suffix(" min")).changed() {
                    app.settings.regrow_wait_secs = (mins * 60.0).round() as u64;
                }
                ui.end_row();

                ui.label("Click button");
                egui::ComboBox::from_id_salt("click_button")
                    .selected_text(app.settings.click_button.label())
                    .show_ui(ui, |ui| {
                        for b in ClickButton::ALL {
                            ui.selectable_value(&mut app.settings.click_button, b, b.label());
                        }
                    });
                ui.end_row();
            });
            ui.add_space(4.0);
            if let Some(name) = &app.settings.pinned_config {
                ui.label(muted(format!("Loads automatically at start: {name}")));
            }
        });
        ui.add_space(8.0);

        card(ui, |ui| {
            section(ui, "Anti-AFK");
            ui.checkbox(&mut app.settings.anti_afk, "Move a little during the regrow wait");
            ui.add_enabled_ui(app.settings.anti_afk, |ui| {
                ui.horizontal(|ui| {
                    ui.label("Every");
                    let mut mins = app.settings.anti_afk_every_mins as f64;
                    let bounds = crate::config::ANTI_AFK_MINS;
                    let range = *bounds.start() as f64..=*bounds.end() as f64;
                    if ui.add(egui::DragValue::new(&mut mins).speed(0.2).range(range).suffix(" min")).changed() {
                        app.settings.anti_afk_every_mins = mins.round() as u64;
                    }
                });
            });
            ui.label(muted(
                "Every few minutes the character takes two to five short steps in random directions (W, A, S or D), turns a little, then walks the same steps back and lines the view up with Home. It ends where it started. This runs only during the regrow wait, and Stop ends it straight away. Off by default.",
            ));
        });
        ui.add_space(8.0);

        card(ui, |ui| {
            section(ui, "Visual checks");
            ui.checkbox(&mut app.settings.visual_correction, "Check the view at each point before acting");
            ui.label(muted(
                "At each table, the safe and Home, the app compares what the game shows with what it saw while you recorded, and turns or steps to match. If the view is nothing like the saved one, the run stops and says where. Turn it off to replay without checks.",
            ));
            ui.add_space(6.0);
            ui.checkbox(&mut app.settings.show_point_markers, "Show point dots over the game");
            ui.label(muted(
                "Windows only. A dot with the point's name flashes when you mark a point. During a run, dots show how far the view is from the saved one. Dots do not take clicks. Keep the game windowed or borderless.",
            ));
        });
        ui.add_space(8.0);

        card(ui, |ui| {
            section(ui, "Safe");
            ui.horizontal(|ui| {
                ui.label("Close the safe with");
                egui::ComboBox::from_id_salt("close_key")
                    .selected_text(keys::name(app.settings.close_key))
                    .show_ui(ui, |ui| {
                        for code in [keys::VK_ESCAPE, keys::VK_TAB, keys::VK_SPACE, keys::VK_BACK] {
                            ui.selectable_value(&mut app.settings.close_key, code, keys::name(code));
                        }
                    });
            });
            ui.label(muted("After each deposit the bot presses this key to close the safe."));
        });
        ui.add_space(8.0);

        card(ui, |ui| {
            section(ui, "Limits");
            egui::Grid::new("limits").num_columns(2).spacing([20.0, 8.0]).show(ui, |ui| {
                ui.label("Stop after");
                let mut hours = app.settings.stop_after_hours;
                if ui.add(egui::DragValue::new(&mut hours).range(STOP_HOURS).suffix(" hours")).changed() {
                    app.settings.stop_after_hours = hours;
                }
                ui.end_row();
                ui.label("or after");
                let mut cycles = app.settings.stop_after_cycles;
                if ui.add(egui::DragValue::new(&mut cycles).range(STOP_CYCLES).suffix(" cycles")).changed() {
                    app.settings.stop_after_cycles = cycles;
                }
                ui.end_row();
            });
            ui.label(muted("0 means no limit. The run finishes the current cycle at Home, then stops."));
        });
        ui.add_space(8.0);

        card(ui, |ui| {
            section(ui, "Startup and files");
            let mut on = app.settings.start_with_os;
            if ui.checkbox(&mut on, "Start with the computer").changed() {
                actions.push(Action::SetAutostart(on));
            }
            if let Some(err) = &app.autostart_error {
                ui.label(RichText::new(err.as_str()).color(hex(RED)));
            }
            ui.horizontal(|ui| {
                if ui.button("Open log folder").clicked() {
                    actions.push(Action::OpenLogs);
                }
                if ui.button("Open configs folder").clicked() {
                    actions.push(Action::OpenConfigs);
                }
                if ui.button("Open debug folder").clicked() {
                    actions.push(Action::OpenDebugFolder);
                }
            });
        });
        ui.add_space(8.0);

        card(ui, |ui| {
            section(ui, "Updates");
            ui.label(mono(format!("v{}", env!("CARGO_PKG_VERSION"))));
            ui.label(muted(format!("Updates come from the {} branch.", crate::updater::current_branch())));
            ui.label(muted(app.update.status.clone()));
            ui.horizontal(|ui| {
                let busy = app.update.checking || app.update.installing_version.is_some();
                if ui.add_enabled(!busy, egui::Button::new("Check now")).clicked() {
                    actions.push(Action::CheckUpdates);
                }
                if app.update.available.is_some() && ui.button("Install update").clicked() {
                    actions.push(Action::InstallUpdate);
                }
            });
        });
    });
}

fn draw_log(app: &App, ui: &mut egui::Ui, actions: &mut Vec<Action>) {
    ui.horizontal(|ui| {
        if ui.button("Open log folder").clicked() {
            actions.push(Action::OpenLogs);
        }
        ui.label(muted("Last 500 lines"));
    });
    ui.add(egui::Label::new(muted(format!("File: {}", app.log_path.display()))).wrap());
    ui.add_space(6.0);
    let lines: Vec<String> = app.logs.lock().map(|l| l.iter().cloned().collect()).unwrap_or_default();
    egui::ScrollArea::vertical()
        .auto_shrink([false, false])
        .stick_to_bottom(true)
        .show(ui, |ui| {
            for line in lines {
                ui.add(egui::Label::new(RichText::new(line).monospace().size(12.0).color(hex(MUTED))).wrap());
            }
        });
}

/// Colours for the custom title bar (see titlebar.rs).
pub(crate) fn title_style() -> crate::titlebar::Style {
    crate::titlebar::Style {
        bg: hex(PANEL),
        edge: hex(EDGE),
        text: hex(TEXT),
        muted: hex(MUTED),
        hover: hex(BUTTON_HOVER),
        close_hover: hex(0xC42B1C),
    }
}
