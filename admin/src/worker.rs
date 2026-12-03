//! Background worker. It owns the sign-in tokens, so they never leave this
//! thread. The UI sends `Job`s and gets `Event`s back, and calls
//! `request_repaint` after each one. Network work never runs on the UI thread.
use std::sync::atomic::AtomicU32;
use std::sync::mpsc::{self, Receiver, RecvTimeoutError, Sender};
use std::sync::Arc;
use std::time::Duration;

use chrono::Utc;
use serde_json::{json, Value};

use crate::api::{self, ApiError, Ban};
use crate::keys::{ActivityEvent, Key};
use crate::session::Tokens;
use crate::updater::{self, UpdateInfo};

/// Jobs carry secrets (password, codes). They are not Debug, so they cannot be logged by accident.
pub enum Job {
    CheckUpdate,
    InstallUpdate(UpdateInfo, Arc<AtomicU32>),
    SignIn { email: String, password: String },
    Verify { code: String },
    Claim { code: String },
    /// Any admin call. `label` is the owner-facing name used for the result notice.
    Admin { action: &'static str, args: Value, label: String },
    SignOut,
}

/// Events never carry tokens. Messages are plain text for the owner.
pub enum Event {
    UpdateChecked(Result<Option<UpdateInfo>, String>),
    UpdateInstalled(Result<(), String>),
    /// Verified authenticator exists; show the code screen.
    NeedCode { email: String },
    /// No authenticator yet; show the set-up screen.
    NeedEnroll { email: String, uri: String, secret: String },
    /// Signed in at aal2 and the account is an admin.
    Ready { email: String },
    /// Signed in, but the account is not an admin yet.
    NotAdmin { email: String },
    /// Message for the screen the owner is on (sign-in, code, claim).
    Failed(String),
    /// Session ended or locked on the server side; back to sign-in.
    SessionEnded(String),
    Keys(Result<Vec<Key>, String>),
    Activity(Result<Vec<ActivityEvent>, String>),
    Bans(Result<Vec<Ban>, String>),
    Created(Result<Vec<Key>, String>),
    Action { label: String, result: Result<String, String> },
    SignedOut,
}

struct State {
    tokens: Option<Tokens>,
    email: String,
    factor_id: Option<String>,
}

pub fn spawn(ctx: eframe::egui::Context) -> (Sender<Job>, Receiver<Event>) {
    let (job_tx, job_rx) = mpsc::channel::<Job>();
    let (ev_tx, ev_rx) = mpsc::channel::<Event>();
    let spawned = std::thread::Builder::new().name("backend".into()).spawn(move || {
        let mut st = State { tokens: None, email: String::new(), factor_id: None };
        loop {
            match job_rx.recv_timeout(Duration::from_secs(30)) {
                Ok(job) => handle(&mut st, job, &ev_tx, &ctx),
                Err(RecvTimeoutError::Timeout) => {
                    // Keep the session alive while the owner is idle.
                    if st.tokens.as_ref().map(|t| t.refresh_due(Utc::now())).unwrap_or(false) {
                        refresh_or_end(&mut st, &ev_tx, &ctx);
                    }
                }
                Err(RecvTimeoutError::Disconnected) => break,
            }
        }
    });
    if let Err(e) = spawned {
        log::error!("Could not start the backend thread: {e}");
    }
    (job_tx, ev_rx)
}

fn send(tx: &Sender<Event>, ctx: &eframe::egui::Context, ev: Event) {
    let _ = tx.send(ev);
    ctx.request_repaint();
}

fn refresh_or_end(st: &mut State, tx: &Sender<Event>, ctx: &eframe::egui::Context) -> bool {
    let refresh = match st.tokens.as_ref() {
        Some(t) => t.refresh.clone(),
        None => return false,
    };
    match api::refresh_grant(&refresh) {
        Ok(set) => {
            st.tokens = Some(Tokens::from_set(set, Utc::now()));
            true
        }
        Err(_) => {
            st.tokens = None;
            send(tx, ctx, Event::SessionEnded("Your session ended. Sign in again.".into()));
            false
        }
    }
}

/// Access token for a call that needs one; refreshes it first if it is due.
fn access_for(st: &mut State, tx: &Sender<Event>, ctx: &eframe::egui::Context) -> Option<String> {
    if api::OWNER_MODE {
        return Some(String::new());
    }
    if st.tokens.as_ref().map(|t| t.refresh_due(Utc::now())).unwrap_or(false) && !refresh_or_end(st, tx, ctx) {
        return None;
    }
    match st.tokens.as_ref() {
        Some(t) => Some(t.access.clone()),
        None => {
            send(tx, ctx, Event::SessionEnded("Your session ended. Sign in again.".into()));
            None
        }
    }
}

fn handle(st: &mut State, job: Job, tx: &Sender<Event>, ctx: &eframe::egui::Context) {
    match job {
        Job::CheckUpdate => {
            send(tx, ctx, Event::UpdateChecked(updater::check()));
        }
        Job::InstallUpdate(info, progress) => {
            send(tx, ctx, Event::UpdateInstalled(updater::download_and_install(&info, progress)));
        }
        Job::SignIn { email, password } => {
            st.tokens = None;
            st.factor_id = None;
            st.email = email.clone();
            let ev = sign_in(st, &email, &password);
            send(tx, ctx, ev);
        }
        Job::Verify { code } => {
            let ev = match (st.factor_id.clone(), access_for(st, tx, ctx)) {
                (Some(factor), Some(access)) => match verify_code(&access, &factor, &code) {
                    Ok(set) => {
                        st.tokens = Some(Tokens::from_set(set, Utc::now()));
                        who_am_i(st)
                    }
                    Err(e) if e.code.as_deref() == Some(api::NETWORK_CODE) => Event::Failed(e.message),
                    Err(_) => Event::Failed("That code did not work. Check the code in your app and try again.".into()),
                },
                (None, _) => Event::Failed("Start again: sign in with your email and password.".into()),
                (Some(_), None) => return,
            };
            send(tx, ctx, ev);
        }
        Job::Claim { code } => {
            let ev = match access_for(st, tx, ctx) {
                Some(access) => match api::admin_call(&access, "claim", json!({"code": code})) {
                    Ok(_) => who_am_i(st),
                    Err(e) => Event::Failed(e.message),
                },
                None => return,
            };
            send(tx, ctx, ev);
        }
        Job::Admin { action, args, label } => {
            let Some(access) = access_for(st, tx, ctx) else {
                return;
            };
            let res = api::admin_call(&access, action, args);
            if let Some(ev) = admin_event(st, action, label, res) {
                send(tx, ctx, ev);
            }
        }
        Job::SignOut => {
            if let Some(t) = st.tokens.as_ref() {
                let _ = api::logout(&t.access); // best effort: the server session also expires
            }
            st.tokens = None;
            st.factor_id = None;
            st.email.clear();
            send(tx, ctx, Event::SignedOut);
        }
    }
}

fn sign_in(st: &mut State, email: &str, password: &str) -> Event {
    let set = match api::password_grant(email, password) {
        Ok(s) => s,
        Err(e) => return Event::Failed(e.message),
    };
    st.tokens = Some(Tokens::from_set(set, Utc::now()));
    let access = st.tokens.as_ref().map(|t| t.access.clone()).unwrap_or_default();
    let factors = match api::get_user(&access) {
        Ok((_, f)) => f,
        Err(e) => return Event::Failed(e.message),
    };
    if let Some(f) = api::verified_totp(&factors) {
        st.factor_id = Some(f.id.clone());
        return Event::NeedCode { email: email.to_string() };
    }
    match api::enroll_totp(&access) {
        Ok(enrolled) => {
            st.factor_id = Some(enrolled.id);
            Event::NeedEnroll { email: email.to_string(), uri: enrolled.uri, secret: enrolled.secret }
        }
        Err(e) => Event::Failed(e.message),
    }
}

fn verify_code(access: &str, factor: &str, code: &str) -> Result<crate::session::TokenSet, ApiError> {
    let challenge_id = api::challenge(access, factor)?;
    api::verify(access, factor, &challenge_id, code)
}

/// After aal2 or a claim: ask the server whether this account is an admin.
fn who_am_i(st: &mut State) -> Event {
    let access = match st.tokens.as_ref() {
        Some(t) => t.access.clone(),
        None => return Event::SessionEnded("Your session ended. Sign in again.".into()),
    };
    match api::admin_call(&access, "whoami", json!({})) {
        Ok(v) => {
            let email = st.email.clone();
            if v.get("admin").and_then(|a| a.as_bool()) == Some(true) {
                Event::Ready { email }
            } else {
                Event::NotAdmin { email }
            }
        }
        Err(e) => map_session_error(st, e),
    }
}

/// Session-level errors reset the screen; anything else stays with the caller.
fn map_session_error(st: &mut State, e: ApiError) -> Event {
    if e.is("signed_out") {
        st.tokens = None;
        Event::SessionEnded(e.message)
    } else if e.is("need_mfa") {
        Event::NeedCode { email: st.email.clone() }
    } else if e.is("not_admin") {
        Event::NotAdmin { email: st.email.clone() }
    } else {
        Event::Failed(e.message)
    }
}

fn admin_event(st: &mut State, action: &str, label: String, res: Result<Value, ApiError>) -> Option<Event> {
    let err = match res {
        Ok(v) => return Some(success_event(action, label, v)),
        Err(e) => e,
    };
    if err.is("signed_out") || err.is("need_mfa") || err.is("not_admin") {
        return Some(map_session_error(st, err));
    }
    let msg = err.message;
    Some(match action {
        "list" => Event::Keys(Err(msg)),
        "events" => Event::Activity(Err(msg)),
        "bans" => Event::Bans(Err(msg)),
        "create" => Event::Created(Err(msg)),
        _ => Event::Action { label, result: Err(msg) },
    })
}

fn success_event(action: &str, label: String, v: Value) -> Event {
    match action {
        "list" => Event::Keys(Ok(crate::keys::parse_keys(&v))),
        "events" => Event::Activity(Ok(crate::keys::parse_events(&v))),
        "bans" => Event::Bans(Ok(api::parse_bans(&v))),
        "create" => Event::Created(Ok(crate::keys::parse_created(&v, "", ""))),
        _ => {
            let message = v.get("message").and_then(|m| m.as_str()).unwrap_or("Done.").to_string();
            Event::Action { label, result: Ok(message) }
        }
    }
}
