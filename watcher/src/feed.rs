//! Solana websocket feed: logsSubscribe on the pump.fun program, with reconnect and backoff.
//! The URL (it may carry the user's provider key) is never logged: errors have it replaced.

use std::sync::{Arc, Mutex};
use std::time::Duration;

use futures_util::{SinkExt, StreamExt};
use serde_json::{json, Value};
use tokio_tungstenite::tungstenite::Message;

use crate::codec::{self, Event, PUMP_PROGRAM};
use crate::{now_secs, Shared};

pub async fn run(url: String, shared: Arc<Mutex<Shared>>) {
    let mut backoff = 2u64;
    loop {
        let before = shared.lock().map(|s| s.store.counters.events).unwrap_or(0);
        if let Err(msg) = connect_once(&url, &shared).await {
            crate::log(&msg.replace(&url, "<rpc url>"));
        }
        let got_events = shared.lock().map(|s| s.store.counters.events > before).unwrap_or(false);
        if let Ok(mut s) = shared.lock() {
            s.connected = false;
            s.reconnects += 1;
        }
        backoff = if got_events { 2 } else { (backoff * 2).min(60) };
        tokio::time::sleep(Duration::from_secs(backoff)).await;
    }
}

async fn connect_once(url: &str, shared: &Arc<Mutex<Shared>>) -> Result<(), String> {
    let (ws, _) = tokio_tungstenite::connect_async(url)
        .await
        .map_err(|e| format!("connect failed: {e}"))?;
    let (mut write, mut read) = ws.split();
    let sub = json!({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "logsSubscribe",
        "params": [{ "mentions": [PUMP_PROGRAM] }, { "commitment": "processed" }]
    });
    write.send(Message::Text(sub.to_string().into())).await.map_err(|e| format!("subscribe failed: {e}"))?;
    crate::log("connected, subscribed to pump.fun logs");
    if let Ok(mut s) = shared.lock() {
        s.connected = true;
    }
    while let Some(msg) = read.next().await {
        match msg.map_err(|e| format!("read failed: {e}"))? {
            Message::Text(t) => {
                handle_text(&t, shared);
            }
            Message::Close(_) => return Err("server closed the connection".into()),
            _ => {} // ping/pong are answered by the library; binary is not used by this protocol
        }
    }
    Err("stream ended".into())
}

/// Handles one JSON-RPC message. Returns how many events it applied (for tests).
pub fn handle_text(text: &str, shared: &Arc<Mutex<Shared>>) -> usize {
    let Ok(v) = serde_json::from_str::<Value>(text) else { return 0 };
    if v.get("method").and_then(Value::as_str) != Some("logsNotification") {
        if let Some(err) = v.get("error") {
            crate::log(&format!("rpc error: {}", err.get("message").and_then(Value::as_str).unwrap_or("?")));
        }
        return 0;
    }
    let result = &v["params"]["result"];
    let slot = result["context"]["slot"].as_u64().unwrap_or(0);
    let value = &result["value"];
    if !value["err"].is_null() {
        return 0; // failed transactions emit no pump.fun events we trust
    }
    // borrowed straight from the parsed message: no copy of each log line
    let lines: Vec<&str> = value["logs"]
        .as_array()
        .map(|a| a.iter().filter_map(Value::as_str).collect())
        .unwrap_or_default();
    let (events, skipped, first_bad) = codec::parse_logs(&lines);
    let now = now_secs();
    let Ok(mut s) = shared.lock() else { return 0 };
    s.note_event();
    if skipped > 0 && s.store.counters.skipped < 20 {
        // the first few only: enough to see which layout changed, not a log flood
        crate::log(&format!("undecodable pump.fun event: {}", first_bad.unwrap_or_default()));
    }
    s.store.counters.skipped += skipped as u64;
    let mut applied = 0;
    for e in events {
        let ok = match e {
            Event::Create { mint, creator, name, symbol, total_supply } => {
                s.store.on_create(now, slot, mint, creator, &name, &symbol, total_supply)
            }
            Event::Trade { mint, sol, tokens, is_buy, user, virtual_sol, virtual_tokens } => {
                s.store.on_trade(now, slot, mint, sol, tokens, is_buy, user, virtual_sol, virtual_tokens)
            }
        };
        applied += ok as usize;
    }
    applied
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::state::key_of;

    fn shared() -> Arc<Mutex<Shared>> {
        Arc::new(Mutex::new(Shared::new(1800, 3072)))
    }

    /// base64 of a Borsh payload: discriminator + body, built the same way the program does
    fn b64(bytes: &[u8]) -> String {
        const T: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        let mut s = String::new();
        for c in bytes.chunks(3) {
            let n = (c[0] as u32) << 16 | (*c.get(1).unwrap_or(&0) as u32) << 8 | *c.get(2).unwrap_or(&0) as u32;
            for i in 0..4 {
                if i <= c.len() {
                    s.push(T[((n >> (18 - 6 * i)) & 63) as usize] as char);
                } else {
                    s.push('=');
                }
            }
        }
        s
    }

    fn create_payload(mint: [u8; 32], creator: [u8; 32]) -> Vec<u8> {
        let mut v = codec::CREATE_DISC.to_vec();
        for s in ["Feed Coin", "FC", "u"] {
            v.extend_from_slice(&(s.len() as u32).to_le_bytes());
            v.extend_from_slice(s.as_bytes());
        }
        v.extend_from_slice(&mint);
        v.extend_from_slice(&[1u8; 32]);
        v.extend_from_slice(&creator);
        v.extend_from_slice(&creator);
        v.extend_from_slice(&0i64.to_le_bytes());
        for n in [1u64, 2, 3, 1_000_000] {
            v.extend_from_slice(&n.to_le_bytes());
        }
        v
    }

    fn trade_payload(mint: [u8; 32], user: [u8; 32], tokens: u64, buy: bool) -> Vec<u8> {
        let mut v = codec::TRADE_DISC.to_vec();
        v.extend_from_slice(&mint);
        v.extend_from_slice(&100_000_000u64.to_le_bytes());
        v.extend_from_slice(&tokens.to_le_bytes());
        v.push(buy as u8);
        v.extend_from_slice(&user);
        v.extend_from_slice(&0i64.to_le_bytes());
        v.extend_from_slice(&30_000_000_000u64.to_le_bytes());
        v.extend_from_slice(&1_000_000_000_000u64.to_le_bytes());
        v
    }

    fn notification(slot: u64, err: Value, logs: Vec<String>) -> String {
        json!({"jsonrpc":"2.0","method":"logsNotification","params":{
            "result":{"context":{"slot":slot},"value":{"signature":"sig","err":err,"logs":logs}},
            "subscription":7}}).to_string()
    }

    #[test]
    fn create_then_trades_from_a_notification() {
        let sh = shared();
        let mint = [11u8; 32];
        let creator = [12u8; 32];
        let user = [13u8; 32];
        let create = notification(500, Value::Null, vec![
            "Program 6EF8 invoke [1]".into(),
            format!("Program data: {}", b64(&create_payload(mint, creator))),
        ]);
        assert_eq!(handle_text(&create, &sh), 1);
        let buy = notification(500, Value::Null, vec![format!("Program data: {}", b64(&trade_payload(mint, user, 5, true)))]);
        assert_eq!(handle_text(&buy, &sh), 1);
        let s = sh.lock().unwrap();
        let c = s.store.coins.get(&key_of(&mint)).expect("coin tracked");
        assert_eq!(c.create_slot, 500);
        assert_eq!(c.early_len, 1, "buy in the create slot is an early buyer");
        assert_eq!(s.store.counters.events, 2);
    }

    #[test]
    fn failed_transactions_and_other_methods_are_ignored() {
        let sh = shared();
        let mint = [21u8; 32];
        let failed = notification(1, json!({"InstructionError": [0, "Custom"]}),
            vec![format!("Program data: {}", b64(&create_payload(mint, [1u8; 32])))]);
        assert_eq!(handle_text(&failed, &sh), 0);
        assert_eq!(handle_text(r#"{"jsonrpc":"2.0","id":1,"result":42}"#, &sh), 0);
        assert_eq!(handle_text("not json", &sh), 0);
        assert!(sh.lock().unwrap().store.coins.is_empty());
    }

    #[test]
    fn trade_for_an_unseen_mint_is_counted_not_tracked() {
        let sh = shared();
        let n = notification(9, Value::Null, vec![format!("Program data: {}", b64(&trade_payload([31u8; 32], [1u8; 32], 1, true)))]);
        assert_eq!(handle_text(&n, &sh), 0);
        let s = sh.lock().unwrap();
        assert_eq!(s.store.counters.unknown_mint_trades, 1);
        assert!(s.store.coins.is_empty());
    }
}
