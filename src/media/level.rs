//! Live loudness of the music app only (not the game), for the equalizer bars.
//! Windows: per-app audio session peak meter. Envelope: fast attack (~45 ms), slow release
//! (~300 ms), plus a short history so each bar trails the previous one ("proper delay").
use std::sync::Mutex;

/// Newest first, ~33 ms apart. Empty = no live data (bars fall back to animation).
pub static HISTORY: Mutex<Vec<f32>> = Mutex::new(Vec::new());
/// Friendly source name of what's playing ("Spotify", "SoundCloud", ...).
pub static SOURCE: Mutex<String> = Mutex::new(String::new());
/// 0.1 (calm) .. 1.0 (jumpy). Set from config.
pub static SENSITIVITY: Mutex<f32> = Mutex::new(0.45);

/// Level for bar `i` of `n` (0..1), or None when there's no live meter.
pub fn bar(i: usize, playing: bool) -> Option<f32> {
    let h = HISTORY.lock().ok()?;
    if h.is_empty() { return None; }
    if !playing { return Some(0.06); }
    let v = *h.get(i * 2).or(h.last())?; // 66 ms step between bars
    Some(v.clamp(0.0, 1.0))
}

pub fn exe_names(source: &str) -> &'static [&'static str] {
    match source {
        "Spotify" => &["spotify.exe"],
        "Apple Music" => &["applemusic.exe", "itunes.exe", "amplibraryagent.exe"],
        "SoundCloud" | "Browser" => &["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "opera_gx.exe", "vivaldi.exe", "soundcloud.exe"],
        "Tidal" => &["tidal.exe"],
        "Deezer" => &["deezer.exe"],
        "YouTube Music" => &["youtube music.exe", "ytmdesktop.exe"],
        "Amazon Music" => &["amazon music.exe"],
        "foobar2000" => &["foobar2000.exe"],
        "AIMP" => &["aimp.exe"],
        "VLC" => &["vlc.exe"],
        _ => &[],
    }
}

#[cfg(windows)]
pub fn start() {
    std::thread::Builder::new().name("audio-level".into()).spawn(|| {
        if let Err(e) = unsafe { run() } { log::warn!("audio meter unavailable: {e}"); }
    }).ok();
}
#[cfg(not(windows))]
pub fn start() {}

#[cfg(windows)]
unsafe fn run() -> windows::core::Result<()> {
    use std::collections::HashMap;
    use windows::core::Interface;
    use windows::Win32::Media::Audio::*;
    use windows::Win32::Media::Audio::Endpoints::IAudioMeterInformation;
    use windows::Win32::System::Com::*;
    use windows::Win32::System::Threading::*;
    CoInitializeEx(None, COINIT_MULTITHREADED).ok()?;
    let en: IMMDeviceEnumerator = CoCreateInstance(&MMDeviceEnumerator, None, CLSCTX_ALL)?;
    let mut names: HashMap<u32, String> = HashMap::new();
    let mut meters: Vec<IAudioMeterInformation> = Vec::new();
    let (mut env, mut tick) = (0.0f32, 0u32);
    let dt = 1.0 / 30.0;
    loop {
        if tick % 30 == 0 {
            // re-match sessions once a second (device or player may change)
            meters.clear();
            let want = exe_names(&SOURCE.lock().unwrap().clone());
            if let Ok(dev) = en.GetDefaultAudioEndpoint(eRender, eMultimedia) {
                if let Ok(mgr) = dev.Activate::<IAudioSessionManager2>(CLSCTX_ALL, None) {
                    if let Ok(list) = mgr.GetSessionEnumerator() {
                        for i in 0..list.GetCount().unwrap_or(0) {
                            let Ok(ctl) = list.GetSession(i) else { continue };
                            let Ok(c2) = ctl.cast::<IAudioSessionControl2>() else { continue };
                            let pid = c2.GetProcessId().unwrap_or(0);
                            let name = names.entry(pid).or_insert_with(|| exe_name(pid)).clone();
                            if want.iter().any(|w| name.eq_ignore_ascii_case(w)) {
                                if let Ok(m) = ctl.cast::<IAudioMeterInformation>() { meters.push(m); }
                            }
                        }
                    }
                }
            }
        }
        tick = tick.wrapping_add(1);
        let peak = meters.iter().filter_map(|m| m.GetPeakValue().ok()).fold(0.0f32, f32::max);
        // perceptual curve, then attack/release envelope
        // sensitivity scales gain and curve; calmer = less gain, more linear, slower attack
        let sens = SENSITIVITY.lock().map(|s| *s).unwrap_or(0.45).clamp(0.1, 1.0);
        let target = (peak * (0.35 + 0.9 * sens)).clamp(0.0, 1.0).powf(1.25 - 0.6 * sens);
        let attack = 0.12 - 0.08 * sens; // 0.11 s calm .. 0.04 s jumpy
        let coef = if target > env { 1.0 - (-dt / attack).exp() } else { 1.0 - (-dt / 0.40f32).exp() };
        env += (target - env) * coef;
        {
            let mut h = HISTORY.lock().unwrap();
            if meters.is_empty() { h.clear(); } else { h.insert(0, env); h.truncate(16); }
        }
        std::thread::sleep(std::time::Duration::from_millis(33));
    }

    unsafe fn exe_name(pid: u32) -> String {
        let Ok(h) = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, false, pid) else { return String::new() };
        let mut buf = [0u16; 512];
        let mut len = buf.len() as u32;
        let ok = QueryFullProcessImageNameW(h, PROCESS_NAME_WIN32, windows::core::PWSTR(buf.as_mut_ptr()), &mut len).is_ok();
        let _ = windows::Win32::Foundation::CloseHandle(h);
        if !ok { return String::new(); }
        let path = String::from_utf16_lossy(&buf[..len as usize]);
        path.rsplit('\\').next().unwrap_or("").to_lowercase()
    }
}
