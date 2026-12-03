//! Licence key rows as the admin API returns them, plus the status, masking
//! and filtering rules the Keys and Activity tabs use.
use chrono::{DateTime, Utc};
use serde_json::Value;

#[derive(Debug, Clone, Default, PartialEq)]
pub struct Key {
    pub key: String,
    pub tier: String,
    pub note: String,
    pub activated_at: Option<String>,
    pub expires_at: Option<String>,
    pub revoked: bool,
    pub email: Option<String>,
    pub device_linked: bool,
    pub device_ip: Option<String>,
    pub last_seen: Option<String>,
    pub session_live: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub struct ActivityEvent {
    pub at: String,
    pub kind: String,
    pub detail: String,
    pub ip: Option<String>,
    pub email: Option<String>,
}

fn text(v: &Value, field: &str) -> Option<String> {
    v.get(field).and_then(|x| x.as_str()).filter(|s| !s.is_empty()).map(str::to_string)
}

fn flag(v: &Value, field: &str) -> bool {
    v.get(field).and_then(|x| x.as_bool()).unwrap_or(false)
}

impl Key {
    /// Reads one row. Missing or unexpected fields become empty values rather
    /// than failing the whole list.
    pub fn from_value(v: &Value) -> Option<Key> {
        let key = text(v, "key")?;
        Some(Key {
            key,
            tier: text(v, "tier").unwrap_or_default(),
            note: text(v, "note").unwrap_or_default(),
            activated_at: text(v, "activated_at"),
            expires_at: text(v, "expires_at"),
            revoked: flag(v, "revoked"),
            email: text(v, "email"),
            device_linked: flag(v, "device_linked"),
            device_ip: text(v, "device_ip"),
            last_seen: text(v, "last_seen"),
            session_live: flag(v, "session_live"),
        })
    }
}

pub fn parse_keys(v: &Value) -> Vec<Key> {
    v.get("keys").and_then(|k| k.as_array()).map(|a| a.iter().filter_map(Key::from_value).collect()).unwrap_or_default()
}

/// The answer to "create": the server lists the new keys as plain strings.
/// Each becomes a fresh, unused key of the tier and note that were asked for.
pub fn parse_created(v: &Value, tier: &str, note: &str) -> Vec<Key> {
    v.get("keys")
        .and_then(|k| k.as_array())
        .map(|a| {
            a.iter()
                .filter_map(|e| match e.as_str() {
                    Some(key) => Some(Key {
                        key: key.to_string(),
                        tier: tier.to_string(),
                        note: note.to_string(),
                        activated_at: None,
                        expires_at: None,
                        revoked: false,
                        email: None,
                        device_linked: false,
                        device_ip: None,
                        last_seen: None,
                        session_live: false,
                    }),
                    None => Key::from_value(e),
                })
                .collect()
        })
        .unwrap_or_default()
}

pub fn parse_events(v: &Value) -> Vec<ActivityEvent> {
    v.get("events")
        .and_then(|k| k.as_array())
        .map(|a| {
            a.iter()
                .map(|e| ActivityEvent {
                    at: text(e, "at").unwrap_or_default(),
                    kind: text(e, "kind").unwrap_or_default(),
                    detail: text(e, "detail").unwrap_or_default(),
                    ip: text(e, "ip"),
                    email: text(e, "email"),
                })
                .collect()
        })
        .unwrap_or_default()
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Status {
    TurnedOff,
    Unused,
    Expired,
    /// Whole days left, rounded up, at least 1.
    ExpiresIn(i64),
    /// Lifetime key that is in use.
    Active,
}

impl Status {
    pub fn label(self) -> String {
        match self {
            Status::TurnedOff => "Turned off".into(),
            Status::Unused => "Unused".into(),
            Status::Expired => "Expired".into(),
            Status::ExpiresIn(d) => format!("Expires in {d}d"),
            Status::Active => "Active".into(),
        }
    }
}

fn parse_time(s: &Option<String>) -> Option<DateTime<Utc>> {
    s.as_deref().and_then(|s| DateTime::parse_from_rfc3339(s).ok()).map(|d| d.with_timezone(&Utc))
}

/// Works out a key's status from its flags and timestamps at `now`.
pub fn status(k: &Key, now: DateTime<Utc>) -> Status {
    if k.revoked {
        return Status::TurnedOff;
    }
    if k.activated_at.is_none() {
        return Status::Unused;
    }
    match parse_time(&k.expires_at) {
        None => Status::Active,
        Some(exp) if exp <= now => Status::Expired,
        Some(exp) => {
            let secs = (exp - now).num_seconds();
            Status::ExpiresIn((secs + 86_399) / 86_400)
        }
    }
}

/// Shows the start and end of a key, e.g. "GH-XXXX-...-ABCD". Never the whole key.
pub fn mask_key(key: &str) -> String {
    let parts: Vec<&str> = key.split('-').collect();
    if parts.len() >= 3 {
        format!("{}-XXXX-...-{}", parts[0], parts[parts.len() - 1])
    } else {
        let tail: String = key.chars().rev().take(4).collect::<Vec<_>>().into_iter().rev().collect();
        if tail.is_empty() {
            "****".into()
        } else {
            format!("...{tail}")
        }
    }
}

pub fn tier_label(tier: &str) -> String {
    match tier {
        "day" => "1 day".into(),
        "month" => "1 month".into(),
        "lifetime" => "Lifetime".into(),
        other => other.to_string(),
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StatusFilter {
    All,
    Unused,
    Active,
    Expired,
    TurnedOff,
}

impl StatusFilter {
    pub const ALL: [StatusFilter; 5] = [StatusFilter::All, StatusFilter::Unused, StatusFilter::Active, StatusFilter::Expired, StatusFilter::TurnedOff];

    pub fn label(self) -> &'static str {
        match self {
            StatusFilter::All => "All",
            StatusFilter::Unused => "Unused",
            StatusFilter::Active => "Active",
            StatusFilter::Expired => "Expired",
            StatusFilter::TurnedOff => "Turned off",
        }
    }

    fn accepts(self, s: Status) -> bool {
        match self {
            StatusFilter::All => true,
            StatusFilter::Unused => s == Status::Unused,
            StatusFilter::Active => matches!(s, Status::Active | Status::ExpiresIn(_)),
            StatusFilter::Expired => s == Status::Expired,
            StatusFilter::TurnedOff => s == Status::TurnedOff,
        }
    }
}

/// Text search (key, account, note, IP) plus the status filter.
pub fn matches(k: &Key, query: &str, filter: StatusFilter, now: DateTime<Utc>) -> bool {
    if !filter.accepts(status(k, now)) {
        return false;
    }
    let q = query.trim().to_lowercase();
    if q.is_empty() {
        return true;
    }
    [Some(k.key.as_str()), Some(k.note.as_str()), k.email.as_deref(), k.device_ip.as_deref()]
        .iter()
        .flatten()
        .any(|field| field.to_lowercase().contains(&q))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn created_keys_are_plain_strings() {
        let v = serde_json::json!({"ok": true, "keys": ["GH-AAAA-BBBB-CCCC-DDDD", "GH-1111-2222-3333-4444"]});
        let keys = parse_created(&v, "lifetime", "bob");
        assert_eq!(keys.len(), 2);
        assert_eq!(keys[0].key, "GH-AAAA-BBBB-CCCC-DDDD");
        assert_eq!(keys[1].tier, "lifetime");
        assert_eq!(keys[1].note, "bob");
    }
    use chrono::TimeZone;
    use serde_json::json;

    fn now() -> DateTime<Utc> {
        Utc.with_ymd_and_hms(2026, 12, 3, 12, 0, 0).unwrap()
    }

    fn key() -> Key {
        Key { key: "GH-AAAA-BBBB-CCCC-DDDD".into(), tier: "month".into(), ..Default::default() }
    }

    #[test]
    fn revoked_wins_over_everything() {
        let k = Key { revoked: true, activated_at: Some("2026-01-01T00:00:00Z".into()), expires_at: Some("2026-12-30T00:00:00Z".into()), ..key() };
        assert_eq!(status(&k, now()), Status::TurnedOff);
    }

    #[test]
    fn unused_until_activated() {
        assert_eq!(status(&key(), now()), Status::Unused);
    }

    #[test]
    fn lifetime_key_in_use_is_active() {
        let k = Key { activated_at: Some("2026-01-01T00:00:00Z".into()), tier: "lifetime".into(), ..key() };
        assert_eq!(status(&k, now()), Status::Active);
    }

    #[test]
    fn expiry_in_the_past_is_expired_and_exactly_now_too() {
        let k = Key { activated_at: Some("2026-11-01T00:00:00Z".into()), expires_at: Some("2026-12-03T12:00:00Z".into()), ..key() };
        assert_eq!(status(&k, now()), Status::Expired);
    }

    #[test]
    fn days_left_round_up_and_never_show_zero() {
        let activated = Some("2026-12-01T00:00:00Z".to_string());
        let in_two_and_a_bit = Key { activated_at: activated.clone(), expires_at: Some("2026-12-05T13:00:00Z".into()), ..key() };
        assert_eq!(status(&in_two_and_a_bit, now()), Status::ExpiresIn(3));
        let in_an_hour = Key { activated_at: activated, expires_at: Some("2026-12-03T13:00:00Z".into()), ..key() };
        assert_eq!(status(&in_an_hour, now()), Status::ExpiresIn(1));
    }

    #[test]
    fn keys_are_masked_to_their_ends() {
        assert_eq!(mask_key("GH-AAAA-BBBB-CCCC-DDDD"), "GH-XXXX-...-DDDD");
        assert_eq!(mask_key("abcdefgh"), "...efgh");
        assert_eq!(mask_key(""), "****");
        assert!(!mask_key("GH-AAAA-BBBB-CCCC-DDDD").contains("BBBB"));
    }

    #[test]
    fn tier_names_are_plain() {
        assert_eq!(tier_label("day"), "1 day");
        assert_eq!(tier_label("month"), "1 month");
        assert_eq!(tier_label("lifetime"), "Lifetime");
    }

    #[test]
    fn rows_parse_and_tolerate_missing_fields() {
        let v = json!({"keys": [
            {"key": "GH-1", "tier": "day", "revoked": false, "device_linked": true, "device_ip": "1.2.3.4"},
            {"tier": "day"},
            {"key": "GH-2", "revoked": null, "session_live": true}
        ]});
        let keys = parse_keys(&v);
        assert_eq!(keys.len(), 2, "a row without a key is skipped");
        assert!(keys[0].device_linked);
        assert_eq!(keys[0].device_ip.as_deref(), Some("1.2.3.4"));
        assert!(keys[1].session_live && !keys[1].revoked);
    }

    #[test]
    fn filter_and_search_combine() {
        let unused = key();
        let expired = Key { key: "GH-ZZZZ-YYYY-XXXX-WWWW".into(), activated_at: Some("2026-01-01T00:00:00Z".into()), expires_at: Some("2026-02-01T00:00:00Z".into()), email: Some("owner@example.com".into()), ..key() };
        assert!(matches(&unused, "", StatusFilter::All, now()));
        assert!(matches(&unused, "", StatusFilter::Unused, now()));
        assert!(!matches(&unused, "", StatusFilter::Expired, now()));
        assert!(matches(&expired, "OWNER@", StatusFilter::Expired, now()));
        assert!(!matches(&expired, "nobody", StatusFilter::All, now()));
    }
}
