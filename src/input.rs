//! Global input. A listener thread (rdev) turns OS input into recorder events
//! and hotkey presses. It never waits on the UI, so Stop always works. The
//! UI reads `Shared` under a lock and gets `Msg`s over a channel.
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::Sender;
use std::sync::{Arc, Mutex, MutexGuard};

use crate::capture;
use crate::config::{HotkeyKind, Hotkeys};
use crate::keys;
use crate::recorder::{clock_ms, Output, RawEvent, Recorder};
use crate::route::PointKind;

/// Messages from the listener to the UI thread.
#[derive(Clone, Debug, PartialEq)]
pub enum Msg {
    /// A point was marked while recording (drives the point dots).
    Marked(PointKind),
    /// Start hotkey pressed (not recording, not running).
    Start,
    /// Stop hotkey pressed. The stop flag is already set.
    Stop,
    /// A hotkey was rebound to this key code.
    Rebound(HotkeyKind, u32),
    RebindCancelled,
    /// A new recording started; drafts from an unsaved route are dropped.
    RecordingStarted,
    /// Something the user should see (recorder feedback, refused input).
    Notice(String),
    /// Global input is unavailable; the message says how to fix it.
    InputError(String),
}

/// State the listener and the UI both use.
pub struct Shared {
    pub recorder: Recorder,
    pub hotkeys: Hotkeys,
    /// Set while the Settings tab waits for the next key to bind.
    pub rebind: Option<HotkeyKind>,
}

pub struct Hub {
    pub state: Mutex<Shared>,
    /// Stop flag shared with the replay thread.
    pub stop: Arc<AtomicBool>,
    /// True while the replay thread runs.
    pub playing: AtomicBool,
    /// True while a run is paused by the pause key (see `handle_key_down`).
    pub pause: AtomicBool,
    /// True while a text box in the UI has keyboard focus.
    pub typing: AtomicBool,
    tx: Sender<Msg>,
    ctx: Mutex<Option<egui::Context>>,
}

impl Hub {
    pub fn new(hotkeys: Hotkeys, tx: Sender<Msg>) -> Self {
        Self {
            state: Mutex::new(Shared {
                recorder: Recorder::new(hotkeys.record, hotkeys.mark),
                hotkeys,
                rebind: None,
            }),
            stop: Arc::new(AtomicBool::new(false)),
            playing: AtomicBool::new(false),
            pause: AtomicBool::new(false),
            typing: AtomicBool::new(false),
            tx,
            ctx: Mutex::new(None),
        }
    }

    pub fn set_context(&self, ctx: egui::Context) {
        if let Ok(mut c) = self.ctx.lock() {
            *c = Some(ctx);
        }
    }

    /// Sends a message to the UI and wakes it up.
    pub fn notify(&self, msg: Msg) {
        let _ = self.tx.send(msg);
        self.repaint();
    }

    pub fn repaint(&self) {
        if let Ok(c) = self.ctx.lock() {
            if let Some(ctx) = c.as_ref() {
                ctx.request_repaint();
            }
        }
    }

    pub fn lock(&self) -> MutexGuard<'_, Shared> {
        self.state.lock().unwrap_or_else(|p| p.into_inner())
    }

    /// Copies the UI's hotkeys into the listener and the recorder.
    pub fn set_hotkeys(&self, hotkeys: Hotkeys) {
        let mut st = self.lock();
        st.hotkeys = hotkeys;
        st.recorder.set_keys(hotkeys.record, hotkeys.mark);
    }

    fn handle_key_down(&self, code: u32) {
        let mut st = self.lock();
        if let Some(kind) = st.rebind.take() {
            if code == keys::VK_ESCAPE {
                self.notify(Msg::RebindCancelled);
            } else {
                self.notify(Msg::Rebound(kind, code));
            }
            return;
        }
        let h = st.hotkeys;
        // Stop works in every state, including while the UI has focus.
        if code == h.stop {
            self.stop.store(true, Ordering::SeqCst);
            self.notify(Msg::Stop);
            return;
        }
        // Pause toggles only during a run, and not while a text box has focus.
        if code == h.pause && self.playing.load(Ordering::SeqCst) && !self.typing.load(Ordering::SeqCst) {
            let paused = !self.pause.load(Ordering::SeqCst);
            self.pause.store(paused, Ordering::SeqCst);
            log::info!("Pause key: run {}", if paused { "paused" } else { "resumed" });
            drop(st);
            self.repaint();
            return;
        }
        if self.typing.load(Ordering::SeqCst) || self.playing.load(Ordering::SeqCst) {
            return;
        }
        if code == h.start {
            if st.recorder.is_recording() {
                self.notify(Msg::Notice(
                    "Finish or cancel the recording before starting a run.".to_string(),
                ));
            } else {
                self.notify(Msg::Start);
            }
            return;
        }
        let out = st.recorder.feed(RawEvent::KeyDown(code), clock_ms());
        drop(st);
        self.recorder_output(out);
    }

    fn recorder_output(&self, out: Output) {
        match out {
            Output::Nothing => {}
            Output::Started => {
                self.notify(Msg::RecordingStarted);
                self.notify(Msg::Notice(
                    "Recording started. Stand at Home and press the Mark key.".to_string(),
                ));
            }
            Output::Marked(kind) => {
                // The view is grabbed on this thread, right at the mark. The
                // HomeReturn mark takes none: the route reuses the Home view.
                if kind != PointKind::HomeReturn {
                    match capture::grab_snapshot() {
                        Some(snap) => self.lock().recorder.attach_snapshot(kind, snap),
                        None => log::info!("No view saved for this mark: the game window was not found"),
                    }
                }
                self.notify(Msg::Marked(kind));
            }
            Output::TablesDone(n) => self.notify(Msg::Notice(format!(
                "{n} table(s) marked. Walk to Deposit and press the Mark key."
            ))),
            Output::Refused(msg) => self.notify(Msg::Notice(msg)),
            Output::Cancelled => self.notify(Msg::Notice("Recording cancelled.".to_string())),
            Output::Finished => self.notify(Msg::Notice(
                "Route recorded. Save the config to keep it.".to_string(),
            )),
        }
    }

    fn handle_event(&self, event: rdev::EventType) {
        static FIRST_KEY: std::sync::Once = std::sync::Once::new();
        match event {
            rdev::EventType::KeyPress(key) => {
                FIRST_KEY.call_once(|| log::info!("System-wide keyboard listener is receiving keys"));
                if let Some(code) = keys::from_rdev(key) {
                    self.handle_key_down(code);
                }
            }
            rdev::EventType::KeyRelease(key) => {
                if let Some(code) = keys::from_rdev(key) {
                    // Releases always reach the recorder so it never keeps
                    // a stale "held" state.
                    let mut st = self.lock();
                    st.recorder.feed(RawEvent::KeyUp(code), clock_ms());
                }
            }
            rdev::EventType::ButtonPress(b) => {
                if let Some(i) = button_index(b) {
                    if self.typing.load(Ordering::SeqCst) || self.playing.load(Ordering::SeqCst) {
                        return;
                    }
                    let mut st = self.lock();
                    st.recorder.feed(RawEvent::ButtonDown(i), clock_ms());
                }
            }
            rdev::EventType::ButtonRelease(b) => {
                if let Some(i) = button_index(b) {
                    let mut st = self.lock();
                    st.recorder.feed(RawEvent::ButtonUp(i), clock_ms());
                }
            }
            rdev::EventType::MouseMove { x, y } => {
                let mut st = self.lock();
                st.recorder.feed(RawEvent::MouseMove { x: x as i32, y: y as i32 }, clock_ms());
            }
            _ => {}
        }
    }
}

/// Mouse button index (see `player::Output::button`). Extra buttons use the
/// codes rdev reports on Windows (XBUTTON1/2) and X11 (8/9).
fn button_index(b: rdev::Button) -> Option<u8> {
    match b {
        rdev::Button::Left => Some(0),
        rdev::Button::Right => Some(1),
        rdev::Button::Middle => Some(2),
        rdev::Button::Unknown(1) | rdev::Button::Unknown(8) => Some(3),
        rdev::Button::Unknown(2) | rdev::Button::Unknown(9) => Some(4),
        rdev::Button::Unknown(_) => None,
    }
}

/// Starts the global listener on its own thread. If the OS refuses, the UI
/// gets `Msg::InputError` with what to do.
pub fn spawn(hub: Arc<Hub>) {
    let spawned = std::thread::Builder::new().name("input-listener".into()).spawn(move || {
        let h = hub.clone();
        if let Err(e) = rdev::listen(move |event| h.handle_event(event.event_type)) {
            let msg = format!(
                "Couldn't read input ({e:?}). On macOS allow Accessibility access in System Settings > Privacy & Security. On Linux, run in an X11 session."
            );
            log::error!("{msg}");
            hub.notify(Msg::InputError(msg));
        }
    });
    if let Err(e) = spawned {
        log::error!("Could not start the input listener thread: {e}");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn extra_mouse_buttons_map_to_back_and_forward() {
        assert_eq!(button_index(rdev::Button::Left), Some(0));
        assert_eq!(button_index(rdev::Button::Unknown(1)), Some(3));
        assert_eq!(button_index(rdev::Button::Unknown(2)), Some(4));
        assert_eq!(button_index(rdev::Button::Unknown(8)), Some(3));
        assert_eq!(button_index(rdev::Button::Unknown(9)), Some(4));
        assert_eq!(button_index(rdev::Button::Unknown(42)), None);
    }

    fn hub() -> Hub {
        let (tx, _rx) = std::sync::mpsc::channel();
        Hub::new(Hotkeys::default(), tx)
    }

    #[test]
    fn pause_key_toggles_only_while_a_run_is_going() {
        let hub = hub();
        let key = Hotkeys::default().pause;

        hub.handle_key_down(key);
        assert!(!hub.pause.load(Ordering::SeqCst), "no run: nothing to pause");

        hub.playing.store(true, Ordering::SeqCst);
        hub.handle_key_down(key);
        assert!(hub.pause.load(Ordering::SeqCst), "first press pauses");
        hub.handle_key_down(key);
        assert!(!hub.pause.load(Ordering::SeqCst), "second press resumes");
    }

    #[test]
    fn pause_key_is_ignored_while_a_text_box_has_focus() {
        let hub = hub();
        let key = Hotkeys::default().pause;
        hub.playing.store(true, Ordering::SeqCst);
        hub.typing.store(true, Ordering::SeqCst);
        hub.handle_key_down(key);
        assert!(!hub.pause.load(Ordering::SeqCst));
    }

    #[test]
    fn stop_key_still_works_while_paused() {
        let hub = hub();
        let stop = Hotkeys::default().stop;
        hub.playing.store(true, Ordering::SeqCst);
        hub.pause.store(true, Ordering::SeqCst);
        hub.handle_key_down(stop);
        assert!(hub.stop.load(Ordering::SeqCst));
    }
}
