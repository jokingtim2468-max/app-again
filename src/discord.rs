//! Recent Discord DMs, read from the OS notification feed (no tokens, no selfbot, ToS-safe).
//! Windows: UserNotificationListener reads Discord's toasts. Server pings are filtered out:
//! Discord titles server messages "Name (#channel, Server)", DMs are just "Name".
use std::sync::{Arc, Mutex};

#[derive(Clone, Debug, PartialEq)]
pub struct DmMessage { pub author: String, pub text: String, pub id: u32, pub at: String }

#[derive(Clone, Debug, Default)]
pub enum Status { #[default] Starting, Ok, Denied(String), Unsupported }

pub struct DiscordService { pub messages: Arc<Mutex<Vec<DmMessage>>>, pub status: Arc<Mutex<Status>> }

pub fn is_dm_title(title: &str) -> bool {
    let t = title.trim();
    !(t.contains("(#") || t.contains(", #") || t.starts_with('#') || (t.ends_with(')') && t.contains(", ")))
}

impl DiscordService {
    pub fn start() -> Self {
        let messages = Arc::new(Mutex::new(Vec::new()));
        let status = Arc::new(Mutex::new(Status::Starting));
        let (m, s) = (messages.clone(), status.clone());
        std::thread::Builder::new().name("discord".into()).spawn(move || run(m, s)).expect("spawn discord thread");
        Self { messages, status }
    }
}

#[cfg(windows)]
fn run(out: Arc<Mutex<Vec<DmMessage>>>, status: Arc<Mutex<Status>>) {
    use windows::UI::Notifications::{KnownNotificationBindings, NotificationKinds};
    use windows::UI::Notifications::Management::{UserNotificationListener, UserNotificationListenerAccessStatus as A};
    let listener = match UserNotificationListener::Current() { Ok(l) => l, Err(e) => { log::error!("notification listener: {e}"); *status.lock().unwrap() = Status::Denied(e.to_string()); return } };
    match listener.RequestAccessAsync().and_then(|o| o.get()) {
        Ok(A::Allowed) => { log::info!("notification access granted"); *status.lock().unwrap() = Status::Ok }
        Ok(a) => { log::warn!("notification access: {a:?}"); *status.lock().unwrap() = Status::Denied("Allow notification access in Settings > Privacy > Notifications".into()); return }
        Err(e) => { log::warn!("notification access error: {e}"); *status.lock().unwrap() = Status::Denied(e.to_string()); return }
    }
    loop {
        if let Ok(list) = listener.GetNotificationsAsync(NotificationKinds::Toast).and_then(|o| o.get()) {
            let mut v = Vec::new();
            for n in list {
                let name = n.AppInfo().and_then(|a| a.DisplayInfo()).and_then(|d| d.DisplayName()).map(|h| h.to_string()).unwrap_or_default();
                if !name.to_lowercase().contains("discord") { continue; }
                let Ok(b) = n.Notification().and_then(|x| x.Visual()).and_then(|v| v.GetBinding(&KnownNotificationBindings::ToastGeneric().unwrap())) else { continue };
                let texts: Vec<String> = b.GetTextElements().map(|t| t.into_iter().filter_map(|e| e.Text().ok()).map(|h| h.to_string()).collect()).unwrap_or_default();
                let (Some(author), body) = (texts.first().cloned(), texts.get(1..).map(|r| r.join(" ")).unwrap_or_default()) else { continue };
                if !is_dm_title(&author) { continue; }
                let at = n.CreationTime().map(|t| format_time(t.UniversalTime)).unwrap_or_default();
                v.push(DmMessage { author, text: body, id: n.Id().unwrap_or(0), at });
            }
            v.sort_by(|a, b| b.id.cmp(&a.id));
            let mut o = out.lock().unwrap();
            if *o != v { log::debug!("discord DMs: {}", v.len()); *o = v; }
        }
        std::thread::sleep(std::time::Duration::from_secs(2));
    }
}

#[cfg(windows)]
fn format_time(ticks: i64) -> String {
    let unix = ticks / 10_000_000 - 11_644_473_600;
    let now = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs() as i64).unwrap_or(unix);
    let m = (now - unix).max(0) / 60;
    if m < 1 { "now".into() } else if m < 60 { format!("{m}m") } else { format!("{}h", m / 60) }
}

#[cfg(not(windows))]
fn run(out: Arc<Mutex<Vec<DmMessage>>>, status: Arc<Mutex<Status>>) {
    if std::env::var("QOL_DEMO").is_ok() {
        *out.lock().unwrap() = vec![
            DmMessage { author: "friend".into(), text: "you on tonight?".into(), id: 2, at: "2m".into() },
            DmMessage { author: "duo partner".into(), text: "queue up when ready".into(), id: 1, at: "9m".into() },
        ];
        *status.lock().unwrap() = Status::Ok;
    } else {
        *status.lock().unwrap() = Status::Unsupported;
    }
}

#[cfg(test)]
mod tests {
    use super::is_dm_title;
    #[test]
    fn filters_server_pings() {
        assert!(is_dm_title("bestfriend"));
        assert!(!is_dm_title("bob (#general, My Server)"));
        assert!(!is_dm_title("#announcements"));
    }
}
