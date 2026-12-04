//! Calls to the Greenhouse backend: Supabase Auth (password, TOTP, refresh)
//! and the admin edge function. Parsing is kept in pure functions so it can be
//! tested without a network. Error messages from the server are shown to the
//! owner as-is; they are never logged together with tokens or codes.
use std::time::Duration;

use serde_json::{json, Value};

use crate::session::TokenSet;
use crate::sign;

pub const BASE_URL: &str = "https://glynhonmifzclobexwis.supabase.co";
pub const PUBLISHABLE_KEY: &str = "sb_publishable_ZNcaaCyAPtuVUJWUl5T-6w_c8L4Sz8M";
const TIMEOUT: Duration = Duration::from_secs(20);
pub const NETWORK_CODE: &str = "network";
pub const NO_KEY_CODE: &str = "no_key";

#[derive(Debug, Clone, PartialEq)]
pub struct ApiError {
    pub code: Option<String>,
    pub message: String,
}

impl ApiError {
    pub fn new(code: Option<&str>, message: impl Into<String>) -> Self {
        Self { code: code.map(str::to_string), message: message.into() }
    }

    pub fn is(&self, code: &str) -> bool {
        self.code.as_deref() == Some(code)
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Factor {
    pub id: String,
    pub factor_type: String,
    pub status: String,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Enrolled {
    pub id: String,
    pub uri: String,
    pub secret: String,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Ban {
    pub id: String,
    pub email: Option<String>,
    pub hwid_set: bool,
    pub ip: Option<String>,
    pub reason: Option<String>,
    pub created_at: Option<String>,
}

// ---------- pure parsing ----------

fn text(v: &Value, field: &str) -> Option<String> {
    v.get(field).and_then(|x| x.as_str()).filter(|s| !s.is_empty()).map(str::to_string)
}

pub fn parse_token_set(v: &Value) -> Option<TokenSet> {
    Some(TokenSet {
        access: text(v, "access_token")?,
        refresh: text(v, "refresh_token")?,
        expires_in: v.get("expires_in").and_then(|x| x.as_i64()).unwrap_or(0),
    })
}

/// Turns a non-2xx response into an error. Edge functions answer
/// {ok:false, code?, message}; GoTrue answers {msg | error_description | error}.
pub fn error_from(status: u16, body: &Value) -> ApiError {
    let code = text(body, "code");
    let message = text(body, "message")
        .or_else(|| text(body, "msg"))
        .or_else(|| text(body, "error_description"))
        .or_else(|| text(body, "error"))
        .unwrap_or_else(|| format!("The server returned an error (HTTP {status})."));
    ApiError { code, message }
}

pub fn parse_factors(user: &Value) -> (String, Vec<Factor>) {
    let email = text(user, "email").unwrap_or_default();
    let factors = user
        .get("factors")
        .and_then(|f| f.as_array())
        .map(|a| {
            a.iter()
                .filter_map(|f| {
                    Some(Factor {
                        id: text(f, "id")?,
                        factor_type: text(f, "factor_type").unwrap_or_default(),
                        status: text(f, "status").unwrap_or_default(),
                    })
                })
                .collect()
        })
        .unwrap_or_default();
    (email, factors)
}

/// The verified TOTP factor, if the account has one.
pub fn verified_totp(factors: &[Factor]) -> Option<&Factor> {
    factors.iter().find(|f| f.factor_type == "totp" && f.status == "verified")
}

pub fn parse_enrolled(v: &Value) -> Option<Enrolled> {
    let totp = v.get("totp")?;
    Some(Enrolled { id: text(v, "id")?, uri: text(totp, "uri")?, secret: text(totp, "secret")? })
}

pub fn parse_bans(v: &Value) -> Vec<Ban> {
    v.get("bans")
        .and_then(|b| b.as_array())
        .map(|a| {
            a.iter()
                .filter_map(|b| {
                    Some(Ban {
                        // The server sends the id as a number.
                        id: match b.get("id")? {
                            Value::Number(n) => n.to_string(),
                            Value::String(t) => t.clone(),
                            _ => return None,
                        },
                        email: text(b, "email"),
                        hwid_set: b.get("hwid_set").and_then(|x| x.as_bool()).unwrap_or(false),
                        ip: text(b, "ip"),
                        reason: text(b, "reason"),
                        created_at: text(b, "created_at"),
                    })
                })
                .collect()
        })
        .unwrap_or_default()
}

/// Friendly text for a wrong password; other messages pass through.
fn password_message(e: ApiError) -> ApiError {
    if e.message.to_lowercase().contains("invalid login credentials") {
        ApiError { code: e.code, message: "The email or password is not right.".into() }
    } else {
        e
    }
}

// ---------- HTTP ----------

fn read_body(resp: ureq::Response) -> Value {
    resp.into_string().ok().and_then(|s| serde_json::from_str(&s).ok()).unwrap_or(Value::Null)
}

fn finish(res: Result<ureq::Response, ureq::Error>) -> Result<Value, ApiError> {
    match res {
        Ok(resp) => Ok(read_body(resp)),
        Err(ureq::Error::Status(code, resp)) => Err(error_from(code, &read_body(resp))),
        Err(ureq::Error::Transport(_)) => Err(ApiError::new(
            Some(NETWORK_CODE),
            "Could not reach the server. Check your internet connection and try again.",
        )),
    }
}

fn auth_url(path: &str) -> String {
    format!("{BASE_URL}/auth/v1/{path}")
}

fn with_auth(r: ureq::Request, token: Option<&str>) -> ureq::Request {
    let r = r.timeout(TIMEOUT).set("apikey", PUBLISHABLE_KEY);
    match token {
        Some(t) => r.set("Authorization", &format!("Bearer {t}")),
        None => r,
    }
}

fn agent_get(url: &str, token: Option<&str>) -> ureq::Request {
    with_auth(ureq::get(url), token)
}

/// A POST (not a GET with a body: the server refuses those with "Use POST.").
fn agent_post(url: &str, token: Option<&str>) -> ureq::Request {
    with_auth(ureq::post(url), token).set("Content-Type", "application/json")
}

pub fn password_grant(email: &str, password: &str) -> Result<TokenSet, ApiError> {
    let v = finish(agent_post(&auth_url("token?grant_type=password"), None).send_json(json!({"email": email, "password": password})))
        .map_err(password_message)?;
    parse_token_set(&v).ok_or_else(|| ApiError::new(None, "The server sent an unexpected answer. Try again."))
}

pub fn refresh_grant(refresh: &str) -> Result<TokenSet, ApiError> {
    let v = finish(agent_post(&auth_url("token?grant_type=refresh_token"), None).send_json(json!({"refresh_token": refresh})))?;
    parse_token_set(&v).ok_or_else(|| ApiError::new(Some("signed_out"), "Your session ended. Sign in again."))
}

pub fn get_user(access: &str) -> Result<(String, Vec<Factor>), ApiError> {
    let v = finish(agent_get(&auth_url("user"), Some(access)).call())?;
    Ok(parse_factors(&v))
}

pub fn enroll_totp(access: &str) -> Result<Enrolled, ApiError> {
    let v = finish(
        agent_post(&auth_url("factors"), Some(access)).send_json(json!({"factor_type": "totp", "friendly_name": "Greenhouse Admin"})),
    )?;
    parse_enrolled(&v).ok_or_else(|| ApiError::new(None, "Could not start the authenticator setup. Try again."))
}

pub fn challenge(access: &str, factor_id: &str) -> Result<String, ApiError> {
    let v = finish(agent_post(&auth_url(&format!("factors/{factor_id}/challenge")), Some(access)).send_json(json!({})))?;
    text(&v, "id").ok_or_else(|| ApiError::new(None, "Could not start the code check. Try again."))
}

pub fn verify(access: &str, factor_id: &str, challenge_id: &str, code: &str) -> Result<TokenSet, ApiError> {
    let v = finish(
        agent_post(&auth_url(&format!("factors/{factor_id}/verify")), Some(access))
            .send_json(json!({"challenge_id": challenge_id, "code": code})),
    )?;
    parse_token_set(&v).ok_or_else(|| ApiError::new(None, "That code did not work. Check the app and try again."))
}

pub fn logout(access: &str) -> Result<(), ApiError> {
    finish(agent_post(&auth_url("logout"), Some(access)).send_json(json!({}))).map(|_| ())
}

/// Owner mode: this admin build is only on the owner's PC, so it skips the
/// email, password and authenticator steps. Requests are still signed with the
/// admin build key, and the server can switch owner mode off (vault setting
/// `admin_owner_mode`). Set to false to bring the sign-in back.
pub const OWNER_MODE: bool = true;

/// One call to the admin edge function. Returns the whole answer on ok:true.
pub fn admin_call(access: &str, action: &str, args: Value) -> Result<Value, ApiError> {
    if crate::mock::enabled() {
        let v = crate::mock::call(action, &args);
        return if v.get("ok").and_then(|x| x.as_bool()) == Some(true) { Ok(v) } else { Err(error_from(200, &v)) };
    }
    let url = format!("{BASE_URL}/functions/v1/admin");
    // Serialise once, sign exactly these bytes, and send exactly these bytes.
    let body = serde_json::to_vec(&json!({"action": action, "args": args}))
        .map_err(|e| ApiError::new(None, format!("Could not prepare the request ({e}).")))?;
    let signed = sign::sign_body(action, &body).map_err(|e| match e {
        sign::ApiSignError::NoKey => ApiError::new(Some(NO_KEY_CODE), sign::MISSING_KEY_MESSAGE),
        sign::ApiSignError::Other(m) => ApiError::new(None, m),
    })?;
    let token = if access.is_empty() { None } else { Some(access) };
    let mut req = agent_post(&url, token);
    if OWNER_MODE && access.is_empty() {
        req = req.set("x-gh-mode", "owner");
    }
    let req = req
        .set("x-gh-ts", &signed.ts)
        .set("x-gh-nonce", &signed.nonce)
        .set("x-gh-sig", &signed.sig);
    let v = finish(req.send_bytes(&body))?;
    if v.get("ok").and_then(|x| x.as_bool()) == Some(true) {
        Ok(v)
    } else {
        Err(error_from(200, &v))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bans_with_numeric_ids_are_listed() {
        let v = json!({"ok": true, "bans": [{"id": 7, "email": "a@b.c", "hwid_set": true, "ip": "1.2.3.4", "reason": "key guessing", "created_at": "2026-12-04T00:00:00Z"}]});
        let bans = parse_bans(&v);
        assert_eq!(bans.len(), 1);
        assert_eq!(bans[0].id, "7");
    }

    #[test]
    fn post_requests_use_post() {
        assert_eq!(agent_post("https://example.com/x", None).method(), "POST");
        assert_eq!(agent_get("https://example.com/x", None).method(), "GET");
    }

    #[test]
    fn token_set_needs_both_tokens() {
        let ok = json!({"access_token": "a", "refresh_token": "r", "expires_in": 3600});
        assert_eq!(parse_token_set(&ok).unwrap().expires_in, 3600);
        assert!(parse_token_set(&json!({"access_token": "a"})).is_none());
    }

    #[test]
    fn edge_function_error_keeps_code_and_message() {
        let e = error_from(403, &json!({"ok": false, "code": "not_admin", "message": "This account is not an admin."}));
        assert!(e.is("not_admin"));
        assert_eq!(e.message, "This account is not an admin.");
    }

    #[test]
    fn gotrue_errors_are_readable() {
        let e = error_from(400, &json!({"error": "invalid_grant", "error_description": "Invalid TOTP code entered"}));
        assert_eq!(e.message, "Invalid TOTP code entered");
        let blank = error_from(500, &Value::Null);
        assert!(blank.message.contains("500"));
    }

    #[test]
    fn wrong_password_gets_plain_wording() {
        let e = password_message(ApiError::new(None, "Invalid login credentials"));
        assert_eq!(e.message, "The email or password is not right.");
    }

    #[test]
    fn factors_pick_the_verified_totp() {
        let user = json!({"email": "o@example.com", "factors": [
            {"id": "f1", "factor_type": "totp", "status": "unverified"},
            {"id": "f2", "factor_type": "totp", "status": "verified"}
        ]});
        let (email, factors) = parse_factors(&user);
        assert_eq!(email, "o@example.com");
        assert_eq!(verified_totp(&factors).unwrap().id, "f2");
        assert!(verified_totp(&factors[..1]).is_none());
    }

    #[test]
    fn enrolment_answer_carries_uri_and_secret() {
        let v = json!({"id": "f9", "type": "totp", "totp": {"qr_code": "<svg/>", "secret": "JBSW", "uri": "otpauth://totp/x"}});
        let e = parse_enrolled(&v).unwrap();
        assert_eq!((e.id.as_str(), e.secret.as_str()), ("f9", "JBSW"));
        assert!(parse_enrolled(&json!({"id": "f9"})).is_none());
    }

    #[test]
    fn bans_parse_and_skip_rows_without_id() {
        let v = json!({"ok": true, "bans": [
            {"id": "b1", "email": null, "hwid_set": true, "ip": "1.2.3.4", "reason": "guessed keys", "created_at": "2026-12-03T10:00:00Z"},
            {"email": "x@example.com"}
        ]});
        let bans = parse_bans(&v);
        assert_eq!(bans.len(), 1);
        assert!(bans[0].hwid_set);
        assert!(bans[0].email.is_none());
    }
}
