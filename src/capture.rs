//! Screen capture for the bag scan and for teaching a plant template.
//! Windows copies a rectangle of the screen with GDI. Other systems have no
//! capture here and return None, so the bag scan clicks nothing there.
use image::RgbImage;

/// Copies the screen rectangle (x, y, w, h) into an RGB image. None when the
/// rectangle is empty or the copy fails.
#[cfg(windows)]
pub fn screen_rect(x: i32, y: i32, w: u32, h: u32) -> Option<RgbImage> {
    use std::ffi::c_void;
    use windows_sys::Win32::Graphics::Gdi::{
        BitBlt, CreateCompatibleBitmap, CreateCompatibleDC, DeleteDC, DeleteObject, GetDC, GetDIBits, ReleaseDC,
        SelectObject, BITMAPINFO, BITMAPINFOHEADER, BI_RGB, DIB_RGB_COLORS, SRCCOPY,
    };

    if w == 0 || h == 0 || w > i32::MAX as u32 || h > i32::MAX as u32 {
        return None;
    }
    let (wi, hi) = (w as i32, h as i32);
    // SAFETY: every GDI object created here is released before returning.
    // GetDIBits writes exactly w * h * 4 bytes into `bgra`, which is that size.
    unsafe {
        let screen = GetDC(0);
        if screen == 0 {
            return None;
        }
        let mem = CreateCompatibleDC(screen);
        let bitmap = CreateCompatibleBitmap(screen, wi, hi);
        let old = SelectObject(mem, bitmap);
        let copied = BitBlt(mem, 0, 0, wi, hi, screen, x, y, SRCCOPY) != 0;

        let mut info: BITMAPINFO = std::mem::zeroed();
        info.bmiHeader = BITMAPINFOHEADER {
            biSize: std::mem::size_of::<BITMAPINFOHEADER>() as u32,
            biWidth: wi,
            // Negative height: rows come top-down.
            biHeight: -hi,
            biPlanes: 1,
            biBitCount: 32,
            biCompression: BI_RGB,
            biSizeImage: 0,
            biXPelsPerMeter: 0,
            biYPelsPerMeter: 0,
            biClrUsed: 0,
            biClrImportant: 0,
        };
        let mut bgra = vec![0u8; (w as usize) * (h as usize) * 4];
        let lines = GetDIBits(mem, bitmap, 0, h, bgra.as_mut_ptr() as *mut c_void, &mut info, DIB_RGB_COLORS);

        SelectObject(mem, old);
        DeleteObject(bitmap);
        DeleteDC(mem);
        ReleaseDC(0, screen);

        if !copied || lines == 0 {
            return None;
        }
        let mut rgb = Vec::with_capacity((w as usize) * (h as usize) * 3);
        for px in bgra.chunks_exact(4) {
            rgb.extend_from_slice(&[px[2], px[1], px[0]]);
        }
        RgbImage::from_raw(w, h, rgb)
    }
}

/// Not available on this system: always None.
#[cfg(not(windows))]
pub fn screen_rect(_x: i32, _y: i32, _w: u32, _h: u32) -> Option<RgbImage> {
    None
}
