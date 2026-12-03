//! Licence checks that run on this PC: the signed ticket from the server, the
//! heartbeat timing, and the masking used in the log.
//!
//! A ticket is `base64url(json) + "." + base64url(signature)`, with an Ed25519
//! signature over the JSON bytes. The app checks it offline with the public key
//! below, plus the nonce it sent, this PC's id and the session id.
use std::time::Duration;

use base64::engine::general_purpose::URL_SAFE_NO_PAD;
use base64::Engine;
use ed25519_dalek::{Signature, VerifyingKey};
use serde_json::Value;

/// Public key that signs tickets (raw 32 bytes, base64url). Matches the server.
pub const TICKET_PUBLIC_KEY: &str = "CnmywiZivNZZ1V2CDvF3z6MfIQbKxU1h3-xUISOcjlM";
/// How often the app sends a heartbeat while signed in.
pub const HEARTBEAT_EVERY: Duration = Duration::from_secs(15 * 60);
/// The access token is refreshed this long before it runs out.
const REFRESH_LEAD_SECS: u64 = 5 * 60;

/// What a verified ticket says.
#[derive(Clone, Debug, PartialEq)]
pub struct Ticket {
    pub sub: String,
    pub sid: String,
    pub tier: String,
    /// Unix seconds when the licence ends. None for a lifetime licence.
    pub lic_exp: Option<i64>,
    /// Unix seconds when the ticket itself ends.
    pub exp: i64,
    pub kit_version: Option<u32>,
}

/// Why a ticket was refused. Any refusal means the app is signed out.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TicketError {
    Malformed,
    Signature,
    Expired,
    Nonce,
    Device,
    Session,
}

impl TicketError {
    pub fn text(self) -> &'static str {
        match self {
            TicketError::Malformed => "The licence check came back damaged.",
            TicketError::Signature => "The licence check could not be verified.",
            TicketError::Expired => "The licence check has expired.",
            TicketError::Nonce => "The licence check was for another request.",
            TicketError::Device => "The licence check is for another PC.",
            TicketError::Session => "The licence check is for another session.",
        }
    }
}

/// The values the app sent, which the ticket must echo.
#[derive(Clone, Copy, Debug)]
pub struct Expect<'a> {
    pub nonce: &'a str,
    pub hwid: &'a str,
    pub sid: &'a str,
}

/// The public key, decoded. Fails only if the constant is wrong.
pub fn public_key() -> Result<VerifyingKey, String> {
    let raw = URL_SAFE_NO_PAD.decode(TICKET_PUBLIC_KEY).map_err(|e| format!("bad public key ({e})"))?;
    let bytes: [u8; 32] = raw.as_slice().try_into().map_err(|_| "public key is not 32 bytes".to_string())?;
    VerifyingKey::from_bytes(&bytes).map_err(|e| format!("bad public key ({e})"))
}

/// Checks a ticket against `key`, at unix time `now`, and returns what it says.
pub fn verify(ticket: &str, key: &VerifyingKey, now: i64, expect: &Expect) -> Result<Ticket, TicketError> {
    let (body, sig) = ticket.split_once('.').ok_or(TicketError::Malformed)?;
    if sig.contains('.') {
        return Err(TicketError::Malformed);
    }
    let payload = decode_b64(body)?;
    let sig_bytes = decode_b64(sig)?;
    let signature = Signature::from_slice(&sig_bytes).map_err(|_| TicketError::Malformed)?;
    key.verify_strict(&payload, &signature).map_err(|_| TicketError::Signature)?;

    let claims: Value = serde_json::from_slice(&payload).map_err(|_| TicketError::Malformed)?;
    let text = |k: &str| claims.get(k).and_then(Value::as_str).map(str::to_string).ok_or(TicketError::Malformed);
    let exp = claims.get("exp").and_then(Value::as_i64).ok_or(TicketError::Malformed)?;
    let ticket = Ticket {
        sub: text("sub")?,
        sid: text("sid")?,
        tier: claims.get("tier").and_then(Value::as_str).unwrap_or("").to_string(),
        lic_exp: parse_licence_end(claims.get("lic_exp"))?,
        exp,
        kit_version: claims.get("kit_v").and_then(Value::as_u64).map(|v| v as u32),
    };
    if exp <= now {
        return Err(TicketError::Expired);
    }
    if text("nonce")? != expect.nonce {
        return Err(TicketError::Nonce);
    }
    if text("hwid")? != expect.hwid {
        return Err(TicketError::Device);
    }
    if ticket.sid != expect.sid {
        return Err(TicketError::Session);
    }
    Ok(ticket)
}

/// Accepts unpadded or padded base64url.
fn decode_b64(part: &str) -> Result<Vec<u8>, TicketError> {
    URL_SAFE_NO_PAD.decode(part.trim_end_matches('=')).map_err(|_| TicketError::Malformed)
}

/// The licence end: unix seconds, an RFC 3339 string, or null / absent for lifetime.
fn parse_licence_end(v: Option<&Value>) -> Result<Option<i64>, TicketError> {
    match v {
        None | Some(Value::Null) => Ok(None),
        Some(Value::Number(n)) => n.as_i64().map(Some).ok_or(TicketError::Malformed),
        Some(Value::String(s)) => chrono::DateTime::parse_from_rfc3339(s)
            .map(|d| Some(d.timestamp()))
            .map_err(|_| TicketError::Malformed),
        Some(_) => Err(TicketError::Malformed),
    }
}

/// Whole days left, rounded up, never negative.
pub fn days_left(lic_exp: i64, now: i64) -> i64 {
    ((lic_exp - now).max(0) + 86_399) / 86_400
}

/// How long to wait before refreshing an access token that lasts `expires_in` seconds.
pub fn refresh_after(expires_in: u64) -> Duration {
    Duration::from_secs(expires_in.saturating_sub(REFRESH_LEAD_SECS).max(60))
}

/// Shows only the last four characters of a licence key, for the log.
pub fn mask_key(key: &str) -> String {
    let tail: String = key.chars().rev().take(4).collect::<Vec<_>>().into_iter().rev().collect();
    format!("GH-XXXX-…-{tail}")
}

/// Keeps the first letter of an address and its domain, for the log.
pub fn mask_email(email: &str) -> String {
    match email.split_once('@') {
        Some((local, domain)) => {
            let first = local.chars().next().map(String::from).unwrap_or_default();
            format!("{first}***@{domain}")
        }
        None => "***".to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use ed25519_dalek::{Signer, SigningKey};
    use serde_json::json;

    const NOW: i64 = 1_800_000_000;

    fn signing() -> SigningKey {
        SigningKey::from_bytes(&[7u8; 32])
    }

    /// Builds a ticket the way the server does: JSON, then an Ed25519 signature over its bytes.
    fn ticket_with(claims: &Value, key: &SigningKey) -> String {
        let payload = serde_json::to_vec(claims).unwrap();
        let sig = key.sign(&payload);
        format!("{}.{}", URL_SAFE_NO_PAD.encode(&payload), URL_SAFE_NO_PAD.encode(sig.to_bytes()))
    }

    fn good_claims() -> Value {
        json!({
            "sub": "user-1", "sid": "sess-1", "hwid": "dev-1", "ip": "203.0.113.4",
            "tier": "month", "lic_exp": NOW + 10 * 86_400, "nonce": "n-1",
            "iat": NOW, "exp": NOW + 20 * 60, "kit_v": 1
        })
    }

    fn expect() -> Expect<'static> {
        Expect { nonce: "n-1", hwid: "dev-1", sid: "sess-1" }
    }

    #[test]
    fn a_good_ticket_verifies_and_reports_its_claims() {
        let key = signing().verifying_key();
        let t = verify(&ticket_with(&good_claims(), &signing()), &key, NOW, &expect()).expect("verifies");
        assert_eq!(t.tier, "month");
        assert_eq!(t.lic_exp, Some(NOW + 10 * 86_400));
        assert_eq!(t.kit_version, Some(1));
        assert_eq!(t.sid, "sess-1");
    }

    #[test]
    fn a_ticket_signed_by_another_key_is_refused() {
        let key = signing().verifying_key();
        let other = SigningKey::from_bytes(&[9u8; 32]);
        let err = verify(&ticket_with(&good_claims(), &other), &key, NOW, &expect()).unwrap_err();
        assert_eq!(err, TicketError::Signature);
    }

    #[test]
    fn a_changed_payload_is_refused() {
        let key = signing().verifying_key();
        let good = ticket_with(&good_claims(), &signing());
        let (_, sig) = good.split_once('.').unwrap();
        let mut forged = good_claims();
        forged["tier"] = json!("lifetime");
        let forged_body = URL_SAFE_NO_PAD.encode(serde_json::to_vec(&forged).unwrap());
        let err = verify(&format!("{forged_body}.{sig}"), &key, NOW, &expect()).unwrap_err();
        assert_eq!(err, TicketError::Signature);
    }

    #[test]
    fn an_expired_ticket_is_refused() {
        let key = signing().verifying_key();
        let mut c = good_claims();
        c["exp"] = json!(NOW - 1);
        let err = verify(&ticket_with(&c, &signing()), &key, NOW, &expect()).unwrap_err();
        assert_eq!(err, TicketError::Expired);
    }

    #[test]
    fn a_wrong_nonce_hwid_or_session_is_refused() {
        let key = signing().verifying_key();
        let t = ticket_with(&good_claims(), &signing());
        assert_eq!(verify(&t, &key, NOW, &Expect { nonce: "n-2", ..expect() }).unwrap_err(), TicketError::Nonce);
        assert_eq!(verify(&t, &key, NOW, &Expect { hwid: "dev-2", ..expect() }).unwrap_err(), TicketError::Device);
        assert_eq!(verify(&t, &key, NOW, &Expect { sid: "sess-2", ..expect() }).unwrap_err(), TicketError::Session);
    }

    #[test]
    fn broken_tickets_are_malformed() {
        let key = signing().verifying_key();
        for bad in ["", "abc", "a.b.c", "!!.!!", "AAAA.AAAA"] {
            assert!(verify(bad, &key, NOW, &expect()).is_err(), "{bad} must be refused");
        }
    }

    #[test]
    fn licence_end_may_be_a_number_a_date_or_absent() {
        let key = signing().verifying_key();
        let mut c = good_claims();
        c["lic_exp"] = Value::Null;
        assert_eq!(verify(&ticket_with(&c, &signing()), &key, NOW, &expect()).unwrap().lic_exp, None);
        c["lic_exp"] = json!("2027-01-01T00:00:00Z");
        assert_eq!(verify(&ticket_with(&c, &signing()), &key, NOW, &expect()).unwrap().lic_exp, Some(1_798_761_600));
        c["lic_exp"] = json!(true);
        assert_eq!(verify(&ticket_with(&c, &signing()), &key, NOW, &expect()).unwrap_err(), TicketError::Malformed);
    }

    #[test]
    fn the_embedded_public_key_decodes_to_32_bytes() {
        assert!(public_key().is_ok());
    }

    #[test]
    fn days_left_rounds_up_and_never_goes_negative() {
        assert_eq!(days_left(NOW + 1, NOW), 1);
        assert_eq!(days_left(NOW + 86_400, NOW), 1);
        assert_eq!(days_left(NOW + 86_401, NOW), 2);
        assert_eq!(days_left(NOW - 5, NOW), 0);
    }

    #[test]
    fn the_refresh_comes_five_minutes_before_the_token_ends() {
        assert_eq!(refresh_after(3600), Duration::from_secs(3300));
        assert_eq!(refresh_after(120), Duration::from_secs(60), "never sooner than a minute");
        assert_eq!(HEARTBEAT_EVERY, Duration::from_secs(900), "a heartbeat every 15 minutes");
    }

    #[test]
    fn keys_and_emails_are_masked_in_the_log() {
        assert_eq!(mask_key("GH-ABCD-EFGH-IJKL-MNOP"), "GH-XXXX-…-MNOP");
        assert_eq!(mask_key("ab"), "GH-XXXX-…-ab");
        assert_eq!(mask_email("jane.doe@example.com"), "j***@example.com");
        assert_eq!(mask_email("nobody"), "***");
    }
}
