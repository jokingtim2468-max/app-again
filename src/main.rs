#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
mod app;
mod body;
mod logo;
mod logging;
mod nn;
mod settings;
mod sim;
mod train;
mod updater;

use std::fs::File;

fn main() {
    logging::init(settings::log_dir());
    logging::info(&format!(
        "GaitForge {} starting (branch {}, OS {} {})",
        updater::VERSION,
        updater::BRANCH,
        std::env::consts::OS,
        std::env::consts::ARCH
    ));
    std::panic::set_hook(Box::new(|info| {
        logging::error(&format!("CRASH: {info}"));
        // GaitForge changes no system settings, so there is nothing to restore here.
    }));

    let data = settings::data_dir();
    let _ = std::fs::create_dir_all(&data);
    // Single instance: hold an exclusive lock for the app's lifetime.
    let lock_path = data.join("instance.lock");
    let lock = File::options().create(true).truncate(false).write(true).open(&lock_path);
    let _lock = match lock {
        Ok(f) => match f.try_lock() {
            Ok(()) => Some(f),
            Err(_) => {
                logging::info("Another GaitForge is already running; asking it to come to the front");
                let _ = std::fs::write(data.join("focus.request"), b"1");
                return;
            }
        },
        Err(e) => {
            logging::warn(&format!("Could not create the instance lock ({e}); continuing anyway"));
            None
        }
    };
    #[cfg(target_os = "macos")]
    app::mac_first_run_shortcut();

    let icon = egui::IconData { rgba: logo::rgba(64), width: 64, height: 64 };
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_title("GaitForge")
            .with_inner_size([460.0, 320.0])
            .with_decorations(false)
            .with_resizable(false)
            .with_icon(std::sync::Arc::new(icon)),
        centered: true,
        ..Default::default()
    };
    if let Err(e) = eframe::run_native("GaitForge", options, Box::new(|cc| Ok(Box::new(app::GaitApp::new(cc))))) {
        logging::error(&format!("The window could not be opened: {e}. Update your graphics driver (OpenGL 2.0+ is needed)."));
    }
    logging::info("GaitForge exited");
}

use eframe::egui;
