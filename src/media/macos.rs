//! macOS: AppleScript queries to Spotify and Music.app.
use super::{Cmd, NowPlaying};
use crate::config::Sources;
use std::process::Command;

pub struct Backend { active: Option<&'static str> }

fn osa(script: &str) -> Option<String> {
    let o = Command::new("osascript").arg("-e").arg(script).output().ok()?;
    o.status.success().then(|| String::from_utf8_lossy(&o.stdout).trim().to_string())
}

fn running(app: &str) -> bool {
    osa(&format!("application \"{app}\" is running")).as_deref() == Some("true")
}

impl Backend {
    pub fn new() -> Self { Self { active: None } }
    pub fn poll(&mut self, s: &Sources) -> anyhow::Result<Option<NowPlaying>> {
        let mut best = None;
        for (app, src, on) in [("Spotify", "Spotify", s.spotify), ("Music", "Apple Music", s.apple_music)] {
            if !on || !running(app) { continue; }
            let script = format!("tell application \"{app}\" to return (name of current track) & \"\\n\" & (artist of current track) & \"\\n\" & (album of current track) & \"\\n\" & (player state as string) & \"\\n\" & (player position) & \"\\n\" & (duration of current track)");
            let Some(out) = osa(&script) else { continue };
            let f: Vec<&str> = out.split('\n').collect();
            if f.len() < 6 { continue; }
            let mut dur: f64 = f[5].replace(',', ".").parse().unwrap_or(0.0);
            if app == "Spotify" { dur /= 1000.0; }
            let np = NowPlaying { title: f[0].into(), artist: f[1].into(), album: f[2].into(), source: src.into(), playing: f[3] == "playing", position: f[4].replace(',', ".").parse().unwrap_or(0.0), duration: dur, art: None, art_key: String::new() };
            let better = match &best { None => true, Some((_, b)) => np.playing && !<NowPlaying as Clone>::clone(b).playing };
            if better { best = Some((app, np)); }
        }
        self.active = best.as_ref().map(|(a, _)| *a);
        Ok(best.map(|(_, n)| n))
    }
    pub fn command(&mut self, c: Cmd) -> anyhow::Result<()> {
        if let Some(app) = self.active {
            let verb = match c { Cmd::PlayPause => "playpause", Cmd::Next => "next track", Cmd::Prev => "previous track" };
            osa(&format!("tell application \"{app}\" to {verb}"));
        }
        Ok(())
    }
}
