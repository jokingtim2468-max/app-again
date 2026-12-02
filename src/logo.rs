//! The GaitForge logo drawn procedurally: a faceted octagon badge with a stride mark.
pub const BG: [u8; 3] = [16, 22, 30];
pub const ACCENT: [u8; 3] = [32, 214, 160]; // emerald
pub const ACCENT2: [u8; 3] = [64, 196, 255]; // cyan

fn inside_octagon(x: f32, y: f32, r: f32) -> bool {
    let (ax, ay) = (x.abs(), y.abs());
    ax <= r && ay <= r && ax + ay <= r * 1.41
}

fn seg_dist(px: f32, py: f32, a: (f32, f32), b: (f32, f32)) -> f32 {
    let (dx, dy) = (b.0 - a.0, b.1 - a.1);
    let t = (((px - a.0) * dx + (py - a.1) * dy) / (dx * dx + dy * dy)).clamp(0.0, 1.0);
    ((px - a.0 - t * dx).powi(2) + (py - a.1 - t * dy).powi(2)).sqrt()
}

/// RGBA pixels, `size`×`size`.
pub fn rgba(size: u32) -> Vec<u8> {
    let s = size as f32;
    let mut out = Vec::with_capacity((size * size * 4) as usize);
    // Leg: hip -> knee -> foot, and a second leg behind (stride).
    let legs = [
        [(0.0, -0.45), (0.18, -0.02), (0.05, 0.42), (0.30, 0.42)],
        [(0.0, -0.45), (-0.20, 0.0), (-0.38, 0.38), (-0.18, 0.42)],
    ];
    for py in 0..size {
        for px in 0..size {
            let x = (px as f32 + 0.5) / s * 2.0 - 1.0;
            let y = (py as f32 + 0.5) / s * 2.0 - 1.0;
            let mut c = [0u8, 0, 0, 0];
            if inside_octagon(x, y, 0.96) {
                c = [BG[0], BG[1], BG[2], 255];
                if !inside_octagon(x, y, 0.86) {
                    c = [ACCENT[0] / 2, ACCENT[1] / 2, ACCENT[2] / 2, 255];
                }
                for (li, leg) in legs.iter().enumerate() {
                    for w in leg.windows(2) {
                        if seg_dist(x, y, w[0], w[1]) < 0.075 {
                            let col = if li == 0 { ACCENT } else { ACCENT2 };
                            c = [col[0], col[1], col[2], 255];
                        }
                    }
                }
                // Hip: centre of gravity marker (octagon, never a circle).
                if inside_octagon(x, y + 0.45, 0.14) {
                    c = [245, 190, 60, 255];
                }
            }
            out.extend_from_slice(&c);
        }
    }
    out
}

#[cfg(test)]
mod tests {
    #[test]
    fn logo_size() {
        let p = super::rgba(32);
        assert_eq!(p.len(), 32 * 32 * 4);
        assert_eq!(p[3], 0); // transparent corner
    }
}
