//! The app key: the build's key for signing requests (see build.rs and
//! server.rs). It is stored XOR'd with a random per-build mask, so the
//! executable never holds it as one plain string. Builds without GH_APP_KEY
//! have no key and cannot sign in.
include!(concat!(env!("OUT_DIR"), "/app_key.rs"));

/// XOR of two 32-byte arrays. Applying it twice gives the first array back.
pub fn combine(a: &[u8; 32], b: &[u8; 32]) -> [u8; 32] {
    let mut out = [0u8; 32];
    for i in 0..32 {
        out[i] = a[i] ^ b[i];
    }
    out
}

/// The app key in the clear, for one signature. None when this build has no key.
pub fn app_key() -> Option<[u8; 32]> {
    HAS_APP_KEY.then(|| combine(&APP_KEY_MASKED, &APP_KEY_MASK))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn masking_round_trips() {
        let key: [u8; 32] = core::array::from_fn(|i| (i as u8).wrapping_mul(37).wrapping_add(11));
        let mask: [u8; 32] = core::array::from_fn(|i| 255u8.wrapping_sub(i as u8));
        let masked = combine(&key, &mask);
        assert_ne!(masked, key, "the masked form is not the key");
        assert_eq!(combine(&masked, &mask), key);
    }

    /// Only checked when the build was made with GH_APP_KEY set: the unmasked key must be that value.
    #[test]
    fn a_build_key_unmasks_to_the_env_value() {
        if let (Some(hex), Some(k)) = (option_env!("GH_APP_KEY"), app_key()) {
            let hex = hex.trim();
            let expect: String = k.iter().map(|b| format!("{b:02x}")).collect();
            assert_eq!(hex.to_ascii_lowercase(), expect);
        }
    }

    #[test]
    fn the_build_key_is_present_only_when_the_build_had_one() {
        assert_eq!(app_key().is_some(), HAS_APP_KEY);
        if let Some(k) = app_key() {
            assert_eq!(k.len(), 32);
        }
    }
}
