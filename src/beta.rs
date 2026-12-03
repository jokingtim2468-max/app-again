//! The Test tools on the Setup tab. The two checks here run on their own thread
//! and send back a result, so the window never waits for the game. Neither
//! sends input to the game. "Walk to point" is a normal run with walk-only set
//! (see main.rs), so it uses the same replay, stop and pause path as Start.
use std::sync::mpsc::{channel, Receiver, TryRecvError};
use std::sync::Arc;

use eframe::egui;
use image::imageops::{self, FilterType};
use image::RgbImage;

use crate::capture;
use crate::kit::Kit;
use crate::nav;
use crate::player::{self, PointCheck};
use crate::route::Snapshot;
use crate::vision::{self, Inspection};

/// The largest size of the detection picture on screen, in pixels.
pub const THUMB_MAX: (u32, u32) = (640, 400);

/// Shown on systems that cannot find the game window.
pub const TEST_WINDOWS_ONLY: &str = "The Test tools need Windows, where the app finds ROB RUN.exe.";

/// One detection check: the frame (smaller, for the window) and every number.
pub struct Detection {
    /// The frame scaled to fit THUMB_MAX.
    pub thumb: RgbImage,
    /// Thumbnail pixels per frame pixel.
    pub scale: f32,
    /// Frame size in pixels, before scaling.
    pub frame_size: (u32, u32),
    /// Size of the kit's BAG title picture, for the title box on the picture.
    pub title_size: (u32, u32),
    /// The kit's rarity names, indexed as `CellReport::rarity` is.
    pub rarity_names: Vec<String>,
    pub inspection: Inspection,
    /// The thumbnail as an egui texture. Made on the UI thread by `ensure_texture`.
    pub texture: Option<egui::TextureHandle>,
}

enum Job {
    Detection(Result<Detection, String>),
    Check(Result<PointCheck, String>),
}

/// The Test tools' state, owned by the app. Results come back through `poll`.
#[derive(Default)]
pub struct TestState {
    pub detection: Option<Detection>,
    pub detection_error: Option<String>,
    pub check: Option<PointCheck>,
    pub check_error: Option<String>,
    /// True while a check is running on its thread.
    pub busy: bool,
    /// The point picked in the combo: an index into `player::route_points`.
    pub point: usize,
    rx: Option<Receiver<Job>>,
}

impl TestState {
    /// Makes the detection thumbnail into an egui texture, once. Called from the UI thread.
    pub fn ensure_texture(&mut self, ctx: &egui::Context) {
        if let Some(d) = self.detection.as_mut() {
            if d.texture.is_none() {
                let size = [d.thumb.width() as usize, d.thumb.height() as usize];
                let pixels = egui::ColorImage::from_rgb(size, d.thumb.as_raw());
                d.texture = Some(ctx.load_texture("safe-detection", pixels, egui::TextureOptions::LINEAR));
            }
        }
    }

    /// Starts one detection check on its own thread.
    pub fn start_detection(&mut self, kit: Arc<Kit>) {
        self.start(move || Job::Detection(detect_now(&kit)));
    }

    /// Starts one view check against `saved`, the view saved for the point `label`.
    pub fn start_check(&mut self, label: String, saved: Snapshot) {
        self.start(move || Job::Check(check_now(&label, &saved)));
    }

    fn start(&mut self, work: impl FnOnce() -> Job + Send + 'static) {
        if self.busy {
            return;
        }
        let (tx, rx) = channel();
        self.busy = true;
        self.rx = Some(rx);
        let spawned = std::thread::Builder::new().name("test-check".into()).spawn(move || {
            let _ = tx.send(work());
        });
        if let Err(e) = spawned {
            self.busy = false;
            self.rx = None;
            self.detection_error = Some(format!("Couldn't start the check ({e})."));
        }
    }

    /// Takes a finished result, if one is ready. True when the state changed,
    /// so the caller knows to repaint.
    pub fn poll(&mut self) -> bool {
        let Some(rx) = &self.rx else {
            return false;
        };
        let job = match rx.try_recv() {
            Ok(job) => job,
            Err(TryRecvError::Empty) => return false,
            Err(TryRecvError::Disconnected) => {
                self.rx = None;
                self.busy = false;
                return true;
            }
        };
        self.rx = None;
        self.busy = false;
        match job {
            Job::Detection(Ok(d)) => {
                self.detection = Some(d);
                self.detection_error = None;
            }
            Job::Detection(Err(e)) => {
                self.detection = None;
                self.detection_error = Some(e);
            }
            Job::Check(Ok(c)) => {
                self.check = Some(c);
                self.check_error = None;
            }
            Job::Check(Err(e)) => {
                self.check = None;
                self.check_error = Some(e);
            }
        }
        true
    }
}

/// Copies the game window's client area now. The error text is for the UI.
fn grab_game() -> Result<RgbImage, String> {
    if !cfg!(windows) {
        return Err(TEST_WINDOWS_ONLY.to_string());
    }
    let w = capture::find_game_window().ok_or_else(|| player::GAME_NOT_OPEN.to_string())?;
    capture::screen_rect(w.origin.0, w.origin.1, w.size.0, w.size.1)
        .ok_or_else(|| "Couldn't copy the game window. Click the game, then try again.".to_string())
}

/// One detection check: one frame, read with the same rules as the bag scan.
fn detect_now(kit: &Kit) -> Result<Detection, String> {
    let frame = grab_game()?;
    Ok(detection_of(kit, &frame))
}

/// The detection picture and numbers for one frame. Pure, so it can be tested.
pub fn detection_of(kit: &Kit, frame: &RgbImage) -> Detection {
    let (thumb, scale) = thumbnail(frame);
    Detection {
        thumb,
        scale,
        frame_size: frame.dimensions(),
        title_size: kit.title.dimensions(),
        rarity_names: kit.rarities.iter().map(|r| r.name.clone()).collect(),
        inspection: vision::inspect_frame(kit, frame),
        texture: None,
    }
}

/// One view check: the live view against the saved one. Sends no input.
fn check_now(label: &str, saved: &Snapshot) -> Result<PointCheck, String> {
    let frame = grab_game()?;
    let now = nav::snapshot_of(&frame);
    Ok(player::check_point(label, saved, &now))
}

/// The frame scaled down to fit THUMB_MAX, keeping its shape, and the scale used.
/// A frame already small enough is returned at its own size (scale 1).
pub fn thumbnail(frame: &RgbImage) -> (RgbImage, f32) {
    let (w, h) = frame.dimensions();
    if w == 0 || h == 0 {
        return (frame.clone(), 1.0);
    }
    let scale = (THUMB_MAX.0 as f32 / w as f32).min(THUMB_MAX.1 as f32 / h as f32).min(1.0);
    if scale >= 1.0 {
        return (frame.clone(), 1.0);
    }
    let tw = ((w as f32 * scale).round() as u32).max(1);
    let th = ((h as f32 * scale).round() as u32).max(1);
    (imageops::resize(frame, tw, th, FilterType::Triangle), scale)
}

#[cfg(test)]
mod tests {
    use super::*;
    use image::Rgb;

    #[test]
    fn a_big_frame_is_scaled_to_fit_inside_the_thumbnail_box() {
        let frame = RgbImage::from_pixel(1920, 1080, Rgb([9, 9, 9]));
        let (thumb, scale) = thumbnail(&frame);
        assert!(thumb.width() <= THUMB_MAX.0 && thumb.height() <= THUMB_MAX.1);
        assert!((scale - 640.0 / 1920.0).abs() < 1e-6, "limited by width: {scale}");
        assert_eq!(thumb.width(), 640);
        assert_eq!(thumb.height(), 360);
    }

    #[test]
    fn a_tall_frame_is_limited_by_height() {
        let frame = RgbImage::from_pixel(600, 1200, Rgb([9, 9, 9]));
        let (thumb, scale) = thumbnail(&frame);
        assert!((scale - 400.0 / 1200.0).abs() < 1e-6);
        assert_eq!(thumb.height(), 400);
    }

    #[test]
    fn a_small_frame_is_not_enlarged() {
        let frame = RgbImage::from_pixel(320, 200, Rgb([9, 9, 9]));
        let (thumb, scale) = thumbnail(&frame);
        assert_eq!(scale, 1.0);
        assert_eq!(thumb.dimensions(), (320, 200));
    }

    #[test]
    fn a_blank_frame_finds_no_bags_and_says_so() {
        let frame = RgbImage::from_pixel(640, 480, Rgb([120, 120, 120]));
        let d = detection_of(&Kit::bundled(), &frame);
        assert_eq!(d.frame_size, (640, 480));
        assert!(d.inspection.title.is_none());
        assert_eq!(d.inspection.plant_count(), 0);
        assert!(d.inspection.summary().contains("BAG title was not found"));
    }

    #[test]
    fn polling_without_a_job_changes_nothing() {
        let mut state = TestState::default();
        assert!(!state.poll());
        assert!(!state.busy);
    }
}
