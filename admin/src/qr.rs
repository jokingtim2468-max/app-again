//! Renders the TOTP setup URI as a QR code image for the enrolment screen.
use eframe::egui::{Color32, ColorImage};

const DARK: Color32 = Color32::from_rgb(0x11, 0x13, 0x0F);
const SCALE: usize = 6;
const QUIET_ZONE: usize = 4;

pub fn qr_image(data: &str) -> Option<ColorImage> {
    let code = qrcode::QrCode::new(data.as_bytes()).ok()?;
    let width = code.width();
    let colors = code.to_colors();
    let side = (width + 2 * QUIET_ZONE) * SCALE;
    let mut pixels = vec![Color32::WHITE; side * side];
    for y in 0..width {
        for x in 0..width {
            if colors[y * width + x] == qrcode::Color::Dark {
                let (x0, y0) = ((x + QUIET_ZONE) * SCALE, (y + QUIET_ZONE) * SCALE);
                for dy in 0..SCALE {
                    for dx in 0..SCALE {
                        pixels[(y0 + dy) * side + x0 + dx] = DARK;
                    }
                }
            }
        }
    }
    Some(ColorImage { size: [side, side], pixels })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn renders_a_square_image_with_a_quiet_zone() {
        let img = qr_image("otpauth://totp/Greenhouse:test?secret=JBSWY3DPEHPK3PXP&issuer=Greenhouse").unwrap();
        assert_eq!(img.size[0], img.size[1]);
        // The outer quiet zone is white.
        assert_eq!(img.pixels[0], Color32::WHITE);
        assert!(img.pixels.iter().any(|p| *p == DARK));
    }
}
