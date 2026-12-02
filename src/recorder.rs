//! Recording state machine. It takes raw input events and a timestamp and
//! returns what happened, so it can be tested without rdev or a display.
//!
//! Flow: Record key -> F (Home) -> F per table (max 6) -> Enter (tables done)
//! -> F (Deposit) -> F (HomeReturn, finished). F presses are marks and are
//! never stored as events. Esc cancels at any point while recording.
use std::collections::HashSet;
use std::sync::OnceLock;
use std::time::Instant;

use crate::keys::{VK_ESCAPE, VK_RETURN};
use crate::route::{InputEvent, PointKind, Route, Segment, Snapshot, TimedEvent};

pub const MAX_TABLES: u8 = 6;
/// Larger relative mouse jumps are treated as the game re-centring the
/// cursor (it warps the pointer while the mouse is locked), not as a move.
pub const MAX_MOUSE_DELTA: i32 = 300;

/// Milliseconds since the first call in this process. Monotonic.
pub fn clock_ms() -> u64 {
    static START: OnceLock<Instant> = OnceLock::new();
    let start = *START.get_or_init(Instant::now);
    start.elapsed().as_millis() as u64
}

/// Raw input as the listener reports it. Mouse positions are absolute and
/// the recorder turns them into deltas.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RawEvent {
    KeyDown(u32),
    KeyUp(u32),
    ButtonDown(u8),
    ButtonUp(u8),
    MouseMove { x: i32, y: i32 },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stage {
    Idle,
    /// Record key pressed; waiting for the Home mark. Nothing is stored yet.
    AwaitHome,
    /// Collecting events; `u8` tables have been marked so far.
    Tables(u8),
    /// Enter pressed after at least one table; next mark is Deposit.
    AwaitDeposit,
    /// Deposit marked; next mark is HomeReturn and finishes the route.
    AwaitHomeReturn,
    Done,
}

#[derive(Clone, Debug, PartialEq)]
pub enum Output {
    Nothing,
    Started,
    /// A mark closed a segment that arrives at this point.
    Marked(PointKind),
    /// Enter pressed; the value is the number of tables marked.
    TablesDone(u8),
    /// Input refused; the message says what to do.
    Refused(String),
    Cancelled,
    Finished,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
enum Held {
    Key(u32),
    Button(u8),
}

pub struct Recorder {
    record_key: u32,
    mark_key: u32,
    stage: Stage,
    seg_start: u64,
    seg_events: Vec<TimedEvent>,
    segments: Vec<Segment>,
    route: Option<Route>,
    /// The view at the Home mark. Copied onto the final leg, which arrives Home.
    home_snap: Option<Snapshot>,
    /// Physically held inputs, used to ignore key auto-repeat.
    physical: HashSet<Held>,
    /// Inputs whose press was stored, so their release is stored too.
    stored: HashSet<Held>,
    last_pos: Option<(i32, i32)>,
}

impl Recorder {
    pub fn new(record_key: u32, mark_key: u32) -> Self {
        Self {
            record_key,
            mark_key,
            stage: Stage::Idle,
            seg_start: 0,
            seg_events: Vec::new(),
            segments: Vec::new(),
            route: None,
            home_snap: None,
            physical: HashSet::new(),
            stored: HashSet::new(),
            last_pos: None,
        }
    }

    /// Stores the view captured at a mark. Call it right after `feed` returns
    /// `Output::Marked(to)`, before the next event. The Home view is kept
    /// for the final leg. The HomeReturn mark itself takes no view.
    pub fn attach_snapshot(&mut self, to: PointKind, snap: Snapshot) {
        match to {
            PointKind::Home => self.home_snap = Some(snap),
            PointKind::HomeReturn => {}
            _ => {
                if let Some(seg) = self.segments.last_mut().filter(|s| s.to == to) {
                    seg.snapshot = Some(snap);
                }
            }
        }
    }

    pub fn set_keys(&mut self, record_key: u32, mark_key: u32) {
        self.record_key = record_key;
        self.mark_key = mark_key;
    }

    pub fn stage(&self) -> Stage {
        self.stage
    }

    /// Tables marked so far (0 outside the table stages).
    pub fn tables_marked(&self) -> u8 {
        match self.stage {
            Stage::Tables(n) => n,
            Stage::AwaitDeposit | Stage::AwaitHomeReturn | Stage::Done => {
                self.segments.iter().filter(|s| matches!(s.to, PointKind::Table(_))).count() as u8
            }
            _ => 0,
        }
    }

    /// The finished route, once the HomeReturn mark has been pressed.
    pub fn finished(&self) -> Option<&Route> {
        self.route.as_ref()
    }

    /// True while a route is being recorded (not idle, not finished).
    pub fn is_recording(&self) -> bool {
        !matches!(self.stage, Stage::Idle | Stage::Done)
    }

    /// Drops any recording or finished route.
    pub fn discard(&mut self) {
        self.reset();
        self.stage = Stage::Idle;
    }

    /// The "Tables done" button: same as pressing Enter.
    pub fn tables_done(&mut self) -> Output {
        match self.stage {
            Stage::Tables(n) if n >= 1 => {
                self.stage = Stage::AwaitDeposit;
                Output::TablesDone(n)
            }
            _ => Output::Nothing,
        }
    }

    fn reset(&mut self) {
        self.seg_events.clear();
        self.segments.clear();
        self.route = None;
        self.home_snap = None;
        self.stored.clear();
    }

    fn storing(&self) -> bool {
        matches!(self.stage, Stage::Tables(_) | Stage::AwaitDeposit | Stage::AwaitHomeReturn)
    }

    fn push(&mut self, ev: InputEvent, now: u64) {
        if self.storing() {
            let t_ms = now.saturating_sub(self.seg_start);
            self.seg_events.push(TimedEvent { t_ms, ev });
        }
    }

    fn close_segment(&mut self, to: PointKind, now: u64) {
        let events = std::mem::take(&mut self.seg_events);
        let end_ms = now.saturating_sub(self.seg_start);
        self.segments.push(Segment { to, events, end_ms, snapshot: None });
        self.seg_start = now;
    }

    pub fn feed(&mut self, ev: RawEvent, now: u64) -> Output {
        match ev {
            RawEvent::KeyDown(code) => self.key_down(code, now),
            RawEvent::KeyUp(code) => self.release(Held::Key(code), now),
            RawEvent::ButtonDown(b) => self.button_down(b, now),
            RawEvent::ButtonUp(b) => self.release(Held::Button(b), now),
            RawEvent::MouseMove { x, y } => self.mouse_move(x, y, now),
        }
    }

    fn key_down(&mut self, code: u32, now: u64) -> Output {
        if !self.physical.insert(Held::Key(code)) {
            return Output::Nothing; // auto-repeat
        }
        if matches!(self.stage, Stage::Idle | Stage::Done) {
            if code == self.record_key {
                self.start(now);
                return Output::Started;
            }
            return Output::Nothing;
        }
        if code == VK_ESCAPE {
            return self.cancel();
        }
        if code == self.mark_key {
            return self.mark(now);
        }
        if code == VK_RETURN {
            if let Output::TablesDone(n) = self.tables_done() {
                return Output::TablesDone(n);
            }
        }
        if self.storing() {
            self.stored.insert(Held::Key(code));
            self.push(InputEvent::KeyDown(code), now);
        }
        Output::Nothing
    }

    fn button_down(&mut self, b: u8, now: u64) -> Output {
        if !self.physical.insert(Held::Button(b)) {
            return Output::Nothing;
        }
        if self.storing() {
            self.stored.insert(Held::Button(b));
            self.push(InputEvent::ButtonDown(b), now);
        }
        Output::Nothing
    }

    /// Release of a key or button. Only stored if its press was stored, so
    /// a key pressed before the route started does not leave a stray up.
    fn release(&mut self, held: Held, now: u64) -> Output {
        self.physical.remove(&held);
        if self.stored.remove(&held) {
            let ev = match held {
                Held::Key(c) => InputEvent::KeyUp(c),
                Held::Button(b) => InputEvent::ButtonUp(b),
            };
            self.push(ev, now);
        }
        Output::Nothing
    }

    fn mouse_move(&mut self, x: i32, y: i32, now: u64) -> Output {
        let prev = self.last_pos.replace((x, y));
        let Some((px, py)) = prev else {
            return Output::Nothing;
        };
        let (dx, dy) = (x - px, y - py);
        if (dx, dy) == (0, 0) || dx.abs() > MAX_MOUSE_DELTA || dy.abs() > MAX_MOUSE_DELTA {
            return Output::Nothing;
        }
        self.push(InputEvent::MouseDelta { dx, dy }, now);
        Output::Nothing
    }

    fn start(&mut self, _now: u64) {
        self.reset();
        self.stage = Stage::AwaitHome;
    }

    fn cancel(&mut self) -> Output {
        self.reset();
        self.stage = Stage::Idle;
        Output::Cancelled
    }

    fn mark(&mut self, now: u64) -> Output {
        match self.stage {
            Stage::AwaitHome => {
                self.seg_events.clear();
                self.seg_start = now;
                self.stage = Stage::Tables(0);
                Output::Marked(PointKind::Home)
            }
            Stage::Tables(n) if n >= MAX_TABLES => Output::Refused(format!(
                "Only {MAX_TABLES} tables fit in one route. Press Enter to finish the tables, then mark Deposit with the Mark key."
            )),
            Stage::Tables(n) => {
                let to = PointKind::Table(n + 1);
                self.close_segment(to, now);
                self.stage = Stage::Tables(n + 1);
                Output::Marked(to)
            }
            Stage::AwaitDeposit => {
                self.close_segment(PointKind::Deposit, now);
                self.stage = Stage::AwaitHomeReturn;
                Output::Marked(PointKind::Deposit)
            }
            Stage::AwaitHomeReturn => {
                self.close_segment(PointKind::HomeReturn, now);
                if let (Some(last), Some(home)) = (self.segments.last_mut(), self.home_snap.clone()) {
                    last.snapshot = Some(home);
                }
                self.stored.clear();
                self.route = Some(Route { segments: std::mem::take(&mut self.segments) });
                self.stage = Stage::Done;
                Output::Finished
            }
            Stage::Idle | Stage::Done => Output::Nothing,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::keys::{VK_F, VK_OEM_MINUS};

    const REC: u32 = VK_OEM_MINUS;
    const W: u32 = 0x57;

    fn recorder() -> Recorder {
        Recorder::new(REC, VK_F)
    }

    /// Key down then key up; returns what the key down produced.
    fn press(r: &mut Recorder, code: u32, t: u64) -> Output {
        let out = r.feed(RawEvent::KeyDown(code), t);
        r.feed(RawEvent::KeyUp(code), t + 1);
        out
    }

    /// Full route: Home at t=1000, Table1 at 2000, Enter, Deposit at 3000,
    /// HomeReturn at 4000.
    fn full_route(r: &mut Recorder) -> Route {
        assert_eq!(press(r, REC, 0), Output::Started); // Record key is not stored
        assert_eq!(press(r, VK_F, 1000), Output::Marked(PointKind::Home));
        r.feed(RawEvent::KeyDown(W), 1100);
        r.feed(RawEvent::KeyUp(W), 1500);
        assert_eq!(press(r, VK_F, 2000), Output::Marked(PointKind::Table(1)));
        assert_eq!(press(r, VK_RETURN, 2100), Output::TablesDone(1));
        assert_eq!(press(r, VK_F, 3000), Output::Marked(PointKind::Deposit));
        assert_eq!(press(r, VK_F, 4000), Output::Finished);
        r.finished().cloned().expect("route finished")
    }

    #[test]
    fn full_flow_home_table_deposit_home_return() {
        let mut r = recorder();
        let route = full_route(&mut r);
        let tos: Vec<PointKind> = route.segments.iter().map(|s| s.to).collect();
        assert_eq!(tos, vec![PointKind::Table(1), PointKind::Deposit, PointKind::HomeReturn]);
        assert_eq!(r.stage(), Stage::Done);
    }

    #[test]
    fn mark_keys_are_never_stored() {
        let mut r = recorder();
        let route = full_route(&mut r);
        for seg in &route.segments {
            for ev in &seg.events {
                assert_ne!(ev.ev, InputEvent::KeyDown(VK_F));
                assert_ne!(ev.ev, InputEvent::KeyUp(VK_F));
            }
        }
    }

    #[test]
    fn events_before_home_are_discarded() {
        let mut r = recorder();
        press(&mut r, REC, 0);
        r.feed(RawEvent::KeyDown(W), 100); // before Home: not stored
        r.feed(RawEvent::KeyUp(W), 200);
        press(&mut r, VK_F, 300);
        press(&mut r, VK_F, 400);
        press(&mut r, VK_RETURN, 450);
        press(&mut r, VK_F, 500);
        press(&mut r, VK_F, 600);
        let route = r.finished().cloned().unwrap();
        assert!(route.segments[0].events.is_empty());
    }

    #[test]
    fn timings_are_relative_to_segment_start() {
        let mut r = recorder();
        let route = full_route(&mut r);
        // Table1 segment starts at the Home mark (t=1000).
        let table = &route.segments[0];
        assert_eq!(table.events[0], TimedEvent { t_ms: 100, ev: InputEvent::KeyDown(W) });
        assert_eq!(table.events[1], TimedEvent { t_ms: 500, ev: InputEvent::KeyUp(W) });
        assert_eq!(table.end_ms, 1000); // Home (1000) to Table1 (2000)
        // Deposit segment starts at the Table1 mark (t=2000).
        assert_eq!(route.segments[1].end_ms, 1000);
        assert_eq!(route.segments[2].end_ms, 1000);
    }

    #[test]
    fn esc_cancels_and_record_key_starts_again() {
        let mut r = recorder();
        press(&mut r, REC, 0);
        press(&mut r, VK_F, 100);
        r.feed(RawEvent::KeyDown(W), 150);
        assert_eq!(press(&mut r, VK_ESCAPE, 200), Output::Cancelled);
        assert_eq!(r.stage(), Stage::Idle);
        assert!(r.finished().is_none());
        // Mark keys do nothing while idle.
        assert_eq!(press(&mut r, VK_F, 300), Output::Nothing);
        assert_eq!(press(&mut r, REC, 400), Output::Started);
        assert_eq!(r.stage(), Stage::AwaitHome);
    }

    #[test]
    fn refuses_seventh_table() {
        let mut r = recorder();
        press(&mut r, REC, 0);
        press(&mut r, VK_F, 10); // Home
        for i in 1..=6u8 {
            assert_eq!(press(&mut r, VK_F, 10 * i as u64 + 10), Output::Marked(PointKind::Table(i)));
        }
        assert_eq!(r.tables_marked(), 6);
        match press(&mut r, VK_F, 500) {
            Output::Refused(msg) => assert!(msg.contains("Only 6 tables")),
            other => panic!("expected refusal, got {other:?}"),
        }
        assert_eq!(r.stage(), Stage::Tables(6));
        assert_eq!(press(&mut r, VK_RETURN, 510), Output::TablesDone(6));
        assert_eq!(press(&mut r, VK_F, 520), Output::Marked(PointKind::Deposit));
    }

    #[test]
    fn enter_without_tables_is_an_ordinary_key() {
        let mut r = recorder();
        press(&mut r, REC, 0);
        press(&mut r, VK_F, 100);
        assert_eq!(press(&mut r, VK_RETURN, 150), Output::Nothing);
        assert_eq!(r.stage(), Stage::Tables(0));
        press(&mut r, VK_F, 200); // still Table 1
        assert_eq!(r.tables_marked(), 1);
    }

    #[test]
    fn auto_repeat_is_stored_once() {
        let mut r = recorder();
        press(&mut r, REC, 0);
        press(&mut r, VK_F, 100);
        r.feed(RawEvent::KeyDown(W), 110);
        r.feed(RawEvent::KeyDown(W), 120);
        r.feed(RawEvent::KeyDown(W), 130);
        r.feed(RawEvent::KeyUp(W), 140);
        press(&mut r, VK_F, 200);
        press(&mut r, VK_RETURN, 210);
        press(&mut r, VK_F, 220);
        press(&mut r, VK_F, 230);
        let route = r.finished().cloned().unwrap();
        let downs = route.segments[0].events.iter().filter(|e| matches!(e.ev, InputEvent::KeyDown(_))).count();
        assert_eq!(downs, 1);
    }

    #[test]
    fn key_held_across_a_mark_keeps_its_release() {
        let mut r = recorder();
        press(&mut r, REC, 0);
        press(&mut r, VK_F, 100);
        r.feed(RawEvent::KeyDown(W), 150);
        press(&mut r, VK_F, 200); // mark Table1 while W is held
        r.feed(RawEvent::KeyUp(W), 260);
        press(&mut r, VK_RETURN, 270);
        press(&mut r, VK_F, 300);
        press(&mut r, VK_F, 400);
        let route = r.finished().cloned().unwrap();
        assert_eq!(route.segments[0].events, vec![TimedEvent { t_ms: 50, ev: InputEvent::KeyDown(W) }]);
        assert_eq!(route.segments[1].events, vec![TimedEvent { t_ms: 60, ev: InputEvent::KeyUp(W) }]);
    }

    #[test]
    fn mouse_moves_become_relative_deltas() {
        let mut r = recorder();
        press(&mut r, REC, 0);
        press(&mut r, VK_F, 100);
        r.feed(RawEvent::MouseMove { x: 500, y: 400 }, 110); // sets position, no delta
        r.feed(RawEvent::MouseMove { x: 510, y: 395 }, 120);
        r.feed(RawEvent::MouseMove { x: 515, y: 395 }, 130);
        // Game re-centres the pointer: big jump is ignored.
        r.feed(RawEvent::MouseMove { x: 960, y: 540 }, 140);
        r.feed(RawEvent::MouseMove { x: 965, y: 540 }, 150);
        press(&mut r, VK_F, 200);
        press(&mut r, VK_RETURN, 210);
        press(&mut r, VK_F, 220);
        press(&mut r, VK_F, 230);
        let events = &r.finished().unwrap().segments[0].events;
        let deltas: Vec<InputEvent> = events.iter().map(|e| e.ev).collect();
        assert_eq!(
            deltas,
            vec![
                InputEvent::MouseDelta { dx: 10, dy: -5 },
                InputEvent::MouseDelta { dx: 5, dy: 0 },
                InputEvent::MouseDelta { dx: 5, dy: 0 },
            ]
        );
    }

    #[test]
    fn buttons_are_recorded_and_released() {
        let mut r = recorder();
        press(&mut r, REC, 0);
        press(&mut r, VK_F, 100);
        r.feed(RawEvent::ButtonDown(0), 120);
        r.feed(RawEvent::ButtonUp(0), 130);
        press(&mut r, VK_F, 200);
        press(&mut r, VK_RETURN, 210);
        press(&mut r, VK_F, 220);
        press(&mut r, VK_F, 230);
        let events: Vec<InputEvent> = r.finished().unwrap().segments[0].events.iter().map(|e| e.ev).collect();
        assert_eq!(events, vec![InputEvent::ButtonDown(0), InputEvent::ButtonUp(0)]);
    }

    #[test]
    fn tables_done_button_matches_enter() {
        let mut r = recorder();
        assert_eq!(r.tables_done(), Output::Nothing);
        press(&mut r, REC, 0);
        press(&mut r, VK_F, 100);
        assert_eq!(r.tables_done(), Output::Nothing, "needs at least one table");
        press(&mut r, VK_F, 200);
        assert_eq!(r.tables_done(), Output::TablesDone(1));
        assert_eq!(r.stage(), Stage::AwaitDeposit);
    }

    #[test]
    fn discard_clears_a_finished_route() {
        let mut r = recorder();
        full_route(&mut r);
        r.discard();
        assert_eq!(r.stage(), Stage::Idle);
        assert!(r.finished().is_none());
    }

    #[test]
    fn record_key_after_finish_starts_a_new_route() {
        let mut r = recorder();
        full_route(&mut r);
        assert_eq!(press(&mut r, REC, 5000), Output::Started);
        assert!(r.finished().is_none());
    }

    fn snap(tag: u8) -> Snapshot {
        use crate::route::Gray;
        let g = Gray { w: 1, h: 1, px: vec![tag] };
        Snapshot { frame_w: 1920, frame_h: 1080, heading: g.clone(), view: g }
    }

    /// Like `full_route`, but each mark takes a snapshot the way the app does.
    fn route_with_views(r: &mut Recorder) -> Route {
        press(r, REC, 0);
        press(r, VK_F, 1000);
        r.attach_snapshot(PointKind::Home, snap(1));
        press(r, VK_F, 2000);
        r.attach_snapshot(PointKind::Table(1), snap(2));
        press(r, VK_RETURN, 2100);
        press(r, VK_F, 3000);
        r.attach_snapshot(PointKind::Deposit, snap(3));
        press(r, VK_F, 4000);
        r.finished().cloned().expect("route finished")
    }

    #[test]
    fn marks_keep_their_views_and_the_final_leg_gets_the_home_view() {
        let mut r = recorder();
        let route = route_with_views(&mut r);
        assert_eq!(route.segments[0].snapshot, Some(snap(2)), "table view");
        assert_eq!(route.segments[1].snapshot, Some(snap(3)), "deposit view");
        assert_eq!(route.segments[2].snapshot, Some(snap(1)), "Home view, copied from the Home mark");
    }

    #[test]
    fn a_route_recorded_without_a_game_window_has_no_views() {
        let mut r = recorder();
        let route = full_route(&mut r);
        assert!(route.segments.iter().all(|s| s.snapshot.is_none()));
    }

    #[test]
    fn a_view_attached_to_the_wrong_point_is_ignored() {
        let mut r = recorder();
        press(&mut r, REC, 0);
        press(&mut r, VK_F, 1000);
        press(&mut r, VK_F, 2000);
        r.attach_snapshot(PointKind::Deposit, snap(9)); // the mark was a table
        press(&mut r, VK_RETURN, 2100);
        press(&mut r, VK_F, 3000);
        press(&mut r, VK_F, 4000);
        let route = r.finished().cloned().unwrap();
        assert_eq!(route.segments[0].snapshot, None);
    }

    #[test]
    fn discarding_clears_the_home_view() {
        let mut r = recorder();
        press(&mut r, REC, 0);
        press(&mut r, VK_F, 1000);
        r.attach_snapshot(PointKind::Home, snap(1));
        r.discard();
        press(&mut r, REC, 2000);
        press(&mut r, VK_F, 3000); // Home again
        press(&mut r, VK_F, 3100); // Table 1
        press(&mut r, VK_RETURN, 3200);
        press(&mut r, VK_F, 3300); // Deposit
        press(&mut r, VK_F, 3400); // Home return
        assert_eq!(r.finished().unwrap().segments[2].snapshot, None);
    }
}
