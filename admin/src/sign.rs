//! Request signing for POST /functions/v1/admin. The server rejects unsigned
//! or badly signed requests with 403.
//!
//! Headers on every admin POST:
//!   x-gh-ts     unix seconds, as a decimal string
//!   x-gh-nonce  16 random bytes as 32 lowercase hex characters, new per request
//!   x-gh-sig    lowercase hex of HMAC-SHA256(key, message), where
//!               message = ts + "\n" + nonce + "\n" + action + "\n" + sha256_hex(body)
//! `body` is the exact bytes sent. The caller serialises once, signs those bytes and sends them.
//!
//! The key comes from build.rs (masked, see there). It is unmasked only for the
//! moment of signing and never logged.
use hmac::{Hmac, Mac};
use sha2::{Digest, Sha256};

include!(concat!(env!("OUT_DIR"), "/admin_key.rs"));

pub const MISSING_KEY_MESSAGE: &str = "This build has no server key, so it can't connect. Install the official build.";

type HmacSha256 = Hmac<Sha256>;

/// True when this build was compiled with a server key.
pub fn has_key() -> bool {
    ADMIN_KEY.is_some()
}

pub fn unmask(masked: &[u8; 32], mask: &[u8; 32]) -> [u8; 32] {
    let mut out = [0u8; 32];
    for i in 0..32 {
        out[i] = masked[i] ^ mask[i];
    }
    out
}

fn current_key() -> Option<[u8; 32]> {
    ADMIN_KEY.map(|(masked, mask)| unmask(&masked, &mask))
}

pub fn hex_lower(bytes: &[u8]) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        s.push(DIGITS[(b >> 4) as usize] as char);
        s.push(DIGITS[(b & 0x0f) as usize] as char);
    }
    s
}

pub fn sha256_hex(data: &[u8]) -> String {
    hex_lower(&Sha256::digest(data))
}

/// 16 random bytes as 32 lowercase hex characters.
pub fn new_nonce() -> Result<String, String> {
    let mut buf = [0u8; 16];
    getrandom::getrandom(&mut buf).map_err(|e| format!("no random numbers available ({e})"))?;
    Ok(hex_lower(&buf))
}

/// The exact string that is signed.
pub fn message(ts: &str, nonce: &str, action: &str, body_sha256_hex: &str) -> String {
    format!("{ts}\n{nonce}\n{action}\n{body_sha256_hex}")
}

/// Signature for the given inputs, as lowercase hex.
pub fn signature(key: &[u8], ts: &str, nonce: &str, action: &str, body: &[u8]) -> String {
    let msg = message(ts, nonce, action, &sha256_hex(body));
    let mut mac = HmacSha256::new_from_slice(key).expect("HMAC accepts any key length");
    mac.update(msg.as_bytes());
    hex_lower(&mac.finalize().into_bytes())
}

pub struct Signed {
    pub ts: String,
    pub nonce: String,
    pub sig: String,
}

/// Signs `body` (the exact bytes that will be sent) for `action`, with the current time.
pub fn sign_body(action: &str, body: &[u8]) -> Result<Signed, ApiSignError> {
    let key = current_key().ok_or(ApiSignError::NoKey)?;
    let ts = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| ApiSignError::Other("the clock is set before 1970".into()))?
        .as_secs()
        .to_string();
    let nonce = new_nonce().map_err(ApiSignError::Other)?;
    let sig = signature(&key, &ts, &nonce, action, body);
    Ok(Signed { ts, nonce, sig })
}

#[derive(Debug, PartialEq)]
pub enum ApiSignError {
    NoKey,
    Other(String),
}

#[cfg(test)]
mod tests {
    use super::*;

    // Vector computed independently with Python: hmac.new(key, msg, sha256).
    // key = bytes(range(32)), body = {"action":"list","args":{}}, action = "list".
    const VECTOR_KEY: [u8; 32] = [
        0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1a, 0x1b, 0x1c, 0x1d, 0x1e, 0x1f,
    ];
    const VECTOR_TS: &str = "1767225600";
    const VECTOR_NONCE: &str = "00112233445566778899aabbccddeeff";
    const VECTOR_BODY: &[u8] = br#"{"action":"list","args":{}}"#;
    const VECTOR_BODY_SHA: &str = "6517f5c97423d48221c4451c4ab1ae19fd9b4ccfc4f8e60f758c0d90ad5273e2";
    const VECTOR_MESSAGE: &str = "1767225600\n00112233445566778899aabbccddeeff\nlist\n6517f5c97423d48221c4451c4ab1ae19fd9b4ccfc4f8e60f758c0d90ad5273e2";
    const VECTOR_SIG: &str = "be317e6ec64e901b2cc1153600fc25a227acecd2fbd758fc1b8d498cbffa8be1";

    #[test]
    fn body_hash_matches_the_known_sha256_of_abc() {
        assert_eq!(sha256_hex(b"abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    }

    #[test]
    fn signing_message_has_the_agreed_format() {
        assert_eq!(message(VECTOR_TS, VECTOR_NONCE, "list", VECTOR_BODY_SHA), VECTOR_MESSAGE);
        assert_eq!(sha256_hex(VECTOR_BODY), VECTOR_BODY_SHA);
    }

    #[test]
    fn signature_matches_the_python_vector() {
        assert_eq!(signature(&VECTOR_KEY, VECTOR_TS, VECTOR_NONCE, "list", VECTOR_BODY), VECTOR_SIG);
    }

    #[test]
    fn signature_changes_if_any_signed_part_changes() {
        let base = signature(&VECTOR_KEY, VECTOR_TS, VECTOR_NONCE, "list", VECTOR_BODY);
        assert_ne!(base, signature(&VECTOR_KEY, "1767225601", VECTOR_NONCE, "list", VECTOR_BODY));
        assert_ne!(base, signature(&VECTOR_KEY, VECTOR_TS, VECTOR_NONCE, "revoke", VECTOR_BODY));
        assert_ne!(base, signature(&VECTOR_KEY, VECTOR_TS, VECTOR_NONCE, "list", br#"{"action":"list","args":{ }}"#));
    }

    #[test]
    fn mask_round_trips() {
        let key = VECTOR_KEY;
        let mask = [0xa5u8; 32];
        let masked: Vec<u8> = key.iter().zip(mask.iter()).map(|(k, m)| k ^ m).collect();
        let masked: [u8; 32] = masked.try_into().unwrap();
        assert_ne!(masked, key, "the masked form is not the key itself");
        assert_eq!(unmask(&masked, &mask), key);
    }

    #[test]
    fn nonce_is_32_lowercase_hex_and_differs_between_calls() {
        let a = new_nonce().unwrap();
        let b = new_nonce().unwrap();
        for n in [&a, &b] {
            assert_eq!(n.len(), 32);
            assert!(n.bytes().all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c)));
        }
        assert_ne!(a, b);
    }

    #[test]
    fn hex_is_lowercase_and_padded() {
        assert_eq!(hex_lower(&[0x00, 0x0f, 0xab]), "000fab");
    }

    #[test]
    fn missing_key_is_reported_not_signed_with_nothing() {
        if !has_key() {
            assert_eq!(sign_body("list", b"{}").err(), Some(ApiSignError::NoKey));
        }
    }
}
