//! Recent Discord DMs, read from the OS notification feed (no tokens, no selfbot, ToS-safe).
//! Windows: UserNotificationListener reads Discord's toasts. Server pings are filtered out:
//! Discord titles server messages "Name (#channel, Server)", DMs are just "Name".
use std::collections::HashMap;
use std::sync::{Arc, Mutex};

#[derive(Clone, Debug, PartialEq)]
pub struct DmMessage {
    pub author: String,
    /// Group chat name, None for a 1:1 DM.
    pub group: Option<String>,
    pub text: String,
    /// Image / GIF link found in the message, shown shrunk under the text.
    pub media_url: Option<String>,
    pub id: u32,
    pub at: String,
}

pub enum Media { Loading, Ready(Vec<(eframe::egui::ColorImage, f32)>), Failed }
/// What the listener sees, shown in the Discord tab for troubleshooting.
pub static DIAG: Mutex<String> = Mutex::new(String::new());

pub type MediaMap = Arc<Mutex<HashMap<String, Media>>>;

#[derive(Clone, Debug, Default)]
pub enum Status { #[default] Starting, Ok, Denied(String), Unsupported }

pub struct DiscordService { pub messages: Arc<Mutex<Vec<DmMessage>>>, pub status: Arc<Mutex<Status>>, pub media: MediaMap }

/// Discord toast titles: DM = "Name", group chat = "Name (Group)", server = "Name (#channel, Server)".
/// Returns None for server messages (dropped), else (sender, group).
pub fn parse_title(title: &str) -> Option<(String, Option<String>)> {
    // Discord wraps names in invisible bidi isolate / direction marks; strip them first
    let clean: String = title.chars().filter(|c| !matches!(*c as u32, 0x200B..=0x200F | 0x202A..=0x202E | 0x2066..=0x2069 | 0xFEFF)).collect();
    let t = clean.trim();
    if t.starts_with('#') || t.contains("(#") || t.contains(", #") { return None; }
    if t.ends_with(')') {
        if let Some(i) = t.rfind(" (") {
            let g = t[i + 2..t.len() - 1].trim();
            if g.trim_start_matches(|c: char| !c.is_alphanumeric() && c != '#').starts_with('#') { return None; }
            if !g.is_empty() { return Some((t[..i].trim().to_string(), Some(g.to_string()))); }
        }
    }
    Some((t.to_string(), None))
}

pub fn find_media_url(text: &str) -> Option<String> {
    text.split_whitespace().find(|w| {
        let l = w.to_lowercase();
        let path = l.split('?').next().unwrap_or("");
        l.starts_with("http") && (["png", "jpg", "jpeg", "gif", "webp"].iter().any(|e| path.ends_with(&format!(".{e}")))
            || l.contains("cdn.discordapp.com/attachments") || l.contains("media.discordapp.net")
            || l.contains("tenor.com/") || l.contains("giphy.com/"))
    }).map(|s| s.trim_matches(|c| c == '<' || c == '>').to_string())
}

/// "Late Night Ranked Squad" -> "LNR"
pub fn initials(name: &str) -> String {
    name.split_whitespace().filter_map(|w| w.chars().find(|c| c.is_alphanumeric())).take(3).flat_map(|c| c.to_uppercase()).collect()
}

fn message(title: &str, body: String, id: u32, at: String) -> Option<DmMessage> {
    let (author, group) = parse_title(title)?;
    let media_url = find_media_url(&body);
    let text = match &media_url { Some(u) => body.replace(u.as_str(), "").trim().to_string(), None => body };
    Some(DmMessage { author, group, text, media_url, id, at })
}

/// Fetch new media links in the background (max 4 MB, GIFs up to 48 frames, 240 px wide).
fn queue_media(msgs: &[DmMessage], media: &MediaMap) {
    for url in msgs.iter().filter_map(|m| m.media_url.clone()) {
        let mut map = media.lock().unwrap();
        if map.contains_key(&url) { continue; }
        map.insert(url.clone(), Media::Loading);
        let media = media.clone();
        std::thread::spawn(move || {
            let r = fetch_media(&url);
            if let Err(e) = &r { log::warn!("media {url}: {e:#}"); }
            media.lock().unwrap().insert(url, r.unwrap_or(Media::Failed));
        });
    }
}

fn get(url: &str) -> anyhow::Result<Vec<u8>> {
    use std::io::Read;
    let mut v = Vec::new();
    ureq::get(url).timeout(std::time::Duration::from_secs(10)).call()?.into_reader().take(4 << 20).read_to_end(&mut v)?;
    Ok(v)
}

fn fetch_media(url: &str) -> anyhow::Result<Media> {
    let mut bytes = get(url)?;
    if image::guess_format(&bytes).is_err() {
        // Tenor / Giphy share pages: follow the og:image
        let html = String::from_utf8_lossy(&bytes).to_string();
        let i = html.find("og:image").ok_or_else(|| anyhow::anyhow!("no image on page"))?;
        let c = html[i..].find("content=\"").ok_or_else(|| anyhow::anyhow!("no og content"))? + i + 9;
        let end = html[c..].find('"').ok_or_else(|| anyhow::anyhow!("bad og"))? + c;
        bytes = get(&html[c..end].replace("&amp;", "&"))?;
    }
    Ok(Media::Ready(decode(&bytes)?))
}

pub fn decode(bytes: &[u8]) -> anyhow::Result<Vec<(eframe::egui::ColorImage, f32)>> {
    use image::AnimationDecoder;
    let to_ci = |img: image::DynamicImage| {
        let img = if img.width() > 240 { img.resize(240, 240 * img.height() / img.width().max(1), image::imageops::FilterType::Triangle) } else { img };
        let rgba = img.to_rgba8();
        eframe::egui::ColorImage::from_rgba_unmultiplied([rgba.width() as usize, rgba.height() as usize], rgba.as_raw())
    };
    if image::guess_format(bytes)? == image::ImageFormat::Gif {
        let dec = image::codecs::gif::GifDecoder::new(std::io::Cursor::new(bytes))?;
        let frames: Vec<_> = dec.into_frames().take(48).filter_map(Result::ok).map(|f| {
            let (n, d) = f.delay().numer_denom_ms();
            let secs = (n as f32 / d.max(1) as f32 / 1000.0).max(0.02);
            (to_ci(image::DynamicImage::ImageRgba8(f.into_buffer())), secs)
        }).collect();
        anyhow::ensure!(!frames.is_empty(), "empty gif");
        return Ok(frames);
    }
    Ok(vec![(to_ci(image::load_from_memory(bytes)?), 0.0)])
}

impl DiscordService {
    pub fn start() -> Self {
        let messages = Arc::new(Mutex::new(Vec::new()));
        let status = Arc::new(Mutex::new(Status::Starting));
        let media: MediaMap = Default::default();
        let (m, s, md) = (messages.clone(), status.clone(), media.clone());
        std::thread::Builder::new().name("discord".into()).spawn(move || run(m, s, md)).expect("spawn discord thread");
        Self { messages, status, media }
    }
}

#[cfg(windows)]
fn run(out: Arc<Mutex<Vec<DmMessage>>>, status: Arc<Mutex<Status>>, media: MediaMap) {
    use windows::UI::Notifications::{KnownNotificationBindings, NotificationKinds};
    use windows::UI::Notifications::Management::{UserNotificationListener, UserNotificationListenerAccessStatus as A};
    let listener = match UserNotificationListener::Current() { Ok(l) => l, Err(e) => { log::error!("notification listener: {e}"); *status.lock().unwrap() = Status::Denied(e.to_string()); return } };
    match listener.RequestAccessAsync().and_then(|o| o.get()) {
        Ok(A::Allowed) => { log::info!("notification access granted"); *status.lock().unwrap() = Status::Ok }
        Ok(a) => { log::warn!("notification access: {a:?}"); *status.lock().unwrap() = Status::Denied("Allow notification access in Settings > Privacy > Notifications".into()); return }
        Err(e) => { log::warn!("notification access error: {e}"); *status.lock().unwrap() = Status::Denied(e.to_string()); return }
    }
    // Discord removes its toasts once you read the chat, so remember everything we've seen.
    let mut seen: Vec<(DmMessage, i64)> = Vec::new();
    loop {
        match listener.GetNotificationsAsync(NotificationKinds::Toast).and_then(|o| o.get()) {
            Ok(list) => {
                let mut apps: std::collections::BTreeMap<String, usize> = Default::default();
                let mut changed = false;
                for n in list {
                    let name = n.AppInfo().and_then(|a| a.DisplayInfo()).and_then(|d| d.DisplayName()).map(|h| h.to_string()).unwrap_or_else(|_| "?".into());
                    *apps.entry(name.clone()).or_default() += 1;
                    if !name.to_lowercase().contains("discord") { continue; }
                    let id = n.Id().unwrap_or(0);
                    if seen.iter().any(|(m, _)| m.id == id) { continue; }
                    let Ok(b) = n.Notification().and_then(|x| x.Visual()).and_then(|v| v.GetBinding(&KnownNotificationBindings::ToastGeneric().unwrap())) else { continue };
                    let texts: Vec<String> = b.GetTextElements().map(|t| t.into_iter().filter_map(|e| e.Text().ok()).map(|h| h.to_string()).collect()).unwrap_or_default();
                    log::info!("discord toast: {} text field(s)", texts.len());
                    let (Some(title), body) = (texts.first().cloned(), texts.get(1..).map(|r| r.join(" ")).unwrap_or_default()) else { continue };
                    let ts = n.CreationTime().map(|t| t.UniversalTime / 10_000_000 - 11_644_473_600).unwrap_or(0);
                    match message(&title, body, id, String::new()) {
                        Some(m) => { seen.push((m, ts)); changed = true; }
                        None => log::debug!("skipped server message"),
                    }
                }
                let summary = if apps.is_empty() { "none".to_string() } else { apps.iter().map(|(k, v)| format!("{k} ×{v}")).collect::<Vec<_>>().join(", ") };
                let diag = format!("Windows notification list: {summary}. DMs remembered: {}.", seen.len());
                { let mut d = DIAG.lock().unwrap(); if *d != diag { log::info!("{diag}"); *d = diag; } }
                if changed {
                    seen.sort_by(|a, b| b.1.cmp(&a.1).then(b.0.id.cmp(&a.0.id)));
                    seen.truncate(50);
                }
            }
            Err(e) => *DIAG.lock().unwrap() = format!("Couldn't read the notification list: {e}"),
        }
        let v: Vec<DmMessage> = seen.iter().map(|(m, ts)| DmMessage { at: ago(*ts), ..m.clone() }).collect();
        queue_media(&v, &media);
        { let mut o = out.lock().unwrap(); if *o != v { *o = v; } }
        std::thread::sleep(std::time::Duration::from_secs(1));
    }
}

#[cfg(windows)]
fn ago(unix: i64) -> String {
    let now = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs() as i64).unwrap_or(unix);
    let m = (now - unix).max(0) / 60;
    if m < 1 { "now".into() } else if m < 60 { format!("{m}m") } else if m < 1440 { format!("{}h", m / 60) } else { format!("{}d", m / 1440) }
}

#[cfg(not(windows))]
fn run(out: Arc<Mutex<Vec<DmMessage>>>, status: Arc<Mutex<Status>>, media: MediaMap) {
    if std::env::var("QOL_DEMO").is_ok() {
        *out.lock().unwrap() = [
            message("kai (Late Night Ranked Squad)", "this clutch lol https://media.tenor.com/demo/clip.gif".into(), 3, "now".into()),
            message("friend", "you on tonight?".into(), 2, "2m".into()),
            message("duo partner", "queue up when ready".into(), 1, "9m".into()),
        ].into_iter().flatten().collect();
        // procedural 12-frame "gif" so the Linux test build shows image layout + animation
        let frames = (0..12).map(|f| {
            let (w, h) = (200usize, 112usize);
            let px = (0..w * h).map(|i| { let (x, y) = (i % w, i / w); let on = ((x + f * 6) / 20 + y / 20) % 2 == 0;
                if on { eframe::egui::Color32::from_rgb(88, 101, 242) } else { eframe::egui::Color32::from_rgb(30, 32, 40) } }).collect();
            (eframe::egui::ColorImage { size: [w, h], pixels: px }, 0.08)
        }).collect();
        media.lock().unwrap().insert("https://media.tenor.com/demo/clip.gif".into(), Media::Ready(frames));
        *status.lock().unwrap() = Status::Ok;
    } else {
        *status.lock().unwrap() = Status::Unsupported;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn titles() {
        assert_eq!(parse_title("bestfriend"), Some(("bestfriend".into(), None)));
        assert_eq!(parse_title("kai (Late Night Squad)"), Some(("kai".into(), Some("Late Night Squad".into()))));
        assert_eq!(parse_title("bob (#general, My Server)"), None);
        assert_eq!(parse_title("#announcements"), None);
        assert_eq!(parse_title("Shadowguy (\u{2068}#⚔ find-a-team\u{2069}, Team Finder)"), None);
        assert_eq!(parse_title("Jincov (🔔#veltrix-updates, XIM)"), None);
    }
    #[test]
    fn media_and_initials() {
        assert_eq!(find_media_url("look https://cdn.discordapp.com/attachments/1/2/a.png?ex=1"), Some("https://cdn.discordapp.com/attachments/1/2/a.png?ex=1".into()));
        assert_eq!(find_media_url("no link here"), None);
        assert_eq!(initials("Late Night Ranked Squad"), "LNR");
        assert_eq!(initials("the boys"), "TB");
    }
}
