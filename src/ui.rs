//! Drawing. Widgets return `Action`s instead of changing the app directly, so
//! `App::apply_action` (main.rs) does every change in one place.
use eframe::egui::{self, Color32, Frame, Margin, Painter, Pos2, Rect, RichText, Rounding, Sense, Shape, Stroke, Vec2};
use std::sync::atomic::Ordering;

use crate::config::{ClickButton, HotkeyKind};
use crate::keys;
use crate::recorder::Stage;
use crate::route::PointKind;
use crate::vision::Template;
use crate::{App, Tab, BOOT_STAGES};

// Grow-room palette: dark potting soil, leaf green for "ready",
// grow-lamp amber for "growing / waiting", clay red for problems.
const BG: u32 = 0x11130F; // soil
const PANEL: u32 = 0x191C16; // level 1 surface
const RAISED: u32 = 0x21251D; // level 2 (hero / modal)
const EDGE: u32 = 0x2C3227;
const HIGHLIGHT: u32 = 0x3A4233; // 1px top edge light on raised surfaces
const TEXT: u32 = 0xECEFE6;
const MUTED: u32 = 0x8F9886;
const EMERALD: u32 = 0x7BD389; // leaf green
const AMBER: u32 = 0xE8A93B; // grow lamp
const RED: u32 = 0xE5604D; // clay
const BUTTON: u32 = 0x252A20;
const BUTTON_HOVER: u32 = 0x2F3529;

fn hex(v: u32) -> Color32 {
    Color32::from_rgb((v >> 16) as u8, (v >> 8) as u8, v as u8)
}

fn muted(text: impl Into<String>) -> RichText {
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
    RemoveSlot(usize),
    BeginBagCalibration,
    CancelBagCalibration,
    RemoveTemplate(usize),
    SaveBagToLoaded,
    BeginRebind(HotkeyKind),
    SetAutostart(bool),
    OpenLogs,
    OpenConfigs,
    CheckUpdates,
    InstallUpdate,
    SetTab(Tab),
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
pub fn draw_boot(ctx: &egui::Context, stage: usize, version: &str) {
    egui::CentralPanel::default().frame(Frame::none().fill(hex(BG))).show(ctx, |ui| {
        let rect = ui.max_rect();
        let p = ui.painter();
        let cx = rect.center().x;
        hexagon(p, Pos2::new(cx, rect.top() + 60.0), 36.0, hex(EMERALD));
        p.text(
            Pos2::new(cx, rect.top() + 118.0),
            egui::Align2::CENTER_CENTER,
            "ReMouse Harvest",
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
            BOOT_STAGES[stage.min(BOOT_STAGES.len() - 1)],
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
                let (logo, _) = ui.allocate_exact_size(Vec2::splat(22.0), Sense::hover());
                hexagon(ui.painter(), logo.center(), 10.0, hex(EMERALD));
                ui.label(RichText::new("ReMouse Harvest").strong().size(16.0));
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
}

fn banner(ui: &mut egui::Ui, colour: u32, text: &str) {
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
fn card(ui: &mut egui::Ui, add: impl FnOnce(&mut egui::Ui)) {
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
fn hero(ui: &mut egui::Ui, add: impl FnOnce(&mut egui::Ui)) {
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
fn section(ui: &mut egui::Ui, title: &str) {
    ui.label(RichText::new(title).size(15.0).strong().color(hex(TEXT)));
    ui.add_space(2.0);
}

/// Monospace for numbers/timers/keys so digits don't jitter.
fn mono(text: impl Into<String>) -> RichText {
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

fn dot(ui: &mut egui::Ui, colour: u32) {
    let (rect, _) = ui.allocate_exact_size(Vec2::splat(12.0), Sense::hover());
    ui.painter().circle_filled(rect.center(), 5.0, hex(colour));
}

fn primary_button(text: impl Into<String>, fill: u32) -> egui::Button<'static> {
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

    let (headline, colour) = if run.running {
        (if run.step.is_empty() { "Starting…".to_string() } else { run.step.clone() }, EMERALD)
    } else if run.error.is_some() {
        ("Stopped: something went wrong".to_string(), RED)
    } else if let Some(l) = &app.loaded {
        (format!("{}: ready to harvest {tables} table{}", l.name, if tables == 1 { "" } else { "s" }), TEXT)
    } else {
        ("No route loaded".to_string(), MUTED)
    };

    hero(ui, |ui| {
        ui.horizontal(|ui| {
            ui.vertical(|ui| {
                ui.label(RichText::new(headline).size(24.0).strong().color(hex(colour)));
                let detail = if run.running {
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

    ui.horizontal(|ui| {
        let can_start = !run.running && app.loaded.is_some();
        if ui.add_enabled(can_start, primary_button(format!("Start [{}]", keys::name(h.start)), EMERALD)).clicked() {
            actions.push(Action::StartRun);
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
                if loaded.config.bag_grid.is_some() && !loaded.config.templates.is_empty() {
                    ui.label(muted(format!(
                        "Bag scan: every plant bag in the bag is clicked into the safe with {} at each deposit.",
                        app.settings.click_button.label()
                    )));
                } else {
                    ui.label(muted(format!(
                        "{} safe slot(s) get clicked with {} at each deposit.",
                        loaded.config.inventory_slots.len(),
                        app.settings.click_button.label()
                    )));
                }
            }
        }
    });
}

fn draw_configs(app: &App, ctx: &egui::Context, actions: &mut Vec<Action>) {
    egui::Window::new("Saved configs")
        .collapsible(false)
        .resizable(false)
        .anchor(egui::Align2::CENTER_CENTER, Vec2::ZERO)
        .show(ctx, |ui| {
            if app.configs.is_empty() {
                ui.label(muted("No saved routes yet. Record one in Setup, add your safe slots, then save it here by name."));
            }
            let pinned = app.settings.pinned_config.clone();
            for name in &app.configs {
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
        Stage::Done => "Route recorded. Add inventory slots, then save the config.".to_string(),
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
    let done = [
        finished || app.setup_saved,
        !app.setup_slots.is_empty() || (app.setup_bag_grid.is_some() && !app.setup_templates.is_empty()) || app.setup_saved,
        app.setup_saved,
        app.ran_once,
    ];
    let labels = [
        "Record the route".to_string(),
        "Add inventory slots or a bag scan".to_string(),
        "Save as a config".to_string(),
        "Run it from the Run tab".to_string(),
    ];
    let current = done.iter().position(|d| !d);
    card(ui, |ui| {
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
            ui.add_space(4.0);
            section(ui, "Inventory slots in the safe");
            ui.label(muted(format!("Hover an inventory slot and press [{}].", keys::name(h.slot))));
            let mut remove = None;
            for (i, slot) in app.setup_slots.iter().enumerate() {
                ui.horizontal(|ui| {
                    ui.label(format!("Slot {}", i + 1));
                    ui.label(muted(format!("at {}, {}", slot.x, slot.y)));
                    match slot.reference {
                        Some([r, g, b]) => {
                            let (rect, _) = ui.allocate_exact_size(Vec2::splat(14.0), Sense::hover());
                            ui.painter().rect_filled(rect, Rounding::same(3.0), Color32::from_rgb(r, g, b));
                        }
                        None => {
                            ui.label(muted("no colour"));
                        }
                    }
                    if ui.small_button("Remove").clicked() {
                        remove = Some(i);
                    }
                });
            }
            if let Some(i) = remove {
                actions.push(Action::RemoveSlot(i));
            }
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

    if route_info.is_some() || app.loaded.is_some() {
        ui.add_space(8.0);
        bag_scan_card(app, ui, actions, recording);
    }
}

/// Small preview of a taught template: the grayscale patch, downsampled.
fn template_preview(ui: &mut egui::Ui, t: &Template) {
    let (rect, _) = ui.allocate_exact_size(Vec2::splat(36.0), Sense::hover());
    let p = ui.painter();
    p.rect_filled(rect, Rounding::same(3.0), hex(BG));
    if !t.is_valid() {
        return;
    }
    const CELLS: u32 = 12;
    let step = rect.width() / CELLS as f32;
    for cy in 0..CELLS {
        for cx in 0..CELLS {
            let sx = cx * t.w / CELLS;
            let sy = cy * t.h / CELLS;
            let v = t.gray[(sy * t.w + sx) as usize];
            let min = Pos2::new(rect.left() + cx as f32 * step, rect.top() + cy as f32 * step);
            p.rect_filled(Rect::from_min_size(min, Vec2::splat(step)), Rounding::ZERO, Color32::from_gray(v));
        }
    }
}

/// Bag scan: calibrate the grid (F7 twice), teach plant bags (F9), and save
/// the scan into the loaded config.
fn bag_scan_card(app: &mut App, ui: &mut egui::Ui, actions: &mut Vec<Action>, recording: bool) {
    let h = app.settings.hotkeys;
    let calibrating = app.bag_cal.active;
    let waiting_top_left = app.bag_cal.top_left.is_none();
    let grid = app.setup_bag_grid;
    let template_count = app.setup_templates.len();
    let unsaved_name = app.loaded.as_ref().and_then(|l| {
        let differs = l.config.bag_grid != app.setup_bag_grid || l.config.templates != app.setup_templates;
        differs.then(|| l.name.clone())
    });
    let loaded_name = app.loaded.as_ref().map(|l| l.name.clone());

    card(ui, |ui| {
        section(ui, "Bag scan");
        ui.label(muted(
            "Plant bags in your bag are clicked into the safe at each deposit. Calibrate the grid once, then teach one harvested bag per rarity.",
        ));
        ui.add_space(6.0);

        if calibrating {
            let text = if waiting_top_left {
                format!("Hover the centre of the top-left bag cell and press [{}].", keys::name(h.slot))
            } else {
                format!("Hover the centre of the bottom-right bag cell and press [{}].", keys::name(h.slot))
            };
            ui.label(RichText::new(text).color(hex(AMBER)));
            if ui.button("Cancel").clicked() {
                actions.push(Action::CancelBagCalibration);
            }
        } else {
            ui.horizontal(|ui| {
                ui.label("Columns");
                ui.add(egui::DragValue::new(&mut app.bag_cal.cols).range(2..=12));
                ui.label("Rows");
                ui.add(egui::DragValue::new(&mut app.bag_cal.rows).range(2..=20));
                let label = if grid.is_some() { "Recalibrate grid" } else { "Calibrate grid" };
                if ui.add_enabled(!recording, egui::Button::new(label)).clicked() {
                    actions.push(Action::BeginBagCalibration);
                }
            });
            match grid {
                Some(g) => {
                    ui.label(mono(format!("{} x {} cells, {:.0} px apart", g.cols, g.rows, g.pitch_x)).size(12.0));
                }
                None => {
                    ui.label(muted("Not calibrated yet."));
                }
            }
        }

        ui.add_space(8.0);
        ui.label(muted(format!("Plant templates: {template_count} of {}", crate::vision::MAX_TEMPLATES)));
        let mut remove = None;
        for (i, t) in app.setup_templates.iter().enumerate() {
            ui.horizontal(|ui| {
                template_preview(ui, t);
                ui.label(format!("Template {}", i + 1));
                if ui.small_button("Remove").clicked() {
                    remove = Some(i);
                }
            });
        }
        if let Some(i) = remove {
            actions.push(Action::RemoveTemplate(i));
        }
        if grid.is_some() && !calibrating && template_count < crate::vision::MAX_TEMPLATES {
            ui.label(muted(format!(
                "Hover a harvested plant bag in your bag and press [{}] to teach it.",
                keys::name(h.teach)
            )));
        }

        if let (Some(name), false) = (loaded_name, recording) {
            ui.add_space(6.0);
            let unsaved = unsaved_name.is_some();
            if unsaved {
                ui.label(RichText::new(format!("Not saved to \"{name}\" yet. Runs use the saved config.")).color(hex(AMBER)));
            }
            let save = egui::Button::new(format!("Save bag scan to \"{name}\""));
            if ui.add_enabled(unsaved, save).clicked() {
                actions.push(Action::SaveBagToLoaded);
            }
        }
    });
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
            ui.checkbox(&mut app.settings.color_filter, "Check the slot colour before clicking");
            ui.add_enabled(
                app.settings.color_filter,
                egui::Slider::new(&mut app.settings.tolerance, 0..=255).text("Colour tolerance"),
            );
            if app.settings.color_filter && !cfg!(windows) {
                ui.label(muted("The colour check reads the screen on Windows only. Elsewhere every slot is clicked."));
            }
            if let Some(name) = &app.settings.pinned_config {
                ui.label(muted(format!("Loads automatically at start: {name}")));
            }
        });
        ui.add_space(8.0);

        card(ui, |ui| {
            section(ui, "While waiting for regrow");
            ui.checkbox(&mut app.settings.anti_afk, "Move a little during the wait (anti-AFK)");
            ui.add_enabled_ui(app.settings.anti_afk, |ui| {
                ui.horizontal(|ui| {
                    ui.label("Nudge every");
                    let mut secs = app.settings.anti_afk_every_secs as f64;
                    if ui.add(egui::DragValue::new(&mut secs).speed(1.0).range(30.0..=600.0).suffix(" s")).changed() {
                        app.settings.anti_afk_every_secs = secs.round() as u64;
                    }
                });
            });
            ui.label(muted(
                "Every so often the character taps A, then D, for 120 ms each. It steps one way and back, so it ends where it started. This runs only during the regrow wait of a run, and Stop ends it straight away. Off by default.",
            ));
        });
        ui.add_space(8.0);

        card(ui, |ui| {
            section(ui, "Bag scan");
            ui.add(egui::Slider::new(&mut app.settings.match_threshold, 0.3..=0.95).text("Match threshold"));
            ui.label(muted(
                "How alike a cell must look to a taught plant bag (1.00 is identical). Raise it if empty cells get clicked; lower it if plant bags are skipped.",
            ));
            ui.add_space(4.0);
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
