//! Rotating file log (1 MB × 5) plus an in-memory ring for the in-app log panel.
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::PathBuf;
use std::sync::Mutex;

const MAX_BYTES: u64 = 1024 * 1024;
const KEEP: usize = 5;

static STATE: Mutex<Option<(PathBuf, Vec<String>)>> = Mutex::new(None);

pub fn init(dir: PathBuf) {
    let _ = fs::create_dir_all(&dir);
    *STATE.lock().unwrap() = Some((dir.join("gaitforge.log"), Vec::new()));
}

fn now() -> String {
    let s = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
    let (h, m, sec) = ((s / 3600) % 24, (s / 60) % 60, s % 60);
    format!("{} {:02}:{:02}:{:02}Z", s / 86400, h, m, sec)
}

pub fn rotate(path: &PathBuf) {
    if fs::metadata(path).map(|m| m.len() < MAX_BYTES).unwrap_or(true) {
        return;
    }
    for i in (1..KEEP).rev() {
        let from = path.with_extension(format!("log.{i}"));
        let to = path.with_extension(format!("log.{}", i + 1));
        let _ = fs::rename(&from, &to);
    }
    let _ = fs::rename(path, path.with_extension("log.1"));
}

fn write(level: &str, msg: &str) {
    let line = format!("[{}] {level}: {msg}", now());
    eprintln!("{line}");
    if let Ok(mut g) = STATE.lock() {
        if let Some((path, ring)) = g.as_mut() {
            rotate(path);
            if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(&*path) {
                let _ = writeln!(f, "{line}");
            }
            ring.push(line);
            if ring.len() > 500 {
                ring.drain(..100);
            }
        }
    }
}

pub fn info(msg: &str) {
    write("INFO", msg)
}
pub fn warn(msg: &str) {
    write("WARN", msg)
}
pub fn error(msg: &str) {
    write("ERROR", msg)
}

pub fn recent() -> Vec<String> {
    STATE.lock().ok().and_then(|g| g.as_ref().map(|s| s.1.clone())).unwrap_or_default()
}

#[cfg(test)]
mod tests {
    #[test]
    fn rotates_at_limit() {
        let dir = std::env::temp_dir().join(format!("gf-log-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join("t.log");
        std::fs::write(&p, vec![b'x'; (super::MAX_BYTES + 1) as usize]).unwrap();
        super::rotate(&p);
        assert!(!p.exists());
        assert!(p.with_extension("log.1").exists());
        let _ = std::fs::remove_dir_all(dir);
    }
}
