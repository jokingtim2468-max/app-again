//! Drawing. Widgets return `Action`s instead of changing the app directly, so
//! `App::apply_action` (main.rs) does every change in one place.
use eframe::egui::{self, Color32, Frame, Margin, Painter, Pos2, Rect, RichText, Rounding, Sense, Shape, Stroke, Vec2};
use std::sync::atomic::Ordering;

use crate::config::{ClickButton, HotkeyKind};
use crate::keys;
use crate::recorder::Stage;
use crate::route::PointKind;
use crate::{App, Tab, BOOT_STAGES};

const BG: u32 = 0x12161B;
const PANEL: u32 = 0x1B2128;
const EDGE: u32 = 0x2A323C;
const TEXT: u32 = 0xE6EDF3;
const MUTED: u32 = 0x8B98A5;
const EMERALD: u32 = 0x3DDC97;
const AMBER: u32 = 0xF2B544;
const RED: u32 = 0xF25F5C;
const BUTTON: u32 = 0x242C36;
const BUTTON_HOVER: u32 = 0x2E3742;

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
    v.window_rounding = Rounding::same(8.0);
    v.menu_rounding = Rounding::same(8.0);
    v.window_stroke = Stroke::new(1.0_f32, hex(EDGE));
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
    egui::TopBottomPanel::top("header")
        .frame(Frame::none().fill(hex(PANEL)).inner_margin(Margin::symmetric(16.0, 10.0)))
        .show(ctx, |ui| {
            ui.horizontal(|ui| {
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
            ui.label(muted(app.notice.clone()));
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

fn card(ui: &mut egui::Ui, add: impl FnOnce(&mut egui::Ui)) {
    Frame::none()
        .fill(hex(PANEL))
        .stroke(Stroke::new(1.0_f32, hex(EDGE)))
        .rounding(Rounding::same(8.0))
        .inner_margin(Margin::same(12.0))
        .show(ui, |ui| {
            ui.set_min_width(ui.available_width());
            add(ui);
        });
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

    let (headline, colour) = if run.running {
        ("Running", EMERALD)
    } else if run.error.is_some() {
        ("Stopped with an error", RED)
    } else if app.loaded.is_some() {
        ("Ready", TEXT)
    } else {
        ("No config loaded", MUTED)
    };
    ui.label(RichText::new(headline).size(26.0).strong().color(hex(colour)));
    let detail = if run.running {
        run.state.clone()
    } else if let Some(e) = &run.error {
        e.clone()
    } else if app.loaded.is_some() {
        format!("Press Start [{}] or click the button below.", keys::name(h.start))
    } else {
        "Load a saved config, or record one in the Setup tab.".to_string()
    };
    ui.label(muted(detail));
    ui.add_space(10.0);

    card(ui, |ui| {
        egui::Grid::new("run_status").num_columns(2).spacing([24.0, 6.0]).show(ui, |ui| {
            ui.label(muted("Next step"));
            ui.label(if run.running { run.step.as_str() } else { "—" });
            ui.end_row();
            ui.label(muted("Cycle"));
            ui.label(if run.running || run.cycle > 0 { run.cycle.to_string() } else { "—".to_string() });
            ui.end_row();
            ui.label(muted("Config"));
            ui.label(app.loaded.as_ref().map(|l| l.name.as_str()).unwrap_or("None"));
            ui.end_row();
            ui.label(muted("Deposited"));
            ui.label(run.deposited.to_string());
            ui.end_row();
            if let Some(note) = &run.note {
                ui.label(muted("Last note"));
                ui.label(note.as_str());
                ui.end_row();
            }
        });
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
        ui.label(RichText::new("ROUTE").size(12.0).color(hex(MUTED)).strong());
        match &app.loaded {
            None => {
                ui.label(muted("Nothing loaded yet."));
            }
            Some(loaded) => {
                let segs = &loaded.config.route.segments;
                if segs.is_empty() {
                    ui.label(muted("This config has no route. Record one in Setup."));
                }
                let mut rows = vec!["Home".to_string()];
                for seg in segs {
                    rows.push(match seg.to {
                        PointKind::Home => "Home".to_string(),
                        PointKind::Table(i) => format!("Table {i}"),
                        PointKind::Deposit => "Deposit".to_string(),
                        PointKind::HomeReturn => "Walk back Home".to_string(),
                    });
                }
                rows.push(format!("Regrow wait: {} min", app.settings.regrow_wait_secs as f64 / 60.0));
                for row in rows {
                    ui.horizontal(|ui| {
                        dot(ui, MUTED);
                        ui.label(row);
                    });
                }
                ui.label(muted(format!("Inventory slots: {}", loaded.config.inventory_slots.len())));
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
                ui.label(muted("No configs saved yet. Record a route in Setup and save it."));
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
        !app.setup_slots.is_empty() || app.setup_saved,
        app.setup_saved,
        app.ran_once,
    ];
    let labels = [
        "Record the route".to_string(),
        "Add inventory slots".to_string(),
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
            ui.label(muted(format!("Route: Home > {tables} table(s) > Deposit > Home · {events} recorded inputs")));
            ui.add_space(4.0);
            ui.label(RichText::new("INVENTORY SLOTS").size(12.0).color(hex(MUTED)).strong());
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
            ui.label(RichText::new("HOTKEYS").size(12.0).color(hex(MUTED)).strong());
            egui::Grid::new("hotkeys").num_columns(2).spacing([20.0, 6.0]).show(ui, |ui| {
                for kind in HotkeyKind::ALL {
                    ui.label(kind.label());
                    if ui.button(hotkey_button_text(app, kind)).clicked() {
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
            ui.label(RichText::new("RUN").size(12.0).color(hex(MUTED)).strong());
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
            ui.label(RichText::new("SYSTEM").size(12.0).color(hex(MUTED)).strong());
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
            ui.label(RichText::new("UPDATES").size(12.0).color(hex(MUTED)).strong());
            ui.label(format!("Version {} · branch {}", env!("CARGO_PKG_VERSION"), crate::updater::current_branch()));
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
