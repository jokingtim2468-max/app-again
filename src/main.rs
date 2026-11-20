//! Strecher: stretched resolution for your monitors, on only while your game is focused.
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]

mod brightness;
mod color;
mod autostart;
mod config;
mod configs;
mod display;
mod engine;
mod focus;
mod games;
mod hotkeys;
mod logx;
mod paths;
mod perf;
mod single;
mod tray;
mod ui;
mod updater;

use std::sync::{Arc, Mutex, OnceLock};

use eframe::egui;

static ENGINE: OnceLock<Arc<engine::Engine>> = OnceLock::new();
static BRIGHT: OnceLock<Arc<brightness::Bright>> = OnceLock::new();

fn step(l: &Arc<Mutex<ui::Loading>>, p: f32, text: &str) {
    let mut g = l.lock().unwrap();
    g.progress = p;
    g.text = text.into();
}

/// Runs behind the loading screen.
fn load(l: Arc<Mutex<ui::Loading>>) {
    let started = std::time::Instant::now();
    step(&l, 0.10, "Loading settings");
    let mut cfg = config::Config::load();
    if let Some(name) = configs::autoload() {
        step(&l, 0.15, "Loading your pinned config");
        match configs::load(&name) {
            Ok(c) => {
                linfo!("Auto-loaded config \"{name}\"");
                cfg = c;
            }
            Err(e) => lerror!("Could not auto-load config \"{name}\": {e}"),
        }
    }
    cfg.ensure_profiles();
    step(&l, 0.25, "Starting display control");
    let be = display::backend();
    linfo!("Display backend: {}", be.name());
    let engine = engine::Engine::new(be, Arc::new(Mutex::new(cfg.clone())), paths::applied_state_file());
    let _ = ENGINE.set(Arc::clone(&engine));
    step(&l, 0.40, "Checking monitors from last session");
    if engine.recover() {
        lwarn!("A previous run left monitors stretched; they have been put back.");
    }
    step(&l, 0.55, "Finding monitors");
    engine.refresh_monitors();
    step(&l, 0.60, "Loading brightness calibration");
    let bright = brightness::Bright::new(Arc::clone(&engine));
    let _ = BRIGHT.set(Arc::clone(&bright));
    bright.recover();
    let boost = perf::Boost::new(Arc::clone(&engine));
    boost.recover();
    boost.start();
    let _ = perf::BOOST.set(Arc::clone(&boost));
    step(&l, 0.65, "Setting up shortcuts");
    desktop_shortcut();
    let update = if cfg.auto_check_updates {
        step(&l, 0.80, "Checking for updates");
        updater::check(&cfg.update_branch)
    } else {
        None
    };
    step(&l, 0.95, "Watching for the game");
    engine.start_watcher();
    if cfg.hotkeys {
        hotkeys::start(Arc::clone(&engine), Arc::clone(&bright));
    }
    step(&l, 1.0, "Ready");
    // Keep the loading screen up long enough to be seen (startup itself is ~0.3 s).
    let min = std::time::Duration::from_millis(1200);
    std::thread::sleep(min.saturating_sub(started.elapsed()).max(std::time::Duration::from_millis(150)));
    l.lock().unwrap().done = Some((engine, bright, update));
}

/// macOS: the DMG can't make one, so the app does on first run. (The Windows and Linux
/// installers create theirs.)
fn desktop_shortcut() {
    #[cfg(target_os = "macos")]
    if !cfg!(debug_assertions) {
        if let Ok(exe) = std::env::current_exe() {
            let s = exe.to_string_lossy();
            if let Some(i) = s.find(".app/Contents/MacOS") {
                let bundle = std::path::PathBuf::from(&s[..i + 4]);
                let link = dirs::desktop_dir().unwrap_or_default().join("Strecher.app");
                if !link.exists() && std::os::unix::fs::symlink(&bundle, &link).is_ok() {
                    linfo!("Created desktop shortcut {}", link.display());
                }
            }
        }
    }
}

/// Run by the uninstaller (`Strecher --restore-all`): undoes every change Strecher made.
fn restore_all() {
    linfo!("Uninstall: restoring everything Strecher changed");
    let cfg = config::Config::load();
    let engine = engine::Engine::new(display::backend(), Arc::new(Mutex::new(cfg)), paths::applied_state_file());
    engine.refresh_monitors();
    if engine.recover() {
        linfo!("Uninstall: resolution restored");
    }
    let bright = brightness::Bright::new(Arc::clone(&engine));
    bright.recover(); // saturation (vibrance) and an interrupted boost
    if bright.status().baseline_saved {
        bright.restore(); // gamma back to the saved normal settings
        linfo!("Uninstall: brightness and color restored");
    }
    perf::Boost::new(Arc::clone(&engine)).recover(); // power plan and CPU settings
    #[cfg(windows)]
    match perf::undo_all() {
        Ok((n, _)) if n > 0 => linfo!("Uninstall: {n} PC optimizations undone"),
        Ok(_) => {}
        Err(e) => lerror!("Uninstall: PC optimizations not undone: {e}"),
    }
    if autostart::is_enabled() {
        let _ = autostart::set(false);
    }
    linfo!("Uninstall: done");
}

fn icon() -> egui::IconData {
    let img = image::load_from_memory(include_bytes!("../assets/icon.png")).expect("icon").to_rgba8();
    egui::IconData { width: img.width(), height: img.height(), rgba: img.into_raw() }
}

fn main() {
    let log_path = logx::init(&paths::log_dir());
    linfo!("Strecher {} starting (branch {}, {})", updater::VERSION, updater::BUILD_BRANCH, std::env::consts::OS);
    linfo!("Log file: {}", log_path.display());

    // Uninstall: put back everything Strecher changed, then exit (no window).
    if std::env::args().any(|a| a == "--restore-all") {
        restore_all();
        return;
    }

    // One copy at a time: the newest one hands over to the running one and closes.
    let _instance = match single::acquire() {
        Ok(g) => g,
        Err(()) => {
            linfo!("Strecher is already running; bringing it to the front and closing this copy.");
            single::focus_existing();
            return;
        }
    };

    let default_hook = std::panic::take_hook();
    std::panic::set_hook(Box::new(move |info| {
        lerror!("Crash: {info}");
        if let Some(p) = perf::BOOST.get() {
            p.shutdown();
        }
        if let Some(b) = BRIGHT.get() {
            b.shutdown();
        }
        if let Some(e) = ENGINE.get() {
            e.shutdown();
        }
        default_hook(info);
    }));

    let minimized = std::env::args().any(|a| a == "--minimized");
    let loading = Arc::new(Mutex::new(ui::Loading { text: "Starting".into(), ..Default::default() }));
    let l2 = Arc::clone(&loading);
    std::thread::spawn(move || load(l2));

    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_title("Strecher")
            .with_inner_size([440.0, 300.0])
            .with_decorations(false)
            .with_icon(icon()),
        centered: true,
        ..Default::default()
    };
    if let Err(e) = eframe::run_native("Strecher", options, Box::new(move |cc| Ok(Box::new(ui::App::new(cc, loading, minimized))))) {
        lerror!("Window failed to start: {e}");
    }
    if let Some(p) = perf::BOOST.get() {
        p.shutdown();
    }
    if let Some(b) = BRIGHT.get() {
        b.shutdown();
    }
    if let Some(e) = ENGINE.get() {
        e.shutdown();
    }
    linfo!("Exited");
}
