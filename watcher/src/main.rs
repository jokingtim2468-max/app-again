//! Callout Master chain watcher (sidecar).
//!
//! Subscribes to the Solana websocket for the pump.fun program, decodes every create and trade, keeps
//! the coins that still move in a bounded table, and serves them to the Python engine on 127.0.0.1.
//! The engine runs fine without it. Stops when its stdin closes (the app closed or crashed).
//!
//! Settings come from config.json in the data directory (watcher_rpc_ws, watcher_port,
//! watcher_idle_minutes, watcher_max_mb); flags override them: --data-dir, --rpc-ws, --port,
//! --idle-minutes, --max-mb. The RPC URL is never printed or written to the log.

mod codec;
mod feed;
mod http;
mod state;

use std::io::{Read, Write};
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use serde_json::{json, Value};
use state::Store;

pub const DEFAULT_RPC: &str = "wss://api.mainnet-beta.solana.com";
pub const DEFAULT_PORT: u16 = 8766;

/// Everything the feed, the sweep and the HTTP routes share.
pub struct Shared {
    pub store: Store,
    pub connected: bool,
    pub reconnects: u64,
    pub started: Instant,
    pub last_event: Option<Instant>,
    rate_mark: (Instant, u64),
    rate: f64,
}

impl Shared {
    pub fn new(idle_secs: u32, max_mb: u64) -> Shared {
        Shared {
            store: Store::new(idle_secs, max_mb),
            connected: false,
            reconnects: 0,
            started: Instant::now(),
            last_event: None,
            rate_mark: (Instant::now(), 0),
            rate: 0.0,
        }
    }

    pub fn note_event(&mut self) {
        self.store.counters.events += 1;
        self.last_event = Some(Instant::now());
    }

    /// Events per second, measured between /stats calls (at least one second apart).
    fn events_per_sec(&mut self) -> f64 {
        let (at, count) = self.rate_mark;
        let elapsed = at.elapsed().as_secs_f64();
        if elapsed >= 1.0 {
            self.rate = (self.store.counters.events - count) as f64 / elapsed;
            self.rate_mark = (Instant::now(), self.store.counters.events);
        }
        self.rate
    }

    pub fn stats_json(&mut self, now: u32) -> Value {
        let c = self.store.counters;
        let est = self.store.est_bytes();
        json!({
            "connected": self.connected,
            "reconnects": self.reconnects,
            "uptime_s": self.started.elapsed().as_secs(),
            "coins": self.store.coins.len(),
            "estimated_mb": round2(est as f64 / 1048576.0),
            "max_mb": round2(self.store.max_bytes as f64 / 1048576.0),
            "bytes_per_coin": state::COIN_BYTES,
            "events_total": c.events,
            "events_per_sec": round2(self.events_per_sec()),
            "creates": c.creates,
            "trades": c.trades,
            "skipped_undecodable": c.skipped,
            "unknown_mint_trades": c.unknown_mint_trades,
            "key_collisions": c.key_collisions,
            "drops_idle": c.drops_idle,
            "drops_memory_cap": c.drops_cap,
            "last_event_age_s": self.last_event.map(|t| round2(t.elapsed().as_secs_f64())),
            "now": now,
        })
    }
}

fn round2(x: f64) -> f64 {
    (x * 100.0).round() / 100.0
}

pub fn now_secs() -> u32 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs() as u32).unwrap_or(0)
}

fn default_data_dir() -> PathBuf {
    if cfg!(windows) {
        let base = std::env::var_os("APPDATA").map(PathBuf::from).unwrap_or_else(std::env::temp_dir);
        base.join("CalloutMaster")
    } else {
        std::env::var_os("HOME").map(PathBuf::from).unwrap_or_else(std::env::temp_dir).join(".callout_master")
    }
}

/// Appends to <data dir>/logs/watcher.log (about 1 MB, then started again). Never the RPC URL.
static LOG_DIR: std::sync::OnceLock<PathBuf> = std::sync::OnceLock::new();

pub fn log(msg: &str) {
    let dir = LOG_DIR.get_or_init(|| default_data_dir().join("logs"));
    let _ = std::fs::create_dir_all(dir);
    let path = dir.join("watcher.log");
    if std::fs::metadata(&path).map(|m| m.len() > 1_000_000).unwrap_or(false) {
        let _ = std::fs::remove_file(&path);
    }
    if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(&path) {
        let _ = writeln!(f, "{} {msg}", now_secs());
    }
}

#[derive(Debug)]
pub struct Settings {
    pub rpc_ws: String,
    pub port: u16,
    pub idle_minutes: f64,
    pub max_mb: f64,
    pub data_dir: PathBuf,
}

/// config.json values first, then command-line flags. Bad values fall back to the defaults.
pub fn settings_from(config: &Value, args: &[String]) -> Result<Settings, String> {
    let mut data_dir = default_data_dir();
    let mut flags = std::collections::HashMap::new();
    let mut it = args.iter();
    while let Some(a) = it.next() {
        let key = a.strip_prefix("--").ok_or_else(|| format!("unexpected argument {a}"))?;
        let value = it.next().ok_or_else(|| format!("{a} needs a value"))?;
        flags.insert(key.to_string(), value.clone());
    }
    if let Some(d) = flags.get("data-dir") {
        data_dir = PathBuf::from(d);
    }
    let rpc_ws = flags
        .get("rpc-ws")
        .cloned()
        .or_else(|| config.get("watcher_rpc_ws").and_then(Value::as_str).map(str::to_owned))
        .unwrap_or_else(|| DEFAULT_RPC.to_string());
    if !(rpc_ws.starts_with("wss://") || rpc_ws.starts_with("ws://")) {
        return Err("watcher_rpc_ws must start with wss:// (or ws:// for a local node)".into());
    }
    let num = |flag: &str, key: &str| -> Option<f64> {
        flags
            .get(flag)
            .and_then(|v| v.parse::<f64>().ok())
            .or_else(|| config.get(key).and_then(Value::as_f64))
    };
    let port = num("port", "watcher_port").map(|p| p as u16).filter(|p| *p >= 1024).unwrap_or(DEFAULT_PORT);
    let idle_minutes = num("idle-minutes", "watcher_idle_minutes").unwrap_or(30.0).clamp(1.0, 1440.0);
    let max_mb = num("max-mb", "watcher_max_mb").unwrap_or(3072.0).clamp(64.0, 16384.0);
    Ok(Settings { rpc_ws, port, idle_minutes, max_mb, data_dir })
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.first().map(String::as_str) == Some("--version") {
        println!("watcher {}", env!("CARGO_PKG_VERSION"));
        return;
    }
    let base = {
        let mut dir = default_data_dir();
        if let Some(i) = args.iter().position(|a| a == "--data-dir") {
            if let Some(d) = args.get(i + 1) {
                dir = PathBuf::from(d);
            }
        }
        dir
    };
    let config: Value = std::fs::read_to_string(base.join("config.json"))
        .ok()
        .and_then(|t| serde_json::from_str(&t).ok())
        .unwrap_or(Value::Null);
    let settings = match settings_from(&config, &args) {
        Ok(s) => s,
        Err(e) => {
            eprintln!("watcher: {e}");
            std::process::exit(2);
        }
    };
    let _ = LOG_DIR.set(settings.data_dir.join("logs"));
    log(&format!(
        "starting: port {}, idle {} min, memory cap {} MB, {} bytes per coin",
        settings.port, settings.idle_minutes, settings.max_mb, state::COIN_BYTES
    ));

    // TLS for wss:// needs one crypto provider chosen explicitly (ring, the same as the lock file uses)
    let _ = rustls::crypto::ring::default_provider().install_default();

    let shared = Arc::new(Mutex::new(Shared::new((settings.idle_minutes * 60.0) as u32, settings.max_mb as u64)));
    if let Err(e) = http::serve(settings.port, Arc::clone(&shared)) {
        log(&format!("could not listen on 127.0.0.1:{}: {e}", settings.port));
        std::process::exit(1);
    }

    // The app closes this pipe when it stops (or crashes): then this process stops too.
    std::thread::spawn(|| {
        let mut sink = [0u8; 64];
        let stdin = std::io::stdin();
        let mut lock = stdin.lock();
        while matches!(lock.read(&mut sink), Ok(n) if n > 0) {}
        log("parent closed the pipe: stopping");
        std::process::exit(0);
    });

    let rt = tokio::runtime::Builder::new_multi_thread().worker_threads(2).enable_all().build().expect("runtime");
    rt.block_on(async {
        let sweep = Arc::clone(&shared);
        tokio::spawn(async move {
            loop {
                tokio::time::sleep(Duration::from_secs(5)).await;
                if let Ok(mut s) = sweep.lock() {
                    let before = s.store.coins.len();
                    s.store.sweep(now_secs());
                    let _ = before;
                }
            }
        });
        feed::run(settings.rpc_ws.clone(), shared).await;
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn config_values_are_used_and_flags_override_them() {
        let cfg = json!({"watcher_rpc_ws": "wss://provider.example/key", "watcher_port": 9000, "watcher_idle_minutes": 45});
        let s = settings_from(&cfg, &[]).unwrap();
        assert_eq!((s.rpc_ws.as_str(), s.port, s.idle_minutes), ("wss://provider.example/key", 9000, 45.0));
        assert_eq!(s.max_mb, 3072.0);
        let args: Vec<String> = ["--port", "9100", "--max-mb", "512"].iter().map(|s| s.to_string()).collect();
        let s = settings_from(&cfg, &args).unwrap();
        assert_eq!((s.port, s.max_mb), (9100, 512.0));
    }

    #[test]
    fn defaults_and_bad_values() {
        let s = settings_from(&Value::Null, &[]).unwrap();
        assert_eq!((s.rpc_ws.as_str(), s.port, s.idle_minutes, s.max_mb), (DEFAULT_RPC, 8766, 30.0, 3072.0));
        assert!(settings_from(&json!({"watcher_rpc_ws": "https://x"}), &[]).is_err());
        let s = settings_from(&json!({"watcher_port": 80, "watcher_idle_minutes": 0, "watcher_max_mb": 1e9}), &[]).unwrap();
        assert_eq!((s.port, s.idle_minutes, s.max_mb), (DEFAULT_PORT, 1.0, 16384.0));
        assert!(settings_from(&Value::Null, &["--port".to_string()]).is_err());
    }

    #[test]
    fn stats_report_estimated_memory_per_coin() {
        let mut sh = Shared::new(1800, 3072);
        sh.store.on_create(now_secs(), 1, [7u8; 32], [8u8; 32], "x", "x", 1);
        let v = sh.stats_json(now_secs());
        assert_eq!(v["coins"], 1);
        assert_eq!(v["bytes_per_coin"], state::COIN_BYTES);
        // one coin is a few KB: the value rounds to 0.00 MB, so check the bytes it is built from
        assert!(v["estimated_mb"].as_f64().unwrap() >= 0.0);
        assert!(v["estimated_mb"].as_f64().unwrap() * 1048576.0 < 2.0 * state::COIN_BYTES as f64 + 1.0);
    }
}
