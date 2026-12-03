//! Sign-in tokens and the timers that depend on them. Tokens exist only in
//! memory, are never written anywhere, and are wiped when dropped.
use std::time::{Duration, Instant};

use chrono::{DateTime, Utc};

/// Refresh the access token when less than this is left before it expires.
pub const REFRESH_MARGIN_SECS: i64 = 120;
/// Sign out after this long without any input in the window.
pub const IDLE_LOCK: Duration = Duration::from_secs(15 * 60);

/// What the auth endpoints return: a token pair and how long the access token lives.
#[derive(Clone)]
pub struct TokenSet {
    pub access: String,
    pub refresh: String,
    pub expires_in: i64,
}

pub struct Tokens {
    pub access: String,
    pub refresh: String,
    pub expires_at: DateTime<Utc>,
}

impl Tokens {
    pub fn from_set(set: TokenSet, now: DateTime<Utc>) -> Self {
        let lifetime = if set.expires_in > 0 { set.expires_in } else { 3600 };
        Self { access: set.access, refresh: set.refresh, expires_at: now + chrono::Duration::seconds(lifetime) }
    }

    /// True when the access token should be refreshed now.
    pub fn refresh_due(&self, now: DateTime<Utc>) -> bool {
        (self.expires_at - now).num_seconds() <= REFRESH_MARGIN_SECS
    }

    pub fn wipe(&mut self) {
        self.access = String::new();
        self.refresh = String::new();
    }
}

impl Drop for Tokens {
    fn drop(&mut self) {
        self.wipe();
    }
}

/// True once `limit` has passed since the last input.
pub fn idle_lock_due(last_input: Instant, now: Instant, limit: Duration) -> bool {
    now.saturating_duration_since(last_input) >= limit
}

#[cfg(test)]
mod tests {
    use super::*;

    fn set(expires_in: i64) -> TokenSet {
        TokenSet { access: "a".into(), refresh: "r".into(), expires_in }
    }

    #[test]
    fn token_is_not_refreshed_while_plenty_of_life_is_left() {
        let now = Utc::now();
        let t = Tokens::from_set(set(3600), now);
        assert!(!t.refresh_due(now));
        assert!(!t.refresh_due(now + chrono::Duration::seconds(3600 - REFRESH_MARGIN_SECS - 1)));
    }

    #[test]
    fn token_is_refreshed_inside_the_margin_and_after_expiry() {
        let now = Utc::now();
        let t = Tokens::from_set(set(3600), now);
        assert!(t.refresh_due(now + chrono::Duration::seconds(3600 - REFRESH_MARGIN_SECS)));
        assert!(t.refresh_due(now + chrono::Duration::seconds(3700)));
    }

    #[test]
    fn missing_lifetime_falls_back_to_an_hour() {
        let now = Utc::now();
        let t = Tokens::from_set(set(0), now);
        assert_eq!((t.expires_at - now).num_seconds(), 3600);
    }

    #[test]
    fn wipe_clears_both_tokens() {
        let mut t = Tokens::from_set(set(60), Utc::now());
        t.wipe();
        assert!(t.access.is_empty() && t.refresh.is_empty());
    }

    #[test]
    fn idle_lock_fires_at_fifteen_minutes_and_not_before() {
        let base = Instant::now();
        assert!(!idle_lock_due(base, base + Duration::from_secs(14 * 60 + 59), IDLE_LOCK));
        assert!(idle_lock_due(base, base + IDLE_LOCK, IDLE_LOCK));
        assert!(idle_lock_due(base, base + Duration::from_secs(3600), IDLE_LOCK));
    }
}
