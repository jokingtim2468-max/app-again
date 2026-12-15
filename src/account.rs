//! The account: sign-in, the licence check, the detection kit and online configs.
//!
//! All network work runs on one worker thread (`spawn`). The UI sends `Cmd`s and
//! reads `Evt`s through `Account::poll`, so the window never waits on the server.
//! Tokens, the session id and the ticket live in memory only. They are dropped
//! on sign-out, when a session ends, and on close (`logout_now`). The one thing
//! saved to disk is the email address, in settings.json (see main.rs).
use std::collections::HashSet;
use std::sync::mpsc::{channel, Receiver, RecvTimeoutError, Sender};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use ed25519_dalek::VerifyingKey;
use serde_json::{json, Value};

use crate::config::{self, NamedConfig, Paths};
use crate::configsync::{self, Decision, Local, SyncState, Tombstone};
use crate::hwid;
use crate::kit::Kit;
use crate::licence::{self, mask_email, mask_key, Expect, HEARTBEAT_EVERY};
use crate::server::{self, Tokens, OFFLINE};

/// Network calls to the licence server wait at most this long.
const CALL: Duration = Duration::from_secs(20);
/// A heartbeat that could not reach the server is tried again after this.
const RETRY_HEARTBEAT: Duration = Duration::from_secs(60);
const OFFLINE_TEXT: &str = "No internet connection. Connect and try again.";

/// The current licence, from the verified ticket.
#[derive(Clone, Debug, PartialEq)]
pub struct Licence {
    pub tier: String,
    /// Unix seconds when the licence ends. None for a lifetime licence.
    pub lic_exp: Option<i64>,
}

/// What the sign-in gate shows. `Ready` means the main app is open.
#[derive(Clone, Debug, PartialEq)]
pub enum Phase {
    /// Sign-in, create account, or forgot password.
    SignedOut,
    /// Signed in, but no licence on the account yet: enter a key.
    NeedKey,
    /// Signed in, but this PC cannot run yet (VPN, new PC, slow down, error).
    Blocked { status: String, message: String },
    /// The account is banned. Nothing else is reachable.
    Banned { message: String },
    Ready,
}

/// A request from the UI to the worker.
pub enum Cmd {
    SignUp { email: String, password: String },
    SignIn { email: String, password: String },
    ForgotPassword { email: String },
    Redeem { key: String },
    SendApproval,
    /// Login again with the tokens already held ("Try again", "Check again").
    Retry,
    SignOut,
    /// A named config was saved on this PC (the file is already written).
    ConfigSaved { name: String },
    ConfigDeleted { name: String },
}

/// What the worker tells the UI.
pub enum Evt {
    /// A sign-up or reset request finished. Shown on the sign-in screen.
    Notice(String),
    /// Tokens are in: the email is the one that signed in.
    SignedIn(String),
    AuthFailed(String),
    Access(Outcome),
    Redeemed { ok: bool, message: String },
    Approval(String),
    /// A heartbeat renewed the ticket.
    Licence(Licence),
    /// The session is over: the app signs out, and a running macro stops.
    /// An empty message is a sign-out the user asked for.
    Ended(String),
    ConfigsChanged,
    ConfigNote(String),
}

/// The result of a login.
pub enum Outcome {
    Ready { licence: Licence, kit: Arc<Kit>, note: Option<String> },
    Refused { status: String, message: String },
}

/// Something the App must do after `Account::poll`.
#[derive(Debug, PartialEq)]
pub enum Effect {
    /// Signed in with this email: remember it in settings.
    SignedInAs(String),
    /// The session ended while the app was ready: stop any running macro.
    StopRun(String),
    ConfigsChanged,
    Note(String),
}

/// The UI's handle on the worker, with what the sign-in gate needs.
pub struct Account {
    tx: Sender<Cmd>,
    rx: Receiver<Evt>,
    pub phase: Phase,
    /// What the worker is doing, shown with a spinner ("Signing in…").
    pub busy: Option<String>,
    /// A message for the sign-in, create-account, forgot or key screens.
    pub message: Option<String>,
    /// The server's reply to "Send confirmation email".
    pub approval_reply: Option<String>,
    pub licence: Option<Licence>,
    /// The detection kit. Present only while signed in and ready.
    pub kit: Option<Arc<Kit>>,
}

/// Sign-in and licence checks. Off for now at the owner's request: the app
/// opens straight to the main screen with the detection kit built into the exe.
/// Set LOGIN_ON to true to turn the account, key and server checks back on.
/// A build made with GH_PERSONAL=1 (the owner's own copy) never asks for a key.
const LOGIN_ON: bool = false;
pub const PERSONAL_BUILD: bool = option_env!("GH_PERSONAL").is_some();
pub const LOGIN_REQUIRED: bool = LOGIN_ON && !PERSONAL_BUILD;

impl Account {
    /// True while the main app may be shown.
    pub fn is_ready(&self) -> bool {
        if !LOGIN_REQUIRED {
            return self.kit.is_some();
        }
        self.phase == Phase::Ready && self.kit.is_some()
    }

    fn send(&mut self, cmd: Cmd, busy: Option<&str>) {
        self.message = None;
        self.busy = busy.map(str::to_string);
        if self.tx.send(cmd).is_err() {
            self.busy = None;
            self.message = Some("The account service is not running. Restart the app.".to_string());
        }
    }

    pub fn sign_up(&mut self, email: String, password: String) {
        self.send(Cmd::SignUp { email, password }, Some("Creating your account…"));
    }

    pub fn sign_in(&mut self, email: String, password: String) {
        self.send(Cmd::SignIn { email, password }, Some("Signing in…"));
    }

    pub fn forgot_password(&mut self, email: String) {
        self.send(Cmd::ForgotPassword { email }, Some("Sending the reset email…"));
    }

    pub fn redeem(&mut self, key: String) {
        self.send(Cmd::Redeem { key }, Some("Checking your key…"));
    }

    pub fn send_approval(&mut self) {
        self.approval_reply = None;
        self.send(Cmd::SendApproval, Some("Sending the confirmation email…"));
    }

    pub fn retry(&mut self) {
        self.send(Cmd::Retry, Some("Checking your licence…"));
    }

    /// Signs out here at once; the worker ends the session in the background.
    pub fn sign_out(&mut self) {
        self.phase = Phase::SignedOut;
        self.licence = None;
        self.kit = None;
        self.approval_reply = None;
        self.send(Cmd::SignOut, None);
        self.message = None;
    }

    pub fn config_saved(&self, name: &str) {
        let _ = self.tx.send(Cmd::ConfigSaved { name: name.to_string() });
    }

    pub fn config_deleted(&self, name: &str) {
        let _ = self.tx.send(Cmd::ConfigDeleted { name: name.to_string() });
    }

    /// Takes everything the worker has said since the last call.
    pub fn poll(&mut self) -> Vec<Effect> {
        let mut effects = Vec::new();
        while let Ok(evt) = self.rx.try_recv() {
            match evt {
                Evt::Notice(text) => {
                    self.busy = None;
                    self.message = Some(text);
                }
                Evt::SignedIn(email) => {
                    self.busy = Some("Checking your licence…".to_string());
                    effects.push(Effect::SignedInAs(email));
                }
                Evt::AuthFailed(text) => {
                    self.busy = None;
                    self.phase = Phase::SignedOut;
                    self.message = Some(text);
                }
                Evt::Access(Outcome::Ready { licence, kit, note }) => {
                    self.busy = None;
                    self.message = None;
                    self.phase = Phase::Ready;
                    self.licence = Some(licence);
                    self.kit = Some(kit);
                    if let Some(n) = note {
                        effects.push(Effect::Note(n));
                    }
                }
                Evt::Access(Outcome::Refused { status, message }) => {
                    self.busy = None;
                    self.kit = None;
                    self.licence = None;
                    self.phase = match status.as_str() {
                        "no_license" => {
                            self.message = Some(message).filter(|m| !m.is_empty());
                            Phase::NeedKey
                        }
                        "banned" => Phase::Banned { message },
                        "signed_out" | "session_ended" => {
                            self.message = Some(message).filter(|m| !m.is_empty());
                            Phase::SignedOut
                        }
                        _ => Phase::Blocked { status, message },
                    };
                }
                Evt::Redeemed { ok, message } => {
                    self.busy = if ok { Some("Checking your licence…".to_string()) } else { None };
                    self.message = Some(message);
                }
                Evt::Approval(text) => {
                    self.busy = None;
                    self.approval_reply = Some(text);
                }
                Evt::Licence(l) => self.licence = Some(l),
                Evt::Ended(message) => {
                    self.busy = None;
                    if self.phase == Phase::Ready {
                        effects.push(Effect::StopRun(message.clone()));
                    }
                    self.phase = Phase::SignedOut;
                    self.licence = None;
                    self.kit = None;
                    self.approval_reply = None;
                    self.message = Some(message).filter(|m| !m.is_empty());
                }
                Evt::ConfigsChanged => effects.push(Effect::ConfigsChanged),
                Evt::ConfigNote(text) => effects.push(Effect::Note(text)),
            }
        }
        effects
    }
}

/// Starts the worker. `wake` is called after each event, so the UI repaints.
pub fn spawn(paths: Paths, wake: Arc<dyn Fn() + Send + Sync>) -> Account {
    let (cmd_tx, cmd_rx) = channel();
    let (evt_tx, evt_rx) = channel();
    let mut worker = Worker {
        sync: SyncState::load(&paths),
        key: licence::public_key(),
        paths,
        tx: evt_tx,
        wake,
        auth: None,
        session: None,
        heartbeat_due: None,
    };
    let spawned = std::thread::Builder::new().name("account".into()).spawn(move || worker.run(cmd_rx));
    let mut account = Account {
        tx: cmd_tx,
        rx: evt_rx,
        phase: Phase::SignedOut,
        busy: None,
        message: None,
        approval_reply: None,
        licence: None,
        kit: if LOGIN_REQUIRED { None } else { Some(Arc::new(Kit::bundled())) },
    };
    if !LOGIN_REQUIRED {
        log::info!("Sign-in is turned off in this build; using the built-in detection kit");
    }
    if let Err(e) = spawned {
        log::error!("Account service not started: {e}");
        account.message = Some("The account service could not start. Restart the app.".to_string());
    }
    account
}

/// The session the close handler should end: the access token and the session id.
/// Set while signed in, cleared when the session ends. Memory only.
static LIVE: Mutex<Option<(String, String, Vec<u8>)>> = Mutex::new(None);

/// Ends the session on the server, if there is one. Called on close and from
/// the panic hook. Best effort, and it never blocks for long.
pub fn logout_now() {
    let live = match LIVE.lock() {
        Ok(mut g) => g.take(),
        Err(p) => p.into_inner().take(),
    };
    if let Some((access, session, secret)) = live {
        log::info!("Signing out on close");
        server::logout_session(&access, &session, Some(&secret));
    }
}

struct Auth {
    access: String,
    refresh: String,
    /// When the access token should be renewed.
    refresh_at: Instant,
}

struct Session {
    id: String,
    hwid: String,
    /// Unix seconds when the current ticket ends.
    ticket_exp: i64,
    /// Signs the session actions. Memory only; wiped with the session.
    secret: Vec<u8>,
}

/// A config as the server lists it. A deleted config is a tombstone: `deleted`
/// is set, `data` is empty, and `updated_at` is the time of the delete.
#[derive(Clone, Debug)]
struct Remote {
    name: String,
    data: Value,
    updated_at: String,
    deleted: bool,
}

/// Why a call to the server did not give a usable answer.
enum CallErr {
    Offline,
    /// The session was ended while getting a token (already reported to the UI).
    Ended,
    Failed(String),
}

enum PutResult {
    Saved,
    Conflict,
    Queued(String),
}

struct Worker {
    paths: Paths,
    tx: Sender<Evt>,
    wake: Arc<dyn Fn() + Send + Sync>,
    key: Result<VerifyingKey, String>,
    auth: Option<Auth>,
    session: Option<Session>,
    sync: SyncState,
    heartbeat_due: Option<Instant>,
}

impl Worker {
    fn emit(&self, evt: Evt) {
        let _ = self.tx.send(evt);
        (self.wake)();
    }

    fn run(&mut self, rx: Receiver<Cmd>) {
        loop {
            let wait = self.next_wake();
            match rx.recv_timeout(wait) {
                Err(RecvTimeoutError::Disconnected) => break,
                Ok(cmd) => self.handle(cmd),
                Err(RecvTimeoutError::Timeout) => self.on_timer(),
            }
        }
    }

    /// The next time the worker has something to do on its own.
    fn next_wake(&self) -> Duration {
        let now = Instant::now();
        let mut due = now + Duration::from_secs(3600);
        if self.session.is_some() {
            if let Some(h) = self.heartbeat_due {
                due = due.min(h);
            }
        }
        if let Some(a) = &self.auth {
            due = due.min(a.refresh_at);
        }
        due.saturating_duration_since(now)
    }

    fn on_timer(&mut self) {
        let now = Instant::now();
        if let Some(s) = &self.session {
            if unix_now() >= s.ticket_exp {
                self.end_session("Your licence check ran out. Sign in again.");
                return;
            }
        }
        if self.session.is_some() && self.heartbeat_due.is_some_and(|h| now >= h) {
            self.heartbeat();
        }
        if self.auth.as_ref().is_some_and(|a| now >= a.refresh_at) {
            let _ = self.ensure_fresh();
        }
    }

    fn handle(&mut self, cmd: Cmd) {
        match cmd {
            Cmd::SignUp { email, password } => self.sign_up(&email, &password),
            Cmd::SignIn { email, password } => self.sign_in(&email, &password),
            Cmd::ForgotPassword { email } => self.forgot_password(&email),
            Cmd::Redeem { key } => self.redeem(&key),
            Cmd::SendApproval => self.send_approval(),
            Cmd::Retry => self.login(),
            Cmd::SignOut => self.sign_out(),
            Cmd::ConfigSaved { name } => self.config_saved(&name),
            Cmd::ConfigDeleted { name } => self.config_deleted(&name),
        }
    }

    // ----- sign-in and account -------------------------------------------

    fn sign_up(&mut self, email: &str, password: &str) {
        log::info!("Create account for {}", mask_email(email));
        match server::sign_up(email, password) {
            Ok(()) => {
                log::info!("Account created; waiting for the email link");
                self.emit(Evt::Notice("Check your email to confirm your account, then sign in.".to_string()));
            }
            Err(e) => {
                log::warn!("Create account failed: {}", error_class(&e));
                self.emit(Evt::AuthFailed(friendly(&e)));
            }
        }
    }

    fn sign_in(&mut self, email: &str, password: &str) {
        log::info!("Sign-in for {}", mask_email(email));
        match server::sign_in(email, password) {
            Ok(t) => {
                self.set_tokens(t);
                self.emit(Evt::SignedIn(email.to_string()));
                self.login();
            }
            Err(e) => {
                log::warn!("Sign-in failed: {}", error_class(&e));
                self.emit(Evt::AuthFailed(friendly(&e)));
            }
        }
    }

    fn forgot_password(&mut self, email: &str) {
        log::info!("Password reset asked for {}", mask_email(email));
        match server::forgot_password(email) {
            Ok(()) => self.emit(Evt::Notice("If an account exists for that email, a reset link is on its way.".to_string())),
            Err(e) => self.emit(Evt::AuthFailed(friendly(&e))),
        }
    }

    fn redeem(&mut self, key: &str) {
        log::info!("Key redeem {}", mask_key(key));
        let access = match self.ensure_fresh() {
            Ok(a) => a,
            Err(CallErr::Ended) => return,
            Err(_) => {
                self.emit(Evt::Redeemed { ok: false, message: OFFLINE_TEXT.to_string() });
                return;
            }
        };
        let hwid = match hwid::hwid() {
            Ok(h) => h,
            Err(e) => return self.emit(Evt::Redeemed { ok: false, message: e }),
        };
        match server::redeem_key(&access, key, &hwid) {
            Ok((ok, message)) => {
                log::info!("Key redeem result: {}", if ok { "accepted" } else { "refused" });
                self.emit(Evt::Redeemed { ok, message });
                if ok {
                    self.login();
                }
            }
            Err(e) => {
                let message = if e == OFFLINE { OFFLINE_TEXT.to_string() } else { e };
                log::warn!("Key redeem failed: {message}");
                self.emit(Evt::Redeemed { ok: false, message });
            }
        }
    }

    fn send_approval(&mut self) {
        let access = match self.ensure_fresh() {
            Ok(a) => a,
            Err(CallErr::Ended) => return,
            Err(_) => return self.emit(Evt::Approval(OFFLINE_TEXT.to_string())),
        };
        let text = match hwid::hwid() {
            Ok(h) => match server::send_approval(&access, &h) {
                Ok(msg) => msg,
                Err(e) if e == OFFLINE => OFFLINE_TEXT.to_string(),
                Err(e) => e,
            },
            Err(e) => e,
        };
        log::info!("Confirmation email requested");
        self.emit(Evt::Approval(text));
    }

    fn sign_out(&mut self) {
        log::info!("Signing out");
        if let (Some(s), Some(a)) = (&self.session, &self.auth) {
            server::logout_session(&a.access, &s.id, Some(&s.secret));
        }
        if let Some(a) = &self.auth {
            server::sign_out_account(&a.access, Duration::from_secs(4));
        }
        self.forget();
        self.emit(Evt::Ended(String::new()));
    }

    // ----- login, heartbeat and the ticket -------------------------------

    /// Asks for a session on this PC and acts on the answer.
    fn login(&mut self) {
        let hwid = match hwid::hwid() {
            Ok(h) => h,
            Err(e) => return self.refuse("error", &e),
        };
        let nonce = match server::new_nonce() {
            Ok(n) => n,
            Err(e) => return self.refuse("error", &e),
        };
        let body = json!({"action": "login", "hwid": hwid, "nonce": nonce});
        let reply = match self.call(&body) {
            Ok(v) => v,
            Err(CallErr::Ended) => return,
            Err(CallErr::Offline) => return self.refuse("offline", OFFLINE_TEXT),
            Err(CallErr::Failed(m)) => return self.refuse("error", &m),
        };
        let status = str_field(&reply, "status").unwrap_or("error");
        log::info!("Login: {status}");
        if status != "ok" {
            let message = str_field(&reply, "message").unwrap_or("The licence server could not be reached. Try again.");
            return self.refuse(status, message);
        }
        self.accept(&reply, &hwid, &nonce);
    }

    /// Checks the login reply, then sets up the session, the kit and the configs.
    fn accept(&mut self, reply: &Value, hwid: &str, nonce: &str) {
        let (Some(sid), Some(ticket)) = (str_field(reply, "session"), str_field(reply, "ticket")) else {
            return self.refuse("error", "The licence server sent an incomplete answer. Try again.");
        };
        let sid = sid.to_string();
        let sid = sid.as_str();
        let Some(secret) = str_field(reply, "session_secret").and_then(parse_secret) else {
            return self.refuse_and_logout(sid, &[], "error", "The licence server sent an incomplete answer. Try again.");
        };
        let key = match &self.key {
            Ok(k) => k.clone(),
            Err(e) => {
                log::error!("Ticket key unusable: {e}");
                return self.refuse_and_logout(sid, &secret, "error", "The licence check could not run on this app. Update the app.");
            }
        };
        let claims = match licence::verify(ticket, &key, unix_now(), &Expect { nonce, hwid, sid }) {
            Ok(t) => t,
            Err(e) => {
                log::warn!("Ticket refused: {e:?}");
                return self.refuse_and_logout(sid, &secret, "error", e.text());
            }
        };
        let kit = match reply.get("kit") {
            Some(k) => {
                let version = k.get("version").and_then(Value::as_u64).unwrap_or(0) as u32;
                let data = k.get("data").cloned().unwrap_or(Value::Null);
                match Kit::from_json(version, &data) {
                    Ok(kit) => Arc::new(kit),
                    Err(e) => {
                        log::error!("Detection kit refused: {e}");
                        let msg = format!("The detection kit could not be loaded ({e}). Try again.");
                        return self.refuse_and_logout(sid, &secret, "error", &msg);
                    }
                }
            }
            None => return self.refuse_and_logout(sid, &secret, "error", "The detection kit is missing. Try again."),
        };
        self.session = Some(Session { id: sid.to_string(), hwid: hwid.to_string(), ticket_exp: claims.exp, secret });
        self.heartbeat_due = Some(Instant::now() + HEARTBEAT_EVERY);
        self.publish_live();
        let remote = parse_remote(reply);
        let note = self.sync_configs(&remote);
        log::info!("Signed in: licence {}", claims.tier);
        self.emit(Evt::Access(Outcome::Ready {
            licence: Licence { tier: claims.tier, lic_exp: claims.lic_exp },
            kit,
            note,
        }));
    }

    /// Renews the ticket. Any answer other than a good ticket ends the session.
    fn heartbeat(&mut self) {
        let Some((sid, hwid)) = self.session.as_ref().map(|s| (s.id.clone(), s.hwid.clone())) else {
            return;
        };
        let nonce = match server::new_nonce() {
            Ok(n) => n,
            Err(_) => return,
        };
        let body = json!({"action": "heartbeat", "hwid": hwid, "session": sid, "nonce": nonce});
        match self.call(&body) {
            Err(CallErr::Ended) => {}
            Err(CallErr::Offline) | Err(CallErr::Failed(_)) => {
                log::warn!("Heartbeat did not reach the server; trying again soon");
                self.heartbeat_due = Some(Instant::now() + RETRY_HEARTBEAT);
            }
            Ok(reply) => {
                let status = str_field(&reply, "status").unwrap_or("error").to_string();
                if status != "ok" {
                    log::warn!("Heartbeat: {status}");
                    let message = str_field(&reply, "message").unwrap_or("Your session has ended. Sign in again.").to_string();
                    return self.end_session(&message);
                }
                let Some(ticket) = str_field(&reply, "ticket") else {
                    return self.end_session("Your licence check could not be read. Sign in again.");
                };
                let key = match &self.key {
                    Ok(k) => k.clone(),
                    Err(_) => return self.end_session("The licence check could not run. Update the app."),
                };
                match licence::verify(ticket, &key, unix_now(), &Expect { nonce: &nonce, hwid: &hwid, sid: &sid }) {
                    Ok(t) => {
                        log::info!("Heartbeat ok");
                        if let Some(s) = self.session.as_mut() {
                            s.ticket_exp = t.exp;
                        }
                        self.heartbeat_due = Some(Instant::now() + HEARTBEAT_EVERY);
                        self.emit(Evt::Licence(Licence { tier: t.tier, lic_exp: t.lic_exp }));
                    }
                    Err(e) => {
                        log::warn!("Heartbeat ticket refused: {e:?}");
                        self.end_session(e.text());
                    }
                }
            }
        }
    }

    fn refuse(&self, status: &str, message: &str) {
        self.emit(Evt::Access(Outcome::Refused { status: status.to_string(), message: message.to_string() }));
    }

    /// Refuses a login and ends its session on the server (a ticket that did not check out).
    fn refuse_and_logout(&mut self, sid: &str, secret: &[u8], status: &str, message: &str) {
        if let Some(a) = &self.auth {
            server::logout_session(&a.access, sid, Some(secret));
        }
        self.forget();
        self.refuse(status, message);
    }

    /// The session is over here: drop the tokens and the session, and tell the UI why.
    fn end_session(&mut self, message: &str) {
        log::warn!("Signed out: session ended");
        self.forget();
        self.emit(Evt::Ended(message.to_string()));
    }

    /// Drops every secret this worker holds.
    fn forget(&mut self) {
        self.auth = None;
        self.session = None;
        self.heartbeat_due = None;
        self.publish_live();
    }

    fn set_tokens(&mut self, t: Tokens) {
        self.auth = Some(Auth {
            access: t.access,
            refresh: t.refresh,
            refresh_at: Instant::now() + licence::refresh_after(t.expires_in),
        });
        self.publish_live();
    }

    /// Keeps the close handler's copy of the access token and session id current.
    fn publish_live(&self) {
        let live = match (&self.auth, &self.session) {
            (Some(a), Some(s)) => Some((a.access.clone(), s.id.clone(), s.secret.clone())),
            _ => None,
        };
        match LIVE.lock() {
            Ok(mut g) => *g = live,
            Err(p) => *p.into_inner() = live,
        }
    }

    /// A valid access token, renewed first when it is due.
    fn ensure_fresh(&mut self) -> Result<String, CallErr> {
        let Some(auth) = &self.auth else {
            return Err(CallErr::Failed("Sign in first.".to_string()));
        };
        if Instant::now() < auth.refresh_at {
            return Ok(auth.access.clone());
        }
        let refresh = auth.refresh.clone();
        match server::refresh(&refresh) {
            Ok(t) => {
                log::info!("Access token renewed");
                self.set_tokens(t);
                Ok(self.auth.as_ref().map(|a| a.access.clone()).unwrap_or_default())
            }
            Err(e) if e == OFFLINE => Err(CallErr::Offline),
            Err(e) => {
                log::warn!("Token renewal refused: {}", error_class(&e));
                // The sign-in itself has ended; the session goes with it.
                self.end_session("Your sign-in has expired. Sign in again.");
                Err(CallErr::Ended)
            }
        }
    }

    /// One call to the `access` function, with the token renewed first. Session
    /// actions are signed with the session secret; the server picks by action.
    fn call(&mut self, body: &Value) -> Result<Value, CallErr> {
        let token = self.ensure_fresh()?;
        let secret = self.session.as_ref().map(|s| s.secret.clone());
        match server::access_json(&token, body, secret.as_deref(), CALL) {
            Ok(v) => Ok(v),
            Err(e) if e == OFFLINE => Err(CallErr::Offline),
            Err(e) => Err(CallErr::Failed(e)),
        }
    }

    // ----- online configs -----------------------------------------------

    fn ids(&self) -> Option<(String, String)> {
        self.session.as_ref().map(|s| (s.hwid.clone(), s.id.clone()))
    }

    fn fetch_remote(&mut self) -> Result<Vec<Remote>, CallErr> {
        let Some((hwid, sid)) = self.ids() else {
            return Err(CallErr::Offline);
        };
        let reply = self.call(&json!({"action": "configs_get", "hwid": hwid, "session": sid}))?;
        Ok(parse_remote(&reply))
    }

    /// Uploads this PC's copy of `name`. `base` is the server time it was last synced at.
    fn put(&mut self, name: &str, base: Option<String>) -> PutResult {
        let Some((hwid, sid)) = self.ids() else {
            return PutResult::Queued("No connection.".to_string());
        };
        let local = match config::load_config(&self.paths, name) {
            Ok(c) => c,
            Err(e) => return PutResult::Queued(e),
        };
        let data = serde_json::to_value(&local).unwrap_or(Value::Null);
        let body = json!({"action": "config_put", "hwid": hwid, "session": sid, "name": name, "data": data, "base": base});
        let reply = match self.call(&body) {
            Ok(v) => v,
            Err(CallErr::Offline) => return PutResult::Queued(OFFLINE_TEXT.to_string()),
            Err(CallErr::Ended) => return PutResult::Queued("Signed out.".to_string()),
            Err(CallErr::Failed(m)) => return PutResult::Queued(m),
        };
        if reply.get("conflict").and_then(Value::as_bool) == Some(true) {
            return PutResult::Conflict;
        }
        if reply.get("ok").and_then(Value::as_bool) != Some(true) {
            let msg = str_field(&reply, "message").unwrap_or("The server did not keep the config.").to_string();
            return PutResult::Queued(msg);
        }
        // The new server time for this config: from the reply, else from a fresh list.
        let stamp = match str_field(&reply, "updated_at") {
            Some(t) => Some(t.to_string()),
            None => self
                .fetch_remote()
                .ok()
                .and_then(|list| list.into_iter().find(|r| r.name == name && !r.deleted).map(|r| r.updated_at)),
        };
        match stamp {
            Some(t) => {
                let e = self.sync.entry(name);
                e.base = Some(t);
                e.dirty = false;
                PutResult::Saved
            }
            None => PutResult::Queued("The server did not say when it saved.".to_string()),
        }
    }

    fn remote_delete(&mut self, name: &str) -> Result<(), CallErr> {
        let Some((hwid, sid)) = self.ids() else {
            return Err(CallErr::Offline);
        };
        let reply = self.call(&json!({"action": "config_delete", "hwid": hwid, "session": sid, "name": name}))?;
        if reply.get("ok").and_then(Value::as_bool) == Some(false) {
            return Err(CallErr::Failed(str_field(&reply, "message").unwrap_or("not deleted").to_string()));
        }
        Ok(())
    }

    fn config_saved(&mut self, name: &str) {
        if self.session.is_none() {
            self.sync.entry(name).dirty = true;
            self.save_sync();
            self.emit(Evt::ConfigNote(format!("\"{name}\" is saved on this PC. It goes online at your next sign-in.")));
            return;
        }
        let base = self.sync.configs.get(name).and_then(|e| e.base.clone());
        let mut changed = false;
        match self.put(name, base) {
            PutResult::Saved => {}
            PutResult::Queued(reason) => {
                self.sync.entry(name).dirty = true;
                let text = if reason == OFFLINE_TEXT {
                    format!("No connection. \"{name}\" is saved on this PC and goes online at your next sign-in.")
                } else {
                    format!("\"{name}\" is saved on this PC only: {reason}")
                };
                self.emit(Evt::ConfigNote(text));
            }
            PutResult::Conflict => {
                changed = true;
                match self.fetch_remote() {
                    Ok(list) => {
                        if let Some(server) = list.into_iter().find(|r| r.name == name) {
                            let note = if server.deleted {
                                self.keep_after_delete(name, &server.updated_at)
                            } else {
                                self.keep_both(name, &server)
                            };
                            self.emit(Evt::ConfigNote(note));
                        } else {
                            self.sync.entry(name).dirty = true;
                        }
                    }
                    Err(_) => {
                        self.sync.entry(name).dirty = true;
                        self.emit(Evt::ConfigNote(format!("\"{name}\" changed on another PC. It will sync at your next sign-in.")));
                    }
                }
            }
        }
        self.save_sync();
        if changed {
            self.emit(Evt::ConfigsChanged);
        }
    }

    fn config_deleted(&mut self, name: &str) {
        if self.session.is_some() {
            match self.remote_delete(name) {
                Ok(()) => {
                    self.sync.configs.remove(name);
                }
                Err(_) => {
                    self.sync.entry(name).pending_delete = true;
                    self.emit(Evt::ConfigNote(format!("\"{name}\" is deleted here. It is deleted online at your next sign-in.")));
                }
            }
        } else {
            self.sync.entry(name).pending_delete = true;
            self.emit(Evt::ConfigNote(format!("\"{name}\" is deleted here. It is deleted online at your next sign-in.")));
        }
        self.save_sync();
    }

    /// Uploads this PC's copy of a config the server has deleted, which re-creates
    /// it online. Returns true when it was saved; otherwise the copy stays marked
    /// as changed and goes up at the next sign-in.
    fn reupload_after_delete(&mut self, name: &str, deleted_at: &str) -> bool {
        self.sync.entry(name).dirty = true;
        matches!(self.put(name, Some(deleted_at.to_string())), PutResult::Saved)
    }

    /// Applies a server delete (a tombstone) to this PC's copy of a config.
    fn apply_tombstone(&mut self, r: &Remote, notes: &mut Vec<String>, changed: &mut bool) {
        let name = r.name.as_str();
        let entry = self.sync.configs.get(name).cloned();
        if entry.as_ref().is_some_and(|e| e.pending_delete) {
            // Also deleted here, and that delete is already done on the server.
            self.sync.configs.remove(name);
            return;
        }
        let local_exists = self.paths.config_file(name).exists();
        match configsync::decide_tombstone(local_exists, entry.as_ref(), &r.updated_at) {
            Tombstone::Nothing => {
                self.sync.configs.remove(name);
            }
            Tombstone::Remove => {
                let stamp = chrono::Local::now().format("%Y%m%d-%H%M%S").to_string();
                match configsync::move_to_backup(&self.paths, name, &stamp) {
                    Ok(_) => {
                        self.sync.configs.remove(name);
                        *changed = true;
                        log::info!("A config deleted on another PC was removed here (backup kept)");
                        notes.push(format!(
                            "'{name}' was deleted on another PC, so it was removed here too (a backup is in the configs folder)."
                        ));
                    }
                    Err(e) => {
                        log::error!("Config not removed after a delete on another PC: {e}");
                        notes.push(format!(
                            "'{name}' was deleted on another PC, but it could not be removed here ({e}). This PC's copy is kept."
                        ));
                    }
                }
            }
            Tombstone::KeepNew | Tombstone::KeepUnchanged => {
                // New work on this PC, or nothing changed since the last sync: the
                // upload brings the config back online.
                let _ = self.reupload_after_delete(name, &r.updated_at);
            }
            Tombstone::KeepEdited => {
                let uploaded = self.reupload_after_delete(name, &r.updated_at);
                notes.push(edited_note(name, uploaded));
            }
        }
    }

    /// A config deleted on another PC while this PC had changed it: this PC's copy
    /// is kept and uploaded again. Returns the plain-words note.
    fn keep_after_delete(&mut self, name: &str, deleted_at: &str) -> String {
        let uploaded = self.reupload_after_delete(name, deleted_at);
        edited_note(name, uploaded)
    }

    /// Keeps the server's copy under `name` and this PC's copy under a conflict name,
    /// then uploads this PC's copy as a new config. Returns the plain-words note.
    fn keep_both(&mut self, name: &str, server: &Remote) -> String {
        let Ok(server_cfg) = serde_json::from_value::<NamedConfig>(server.data.clone()) else {
            log::warn!("A server config could not be read; keeping this PC's copy");
            return format!("\"{name}\" could not be read from the server. This PC's copy is kept.");
        };
        let local = config::load_config(&self.paths, name).ok();
        let kept = configsync::conflict_name(name, |c| {
            self.paths.config_file(c).exists() || self.sync.configs.contains_key(c)
        });
        if let Some(local) = &local {
            if let Err(e) = config::save_config(&self.paths, &kept, local) {
                log::error!("Conflict copy not saved: {e}");
            }
        }
        if let Err(e) = config::save_config(&self.paths, name, &server_cfg) {
            log::error!("Server copy not saved: {e}");
        }
        {
            let e = self.sync.entry(name);
            e.base = Some(server.updated_at.clone());
            e.dirty = false;
        }
        self.sync.entry(&kept).dirty = true;
        log::info!("Config conflict: a copy was kept on this PC");
        let uploaded = matches!(self.put(&kept, None), PutResult::Saved);
        self.emit(Evt::ConfigsChanged);
        if uploaded {
            format!(
                "\"{name}\" was changed on another PC. The online copy is kept as \"{name}\", and this PC's version is saved as \"{kept}\"."
            )
        } else {
            format!(
                "\"{name}\" was changed on another PC. The online copy is kept as \"{name}\", and this PC's version is saved as \"{kept}\" and goes online at your next sign-in."
            )
        }
    }

    /// Brings this PC's configs and the server's into step after a login.
    /// Returns a plain-words note when something needs the user to know.
    fn sync_configs(&mut self, remote: &[Remote]) -> Option<String> {
        let mut notes: Vec<String> = Vec::new();
        let mut changed = false;

        // Deletes made on this PC while it was offline.
        let pending: Vec<String> = self.sync.configs.iter().filter(|(_, e)| e.pending_delete).map(|(n, _)| n.clone()).collect();
        for name in pending {
            if self.remote_delete(&name).is_ok() {
                self.sync.configs.remove(&name);
            } else {
                log::warn!("An online delete is still waiting");
            }
        }

        // Every config the server has.
        let mut server_names = HashSet::new();
        for r in remote {
            server_names.insert(r.name.clone());
            if !configsync::usable_name(&r.name) {
                log::warn!("A server config with an unusable name was skipped");
                continue;
            }
            if r.deleted {
                self.apply_tombstone(r, &mut notes, &mut changed);
                continue;
            }
            let Ok(server_cfg) = serde_json::from_value::<NamedConfig>(r.data.clone()) else {
                log::warn!("A server config could not be read and was skipped");
                continue;
            };
            let entry = self.sync.configs.get(&r.name).cloned();
            if entry.as_ref().is_some_and(|e| e.pending_delete) {
                continue;
            }
            let local = configsync::local_state(&self.paths, &r.name, &server_cfg);
            match configsync::decide(local, entry.as_ref(), &r.updated_at) {
                Decision::TakeServer => {
                    if local != Local::Same {
                        if let Err(e) = config::save_config(&self.paths, &r.name, &server_cfg) {
                            log::error!("Config not written: {e}");
                            continue;
                        }
                        changed = true;
                    }
                    let e = self.sync.entry(&r.name);
                    e.base = Some(r.updated_at.clone());
                    e.dirty = false;
                }
                Decision::UploadLocal => {
                    let _ = self.put(&r.name, Some(r.updated_at.clone()));
                }
                Decision::Conflict => {
                    changed = true;
                    notes.push(self.keep_both(&r.name, r));
                }
            }
        }

        // Configs only on this PC go up once.
        for name in config::list_configs(&self.paths) {
            if server_names.contains(&name) || !configsync::usable_name(&name) {
                continue;
            }
            if self.sync.configs.get(&name).is_some_and(|e| e.pending_delete) {
                continue;
            }
            if let PutResult::Saved = self.put(&name, None) {
                log::info!("Uploaded a config that was only on this PC");
            }
        }

        self.save_sync();
        if changed {
            self.emit(Evt::ConfigsChanged);
        }
        (!notes.is_empty()).then(|| notes.join(" "))
    }

    fn save_sync(&self) {
        if let Err(e) = self.sync.save(&self.paths) {
            log::error!("Online config record not saved: {e}");
        }
    }
}

// ----- helpers -----------------------------------------------------------

pub fn unix_now() -> i64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs() as i64).unwrap_or(0)
}

/// The session secret from a login reply: 64 hex characters, 32 bytes.
fn parse_secret(hex: &str) -> Option<Vec<u8>> {
    if hex.len() != 64 || !hex.is_ascii() {
        return None;
    }
    (0..32).map(|i| u8::from_str_radix(&hex[2 * i..2 * i + 2], 16).ok()).collect()
}

fn str_field<'a>(v: &'a Value, key: &str) -> Option<&'a str> {
    v.get(key).and_then(Value::as_str)
}

fn parse_remote(v: &Value) -> Vec<Remote> {
    v.get("configs")
        .and_then(Value::as_array)
        .map(|list| {
            list.iter()
                .filter_map(|c| {
                    let name = str_field(c, "name")?.to_string();
                    let updated_at = match c.get("updated_at") {
                        Some(Value::String(s)) => s.clone(),
                        Some(other) => other.to_string(),
                        None => String::new(),
                    };
                    let deleted = c.get("deleted").and_then(Value::as_bool) == Some(true);
                    Some(Remote { name, data: c.get("data").cloned().unwrap_or(Value::Null), updated_at, deleted })
                })
                .collect()
        })
        .unwrap_or_default()
}

/// The note for a config that another PC deleted but this PC had changed.
fn edited_note(name: &str, uploaded: bool) -> String {
    let tail = if uploaded { "" } else { " It goes online at your next sign-in." };
    format!(
        "'{name}' was deleted on another PC, but it was changed here after the last sync, so this PC's copy is kept and uploaded again.{tail}"
    )
}

/// The sign-in message in plain words. Unknown server text is passed through.
fn friendly(e: &str) -> String {
    match e {
        OFFLINE => OFFLINE_TEXT.to_string(),
        "Invalid login credentials" => "That email and password don't match. Check them and try again.".to_string(),
        "Email not confirmed" => "Check your email to confirm your account, then sign in.".to_string(),
        other => other.to_string(),
    }
}

/// A short label for a failure, for the log (never the message itself, which can name the account).
fn error_class(e: &str) -> &'static str {
    if e == OFFLINE {
        "no connection"
    } else if e.contains("Invalid login") {
        "wrong email or password"
    } else {
        "server refused"
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_session_secret_must_be_64_hex_characters() {
        let secret = parse_secret(&"ab".repeat(32)).expect("32 bytes");
        assert_eq!(secret, vec![0xab; 32]);
        assert!(parse_secret(&"ab".repeat(31)).is_none());
        assert!(parse_secret(&"zz".repeat(32)).is_none());
    }

    #[test]
    fn remote_configs_parse_and_keep_their_stamps() {
        let reply = json!({"configs": [
            {"name": "Main farm", "data": {"route": {"segments": []}}, "updated_at": "2026-12-03T10:00:00Z"},
            {"name": "No stamp", "data": {}},
            {"data": {}}
        ]});
        let list = parse_remote(&reply);
        assert_eq!(list.len(), 2, "a config without a name is dropped");
        assert_eq!(list[0].updated_at, "2026-12-03T10:00:00Z");
        assert_eq!(list[1].updated_at, "");
        assert!(parse_remote(&json!({})).is_empty());
    }

    #[test]
    fn a_server_delete_arrives_as_a_tombstone_in_the_list() {
        let reply = json!({"configs": [
            {"name": "Gone farm", "deleted": true, "updated_at": "2026-12-03T11:00:00Z"},
            {"name": "Main farm", "data": {"route": {"segments": []}}, "updated_at": "2026-12-03T10:00:00Z"}
        ]});
        let list = parse_remote(&reply);
        assert_eq!(list.len(), 2, "a tombstone stays in the list so this PC can act on it");
        assert!(list[0].deleted);
        assert_eq!(list[0].updated_at, "2026-12-03T11:00:00Z");
        assert!(list[0].data.is_null());
        assert!(!list[1].deleted);
    }

    #[test]
    fn sign_in_messages_are_plain_and_never_show_a_token() {
        assert_eq!(friendly(OFFLINE), OFFLINE_TEXT);
        assert!(friendly("Invalid login credentials").starts_with("That email and password don't match"));
        assert_eq!(friendly("Some new server text"), "Some new server text");
        assert_eq!(error_class("Invalid login credentials"), "wrong email or password");
    }

    #[test]
    fn a_fresh_account_starts_signed_out_and_not_ready() {
        let (tx, _rx) = channel();
        let (_etx, erx) = channel();
        let account = Account {
            tx,
            rx: erx,
            phase: Phase::SignedOut,
            busy: None,
            message: None,
            approval_reply: None,
            licence: None,
            kit: None,
        };
        assert!(!account.is_ready());
    }

    /// A sync worker with no session: uploads queue up, so nothing goes to the network.
    fn offline_worker(tag: &str) -> Worker {
        let (tx, _rx) = channel();
        Worker {
            paths: Paths::new(config::test_dir(tag)),
            tx,
            wake: Arc::new(|| {}),
            key: Err("no key in tests".to_string()),
            auth: None,
            session: None,
            sync: SyncState::default(),
            heartbeat_due: None,
        }
    }

    fn tombstone(name: &str, at: &str) -> Remote {
        Remote { name: name.to_string(), data: Value::Null, updated_at: at.to_string(), deleted: true }
    }

    #[test]
    fn a_config_deleted_on_another_pc_is_removed_here_with_a_backup_and_not_uploaded() {
        let mut w = offline_worker("sync-tomb-remove");
        config::save_config(&w.paths, "Main farm", &NamedConfig::default()).unwrap();
        w.sync.entry("Main farm").base = Some("2026-12-03T10:00:00Z".into());
        let note = w.sync_configs(&[tombstone("Main farm", "2026-12-03T11:00:00Z")]);
        assert!(!w.paths.config_file("Main farm").exists(), "the live copy is removed");
        assert!(config::list_configs(&w.paths).is_empty());
        let backups: Vec<_> = std::fs::read_dir(w.paths.configs_dir().join(configsync::BACKUP_DIR)).unwrap().collect();
        assert_eq!(backups.len(), 1, "one backup kept");
        assert_eq!(
            note.as_deref(),
            Some("'Main farm' was deleted on another PC, so it was removed here too (a backup is in the configs folder).")
        );
        assert!(!w.sync.configs.contains_key("Main farm"), "the sync record forgets it");
        assert!(w.sync.configs.get("Main farm").is_none_or(|e| !e.dirty), "nothing queued to upload");
    }

    #[test]
    fn a_config_made_here_is_kept_and_queued_when_the_server_only_has_a_delete() {
        let mut w = offline_worker("sync-tomb-new");
        config::save_config(&w.paths, "Made here", &NamedConfig::default()).unwrap();
        let note = w.sync_configs(&[tombstone("Made here", "2026-12-03T11:00:00Z")]);
        assert!(w.paths.config_file("Made here").exists(), "new work is kept");
        assert_eq!(note, None, "no message for new work");
        assert!(w.sync.configs["Made here"].dirty, "queued to upload (no connection in this test)");
    }

    #[test]
    fn a_config_changed_here_after_the_last_sync_is_kept_and_queued_when_deleted_elsewhere() {
        let mut w = offline_worker("sync-tomb-edited");
        config::save_config(&w.paths, "Main farm", &NamedConfig::default()).unwrap();
        {
            let e = w.sync.entry("Main farm");
            e.base = Some("2026-12-03T10:00:00Z".into());
            e.dirty = true;
        }
        let note = w.sync_configs(&[tombstone("Main farm", "2026-12-03T11:00:00Z")]);
        assert!(w.paths.config_file("Main farm").exists(), "the edit is kept");
        let note = note.expect("the user is told");
        assert!(note.contains("'Main farm' was deleted on another PC"), "{note}");
        assert!(note.contains("changed here after the last sync"), "{note}");
        assert!(w.sync.configs["Main farm"].dirty, "uploaded again when the server is reachable");
    }
}
