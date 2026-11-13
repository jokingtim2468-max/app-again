//! Local feed for the Python engine: 127.0.0.1 only, GET only, JSON, one request per connection.
//!
//! GET /coins?active_since=SECONDS   coins with a trade in that window (default 600), rolling stats
//! GET /coin/<mint>                  one coin
//! GET /stats                        counts, estimated RAM, drops, event rate, connection state

use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use serde_json::{json, Value};

use crate::codec::{base58_decode_key, base58_encode};
use crate::state::{unfixed, Coin, Store, COIN_BYTES};
use crate::{now_secs, Shared};

pub fn serve(port: u16, shared: Arc<Mutex<Shared>>) -> std::io::Result<()> {
    let listener = TcpListener::bind(("127.0.0.1", port))?;
    std::thread::spawn(move || {
        for stream in listener.incoming().flatten() {
            let shared = Arc::clone(&shared);
            std::thread::spawn(move || handle(stream, &shared));
        }
    });
    Ok(())
}

fn handle(mut stream: TcpStream, shared: &Arc<Mutex<Shared>>) {
    let _ = stream.set_read_timeout(Some(Duration::from_secs(2)));
    let mut buf = [0u8; 2048];
    let mut len = 0;
    while len < buf.len() {
        match stream.read(&mut buf[len..]) {
            Ok(0) | Err(_) => break,
            Ok(n) => {
                len += n;
                if buf[..len].windows(4).any(|w| w == b"\r\n\r\n") {
                    break;
                }
            }
        }
    }
    let head = String::from_utf8_lossy(&buf[..len]);
    let line = head.lines().next().unwrap_or("");
    let mut parts = line.split(' ');
    let (status, body) = match (parts.next(), parts.next()) {
        (Some("GET"), Some(target)) => {
            let (path, query) = target.split_once('?').unwrap_or((target, ""));
            render(shared, path, query)
        }
        (Some(_), _) => (405, json!({"error": "GET only"})),
        _ => (400, json!({"error": "bad request"})),
    };
    let text = body.to_string();
    let reason = match status {
        200 => "OK",
        404 => "Not Found",
        405 => "Method Not Allowed",
        _ => "Bad Request",
    };
    let resp = format!(
        "HTTP/1.1 {status} {reason}\r\nContent-Type: application/json\r\nCache-Control: no-store\r\n\
         Content-Length: {}\r\nConnection: close\r\n\r\n{text}",
        text.len()
    );
    let _ = stream.write_all(resp.as_bytes());
}

/// Routes one GET. Returns (status, JSON body). Pure, so the tests call it without sockets.
pub fn render(shared: &Arc<Mutex<Shared>>, path: &str, query: &str) -> (u16, Value) {
    let now = now_secs();
    let Ok(mut s) = shared.lock() else {
        return (500, json!({"error": "state unavailable"}));
    };
    match path {
        "/coins" => {
            let active = query
                .split('&')
                .find_map(|kv| kv.strip_prefix("active_since="))
                .and_then(|v| v.parse::<u32>().ok())
                .unwrap_or(600)
                .clamp(1, 86_400);
            let coins: Vec<Value> = s
                .store
                .coins
                .values()
                .filter(|c| now.saturating_sub(c.last_trade) <= active)
                .map(|c| coin_json(c, now))
                .collect();
            (200, json!({"now": now, "active_since": active, "coins": coins}))
        }
        "/stats" => (200, s.stats_json(now)),
        p if p.starts_with("/coin/") => {
            let mint = &p["/coin/".len()..];
            let Some(key) = base58_decode_key(mint) else {
                return (404, json!({"error": "not a mint address"}));
            };
            match s.store.coins.get(&crate::state::key_of(&key)) {
                Some(c) if c.mint == key => (200, coin_json(c, now)),
                _ => (404, json!({"error": "not tracked"})),
            }
        }
        _ => (404, json!({"error": "unknown route"})),
    }
}

pub fn coin_json(c: &Coin, now: u32) -> Value {
    let w1 = Store::window(c, now, 60);
    let w5 = Store::window(c, now, 300);
    json!({
        "mint": base58_encode(&c.mint),
        "name": unfixed(&c.name),
        "symbol": unfixed(&c.symbol),
        "age_s": now.saturating_sub(c.created),
        "idle_s": now.saturating_sub(c.last_trade),
        "trades": c.total_trades,
        "price_sol": c.last_price as f64,
        "buys_1m": w1.buys, "sells_1m": w1.sells, "volume_sol_1m": round6(w1.volume_sol),
        "unique_buyers_1m": w1.unique_buyers,
        "buys_5m": w5.buys, "sells_5m": w5.sells, "volume_sol_5m": round6(w5.volume_sol),
        "unique_buyers_5m": w5.unique_buyers,
        "high_5m": w5.high, "low_5m": w5.low,
        "trades_truncated_5m": w5.truncated,
        "same_slot_buyers": c.early_len,
        "same_slot_overflow": c.early_overflow,
        "sniper_share": Store::sniper_share(c).map(round6),
        "creator_bought": c.creator_bought,
        "creator_sold": c.creator_sold,
        "bytes_per_coin": COIN_BYTES,
    })
}

fn round6(x: f64) -> f64 {
    (x * 1e6).round() / 1e6
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::state::Store;

    #[test]
    fn coins_route_filters_by_activity_and_coin_route_checks_the_mint() {
        let sh = Arc::new(Mutex::new(Shared::new(1800, 3072)));
        let now = now_secs();
        let mint = [41u8; 32];
        {
            let mut s = sh.lock().unwrap();
            s.store.on_create(now, 3, mint, [1u8; 32], "Route", "RT", 1_000_000);
            let mut u = [0u8; 32];
            u[0] = 5;
            s.store.on_trade(now, 3, mint, 200_000_000, 1000, true, u, 30_000_000_000, 1_000_000_000_000);
        }
        let (code, body) = render(&sh, "/coins", "active_since=600");
        assert_eq!(code, 200);
        let coins = body["coins"].as_array().unwrap();
        assert_eq!(coins.len(), 1);
        assert_eq!(coins[0]["symbol"], "RT");
        assert_eq!(coins[0]["buys_1m"], 1);
        assert_eq!(coins[0]["same_slot_buyers"], 1);
        assert_eq!(coins[0]["sniper_share"], json!(0.001));
        let addr = base58_encode(&mint);
        let (code, one) = render(&sh, &format!("/coin/{addr}"), "");
        assert_eq!(code, 200);
        assert_eq!(one["mint"], addr.as_str());
        assert_eq!(render(&sh, "/coin/notanaddress!", "").0, 404);
        // an idle window drops it from the list
        {
            let mut s = sh.lock().unwrap();
            s.store.coins.values_mut().for_each(|c| c.last_trade = now - 1000);
        }
        assert_eq!(render(&sh, "/coins", "active_since=600").1["coins"].as_array().unwrap().len(), 0);
        assert_eq!(render(&sh, "/coins", "active_since=3600").1["coins"].as_array().unwrap().len(), 1);
    }

    #[test]
    fn stats_and_unknown_routes() {
        let sh = Arc::new(Mutex::new(Shared::new(1800, 3072)));
        let (code, body) = render(&sh, "/stats", "");
        assert_eq!(code, 200);
        assert_eq!(body["coins"], 0);
        assert!(body.get("estimated_mb").is_some());
        assert_eq!(render(&sh, "/nope", "").0, 404);
    }
}
