//! Greenhouse Admin: a desktop app for the owner of the Greenhouse macro to
//! create, delete and control licence keys. Talks only to the Greenhouse
//! backend (Supabase). Tokens stay in memory; see session.rs and worker.rs.
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]
mod api;
mod app;
mod instance;
mod keys;
mod logging;
mod mock;
mod platform;
mod qr;
mod screens;
mod session;
mod settings;
mod sign;
mod titlebar;
mod ui;
mod updater;
mod worker;

use std::sync::atomic::AtomicBool;
use std::sync::Arc;

use eframe::egui;

use instance::Acquire;
use settings::Paths;

fn install_panic_hook() {
    let default = std::panic::take_hook();
    std::panic::set_hook(Box::new(move |info| {
        // The message only: no tokens, codes or keys are in scope here.
        log::error!("panic: {info}");
        default(info);
    }));
}

fn main() {
    let paths = Paths::default_root();
    let (ring, log_path) = match logging::init(&paths.logs_dir()) {
        Ok(v) => v,
        Err(e) => {
            eprintln!("logging unavailable: {e}");
            (Default::default(), paths.logs_dir().join(logging::LOG_FILE_NAME))
        }
    };
    install_panic_hook();
    log::info!("Greenhouse Admin v{} (branch {}) starting on {}", env!("CARGO_PKG_VERSION"), updater::current_branch(), std::env::consts::OS);
    log::info!("Data folder: {}", paths.root.display());

    let instance = match instance::acquire(&paths) {
        Ok(Acquire::First(i)) => Some(i),
        Ok(Acquire::AlreadyRunning) => {
            log::info!("Another copy is already running. Asked it to come to the front.");
            return;
        }
        Err(e) => {
            log::error!("Single-instance check failed, continuing anyway: {e}");
            None
        }
    };

    let (settings, settings_warning) = settings::load_settings(&paths);
    let focus = Arc::new(AtomicBool::new(false));
    let icon = eframe::icon_data::from_png_bytes(include_bytes!("../assets/icon-admin.png")).ok();

    let mut viewport = egui::ViewportBuilder::default()
        .with_title("Greenhouse Admin")
        .with_inner_size([420.0, 300.0])
        .with_decorations(false)
        .with_resizable(false);
    if let Some(icon) = icon {
        viewport = viewport.with_icon(Arc::new(icon));
    }
    let options = eframe::NativeOptions { viewport, renderer: eframe::Renderer::Glow, ..Default::default() };

    let result = eframe::run_native(
        "Greenhouse Admin",
        options,
        Box::new(move |cc| {
            ui::apply_theme(&cc.egui_ctx);
            if instance.is_some() {
                let flag = focus.clone();
                let ctx = cc.egui_ctx.clone();
                instance::watch_focus_requests(paths.clone(), move || {
                    flag.store(true, std::sync::atomic::Ordering::Relaxed);
                    ctx.request_repaint();
                });
            }
            Ok(Box::new(app::App::new(&cc.egui_ctx, paths, ring, log_path, settings, settings_warning, instance, focus)))
        }),
    );
    if let Err(e) = result {
        log::error!("The window could not be opened: {e}");
        eprintln!("Greenhouse Admin: the window could not be opened: {e}");
    }
}
