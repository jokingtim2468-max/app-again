//! Single instance: an exclusive lock on <data>/greenhouse.lock. A second copy
//! writes <data>/focus.req and exits; the running copy polls for that file
//! and brings its window forward.
use std::fs::{self, File, OpenOptions};
use std::time::Duration;

use fs4::fs_std::FileExt;

use crate::config::Paths;

/// Keeps the lock for as long as it is alive.
pub struct Instance {
    _lock: File,
}

pub enum Acquire {
    First(Instance),
    AlreadyRunning,
}

pub fn acquire(paths: &Paths) -> Result<Acquire, String> {
    fs::create_dir_all(&paths.root).map_err(|e| format!("Couldn't create {} ({e})", paths.root.display()))?;
    let file = OpenOptions::new()
        .create(true)
        .read(true)
        .write(true)
        .truncate(false)
        .open(paths.lock_file())
        .map_err(|e| format!("Couldn't open the lock file {} ({e})", paths.lock_file().display()))?;
    match file.try_lock_exclusive() {
        Ok(()) => Ok(Acquire::First(Instance { _lock: file })),
        Err(_) => {
            // Another copy holds the lock: ask it to come to the front.
            let _ = fs::write(paths.focus_file(), b"focus");
            Ok(Acquire::AlreadyRunning)
        }
    }
}

/// Calls `on_focus` every time a second copy asks for focus. Runs forever on
/// its own thread and deletes the request file each time it is handled.
pub fn watch_focus_requests(paths: Paths, on_focus: impl Fn() + Send + 'static) {
    let spawned = std::thread::Builder::new().name("focus-watch".into()).spawn(move || loop {
        std::thread::sleep(Duration::from_millis(500));
        let req = paths.focus_file();
        if req.exists() {
            let _ = fs::remove_file(&req);
            on_focus();
        }
    });
    if let Err(e) = spawned {
        log::error!("Could not start the focus watcher: {e}");
    }
}
