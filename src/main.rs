#![cfg_attr(windows, windows_subsystem = "windows")]
mod app;
mod config;
mod discord;
mod hotkey;
mod skins;
mod voice;
mod logging;
mod media;
mod theme;
mod updater;
mod widgets;

fn main() -> eframe::Result<()> {
    let log_file = logging::init();
    let icon = image::load_from_memory(include_bytes!("../assets/icon.png")).ok().map(|i| {
        let i = i.to_rgba8();
        egui_icon(i.width(), i.height(), i.into_raw())
    });
    let mut vp = eframe::egui::ViewportBuilder::default()
        .with_title("QOL Overlay")
        .with_inner_size([920.0, 600.0])
        .with_min_inner_size([640.0, 420.0])
        .with_decorations(false)
        .with_transparent(true);
    if let Some(i) = icon { vp = vp.with_icon(i); }
    let opts = eframe::NativeOptions { viewport: vp, ..Default::default() };
    eframe::run_native("QOL Overlay", opts, Box::new(move |cc| Ok(Box::new(app::App::new(cc, log_file)))))
}

fn egui_icon(w: u32, h: u32, rgba: Vec<u8>) -> eframe::egui::IconData {
    eframe::egui::IconData { rgba, width: w, height: h }
}
