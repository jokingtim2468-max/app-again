//! Windows: Global System Media Transport Controls (same API the volume flyout uses).
use super::{classify, Cmd, NowPlaying};
use crate::config::Sources;
use std::sync::Arc;
use windows::Media::Control::{
    GlobalSystemMediaTransportControlsSession as Session,
    GlobalSystemMediaTransportControlsSessionManager as Manager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
};
use windows::Storage::Streams::{Buffer, DataReader, InputStreamOptions};

pub struct Backend { mgr: Option<Manager>, active: Option<Session>, art_cache: (String, Option<Arc<Vec<u8>>>) }

impl Backend {
    pub fn new() -> Self { Self { mgr: None, active: None, art_cache: (String::new(), None) } }

    fn mgr(&mut self) -> windows::core::Result<&Manager> {
        if self.mgr.is_none() { self.mgr = Some(Manager::RequestAsync()?.get()?); }
        Ok(self.mgr.as_ref().unwrap())
    }

    pub fn poll(&mut self, srcs: &Sources) -> anyhow::Result<Option<NowPlaying>> {
        let sessions = self.mgr()?.GetSessions()?;
        let mut best: Option<(Session, NowPlaying)> = None;
        for s in sessions {
            let app = s.SourceAppUserModelId()?.to_string();
            let props = match s.TryGetMediaPropertiesAsync().and_then(|o| o.get()) { Ok(p) => p, Err(_) => continue };
            let title = props.Title()?.to_string();
            let artist = props.Artist()?.to_string();
            let Some(src) = classify(&app, &format!("{title} {artist}"), srcs) else { continue };
            let playing = s.GetPlaybackInfo().and_then(|i| i.PlaybackStatus()).map(|st| st == Status::Playing).unwrap_or(false);
            let (mut pos, mut dur) = (0.0, 0.0);
            if let Ok(tl) = s.GetTimelineProperties() {
                pos = tl.Position().map(|d| d.Duration as f64 / 1e7).unwrap_or(0.0);
                dur = tl.EndTime().map(|d| d.Duration as f64 / 1e7).unwrap_or(0.0);
            }
            let np = NowPlaying { title, artist, album: props.AlbumTitle().map(|h| h.to_string()).unwrap_or_default(), source: src.into(), playing, position: pos, duration: dur, art: None, art_key: String::new() };
            let better = match &best { None => true, Some((_, b)) => np.playing && !b.playing };
            if better { best = Some((s.clone(), np)); }
        }
        let Some((sess, mut np)) = best else { self.active = None; return Ok(None) };
        let key = format!("{}|{}", np.title, np.artist);
        if self.art_cache.0 != key {
            self.art_cache = (key.clone(), read_thumb(&sess).ok());
            log::info!("now playing [{}] {} - {}", np.source, np.artist, np.title);
        }
        np.art = self.art_cache.1.clone();
        np.art_key = key;
        self.active = Some(sess);
        Ok(Some(np))
    }

    pub fn command(&mut self, c: Cmd) -> anyhow::Result<()> {
        if let Some(s) = &self.active {
            let op = match c { Cmd::PlayPause => s.TryTogglePlayPauseAsync()?, Cmd::Next => s.TrySkipNextAsync()?, Cmd::Prev => s.TrySkipPreviousAsync()? };
            op.get()?;
        }
        Ok(())
    }
}

fn read_thumb(s: &Session) -> anyhow::Result<Arc<Vec<u8>>> {
    let props = s.TryGetMediaPropertiesAsync()?.get()?;
    let stream = props.Thumbnail()?.OpenReadAsync()?.get()?;
    let size = stream.Size()? as u32;
    let buf = Buffer::Create(size)?;
    let out = stream.ReadAsync(&buf, size, InputStreamOptions::ReadAhead)?.get()?;
    let reader = DataReader::FromBuffer(&out)?;
    let mut bytes = vec![0u8; out.Length()? as usize];
    reader.ReadBytes(&mut bytes)?;
    Ok(Arc::new(bytes))
}
