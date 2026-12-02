//! Route data model. A route is ONE continuous recording:
//! Home(F) -> Table1(F) .. TableN(F) -> Deposit(F) -> Home(F).
//! Between marks we store the raw input events (relative mouse deltas)
//! so replay reproduces walking and camera turns (look direction).
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq)]
pub enum InputEvent {
    KeyDown(u32), // key code from keys.rs
    KeyUp(u32),
    MouseDelta { dx: i32, dy: i32 },
    ButtonDown(u8), // 0 L, 1 R, 2 M, 3 Back(X1), 4 Forward(X2)
    ButtonUp(u8),
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct TimedEvent {
    pub t_ms: u64, // ms since the start of this segment
    pub ev: InputEvent,
}

#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq)]
pub enum PointKind {
    Home,
    Table(u8),
    Deposit,
    HomeReturn,
}

/// Events recorded while travelling FROM the previous point TO `to`.
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct Segment {
    pub to: PointKind,
    pub events: Vec<TimedEvent>,
    /// ms from segment start to the mark press that arrived at `to`.
    /// Replay waits until this time before doing the arrival action, so
    /// idle time after the last recorded event is kept. Defaults to 0 for
    /// files written before this field existed.
    #[serde(default)]
    pub end_ms: u64,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Route {
    pub segments: Vec<Segment>,
}
