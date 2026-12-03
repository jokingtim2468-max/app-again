#![cfg_attr(windows, windows_subsystem = "windows")]
//! Roulette Number Extractor: pull every winning number out of a recorded video and save them.

use eframe::egui::{self, Color32, RichText, Vec2};
use roulette_tracker::recog::{self, Templates};
use roulette_tracker::stats::{self, Color};
use roulette_tracker::util::{self, log, Region};
use roulette_tracker::video_import::{self as vi, Found, Status};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

const LOGO: &[u8] = include_bytes!("../../assets/icon-256.png");
const GOLD: Color32 = Color32::from_rgb(201, 162, 39);
const EMERALD: Color32 = Color32::from_rgb(22, 163, 74);
const RED: Color32 = Color32::from_rgb(200, 30, 45);
const BLACK: Color32 = Color32::from_rgb(30, 30, 36);
const PANEL: Color32 = Color32::from_rgb(20, 24, 30);

fn main() -> eframe::Result {
    std::panic::set_hook(Box::new(|info| log(&format!("EXTRACTOR CRASH {info}"))));
    let args: Vec<String> = std::env::args().collect();
    if args.get(1).map(String::as_str) == Some("--cli") {
        cli(&args);
        return Ok(());
    }
    log("Extractor start");
    let icon = image::load_from_memory(LOGO).ok().map(|i| {
        let i = i.to_rgba8();
        egui::IconData { width: i.width(), height: i.height(), rgba: i.into_raw() }
    });
    let mut viewport = egui::ViewportBuilder::default().with_title("Roulette Number Extractor").with_inner_size([960.0, 760.0]);
    if let Some(icon) = icon {
        viewport = viewport.with_icon(icon);
    }
    eframe::run_native(
        "Roulette Number Extractor",
        eframe::NativeOptions { viewport, centered: true, ..Default::default() },
        Box::new(|cc| {
            let mut v = egui::Visuals::dark();
            v.panel_fill = PANEL;
            v.selection.bg_fill = EMERALD;
            cc.egui_ctx.set_visuals(v);
            Ok(Box::new(Extractor::default()))
        }),
    )
}

/// One result banner found in the video.
struct Row {
    at: f64,
    number: Option<u8>,
    /// Read automatically (true) or labelled by hand (false).
    auto: bool,
    fp: recog::Fingerprint,
    thumb: Option<egui::TextureHandle>,
    ignored: bool,
}

struct Extractor {
    job: Arc<Mutex<vi::Job>>,
    path: String,
    info: Option<(f64, u32, u32)>,
    frame: Option<egui::TextureHandle>,
    region: Region,
    drag_from: Option<egui::Pos2>,
    speed: f64,
    templates: Templates,
    rows: Vec<Row>,
    taken: usize,
    recent: Option<Vec<vi::Recording>>,
    message: Option<(bool, String)>,
}

impl Default for Extractor {
    fn default() -> Self {
        Extractor {
            job: Arc::new(Mutex::new(vi::Job::default())),
            path: String::new(),
            info: None,
            frame: None,
            region: Region::default(),
            drag_from: None,
            speed: 1.0,
            templates: util::load_json(&templates_path()),
            rows: Vec::new(),
            taken: 0,
            recent: None,
            message: None,
        }
    }
}

/// Shared with Roulette Tracker, so numbers learned in either program are known in both.
fn templates_path() -> PathBuf {
    util::data_dir().join("templates.json")
}

fn colour_name(n: u8) -> &'static str {
    match stats::color(n) {
        Color::Red => "red",
        Color::Black => "black",
        Color::Green => "green",
    }
}

fn hms(t: f64) -> String {
    let t = t.max(0.0) as u64;
    format!("{:02}:{:02}:{:02}", t / 3600, t / 60 % 60, t % 60)
}

/// Write `<video>.results.csv` and `<video>.numbers.txt` next to the video.
fn save_results(video: &Path, rows: &[(f64, f64, u8)]) -> Result<(PathBuf, PathBuf), String> {
    let stem = video.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_else(|| "video".into());
    let dir = video.parent().map(Path::to_path_buf).unwrap_or_default();
    let csv = dir.join(format!("{stem}.results.csv"));
    let txt = dir.join(format!("{stem}.numbers.txt"));
    let mut out = String::from("spin,video_time,real_time,number,colour\n");
    for (i, (vt, rt, n)) in rows.iter().enumerate() {
        out += &format!("{},{},{},{},{}\n", i + 1, hms(*vt), hms(*rt), n, colour_name(*n));
    }
    std::fs::write(&csv, out).map_err(|e| format!("{}: {e}", csv.display()))?;
    let list: Vec<String> = rows.iter().map(|r| r.2.to_string()).collect();
    std::fs::write(&txt, list.join(",") + "\n").map_err(|e| format!("{}: {e}", txt.display()))?;
    Ok((csv, txt))
}

impl Extractor {
    fn video_path(&self) -> PathBuf {
        PathBuf::from(self.path.trim().trim_matches('"'))
    }

    fn load(&mut self, ctx: &egui::Context) {
        let path = self.video_path();
        self.info = None;
        self.frame = None;
        self.rows.clear();
        self.taken = 0;
        self.message = None;
        let res = vi::probe(&path).and_then(|(d, w, h)| Ok((d, w, h, vi::frame_at(&path, (d / 2.0).min(10.0), w, h)?)));
        match res {
            Ok((d, w, h, px)) => {
                self.frame = Some(ctx.load_texture("frame", egui::ColorImage::from_rgba_unmultiplied([w as usize, h as usize], &px), egui::TextureOptions::LINEAR));
                self.info = Some((d, w, h));
                self.region = vi::top_middle(w, h);
                log(&format!("Extractor loaded {} ({d:.0}s, {w}x{h})", path.display()));
            }
            Err(e) => {
                log(&format!("ERROR extractor load: {e}"));
                self.message = Some((false, e));
            }
        }
    }

    /// Pull new banners from the scan and read the ones whose number is already known.
    fn take_found(&mut self, ctx: &egui::Context) {
        let new: Vec<(f64, recog::Fingerprint, (usize, usize, Vec<u8>))> = {
            let j = self.job.lock().unwrap();
            j.found[self.taken.min(j.found.len())..].iter().map(|f: &Found| (f.at, f.fp.clone(), f.thumb.clone())).collect()
        };
        self.taken += new.len();
        for (at, fp, raw) in new {
            let ignored = self.templates.is_ignored(&fp);
            let number = if ignored { None } else { self.templates.classify(&fp).map(|(n, _)| n) };
            let img = egui::ColorImage::from_rgba_unmultiplied([raw.0, raw.1], &raw.2);
            let thumb = Some(ctx.load_texture(format!("b{at}"), img, egui::TextureOptions::LINEAR));
            self.rows.push(Row { at, number, auto: number.is_some(), fp, thumb, ignored });
        }
    }

    fn label(&mut self, i: usize, n: Option<u8>) {
        let Some(row) = self.rows.get_mut(i) else { return };
        match n {
            Some(n) => {
                row.number = Some(n);
                row.auto = false;
                self.templates.add(n, row.fp.clone());
                log(&format!("Extractor labelled {} as {n}", hms(row.at)));
            }
            None => {
                row.ignored = true;
                row.number = None;
                self.templates.add_ignored(row.fp.clone());
                log(&format!("Extractor marked {} as not a result", hms(row.at)));
            }
        }
        if let Err(e) = util::save_json(&templates_path(), &self.templates) {
            log(&format!("ERROR saving learned numbers: {e}"));
        }
        // Now that a new number is known, re-read the others still waiting.
        for r in self.rows.iter_mut().filter(|r| r.number.is_none() && !r.ignored) {
            if let Some((n, _)) = self.templates.classify(&r.fp) {
                r.number = Some(n);
                r.auto = true;
            }
        }
    }

    /// Results in order, skipping repeats of the same banner within one round (6 s real time).
    fn results(&self) -> Vec<(f64, f64, u8)> {
        let mut out: Vec<(f64, f64, u8)> = Vec::new();
        for r in self.rows.iter().filter(|r| !r.ignored) {
            let Some(n) = r.number else { continue };
            let real = r.at * self.speed;
            if out.last().is_some_and(|l| real - l.1 < 6.0) {
                continue;
            }
            out.push((r.at, real, n));
        }
        out
    }

    fn number_button(ui: &mut egui::Ui, n: u8, size: f32) -> egui::Response {
        let fill = match stats::color(n) {
            Color::Red => RED,
            Color::Black => BLACK,
            Color::Green => EMERALD,
        };
        ui.add(egui::Button::new(RichText::new(n.to_string()).monospace().strong().color(Color32::WHITE)).fill(fill).min_size(Vec2::splat(size)))
    }

    fn ui_pick(&mut self, ui: &mut egui::Ui, ctx: &egui::Context) {
        if self.recent.is_none() {
            self.recent = Some(vi::recent_videos(10));
        }
        ui.horizontal(|ui| {
            ui.label(RichText::new("1 · PICK A VIDEO").small().color(GOLD));
            if ui.small_button("Refresh").clicked() {
                self.recent = Some(vi::recent_videos(10));
            }
            if ui.small_button("Open Captures folder").clicked() {
                if let Some(d) = vi::capture_dirs().into_iter().find(|d| d.ends_with("Captures")).or_else(|| vi::capture_dirs().into_iter().next()) {
                    util::open_folder(&d);
                }
            }
        });
        let mut pick = None;
        if let Some(list) = &self.recent {
            if list.is_empty() {
                ui.label(RichText::new("No videos in Captures, Screen Recordings or Videos. Drag a file onto this window or paste its path.").small());
            }
            egui::Grid::new("recent").num_columns(3).spacing([12.0, 2.0]).striped(true).show(ui, |ui| {
                for r in list {
                    let name = r.path.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
                    if ui.link(&name).on_hover_text(r.path.display().to_string()).clicked() {
                        pick = Some(r.path.display().to_string());
                    }
                    ui.label(RichText::new(format!("{:.0} MB", r.bytes as f64 / 1_048_576.0)).small());
                    let when: chrono::DateTime<chrono::Local> = r.modified.into();
                    ui.label(RichText::new(when.format("%Y-%m-%d %H:%M").to_string()).small());
                    ui.end_row();
                }
            });
        }
        ui.horizontal(|ui| {
            ui.add(egui::TextEdit::singleline(&mut self.path).hint_text("or paste the video's path").desired_width(520.0));
            if ui.button("Load").clicked() {
                pick = Some(self.path.clone());
            }
        });
        if let Some(p) = pick {
            self.path = p;
            self.load(ctx);
        }
    }

    fn ui_area(&mut self, ui: &mut egui::Ui, scanning: bool) {
        let Some((d, w, h)) = self.info else { return };
        ui.add_space(6.0);
        ui.label(RichText::new(format!("2 · WHERE THE RESULT SHOWS   ({} long · {w}×{h})", hms(d))).small().color(GOLD));
        ui.label(RichText::new("The gold box starts at the top middle. Drag a new box if the result appears somewhere else.").small());
        if let Some(tex) = &self.frame {
            let scale = (ui.available_width().min(720.0) / w as f32).min(300.0 / h as f32).min(1.0);
            let resp = ui.add(egui::Image::new(tex).fit_to_exact_size(Vec2::new(w as f32 * scale, h as f32 * scale)).sense(if scanning { egui::Sense::hover() } else { egui::Sense::drag() }));
            let to_img = |p: egui::Pos2| ((p - resp.rect.min) / scale).to_pos2();
            if resp.drag_started() {
                self.drag_from = resp.interact_pointer_pos().map(to_img);
            }
            if let (Some(a), Some(b)) = (self.drag_from, resp.interact_pointer_pos()) {
                if resp.dragged() {
                    let r = egui::Rect::from_two_pos(a, to_img(b)).intersect(egui::Rect::from_min_size(egui::Pos2::ZERO, Vec2::new(w as f32, h as f32)));
                    if r.width() >= 8.0 && r.height() >= 8.0 {
                        self.region = Region { x: r.min.x as u32, y: r.min.y as u32, w: r.width() as u32, h: r.height() as u32 };
                    }
                }
            }
            let r = self.region;
            let sr = egui::Rect::from_min_size(resp.rect.min + Vec2::new(r.x as f32, r.y as f32) * scale, Vec2::new(r.w as f32, r.h as f32) * scale);
            ui.painter().rect_stroke(sr, 0.0, egui::Stroke::new(2.0, GOLD), egui::StrokeKind::Outside);
        }
        ui.horizontal(|ui| {
            ui.label("Video speed:");
            for (v, l) in [(1.0, "1x"), (1.5, "1.5x"), (2.0, "2x")] {
                ui.add_enabled_ui(!scanning, |ui| ui.selectable_value(&mut self.speed, v, l));
            }
            ui.label(RichText::new("(pick 2x if the recording was sped up)").small());
        });
    }

    fn ui_extract(&mut self, ui: &mut egui::Ui, ctx: &egui::Context, status: &Status) {
        let Some((d, _, _)) = self.info else { return };
        ui.add_space(6.0);
        ui.label(RichText::new("3 · EXTRACT").small().color(GOLD));
        match status {
            Status::Scanning(p) => {
                ui.horizontal(|ui| {
                    ui.add(egui::ProgressBar::new(*p).desired_width(420.0).text(format!("Scanning… {:.0}%", p * 100.0)));
                    if ui.button("Stop").clicked() {
                        self.job.lock().unwrap().cancel = true;
                    }
                });
            }
            _ => {
                if ui.add(egui::Button::new(RichText::new("Extract winning numbers").strong()).fill(EMERALD).min_size(Vec2::new(220.0, 30.0))).clicked() {
                    self.rows.clear();
                    self.taken = 0;
                    self.message = None;
                    log(&format!("Extractor scanning {} area {:?} at {}x", self.video_path().display(), self.region, self.speed));
                    vi::scan(self.video_path(), self.region, d, self.job.clone(), ctx.clone());
                }
            }
        }
        if let Status::Failed(e) = status {
            ui.colored_label(Color32::from_rgb(255, 120, 120), e);
        }
    }

    fn ui_results(&mut self, ui: &mut egui::Ui, ctx: &egui::Context, done: bool) {
        if self.rows.is_empty() {
            return;
        }
        let results = self.results();
        let waiting: Vec<usize> = (0..self.rows.len()).filter(|&i| self.rows[i].number.is_none() && !self.rows[i].ignored).collect();
        ui.add_space(6.0);
        ui.label(RichText::new(format!("4 · RESULTS · {} numbers read · {} waiting for you", results.len(), waiting.len())).small().color(GOLD));

        if let Some(&i) = waiting.first() {
            ui.group(|ui| {
                ui.horizontal(|ui| {
                    if let Some(t) = &self.rows[i].thumb {
                        ui.add(egui::Image::new(t).max_size(Vec2::new(120.0, 120.0)));
                    }
                    ui.vertical(|ui| {
                        ui.label(RichText::new(format!("Which number is this? (at {}) I'll remember it.", hms(self.rows[i].at))).strong().color(GOLD));
                        let mut chosen = None;
                        ui.horizontal(|ui| {
                            if Self::number_button(ui, 0, 28.0).clicked() {
                                chosen = Some(Some(0));
                            }
                            ui.vertical(|ui| {
                                for row in 0..3u8 {
                                    ui.horizontal(|ui| {
                                        for col in 0..12u8 {
                                            let n = col * 3 + (3 - row);
                                            if Self::number_button(ui, n, 28.0).clicked() {
                                                chosen = Some(Some(n));
                                            }
                                        }
                                    });
                                }
                            });
                        });
                        if ui.button("Not a result — skip screens like this").clicked() {
                            chosen = Some(None);
                        }
                        if let Some(c) = chosen {
                            self.label(i, c);
                        }
                    });
                });
            });
        }

        ui.horizontal_wrapped(|ui| {
            for (_, _, n) in &results {
                Self::number_button(ui, *n, 24.0);
            }
        });
        ui.horizontal(|ui| {
            let ready = done && waiting.is_empty() && !results.is_empty();
            if ui.add_enabled(ready, egui::Button::new("Save numbers next to the video")).on_disabled_hover_text("Finish the scan and answer every question first").clicked() {
                match save_results(&self.video_path(), &results) {
                    Ok((csv, txt)) => {
                        log(&format!("Extractor saved {} numbers to {}", results.len(), csv.display()));
                        self.message = Some((true, format!("Saved {} numbers:\n{}\n{}", results.len(), csv.display(), txt.display())));
                    }
                    Err(e) => self.message = Some((false, format!("Could not save ({e}). Check the video's folder is writable."))),
                }
            }
            if ui.add_enabled(!results.is_empty(), egui::Button::new("Copy numbers")).clicked() {
                let list: Vec<String> = results.iter().map(|r| r.2.to_string()).collect();
                ctx.copy_text(list.join(","));
                self.message = Some((true, format!("Copied {} numbers to the clipboard.", results.len())));
            }
        });
        egui::CollapsingHeader::new(format!("Every banner found ({})", self.rows.len())).show(ui, |ui| {
            egui::Grid::new("rows").num_columns(4).striped(true).show(ui, |ui| {
                for r in &self.rows {
                    ui.monospace(hms(r.at));
                    ui.monospace(hms(r.at * self.speed));
                    match (r.ignored, r.number) {
                        (true, _) => ui.label("not a result"),
                        (_, Some(n)) => ui.label(format!("{n} {}", if r.auto { "(read)" } else { "(you)" })),
                        (_, None) => ui.label("waiting"),
                    };
                    ui.end_row();
                }
            });
        });
    }
}

impl eframe::App for Extractor {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let ctx = ui.ctx().clone();
        self.take_found(&ctx);
        if let Some(p) = ctx.input(|i| i.raw.dropped_files.first().map(|f| f.path().to_path_buf())) {
            self.path = p.display().to_string();
            self.load(&ctx);
        }
        let status = self.job.lock().unwrap().status.clone();
        let scanning = matches!(status, Status::Scanning(_));
        egui::CentralPanel::default().show(ui, |ui| {
            egui::ScrollArea::vertical().show(ui, |ui| {
                ui.horizontal(|ui| {
                    ui.heading(RichText::new("Roulette Number Extractor").color(GOLD));
                    ui.label(RichText::new(format!("v{}", env!("CARGO_PKG_VERSION"))).small());
                });
                ui.label("Finds every winning number in a recorded video and saves the list. Learned numbers are shared with Roulette Tracker.");
                if vi::ffmpeg().is_none() {
                    ui.colored_label(Color32::from_rgb(255, 190, 90), "ffmpeg is needed to read videos. Open Roulette Tracker → Import video once to download it, or install it with your package manager.");
                    return;
                }
                ui.add_space(6.0);
                self.ui_pick(ui, &ctx);
                if let Some((ok, m)) = &self.message {
                    ui.colored_label(if *ok { EMERALD } else { Color32::from_rgb(255, 120, 120) }, m);
                }
                self.ui_area(ui, scanning);
                self.ui_extract(ui, &ctx, &status);
                self.ui_results(ui, &ctx, matches!(status, Status::Done { .. }));
            });
        });
        if scanning {
            ctx.request_repaint_after(std::time::Duration::from_millis(200));
        }
    }
}

/// rr-extract --cli <video> [speed] [x y w h]
/// Prints every result the learned numbers can read; unknown banners print as "?".
fn cli(a: &[String]) {
    let Some(video) = a.get(2).map(PathBuf::from) else {
        eprintln!("usage: rr-extract --cli <video> [speed] [x y w h]");
        return;
    };
    let speed: f64 = a.get(3).and_then(|s| s.parse().ok()).unwrap_or(1.0);
    let (dur, w, h) = match vi::probe(&video) {
        Ok(v) => v,
        Err(e) => {
            eprintln!("ERROR {e}");
            return;
        }
    };
    let num = |i: usize| a.get(i).and_then(|s| s.parse::<u32>().ok());
    let region = match (num(4), num(5), num(6), num(7)) {
        (Some(x), Some(y), Some(rw), Some(rh)) => Region { x, y, w: rw, h: rh },
        _ => vi::top_middle(w, h),
    };
    let job = Arc::new(Mutex::new(vi::Job::default()));
    vi::scan(video.clone(), region, dur, job.clone(), egui::Context::default());
    loop {
        std::thread::sleep(std::time::Duration::from_millis(200));
        if !matches!(job.lock().unwrap().status, Status::Scanning(_)) {
            break;
        }
    }
    let templates: Templates = util::load_json(&templates_path());
    let j = job.lock().unwrap();
    if let Status::Failed(e) = &j.status {
        eprintln!("ERROR {e}");
    }
    let mut last_real = f64::MIN;
    let mut list = Vec::new();
    for f in &j.found {
        if templates.is_ignored(&f.fp) {
            continue;
        }
        let real = f.at * speed;
        if real - last_real < 6.0 {
            continue;
        }
        last_real = real;
        let n = templates.classify(&f.fp).map(|(n, _)| n.to_string()).unwrap_or_else(|| "?".into());
        println!("{}  {}  {n}", hms(f.at), hms(real));
        list.push(n);
    }
    println!("{} results: {}", list.len(), list.join(","));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn saves_csv_and_number_list_next_to_the_video() {
        let dir = std::env::temp_dir().join(format!("rr_extract_{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let video = dir.join("night session.mp4");
        let (csv, txt) = save_results(&video, &[(5.0, 10.0, 17), (65.0, 130.0, 0), (3700.0, 7400.0, 32)]).unwrap();
        let c = std::fs::read_to_string(csv).unwrap();
        assert!(c.starts_with("spin,video_time,real_time,number,colour\n1,00:00:05,00:00:10,17,black\n2,00:01:05,00:02:10,0,green\n3,01:01:40,02:03:20,32,red\n"), "{c}");
        assert_eq!(std::fs::read_to_string(txt).unwrap(), "17,0,32\n");
        let _ = std::fs::remove_dir_all(dir);
    }
}
