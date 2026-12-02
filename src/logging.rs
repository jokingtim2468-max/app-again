//! Logging: a `log::Log` that writes to <data>/logs/remouse-harvest.log,
//! rotating at 1 MB and keeping 4 old files (.1 to .4), and keeps the last
//! 500 lines in memory for the Log tab.
use std::collections::VecDeque;
use std::fs::{self, File, OpenOptions};
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

pub const MAX_FILE_BYTES: u64 = 1024 * 1024;
pub const KEPT_FILES: usize = 4;
pub const RING_LINES: usize = 500;
pub const LOG_FILE_NAME: &str = "remouse-harvest.log";

pub type Ring = Arc<Mutex<VecDeque<String>>>;

/// Appends lines to a file and rotates it when it would pass `max_bytes`.
pub struct RotatingFile {
    path: PathBuf,
    max_bytes: u64,
    keep: usize,
    file: Option<File>,
    size: u64,
}

impl RotatingFile {
    pub fn open(path: PathBuf, max_bytes: u64, keep: usize) -> io::Result<Self> {
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent)?;
        }
        let size = fs::metadata(&path).map(|m| m.len()).unwrap_or(0);
        let file = OpenOptions::new().create(true).append(true).open(&path)?;
        Ok(Self { path, max_bytes, keep, file: Some(file), size })
    }

    fn numbered(&self, n: usize) -> PathBuf {
        let mut name = self.path.file_name().unwrap_or_default().to_os_string();
        name.push(format!(".{n}"));
        self.path.with_file_name(name)
    }

    fn rotate(&mut self) -> io::Result<()> {
        self.file = None;
        let _ = fs::remove_file(self.numbered(self.keep));
        for n in (1..self.keep).rev() {
            let from = self.numbered(n);
            if from.exists() {
                fs::rename(&from, self.numbered(n + 1))?;
            }
        }
        if self.path.exists() {
            fs::rename(&self.path, self.numbered(1))?;
        }
        self.file = Some(OpenOptions::new().create(true).append(true).open(&self.path)?);
        self.size = 0;
        Ok(())
    }

    pub fn write_line(&mut self, line: &str) -> io::Result<()> {
        let add = line.len() as u64 + 1;
        if self.size > 0 && self.size + add > self.max_bytes {
            self.rotate()?;
        }
        let file = self.file.as_mut().ok_or_else(|| io::Error::other("log file is closed"))?;
        file.write_all(line.as_bytes())?;
        file.write_all(b"\n")?;
        self.size += add;
        Ok(())
    }
}

fn push_ring(ring: &Ring, line: String) {
    if let Ok(mut lines) = ring.lock() {
        if lines.len() == RING_LINES {
            lines.pop_front();
        }
        lines.push_back(line);
    }
}

pub struct Logger {
    file: Mutex<Option<RotatingFile>>,
    ring: Ring,
}

impl Logger {
    pub fn new(file: Option<RotatingFile>, ring: Ring) -> Self {
        Self { file: Mutex::new(file), ring }
    }

    fn format(record: &log::Record) -> String {
        format!(
            "{} {:<5} [{}] {}",
            chrono::Local::now().format("%Y-%m-%d %H:%M:%S%.3f"),
            record.level(),
            record.target(),
            record.args()
        )
    }
}

impl log::Log for Logger {
    fn enabled(&self, metadata: &log::Metadata) -> bool {
        metadata.level() <= log::Level::Info
    }

    fn log(&self, record: &log::Record) {
        if !self.enabled(record.metadata()) {
            return;
        }
        let line = Self::format(record);
        if let Ok(mut file) = self.file.lock() {
            if let Some(f) = file.as_mut() {
                // A failed write must not panic inside the logger.
                let _ = f.write_line(&line);
            }
        }
        push_ring(&self.ring, line);
    }

    fn flush(&self) {
        if let Ok(mut file) = self.file.lock() {
            if let Some(f) = file.as_mut() {
                if let Some(h) = f.file.as_mut() {
                    let _ = h.flush();
                }
            }
        }
    }
}

/// Installs the logger. Returns the in-memory ring for the Log tab and the
/// log file path. Call once at startup.
pub fn init(logs_dir: &Path) -> Result<(Ring, PathBuf), String> {
    let path = logs_dir.join(LOG_FILE_NAME);
    let ring: Ring = Arc::new(Mutex::new(VecDeque::with_capacity(RING_LINES)));
    let file = match RotatingFile::open(path.clone(), MAX_FILE_BYTES, KEPT_FILES) {
        Ok(f) => Some(f),
        Err(e) => {
            // Keep running with the in-memory log only.
            eprintln!("could not open log file {}: {e}", path.display());
            None
        }
    };
    log::set_boxed_logger(Box::new(Logger::new(file, ring.clone())))
        .map_err(|e| format!("logger already set up ({e})"))?;
    log::set_max_level(log::LevelFilter::Info);
    Ok((ring, path))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config::test_dir;

    #[test]
    fn rotates_at_the_size_limit_and_keeps_the_newest_files() {
        let dir = test_dir("log-rotate");
        let path = dir.join(LOG_FILE_NAME);
        let mut f = RotatingFile::open(path.clone(), 200, 2).unwrap();
        let line = "x".repeat(49); // 50 bytes with newline
        for i in 0..30 {
            f.write_line(&format!("{i:03}{line}")).unwrap();
        }
        assert!(path.exists());
        assert!(dir.join(format!("{LOG_FILE_NAME}.1")).exists());
        assert!(dir.join(format!("{LOG_FILE_NAME}.2")).exists());
        assert!(!dir.join(format!("{LOG_FILE_NAME}.3")).exists(), "only 2 old files are kept");
        // Newest line is in the live file, oldest lines are gone.
        let live = fs::read_to_string(&path).unwrap();
        assert!(live.contains("029"));
        let total: u64 = [path.clone(), dir.join(format!("{LOG_FILE_NAME}.1")), dir.join(format!("{LOG_FILE_NAME}.2"))]
            .iter()
            .map(|p| p.metadata().unwrap().len())
            .sum();
        assert!(total <= 3 * 200);
    }

    #[test]
    fn live_file_never_exceeds_the_limit_by_more_than_one_line() {
        let dir = test_dir("log-limit");
        let path = dir.join(LOG_FILE_NAME);
        let mut f = RotatingFile::open(path.clone(), 1000, KEPT_FILES).unwrap();
        for _ in 0..500 {
            f.write_line(&"y".repeat(90)).unwrap();
        }
        assert!(path.metadata().unwrap().len() <= 1000);
    }

    #[test]
    fn ring_keeps_only_the_last_lines() {
        let ring: Ring = Arc::new(Mutex::new(VecDeque::new()));
        for i in 0..(RING_LINES + 100) {
            push_ring(&ring, format!("line {i}"));
        }
        let lines = ring.lock().unwrap();
        assert_eq!(lines.len(), RING_LINES);
        assert_eq!(lines.front().unwrap(), "line 100");
        assert_eq!(lines.back().unwrap(), &format!("line {}", RING_LINES + 99));
    }

    #[test]
    fn logger_writes_to_file_and_ring() {
        use log::Log;
        let dir = test_dir("log-logger");
        let path = dir.join(LOG_FILE_NAME);
        let ring: Ring = Arc::new(Mutex::new(VecDeque::new()));
        let logger = Logger::new(Some(RotatingFile::open(path.clone(), MAX_FILE_BYTES, KEPT_FILES).unwrap()), ring.clone());
        logger.log(&log::Record::builder().args(format_args!("hello world")).level(log::Level::Info).target("test").build());
        logger.log(&log::Record::builder().args(format_args!("too chatty")).level(log::Level::Debug).target("test").build());
        logger.flush();
        let text = fs::read_to_string(&path).unwrap();
        assert!(text.contains("INFO") && text.contains("hello world"));
        assert!(!text.contains("too chatty"));
        assert_eq!(ring.lock().unwrap().len(), 1);
    }
}
