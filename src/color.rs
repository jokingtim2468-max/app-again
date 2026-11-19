//! Color tab: one-click looks with a single Intensity slider.
//!
//! Contrast, tone (warm/cool) and shadow lift are applied through the monitor's gamma curves,
//! in the same pipeline as the Brightness boost, so the two combine instead of fighting.
//! Saturation ("Digital Vibrance") needs the graphics driver: it uses NVIDIA's NVAPI on NVIDIA
//! cards; other cards get everything except saturation.
use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Clone, Copy, PartialEq, Eq, Debug)]
#[serde(rename_all = "lowercase")]
pub enum ColorPreset {
    Off,
    Natural,
    Vivid,
    Competitive,
    Cinematic,
    Warm,
    Cool,
}

impl ColorPreset {
    pub const ALL: [ColorPreset; 7] =
        [ColorPreset::Off, ColorPreset::Natural, ColorPreset::Vivid, ColorPreset::Competitive, ColorPreset::Cinematic, ColorPreset::Warm, ColorPreset::Cool];

    pub fn name(self) -> &'static str {
        match self {
            ColorPreset::Off => "Off",
            ColorPreset::Natural => "Natural",
            ColorPreset::Vivid => "Vivid",
            ColorPreset::Competitive => "Competitive",
            ColorPreset::Cinematic => "Cinematic",
            ColorPreset::Warm => "Warm",
            ColorPreset::Cool => "Cool",
        }
    }

    pub fn blurb(self) -> &'static str {
        match self {
            ColorPreset::Off => "Your normal colors",
            ColorPreset::Natural => "A little richer, still true to life",
            ColorPreset::Vivid => "Punchy color and contrast",
            ColorPreset::Competitive => "Bright shadows, strong color",
            ColorPreset::Cinematic => "Deeper contrast with a warm film tone",
            ColorPreset::Warm => "Softer, warmer whites",
            ColorPreset::Cool => "Crisp, cooler whites",
        }
    }

    /// The look at 100% intensity.
    fn full(self) -> Grade {
        let g = Grade::NONE;
        match self {
            ColorPreset::Off => g,
            ColorPreset::Natural => Grade { vibrance: 0.30, contrast: 0.06, ..g },
            ColorPreset::Vivid => Grade { vibrance: 0.65, contrast: 0.18, gamma: 1.05, ..g },
            ColorPreset::Competitive => Grade { vibrance: 0.80, contrast: 0.10, gamma: 1.30, lift: 0.035, ..g },
            ColorPreset::Cinematic => Grade { vibrance: 0.25, contrast: 0.28, gamma: 0.95, gain: [1.0, 0.96, 0.88], ..g },
            ColorPreset::Warm => Grade { vibrance: 0.15, gain: [1.0, 0.94, 0.80], ..g },
            ColorPreset::Cool => Grade { vibrance: 0.15, contrast: 0.06, gain: [0.88, 0.95, 1.0], ..g },
        }
    }

    /// The look at `intensity` (0..1): everything scales smoothly from "no change".
    pub fn grade(self, intensity: f32) -> Grade {
        let f = self.full();
        let t = intensity.clamp(0.0, 1.0);
        let lerp = |a: f32, b: f32| a + (b - a) * t;
        Grade {
            vibrance: f.vibrance * t,
            contrast: f.contrast * t,
            gamma: lerp(1.0, f.gamma),
            lift: f.lift * t,
            gain: [lerp(1.0, f.gain[0]), lerp(1.0, f.gain[1]), lerp(1.0, f.gain[2])],
        }
    }
}

/// A color adjustment. `vibrance` is 0..1 of the driver's extra saturation range.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Grade {
    pub vibrance: f32,
    pub contrast: f32,
    pub gamma: f32,
    pub lift: f32,
    pub gain: [f32; 3],
}

impl Grade {
    pub const NONE: Grade = Grade { vibrance: 0.0, contrast: 0.0, gamma: 1.0, lift: 0.0, gain: [1.0; 3] };
}

// ---------------------------------------------------------------- NVIDIA Digital Vibrance
/// NVAPI interface IDs. Initialize / EnumNvidiaDisplayHandle / GetDVCInfo / SetDVCLevel are from the
/// widely used AHK_NVIDIA_NvAPI wrapper (also used by vibranceGUI); GetAssociatedNvidiaDisplayName
/// is listed in NVIDIA's own nvapi_interface.h.
#[cfg(windows)]
mod nv {
    use std::collections::HashMap;
    use std::ffi::c_void;

    const INITIALIZE: u32 = 0x0150_E828;
    const ENUM_DISPLAY: u32 = 0x9ABD_D40D;
    const DISPLAY_NAME: u32 = 0x22A7_8B05;
    const GET_DVC_INFO: u32 = 0x4085_DE45;
    const SET_DVC_LEVEL: u32 = 0x1724_09B4;

    type QueryInterface = unsafe extern "C" fn(u32) -> *const c_void;

    #[link(name = "kernel32")]
    extern "system" {
        fn LoadLibraryW(name: *const u16) -> isize;
        fn GetProcAddress(module: isize, name: *const u8) -> *const c_void;
    }

    #[repr(C)]
    struct DvcInfo {
        version: u32,
        current: u32,
        min: u32,
        max: u32,
    }

    pub struct Nvidia {
        qi: QueryInterface,
        /// Windows device name (\\.\DISPLAY1) -> NVIDIA display handle
        displays: HashMap<String, usize>,
    }

    impl Nvidia {
        pub fn load() -> Option<Nvidia> {
            unsafe {
                let name: Vec<u16> = "nvapi64.dll".encode_utf16().chain(Some(0)).collect();
                let lib = LoadLibraryW(name.as_ptr());
                if lib == 0 {
                    return None;
                }
                let p = GetProcAddress(lib, b"nvapi_QueryInterface\0".as_ptr());
                if p.is_null() {
                    return None;
                }
                let qi: QueryInterface = std::mem::transmute(p);
                let init: unsafe extern "C" fn() -> i32 = std::mem::transmute(f(qi, INITIALIZE)?);
                if init() != 0 {
                    return None;
                }
                let enum_d: unsafe extern "C" fn(u32, *mut usize) -> i32 = std::mem::transmute(f(qi, ENUM_DISPLAY)?);
                let name_of: unsafe extern "C" fn(usize, *mut u8) -> i32 = std::mem::transmute(f(qi, DISPLAY_NAME)?);
                let mut displays = HashMap::new();
                for i in 0..16 {
                    let mut h = 0usize;
                    if enum_d(i, &mut h) != 0 {
                        break;
                    }
                    let mut buf = [0u8; 64];
                    if name_of(h, buf.as_mut_ptr()) == 0 {
                        let end = buf.iter().position(|&b| b == 0).unwrap_or(64);
                        displays.insert(String::from_utf8_lossy(&buf[..end]).to_string(), h);
                    }
                }
                Some(Nvidia { qi, displays })
            }
        }

        fn handle(&self, id: &str) -> Option<usize> {
            self.displays.get(id).copied()
        }

        /// (current, min, max)
        pub fn info(&self, id: &str) -> Option<(u32, u32, u32)> {
            unsafe {
                let get: unsafe extern "C" fn(usize, u32, *mut DvcInfo) -> i32 = std::mem::transmute(f(self.qi, GET_DVC_INFO)?);
                let mut d = DvcInfo { version: std::mem::size_of::<DvcInfo>() as u32 | 0x10000, current: 0, min: 0, max: 0 };
                (get(self.handle(id)?, 0, &mut d) == 0).then_some((d.current, d.min, d.max))
            }
        }

        pub fn set(&self, id: &str, level: u32) -> bool {
            unsafe {
                let Some(p) = f(self.qi, SET_DVC_LEVEL) else { return false };
                let set: unsafe extern "C" fn(usize, u32, u32) -> i32 = std::mem::transmute(p);
                match self.handle(id) {
                    Some(h) => set(h, 0, level) == 0,
                    None => false,
                }
            }
        }
    }

    unsafe fn f(qi: QueryInterface, id: u32) -> Option<*const c_void> {
        let p = qi(id);
        (!p.is_null()).then_some(p)
    }

    // SAFETY: NVAPI handles are plain integers usable from any thread.
    unsafe impl Send for Nvidia {}
}

/// Driver saturation control. On non-NVIDIA systems every call is a no-op.
pub struct Vibrance {
    #[cfg(windows)]
    nv: Option<nv::Nvidia>,
    /// monitor id -> its level before Strecher changed it
    original: std::collections::BTreeMap<String, u32>,
}

impl Vibrance {
    pub fn new() -> Vibrance {
        #[cfg(windows)]
        let nv = nv::Nvidia::load();
        #[cfg(windows)]
        crate::linfo!("Saturation control: {}", if nv.is_some() { "NVIDIA Digital Vibrance" } else { "not available (no NVIDIA driver)" });
        Vibrance {
            #[cfg(windows)]
            nv,
            original: Default::default(),
        }
    }

    pub fn available(&self) -> bool {
        #[cfg(windows)]
        return self.nv.is_some();
        #[cfg(not(windows))]
        return false;
    }

    /// Sets `amount` (0..1) of the extra saturation range above the user's own level.
    #[allow(unused_variables)]
    pub fn apply(&mut self, id: &str, amount: f32) {
        #[cfg(windows)]
        if let Some(nv) = &self.nv {
            let Some((cur, _min, max)) = nv.info(id) else { return };
            let base = *self.original.entry(id.to_string()).or_insert(cur);
            let level = base + ((max.saturating_sub(base)) as f32 * amount.clamp(0.0, 1.0)).round() as u32;
            if level != cur {
                nv.set(id, level);
            }
        }
    }

    /// Puts every display back to the level it had before.
    pub fn restore(&mut self) {
        #[cfg(windows)]
        if let Some(nv) = &self.nv {
            for (id, lvl) in &self.original {
                nv.set(id, *lvl);
            }
        }
        self.original.clear();
    }

    /// Levels to restore after a crash (saved by the brightness engine).
    pub fn originals(&self) -> &std::collections::BTreeMap<String, u32> {
        &self.original
    }

    pub fn restore_from(&mut self, saved: &std::collections::BTreeMap<String, u32>) {
        self.original = saved.clone();
        self.restore();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn intensity_scales_from_nothing() {
        for p in ColorPreset::ALL {
            assert_eq!(p.grade(0.0), Grade::NONE, "{p:?} at 0% changes nothing");
        }
        assert_eq!(ColorPreset::Off.grade(1.0), Grade::NONE);
        let half = ColorPreset::Vivid.grade(0.5);
        let full = ColorPreset::Vivid.grade(1.0);
        assert!(half.vibrance > 0.0 && half.vibrance < full.vibrance);
        assert!(ColorPreset::Warm.grade(1.0).gain[2] < 1.0, "warm cuts blue");
        assert!(ColorPreset::Cool.grade(1.0).gain[0] < 1.0, "cool cuts red");
    }

    #[test]
    fn no_driver_is_harmless() {
        let mut v = Vibrance::new();
        v.apply("\\\\.\\DISPLAY1", 0.8);
        v.restore();
        assert!(v.originals().is_empty() || cfg!(windows));
    }
}
