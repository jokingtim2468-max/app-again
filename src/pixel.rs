//! Screen colour sampling for the inventory colour check. Windows reads the
//! pixel with GDI. Other systems cannot read it here, so `read_pixel` returns
//! None and the check lets the slot through (logged once).
use std::sync::atomic::{AtomicBool, Ordering};

pub type Rgb = [u8; 3];

static WARNED: AtomicBool = AtomicBool::new(false);

/// True when every channel of `sample` is within `tolerance` of `reference`.
pub fn within_tolerance(sample: Rgb, reference: Rgb, tolerance: u8) -> bool {
    sample
        .iter()
        .zip(reference.iter())
        .all(|(&s, &r)| s.abs_diff(r) <= tolerance)
}

/// Decides whether a slot's colour matches. An unreadable pixel (None)
/// counts as a match, so the click still happens on systems without pixel
/// reads.
pub fn matches(sample: Option<Rgb>, reference: Rgb, tolerance: u8) -> bool {
    match sample {
        Some(s) => within_tolerance(s, reference, tolerance),
        None => {
            if !WARNED.swap(true, Ordering::Relaxed) {
                log::warn!("Colour check is not supported on this OS; slots are clicked without it");
            }
            true
        }
    }
}

/// Colour of the screen pixel at (x, y), or None if it cannot be read.
#[cfg(windows)]
pub fn read_pixel(x: i32, y: i32) -> Option<Rgb> {
    use windows_sys::Win32::Graphics::Gdi::{GetDC, GetPixel, ReleaseDC};
    // SAFETY: GetDC(0) returns the screen DC; it is released with ReleaseDC
    // before returning, and GetPixel only reads.
    unsafe {
        let screen = GetDC(0 as _);
        if screen as isize == 0 {
            return None;
        }
        let colour = GetPixel(screen, x, y);
        ReleaseDC(0 as _, screen);
        if colour == 0xFFFF_FFFF {
            return None;
        }
        // COLORREF is 0x00BBGGRR.
        Some([(colour & 0xFF) as u8, ((colour >> 8) & 0xFF) as u8, ((colour >> 16) & 0xFF) as u8])
    }
}

/// Not supported on this OS: always None.
#[cfg(not(windows))]
pub fn read_pixel(_x: i32, _y: i32) -> Option<Rgb> {
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exact_match_passes_with_zero_tolerance() {
        assert!(within_tolerance([10, 20, 30], [10, 20, 30], 0));
        assert!(!within_tolerance([10, 20, 31], [10, 20, 30], 0));
    }

    #[test]
    fn tolerance_is_inclusive_per_channel() {
        assert!(within_tolerance([40, 50, 60], [10, 20, 30], 30));
        assert!(!within_tolerance([41, 50, 60], [10, 20, 30], 30), "one channel over is a miss");
        assert!(!within_tolerance([10, 20, 61], [10, 20, 30], 30));
    }

    #[test]
    fn tolerance_handles_extremes_without_overflow() {
        assert!(within_tolerance([0, 0, 0], [255, 255, 255], 255));
        assert!(!within_tolerance([0, 0, 0], [255, 255, 255], 254));
    }

    #[test]
    fn unreadable_pixel_counts_as_match() {
        assert!(matches(None, [1, 2, 3], 0));
        assert!(!matches(Some([200, 2, 3]), [1, 2, 3], 30));
        assert!(matches(Some([2, 2, 3]), [1, 2, 3], 30));
    }
}
