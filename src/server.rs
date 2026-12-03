//! The calls to the Greenhouse licence server (Supabase). The contract is in
//! docs/notes/Licensing.md. Every call sends the publishable key in `apikey`.
//!
//! Calls to the `access` and `send-approval` functions are signed. Each
//! request carries `x-gh-ts` (unix seconds), `x-gh-nonce` (32 hex characters)
//! and `x-gh-sig`, an HMAC-SHA256 over
//! `ts + "\n" + nonce + "\n" + action + "\n" + sha256_hex(exact body bytes)`.
//! `login`, `redeem` and `send_approval` are signed with the app key (from the
//! build, see appkey.rs). The session actions are signed with the session secret
//! that the login reply carries. Nothing here logs a token, a password, a ticket,
//! a session id, a secret or a key.
use std::time::Duration;

use hmac::{Hmac, Mac};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};

use crate::appkey;

pub const API_BASE: &str = "https://glynhonmifzclobexwis.supabase.co";
/// Publishable key: safe to ship in the app (see Licensing.md).
pub const PUBLISHABLE_KEY: &str = "sb_publishable_ZNcaaCyAPtuVUJWUl5T-6w_c8L4Sz8M";

const CALL_TIMEOUT: Duration = Duration::from_secs(20);
/// Used at sign-out and on close, where waiting long helps nobody.
const QUICK_TIMEOUT: Duration = Duration::from_secs(4);

/// A call that did not reach the server (no network, DNS, timeout).
pub const OFFLINE: &str = "offline";
/// Shown on the sign-in screen when the build has no app key.
pub const NO_APP_KEY: &str = "This build has no server key, so it can't connect. Install the official build.";

/// Tokens from a password sign-in or a refresh.
#[derive(Clone, Debug, PartialEq)]
pub struct Tokens {
    pub access: String,
    pub refresh: String,
    pub expires_in: u64,
}

/// Which key signs a request: the app key, or the secret of the live session.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum KeyKind {
    App,
    Session,
}

/// The key that signs an `access` action. Session actions use the session secret.
pub fn key_kind(action: &str) -> KeyKind {
    match action {
        "heartbeat" | "logout" | "configs_get" | "config_put" | "config_delete" => KeyKind::Session,
        _ => KeyKind::App,
    }
}

/// True when this build can sign requests (it was built with GH_APP_KEY).
pub fn has_app_key() -> bool {
    appkey::app_key().is_some()
}

/// The HMAC key bytes for an action. Errors when the key it needs is missing.
fn key_bytes(action: &str, session_secret: Option<&[u8]>) -> Result<Vec<u8>, String> {
    match key_kind(action) {
        KeyKind::App => appkey::app_key().map(|k| k.to_vec()).ok_or_else(|| NO_APP_KEY.to_string()),
        KeyKind::Session => session_secret.map(<[u8]>::to_vec).ok_or_else(|| "Sign in again.".to_string()),
    }
}

/// The signature for one request, lowercase hex.
pub fn sign(key: &[u8], ts: i64, nonce: &str, action: &str, body: &[u8]) -> String {
    let body_hash: String = Sha256::digest(body).iter().map(|b| format!("{b:02x}")).collect();
    let message = format!("{ts}\n{nonce}\n{action}\n{body_hash}");
    let mut mac = <Hmac<Sha256> as Mac>::new_from_slice(key).expect("HMAC takes any key length");
    mac.update(message.as_bytes());
    mac.finalize().into_bytes().iter().map(|b| format!("{b:02x}")).collect()
}

/// 16 random bytes as 32 lowercase hex characters, new for each request.
pub fn new_nonce() -> Result<String, String> {
    let mut bytes = [0u8; 16];
    getrandom::getrandom(&mut bytes).map_err(|e| format!("no random numbers for the sign-in ({e})"))?;
    Ok(bytes.iter().map(|b| format!("{b:02x}")).collect())
}

pub fn agent(timeout: Duration) -> ureq::Agent {
    ureq::AgentBuilder::new().timeout(timeout).build()
}

/// The text Supabase gives for an error, in whichever field it used.
fn error_text(body: &Value) -> Option<String> {
    ["msg", "error_description", "message", "error"]
        .iter()
        .find_map(|k| body.get(k).and_then(Value::as_str).filter(|s| !s.is_empty()))
        .map(str::to_string)
}

/// One request. Returns the status and the JSON body (Null when there is none).
/// A status error still returns its body, so the caller can read the message.
fn send(
    agent: &ureq::Agent,
    method: &str,
    url: &str,
    bearer: Option<&str>,
    headers: &[(&str, String)],
    body: Option<Vec<u8>>,
) -> Result<(u16, Value), String> {
    let mut req = agent.request(method, url).set("apikey", PUBLISHABLE_KEY);
    if let Some(token) = bearer {
        req = req.set("Authorization", &format!("Bearer {token}"));
    }
    for (name, value) in headers {
        req = req.set(name, value);
    }
    let result = match body {
        Some(bytes) => req.set("Content-Type", "application/json").send_bytes(&bytes),
        None => req.call(),
    };
    match result {
        Ok(resp) => {
            let status = resp.status();
            let text = resp.into_string().unwrap_or_default();
            Ok((status, serde_json::from_str(&text).unwrap_or(Value::Null)))
        }
        Err(ureq::Error::Status(status, resp)) => {
            let text = resp.into_string().unwrap_or_default();
            let parsed: Value = serde_json::from_str(&text).unwrap_or(Value::Null);
            if parsed.is_null() {
                Err(format!("the server answered {status}"))
            } else {
                Ok((status, parsed))
            }
        }
        Err(ureq::Error::Transport(_)) => Err(OFFLINE.to_string()),
    }
}

/// A sign-in or account call. Errors carry the server's own words.
fn account_call(agent: &ureq::Agent, method: &str, url: &str, bearer: Option<&str>, body: Option<&Value>) -> Result<Value, String> {
    let bytes = body.map(|b| serde_json::to_vec(b).unwrap_or_default());
    let (status, json) = send(agent, method, url, bearer, &[], bytes)?;
    if (200..300).contains(&status) {
        Ok(json)
    } else {
        Err(error_text(&json).unwrap_or_else(|| format!("the server answered {status}")))
    }
}

fn tokens_from(json: &Value) -> Result<Tokens, String> {
    let access = json.get("access_token").and_then(Value::as_str);
    let refresh = json.get("refresh_token").and_then(Value::as_str);
    match (access, refresh) {
        (Some(a), Some(r)) => Ok(Tokens {
            access: a.to_string(),
            refresh: r.to_string(),
            expires_in: json.get("expires_in").and_then(Value::as_u64).unwrap_or(3600),
        }),
        _ => Err("the server did not start a session".to_string()),
    }
}

/// Creates an account. Supabase emails a confirm link; the account cannot sign in until it is clicked.
pub fn sign_up(email: &str, password: &str) -> Result<(), String> {
    let a = agent(CALL_TIMEOUT);
    account_call(&a, "POST", &format!("{API_BASE}/auth/v1/signup"), None, Some(&json!({"email": email, "password": password})))
        .map(|_| ())
}

/// Signs in with email and password.
pub fn sign_in(email: &str, password: &str) -> Result<Tokens, String> {
    let a = agent(CALL_TIMEOUT);
    let json = account_call(
        &a,
        "POST",
        &format!("{API_BASE}/auth/v1/token?grant_type=password"),
        None,
        Some(&json!({"email": email, "password": password})),
    )?;
    tokens_from(&json)
}

/// Gets a new access token. The refresh token may change too.
pub fn refresh(refresh_token: &str) -> Result<Tokens, String> {
    let a = agent(CALL_TIMEOUT);
    let json = account_call(
        &a,
        "POST",
        &format!("{API_BASE}/auth/v1/token?grant_type=refresh_token"),
        None,
        Some(&json!({"refresh_token": refresh_token})),
    )?;
    tokens_from(&json)
}

/// Asks Supabase to email a password reset link.
pub fn forgot_password(email: &str) -> Result<(), String> {
    let a = agent(CALL_TIMEOUT);
    account_call(&a, "POST", &format!("{API_BASE}/auth/v1/recover"), None, Some(&json!({"email": email}))).map(|_| ())
}

/// Ends the Supabase sign-in on the server. Best effort.
pub fn sign_out_account(access: &str, timeout: Duration) {
    let a = agent(timeout);
    let _ = send(&a, "POST", &format!("{API_BASE}/auth/v1/logout"), Some(access), &[], None);
}

/// A signed POST to an edge function. The body's `action` picks the key.
/// Returns the JSON the function answered (a refusal is an answer, not an error).
pub fn signed_post(path: &str, access: &str, body: &Value, session_secret: Option<&[u8]>, timeout: Duration) -> Result<Value, String> {
    let action = body.get("action").and_then(Value::as_str).unwrap_or("").to_string();
    let key = key_bytes(&action, session_secret)?;
    let bytes = serde_json::to_vec(body).map_err(|e| e.to_string())?;
    let ts = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs() as i64)
        .unwrap_or(0);
    let nonce = new_nonce()?;
    let sig = sign(&key, ts, &nonce, &action, &bytes);
    let headers = [("x-gh-ts", ts.to_string()), ("x-gh-nonce", nonce), ("x-gh-sig", sig)];
    let a = agent(timeout);
    let (_, json) = send(&a, "POST", &format!("{API_BASE}{path}"), Some(access), &headers, Some(bytes))?;
    Ok(json)
}

/// One call to the `access` function. The body is the JSON the contract names.
pub fn access_json(access: &str, body: &Value, session_secret: Option<&[u8]>, timeout: Duration) -> Result<Value, String> {
    signed_post("/functions/v1/access", access, body, session_secret, timeout)
}

/// Redeems a licence key through `access`. Returns the server's message, shown as it is.
pub fn redeem_key(access: &str, key: &str, hwid: &str) -> Result<(bool, String), String> {
    let body = json!({"action": "redeem", "key": key, "hwid": hwid});
    let json = access_json(access, &body, None, CALL_TIMEOUT)?;
    let ok = json.get("ok").and_then(Value::as_bool).unwrap_or(false);
    let message = json.get("message").and_then(Value::as_str).unwrap_or("The key could not be used.").to_string();
    Ok((ok, message))
}

/// Asks the server to email the "Confirm this PC" link. Returns the server's message.
pub fn send_approval(access_token: &str, hwid: &str) -> Result<String, String> {
    let json = signed_post(
        "/functions/v1/send-approval",
        access_token,
        &json!({"action": "send_approval", "hwid": hwid}),
        None,
        CALL_TIMEOUT,
    )?;
    Ok(json.get("message").and_then(Value::as_str).unwrap_or("Check your email.").to_string())
}

/// Tells the server the session is over, on close or sign-out. Best effort.
pub fn logout_session(access_token: &str, session: &str, secret: Option<&[u8]>) {
    let _ = access_json(access_token, &json!({"action": "logout", "session": session}), secret, QUICK_TIMEOUT);
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Computed separately with Python's hmac module (see the scratchpad).
    #[test]
    fn the_signature_matches_the_test_vector() {
        let key: Vec<u8> = (0u8..32).collect();
        let body = br#"{"action":"login","hwid":"abc","nonce":"0123456789abcdef0123456789abcdef"}"#;
        assert_eq!(
            sign(&key, 1_767_225_600, "0123456789abcdef0123456789abcdef", "login", body),
            "f65de7e4f4f41548d1c81037cb6a1893cd14013b25ba527e94d9228f54370a5a"
        );
    }

    #[test]
    fn the_signature_changes_with_each_signed_part() {
        let key = [1u8; 32];
        let base = sign(&key, 100, "n", "login", b"{}");
        assert_ne!(base, sign(&key, 101, "n", "login", b"{}"));
        assert_ne!(base, sign(&key, 100, "m", "login", b"{}"));
        assert_ne!(base, sign(&key, 100, "n", "redeem", b"{}"));
        assert_ne!(base, sign(&key, 100, "n", "login", b"{ }"));
        assert_ne!(base, sign(&[2u8; 32], 100, "n", "login", b"{}"));
        assert_eq!(base.len(), 64);
    }

    #[test]
    fn nonces_are_32_lowercase_hex_and_differ() {
        let a = new_nonce().unwrap();
        let b = new_nonce().unwrap();
        assert_eq!(a.len(), 32);
        assert!(a.chars().all(|c| c.is_ascii_digit() || ('a'..='f').contains(&c)));
        assert_ne!(a, b);
    }

    #[test]
    fn login_and_redeem_use_the_app_key_and_session_actions_use_the_session_secret() {
        for action in ["login", "redeem", "send_approval"] {
            assert_eq!(key_kind(action), KeyKind::App, "{action}");
        }
        for action in ["heartbeat", "logout", "configs_get", "config_put", "config_delete"] {
            assert_eq!(key_kind(action), KeyKind::Session, "{action}");
        }
        let secret = [9u8; 32];
        // A session action takes the secret it is given, whatever the app key is.
        assert_eq!(key_bytes("heartbeat", Some(&secret)).unwrap(), secret.to_vec());
        // login never signs with the session secret, even when one is held.
        assert!(key_bytes("login", Some(&secret)).map(|k| k != secret.to_vec()).unwrap_or(true));
        // A session action without a secret cannot be signed.
        assert!(key_bytes("config_put", None).is_err());
    }

    #[test]
    fn error_text_takes_whichever_field_supabase_used() {
        assert_eq!(error_text(&json!({"msg": "Invalid login credentials"})), Some("Invalid login credentials".into()));
        assert_eq!(error_text(&json!({"error_description": "Email not confirmed"})), Some("Email not confirmed".into()));
        assert_eq!(error_text(&json!({})), None);
    }

    #[test]
    fn tokens_need_both_halves() {
        let ok = tokens_from(&json!({"access_token": "a", "refresh_token": "r", "expires_in": 3600})).unwrap();
        assert_eq!(ok.expires_in, 3600);
        assert!(tokens_from(&json!({"access_token": "a"})).is_err(), "no refresh token, no session");
    }

    #[test]
    fn the_publishable_key_and_base_are_the_ones_in_the_contract() {
        assert!(PUBLISHABLE_KEY.starts_with("sb_publishable_"));
        assert_eq!(API_BASE, "https://glynhonmifzclobexwis.supabase.co");
    }
}
