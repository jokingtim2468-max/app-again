//! Offline test backend. With GREENHOUSE_OFFLINE=1 set, every admin call is
//! answered here from memory instead of the Greenhouse server, so the whole
//! dashboard can be tried without touching real keys. Nothing is saved.

use std::sync::Mutex;

use serde_json::{json, Value};

struct Store {
    keys: Vec<Value>,
    events: Vec<Value>,
    bans: Vec<Value>,
    next: u64,
}

static STORE: Mutex<Option<Store>> = Mutex::new(None);

pub fn enabled() -> bool {
    std::env::var("GREENHOUSE_OFFLINE").map(|v| v == "1").unwrap_or(false)
}

fn now() -> String {
    chrono::Utc::now().to_rfc3339()
}

fn new_key(n: u64) -> String {
    let h = format!("{:016X}", n.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ 0xA5A5_5A5A_1234_5678);
    format!("GH-{}-{}-{}-{}", &h[0..4], &h[4..8], &h[8..12], &h[12..16])
}

fn seed() -> Store {
    let mut s = Store { keys: Vec::new(), events: Vec::new(), bans: Vec::new(), next: 1 };
    let samples = [
        ("lifetime", "owner (offline sample)", Some("owner@example.com"), true, false),
        ("month", "sample: in use", Some("buyer@example.com"), true, false),
        ("day", "sample: unused", None, false, false),
        ("month", "sample: turned off", None, false, true),
    ];
    for (tier, note, email, linked, revoked) in samples {
        let key = new_key(s.next);
        s.next += 1;
        s.keys.push(json!({
            "key": key, "tier": tier, "note": note, "email": email,
            "activated_at": email.map(|_| now()), "expires_at": null, "revoked": revoked,
            "device_linked": linked, "device_ip": if linked { Some("203.0.113.7") } else { None },
            "last_seen": email.map(|_| now()), "session_live": false, "created_at": now(),
        }));
    }
    s.bans.push(json!({"id": 1, "user_id": null, "email": "guesser@example.com", "hwid": "abc", "ip": "198.51.100.9", "reason": "key guessing", "created_at": now()}));
    s
}

fn event(s: &mut Store, kind: &str, detail: &str) {
    s.events.insert(0, json!({"at": now(), "kind": kind, "detail": detail, "ip": "127.0.0.1", "email": "Owner"}));
}

/// Answers one admin call like the server would.
pub fn call(action: &str, args: &Value) -> Value {
    let mut guard = STORE.lock().unwrap_or_else(|p| p.into_inner());
    let s = guard.get_or_insert_with(seed);
    let key = args.get("key").and_then(|k| k.as_str()).unwrap_or_default().to_string();
    match action {
        "whoami" => json!({"ok": true, "email": "Owner (offline)", "admin": true, "aal": "aal2"}),
        "list" => json!({"ok": true, "keys": s.keys}),
        "events" => json!({"ok": true, "events": s.events}),
        "bans" => json!({"ok": true, "bans": s.bans}),
        "unban" => {
            let id = args.get("id").and_then(|v| v.as_i64().or_else(|| v.as_str().and_then(|t| t.parse().ok()))).unwrap_or(0);
            s.bans.retain(|b| b.get("id").and_then(|v| v.as_i64()) != Some(id));
            event(s, "admin_unban", &id.to_string());
            json!({"ok": true, "message": "Ban lifted"})
        }
        "create" => {
            let tier = args.get("tier").and_then(|v| v.as_str()).unwrap_or("day").to_string();
            if !["day", "month", "lifetime"].contains(&tier.as_str()) {
                return json!({"ok": false, "message": "Pick day, month or lifetime."});
            }
            let n = args.get("count").and_then(|v| v.as_i64()).unwrap_or(1).clamp(1, 100);
            let note = args.get("note").and_then(|v| v.as_str()).unwrap_or_default().to_string();
            let mut out = Vec::new();
            for _ in 0..n {
                let k = new_key(s.next);
                s.next += 1;
                s.keys.insert(0, json!({
                    "key": k, "tier": tier, "note": if note.is_empty() { Value::Null } else { json!(note) },
                    "email": null, "activated_at": null, "expires_at": null, "revoked": false,
                    "device_linked": false, "device_ip": null, "last_seen": null, "session_live": false, "created_at": now(),
                }));
                out.push(k);
            }
            event(s, "admin_create", &format!("{n} {tier}"));
            json!({"ok": true, "keys": out})
        }
        "delete" | "revoke" | "restore" | "note" | "extend" | "reset_device" | "end_session" => {
            let Some(i) = s.keys.iter().position(|k| k.get("key").and_then(|v| v.as_str()) == Some(key.as_str())) else {
                return json!({"ok": false, "message": "That key does not exist."});
            };
            match action {
                "delete" => {
                    s.keys.remove(i);
                }
                "revoke" => s.keys[i]["revoked"] = json!(true),
                "restore" => s.keys[i]["revoked"] = json!(false),
                "note" => s.keys[i]["note"] = args.get("note").cloned().unwrap_or(Value::Null),
                "extend" => {
                    if s.keys[i]["tier"] == "lifetime" {
                        return json!({"ok": false, "message": "Lifetime keys never run out."});
                    }
                    if s.keys[i]["activated_at"].is_null() {
                        return json!({"ok": false, "message": "This key is not used yet. Its time starts when someone redeems it."});
                    }
                    let days = args.get("days").and_then(|v| v.as_i64()).unwrap_or(1);
                    s.keys[i]["expires_at"] = json!((chrono::Utc::now() + chrono::Duration::days(days)).to_rfc3339());
                }
                "reset_device" => {
                    s.keys[i]["device_linked"] = json!(false);
                    s.keys[i]["device_ip"] = Value::Null;
                }
                _ => s.keys[i]["session_live"] = json!(false),
            }
            event(s, &format!("admin_{action}"), &key);
            json!({"ok": true})
        }
        _ => json!({"ok": false, "message": "Unknown action."}),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn offline_store_creates_lists_and_deletes() {
        let made = call("create", &json!({"tier": "month", "count": 3, "note": "t"}));
        let keys: Vec<String> = made["keys"].as_array().unwrap().iter().map(|k| k.as_str().unwrap().to_string()).collect();
        assert_eq!(keys.len(), 3);
        let listed = call("list", &json!({}));
        assert!(listed["keys"].as_array().unwrap().iter().any(|k| k["key"] == keys[0]));
        assert_eq!(call("delete", &json!({"key": keys[0]}))["ok"], true);
        assert_eq!(call("delete", &json!({"key": keys[0]}))["ok"], false);
        assert_eq!(call("revoke", &json!({"key": keys[1]}))["ok"], true);
        let listed = call("list", &json!({}));
        let k1 = listed["keys"].as_array().unwrap().iter().find(|k| k["key"] == keys[1]).unwrap().clone();
        assert_eq!(k1["revoked"], true);
    }
}
