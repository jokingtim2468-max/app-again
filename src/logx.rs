//! Logging: a rotating file on disk plus a short in-memory list the Log panel shows.
use std::collections::VecDeque;
use std::fs::{self, File, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Mutex, OnceLock};

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
pub enum Level {
    Debug,
    Info,
    Warn,
    Error,
}

impl Level {
    fn tag(self) -> &'static str {
        match self {
            Level::Debug => "DEBUG",
            Level::Info => "INFO",
            Level::Warn => "WARN",
            Level::Error => "ERROR",
        }
    }
}

struct Logger {
    file: Mutex<Option<File>>,
    mem: Mutex<VecDeque<(Level, String)>>,
    path: PathBuf,
}

static LOG: OnceLock<Logger> = OnceLock::new();
static VERSION: AtomicU64 = AtomicU64::new(0);
const MAX_BYTES: u64 = 1_000_000;
const KEEP: u32 = 5;
const MEM_LINES: usize = 500;

fn rotate(path: &Path) {
    if fs::metadata(path).map(|m| m.len() < MAX_BYTES).unwrap_or(true) {
        return;
    }
    for i in (1..KEEP).rev() {
        let _ = fs::rename(path.with_extension(format!("log.{i}")), path.with_extension(format!("log.{}", i + 1)));
    }
    let _ = fs::rename(path, path.with_extension("log.1"));
}

/// Opens the log file in `dir`. Returns the file path.
pub fn init(dir: &Path) -> PathBuf {
    let _ = fs::create_dir_all(dir);
    let path = dir.join("strecher.log");
    rotate(&path);
    let file = OpenOptions::new().create(true).append(true).open(&path).ok();
    let _ = LOG.set(Logger { file: Mutex::new(file), mem: Mutex::new(VecDeque::new()), path: path.clone() });
    path
}

pub fn path() -> Option<PathBuf> {
    LOG.get().map(|l| l.path.clone())
}

pub fn write(level: Level, msg: String) {
    let now = chrono::Local::now();
    let Some(l) = LOG.get() else {
        eprintln!("{} {msg}", level.tag());
        return;
    };
    if let Ok(mut f) = l.file.lock() {
        if let Some(f) = f.as_mut() {
            let _ = writeln!(f, "{}  {:<5}  {msg}", now.format("%Y-%m-%d %H:%M:%S%.3f"), level.tag());
        }
    }
    if cfg!(debug_assertions) {
        eprintln!("{}  {:<5}  {msg}", now.format("%H:%M:%S"), level.tag());
    }
    if level >= Level::Info {
        if let Ok(mut m) = l.mem.lock() {
            m.push_back((level, format!("{}  {msg}", now.format("%H:%M:%S"))));
            while m.len() > MEM_LINES {
                m.pop_front();
            }
        }
        VERSION.fetch_add(1, Ordering::Relaxed);
    }
}

/// Bumps every time a line is added, so the UI only copies the list when it changed.
pub fn version() -> u64 {
    VERSION.load(Ordering::Relaxed)
}

pub fn recent() -> Vec<(Level, String)> {
    LOG.get().and_then(|l| l.mem.lock().ok().map(|m| m.iter().cloned().collect())).unwrap_or_default()
}

#[macro_export]
macro_rules! linfo { ($($t:tt)*) => { $crate::logx::write($crate::logx::Level::Info, format!($($t)*)) } }
#[macro_export]
macro_rules! lwarn { ($($t:tt)*) => { $crate::logx::write($crate::logx::Level::Warn, format!($($t)*)) } }
#[macro_export]
macro_rules! lerror { ($($t:tt)*) => { $crate::logx::write($crate::logx::Level::Error, format!($($t)*)) } }
#[macro_export]
macro_rules! ldebug { ($($t:tt)*) => { $crate::logx::write($crate::logx::Level::Debug, format!($($t)*)) } }
