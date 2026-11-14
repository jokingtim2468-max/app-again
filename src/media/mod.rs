//! Now-playing from music apps only (Spotify, Apple Music, SoundCloud in browser, ...).
use crate::config::Sources;
use std::sync::{mpsc, Arc, Mutex};
use std::time::Duration;

pub mod level;
#[cfg(windows)] mod windows;
#[cfg(target_os = "linux")] mod linux;
#[cfg(target_os = "macos")] mod macos;

#[derive(Clone, Default, Debug)]
pub struct NowPlaying {
    pub title: String,
    pub artist: String,
    pub album: String,
    pub source: String,
    pub playing: bool,
    pub position: f64,
    pub duration: f64,
    pub art: Option<Arc<Vec<u8>>>,
    pub art_key: String,
}

#[derive(Clone, Copy, Debug)]
pub enum Cmd { PlayPause, Next, Prev }

/// Map a raw app id / player name to a friendly source, or None if it's not a music app we allow.
pub fn classify(app_id: &str, title_hint: &str, s: &Sources) -> Option<&'static str> {
    let id = app_id.to_lowercase();
    if id.contains("spotify") { return s.spotify.then_some("Spotify"); }
    if id.contains("applemusic") || id.contains("apple.music") || id == "music" || id.contains("itunes") { return s.apple_music.then_some("Apple Music"); }
    let browser = ["chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "chromium"].iter().any(|b| id.contains(b));
    if browser {
        let t = title_hint.to_lowercase();
        if t.contains("soundcloud") || id.contains("soundcloud") { return s.soundcloud_browser.then_some("SoundCloud"); }
        return (s.soundcloud_browser && s.other_players).then_some("Browser");
    }
    if id.contains("soundcloud") { return s.soundcloud_browser.then_some("SoundCloud"); }
    for (k, n) in [("tidal", "Tidal"), ("deezer", "Deezer"), ("youtube music", "YouTube Music"), ("ytmdesktop", "YouTube Music"), ("amazon music", "Amazon Music"), ("foobar", "foobar2000"), ("aimp", "AIMP"), ("vlc", "VLC")] {
        if id.contains(k) { return s.other_players.then_some(n); }
    }
    None
}

pub struct MediaService {
    pub state: Arc<Mutex<Option<NowPlaying>>>,
    pub sources: Arc<Mutex<Sources>>,
    tx: mpsc::Sender<Cmd>,
}

impl MediaService {
    pub fn start(sources: Sources) -> Self {
        let state = Arc::new(Mutex::new(None));
        let sources = Arc::new(Mutex::new(sources));
        let (tx, rx) = mpsc::channel::<Cmd>();
        let (st, sr) = (state.clone(), sources.clone());
        std::thread::Builder::new().name("media".into()).spawn(move || {
            log::info!("media service started");
            level::start();
            let mut backend = Backend::new();
            loop {
                let srcs = sr.lock().unwrap().clone();
                match backend.poll(&srcs) {
                    Ok(np) => {
                        *level::SOURCE.lock().unwrap() = np.as_ref().map(|n| n.source.clone()).unwrap_or_default();
                        *st.lock().unwrap() = np;
                    }
                    Err(e) => { log::debug!("media poll error: {e}"); *st.lock().unwrap() = None; }
                }
                // wake instantly on a button press instead of waiting out the poll interval
                match rx.recv_timeout(Duration::from_millis(700)) {
                    Ok(c) => {
                        log::debug!("media cmd {c:?}");
                        if let Err(e) = backend.command(c) { log::warn!("media command failed: {e}"); }
                        std::thread::sleep(Duration::from_millis(120)); // let the player apply it
                    }
                    Err(mpsc::RecvTimeoutError::Timeout) => {}
                    Err(mpsc::RecvTimeoutError::Disconnected) => return,
                }
            }
        }).expect("spawn media thread");
        Self { state, sources, tx }
    }
    pub fn send(&self, c: Cmd) {
        // optimistic: flip play/pause on screen immediately
        if let Cmd::PlayPause = c { if let Some(np) = self.state.lock().unwrap().as_mut() { np.playing = !np.playing; } }
        let _ = self.tx.send(c);
    }
    pub fn current(&self) -> Option<NowPlaying> { self.state.lock().unwrap().clone() }
}

#[cfg(windows)] use self::windows::Backend;
#[cfg(target_os = "linux")] use self::linux::Backend;
#[cfg(target_os = "macos")] use self::macos::Backend;
