//! Replay. A `Plan` (route + options) is played against an `Output`. The real
//! output drives enigo and captures the game window; tests use a mock that
//! records calls against a fake clock.
use std::collections::BTreeSet;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::time::Instant;

use image::RgbImage;

use crate::capture;
use crate::keys;
use crate::nav::{self, Move, Rng};
use crate::route::{InputEvent, PointKind, Route, Segment, Snapshot};
use crate::vision;

/// Stop requests are checked at least this often while waiting.
pub const SLICE_MS: u64 = 50;
/// Wait after tapping Harvest at Deposit, for the safe UI to open.
pub const DEPOSIT_UI_WAIT_MS: u64 = 800;
/// Wait after moving onto a bag cell, before clicking it.
pub const BAG_SETTLE_MS: u64 = 120;
/// Wait after clicking a bag cell.
pub const BAG_CLICK_WAIT_MS: u64 = 150;
/// Wait after closing the safe.
pub const CLOSE_WAIT_MS: u64 = 300;
/// How many scan-and-click passes a bag scan makes. Items can shift after a
/// click, so the bag is scanned again; the limit stops a click that never
/// moves its item from looping.
pub const MAX_BAG_PASSES: u32 = 3;
/// Most tries to line the view up at one point before the run stops.
pub const CORRECTION_TRIES: u32 = 12;
/// Below this score the view is not the saved one, so the run stops.
pub const LOST_SCORE: f32 = 0.45;
/// A scale within this of 1 counts as aligned.
pub const SCALE_TOL: f32 = 0.03;
/// A sideways shift within this share of the view width counts as aligned.
pub const STRAFE_TOL: f32 = 0.04;
/// A compass offset within this many strip pixels counts as aligned.
pub const HEADING_TOL_PX: f32 = 3.0;
/// The compass reading must be at least this good before the camera is turned.
const HEADING_MIN_SCORE: f32 = 0.5;
/// How long W or S is tapped to change distance, and A or D to strafe.
pub const SCALE_TAP_MS: u64 = 120;
pub const STRAFE_TAP_MS: u64 = 100;
/// Wait after each correction, for the camera to settle.
pub const SETTLE_MS: u64 = 150;
/// The mouse move used to measure how far the compass turns per mouse pixel.
pub const CALIBRATE_PX: i32 = 200;
pub const CALIBRATE_WAIT_MS: u64 = 300;
/// Shown and noted once when this system cannot see the game.
pub const VIEW_UNSUPPORTED_NOTE: &str = "Visual checks are skipped: this system cannot see the game window.";
/// Shown and returned when the game window is missing before a run or a deposit.
pub const GAME_NOT_OPEN: &str = "ROB RUN.exe isn't open (or is minimised). Start the game, then press Start.";
/// Noted instead of depositing on systems that cannot find the game window.
pub const WINDOWS_ONLY_NOTE: &str = "Deposit only works on Windows, where the app finds ROB RUN.exe. Nothing was clicked.";

/// Where the game's client area is on screen, in screen pixels.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct GameFrame {
    pub x: i32,
    pub y: i32,
    pub w: u32,
    pub h: u32,
}

/// What the output can say about the game window.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum GameState {
    Found(GameFrame),
    /// Windows, but no visible, non-minimised ROB RUN.exe window.
    Closed,
    /// This system cannot find game windows, so deposit clicks nothing.
    Unsupported,
}

/// Input the player can send. Keys are key codes from `keys`.
pub trait Output {
    fn key(&mut self, code: u32, down: bool) -> Result<(), String>;
    /// Button index: 0 Left, 1 Right, 2 Middle, 3 Back, 4 Forward.
    fn button(&mut self, button: u8, down: bool) -> Result<(), String>;
    fn move_rel(&mut self, dx: i32, dy: i32) -> Result<(), String>;
    fn move_abs(&mut self, x: i32, y: i32) -> Result<(), String>;
    /// Monotonic clock in ms.
    fn now_ms(&self) -> u64;
    /// Sleep (real sleep, or advance a fake clock in tests).
    fn sleep(&mut self, ms: u64);
    /// Where the game window is right now.
    fn game_frame(&mut self) -> GameState;
    /// Copies the screen rectangle (x, y, w, h). None when this system cannot
    /// capture the screen.
    fn capture(&mut self, x: i32, y: i32, w: u32, h: u32) -> Option<RgbImage>;
}

#[derive(Clone, Debug, PartialEq)]
pub struct Options {
    pub table_wait_ms: u64,
    pub regrow_wait_ms: u64,
    pub harvest_key: u32,
    /// Button index, see `Output::button`. Used for the bag clicks.
    pub click_button: u8,
    /// Key that closes the safe after a deposit.
    pub close_key: u32,
    /// Random short walk during the regrow wait (see `anti_afk_walk`).
    pub anti_afk: bool,
    pub anti_afk_every_ms: u64,
    /// Compare the view with the saved one at each point before acting.
    pub visual_correction: bool,
    /// Seed for the walk steps. The app seeds it from the clock.
    pub seed: u64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Plan {
    pub route: Route,
    pub opts: Options,
}

#[derive(Clone, Debug, PartialEq)]
pub enum Report {
    Step(String),
    Cycle(u32),
    Deposited(u32),
    Note(String),
    /// How the view stands against the saved one for the point being
    /// checked. `None` clears it.
    Aim(Option<Aim>),
}

/// The view check at one point. `dx` and `dy` are in view pixels (the
/// snapshot's view is `nav::VIEW_W` wide). `done` means aligned.
#[derive(Clone, Debug, PartialEq)]
pub struct Aim {
    pub label: String,
    pub dx: f32,
    pub dy: f32,
    pub scale: f32,
    pub done: bool,
}

/// The name shown for a point, in the route strip and in messages.
pub fn point_name(to: PointKind) -> String {
    match to {
        PointKind::Home | PointKind::HomeReturn => "Home".to_string(),
        PointKind::Table(i) => format!("T{i}"),
        PointKind::Deposit => "Safe".to_string(),
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum End {
    Stopped,
    /// `max_cycles` reached (used by tests; the app runs until stopped).
    Finished,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
enum Held {
    Key(u32),
    Button(u8),
}

/// Keys and buttons the real output currently holds down. The panic hook
/// releases them before the process exits.
static HELD_NOW: Mutex<BTreeSet<Held>> = Mutex::new(BTreeSet::new());

fn lock_held() -> std::sync::MutexGuard<'static, BTreeSet<Held>> {
    HELD_NOW.lock().unwrap_or_else(|p| p.into_inner())
}

/// Maps a button index to enigo's button.
pub fn button_from_index(b: u8) -> enigo::Button {
    match b {
        1 => enigo::Button::Right,
        2 => enigo::Button::Middle,
        3 => enigo::Button::Back,
        4 => enigo::Button::Forward,
        _ => enigo::Button::Left,
    }
}

/// Releases everything the real output still holds. Safe to call at any time.
pub fn release_all_held_now() {
    let held: Vec<Held> = std::mem::take(&mut *lock_held()).into_iter().collect();
    if held.is_empty() {
        return;
    }
    let Ok(mut enigo) = enigo::Enigo::new(&enigo::Settings::default()) else {
        log::error!("Could not release {} held input(s): the input system is unavailable", held.len());
        return;
    };
    use enigo::{Direction, Keyboard, Mouse};
    for h in held {
        let result = match h {
            Held::Key(c) => match keys::to_enigo(c) {
                Some(k) => enigo.key(k, Direction::Release).map_err(|e| e.to_string()),
                None => Ok(()),
            },
            Held::Button(b) => enigo
                .button(button_from_index(b), Direction::Release)
                .map_err(|e| e.to_string()),
        };
        if let Err(e) = result {
            log::error!("Could not release a held input: {e}");
        }
    }
}

/// enigo-backed output used by the app.
pub struct EnigoOutput {
    enigo: enigo::Enigo,
    start: Instant,
    warned_keys: BTreeSet<u32>,
}

impl EnigoOutput {
    pub fn new() -> Result<Self, String> {
        let enigo = enigo::Enigo::new(&enigo::Settings::default()).map_err(|e| {
            format!("Couldn't start the input system ({e}). On macOS allow Accessibility access in System Settings > Privacy & Security.")
        })?;
        Ok(Self { enigo, start: Instant::now(), warned_keys: BTreeSet::new() })
    }
}

impl Output for EnigoOutput {
    fn key(&mut self, code: u32, down: bool) -> Result<(), String> {
        use enigo::{Direction, Keyboard};
        let dir = if down { Direction::Press } else { Direction::Release };
        let Some(k) = keys::to_enigo(code) else {
            if self.warned_keys.insert(code) {
                log::warn!("Key '{}' cannot be replayed on this OS yet; skipped", keys::name(code));
            }
            return Ok(());
        };
        self.enigo.key(k, dir).map_err(|e| e.to_string())?;
        let mut held = lock_held();
        if down {
            held.insert(Held::Key(code));
        } else {
            held.remove(&Held::Key(code));
        }
        Ok(())
    }

    fn button(&mut self, button: u8, down: bool) -> Result<(), String> {
        use enigo::{Direction, Mouse};
        let dir = if down { Direction::Press } else { Direction::Release };
        self.enigo.button(button_from_index(button), dir).map_err(|e| e.to_string())?;
        let mut held = lock_held();
        if down {
            held.insert(Held::Button(button));
        } else {
            held.remove(&Held::Button(button));
        }
        Ok(())
    }

    fn move_rel(&mut self, dx: i32, dy: i32) -> Result<(), String> {
        use enigo::{Coordinate, Mouse};
        self.enigo.move_mouse(dx, dy, Coordinate::Rel).map_err(|e| e.to_string())
    }

    fn move_abs(&mut self, x: i32, y: i32) -> Result<(), String> {
        use enigo::{Coordinate, Mouse};
        self.enigo.move_mouse(x, y, Coordinate::Abs).map_err(|e| e.to_string())
    }

    fn now_ms(&self) -> u64 {
        self.start.elapsed().as_millis() as u64
    }

    fn sleep(&mut self, ms: u64) {
        std::thread::sleep(std::time::Duration::from_millis(ms));
    }

    fn game_frame(&mut self) -> GameState {
        if !cfg!(windows) {
            return GameState::Unsupported;
        }
        match capture::find_game_window() {
            Some(w) => GameState::Found(GameFrame { x: w.origin.0, y: w.origin.1, w: w.size.0, h: w.size.1 }),
            None => GameState::Closed,
        }
    }

    fn capture(&mut self, x: i32, y: i32, w: u32, h: u32) -> Option<RgbImage> {
        capture::screen_rect(x, y, w, h)
    }
}

enum Halt {
    Stopped,
    Failed(String),
}

impl From<String> for Halt {
    fn from(s: String) -> Self {
        Halt::Failed(s)
    }
}

struct Runner<'a, O: Output> {
    out: &'a mut O,
    stop: &'a AtomicBool,
    opts: &'a Options,
    report: &'a mut dyn FnMut(Report),
    held: BTreeSet<Held>,
    deposited: u32,
    rng: Rng,
    /// Mouse pixels per compass pixel. Measured once per run.
    gain: Option<f32>,
    gain_failed: bool,
    view_noted: bool,
}

impl<O: Output> Runner<'_, O> {
    fn check_stop(&self) -> Result<(), Halt> {
        if self.stop.load(Ordering::SeqCst) {
            Err(Halt::Stopped)
        } else {
            Ok(())
        }
    }

    /// Waits until the output clock reaches `deadline`, checking the stop
    /// flag at least every `SLICE_MS`.
    fn wait_until(&mut self, deadline: u64) -> Result<(), Halt> {
        loop {
            self.check_stop()?;
            let now = self.out.now_ms();
            if now >= deadline {
                return Ok(());
            }
            self.out.sleep((deadline - now).min(SLICE_MS));
        }
    }

    fn wait_for(&mut self, ms: u64) -> Result<(), Halt> {
        let deadline = self.out.now_ms() + ms;
        self.wait_until(deadline)
    }

    fn apply(&mut self, ev: InputEvent) -> Result<(), Halt> {
        self.check_stop()?;
        match ev {
            InputEvent::KeyDown(c) => {
                self.out.key(c, true)?;
                self.held.insert(Held::Key(c));
            }
            InputEvent::KeyUp(c) => {
                self.out.key(c, false)?;
                self.held.remove(&Held::Key(c));
            }
            InputEvent::ButtonDown(b) => {
                self.out.button(b, true)?;
                self.held.insert(Held::Button(b));
            }
            InputEvent::ButtonUp(b) => {
                self.out.button(b, false)?;
                self.held.remove(&Held::Button(b));
            }
            InputEvent::MouseDelta { dx, dy } => self.out.move_rel(dx, dy)?,
        }
        Ok(())
    }

    /// Releases every key and button the replay still holds.
    fn release_held(&mut self) -> Result<(), String> {
        let held: Vec<Held> = std::mem::take(&mut self.held).into_iter().collect();
        for h in held {
            match h {
                Held::Key(c) => self.out.key(c, false)?,
                Held::Button(b) => self.out.button(b, false)?,
            }
        }
        Ok(())
    }

    /// Presses and releases a key the replay does not need to hold.
    fn tap(&mut self, key: u32) -> Result<(), Halt> {
        self.out.key(key, true)?;
        self.out.key(key, false)?;
        Ok(())
    }

    fn tap_harvest(&mut self) -> Result<(), Halt> {
        let key = self.opts.harvest_key;
        self.tap(key)
    }

    /// Holds a key and records it, so a stop releases it.
    fn press(&mut self, code: u32) -> Result<(), Halt> {
        self.out.key(code, true)?;
        self.held.insert(Held::Key(code));
        Ok(())
    }

    fn release(&mut self, code: u32) -> Result<(), Halt> {
        self.out.key(code, false)?;
        self.held.remove(&Held::Key(code));
        Ok(())
    }

    /// Presses a key for `ms` and lets it go.
    fn tap_for(&mut self, code: u32, ms: u64) -> Result<(), Halt> {
        self.press(code)?;
        self.wait_for(ms)?;
        self.release(code)
    }

    /// Waits out the regrow. With anti-AFK on, a short walk runs every
    /// `anti_afk_every_ms` from the start of the wait (the schedule does not
    /// drift with the walk's length). After each walk the view is lined up
    /// with the Home view again, when the route has one.
    fn wait_regrow(&mut self, home: Option<&Snapshot>) -> Result<(), Halt> {
        let every = self.opts.anti_afk_every_ms;
        if !self.opts.anti_afk || every == 0 {
            return self.wait_for(self.opts.regrow_wait_ms);
        }
        let start = self.out.now_ms();
        let end = start + self.opts.regrow_wait_ms;
        let mut next = start + every;
        let mut walks = 0u32;
        while next < end {
            self.wait_until(next)?;
            walks += 1;
            (self.report)(Report::Note(format!("Anti-AFK walk {walks}: a few steps out, then back")));
            self.anti_afk_walk()?;
            if let Some(h) = home {
                self.correct_view(h, "Home")?;
            }
            next += every;
        }
        self.wait_until(end)
    }

    /// A few random steps (turns and W, A, S or D holds), then the same steps
    /// undone in reverse. The character ends where it started.
    fn anti_afk_walk(&mut self) -> Result<(), Halt> {
        let forward = nav::plan_walk(&mut self.rng);
        let back = nav::inverse(&forward);
        log::info!("Anti-AFK walk: {} steps out, {} back", forward.len(), back.len());
        for m in forward.iter().chain(back.iter()) {
            self.check_stop()?;
            match *m {
                Move::Turn(dx) => self.out.move_rel(dx, 0)?,
                Move::Hold(key, ms) => self.tap_for(key, ms)?,
            }
        }
        Ok(())
    }

    /// What the game looks like now, or None when this system cannot see it.
    /// Stops the run when the window is gone or cannot be copied.
    fn grab_snapshot(&mut self) -> Result<Option<Snapshot>, Halt> {
        let frame = match self.out.game_frame() {
            GameState::Found(f) => f,
            GameState::Closed => return Err(Halt::Failed(GAME_NOT_OPEN.to_string())),
            GameState::Unsupported => return Ok(None),
        };
        let Some(img) = self.out.capture(frame.x, frame.y, frame.w, frame.h) else {
            return Err(Halt::Failed("Couldn't capture the game window, so the view could not be checked.".to_string()));
        };
        Ok(Some(nav::snapshot_of(&img)))
    }

    fn note_view_unsupported(&mut self) {
        if !self.view_noted {
            self.view_noted = true;
            log::warn!("{VIEW_UNSUPPORTED_NOTE}");
            (self.report)(Report::Note(VIEW_UNSUPPORTED_NOTE.to_string()));
        }
    }

    /// Mouse pixels per compass pixel, measured by turning the mouse
    /// CALIBRATE_PX and back. None when the compass could not be read; then
    /// heading correction is off for the rest of the run.
    fn turn_gain(&mut self) -> Result<Option<f32>, Halt> {
        if let Some(g) = self.gain {
            return Ok(Some(g));
        }
        if self.gain_failed {
            return Ok(None);
        }
        let before = self.grab_snapshot();
        self.out.move_rel(CALIBRATE_PX, 0)?;
        self.wait_for(CALIBRATE_WAIT_MS)?;
        let after = self.grab_snapshot();
        self.out.move_rel(-CALIBRATE_PX, 0)?;
        self.wait_for(CALIBRATE_WAIT_MS)?;
        let (before, after) = (before?, after?);
        let measured = match (before, after) {
            (Some(a), Some(b)) => nav::compass_shift(&a.heading, &b.heading),
            _ => None,
        };
        match measured {
            Some((m, score)) if score >= HEADING_MIN_SCORE && m.abs() >= 1.0 => {
                let g = CALIBRATE_PX as f32 / m;
                log::info!("Compass calibrated: {CALIBRATE_PX} mouse px turned it {m:.1} strip px (gain {g:.2})");
                self.gain = Some(g);
                Ok(Some(g))
            }
            _ => {
                self.gain_failed = true;
                log::warn!("Compass calibration failed (reading {measured:?}); heading correction is off for this run");
                (self.report)(Report::Note(
                    "Heading correction is off: the compass did not respond to a test turn.".to_string(),
                ));
                Ok(None)
            }
        }
    }

    /// Turns the camera towards the saved heading when the compass is off by
    /// more than HEADING_TOL_PX. True when it turned, so the caller looks again.
    fn align_heading(&mut self, saved: &Snapshot, now: &Snapshot) -> Result<bool, Halt> {
        let Some((shift, score)) = nav::compass_shift(&saved.heading, &now.heading) else {
            return Ok(false);
        };
        if shift.abs() < HEADING_TOL_PX || score < HEADING_MIN_SCORE {
            return Ok(false);
        }
        let Some(gain) = self.turn_gain()? else {
            return Ok(false);
        };
        let turn = (-shift * gain).round().clamp(-600.0, 600.0) as i32;
        if turn == 0 {
            return Ok(false);
        }
        log::info!("Correction: compass off by {shift:.1} px, turning the mouse {turn} px");
        self.out.move_rel(turn, 0)?;
        self.wait_for(SETTLE_MS)?;
        Ok(true)
    }

    /// Lines the view up with a saved snapshot. Turns to the saved heading
    /// first, then steps forward or back (scale) and strafes (horizontal
    /// shift) until the scene matches. Each action is followed by a fresh
    /// look, at most CORRECTION_TRIES times. Stops the run when the view is
    /// not the saved one.
    fn correct_view(&mut self, saved: &Snapshot, point: &str) -> Result<(), Halt> {
        if !self.opts.visual_correction {
            return Ok(());
        }
        let lost = || {
            Halt::Failed(format!(
                "Lost at {point}: the view doesn't match what was saved. Walk there and press Start again."
            ))
        };
        for attempt in 1..=CORRECTION_TRIES {
            self.check_stop()?;
            let Some(now) = self.grab_snapshot()? else {
                self.note_view_unsupported();
                return Ok(());
            };
            if (now.frame_w, now.frame_h) != (saved.frame_w, saved.frame_h) {
                return Err(Halt::Failed(format!(
                    "The game window is {}x{}, but this route was recorded at {}x{}. Record it again at this size, or turn off visual correction in Settings.",
                    now.frame_w, now.frame_h, saved.frame_w, saved.frame_h
                )));
            }
            if self.align_heading(saved, &now)? {
                continue;
            }
            let Some(off) = nav::view_offset(&saved.view, &now.view) else {
                (self.report)(Report::Aim(None));
                return Err(lost());
            };
            let aligned = (off.scale - 1.0).abs() <= SCALE_TOL && off.dx.abs() <= STRAFE_TOL * nav::VIEW_W as f32;
            (self.report)(Report::Aim(Some(Aim {
                label: point.to_string(),
                dx: off.dx,
                dy: off.dy,
                scale: off.scale,
                done: aligned && off.score >= LOST_SCORE,
            })));
            if off.score < LOST_SCORE {
                log::warn!("Correction at {point}: view score {:.3} is below {LOST_SCORE}; stopping", off.score);
                (self.report)(Report::Aim(None));
                return Err(lost());
            }
            if (off.scale - 1.0).abs() > SCALE_TOL {
                let key = if off.scale > 1.0 { keys::VK_S } else { keys::VK_W };
                log::info!("Correction at {point} ({attempt}): scale {:.3}, tapping {}", off.scale, keys::name(key));
                self.tap_for(key, SCALE_TAP_MS)?;
            } else if off.dx.abs() > STRAFE_TOL * nav::VIEW_W as f32 {
                let key = if off.dx > 0.0 { keys::VK_D } else { keys::VK_A };
                log::info!("Correction at {point} ({attempt}): shift {:.1} px, tapping {}", off.dx, keys::name(key));
                self.tap_for(key, STRAFE_TAP_MS)?;
            } else {
                log::info!(
                    "View at {point} lined up (scale {:.3}, shift {:.1}, score {:.3}, after {attempt} look(s))",
                    off.scale,
                    off.dx,
                    off.score
                );
                return Ok(());
            }
            self.wait_for(SETTLE_MS)?;
        }
        (self.report)(Report::Aim(None));
        Err(Halt::Failed(format!(
            "Lost at {point}: couldn't line the view up with the saved one after {CORRECTION_TRIES} tries. Walk there and press Start again."
        )))
    }

    fn run_segment(&mut self, seg: &Segment) -> Result<(), Halt> {
        self.check_stop()?;
        (self.report)(Report::Step(match seg.to {
            PointKind::Home => "Going Home".to_string(),
            PointKind::Table(i) => format!("Walking to table {i}"),
            PointKind::Deposit => "Walking to Deposit".to_string(),
            PointKind::HomeReturn => "Walking back Home".to_string(),
        }));
        let start = self.out.now_ms();
        for te in &seg.events {
            self.wait_until(start + te.t_ms)?;
            self.apply(te.ev)?;
        }
        self.wait_until(start + seg.end_ms)?;
        if let Some(saved) = &seg.snapshot {
            self.correct_view(saved, &point_name(seg.to))?;
        }

        match seg.to {
            PointKind::Home => {}
            PointKind::Table(i) => {
                (self.report)(Report::Step(format!("Harvesting table {i}")));
                self.tap_harvest()?;
                self.wait_for(self.opts.table_wait_ms)?;
            }
            PointKind::Deposit => {
                (self.report)(Report::Step("Depositing".to_string()));
                self.tap_harvest()?;
                self.wait_for(DEPOSIT_UI_WAIT_MS)?;
                self.deposit_bag()?;
            }
            PointKind::HomeReturn => {
                (self.report)(Report::Step("Waiting for regrow".to_string()));
                self.wait_regrow(seg.snapshot.as_ref())?;
            }
        }
        Ok(())
    }

    /// Finds the plant bags in the game window and clicks each one into the
    /// safe. The window is captured again after each pass (up to
    /// MAX_BAG_PASSES), because items can move. Cells are clicked last to
    /// first, so a click does not shift a cell still to be clicked.
    ///
    /// Stops the run with GAME_NOT_OPEN when the game window is missing. When
    /// the title is not found, nothing is clicked and the safe is still closed.
    fn deposit_bag(&mut self) -> Result<(), Halt> {
        let frame = match self.out.game_frame() {
            GameState::Found(f) => f,
            GameState::Closed => return Err(Halt::Failed(GAME_NOT_OPEN.to_string())),
            GameState::Unsupported => {
                log::warn!("{WINDOWS_ONLY_NOTE}");
                (self.report)(Report::Note(WINDOWS_ONLY_NOTE.to_string()));
                return Ok(());
            }
        };
        let button = self.opts.click_button;
        for pass in 1..=MAX_BAG_PASSES {
            self.check_stop()?;
            let Some(img) = self.out.capture(frame.x, frame.y, frame.w, frame.h) else {
                (self.report)(Report::Note("Couldn't capture the game window, so nothing was clicked".to_string()));
                break;
            };
            let cells = match vision::find_plant_bags(&img) {
                Ok(cells) => cells,
                Err(msg) => {
                    (self.report)(Report::Note(msg));
                    break;
                }
            };
            if cells.is_empty() {
                if pass == 1 {
                    (self.report)(Report::Note("No plant bags found in the bag".to_string()));
                }
                break;
            }
            (self.report)(Report::Note(format!("Pass {pass}: {} plant bag(s) found", cells.len())));
            for (cx, cy) in cells.into_iter().rev() {
                self.check_stop()?;
                self.out.move_abs(frame.x + cx, frame.y + cy)?;
                self.wait_for(BAG_SETTLE_MS)?;
                self.out.button(button, true)?;
                self.out.button(button, false)?;
                self.deposited += 1;
                (self.report)(Report::Deposited(self.deposited));
                self.wait_for(BAG_CLICK_WAIT_MS)?;
            }
        }
        let close = self.opts.close_key;
        self.tap(close)?;
        self.wait_for(CLOSE_WAIT_MS)
    }
}

/// Plays the route until `stop` is set (or `max_cycles` cycles have run).
/// Keys still held when the replay ends are released.
pub fn run<O: Output>(
    plan: &Plan,
    out: &mut O,
    stop: &AtomicBool,
    max_cycles: Option<u32>,
    report: &mut dyn FnMut(Report),
) -> Result<End, String> {
    if plan.route.segments.is_empty() {
        return Err("The loaded config has no route. Record one in the Setup tab.".to_string());
    }
    let mut runner = Runner {
        out,
        stop,
        opts: &plan.opts,
        report,
        held: BTreeSet::new(),
        deposited: 0,
        rng: Rng::new(plan.opts.seed),
        gain: None,
        gain_failed: false,
        view_noted: false,
    };
    // The Home view is carried by the final leg, which arrives Home.
    let home = plan
        .route
        .segments
        .last()
        .filter(|s| s.to == PointKind::HomeReturn)
        .and_then(|s| s.snapshot.as_ref());
    let mut cycle = 0u32;
    let outcome: Result<End, Halt> = loop {
        if max_cycles.is_some_and(|m| cycle >= m) {
            break Ok(End::Finished);
        }
        cycle += 1;
        (runner.report)(Report::Cycle(cycle));
        let mut failed = None;
        // Return to Home: the view is lined up with the Home view before each cycle.
        if let Some(h) = home {
            if let Err(e) = runner.correct_view(h, "Home") {
                failed = Some(e);
            }
        }
        if failed.is_none() {
            for seg in &plan.route.segments {
                if let Err(h) = runner.run_segment(seg) {
                    failed = Some(h);
                    break;
                }
            }
        }
        if let Some(h) = failed {
            break Err(h);
        }
        // Keys held across the cycle boundary are released so the game
        // never sees a key stuck down between cycles.
        if let Err(e) = runner.release_held() {
            break Err(Halt::Failed(e));
        }
    };

    let release = runner.release_held();
    // Keep the shared held-set in sync for the panic hook.
    match outcome {
        Ok(end) => release.map(|_| end),
        Err(Halt::Stopped) => release.map(|_| End::Stopped),
        Err(Halt::Failed(e)) => Err(e),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::keys::{VK_A, VK_D, VK_E, VK_ESCAPE, VK_S, VK_W};
    use crate::route::TimedEvent;
    use crate::vision::fixtures;
    use image::imageops::{self, FilterType};
    use std::sync::Arc;

    const HUD_1080: &[u8] = include_bytes!("../tests/fixtures/hud_1080p.png");
    const UNRELATED: &[u8] = include_bytes!("../tests/fixtures/safe_and_bag.png");

    /// Where the fixture sits on the fake screen, so clicks must add it.
    const ORIGIN: (i32, i32) = (100, 50);

    #[derive(Debug, Clone, PartialEq)]
    enum Call {
        Key(u32, bool),
        Button(u8, bool),
        Rel(i32, i32),
        Abs(i32, i32),
    }

    /// Fake output: time only moves through `sleep`. Records (time, call).
    /// `image` is the whole fake screen; `capture` crops it. With `consume`
    /// set, a button press erases a box round the last move, as if the plant
    /// bag moved to the safe.
    struct Mock {
        calls: Vec<(u64, Call)>,
        clock: u64,
        sleeps: u32,
        stop_after_sleeps: Option<(u32, Arc<AtomicBool>)>,
        game: GameState,
        image: Option<RgbImage>,
        consume: bool,
        last_abs: (i32, i32),
        captures: u32,
    }

    impl Mock {
        /// A fake screen with the fixture (with `pasted` bags) at `ORIGIN`.
        fn with_picture(pic: &RgbImage) -> Self {
            let mut m = Self::new();
            m.image = Some(fixtures::canvas_with(pic, (ORIGIN.0 as u32, ORIGIN.1 as u32)));
            m.game = GameState::Found(GameFrame { x: ORIGIN.0, y: ORIGIN.1, w: pic.width(), h: pic.height() });
            m
        }
        fn new() -> Self {
            Self {
                calls: Vec::new(),
                clock: 0,
                sleeps: 0,
                stop_after_sleeps: None,
                game: GameState::Found(GameFrame { x: ORIGIN.0, y: ORIGIN.1, w: 1009, h: 768 }),
                image: None,
                consume: false,
                last_abs: (0, 0),
                captures: 0,
            }
        }
        fn erase_at_last_move(&mut self) {
            let Some(img) = self.image.as_mut() else { return };
            let (cx, cy) = self.last_abs;
            for y in (cy - 36)..(cy + 36) {
                for x in (cx - 36)..(cx + 36) {
                    if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() {
                        img.put_pixel(x as u32, y as u32, image::Rgb([30, 30, 30]));
                    }
                }
            }
        }
        fn push(&mut self, c: Call) {
            self.calls.push((self.clock, c));
        }
        fn only(&self) -> Vec<Call> {
            self.calls.iter().map(|(_, c)| c.clone()).collect()
        }
        fn taps_of(&self, code: u32) -> Vec<u64> {
            self.calls
                .iter()
                .filter(|(_, c)| *c == Call::Key(code, true))
                .map(|(t, _)| *t)
                .collect()
        }
    }

    impl Output for Mock {
        fn key(&mut self, code: u32, down: bool) -> Result<(), String> {
            self.push(Call::Key(code, down));
            Ok(())
        }
        fn button(&mut self, b: u8, down: bool) -> Result<(), String> {
            self.push(Call::Button(b, down));
            if down && self.consume {
                self.erase_at_last_move();
            }
            Ok(())
        }
        fn move_rel(&mut self, dx: i32, dy: i32) -> Result<(), String> {
            self.push(Call::Rel(dx, dy));
            Ok(())
        }
        fn move_abs(&mut self, x: i32, y: i32) -> Result<(), String> {
            self.last_abs = (x, y);
            self.push(Call::Abs(x, y));
            Ok(())
        }
        fn now_ms(&self) -> u64 {
            self.clock
        }
        fn sleep(&mut self, ms: u64) {
            self.clock += ms;
            self.sleeps += 1;
            if let Some((n, flag)) = &self.stop_after_sleeps {
                if self.sleeps >= *n {
                    flag.store(true, Ordering::SeqCst);
                }
            }
        }
        fn game_frame(&mut self) -> GameState {
            self.game
        }
        fn capture(&mut self, x: i32, y: i32, w: u32, h: u32) -> Option<RgbImage> {
            self.captures += 1;
            let img = self.image.as_ref()?;
            if x < 0 || y < 0 || x as u32 + w > img.width() || y as u32 + h > img.height() {
                return None;
            }
            Some(image::imageops::crop_imm(img, x as u32, y as u32, w, h).to_image())
        }
    }

    fn seg(to: PointKind, events: Vec<(u64, InputEvent)>, end_ms: u64) -> Segment {
        Segment {
            to,
            events: events.into_iter().map(|(t_ms, ev)| TimedEvent { t_ms, ev }).collect(),
            end_ms,
            snapshot: None,
        }
    }

    fn opts() -> Options {
        Options {
            table_wait_ms: 5500,
            regrow_wait_ms: 600_000,
            harvest_key: VK_E,
            click_button: 4,
            close_key: VK_ESCAPE,
            anti_afk: false,
            anti_afk_every_ms: 300_000,
            visual_correction: true,
            seed: 1,
        }
    }

    fn plan(route: Route) -> Plan {
        Plan { route, opts: opts() }
    }

    /// Home -> Table1 -> Table2 -> Deposit -> HomeReturn, 1 s per leg.
    fn three_point_route() -> Route {
        Route {
            segments: vec![
                seg(PointKind::Table(1), vec![], 1000),
                seg(PointKind::Table(2), vec![], 1000),
                seg(PointKind::Deposit, vec![], 1000),
                seg(PointKind::HomeReturn, vec![], 1000),
            ],
        }
    }

    /// A deposit then a regrow with no waits, so only the bag scan runs.
    fn deposit_plan(click_button: u8) -> Plan {
        let route = Route {
            segments: vec![seg(PointKind::Deposit, vec![], 0), seg(PointKind::HomeReturn, vec![], 0)],
        };
        let mut p = plan(route);
        p.opts.regrow_wait_ms = 0;
        p.opts.click_button = click_button;
        p
    }

    fn button_calls(m: &Mock) -> Vec<Call> {
        m.only().into_iter().filter(|c| matches!(c, Call::Button(..))).collect()
    }

    fn moves(m: &Mock) -> Vec<Call> {
        m.only().into_iter().filter(|c| matches!(c, Call::Abs(..))).collect()
    }

    /// A regrow of `regrow_ms` with no route input, anti-AFK on or off, a walk
    /// every `every_ms`.
    fn regrow_plan(anti_afk: bool, regrow_ms: u64, every_ms: u64) -> Plan {
        let route = Route { segments: vec![seg(PointKind::HomeReturn, vec![], 0)] };
        let mut p = plan(route);
        p.opts.regrow_wait_ms = regrow_ms;
        p.opts.anti_afk = anti_afk;
        p.opts.anti_afk_every_ms = every_ms;
        p
    }

    fn walk_notes(notes: &[String]) -> usize {
        notes.iter().filter(|n| n.starts_with("Anti-AFK walk")).count()
    }

    fn no_flag() -> AtomicBool {
        AtomicBool::new(false)
    }

    #[test]
    fn taps_harvest_at_each_table_and_deposit() {
        let p = plan(three_point_route());
        let mut m = Mock::new();
        let end = run(&p, &mut m, &no_flag(), Some(1), &mut |_| {}).unwrap();
        assert_eq!(end, End::Finished);
        // Table1 at 1000, Table2 at 1000 + 5500 + 1000, Deposit after both waits.
        assert_eq!(m.taps_of(VK_E), vec![1000, 7500, 14000]);
    }

    #[test]
    fn every_tap_is_press_then_release() {
        let p = plan(three_point_route());
        let mut m = Mock::new();
        run(&p, &mut m, &no_flag(), Some(1), &mut |_| {}).unwrap();
        let calls = m.only();
        let first = calls.iter().position(|c| *c == Call::Key(VK_E, true)).unwrap();
        assert_eq!(calls[first + 1], Call::Key(VK_E, false));
    }

    #[test]
    fn replays_events_at_recorded_times() {
        let route = Route {
            segments: vec![seg(
                PointKind::Table(1),
                vec![
                    (200, InputEvent::MouseDelta { dx: 5, dy: -3 }),
                    (300, InputEvent::KeyDown(0x57)),
                    (800, InputEvent::KeyUp(0x57)),
                ],
                1000,
            )],
        };
        let p = plan(route);
        let mut m = Mock::new();
        run(&p, &mut m, &no_flag(), Some(1), &mut |_| {}).unwrap();
        let rel: Vec<u64> = m.calls.iter().filter(|(_, c)| matches!(c, Call::Rel(..))).map(|(t, _)| *t).collect();
        assert_eq!(rel, vec![200]);
        let w: Vec<(u64, Call)> = m.calls.iter().filter(|(_, c)| matches!(c, Call::Key(0x57, _))).cloned().collect();
        assert_eq!(w, vec![(300, Call::Key(0x57, true)), (800, Call::Key(0x57, false))]);
    }

    #[test]
    fn stop_flag_halts_quickly_during_a_long_wait() {
        let stop = Arc::new(AtomicBool::new(false));
        let p = plan(three_point_route());
        let mut m = Mock::new();
        m.stop_after_sleeps = Some((3, stop.clone()));
        let end = run(&p, &mut m, &stop, None, &mut |_| {}).unwrap();
        assert_eq!(end, End::Stopped);
        // Stop is seen on the next slice; nothing waits the full 5.5 s.
        assert!(m.clock <= 3 * SLICE_MS, "clock ran to {} ms", m.clock);
    }

    #[test]
    fn stop_already_set_sends_no_route_input() {
        let stop = AtomicBool::new(true);
        let p = plan(three_point_route());
        let mut m = Mock::new();
        assert_eq!(run(&p, &mut m, &stop, None, &mut |_| {}).unwrap(), End::Stopped);
        assert!(m.calls.is_empty());
    }

    #[test]
    fn held_keys_are_released_when_stopped() {
        let stop = Arc::new(AtomicBool::new(false));
        let route = Route {
            segments: vec![seg(PointKind::Table(1), vec![(0, InputEvent::KeyDown(0x57))], 10_000)],
        };
        let p = plan(route);
        let mut m = Mock::new();
        m.stop_after_sleeps = Some((2, stop.clone()));
        let end = run(&p, &mut m, &stop, None, &mut |_| {}).unwrap();
        assert_eq!(end, End::Stopped);
        let calls = m.only();
        assert!(calls.contains(&Call::Key(0x57, true)));
        assert_eq!(calls.last(), Some(&Call::Key(0x57, false)), "W must be released last");
    }

    #[test]
    fn key_held_across_cycle_boundary_is_released() {
        let route = Route {
            segments: vec![seg(PointKind::HomeReturn, vec![(0, InputEvent::KeyDown(0x57))], 0)],
        };
        let mut p = plan(route);
        p.opts.regrow_wait_ms = 0;
        let mut m = Mock::new();
        run(&p, &mut m, &no_flag(), Some(2), &mut |_| {}).unwrap();
        let downs = m.only().iter().filter(|c| **c == Call::Key(0x57, true)).count();
        let ups = m.only().iter().filter(|c| **c == Call::Key(0x57, false)).count();
        assert_eq!((downs, ups), (2, 2));
    }

    #[test]
    fn empty_route_is_an_error() {
        let p = plan(Route::default());
        let mut m = Mock::new();
        assert!(run(&p, &mut m, &no_flag(), Some(1), &mut |_| {}).is_err());
    }

    #[test]
    fn output_error_is_reported_and_keys_released() {
        struct Failing(Mock);
        impl Output for Failing {
            fn key(&mut self, code: u32, down: bool) -> Result<(), String> {
                self.0.key(code, down)
            }
            fn button(&mut self, b: u8, down: bool) -> Result<(), String> {
                self.0.button(b, down)
            }
            fn move_rel(&mut self, dx: i32, dy: i32) -> Result<(), String> {
                Err(format!("move {dx} {dy} refused"))
            }
            fn move_abs(&mut self, x: i32, y: i32) -> Result<(), String> {
                self.0.move_abs(x, y)
            }
            fn now_ms(&self) -> u64 {
                self.0.now_ms()
            }
            fn sleep(&mut self, ms: u64) {
                self.0.sleep(ms)
            }
            fn game_frame(&mut self) -> GameState {
                self.0.game_frame()
            }
            fn capture(&mut self, x: i32, y: i32, w: u32, h: u32) -> Option<RgbImage> {
                self.0.capture(x, y, w, h)
            }
        }
        let route = Route {
            segments: vec![seg(
                PointKind::Table(1),
                vec![(0, InputEvent::KeyDown(0x57)), (10, InputEvent::MouseDelta { dx: 1, dy: 1 })],
                100,
            )],
        };
        let p = plan(route);
        let mut f = Failing(Mock::new());
        let err = run(&p, &mut f, &no_flag(), Some(1), &mut |_| {}).unwrap_err();
        assert!(err.contains("refused"));
        assert_eq!(f.0.calls.last().map(|(_, c)| c.clone()), Some(Call::Key(0x57, false)));
    }

    #[test]
    fn deposit_clicks_each_plant_bag_at_the_game_origin_then_closes_the_safe() {
        let (pic, centres) = fixtures::fixture_with_bag_plants();
        let mut m = Mock::with_picture(&pic);
        m.consume = true;
        let mut last_deposited = 0;
        let end = run(&deposit_plan(1), &mut m, &no_flag(), Some(1), &mut |r| {
            if let Report::Deposited(n) = r {
                last_deposited = n;
            }
        })
        .unwrap();
        assert_eq!(end, End::Finished);

        // Cells are clicked last to first, each at the game origin plus its centre.
        let mut expected: Vec<(i32, i32)> = centres.iter().map(|&c| fixtures::shifted(c, (100, 50))).collect();
        expected.reverse();
        assert_eq!(moves(&m), expected.iter().map(|&(x, y)| Call::Abs(x, y)).collect::<Vec<_>>());

        let clicks = button_calls(&m);
        assert_eq!(clicks.len(), 16, "eight presses and eight releases");
        assert!(clicks.iter().all(|c| matches!(c, Call::Button(1, _))), "configured button only");
        assert_eq!(last_deposited, 8);

        // One scan that finds the bags, one re-scan that finds none.
        assert_eq!(m.captures, 2);
        let esc = m.taps_of(VK_ESCAPE);
        assert_eq!(esc.len(), 1, "the safe is closed once");
        let last_click = m.calls.iter().filter(|(_, c)| matches!(c, Call::Button(..))).map(|(t, _)| *t).max().unwrap();
        assert!(esc[0] >= last_click, "Esc comes after the last click");
        assert_eq!(m.clock, esc[0] + CLOSE_WAIT_MS, "waits 300 ms after closing");
    }

    #[test]
    fn deposit_with_no_plant_bags_clicks_nothing_and_closes() {
        let pic = fixtures::fixture();
        let mut m = Mock::with_picture(&pic);
        run(&deposit_plan(1), &mut m, &no_flag(), Some(1), &mut |_| {}).unwrap();
        assert!(moves(&m).is_empty(), "no false positives on ammo, grenades, plates, pills or syringes");
        assert!(button_calls(&m).is_empty());
        assert_eq!(m.taps_of(VK_ESCAPE).len(), 1);
        assert_eq!(m.captures, 1, "nothing found, so no re-scan");
    }

    #[test]
    fn unrecognised_title_clicks_nothing_and_still_closes() {
        // The crop is only the BAG title, so the title can't place the grid.
        let pic = fixtures::fixture();
        let mut m = Mock::with_picture(&pic);
        m.game = GameState::Found(GameFrame { x: ORIGIN.0 + 532, y: ORIGIN.1 + 38, w: 36, h: 26 });
        let mut notes = Vec::new();
        run(&deposit_plan(1), &mut m, &no_flag(), Some(1), &mut |r| {
            if let Report::Note(n) = r {
                notes.push(n);
            }
        })
        .unwrap();
        assert!(moves(&m).is_empty(), "no move on a title-only capture");
        assert!(button_calls(&m).is_empty(), "no click on a title-only capture");
        assert_eq!(m.taps_of(VK_ESCAPE).len(), 1);
        assert!(notes.iter().any(|n| n.contains("Couldn't see your bag")), "notes: {notes:?}");
    }

    #[test]
    fn game_window_missing_stops_the_run_with_the_message() {
        let mut m = Mock::new();
        m.game = GameState::Closed;
        m.image = Some(fixtures::canvas_with(&fixtures::fixture(), (0, 0)));
        let err = run(&deposit_plan(1), &mut m, &no_flag(), Some(1), &mut |_| {}).unwrap_err();
        assert_eq!(err, GAME_NOT_OPEN);
        assert!(moves(&m).is_empty());
        assert!(button_calls(&m).is_empty());
        assert_eq!(m.captures, 0, "nothing is captured without the game window");
    }

    #[test]
    fn non_windows_deposit_clicks_nothing_and_says_so() {
        let mut m = Mock::new();
        m.game = GameState::Unsupported;
        let mut notes = Vec::new();
        run(&deposit_plan(1), &mut m, &no_flag(), Some(1), &mut |r| {
            if let Report::Note(n) = r {
                notes.push(n);
            }
        })
        .unwrap();
        assert!(moves(&m).is_empty());
        assert!(button_calls(&m).is_empty());
        assert!(notes.iter().any(|n| n.contains("Windows")));
    }

    #[test]
    fn no_screen_capture_means_no_clicks_and_no_crash() {
        let mut m = Mock::new();
        m.image = None;
        let mut notes = Vec::new();
        run(&deposit_plan(1), &mut m, &no_flag(), Some(1), &mut |r| {
            if let Report::Note(n) = r {
                notes.push(n);
            }
        })
        .unwrap();
        assert!(moves(&m).is_empty());
        assert!(button_calls(&m).is_empty(), "nothing clicked without a capture");
        assert!(notes.iter().any(|n| n.contains("nothing was clicked")));
    }

    #[test]
    fn bag_scan_stops_after_three_passes_if_bags_never_leave() {
        let (pic, _) = fixtures::fixture_with_bag_plants();
        let mut m = Mock::with_picture(&pic);
        // consume is false: the bags stay where they are.
        run(&deposit_plan(1), &mut m, &no_flag(), Some(1), &mut |_| {}).unwrap();
        assert_eq!(m.captures, MAX_BAG_PASSES);
        assert_eq!(button_calls(&m).len(), 8 * 2 * MAX_BAG_PASSES as usize);
    }

    /// Every key taken down is let go, and the walks move the camera back and forth.
    fn assert_balanced(m: &Mock) {
        for code in [VK_W, VK_A, VK_S, VK_D] {
            let downs = m.only().iter().filter(|c| **c == Call::Key(code, true)).count();
            let ups = m.only().iter().filter(|c| **c == Call::Key(code, false)).count();
            assert_eq!(downs, ups, "key {code:#x}: every press is released");
        }
    }

    #[test]
    fn anti_afk_walks_every_five_minutes_of_an_eleven_minute_regrow() {
        let mut m = Mock::new();
        let mut notes = Vec::new();
        let p = regrow_plan(true, 11 * 60_000, 5 * 60_000);
        run(&p, &mut m, &no_flag(), Some(1), &mut |r| {
            if let Report::Note(n) = r {
                notes.push(n);
            }
        })
        .unwrap();
        assert_eq!(walk_notes(&notes), 2, "walks at 5 and 10 minutes: {notes:?}");
        assert_eq!(m.clock, 11 * 60_000, "the full regrow still runs");
        assert_balanced(&m);
    }

    #[test]
    fn anti_afk_walk_goes_out_and_comes_back_to_the_same_place() {
        let mut m = Mock::new();
        run(&regrow_plan(true, 6 * 60_000, 5 * 60_000), &mut m, &no_flag(), Some(1), &mut |_| {}).unwrap();
        let calls = m.only();
        let turns: i32 = calls.iter().filter_map(|c| if let Call::Rel(dx, _) = c { Some(*dx) } else { None }).sum();
        assert_eq!(turns, 0, "the camera turns cancel out");
        for (a, b) in [(VK_W, VK_S), (VK_A, VK_D)] {
            let holds = |k: u32| calls.iter().filter(|c| **c == Call::Key(k, true)).count();
            assert_eq!(holds(a), holds(b), "every step out has its step back");
        }
        assert_balanced(&m);
    }

    #[test]
    fn anti_afk_off_sends_no_walks() {
        let mut m = Mock::new();
        let mut notes = Vec::new();
        run(&regrow_plan(false, 11 * 60_000, 5 * 60_000), &mut m, &no_flag(), Some(1), &mut |r| {
            if let Report::Note(n) = r {
                notes.push(n);
            }
        })
        .unwrap();
        assert_eq!(walk_notes(&notes), 0);
        assert!(m.only().iter().all(|c| !matches!(c, Call::Key(..) | Call::Rel(..))));
        assert_eq!(m.clock, 11 * 60_000);
    }

    #[test]
    fn stop_during_a_walk_releases_every_key() {
        let stop = Arc::new(AtomicBool::new(false));
        let mut m = Mock::new();
        // 5 minutes of 50 ms slices come before the first walk. The stop lands a few slices into it.
        m.stop_after_sleeps = Some((6_005, stop.clone()));
        let end = run(&regrow_plan(true, 11 * 60_000, 5 * 60_000), &mut m, &stop, None, &mut |_| {}).unwrap();
        assert_eq!(end, End::Stopped);
        assert!(m.clock < 6 * 60_000, "stopped during the first walk, at {} ms", m.clock);
        assert_balanced(&m);
        let pressed_at_end = m.calls.iter().fold(BTreeSet::new(), |mut held, (_, c)| {
            if let Call::Key(k, down) = c {
                if *down {
                    held.insert(*k);
                } else {
                    held.remove(k);
                }
            }
            held
        });
        assert!(pressed_at_end.is_empty(), "no key left down: {pressed_at_end:?}");
    }

    /// A game the correction loop can look at. The camera has a distance
    /// (`zoom`), a sideways offset (`dx`) and a heading (`heading`), all in frame
    /// pixels. W and S change the distance, A and D the sideways offset, and the
    /// mouse turns the heading. The frame is the base picture under that camera.
    struct Scene {
        base: RgbImage,
        zoom: f32,
        dx: f32,
        heading: f32,
        calls: Vec<Call>,
        clock: u64,
    }

    /// Each W or S tap changes the distance by this factor.
    const STEP_ZOOM: f32 = 1.02;
    /// Each A or D tap moves the scene by this many frame pixels.
    const STEP_STRAFE: f32 = 12.0;

    impl Scene {
        fn new(zoom: f32, dx: f32, heading: f32) -> Scene {
            let hud = image::load_from_memory(HUD_1080).unwrap().to_rgb8();
            let base = imageops::resize(&hud, 960, 540, FilterType::Triangle);
            Scene { base, zoom, dx, heading, calls: Vec::new(), clock: 0 }
        }

        /// Turning the camera moves the scene and the compass. Strafing moves
        /// only the scene, and the compass band (the top rows, as in the app's
        /// strip) stays put.
        fn render(&self) -> RgbImage {
            let (w, h) = self.base.dimensions();
            let (cx, cy) = ((w - 1) as f32 / 2.0, (h - 1) as f32 / 2.0);
            RgbImage::from_fn(w, h, |x, y| {
                let in_compass = (y as f32) >= 0.035 * h as f32 && (y as f32) < 0.075 * h as f32;
                let sideways = if in_compass { self.heading } else { self.dx + self.heading };
                let u = cx + (x as f32 - cx) / self.zoom - sideways;
                let v = cy + (y as f32 - cy) / self.zoom;
                let sx = u.round().clamp(0.0, (w - 1) as f32) as u32;
                let sy = v.round().clamp(0.0, (h - 1) as f32) as u32;
                *self.base.get_pixel(sx, sy)
            })
        }

        /// The snapshot the scene has when the camera is at the starting pose.
        fn saved(zoom: f32, dx: f32, heading: f32) -> Snapshot {
            nav::snapshot_of(&Scene::new(zoom, dx, heading).render())
        }
    }

    impl Output for Scene {
        fn key(&mut self, code: u32, down: bool) -> Result<(), String> {
            self.calls.push(Call::Key(code, down));
            if !down {
                match code {
                    VK_W => self.zoom *= STEP_ZOOM,
                    VK_S => self.zoom /= STEP_ZOOM,
                    VK_D => self.dx -= STEP_STRAFE,
                    VK_A => self.dx += STEP_STRAFE,
                    _ => {}
                }
            }
            Ok(())
        }
        fn button(&mut self, b: u8, down: bool) -> Result<(), String> {
            self.calls.push(Call::Button(b, down));
            Ok(())
        }
        fn move_rel(&mut self, dx: i32, dy: i32) -> Result<(), String> {
            self.calls.push(Call::Rel(dx, dy));
            self.heading += dx as f32 * 0.5;
            Ok(())
        }
        fn move_abs(&mut self, x: i32, y: i32) -> Result<(), String> {
            self.calls.push(Call::Abs(x, y));
            Ok(())
        }
        fn now_ms(&self) -> u64 {
            self.clock
        }
        fn sleep(&mut self, ms: u64) {
            self.clock += ms;
        }
        fn game_frame(&mut self) -> GameState {
            GameState::Found(GameFrame { x: 0, y: 0, w: self.base.width(), h: self.base.height() })
        }
        fn capture(&mut self, _x: i32, _y: i32, _w: u32, _h: u32) -> Option<RgbImage> {
            Some(self.render())
        }
    }

    /// A route with one segment: arrive at `to` with `saved` as the view, then stop.
    fn corrected_plan(saved: Snapshot, to: PointKind) -> Plan {
        let mut s = seg(to, vec![], 0);
        s.snapshot = Some(saved);
        let mut p = plan(Route { segments: vec![s] });
        p.opts.table_wait_ms = 0;
        p
    }

    /// Movement keys released, in order (the harvest key is not a correction).
    fn key_taps(m: &Scene) -> Vec<u32> {
        m.calls
            .iter()
            .filter_map(|c| match c {
                Call::Key(k, false) if [VK_W, VK_A, VK_S, VK_D].contains(k) => Some(*k),
                _ => None,
            })
            .collect()
    }

    #[test]
    fn correction_steps_back_when_the_scene_looks_too_big() {
        let saved = Scene::saved(1.0, 0.0, 0.0);
        let mut scene = Scene::new(1.08, 0.0, 0.0);
        let p = corrected_plan(saved, PointKind::Table(1));
        run(&p, &mut scene, &no_flag(), Some(1), &mut |_| {}).unwrap();
        let taps = key_taps(&scene);
        assert!(!taps.is_empty(), "a correction was made");
        assert!(taps.iter().all(|&k| k == VK_S), "only S, stepping back: {taps:?}");
        assert!((scene.zoom - 1.0).abs() <= SCALE_TOL, "distance is back within tolerance: {}", scene.zoom);
    }

    #[test]
    fn correction_steps_forward_when_the_scene_looks_too_small() {
        let saved = Scene::saved(1.0, 0.0, 0.0);
        let mut scene = Scene::new(0.92, 0.0, 0.0);
        let p = corrected_plan(saved, PointKind::Table(1));
        run(&p, &mut scene, &no_flag(), Some(1), &mut |_| {}).unwrap();
        let taps = key_taps(&scene);
        assert!(!taps.is_empty());
        assert!(taps.iter().all(|&k| k == VK_W), "only W, stepping forward: {taps:?}");
        assert!((scene.zoom - 1.0).abs() <= SCALE_TOL, "{}", scene.zoom);
    }

    #[test]
    fn correction_strafes_back_towards_the_saved_position() {
        let saved = Scene::saved(1.0, 0.0, 0.0);
        let mut scene = Scene::new(1.0, 90.0, 0.0);
        let p = corrected_plan(saved, PointKind::Deposit);
        run(&p, &mut scene, &no_flag(), Some(1), &mut |_| {}).unwrap();
        let taps = key_taps(&scene);
        assert!(taps.len() >= 3, "several strafe taps: {taps:?}");
        assert!(taps.iter().all(|&k| k == VK_D), "content right of saved means D, so the view goes left: {taps:?}");
        assert!(scene.dx.abs() <= STRAFE_TOL * nav::VIEW_W as f32 * 3.0, "shift back within tolerance: {}", scene.dx);
    }

    #[test]
    fn correction_strafes_left_when_the_scene_is_left_of_saved() {
        let saved = Scene::saved(1.0, 0.0, 0.0);
        let mut scene = Scene::new(1.0, -90.0, 0.0);
        let p = corrected_plan(saved, PointKind::Table(2));
        run(&p, &mut scene, &no_flag(), Some(1), &mut |_| {}).unwrap();
        let taps = key_taps(&scene);
        assert!(!taps.is_empty());
        assert!(taps.iter().all(|&k| k == VK_A), "{taps:?}");
    }

    #[test]
    fn correction_turns_the_mouse_to_the_saved_heading_after_measuring_it() {
        let saved = Scene::saved(1.0, 0.0, 0.0);
        let mut scene = Scene::new(1.0, 0.0, 60.0);
        let p = corrected_plan(saved, PointKind::Table(1));
        run(&p, &mut scene, &no_flag(), Some(1), &mut |_| {}).unwrap();
        let rel: Vec<i32> = scene.calls.iter().filter_map(|c| if let Call::Rel(dx, _) = c { Some(*dx) } else { None }).collect();
        assert_eq!(rel[0], CALIBRATE_PX, "test turn right");
        assert_eq!(rel[1], -CALIBRATE_PX, "and back");
        assert!((rel[2] + 120).abs() <= 3, "a 60 px heading error turns back by about 120 mouse px: {rel:?}");
        assert!(key_taps(&scene).is_empty(), "heading alone needs no steps");
        assert!(scene.heading.abs() <= HEADING_TOL_PX, "heading now {}", scene.heading);
    }

    #[test]
    fn correction_that_never_converges_stops_with_lost() {
        // A view of a different scene: the match stays poor, so the run stops.
        let other = image::load_from_memory(UNRELATED).unwrap().to_rgb8();
        let other = imageops::resize(&other, 960, 540, FilterType::Triangle);
        let mut saved = nav::snapshot_of(&other);
        saved.frame_w = 960;
        saved.frame_h = 540;
        let mut scene = Scene::new(1.0, 0.0, 0.0);
        let p = corrected_plan(saved, PointKind::Table(2));
        let err = run(&p, &mut scene, &no_flag(), Some(1), &mut |_| {}).unwrap_err();
        assert!(err.starts_with("Lost at T2: the view doesn't match what was saved."), "{err}");
    }

    #[test]
    fn a_window_of_another_size_stops_the_run_with_a_clear_message() {
        let mut saved = Scene::saved(1.0, 0.0, 0.0);
        saved.frame_w = 1920;
        saved.frame_h = 1080;
        let mut scene = Scene::new(1.0, 0.0, 0.0);
        let err = run(&corrected_plan(saved, PointKind::Deposit), &mut scene, &no_flag(), Some(1), &mut |_| {}).unwrap_err();
        assert!(err.contains("recorded at 1920x1080"), "{err}");
        assert!(key_taps(&scene).is_empty());
    }

    #[test]
    fn a_view_that_already_matches_sends_no_keys() {
        let saved = Scene::saved(1.0, 0.0, 0.0);
        let mut scene = Scene::new(1.0, 0.0, 0.0);
        run(&corrected_plan(saved, PointKind::Table(1)), &mut scene, &no_flag(), Some(1), &mut |_| {}).unwrap();
        assert!(key_taps(&scene).is_empty());
        assert!(scene.calls.iter().all(|c| !matches!(c, Call::Rel(..))));
    }

    #[test]
    fn correction_is_off_when_the_setting_is_off() {
        let saved = Scene::saved(1.0, 0.0, 0.0);
        let mut scene = Scene::new(1.08, 0.0, 0.0);
        let mut p = corrected_plan(saved, PointKind::Table(1));
        p.opts.visual_correction = false;
        run(&p, &mut scene, &no_flag(), Some(1), &mut |_| {}).unwrap();
        assert!(key_taps(&scene).is_empty());
        assert!(scene.calls.iter().all(|c| !matches!(c, Call::Rel(..))), "no mouse moves");
    }

    #[test]
    fn correction_is_skipped_where_the_game_cannot_be_seen() {
        let mut m = Mock::new();
        m.game = GameState::Unsupported;
        let saved = Scene::saved(1.0, 0.0, 0.0);
        let mut notes = Vec::new();
        run(&corrected_plan(saved, PointKind::Table(1)), &mut m, &no_flag(), Some(1), &mut |r| {
            if let Report::Note(n) = r {
                notes.push(n);
            }
        })
        .unwrap();
        let moves = m
            .only()
            .into_iter()
            .filter(|c| match c {
                Call::Rel(..) => true,
                Call::Key(k, _) => [VK_W, VK_A, VK_S, VK_D].contains(k),
                _ => false,
            })
            .count();
        assert_eq!(moves, 0, "no steps or turns without a view");
        assert_eq!(notes.iter().filter(|n| n.as_str() == VIEW_UNSUPPORTED_NOTE).count(), 1);
    }

    #[test]
    fn the_run_returns_to_home_before_each_cycle() {
        // A route whose final leg carries the Home view. Its own check runs
        // after the walk, and the cycle start runs the same check again.
        let home = Scene::saved(1.0, 0.0, 0.0);
        let mut back = seg(PointKind::HomeReturn, vec![], 0);
        back.snapshot = Some(home);
        let mut p = plan(Route { segments: vec![back] });
        p.opts.regrow_wait_ms = 0;
        let mut scene = Scene::new(1.08, 0.0, 0.0);
        let mut aims = Vec::new();
        run(&p, &mut scene, &no_flag(), Some(2), &mut |r| {
            if let Report::Aim(Some(a)) = r {
                aims.push(a.label);
            }
        })
        .unwrap();
        assert!(!key_taps(&scene).is_empty());
        assert!(aims.iter().all(|l| l == "Home"), "every check is against Home: {aims:?}");
    }
}
