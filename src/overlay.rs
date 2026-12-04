//! Point dots over the game window (Windows only; nothing is drawn elsewhere).
//! A transparent, borderless, always-on-top window that ignores the mouse sits
//! over the game's client area. It shows:
//! - a flash with the point's name at the centre when a point is marked;
//! - while a point is being checked, a muted dot where the saved view's centre
//!   is, and an amber dot where the current view puts it. The amber dot moves
//!   with the measured shift and grows or shrinks with the scale.
//!
//! The window exists only while something is showing, so an idle app draws
//! nothing and does not repaint.
use std::time::{Duration, Instant};

use eframe::egui::{self, Align2, Color32, FontId, Frame, Pos2, Stroke, Vec2, ViewportBuilder, ViewportId};

use crate::capture::{self, GameWindow};
use crate::nav;
use crate::player::Aim;

/// How long a marked point's name stays up.
pub const FLASH_MS: u64 = 1200;
/// How often the game window's position is looked up again.
const POLL: Duration = Duration::from_secs(2);
const DOT_RADIUS: f32 = 10.0;
/// Colours from the grow room palette (see ui.rs).
pub const DONE: u32 = 0x7BD389;
pub const CURRENT: u32 = 0xE8A93B;
pub const UPCOMING: u32 = 0x8F9886;

fn hex(v: u32) -> Color32 {
    Color32::from_rgb((v >> 16) as u8, (v >> 8) as u8, v as u8)
}

/// Where the two dots go in a window of `w` x `h` pixels: the saved view's
/// centre (target) and the current view's centre (measured). The view's
/// offset is scaled from view pixels to window pixels.
pub fn dots(aim: &Aim, w: f32, h: f32) -> (Pos2, Pos2) {
    let target = Pos2::new(w / 2.0, h / 2.0);
    let vw = nav::VIEW_W as f32;
    let vh = nav::VIEW_H as f32;
    let current = Pos2::new(target.x + aim.dx / vw * w, target.y + aim.dy / vh * h);
    (target, current)
}

/// Radius of the measured dot: the base radius times the scale, kept on screen.
pub fn dot_radius(scale: f32) -> f32 {
    (DOT_RADIUS * scale).clamp(4.0, 30.0)
}

/// Fade of the flash, 1 at the mark and 0 when it is over.
pub fn flash_alpha(elapsed_ms: u64) -> f32 {
    1.0 - (elapsed_ms as f32 / FLASH_MS as f32).clamp(0.0, 1.0)
}

pub struct Overlay {
    window: Option<GameWindow>,
    polled: Option<Instant>,
    flash: Option<(String, Instant)>,
}

impl Default for Overlay {
    fn default() -> Self {
        Self::new()
    }
}

impl Overlay {
    pub fn new() -> Self {
        Self { window: None, polled: None, flash: None }
    }

    /// A point was marked: its name flashes at the centre.
    pub fn flash(&mut self, label: String) {
        self.flash = Some((label, Instant::now()));
    }

    /// Draws the dots for this frame. Returns true while something is on
    /// screen, so the caller keeps repainting only then. `aim` is the view
    /// check in progress, if any.
    pub fn show(&mut self, ctx: &egui::Context, aim: Option<&Aim>) -> bool {
        // GREENHOUSE_TEST_OVERLAY=1: draw over a stand-in 1280x720 "game" at the
        // top-left even without the game (and on Linux), to test the overlay.
        let test = std::env::var("GREENHOUSE_TEST_OVERLAY").map(|v| v == "1").unwrap_or(false);
        if !cfg!(windows) && !test {
            return false;
        }
        if self.polled.is_none_or(|t| t.elapsed() >= POLL) {
            self.window = capture::find_game_window();
            if self.window.is_none() && test {
                self.window = Some(capture::GameWindow::test_stand_in());
            }
            self.polled = Some(Instant::now());
        }
        let flash = self.flash.as_ref().map(|(l, t)| (l.clone(), t.elapsed().as_millis() as u64)).filter(|(_, ms)| *ms < FLASH_MS);
        if flash.is_none() {
            self.flash = None;
        }
        let Some(game) = self.window else {
            return false;
        };
        if flash.is_none() && aim.is_none() {
            return false;
        }

        let ppp = ctx.pixels_per_point();
        let size_pt = Vec2::new(game.size.0 as f32 / ppp, game.size.1 as f32 / ppp);
        let pos_pt = egui::pos2(game.origin.0 as f32 / ppp, game.origin.1 as f32 / ppp);
        let builder = ViewportBuilder::default()
            .with_title("Greenhouse point markers")
            .with_position(pos_pt)
            .with_inner_size(size_pt)
            .with_decorations(false)
            .with_transparent(true)
            .with_always_on_top()
            .with_mouse_passthrough(true)
            // Never takes focus: a focus change here would look like ROB RUN
            // losing focus and pause the run.
            .with_active(false)
            .with_resizable(false);
        let aim = aim.cloned();
        ctx.show_viewport_immediate(ViewportId::from_hash_of("greenhouse-point-markers"), builder, |ctx, _class| {
            egui::CentralPanel::default().frame(Frame::none()).show(ctx, |ui| {
                let p = ui.painter();
                let (w, h) = (size_pt.x, size_pt.y);
                if let Some((label, ms)) = &flash {
                    let a = flash_alpha(*ms);
                    let centre = Pos2::new(w / 2.0, h / 2.0);
                    p.circle_filled(centre, 5.0, with_alpha(DONE, a));
                    p.text(centre + Vec2::new(0.0, -18.0), Align2::CENTER_CENTER, label, FontId::proportional(14.0), with_alpha(DONE, a));
                }
                if let Some(aim) = &aim {
                    let (target, current) = dots(aim, w, h);
                    p.circle_stroke(target, 6.0, Stroke::new(1.5_f32, hex(UPCOMING)));
                    p.circle_filled(current, dot_radius(aim.scale), hex(CURRENT));
                    let colour = if aim.done { DONE } else { CURRENT };
                    p.text(current + Vec2::new(0.0, -dot_radius(aim.scale) - 10.0), Align2::CENTER_CENTER, &aim.label, FontId::proportional(14.0), hex(colour));
                }
            });
        });
        true
    }
}

fn with_alpha(v: u32, a: f32) -> Color32 {
    let c = hex(v);
    Color32::from_rgba_unmultiplied(c.r(), c.g(), c.b(), (a.clamp(0.0, 1.0) * 255.0) as u8)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn aim(dx: f32, dy: f32, scale: f32) -> Aim {
        Aim { label: "T1".into(), dx, dy, scale, done: false }
    }

    #[test]
    fn target_dot_is_the_centre_and_a_centred_view_puts_both_there() {
        let (t, c) = dots(&aim(0.0, 0.0, 1.0), 1280.0, 720.0);
        assert_eq!(t, Pos2::new(640.0, 360.0));
        assert_eq!(c, t);
    }

    #[test]
    fn view_shift_is_scaled_to_the_window() {
        // 32 view px to the right of 320 is a tenth of the window width.
        let (t, c) = dots(&aim(32.0, -9.0, 1.0), 1000.0, 500.0);
        assert!((c.x - t.x - 100.0).abs() < 1e-3, "{c:?}");
        assert!((c.y - t.y + 50.0).abs() < 1e-3, "{c:?}");
    }

    #[test]
    fn dot_grows_with_scale_and_stays_on_screen() {
        assert!(dot_radius(1.1) > dot_radius(0.9));
        assert_eq!(dot_radius(0.01), 4.0);
        assert_eq!(dot_radius(100.0), 30.0);
    }

    #[test]
    fn flash_fades_over_its_time() {
        assert_eq!(flash_alpha(0), 1.0);
        assert!((flash_alpha(FLASH_MS / 2) - 0.5).abs() < 0.01);
        assert_eq!(flash_alpha(FLASH_MS), 0.0);
    }
}
