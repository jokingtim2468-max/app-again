//! Linux: MPRIS over D-Bus (pure Rust via zbus, no system libs needed).
use super::{classify, Cmd, NowPlaying};
use crate::config::Sources;
use std::collections::HashMap;
use std::sync::Arc;
use zbus::blocking::{Connection, Proxy};
use zbus::zvariant::OwnedValue;

pub struct Backend { conn: Option<Connection>, active: Option<String>, art: (String, Option<Arc<Vec<u8>>>) }

const PATH: &str = "/org/mpris/MediaPlayer2";

impl Backend {
    pub fn new() -> Self { Self { conn: Connection::session().map_err(|e| log::warn!("no D-Bus session: {e}")).ok(), active: None, art: (String::new(), None) } }

    fn proxy<'a>(c: &'a Connection, dest: &'a str, iface: &'a str) -> zbus::Result<Proxy<'a>> { Proxy::new(c, dest, PATH, iface) }

    pub fn poll(&mut self, srcs: &Sources) -> anyhow::Result<Option<NowPlaying>> {
        let Some(c) = &self.conn else { return Ok(demo()) };
        let dbus = Proxy::new(c, "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus")?;
        let names: Vec<String> = dbus.call("ListNames", &())?;
        let mut best: Option<(String, NowPlaying)> = None;
        for n in names.into_iter().filter(|n| n.starts_with("org.mpris.MediaPlayer2.")) {
            let Ok(p) = Self::proxy(c, &n, "org.mpris.MediaPlayer2.Player") else { continue };
            let Ok(meta) = p.get_property::<HashMap<String, OwnedValue>>("Metadata") else { continue };
            let s = |k: &str| meta.get(k).and_then(|v| String::try_from(v.try_clone().ok()?).ok()).unwrap_or_default();
            let artist = meta.get("xesam:artist").and_then(|v| Vec::<String>::try_from(v.try_clone().ok()?).ok()).map(|v| v.join(", ")).unwrap_or_default();
            let title = s("xesam:title");
            let identity = Self::proxy(c, &n, "org.mpris.MediaPlayer2").ok().and_then(|p| p.get_property::<String>("Identity").ok()).unwrap_or_else(|| n.clone());
            let Some(src) = classify(&format!("{n} {identity}"), &format!("{title} {}", s("xesam:url")), srcs) else { continue };
            let playing = p.get_property::<String>("PlaybackStatus").map(|s| s == "Playing").unwrap_or(false);
            let dur = meta.get("mpris:length").and_then(|v| i64::try_from(v.try_clone().ok()?).ok().or_else(|| u64::try_from(v.try_clone().ok()?).ok().map(|x| x as i64))).unwrap_or(0) as f64 / 1e6;
            let pos = p.get_property::<i64>("Position").unwrap_or(0) as f64 / 1e6;
            let np = NowPlaying { title, artist, album: s("xesam:album"), source: src.into(), playing, position: pos, duration: dur, art: None, art_key: s("mpris:artUrl") };
            let better = match &best { None => true, Some((_, b)) => np.playing && !b.playing };
            drop(p);
            if better { best = Some((n.clone(), np)); }
        }
        let Some((name, mut np)) = best else { self.active = None; return Ok(demo()) };
        if self.art.0 != np.art_key {
            log::info!("now playing [{}] {} - {}", np.source, np.artist, np.title);
            self.art = (np.art_key.clone(), load_art(&np.art_key));
        }
        np.art = self.art.1.clone();
        self.active = Some(name);
        Ok(Some(np))
    }

    pub fn command(&mut self, cmd: Cmd) -> anyhow::Result<()> {
        if let (Some(c), Some(n)) = (&self.conn, &self.active) {
            let m = match cmd { Cmd::PlayPause => "PlayPause", Cmd::Next => "Next", Cmd::Prev => "Previous" };
            Self::proxy(c, n, "org.mpris.MediaPlayer2.Player")?.call_method(m, &())?;
        }
        Ok(())
    }
}

fn load_art(url: &str) -> Option<Arc<Vec<u8>>> {
    if let Some(p) = url.strip_prefix("file://") { return std::fs::read(p).ok().map(Arc::new); }
    if url.starts_with("http") {
        let mut v = Vec::new();
        use std::io::Read;
        ureq::get(url).call().ok()?.into_reader().take(4 << 20).read_to_end(&mut v).ok()?;
        return Some(Arc::new(v));
    }
    None
}

/// QOL_DEMO=1 shows fake media so the Linux test build can preview widgets without a player.
fn demo() -> Option<NowPlaying> {
    std::env::var("QOL_DEMO").ok()?;
    Some(NowPlaying { title: "Demo Track".into(), artist: "QOL Overlay".into(), album: "Linux test build".into(), source: "Spotify".into(), playing: true, position: 42.0, duration: 180.0, art: None, art_key: String::new() })
}
