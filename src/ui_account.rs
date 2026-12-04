//! The sign-in gate and the account card. The gate is shown before the main
//! app; the card sits in Settings. Plain words throughout. Drawing only: the
//! network work is in account.rs, and every button hands it one call.
use eframe::egui::{self, Frame, Margin, RichText, Sense, TextEdit, Vec2};

use crate::account::{Licence, Phase};
use crate::server;
use crate::ui::{banner, card, hero, hex, logo, muted, primary_button, section, Action, AMBER, BG, EMERALD, RED, TEXT};
use crate::App;

/// Shortest password the app accepts when an account is created.
pub const MIN_PASSWORD: usize = 10;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    SignIn,
    Create,
    Forgot,
}

/// What the sign-in screens have typed. Only the email outlives a sign-in
/// (see settings.account_email); the rest is cleared after use.
pub struct Form {
    pub mode: Mode,
    pub email: String,
    pub password: String,
    pub confirm: String,
    pub key: String,
    pub local_error: Option<String>,
}

impl Form {
    pub fn new(remembered: Option<String>) -> Form {
        Form {
            mode: Mode::SignIn,
            email: remembered.unwrap_or_default(),
            password: String::new(),
            confirm: String::new(),
            key: String::new(),
            local_error: None,
        }
    }
}

#[derive(Clone, Debug, PartialEq)]
enum Act {
    SetMode(Mode),
    SignIn,
    Create,
    Forgot,
    Redeem,
    Approval,
    Retry,
    SignOut,
    Close,
}

/// Draws the gate for the current phase and applies the one button pressed.
pub fn draw_gate(app: &mut App, ctx: &egui::Context) {
    let mut act = None;
    egui::CentralPanel::default()
        .frame(Frame::none().fill(hex(BG)).inner_margin(Margin::symmetric(24.0, 16.0)))
        .show(ctx, |ui| {
            ui.vertical_centered(|ui| {
                let (spot, _) = ui.allocate_exact_size(Vec2::splat(44.0), Sense::hover());
                logo(ctx, ui.painter(), spot.center(), 44.0);
                ui.label(RichText::new("Greenhouse").size(18.0).strong());
            });
            ui.add_space(10.0);
            match app.account.phase.clone() {
                Phase::SignedOut => act = signed_out(app, ui),
                Phase::NeedKey => act = need_key(app, ui),
                Phase::Blocked { status, message } => act = blocked(app, ui, &status, &message),
                Phase::Banned { message } => act = banned(ui, &message),
                Phase::Ready => {}
            }
        });
    if let Some(a) = act {
        apply(app, ctx, a);
    }
}

fn busy_line(app: &App, ui: &mut egui::Ui) {
    if let Some(text) = &app.account.busy {
        ui.horizontal(|ui| {
            ui.spinner();
            ui.label(muted(text.clone()));
        });
    }
}

fn message_line(app: &App, ui: &mut egui::Ui) {
    if let Some(m) = &app.account.message {
        ui.add(egui::Label::new(RichText::new(m.as_str()).color(hex(AMBER))).wrap());
    }
    if let Some(local) = &app.gate.local_error {
        ui.add(egui::Label::new(RichText::new(local.as_str()).color(hex(RED))).wrap());
    }
}

fn signed_out(app: &mut App, ui: &mut egui::Ui) -> Option<Act> {
    let mut act = None;
    let mode = app.gate.mode;
    let can_run = server::has_app_key();
    hero(ui, |ui| {
        let title = match mode {
            Mode::SignIn => "Sign in",
            Mode::Create => "Create account",
            Mode::Forgot => "Reset your password",
        };
        ui.label(RichText::new(title).size(18.0).strong());
        ui.add_space(4.0);
        if !can_run {
            banner(ui, RED, server::NO_APP_KEY);
            ui.add_space(4.0);
        }
        ui.add(TextEdit::singleline(&mut app.gate.email).hint_text("Email").desired_width(f32::INFINITY));
        if mode != Mode::Forgot {
            ui.add(
                TextEdit::singleline(&mut app.gate.password)
                    .password(true)
                    .hint_text(if mode == Mode::Create { "Password (at least 10 characters)" } else { "Password" })
                    .desired_width(f32::INFINITY),
            );
        }
        if mode == Mode::Create {
            ui.add(
                TextEdit::singleline(&mut app.gate.confirm)
                    .password(true)
                    .hint_text("Type the password again")
                    .desired_width(f32::INFINITY),
            );
        }
        ui.add_space(6.0);
        let email_ok = !app.gate.email.trim().is_empty();
        let idle = app.account.busy.is_none();
        match mode {
            Mode::SignIn => {
                let ready = idle && can_run && email_ok && !app.gate.password.is_empty();
                if ui.add_enabled(ready, primary_button("Sign in", EMERALD)).clicked() {
                    act = Some(Act::SignIn);
                }
            }
            Mode::Create => {
                if ui.add_enabled(idle && can_run && email_ok, primary_button("Create account", EMERALD)).clicked() {
                    act = Some(Act::Create);
                }
            }
            Mode::Forgot => {
                if ui.add_enabled(idle && email_ok, primary_button("Send reset email", EMERALD)).clicked() {
                    act = Some(Act::Forgot);
                }
            }
        }
        ui.add_space(4.0);
        ui.horizontal(|ui| match mode {
            Mode::SignIn => {
                if ui.button("Create account").clicked() {
                    act = Some(Act::SetMode(Mode::Create));
                }
                if ui.button("Forgot password").clicked() {
                    act = Some(Act::SetMode(Mode::Forgot));
                }
            }
            _ => {
                if ui.button("Back to sign in").clicked() {
                    act = Some(Act::SetMode(Mode::SignIn));
                }
            }
        });
        ui.add_space(4.0);
        busy_line(app, ui);
        message_line(app, ui);
    });
    act
}

fn need_key(app: &mut App, ui: &mut egui::Ui) -> Option<Act> {
    let mut act = None;
    hero(ui, |ui| {
        ui.label(RichText::new("Enter your key").size(18.0).strong());
        ui.add_space(2.0);
        ui.label(muted("Type the key from your purchase. It works once, on this account."));
        ui.add_space(6.0);
        ui.add(TextEdit::singleline(&mut app.gate.key).hint_text("GH-XXXX-XXXX-XXXX-XXXX").desired_width(f32::INFINITY));
        ui.add_space(6.0);
        let idle = app.account.busy.is_none();
        if ui.add_enabled(idle && !app.gate.key.trim().is_empty(), primary_button("Redeem key", EMERALD)).clicked() {
            act = Some(Act::Redeem);
        }
        ui.add_space(4.0);
        busy_line(app, ui);
        message_line(app, ui);
    });
    ui.add_space(8.0);
    if ui.button("Sign out").clicked() {
        act = Some(Act::SignOut);
    }
    act
}

fn blocked(app: &App, ui: &mut egui::Ui, status: &str, message: &str) -> Option<Act> {
    let mut act = None;
    let heading = match status {
        "vpn" => "Turn off your VPN",
        "new_device" => "Confirm this PC",
        "bad_device" => "This PC can't be used",
        "offline" => "No connection",
        _ => "Can't start yet",
    };
    hero(ui, |ui| {
        ui.label(RichText::new(heading).size(18.0).strong());
        ui.add_space(4.0);
        ui.add(egui::Label::new(muted(message)).wrap());
        ui.add_space(8.0);
        let idle = app.account.busy.is_none();
        ui.horizontal(|ui| match status {
            "vpn" => {
                if ui.add_enabled(idle, egui::Button::new("Try again")).clicked() {
                    act = Some(Act::Retry);
                }
                if ui.add_enabled(idle, egui::Button::new("Send confirmation email")).clicked() {
                    act = Some(Act::Approval);
                }
            }
            "new_device" => {
                if ui.add_enabled(idle, primary_button("Send confirmation email", EMERALD)).clicked() {
                    act = Some(Act::Approval);
                }
                if ui.add_enabled(idle, egui::Button::new("Check again")).clicked() {
                    act = Some(Act::Retry);
                }
            }
            _ => {
                if ui.add_enabled(idle, egui::Button::new("Try again")).clicked() {
                    act = Some(Act::Retry);
                }
            }
        });
        if let Some(reply) = &app.account.approval_reply {
            ui.add_space(6.0);
            ui.add(egui::Label::new(RichText::new(reply.as_str()).color(hex(TEXT))).wrap());
        }
        ui.add_space(4.0);
        busy_line(app, ui);
        message_line(app, ui);
    });
    ui.add_space(8.0);
    if ui.button("Sign out").clicked() {
        act = Some(Act::SignOut);
    }
    act
}

/// The ban screen: the server's words and one button. Nothing else is reachable.
fn banned(ui: &mut egui::Ui, message: &str) -> Option<Act> {
    let mut act = None;
    card(ui, |ui| {
        ui.label(RichText::new("This account is banned").size(18.0).strong().color(hex(RED)));
        ui.add_space(6.0);
        ui.add(egui::Label::new(RichText::new(message).color(hex(TEXT))).wrap());
    });
    ui.add_space(12.0);
    if ui.add(primary_button("Close", RED)).clicked() {
        act = Some(Act::Close);
    }
    act
}

fn apply(app: &mut App, ctx: &egui::Context, act: Act) {
    match act {
        Act::SetMode(m) => {
            app.gate.mode = m;
            app.gate.local_error = None;
            app.account.message = None;
        }
        Act::SignIn => {
            let email = app.gate.email.trim().to_string();
            let password = std::mem::take(&mut app.gate.password);
            app.gate.local_error = None;
            app.account.sign_in(email, password);
        }
        Act::Create => {
            if app.gate.password.chars().count() < MIN_PASSWORD {
                app.gate.local_error = Some(format!("Use at least {MIN_PASSWORD} characters for the password."));
                return;
            }
            if app.gate.password != app.gate.confirm {
                app.gate.local_error = Some("The two passwords don't match.".to_string());
                return;
            }
            let email = app.gate.email.trim().to_string();
            let password = std::mem::take(&mut app.gate.password);
            app.gate.confirm.clear();
            app.gate.local_error = None;
            app.account.sign_up(email, password);
        }
        Act::Forgot => {
            let email = app.gate.email.trim().to_string();
            app.gate.local_error = None;
            app.account.forgot_password(email);
        }
        Act::Redeem => {
            let key = std::mem::take(&mut app.gate.key);
            app.account.redeem(key.trim().to_string());
        }
        Act::Approval => app.account.send_approval(),
        Act::Retry => app.account.retry(),
        Act::SignOut => {
            app.gate.password.clear();
            app.account.sign_out();
        }
        Act::Close => ctx.send_viewport_cmd(egui::ViewportCommand::Close),
    }
}

/// The licence and sign-out, for the Settings tab.
pub fn account_card(app: &App, ui: &mut egui::Ui, actions: &mut Vec<Action>) {
    if !crate::account::LOGIN_REQUIRED {
        return; // sign-in is off in this build: nothing to show or sign out of
    }
    card(ui, |ui| {
        section(ui, "Account and licence");
        if let Some(email) = &app.settings.account_email {
            ui.label(muted(format!("Signed in as {email}")));
        }
        match &app.account.licence {
            Some(Licence { tier, lic_exp }) => {
                ui.label(RichText::new(format!("Licence: {}", tier_label(tier))).color(hex(TEXT)));
                ui.label(muted(expiry_text(*lic_exp, crate::account::unix_now())));
            }
            None => {
                ui.label(muted("No licence check yet."));
            }
        }
        ui.add_space(4.0);
        if ui.button("Sign out").clicked() {
            actions.push(Action::AccountSignOut);
        }
    });
}

/// The tier as the app shows it.
pub fn tier_label(tier: &str) -> String {
    match tier {
        "day" => "Day".to_string(),
        "month" => "Month".to_string(),
        "lifetime" => "Lifetime".to_string(),
        "" => "Licence".to_string(),
        other => other.to_string(),
    }
}

/// "Expires in N days", or "Lifetime" when the licence never ends.
pub fn expiry_text(lic_exp: Option<i64>, now: i64) -> String {
    match lic_exp {
        None => "Lifetime: never expires.".to_string(),
        Some(end) if end <= now => "Expired.".to_string(),
        Some(end) => {
            let days = crate::licence::days_left(end, now);
            if days == 1 {
                "Expires in 1 day.".to_string()
            } else {
                format!("Expires in {days} days.")
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn expiry_reads_in_plain_words() {
        let now = 1_800_000_000;
        assert_eq!(expiry_text(None, now), "Lifetime: never expires.");
        assert_eq!(expiry_text(Some(now + 86_400 * 12), now), "Expires in 12 days.");
        assert_eq!(expiry_text(Some(now + 3_600), now), "Expires in 1 day.");
        assert_eq!(expiry_text(Some(now - 1), now), "Expired.");
    }

    #[test]
    fn tiers_have_names() {
        assert_eq!(tier_label("day"), "Day");
        assert_eq!(tier_label("month"), "Month");
        assert_eq!(tier_label("lifetime"), "Lifetime");
    }

    #[test]
    fn a_new_form_remembers_only_the_email() {
        let f = Form::new(Some("jane@example.com".into()));
        assert_eq!(f.email, "jane@example.com");
        assert!(f.password.is_empty() && f.confirm.is_empty() && f.key.is_empty());
        assert_eq!(f.mode, Mode::SignIn);
    }
}
