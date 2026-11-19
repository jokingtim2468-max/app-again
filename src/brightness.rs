//! Brightness section: brightens dark scenes while the game is in focus.
//!
//! Calibration:
//!   1. baseline.json  - the monitors' current gamma settings (what "normal" means)
//!   2. darkest.json / brightest.json - the darkest and brightest scene brightness seen
//!      while playing for a minute.
//! Running: the average brightness of the game window is measured a few times a second.
//! At or below "darkest" the full boost (the slider) is used; at or above "brightest" the
//! baseline is restored exactly; in between it blends smoothly.
//! It only changes the monitor's gamma curve (like the GPU control panel) - never the game.
use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use serde::{Deserialize, Serialize};

use crate::engine::Engine;
use crate::paths::brightness_dir;
use crate::{lerror, linfo, lwarn};

/// A monitor's gamma state as read from the OS.
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub enum Curve {
    /// Windows/macOS: 256-entry red, green, blue tables (0..1)
    Table { r: Vec<f32>, g: Vec<f32>, b: Vec<f32> },
    /// Linux/xrandr: per-channel gamma and brightness
    X { gamma: [f32; 3], brightness: f32 },
}

/// How much to brighten: gamma > 1 lifts mid-tones, lift raises the blacks.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Look {
    pub gamma: f32,
    pub lift: f32,
    /// 0 = none; S-curve strength from the Color tab
    pub contrast: f32,
    /// per-channel multiplier (warm / cool tone)
    pub gain: [f32; 3],
}

impl Look {
    pub const NONE: Look = Look { gamma: 1.0, lift: 0.0, contrast: 0.0, gain: [1.0; 3] };
    /// The full boost for a slider value 0..1.
    pub fn boost(strength: f32) -> Look {
        let s = strength.clamp(0.0, 1.0);
        Look { gamma: 1.0 + 1.2 * s, lift: 0.10 * s, ..Look::NONE }
    }
    /// `level` 0 = none, 1 = full boost.
    pub fn blend(strength: f32, level: f32) -> Look {
        let full = Look::boost(strength);
        let l = level.clamp(0.0, 1.0);
        Look { gamma: 1.0 + (full.gamma - 1.0) * l, lift: full.lift * l, ..Look::NONE }
    }

    /// The brightness boost combined with a Color-tab grade.
    pub fn with_grade(self, g: &crate::color::Grade) -> Look {
        Look { gamma: self.gamma * g.gamma, lift: (self.lift + g.lift).min(0.2), contrast: g.contrast, gain: g.gain }
    }
}

/// Applies a look on top of a baseline table (keeps the user's own calibration).
#[cfg_attr(not(windows), allow(dead_code))]
pub fn transform_table(base: &[f32], look: Look, channel: usize) -> Vec<f32> {
    let n = base.len().max(2);
    (0..base.len())
        .map(|i| {
            let x = i as f32 / (n - 1) as f32;
            let s = x * x * (3.0 - 2.0 * x); // S-curve for contrast
            let x = x + (s - x) * look.contrast;
            let y = look.lift + (1.0 - look.lift) * x.powf(1.0 / look.gamma);
            let y = y * look.gain[channel.min(2)];
            let pos = y.clamp(0.0, 1.0) * (n - 1) as f32;
            let (lo, frac) = (pos.floor() as usize, pos.fract());
            let hi = (lo + 1).min(n - 1);
            base[lo] + (base[hi] - base[lo]) * frac
        })
        .collect()
}

/// Boost level for a scene brightness, given the calibrated darkest and brightest values.
pub fn level_for(luma: f32, darkest: f32, brightest: f32) -> f32 {
    if brightest <= darkest + 0.01 {
        return if luma <= darkest { 1.0 } else { 0.0 };
    }
    let t = ((brightest - luma) / (brightest - darkest)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t) // smoothstep: gentle near both ends
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct Extreme {
    pub luma: f32,
    pub recorded: String,
}

// ---------------------------------------------------------------- files
fn file(name: &str) -> PathBuf {
    brightness_dir().join(name)
}

fn save<T: Serialize>(name: &str, v: &T) {
    let res = serde_json::to_string_pretty(v).map_err(|e| e.to_string()).and_then(|s| std::fs::write(file(name), s).map_err(|e| e.to_string()));
    if let Err(e) = res {
        lerror!("Could not save {name}: {e}");
    }
}

fn load<T: for<'de> Deserialize<'de>>(name: &str) -> Option<T> {
    serde_json::from_str(&std::fs::read_to_string(file(name)).ok()?).ok()
}

// ---------------------------------------------------------------- platform: gamma + capture
#[cfg(windows)]
mod os {
    use super::{transform_table, Curve, Look};
    use std::ffi::c_void;

    #[repr(C)]
    struct Rect { l: i32, t: i32, r: i32, b: i32 }
    #[repr(C)]
    #[allow(non_snake_case)]
    struct BitmapInfo {
        biSize: u32, biWidth: i32, biHeight: i32, biPlanes: u16, biBitCount: u16, biCompression: u32,
        biSizeImage: u32, biXPelsPerMeter: i32, biYPelsPerMeter: i32, biClrUsed: u32, biClrImportant: u32, colors: [u32; 4],
    }
    #[link(name = "gdi32")]
    extern "system" {
        fn CreateDCW(driver: *const u16, device: *const u16, port: *const u16, dm: *const c_void) -> isize;
        fn DeleteDC(hdc: isize) -> i32;
        fn GetDeviceGammaRamp(hdc: isize, ramp: *mut c_void) -> i32;
        fn SetDeviceGammaRamp(hdc: isize, ramp: *const c_void) -> i32;
        fn CreateCompatibleDC(hdc: isize) -> isize;
        fn CreateCompatibleBitmap(hdc: isize, w: i32, h: i32) -> isize;
        fn SelectObject(hdc: isize, obj: isize) -> isize;
        fn DeleteObject(obj: isize) -> i32;
        fn SetStretchBltMode(hdc: isize, mode: i32) -> i32;
        fn StretchBlt(d: isize, x: i32, y: i32, w: i32, h: i32, s: isize, sx: i32, sy: i32, sw: i32, sh: i32, rop: u32) -> i32;
        fn GetDIBits(hdc: isize, bm: isize, start: u32, lines: u32, bits: *mut c_void, bmi: *mut BitmapInfo, usage: u32) -> i32;
    }
    #[link(name = "user32")]
    extern "system" {
        fn GetDC(hwnd: isize) -> isize;
        fn ReleaseDC(hwnd: isize, hdc: isize) -> i32;
        fn GetForegroundWindow() -> isize;
        fn GetWindowRect(hwnd: isize, r: *mut Rect) -> i32;
        fn GetSystemMetrics(i: i32) -> i32;
    }

    fn wide(s: &str) -> Vec<u16> {
        s.encode_utf16().chain(Some(0)).collect()
    }

    fn with_dc<T>(id: &str, f: impl FnOnce(isize) -> Result<T, String>) -> Result<T, String> {
        let (drv, dev) = (wide("DISPLAY"), wide(id));
        let hdc = unsafe { CreateDCW(drv.as_ptr(), dev.as_ptr(), std::ptr::null(), std::ptr::null()) };
        if hdc == 0 {
            return Err(format!("cannot open {id}"));
        }
        let r = f(hdc);
        unsafe { DeleteDC(hdc) };
        r
    }

    #[derive(Default)]
    pub struct Os;

    impl Os {
        pub fn read(&mut self, id: &str) -> Result<Curve, String> {
            with_dc(id, |hdc| {
                let mut ramp = [0u16; 768];
                if unsafe { GetDeviceGammaRamp(hdc, ramp.as_mut_ptr().cast()) } == 0 {
                    return Err(format!("cannot read the gamma of {id}"));
                }
                let ch = |c: usize| -> Vec<f32> {
                    let t: Vec<f32> = ramp[c * 256..(c + 1) * 256].iter().map(|&v| v as f32 / 65535.0).collect();
                    // A flat or broken table would black out the screen on restore: use linear instead.
                    if t[255] - t[0] < 0.2 || t.windows(2).any(|w| w[1] + 0.02 < w[0]) {
                        (0..256).map(|i| i as f32 / 255.0).collect()
                    } else {
                        t
                    }
                };
                Ok(Curve::Table { r: ch(0), g: ch(1), b: ch(2) })
            })
        }

        pub fn write(&mut self, id: &str, base: &Curve, look: Look) -> Result<(), String> {
            let Curve::Table { r, g, b } = base else { return Err("wrong baseline type".into()) };
            let mut ramp = [0u16; 768];
            for (c, tab) in [r, g, b].into_iter().enumerate() {
                for (i, v) in transform_table(tab, look, c).into_iter().enumerate() {
                    ramp[c * 256 + i] = (v.clamp(0.0, 1.0) * 65535.0).round() as u16;
                }
            }
            with_dc(id, |hdc| {
                if unsafe { SetDeviceGammaRamp(hdc, ramp.as_ptr().cast()) } == 0 {
                    Err("Windows refused this much brightening. Lower the slider, or allow a wider gamma range \
                         (registry: HKLM\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\ICM, GdiIcmGammaRange = 256)."
                        .into())
                } else {
                    Ok(())
                }
            })
        }

        /// Average brightness (0..1) of the focused window, or the main screen.
        pub fn sample(&mut self) -> Option<f32> {
            const W: i32 = 64;
            const H: i32 = 36;
            unsafe {
                let mut r = Rect { l: 0, t: 0, r: GetSystemMetrics(0), b: GetSystemMetrics(1) };
                let fg = GetForegroundWindow();
                if fg != 0 {
                    let mut wr = Rect { l: 0, t: 0, r: 0, b: 0 };
                    if GetWindowRect(fg, &mut wr) != 0 && wr.r - wr.l > 100 && wr.b - wr.t > 100 {
                        r = wr;
                    }
                }
                let screen = GetDC(0);
                if screen == 0 {
                    return None;
                }
                let mem = CreateCompatibleDC(screen);
                let bmp = CreateCompatibleBitmap(screen, W, H);
                let old = SelectObject(mem, bmp);
                SetStretchBltMode(mem, 4); // HALFTONE averages pixels
                let ok = StretchBlt(mem, 0, 0, W, H, screen, r.l, r.t, r.r - r.l, r.b - r.t, 0x00CC_0020) != 0;
                SelectObject(mem, old);
                let mut px = vec![0u8; (W * H * 4) as usize];
                let mut bmi = BitmapInfo {
                    biSize: 40, biWidth: W, biHeight: -H, biPlanes: 1, biBitCount: 32, biCompression: 0, biSizeImage: 0,
                    biXPelsPerMeter: 0, biYPelsPerMeter: 0, biClrUsed: 0, biClrImportant: 0, colors: [0; 4],
                };
                let lines = if ok { GetDIBits(mem, bmp, 0, H as u32, px.as_mut_ptr().cast(), &mut bmi, 0) } else { 0 };
                DeleteObject(bmp);
                DeleteDC(mem);
                ReleaseDC(0, screen);
                (lines > 0).then(|| super::average_luma(&px, 4, [2, 1, 0]))
            }
        }

        pub const SUPPORTED: bool = true;
    }
}

#[cfg(target_os = "linux")]
mod os {
    use super::{Curve, Look};
    use std::process::Command;
    use x11rb::connection::Connection;
    use x11rb::protocol::xproto::{ConnectionExt, ImageFormat};

    #[derive(Default)]
    pub struct Os {
        conn: Option<(x11rb::rust_connection::RustConnection, usize)>,
    }

    impl Os {
        pub fn read(&mut self, id: &str) -> Result<Curve, String> {
            let out = Command::new("xrandr").arg("--verbose").output().map_err(|e| e.to_string())?;
            let text = String::from_utf8_lossy(&out.stdout);
            let mut inside = false;
            let (mut gamma, mut bright) = ([1.0f32; 3], 1.0f32);
            for line in text.lines() {
                if !line.starts_with([' ', '\t']) {
                    inside = line.split_whitespace().next() == Some(id);
                    continue;
                }
                if !inside {
                    continue;
                }
                let l = line.trim();
                if let Some(v) = l.strip_prefix("Gamma:") {
                    let parts: Vec<f32> = v.trim().split(':').filter_map(|p| p.parse().ok()).collect();
                    if parts.len() == 3 {
                        // xrandr --verbose prints the inverse of what --gamma takes
                        gamma = [1.0 / parts[0].max(0.01), 1.0 / parts[1].max(0.01), 1.0 / parts[2].max(0.01)];
                    }
                } else if let Some(v) = l.strip_prefix("Brightness:") {
                    bright = v.trim().parse().unwrap_or(1.0);
                }
            }
            // Guard against nonsense readings (some drivers report 0): never restore a black screen.
            if !(0.1..=4.0).contains(&bright) {
                bright = 1.0;
            }
            for g in &mut gamma {
                if !(0.1..=10.0).contains(g) {
                    *g = 1.0;
                }
            }
            Ok(Curve::X { gamma, brightness: bright })
        }

        pub fn write(&mut self, id: &str, base: &Curve, look: Look) -> Result<(), String> {
            let Curve::X { gamma, brightness } = base else { return Err("wrong baseline type".into()) };
            // xrandr has no tables: approximate tone with per-channel gamma (contrast isn't available here).
            let g: Vec<String> = gamma.iter().zip(look.gain).map(|(g, k)| format!("{:.3}", g * look.gamma * k)).collect();
            let b = (brightness * (1.0 + look.lift * 2.0)).min(2.0);
            crate::ldebug!("xrandr --output {id} --gamma {} --brightness {b:.3}", g.join(":"));
            let out = Command::new("xrandr")
                .args(["--output", id, "--gamma", &g.join(":"), "--brightness", &format!("{b:.3}")])
                .output()
                .map_err(|e| e.to_string())?;
            if out.status.success() { Ok(()) } else { Err(String::from_utf8_lossy(&out.stderr).lines().next().unwrap_or("xrandr failed").to_string()) }
        }

        pub fn sample(&mut self) -> Option<f32> {
            if self.conn.is_none() {
                self.conn = x11rb::connect(None).ok();
            }
            let (conn, screen) = self.conn.as_ref()?;
            let s = &conn.setup().roots[*screen];
            let reply = conn.get_image(ImageFormat::Z_PIXMAP, s.root, 0, 0, s.width_in_pixels, s.height_in_pixels, !0).ok()?.reply().ok()?;
            if reply.depth < 24 {
                return None;
            }
            Some(super::average_luma(&reply.data, 4 * 16, [2, 1, 0]))
        }

        pub const SUPPORTED: bool = true;
    }
}

#[cfg(target_os = "macos")]
mod os {
    use super::{Curve, Look};
    #[derive(Default)]
    pub struct Os;
    impl Os {
        pub fn read(&mut self, _id: &str) -> Result<Curve, String> {
            Err("Brightness control is not available on macOS yet".into())
        }
        pub fn write(&mut self, _id: &str, _b: &Curve, _l: Look) -> Result<(), String> {
            Err("Brightness control is not available on macOS yet".into())
        }
        pub fn sample(&mut self) -> Option<f32> {
            None
        }
        pub const SUPPORTED: bool = false;
    }
}

/// Mean Rec.709 luma of packed pixels. `step` = bytes between sampled pixels; `rgb` = byte offsets.
#[cfg_attr(target_os = "macos", allow(dead_code))]
pub fn average_luma(px: &[u8], step: usize, rgb: [usize; 3]) -> f32 {
    let (mut sum, mut n) = (0f64, 0u64);
    let mut i = 0;
    while i + 3 < px.len() {
        let (r, g, b) = (px[i + rgb[0]] as f64, px[i + rgb[1]] as f64, px[i + rgb[2]] as f64);
        sum += 0.2126 * r + 0.7152 * g + 0.0722 * b;
        n += 1;
        i += step.max(4);
    }
    if n == 0 { 0.0 } else { (sum / n as f64 / 255.0) as f32 }
}

// ---------------------------------------------------------------- engine
#[derive(Clone, Debug, Default)]
pub struct Recording {
    pub started: Option<Instant>,
    pub seconds: u64,
    pub samples: u32,
    pub min: f32,
    pub max: f32,
}

#[derive(Clone, Debug, Default)]
pub struct BrightStatus {
    pub luma: Option<f32>,
    pub level: f32,
    pub applied: bool,
    pub baseline_saved: bool,
    pub darkest: Option<Extreme>,
    pub brightest: Option<Extreme>,
    pub recording: Option<Recording>,
    pub last_error: String,
    pub supported: bool,
    /// Color tab is currently applied
    pub color_on: bool,
    /// NVIDIA Digital Vibrance available
    pub vibrance_available: bool,
}

pub struct Bright {
    os: Mutex<os::Os>,
    status: Mutex<BrightStatus>,
    baseline: Mutex<BTreeMap<String, Curve>>,
    res: Arc<Engine>,
    preview: AtomicBool,
    stop: AtomicBool,
    vibrance: Mutex<crate::color::Vibrance>,
    /// What is on screen now: (gamma look, vibrance amount)
    last_look: Mutex<Option<(Look, f32)>>,
}

const APPLIED_FLAG: &str = "boost_active.flag";
const VIBRANCE_FILE: &str = "vibrance_original.json";

impl Bright {
    pub fn new(res: Arc<Engine>) -> Arc<Bright> {
        let baseline: BTreeMap<String, Curve> = load("baseline.json").unwrap_or_default();
        let st = BrightStatus {
            baseline_saved: !baseline.is_empty(),
            darkest: load("darkest.json"),
            brightest: load("brightest.json"),
            supported: os::Os::SUPPORTED,
            ..Default::default()
        };
        Arc::new(Bright { os: Mutex::new(os::Os::default()), status: Mutex::new(st), baseline: Mutex::new(baseline), res, preview: AtomicBool::new(false), stop: AtomicBool::new(false), vibrance: Mutex::new(crate::color::Vibrance::new()), last_look: Mutex::new(None) })
    }

    pub fn status(&self) -> BrightStatus {
        self.status.lock().unwrap().clone()
    }

    pub fn set_preview(&self, on: bool) {
        self.preview.store(on, Ordering::Relaxed);
    }

    /// If a crash left the boost on, put the saved baseline back.
    pub fn recover(&self) {
        if let Some(saved) = load::<BTreeMap<String, u32>>(VIBRANCE_FILE) {
            lwarn!("A previous run left saturation changed; restoring it.");
            self.vibrance.lock().unwrap().restore_from(&saved);
            let _ = std::fs::remove_file(file(VIBRANCE_FILE));
        }
        if file(APPLIED_FLAG).exists() {
            lwarn!("A previous run left the brightness boost on; restoring your normal settings.");
            self.restore();
        }
    }

    fn set_flag(&self, on: bool) {
        if on {
            let _ = std::fs::write(file(APPLIED_FLAG), b"1");
        } else {
            let _ = std::fs::remove_file(file(APPLIED_FLAG));
        }
    }

    /// Step 1: read and save the monitors' current settings as "normal".
    pub fn save_baseline(&self) -> Result<(), String> {
        self.restore(); // never record our own boost as the baseline
        let cfg = self.res.cfg.lock().unwrap().clone();
        let mut map = BTreeMap::new();
        let mut os = self.os.lock().unwrap();
        for m in self.res.targets(&cfg) {
            map.insert(m.id.clone(), os.read(&m.id)?);
        }
        drop(os);
        if map.is_empty() {
            return Err("No monitor found".into());
        }
        save("baseline.json", &map);
        linfo!("Saved normal screen settings for {} monitor(s) to baseline.json", map.len());
        *self.baseline.lock().unwrap() = map;
        self.status.lock().unwrap().baseline_saved = true;
        Ok(())
    }

    /// Step 2: start recording the darkest and brightest scenes.
    pub fn start_recording(&self, seconds: u64) {
        linfo!("Recording darkest and brightest scenes for {seconds} s");
        self.status.lock().unwrap().recording = Some(Recording { started: Some(Instant::now()), seconds, samples: 0, min: 1.0, max: 0.0 });
    }

    pub fn finish_recording(&self) {
        let rec = self.status.lock().unwrap().recording.take();
        let Some(rec) = rec else { return };
        if rec.samples < 5 || rec.max <= rec.min {
            let msg = "Not enough game footage recorded. Keep the game in focus while recording.".to_string();
            lwarn!("{msg}");
            self.status.lock().unwrap().last_error = msg;
            return;
        }
        let now = chrono::Local::now().format("%Y-%m-%d %H:%M").to_string();
        let dark = Extreme { luma: rec.min, recorded: now.clone() };
        let bright = Extreme { luma: rec.max, recorded: now };
        save("darkest.json", &dark);
        save("brightest.json", &bright);
        linfo!("Calibrated: darkest {:.3}, brightest {:.3} ({} samples)", rec.min, rec.max, rec.samples);
        let mut st = self.status.lock().unwrap();
        st.darkest = Some(dark);
        st.brightest = Some(bright);
        st.last_error.clear();
    }

    fn write_all(&self, look: Look) -> Result<(), String> {
        let base = self.baseline.lock().unwrap().clone();
        let cfg = self.res.cfg.lock().unwrap().clone();
        let mut os = self.os.lock().unwrap();
        for m in self.res.targets(&cfg) {
            if let Some(b) = base.get(&m.id) {
                os.write(&m.id, b, look)?;
            }
        }
        Ok(())
    }

    /// Put every monitor back to its saved normal settings.
    pub fn restore(&self) {
        let base = self.baseline.lock().unwrap().clone();
        let mut os = self.os.lock().unwrap();
        for (id, b) in &base {
            if let Err(e) = os.write(id, b, Look::NONE) {
                lerror!("Could not restore {id}: {e}");
            }
        }
        drop(os);
        self.vibrance.lock().unwrap().restore();
        let _ = std::fs::remove_file(file(VIBRANCE_FILE));
        self.set_flag(false);
        *self.last_look.lock().unwrap() = None;
        let mut st = self.status.lock().unwrap();
        if st.applied || st.color_on {
            linfo!("Brightness and color back to normal");
        }
        st.applied = false;
        st.color_on = false;
        st.level = 0.0;
    }

    fn tick(&self, smooth: &mut f32) {
        let cfg = self.res.cfg.lock().unwrap().clone();
        let game = self.res.status().game_focused;
        let luma = self.os.lock().unwrap().sample();
        let mut st = self.status.lock().unwrap();
        st.luma = luma;

        // Calibration recording: only count frames of the game itself
        if let Some(rec) = st.recording.as_mut() {
            if let (true, Some(l)) = (game, luma) {
                if l > 0.02 {
                    rec.samples += 1;
                    rec.min = rec.min.min(l);
                    rec.max = rec.max.max(l);
                }
            }
            let done = rec.started.map(|t| t.elapsed() >= Duration::from_secs(rec.seconds)).unwrap_or(true);
            drop(st);
            if done {
                self.finish_recording();
            }
            return;
        }

        let preview = self.preview.load(Ordering::Relaxed);
        let ready = st.baseline_saved && st.darkest.is_some() && st.brightest.is_some();
        let boost_active = preview || (cfg.bright_enabled && ready && game);
        // Color follows the same "Turn on" rule as the stretch.
        let rs = self.res.status();
        let color_active = cfg.color_preset != crate::color::ColorPreset::Off
            && match cfg.mode {
                crate::config::ApplyMode::Auto => rs.game_focused,
                crate::config::ApplyMode::Running => rs.game_running,
                crate::config::ApplyMode::Manual => true,
            };
        st.vibrance_available = self.vibrance.lock().unwrap().available();
        if !boost_active && !color_active {
            let on_screen = self.last_look.lock().unwrap().is_some() || st.applied;
            drop(st);
            *smooth = 0.0;
            if on_screen {
                self.restore();
            }
            return;
        }
        if !st.baseline_saved {
            // Color needs no calibration: save the normal settings automatically the first time.
            drop(st);
            if let Err(e) = self.save_baseline() {
                lerror!("Could not read the screen's normal settings: {e}");
            }
            return;
        }
        let target = if preview {
            1.0
        } else if boost_active {
            match (luma, &st.darkest, &st.brightest) {
                (Some(l), Some(d), Some(b)) => level_for(l, d.luma, b.luma),
                _ => *smooth,
            }
        } else {
            0.0
        };
        drop(st);
        // Ease toward the target so changes are gradual, not flashes.
        *smooth += (target - *smooth) * if preview { 1.0 } else { 0.3 };
        let level = if *smooth < 0.01 { 0.0 } else { *smooth };
        let grade = if color_active { cfg.color_preset.grade(cfg.color_intensity) } else { crate::color::Grade::NONE };
        let look = Look::blend(cfg.bright_strength, level).with_grade(&grade);

        let prev = *self.last_look.lock().unwrap();
        let close = |a: &Look, b: &Look| {
            (a.gamma - b.gamma).abs() < 0.01 && (a.lift - b.lift).abs() < 0.002 && (a.contrast - b.contrast).abs() < 0.005
                && a.gain.iter().zip(b.gain).all(|(x, y)| (x - y).abs() < 0.003)
        };
        let gamma_changed = prev.map(|(l, _)| !close(&l, &look)).unwrap_or(true);
        let vib_changed = prev.map(|(_, v)| (v - grade.vibrance).abs() > 0.005).unwrap_or(true);
        if !gamma_changed && !vib_changed {
            return;
        }

        let mut result = Ok(());
        if gamma_changed {
            result = self.write_all(look);
        }
        if vib_changed {
            let ids: Vec<String> = self.res.targets(&cfg).into_iter().map(|m| m.id).collect();
            let mut v = self.vibrance.lock().unwrap();
            for id in &ids {
                v.apply(id, grade.vibrance);
            }
            if v.originals().is_empty() {
                let _ = std::fs::remove_file(file(VIBRANCE_FILE));
            } else {
                save(VIBRANCE_FILE, v.originals()); // for crash recovery
            }
        }
        let mut st = self.status.lock().unwrap();
        match result {
            Ok(()) => {
                *self.last_look.lock().unwrap() = Some((look, grade.vibrance));
                if st.color_on != color_active {
                    linfo!("Color {}: {} at {:.0}%", if color_active { "on" } else { "off" }, cfg.color_preset.name(), cfg.color_intensity * 100.0);
                }
                st.applied = level > 0.0;
                st.color_on = color_active;
                st.level = level;
                st.last_error.clear();
                drop(st);
                self.set_flag(true);
            }
            Err(e) => {
                if st.last_error != e {
                    lerror!("Brightness/color: {e}");
                }
                st.last_error = e;
            }
        }
    }

    pub fn start(self: &Arc<Self>, notify: impl Fn() + Send + 'static) {
        let me = Arc::clone(self);
        std::thread::Builder::new()
            .name("brightness".into())
            .spawn(move || {
                let mut smooth = 0.0f32;
                while !me.stop.load(Ordering::Relaxed) {
                    me.tick(&mut smooth);
                    notify();
                    std::thread::sleep(Duration::from_millis(250));
                }
            })
            .expect("spawn brightness");
    }

    pub fn shutdown(&self) {
        self.stop.store(true, Ordering::Relaxed);
        if self.status.lock().unwrap().applied || file(APPLIED_FLAG).exists() {
            self.restore();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn identity_look_keeps_baseline() {
        let base: Vec<f32> = (0..256).map(|i| (i as f32 / 255.0).powf(1.1)).collect();
        let out = transform_table(&base, Look::NONE, 0);
        assert!(base.iter().zip(&out).all(|(a, b)| (a - b).abs() < 1e-5));
    }

    #[test]
    fn boost_brightens_darks_and_keeps_white() {
        let base: Vec<f32> = (0..256).map(|i| i as f32 / 255.0).collect();
        let out = transform_table(&base, Look::boost(0.7), 0);
        assert!(out[20] > base[20] + 0.1, "darks get brighter");
        assert!((out[255] - 1.0).abs() < 1e-4, "white stays white");
        assert!(out.windows(2).all(|w| w[1] >= w[0]), "curve stays increasing");
    }

    #[test]
    fn level_mapping() {
        assert_eq!(level_for(0.05, 0.09, 0.71), 1.0);
        assert_eq!(level_for(0.80, 0.09, 0.71), 0.0);
        let mid = level_for(0.40, 0.09, 0.71);
        assert!(mid > 0.3 && mid < 0.7);
        assert!(level_for(0.2, 0.09, 0.71) > level_for(0.3, 0.09, 0.71));
    }

    #[test]
    fn luma_of_gray() {
        let px = vec![128u8, 128, 128, 255].repeat(100);
        assert!((average_luma(&px, 4, [2, 1, 0]) - 128.0 / 255.0).abs() < 1e-3);
    }
}
