//! Screens: sign-in, authenticator set-up, code, claim, and the main tabs
//! (Keys, Create keys, Activity, Bans, Settings). Widgets return intent; the
//! jobs are sent from here so every change goes through the worker.
use chrono::{DateTime, Local, Utc};
use eframe::egui::{self, Context, RichText, Ui};
use serde_json::json;

use crate::api::Ban;
use crate::app::{App, Dialog, Screen, Tab, Tier};
use crate::keys::{self, Key, Status, StatusFilter};
use crate::platform;
use crate::ui::{self, banner, button, card, copy, hex, muted, text_input, Kind, AMBER, LEAF, MUTED, RED, TEXT};
use crate::updater;
use crate::sign;
use crate::worker::Job;

const COLUMN: f32 = 360.0;

fn digits_only(s: &mut String) {
    s.retain(|c| c.is_ascii_digit());
    s.truncate(6);
}

fn enter_pressed(ui: &Ui, resp: &egui::Response) -> bool {
    resp.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter))
}

fn fmt_time(s: &str) -> String {
    DateTime::parse_from_rfc3339(s)
        .map(|d| d.with_timezone(&Local).format("%d %b %Y %H:%M").to_string())
        .unwrap_or_else(|_| s.to_string())
}

fn status_colour(s: Status) -> u32 {
    match s {
        Status::Active => LEAF,
        Status::ExpiresIn(_) => AMBER,
        Status::Expired => RED,
        Status::Unused | Status::TurnedOff => MUTED,
    }
}

fn error_line(ui: &mut Ui, err: &Option<String>) {
    if let Some(e) = err {
        banner(ui, RED, e);
        ui.add_space(8.0);
    }
}

fn notice_line(ui: &mut Ui, app: &App) {
    if let Some(n) = &app.notice {
        let colour = if n.error { RED } else { LEAF };
        ui.label(RichText::new(&n.text).color(hex(colour)));
    }
}

/// Sign-in, set-up, code and claim screens (centred column, no tabs).
pub fn auth(app: &mut App, ctx: &Context, ui: &mut Ui) {
    ui.vertical_centered(|ui| {
        ui.set_max_width(COLUMN);
        ui.add_space(28.0);
        match app.screen {
            Screen::SignIn => sign_in(app, ctx, ui),
            Screen::Enroll => enroll(app, ctx, ui),
            Screen::Code => code(app, ui),
            Screen::Claim => claim(app, ui),
            _ => {}
        }
    });
}

fn header(ctx: &Context, ui: &mut Ui, title: &str, body: &str) {
    let (spot, _) = ui.allocate_exact_size(egui::vec2(56.0, 56.0), egui::Sense::hover());
    ui::logo(ctx, ui.painter(), spot.center(), 56.0);
    ui.add_space(10.0);
    ui.label(RichText::new(title).strong().size(20.0));
    ui.add_space(4.0);
    ui.label(muted(body));
    ui.add_space(16.0);
}

fn sign_out_link(app: &mut App, ctx: &Context, ui: &mut Ui) {
    ui.add_space(10.0);
    if button(ui, "Sign out", Kind::Ghost, true).clicked() {
        app.lock(ctx, None);
    }
}

fn sign_in(app: &mut App, ctx: &Context, ui: &mut Ui) {
    header(ctx, ui, "Greenhouse Admin", "Sign in to manage licence keys.");
    if !sign::has_key() {
        banner(ui, RED, sign::MISSING_KEY_MESSAGE);
        ui.add_space(8.0);
    }
    notice_line(ui, app);
    ui.add_space(6.0);
    ui.label(muted("Email"));
    text_input(ui, &mut app.email, "you@example.com", false, false, COLUMN);
    ui.add_space(8.0);
    ui.label(muted("Password"));
    let pw = text_input(ui, &mut app.password, "Password", !app.show_password, false, COLUMN);
    let submit_enter = enter_pressed(ui, &pw);
    ui.add_space(4.0);
    ui.horizontal(|ui| {
        let label = if app.show_password { "Hide password" } else { "Show password" };
        if button(ui, label, Kind::Ghost, true).clicked() {
            app.show_password = !app.show_password;
        }
    });
    ui.add_space(10.0);
    error_line(ui, &app.error);
    let ready = sign::has_key() && !app.email.trim().is_empty() && !app.password.is_empty() && !app.busy;
    ui.horizontal(|ui| {
        let clicked = button(ui, "Sign in", Kind::Primary, ready).clicked();
        if (clicked || (submit_enter && ready)) && ready {
            app.busy = true;
            app.error = None;
            app.notice = None;
            let password = std::mem::take(&mut app.password);
            let _ = app.jobs.send(Job::SignIn { email: app.email.trim().to_string(), password });
        }
        if app.busy {
            ui.spinner();
            ui.label(muted("Signing in…"));
        }
    });
    ui.add_space(24.0);
    ui.label(muted("Keys, devices and sessions are kept on the Greenhouse server. This app keeps only your email address."));
}

fn enroll(app: &mut App, ctx: &Context, ui: &mut Ui) {
    header(ctx, ui, "Set up your authenticator app", "This account needs a second step at sign-in: a 6-digit code from an authenticator app.");
    ui.label(muted("1. Install an authenticator app on your phone, such as Google Authenticator, Microsoft Authenticator or 1Password."));
    ui.add_space(4.0);
    ui.label(muted("2. Scan this code with it."));
    ui.add_space(12.0);
    if let Some(enrol) = &app.enroll {
        ui.vertical_centered(|ui| {
            card(ui, |ui| {
                ui.set_width(232.0);
                match &enrol.qr {
                    Some(tex) => {
                        ui.add(egui::Image::new(tex).fit_to_exact_size(egui::vec2(200.0, 200.0)));
                    }
                    None => {
                        ui.label(muted("Could not draw the code. Use the key below."));
                    }
                }
            });
        });
        ui.add_space(12.0);
        ui.label(muted("Can't scan it? Type this key into the app instead:"));
        ui.horizontal(|ui| {
            ui.label(RichText::new(&enrol.secret).monospace().color(hex(TEXT)));
            if button(ui, "Copy key", Kind::Secondary, true).clicked() {
                copy(ui, enrol.secret.clone());
            }
        });
    }
    ui.add_space(14.0);
    ui.label(muted("Then enter the 6-digit code the app shows"));
    ui.add_space(4.0);
    let resp = text_input(ui, &mut app.code, "123456", false, true, COLUMN);
    digits_only(&mut app.code);
    let submit_enter = enter_pressed(ui, &resp);
    ui.add_space(8.0);
    error_line(ui, &app.error);
    let ready = app.code.len() == 6 && !app.busy;
    ui.horizontal(|ui| {
        if (button(ui, "Confirm", Kind::Primary, ready).clicked() || (submit_enter && ready)) && ready {
            app.busy = true;
            app.error = None;
            let code = std::mem::take(&mut app.code);
            let _ = app.jobs.send(Job::Verify { code });
        }
        if app.busy {
            ui.spinner();
        }
    });
    sign_out_link(app, ctx, ui);
}

fn code(app: &mut App, ui: &mut Ui) {
    ui.label(RichText::new("Enter the 6-digit code").strong().size(20.0));
    ui.add_space(4.0);
    ui.label(muted(format!("Open Greenhouse Admin in your authenticator app and type the code for {}.", app.account)));
    ui.add_space(16.0);
    let resp = text_input(ui, &mut app.code, "123456", false, true, COLUMN);
    digits_only(&mut app.code);
    let submit_enter = enter_pressed(ui, &resp);
    ui.add_space(8.0);
    error_line(ui, &app.error);
    let ready = app.code.len() == 6 && !app.busy;
    ui.horizontal(|ui| {
        if (button(ui, "Confirm", Kind::Primary, ready).clicked() || (submit_enter && ready)) && ready {
            app.busy = true;
            app.error = None;
            let code = std::mem::take(&mut app.code);
            let _ = app.jobs.send(Job::Verify { code });
        }
        if app.busy {
            ui.spinner();
        }
    });
    let ctx = ui.ctx().clone();
    sign_out_link(app, &ctx, ui);
}

fn claim(app: &mut App, ui: &mut Ui) {
    ui.label(RichText::new("This account is not an admin yet").strong().size(20.0));
    ui.add_space(4.0);
    ui.label(muted("If the owner gave you a one-time setup code, enter it below. It makes this account an admin. You only need it once."));
    ui.add_space(16.0);
    text_input(ui, &mut app.setup_code, "Setup code", false, true, COLUMN);
    ui.add_space(8.0);
    error_line(ui, &app.error);
    let ready = !app.setup_code.trim().is_empty() && !app.busy;
    ui.horizontal(|ui| {
        if button(ui, "Make this account an admin", Kind::Primary, ready).clicked() {
            app.busy = true;
            app.error = None;
            let code = std::mem::take(&mut app.setup_code).trim().to_string();
            let _ = app.jobs.send(Job::Claim { code });
        }
        if app.busy {
            ui.spinner();
        }
    });
    let ctx = ui.ctx().clone();
    sign_out_link(app, &ctx, ui);
}

/// The signed-in view: header tabs are drawn by App, this draws the active tab.
pub fn main_tabs(app: &mut App, ctx: &Context, ui: &mut Ui) {
    match app.tab {
        Tab::Keys => keys_tab(app, ui),
        Tab::Create => create_tab(app, ui),
        Tab::Activity => activity_tab(app, ui),
        Tab::Bans => bans_tab(app, ui),
        Tab::Settings => settings_tab(app, ctx, ui),
    }
}

fn keys_tab(app: &mut App, ui: &mut Ui) {
    let now = Utc::now();
    ui.horizontal(|ui| {
        ui.label(RichText::new("Keys").strong().size(18.0));
        ui.label(muted(format!("{} in total", app.keys.len())));
        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
            if button(ui, "Refresh", Kind::Secondary, !app.keys_busy).clicked() {
                app.request_keys();
            }
            let label = if app.selecting { "Done selecting" } else { "Select" };
            if button(ui, label, Kind::Secondary, true).clicked() {
                app.selecting = !app.selecting;
                app.selected.clear();
            }
            if app.keys_busy {
                ui.spinner();
            }
        });
    });
    ui.add_space(8.0);
    let row = egui::vec2(ui.available_width(), 40.0);
    ui.allocate_ui_with_layout(row, egui::Layout::left_to_right(egui::Align::Center), |ui| {
        text_input(ui, &mut app.filter, "Search key, email, note or IP", false, false, 300.0);
        ui.add_space(10.0);
        for f in StatusFilter::ALL {
            let kind = if app.status_filter == f { Kind::Primary } else { Kind::Secondary };
            if button(ui, f.label(), kind, true).clicked() {
                app.status_filter = f;
            }
        }
    });
    ui.add_space(8.0);
    error_line(ui, &app.keys_error);
    let shown: Vec<Key> = app.keys.iter().filter(|k| keys::matches(k, &app.filter, app.status_filter, now)).cloned().collect();
    if app.selecting {
        // Forget ticks on keys that are gone.
        let present: std::collections::BTreeSet<String> = app.keys.iter().map(|k| k.key.clone()).collect();
        app.selected.retain(|k| present.contains(k));
        card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new(format!("{} selected", app.selected.len())).strong());
                if button(ui, "Select all shown", Kind::Secondary, !shown.is_empty()).clicked() {
                    app.selected.extend(shown.iter().map(|k| k.key.clone()));
                }
                if button(ui, "Clear", Kind::Ghost, !app.selected.is_empty()).clicked() {
                    app.selected.clear();
                }
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    let n = app.selected.len();
                    let label = if n == 0 { "Delete selected".to_string() } else { format!("Delete selected ({n})") };
                    if button(ui, &label, Kind::Danger, n > 0).clicked() {
                        app.dialog = Some(crate::app::Dialog::DeleteMany { keys: app.selected.iter().cloned().collect() });
                    }
                });
            });
        });
        ui.add_space(8.0);
    }
    if app.keys.is_empty() && app.keys_loaded {
        ui.label(muted("No keys yet. Use Create keys to make some."));
    } else if shown.is_empty() && app.keys_loaded {
        ui.label(muted("No keys match this search."));
    }
    egui::ScrollArea::vertical().auto_shrink([false, false]).show(ui, |ui| {
        for k in &shown {
            key_card(app, ui, k, now);
            ui.add_space(8.0);
        }
    });
}

fn key_card(app: &mut App, ui: &mut Ui, k: &Key, now: DateTime<Utc>) {
    let status = keys::status(k, now);
    card(ui, |ui| {
        ui.horizontal_wrapped(|ui| {
            if app.selecting {
                let mut on = app.selected.contains(&k.key);
                let changed = ui
                    .scope(|ui| {
                        let w = &mut ui.visuals_mut().widgets;
                        w.inactive.bg_stroke = egui::Stroke::new(1.5_f32, hex(0x8F9886));
                        w.hovered.bg_stroke = egui::Stroke::new(1.5_f32, hex(0xE8A93B));
                        ui.checkbox(&mut on, "").changed()
                    })
                    .inner;
                if changed {
                    if on {
                        app.selected.insert(k.key.clone());
                    } else {
                        app.selected.remove(&k.key);
                    }
                }
            }
            ui.label(RichText::new(&k.key).monospace().size(14.0).color(hex(TEXT)));
            if button(ui, "Copy", Kind::Ghost, true).clicked() {
                copy(ui, k.key.clone());
            }
            ui::pill(ui, &keys::tier_label(&k.tier), 0x8FB6D9);
            ui::pill(ui, &status.label(), status_colour(status));
        });
        let account = k.email.clone().unwrap_or_else(|| "No account yet".into());
        let device = if k.device_linked {
            match &k.device_ip {
                Some(ip) => format!("PC linked, IP {ip}"),
                None => "PC linked".into(),
            }
        } else {
            "No PC linked".into()
        };
        ui.horizontal_wrapped(|ui| {
            ui.label(muted(format!("{account}  ·  {device}")));
            if k.session_live {
                ui.label(RichText::new("Online now").color(hex(LEAF)));
            } else if let Some(seen) = &k.last_seen {
                ui.label(muted(format!("Last seen {}", fmt_time(seen))));
            }
            if !k.note.is_empty() {
                ui.label(muted(format!("Note: {}", k.note)));
            }
        });
        ui.add_space(6.0);
        ui.horizontal_wrapped(|ui| {
            if k.revoked {
                if button(ui, "Turn on", Kind::Secondary, true).clicked() {
                    app.admin("restore", json!({"key": k.key}), "Key turned on");
                }
            } else if button(ui, "Turn off", Kind::Secondary, true).clicked() {
                app.dialog = Some(Dialog::Confirm {
                    title: "Turn this key off?".into(),
                    body: format!("{} stops working everywhere until you turn it back on.", keys::mask_key(&k.key)),
                    label: "Turn off".into(),
                    danger: true,
                    job: Some(Job::Admin { action: "revoke", args: json!({"key": k.key}), label: "Key turned off".into() }),
                });
            }
            if button(ui, "Add days", Kind::Secondary, true).clicked() {
                app.dialog = Some(Dialog::AddDays { key: k.key.clone(), text: "30".into() });
            }
            if button(ui, "Edit note", Kind::Secondary, true).clicked() {
                app.dialog = Some(Dialog::EditNote { key: k.key.clone(), text: k.note.clone() });
            }
            if k.device_linked && button(ui, "Reset PC link", Kind::Secondary, true).clicked() {
                app.dialog = Some(Dialog::Confirm {
                    title: "Reset the PC link?".into(),
                    body: "The next PC that signs in with this key becomes the linked PC.".into(),
                    label: "Reset PC link".into(),
                    danger: false,
                    job: Some(Job::Admin { action: "reset_device", args: json!({"key": k.key}), label: "PC link reset".into() }),
                });
            }
            if k.session_live && button(ui, "Kick", Kind::Secondary, true).clicked() {
                app.admin("end_session", json!({"key": k.key}), "Session ended");
            }
        });
    });
}

fn create_tab(app: &mut App, ui: &mut Ui) {
    ui.label(RichText::new("Create keys").strong().size(18.0));
    ui.add_space(8.0);
    card(ui, |ui| {
        ui.label(muted("Kind of key"));
        ui.horizontal(|ui| {
            for (t, label) in [(Tier::Day, "1 day"), (Tier::Month, "1 month"), (Tier::Lifetime, "Lifetime")] {
                let kind = if app.new_tier == t { Kind::Primary } else { Kind::Secondary };
                if button(ui, label, kind, true).clicked() {
                    app.new_tier = t;
                }
            }
        });
        ui.add_space(10.0);
        ui.label(muted("How many (1 to 100)"));
        text_input(ui, &mut app.new_count, "1", false, true, 120.0);
        digits_only_count(&mut app.new_count);
        ui.add_space(6.0);
        ui.label(muted("Note (optional, only you see it)"));
        text_input(ui, &mut app.new_note, "For example: customer name", false, false, 340.0);
        ui.add_space(12.0);
        let count = app.new_count.parse::<u32>().ok().filter(|n| (1..=100).contains(n));
        error_line(ui, &app.create_error);
        ui.horizontal(|ui| {
            if button(ui, "Create keys", Kind::Primary, count.is_some() && !app.create_busy).clicked() {
                if let Some(n) = count {
                    app.create_busy = true;
                    app.create_error = None;
                    let note = app.new_note.trim().to_string();
                    app.admin("create", json!({"tier": app.new_tier.api_name(), "count": n, "note": note}), "Created");
                }
            }
            if app.create_busy {
                ui.spinner();
            }
        });
    });
    if !app.created.is_empty() {
        ui.add_space(12.0);
        card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new("New keys").strong());
                if button(ui, "Copy all", Kind::Secondary, true).clicked() {
                    copy(ui, app.created.join("\n"));
                }
            });
            ui.label(muted("Shown here until you create more keys or sign out."));
            ui.add_space(6.0);
            for k in app.created.clone() {
                ui.horizontal(|ui| {
                    ui.label(RichText::new(&k).monospace().color(hex(TEXT)));
                    if button(ui, "Copy", Kind::Ghost, true).clicked() {
                        copy(ui, k.clone());
                    }
                });
            }
        });
    }
}

fn digits_only_count(s: &mut String) {
    s.retain(|c| c.is_ascii_digit());
    s.truncate(3);
}

fn activity_tab(app: &mut App, ui: &mut Ui) {
    ui.horizontal(|ui| {
        ui.label(RichText::new("Activity").strong().size(18.0));
        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
            if button(ui, "Refresh", Kind::Secondary, !app.activity_busy).clicked() {
                app.request_activity();
            }
            if app.activity_busy {
                ui.spinner();
            }
        });
    });
    ui.add_space(8.0);
    error_line(ui, &app.activity_error);
    if app.activity.is_empty() && !app.activity_busy {
        ui.label(muted("Nothing recorded yet."));
    }
    egui::ScrollArea::vertical().auto_shrink([false, false]).show(ui, |ui| {
        for e in &app.activity {
            ui.horizontal_wrapped(|ui| {
                ui.label(RichText::new(fmt_time(&e.at)).monospace().size(12.0).color(hex(MUTED)));
                ui.label(RichText::new(&e.kind).strong());
                ui.label(&e.detail);
                if let Some(email) = &e.email {
                    ui.label(muted(email.clone()));
                }
                if let Some(ip) = &e.ip {
                    ui.label(RichText::new(ip).monospace().size(12.0).color(hex(MUTED)));
                }
            });
            ui.separator();
        }
    });
}

fn bans_tab(app: &mut App, ui: &mut Ui) {
    ui.horizontal(|ui| {
        ui.label(RichText::new("Bans").strong().size(18.0));
        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
            if button(ui, "Refresh", Kind::Secondary, !app.bans_busy).clicked() {
                app.request_bans();
            }
            if app.bans_busy {
                ui.spinner();
            }
        });
    });
    ui.add_space(4.0);
    ui.label(muted("People who guess keys are banned silently: their app keeps working until they restart it, then it shows the ban."));
    ui.add_space(8.0);
    error_line(ui, &app.bans_error);
    if app.bans.is_empty() && !app.bans_busy && app.bans_error.is_none() {
        ui.label(muted("No open bans."));
    }
    let bans: Vec<Ban> = app.bans.clone();
    egui::ScrollArea::vertical().auto_shrink([false, false]).show(ui, |ui| {
        for b in &bans {
            card(ui, |ui| {
                ui.horizontal_wrapped(|ui| {
                    match &b.email {
                        Some(email) => ui.label(RichText::new(email).strong()),
                        None => ui.label(muted("unknown account")),
                    };
                    if b.hwid_set {
                        ui::pill(ui, "PC banned", RED);
                    }
                });
                ui.horizontal_wrapped(|ui| {
                    if let Some(reason) = &b.reason {
                        ui.label(reason.clone());
                    }
                    if let Some(ip) = &b.ip {
                        ui.label(RichText::new(ip).monospace().size(12.0).color(hex(MUTED)));
                    }
                    if let Some(when) = &b.created_at {
                        ui.label(muted(fmt_time(when)));
                    }
                });
                ui.add_space(6.0);
                if button(ui, "Lift ban", Kind::Secondary, true).clicked() {
                    app.dialog = Some(Dialog::Confirm {
                        title: "Lift this ban?".into(),
                        body: "The account and PC are allowed again. Any other open ban on the same account or PC is lifted too.".into(),
                        label: "Lift ban".into(),
                        danger: false,
                        job: Some(Job::Admin { action: "unban", args: json!({"id": b.id}), label: "Ban lifted".into() }),
                    });
                }
            });
            ui.add_space(8.0);
        }
    });
}

fn settings_tab(app: &mut App, ctx: &Context, ui: &mut Ui) {
    ui.label(RichText::new("Settings").strong().size(18.0));
    ui.add_space(8.0);
    card(ui, |ui| {
        ui.label(RichText::new("About").strong());
        ui.label(muted(format!("Version {}", env!("CARGO_PKG_VERSION"))));
        ui.label(muted(format!("Branch {}", updater::current_branch())));
        ui.label(muted(format!("Data folder {}", app.paths.root.display())));
        ui.label(muted(format!("Log file {}", app.log_path.display())));
    });
    ui.add_space(8.0);
    card(ui, |ui| {
        ui.label(RichText::new("Updates").strong());
        if !app.update_status.is_empty() {
            ui.label(muted(app.update_status.clone()));
        }
        ui.horizontal(|ui| {
            if button(ui, "Check for updates now", Kind::Secondary, !app.installing).clicked() {
                app.update_status = "Checking for updates…".into();
                let _ = app.jobs.send(Job::CheckUpdate);
            }
            if let Some(info) = app.update_info.clone() {
                if button(ui, "Install update", Kind::Primary, !app.installing).clicked() {
                    app.installing = true;
                    app.update_status = format!("Downloading version {}…", info.version);
                    let _ = app.jobs.send(Job::InstallUpdate(info, app.progress.clone()));
                }
            }
        });
        if app.installing {
            let permille = app.progress.load(std::sync::atomic::Ordering::Relaxed) as f32 / 1000.0;
            ui.add(egui::ProgressBar::new(permille).fill(hex(AMBER)).desired_width(360.0));
        }
    });
    ui.add_space(8.0);
    card(ui, |ui| {
        ui.label(RichText::new("Tools").strong());
        if ui.checkbox(&mut app.settings.check_updates_on_start, "Check for updates when the app starts").changed() {
            app.save_settings();
        }
        ui.horizontal(|ui| {
            if button(ui, "Open log folder", Kind::Secondary, true).clicked() {
                let dir = app.paths.logs_dir();
                let _ = std::fs::create_dir_all(&dir);
                if let Err(e) = platform::open_folder(&dir) {
                    app.notify(e, true);
                }
            }
            if button(ui, "Lock now", Kind::Secondary, true).clicked() {
                app.lock(ctx, Some("You are signed out."));
            }
        });
    });
}
