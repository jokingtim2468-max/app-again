//! Reads a recorded video with ffmpeg and finds the result banners in a chosen area.

use crate::recog::{self, Detector, Fingerprint};
use crate::util::{self, log};
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::{Arc, Mutex};

/// Frames per second of video that are checked. Banners stay up for seconds, so 3 is enough
/// (three steady frames = one second) and keeps long recordings fast.
pub const SCAN_FPS: f64 = 3.0;

pub struct Found {
    pub fp: Fingerprint,
    pub thumb: (usize, usize, Vec<u8>),
    /// Seconds into the video.
    pub at: f64,
}

#[derive(Clone, Debug, PartialEq)]
pub enum Status {
    Idle,
    Downloading(f32),
    Scanning(f32),
    Done { banners: usize, secs: f64 },
    Failed(String),
}

pub struct Job {
    pub status: Status,
    pub found: Vec<Found>,
    pub cancel: bool,
}

impl Default for Job {
    fn default() -> Self {
        Job { status: Status::Idle, found: Vec::new(), cancel: false }
    }
}

fn hide_window(cmd: &mut Command) -> &mut Command {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000);
    }
    cmd
}

fn exe(name: &str) -> String {
    if cfg!(windows) { format!("{name}.exe") } else { name.to_string() }
}

fn local_ffmpeg() -> PathBuf {
    util::data_dir().join("ffmpeg").join(exe("ffmpeg"))
}

/// ffmpeg from the app's own folder, else from PATH.
pub fn ffmpeg() -> Option<PathBuf> {
    let local = local_ffmpeg();
    if local.exists() {
        return Some(local);
    }
    let ok = hide_window(Command::new("ffmpeg").arg("-version")).stdout(Stdio::null()).stderr(Stdio::null()).status().is_ok_and(|s| s.success());
    ok.then(|| PathBuf::from("ffmpeg"))
}

pub fn download_url() -> Option<&'static str> {
    if cfg!(windows) {
        Some("https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip")
    } else if cfg!(target_os = "macos") {
        Some("https://evermeet.cx/ffmpeg/getrelease/zip")
    } else {
        None
    }
}

fn find_file(dir: &Path, name: &str) -> Option<PathBuf> {
    for e in std::fs::read_dir(dir).ok()?.flatten() {
        let p = e.path();
        if p.is_dir() {
            if let Some(f) = find_file(&p, name) {
                return Some(f);
            }
        } else if p.file_name().is_some_and(|n| n == name) {
            return Some(p);
        }
    }
    None
}

/// Download a static ffmpeg build into the app's data folder (Windows and macOS).
pub fn download_ffmpeg(job: Arc<Mutex<Job>>, ctx: eframe::egui::Context) {
    let Some(url) = download_url() else {
        job.lock().unwrap().status = Status::Failed("Install ffmpeg with your package manager (for example: sudo apt install ffmpeg), then try again.".into());
        return;
    };
    job.lock().unwrap().status = Status::Downloading(0.0);
    std::thread::spawn(move || {
        log(&format!("Downloading ffmpeg from {url}"));
        let res = (|| -> Result<(), String> {
            let mut resp = ureq::get(url).call().map_err(|e| e.to_string())?;
            let total: f32 = resp.headers().get("content-length").and_then(|v| v.to_str().ok()?.parse().ok()).unwrap_or(0.0);
            let tmp = std::env::temp_dir().join("roulette-tracker-ffmpeg");
            let _ = std::fs::remove_dir_all(&tmp);
            std::fs::create_dir_all(&tmp).map_err(|e| e.to_string())?;
            let zip = tmp.join("ffmpeg.zip");
            let mut f = std::fs::File::create(&zip).map_err(|e| e.to_string())?;
            let mut r = resp.body_mut().with_config().limit(400 * 1024 * 1024).reader();
            let (mut buf, mut done) = (vec![0u8; 256 * 1024], 0f32);
            loop {
                let n = r.read(&mut buf).map_err(|e| e.to_string())?;
                if n == 0 {
                    break;
                }
                std::io::Write::write_all(&mut f, &buf[..n]).map_err(|e| e.to_string())?;
                done += n as f32;
                if total > 0.0 {
                    job.lock().unwrap().status = Status::Downloading(done / total);
                    ctx.request_repaint();
                }
            }
            drop(f);
            let out = tmp.join("x");
            std::fs::create_dir_all(&out).map_err(|e| e.to_string())?;
            let ok = if cfg!(target_os = "macos") {
                Command::new("ditto").args(["-x", "-k"]).arg(&zip).arg(&out).status()
            } else {
                hide_window(Command::new("tar").arg("-xf").arg(&zip).arg("-C").arg(&out)).status()
            }
            .map_err(|e| e.to_string())?;
            if !ok.success() {
                return Err("could not unpack the download".into());
            }
            let bin = find_file(&out, &exe("ffmpeg")).ok_or("ffmpeg was not in the download")?;
            let dest = local_ffmpeg();
            std::fs::create_dir_all(dest.parent().unwrap()).map_err(|e| e.to_string())?;
            std::fs::copy(&bin, &dest).map_err(|e| e.to_string())?;
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                let _ = std::fs::set_permissions(&dest, std::fs::Permissions::from_mode(0o755));
            }
            let _ = std::fs::remove_dir_all(&tmp);
            Ok(())
        })();
        let mut j = job.lock().unwrap();
        j.status = match res {
            Ok(()) => {
                log("ffmpeg installed");
                Status::Idle
            }
            Err(e) => {
                log(&format!("ERROR ffmpeg download: {e}"));
                Status::Failed(format!("Could not download ffmpeg ({e}). Check your internet connection and try again."))
            }
        };
        ctx.request_repaint();
    });
}

/// Video length in seconds and frame size, read from ffmpeg's description of the file.
pub fn probe(path: &Path) -> Result<(f64, u32, u32), String> {
    if !path.is_file() {
        return Err(format!("No file at {}. Check the path and try again.", path.display()));
    }
    let ff = ffmpeg().ok_or("ffmpeg is not installed")?;
    let out = hide_window(Command::new(ff).arg("-hide_banner").arg("-i").arg(path)).output().map_err(|e| e.to_string())?;
    let text = String::from_utf8_lossy(&out.stderr);
    parse_probe(&text).ok_or_else(|| "This file does not look like a video ffmpeg can read.".into())
}

pub fn parse_probe(text: &str) -> Option<(f64, u32, u32)> {
    let d = text.split("Duration: ").nth(1)?.split(',').next()?;
    let mut parts = d.trim().split(':').map(|p| p.parse::<f64>().ok());
    let secs = parts.next()?? * 3600.0 + parts.next()?? * 60.0 + parts.next()??;
    let video = text.lines().find(|l| l.contains("Video:"))?;
    let (w, h) = video
        .split([',', ' ', '['])
        .filter_map(|t| {
            let (a, b) = t.split_once('x')?;
            Some((a.parse::<u32>().ok()?, b.parse::<u32>().ok()?))
        })
        .find(|(w, h)| *w >= 16 && *h >= 16)?;
    Some((secs, w, h))
}

/// One RGBA frame at `t` seconds, at the video's own size.
pub fn frame_at(path: &Path, t: f64, w: u32, h: u32) -> Result<Vec<u8>, String> {
    let ff = ffmpeg().ok_or("ffmpeg is not installed")?;
    let out = hide_window(
        Command::new(ff)
            .args(["-hide_banner", "-loglevel", "error", "-ss", &format!("{t:.2}"), "-i"])
            .arg(path)
            .args(["-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-"]),
    )
    .output()
    .map_err(|e| e.to_string())?;
    let need = (w * h * 4) as usize;
    if out.stdout.len() < need {
        return Err("Could not read a frame from the video.".into());
    }
    Ok(out.stdout[..need].to_vec())
}

/// Seconds each chunk reads past its end, so a banner on a chunk boundary is seen whole.
const OVERLAP: f64 = 8.0;

/// How many chunks to scan at the same time: one per CPU core, at most 8.
fn workers() -> usize {
    std::thread::available_parallelism().map(|n| n.get()).unwrap_or(2).clamp(1, 8)
}

/// Scan `[start, start + len)` of the video, returning banners with times from the video start.
fn scan_chunk(path: &Path, region: util::Region, start: f64, len: f64, job: &Arc<Mutex<Job>>, progress: &Arc<Mutex<Vec<f64>>>, idx: usize) -> Result<Vec<Found>, String> {
    let ff = ffmpeg().ok_or("ffmpeg is not installed")?;
    let (w, h) = (region.w as usize, region.h as usize);
    let mut child = hide_window(
        Command::new(ff)
            .args(["-hide_banner", "-loglevel", "error", "-hwaccel", "auto", "-ss", &format!("{start:.3}"), "-t", &format!("{len:.3}"), "-i"])
            .arg(path)
            .args(["-vf", &format!("fps={SCAN_FPS},crop={}:{}:{}:{}", region.w, region.h, region.x, region.y), "-an", "-f", "rawvideo", "-pix_fmt", "rgba", "-"]),
    )
    .stdout(Stdio::piped())
    .stderr(Stdio::null())
    .spawn()
    .map_err(|e| e.to_string())?;
    let mut out = child.stdout.take().ok_or("no video output")?;
    let mut buf = vec![0u8; w * h * 4];
    let (mut det, mut i, mut found) = (Detector::default(), 0usize, Vec::new());
    while out.read_exact(&mut buf).is_ok() {
        let t = start + i as f64 / SCAN_FPS;
        i += 1;
        if let Some(fp) = det.feed(recog::fingerprint(&buf, w, h)) {
            if recog::looks_like_result(&buf, w, h) {
                found.push(Found { fp, thumb: (w, h, buf.clone()), at: t });
            }
        }
        if i % 15 == 0 {
            progress.lock().unwrap()[idx] = i as f64 / SCAN_FPS;
            if job.lock().unwrap().cancel {
                let _ = child.kill();
                return Err("Stopped.".into());
            }
        }
    }
    let _ = child.wait();
    progress.lock().unwrap()[idx] = len;
    Ok(found)
}

/// Merge chunk results in time order, dropping the copy a neighbouring chunk saw in the overlap.
fn merge(mut all: Vec<Found>) -> Vec<Found> {
    all.sort_by(|a, b| a.at.total_cmp(&b.at));
    let mut out: Vec<Found> = Vec::new();
    for f in all {
        // The same banner seen by two chunks lands within a moment, with the same digits; real
        // consecutive results are seconds apart and may look alike overall, so they are kept.
        let dup = out.iter().rev().take_while(|p| f.at - p.at < 1.0).any(|p| recog::digit_distance(&p.fp, &f.fp) < recog::DIGIT_MATCH || recog::distance(&p.fp, &f.fp) < 0.05);
        if !dup {
            out.push(f);
        }
    }
    out
}

/// Scan the whole video's `region` for result banners: the video is split into chunks that are
/// read at the same time (one per CPU core), using the graphics card to decode where possible.
pub fn scan(path: PathBuf, region: util::Region, duration: f64, job: Arc<Mutex<Job>>, ctx: eframe::egui::Context) {
    {
        let mut j = job.lock().unwrap();
        j.status = Status::Scanning(0.0);
        j.found.clear();
        j.cancel = false;
    }
    std::thread::spawn(move || {
        let n = if duration > 120.0 { workers() } else { 1 };
        let chunk = duration / n as f64;
        log(&format!("Scanning video {} area {region:?} with {n} parallel chunks", path.display()));
        let started = std::time::Instant::now();
        let progress = Arc::new(Mutex::new(vec![0f64; n]));
        let handles: Vec<_> = (0..n)
            .map(|k| {
                let (path, job, progress) = (path.clone(), job.clone(), progress.clone());
                let start = k as f64 * chunk;
                let len = if k + 1 == n { duration - start + 1.0 } else { chunk + OVERLAP };
                std::thread::spawn(move || scan_chunk(&path, region, start, len, &job, &progress, k))
            })
            .collect();
        // Report progress while the chunks run.
        while !handles.iter().all(|h| h.is_finished()) {
            std::thread::sleep(std::time::Duration::from_millis(250));
            let done: f64 = progress.lock().unwrap().iter().sum();
            job.lock().unwrap().status = Status::Scanning((done / (duration + OVERLAP * (n - 1) as f64).max(0.1)).min(1.0) as f32);
            ctx.request_repaint();
        }
        let mut all = Vec::new();
        let mut err = None;
        for h in handles {
            match h.join().unwrap_or_else(|_| Err("a scan worker crashed".into())) {
                Ok(f) => all.extend(f),
                Err(e) => err = Some(e),
            }
        }
        let mut j = job.lock().unwrap();
        j.status = match err {
            Some(e) => {
                log(&format!("Video scan stopped: {e}"));
                Status::Failed(e)
            }
            None => {
                let found = merge(all);
                let banners = found.len();
                j.found = found;
                log(&format!("Video scan finished: {banners} result banners in {duration:.0}s of video, took {:.1}s", started.elapsed().as_secs_f64()));
                Status::Done { banners, secs: duration }
            }
        };
        ctx.request_repaint();
    });
}

/// Folders where screen recordings usually end up: Xbox Game Bar (Videos\\Captures), Snipping Tool
/// (Videos\\Screen Recordings), plain Videos, and the same under OneDrive; Movies/Desktop elsewhere.
pub fn capture_dirs() -> Vec<PathBuf> {
    let home = std::env::var_os("USERPROFILE").or_else(|| std::env::var_os("HOME")).map(PathBuf::from).unwrap_or_default();
    let mut roots = vec![home.join("Videos"), home.join("Movies"), home.join("Desktop")];
    for od in ["OneDrive", "OneDriveConsumer", "OneDriveCommercial"] {
        if let Some(p) = std::env::var_os(od) {
            roots.push(PathBuf::from(p).join("Videos"));
        }
    }
    roots.push(home.join("OneDrive").join("Videos"));
    let mut dirs = Vec::new();
    for r in roots {
        for sub in ["Captures", "Screen Recordings", "Screen recordings", ""] {
            let d = if sub.is_empty() { r.clone() } else { r.join(sub) };
            if d.is_dir() && !dirs.contains(&d) {
                dirs.push(d);
            }
        }
    }
    dirs
}

pub struct Recording {
    pub path: PathBuf,
    pub bytes: u64,
    pub modified: std::time::SystemTime,
}

/// Newest video files in the capture folders, newest first.
pub fn recent_videos(limit: usize) -> Vec<Recording> {
    let mut found: Vec<Recording> = Vec::new();
    for d in capture_dirs() {
        let Ok(rd) = std::fs::read_dir(&d) else { continue };
        for e in rd.flatten() {
            let p = e.path();
            let video = p.extension().and_then(|x| x.to_str()).is_some_and(|x| matches!(x.to_ascii_lowercase().as_str(), "mp4" | "mkv" | "mov" | "webm" | "avi"));
            if !video || found.iter().any(|f| f.path == p) {
                continue;
            }
            if let Ok(m) = e.metadata() {
                found.push(Recording { path: p, bytes: m.len(), modified: m.modified().unwrap_or(std::time::UNIX_EPOCH) });
            }
        }
    }
    found.sort_by(|a, b| b.modified.cmp(&a.modified));
    found.truncate(limit);
    found
}

/// The default watch area: the top middle of the frame, where Rob Run shows the result.
pub fn top_middle(w: u32, h: u32) -> util::Region {
    let side = ((h as f32 * 0.20) as u32).clamp(8, w);
    util::Region { x: (w - side) / 2, y: (h as f32 * 0.02) as u32, w: side, h: side }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_ffmpeg_description() {
        let t = "Input #0, mov,mp4\n  Duration: 01:02:03.50, start: 0.000000, bitrate: 900 kb/s\n  Stream #0:0[0x1](und): Video: h264 (High) (avc1 / 0x31637661), yuv420p(tv, bt709, progressive), 1920x1080 [SAR 1:1 DAR 16:9], 30 fps\n";
        assert_eq!(parse_probe(t), Some((3723.5, 1920, 1080)));
        assert_eq!(parse_probe("garbage"), None);
    }

    #[test]
    fn finds_recordings_in_capture_folders_newest_first() {
        let home = std::env::temp_dir().join(format!("rt_caps_{}", std::process::id()));
        let caps = home.join("Videos").join("Captures");
        std::fs::create_dir_all(&caps).unwrap();
        std::fs::write(caps.join("old.mp4"), b"a").unwrap();
        std::thread::sleep(std::time::Duration::from_millis(20));
        std::fs::write(caps.join("Rob Run 2026-12-01.mp4"), b"bb").unwrap();
        std::fs::write(caps.join("notes.txt"), b"x").unwrap();
        let (u, h) = (std::env::var_os("USERPROFILE"), std::env::var_os("HOME"));
        std::env::remove_var("USERPROFILE");
        std::env::set_var("HOME", &home);
        let v = recent_videos(10);
        match h {
            Some(h) => std::env::set_var("HOME", h),
            None => std::env::remove_var("HOME"),
        }
        if let Some(u) = u {
            std::env::set_var("USERPROFILE", u);
        }
        let names: Vec<String> = v.iter().map(|r| r.path.file_name().unwrap().to_string_lossy().into_owned()).collect();
        assert_eq!(names, vec!["Rob Run 2026-12-01.mp4", "old.mp4"]);
        let _ = std::fs::remove_dir_all(home);
    }

    #[test]
    fn merge_drops_overlap_copies_but_keeps_close_results() {
        let fp = |n: f32| {
            let mut v = vec![0f32; 300];
            v[0] = n;
            v
        };
        let f = |at: f64, n: f32| Found { fp: fp(n), thumb: (0, 0, vec![]), at };
        let out = merge(vec![f(10.0, 1.0), f(10.3, 1.0), f(17.0, 1.0), f(24.0, 2.0)]);
        let times: Vec<f64> = out.iter().map(|f| f.at).collect();
        assert_eq!(times, vec![10.0, 17.0, 24.0]);
    }

    #[test]
    fn top_middle_is_centred_near_the_top() {
        let r = top_middle(1920, 1080);
        assert!((r.x + r.w / 2).abs_diff(960) <= 1);
        assert!(r.y < 50 && r.h > 100);
    }
}
