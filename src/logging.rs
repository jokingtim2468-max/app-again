//! File + terminal logging. Logs live in <data dir>/qol-overlay/logs.
use simplelog::*;
use std::fs::File;

pub fn init() -> std::path::PathBuf {
    let dir = crate::config::data_dir().join("logs");
    let _ = std::fs::create_dir_all(&dir);
    // keep the 10 most recent logs
    if let Ok(rd) = std::fs::read_dir(&dir) {
        let mut files: Vec<_> = rd.flatten().map(|e| e.path()).collect();
        files.sort();
        while files.len() >= 10 { let _ = std::fs::remove_file(files.remove(0)); }
    }
    let secs = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
    let file = dir.join(format!("qol-overlay-{secs}.log"));
    let cfg = ConfigBuilder::new().add_filter_ignore_str("eframe").add_filter_ignore_str("egui_glow")
        .add_filter_ignore_str("winit").add_filter_ignore_str("zbus").add_filter_ignore_str("ureq").build();
    let mut loggers: Vec<Box<dyn SharedLogger>> = vec![TermLogger::new(LevelFilter::Info, cfg.clone(), TerminalMode::Mixed, ColorChoice::Auto)];
    if let Ok(f) = File::create(&file) { loggers.push(WriteLogger::new(LevelFilter::Debug, cfg, f)); }
    let _ = CombinedLogger::init(loggers);
    std::panic::set_hook(Box::new(|info| log::error!("PANIC: {info}")));
    log::info!("QOL Overlay v{} starting on {}", env!("CARGO_PKG_VERSION"), std::env::consts::OS);
    file
}
