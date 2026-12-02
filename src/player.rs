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
use crate::route::{InputEvent, PointKind, Route, Segment};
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
/// How long each half (A, then D) of an anti-AFK nudge is held.
pub const NUDGE_MS: u64 = 120;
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
    /// Anti-AFK nudge during the regrow wait.
    pub anti_afk: bool,
    pub anti_afk_every_ms: u64,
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

    /// Waits out the regrow. With anti-AFK on, a nudge runs every
    /// `anti_afk_every_ms` from the start of the wait (the schedule does not
    /// drift with the nudge length).
    fn wait_regrow(&mut self) -> Result<(), Halt> {
        let every = self.opts.anti_afk_every_ms;
        if !self.opts.anti_afk || every == 0 {
            return self.wait_for(self.opts.regrow_wait_ms);
        }
        let start = self.out.now_ms();
        let end = start + self.opts.regrow_wait_ms;
        let mut next = start + every;
        while next < end {
            self.wait_until(next)?;
            self.nudge()?;
            next += every;
        }
        self.wait_until(end)
    }

    /// A and then D, each held for NUDGE_MS. The character ends where it started.
    fn nudge(&mut self) -> Result<(), Halt> {
        self.press(keys::VK_A)?;
        self.wait_for(NUDGE_MS)?;
        self.release(keys::VK_A)?;
        self.press(keys::VK_D)?;
        self.wait_for(NUDGE_MS)?;
        self.release(keys::VK_D)?;
        log::info!("Anti-AFK nudge (A then D)");
        Ok(())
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
                self.wait_regrow()?;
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
    let mut runner = Runner { out, stop, opts: &plan.opts, report, held: BTreeSet::new(), deposited: 0 };
    let mut cycle = 0u32;
    let outcome: Result<End, Halt> = loop {
        if max_cycles.is_some_and(|m| cycle >= m) {
            break Ok(End::Finished);
        }
        cycle += 1;
        (runner.report)(Report::Cycle(cycle));
        let mut failed = None;
        for seg in &plan.route.segments {
            if let Err(h) = runner.run_segment(seg) {
                failed = Some(h);
                break;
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
    use crate::keys::{VK_A, VK_D, VK_E, VK_ESCAPE};
    use crate::route::TimedEvent;
    use crate::vision::fixtures;
    use std::sync::Arc;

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
            anti_afk_every_ms: 90_000,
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

    /// A regrow of 300 s with no route input, anti-AFK on or off.
    fn regrow_plan(anti_afk: bool) -> Plan {
        let route = Route { segments: vec![seg(PointKind::HomeReturn, vec![], 0)] };
        let mut p = plan(route);
        p.opts.regrow_wait_ms = 300_000;
        p.opts.anti_afk = anti_afk;
        p.opts.anti_afk_every_ms = 90_000;
        p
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

    #[test]
    fn anti_afk_nudges_three_times_in_a_five_minute_regrow() {
        let mut m = Mock::new();
        run(&regrow_plan(true), &mut m, &no_flag(), Some(1), &mut |_| {}).unwrap();
        assert_eq!(m.taps_of(VK_A), vec![90_000, 180_000, 270_000]);
        assert_eq!(m.taps_of(VK_D), vec![90_120, 180_120, 270_120]);
        assert_eq!(m.clock, 300_000, "the full regrow still runs");
        let presses = m.only().iter().filter(|c| matches!(c, Call::Key(_, true))).count();
        let releases = m.only().iter().filter(|c| matches!(c, Call::Key(_, false))).count();
        assert_eq!(presses, releases, "every key taken down is let go");
    }

    #[test]
    fn anti_afk_off_sends_no_nudges() {
        let mut m = Mock::new();
        run(&regrow_plan(false), &mut m, &no_flag(), Some(1), &mut |_| {}).unwrap();
        assert!(m.taps_of(VK_A).is_empty());
        assert!(m.taps_of(VK_D).is_empty());
        assert_eq!(m.clock, 300_000);
    }

    #[test]
    fn stop_during_a_nudge_releases_the_key_straight_away() {
        let stop = Arc::new(AtomicBool::new(false));
        let mut m = Mock::new();
        // The 1801st sleep is the first slice of the A hold after the 90 s mark.
        m.stop_after_sleeps = Some((1801, stop.clone()));
        let end = run(&regrow_plan(true), &mut m, &stop, None, &mut |_| {}).unwrap();
        assert_eq!(end, End::Stopped);
        assert!(m.clock <= 90_000 + SLICE_MS, "stopped at {} ms", m.clock);
        assert_eq!(m.only().last(), Some(&Call::Key(VK_A, false)), "A is released last");
        assert!(m.taps_of(VK_D).is_empty(), "no D after the stop");
    }
}
