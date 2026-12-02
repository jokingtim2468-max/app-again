//! Navigation by what the game shows. Everything here is a pure function over
//! pixels: a snapshot is cut from a game frame, and two snapshots are compared
//! to find how far the heading and the position have drifted. The player
//! turns those numbers into keys and mouse moves (player.rs).
//!
//! Two comparisons:
//! - `compass_shift`: the heading strip (the compass labels) is reduced to one
//!   profile of column means, and the shift that lines the two up best is found
//!   by normalised cross-correlation (NCC), refined to a sub-pixel peak.
//! - `view_offset`: the upper half of the frame is matched against the saved
//!   view over a range of scales and shifts, coarse to fine. Scale above 1 means
//!   the scene looks bigger than when saved (the player is too close).
//!
//! Sign conventions. A shift `s` from `compass_shift` means
//! `current[x] ~ reference[x - s]`, so the content moved right by `s`. A
//! `ViewOffset` predicts where each reference point is now:
//! `current position = centre + scale * (reference - centre) + (dx, dy)`.
use image::imageops::{self, FilterType};
use image::RgbImage;

use crate::keys;
use crate::route::{Gray, Snapshot};

/// The saved view is this size whatever the frame size, so the two match.
pub const VIEW_W: u32 = 320;
pub const VIEW_H: u32 = 90;
/// The compass strip, as fractions of the frame's width and height. At
/// 1920 x 1080 this is x 672..1248, y 38..81, which holds the labels at y 45..75.
const STRIP_X: (f32, f32) = (0.35, 0.65);
const STRIP_Y: (f32, f32) = (0.035, 0.075);

/// Cuts the heading strip and the upper-half view out of a game frame.
pub fn snapshot_of(frame: &RgbImage) -> Snapshot {
    let (w, h) = frame.dimensions();
    let x0 = ((w as f32 * STRIP_X.0).round() as u32).min(w.saturating_sub(1));
    let x1 = ((w as f32 * STRIP_X.1).round() as u32).clamp(x0 + 1, w);
    let y0 = ((h as f32 * STRIP_Y.0).round() as u32).min(h.saturating_sub(1));
    let y1 = ((h as f32 * STRIP_Y.1).round() as u32).clamp(y0 + 1, h);
    let strip = imageops::grayscale(&imageops::crop_imm(frame, x0, y0, x1 - x0, y1 - y0).to_image());
    let half_h = (h / 2).max(1);
    let top = imageops::grayscale(&imageops::crop_imm(frame, 0, 0, w, half_h).to_image());
    let view = imageops::resize(&top, VIEW_W, VIEW_H, FilterType::Triangle);
    Snapshot { frame_w: w, frame_h: h, heading: Gray::from_image(&strip), view: Gray::from_image(&view) }
}

/// Column means of a picture: one value per column.
fn column_profile(g: &Gray) -> Option<Vec<f32>> {
    if g.w == 0 || g.h == 0 || g.px.len() != (g.w * g.h) as usize {
        return None;
    }
    let (w, h) = (g.w as usize, g.h as usize);
    let mut sums = vec![0.0_f32; w];
    for row in g.px.chunks_exact(w) {
        for (s, &v) in sums.iter_mut().zip(row) {
            *s += v as f32;
        }
    }
    Some(sums.into_iter().map(|s| s / h as f32).collect())
}

/// NCC of `cur` against `refp` shifted by `s`, where `cur[x]` pairs with
/// `refp[x - s]`. None when the overlap is too small or either side is flat.
fn ncc_1d(cur: &[f32], refp: &[f32], s: i32) -> Option<f32> {
    let n = cur.len() as i32;
    let (mut cnt, mut sa, mut sb, mut saa, mut sbb, mut sab) = (0.0_f64, 0.0_f64, 0.0_f64, 0.0_f64, 0.0_f64, 0.0_f64);
    for x in 0..n {
        let rx = x - s;
        if rx < 0 || rx >= n {
            continue;
        }
        let a = cur[x as usize] as f64;
        let b = refp[rx as usize] as f64;
        cnt += 1.0;
        sa += a;
        sb += b;
        saa += a * a;
        sbb += b * b;
        sab += a * b;
    }
    if cnt < 2.0 {
        return None;
    }
    let (ma, mb) = (sa / cnt, sb / cnt);
    let va = saa / cnt - ma * ma;
    let vb = sbb / cnt - mb * mb;
    let cov = sab / cnt - ma * mb;
    if va < 1e-6 || vb < 1e-6 {
        return None;
    }
    Some((cov / (va * vb).sqrt()) as f32)
}

/// How far the current heading strip has moved against the reference, in
/// strip pixels, and the NCC score (1.0 is a perfect match). Positive shift
/// means the content moved right. Searches shifts up to half the strip width
/// and refines the peak to a fraction of a pixel. None when the strips differ
/// in size or one of them is flat.
pub fn compass_shift(reference: &Gray, current: &Gray) -> Option<(f32, f32)> {
    if reference.w != current.w || reference.h != current.h {
        return None;
    }
    let r = column_profile(reference)?;
    let c = column_profile(current)?;
    let half = (r.len() / 2) as i32;
    let scores: Vec<(i32, f32)> = (-half..=half).filter_map(|s| ncc_1d(&c, &r, s).map(|v| (s, v))).collect();
    let idx = scores.iter().enumerate().max_by(|a, b| (a.1).1.total_cmp(&(b.1).1))?.0;
    let (best_s, best_v) = scores[idx];
    let mut shift = best_s as f32;
    if idx > 0 && idx + 1 < scores.len() && scores[idx - 1].0 == best_s - 1 && scores[idx + 1].0 == best_s + 1 {
        let (ym, yp) = (scores[idx - 1].1, scores[idx + 1].1);
        let den = ym - 2.0 * best_v + yp;
        if den < -1e-9 {
            shift += (0.5 * (ym - yp) / den).clamp(-0.5, 0.5);
        }
    }
    Some((shift, best_v))
}

/// Where the current view sits against the saved one.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ViewOffset {
    /// Content shift in view pixels (positive: moved right).
    pub dx: f32,
    /// Content shift in view pixels (positive: moved down).
    pub dy: f32,
    /// Scale of the current view against the saved one. Above 1: the scene
    /// looks bigger, so the player is too close.
    pub scale: f32,
    /// NCC over the central 60% of the saved view (1.0 is a perfect match).
    pub score: f32,
}

/// A grayscale picture as floats, row-major.
#[derive(Clone)]
struct Plane {
    w: usize,
    h: usize,
    v: Vec<f32>,
}

fn plane(g: &Gray) -> Plane {
    Plane { w: g.w as usize, h: g.h as usize, v: g.px.iter().map(|&x| x as f32).collect() }
}

/// Box average by a whole factor.
fn box_down(p: &Plane, f: usize) -> Plane {
    let (w, h) = (p.w / f, p.h / f);
    let mut v = Vec::with_capacity(w * h);
    for y in 0..h {
        for x in 0..w {
            let mut sum = 0.0;
            for dy in 0..f {
                for dx in 0..f {
                    sum += p.v[(y * f + dy) * p.w + x * f + dx];
                }
            }
            v.push(sum / (f * f) as f32);
        }
    }
    Plane { w, h, v }
}

/// Bilinear sample at a continuous position. None outside the picture.
fn sample(p: &Plane, u: f32, v: f32) -> Option<f32> {
    if u < 0.0 || v < 0.0 || u > (p.w - 1) as f32 || v > (p.h - 1) as f32 {
        return None;
    }
    let (x0, y0) = (u.floor() as usize, v.floor() as usize);
    let (x1, y1) = ((x0 + 1).min(p.w - 1), (y0 + 1).min(p.h - 1));
    let (ax, ay) = (u - x0 as f32, v - y0 as f32);
    let at = |x: usize, y: usize| p.v[y * p.w + x];
    let top = at(x0, y0) * (1.0 - ax) + at(x1, y0) * ax;
    let bottom = at(x0, y1) * (1.0 - ax) + at(x1, y1) * ax;
    Some(top * (1.0 - ay) + bottom * ay)
}

/// NCC over the central 60% of the reference, where each reference point
/// (x, y) is predicted at the current position centre + scale * (p - centre)
/// + (dx, dy). Points that fall outside the current view are left out, and
/// the score is None when fewer than half of them remain.
fn region_ncc(r: &Plane, c: &Plane, scale: f32, dx: f32, dy: f32) -> Option<f32> {
    let (cx, cy) = ((r.w - 1) as f32 / 2.0, (r.h - 1) as f32 / 2.0);
    let x0 = (r.w as f32 * 0.2).floor() as usize;
    let x1 = (r.w as f32 * 0.8).ceil() as usize;
    let y0 = (r.h as f32 * 0.2).floor() as usize;
    let y1 = (r.h as f32 * 0.8).ceil() as usize;
    let total = ((x1 - x0) * (y1 - y0)) as f64;
    let (mut n, mut sa, mut sb, mut saa, mut sbb, mut sab) = (0.0_f64, 0.0_f64, 0.0_f64, 0.0_f64, 0.0_f64, 0.0_f64);
    for y in y0..y1 {
        for x in x0..x1 {
            let u = cx + scale * (x as f32 - cx) + dx;
            let v = cy + scale * (y as f32 - cy) + dy;
            if let Some(b) = sample(c, u, v) {
                let a = r.v[y * r.w + x] as f64;
                let b = b as f64;
                n += 1.0;
                sa += a;
                sb += b;
                saa += a * a;
                sbb += b * b;
                sab += a * b;
            }
        }
    }
    if n < 0.5 * total {
        return None;
    }
    let (ma, mb) = (sa / n, sb / n);
    let va = saa / n - ma * ma;
    let vb = sbb / n - mb * mb;
    let cov = sab / n - ma * mb;
    if va < 1e-3 || vb < 1e-3 {
        return None;
    }
    Some((cov / (va * vb).sqrt()) as f32)
}

/// Finds how the current view moved and zoomed against the saved one.
/// Coarse to fine: a scan at a quarter of the resolution over scales 0.85 to
/// 1.15 (step 0.025) and shifts of up to a quarter of the view, then the two
/// best places refined at full resolution (scale step 0.00625, shift +-4 px).
/// None when the views differ in size or are too flat to compare.
pub fn view_offset(reference: &Gray, current: &Gray) -> Option<ViewOffset> {
    if reference.w != current.w || reference.h != current.h {
        return None;
    }
    let r = plane(reference);
    let c = plane(current);
    let rq = box_down(&r, 4);
    let cq = box_down(&c, 4);
    if rq.w < 8 || rq.h < 4 {
        return None;
    }
    let dxmax = (rq.w as f32 * 0.25).round() as i32;
    let dymax = (rq.h as f32 * 0.25).round() as i32;
    let mut coarse: Vec<(f32, f32, i32, i32)> = Vec::new();
    for k in 0..=12 {
        let scale = 0.85 + 0.025 * k as f32;
        for dyq in -dymax..=dymax {
            for dxq in -dxmax..=dxmax {
                if let Some(score) = region_ncc(&rq, &cq, scale, dxq as f32, dyq as f32) {
                    coarse.push((score, scale, dxq, dyq));
                }
            }
        }
    }
    coarse.sort_by(|a, b| b.0.total_cmp(&a.0));
    let mut best: Option<ViewOffset> = None;
    for &(_, scale0, dxq, dyq) in coarse.iter().take(2) {
        for t in -2..=2 {
            let scale = scale0 + 0.00625 * t as f32;
            for j in -4..=4 {
                for i in -4..=4 {
                    let (dx, dy) = ((4 * dxq + i) as f32, (4 * dyq + j) as f32);
                    if let Some(score) = region_ncc(&r, &c, scale, dx, dy) {
                        if best.is_none_or(|b| score > b.score) {
                            best = Some(ViewOffset { dx, dy, scale, score });
                        }
                    }
                }
            }
        }
    }
    best
}

/// Small deterministic PRNG (xorshift64). Good enough for picking walk steps;
/// the seed comes from the clock in the app and is fixed in tests.
#[derive(Clone, Debug)]
pub struct Rng(u64);

impl Rng {
    pub fn new(seed: u64) -> Rng {
        Rng(if seed == 0 { 0x9E37_79B9_7F4A_7C15 } else { seed })
    }

    pub fn next_u64(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        x
    }

    /// A value from `lo` to `hi`, both included.
    pub fn range(&mut self, lo: i64, hi: i64) -> i64 {
        lo + (self.next_u64() % (hi - lo + 1) as u64) as i64
    }

    pub fn coin(&mut self) -> bool {
        self.next_u64() & 1 == 1
    }
}

/// One part of an anti-AFK walk: a camera turn (mouse px) or a key held for ms.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Move {
    Turn(i32),
    Hold(u32, u64),
}

/// A random walk of 2 to 5 steps. Each step may turn the camera by up to
/// 150 px, then holds one of W, A, S or D for 250 to 900 ms.
pub fn plan_walk(rng: &mut Rng) -> Vec<Move> {
    let steps = rng.range(2, 5);
    let mut out = Vec::new();
    for _ in 0..steps {
        if rng.coin() {
            let turn = rng.range(-150, 150) as i32;
            if turn != 0 {
                out.push(Move::Turn(turn));
            }
        }
        let key = [keys::VK_W, keys::VK_A, keys::VK_S, keys::VK_D][rng.range(0, 3) as usize];
        out.push(Move::Hold(key, rng.range(250, 900) as u64));
    }
    out
}

/// The moves that undo `moves`: the same list reversed, each key replaced by
/// its opposite (W and S, A and D), each turn negated.
pub fn inverse(moves: &[Move]) -> Vec<Move> {
    moves
        .iter()
        .rev()
        .map(|m| match *m {
            Move::Turn(t) => Move::Turn(-t),
            Move::Hold(k, ms) => Move::Hold(opposite(k), ms),
        })
        .collect()
}

fn opposite(key: u32) -> u32 {
    match key {
        keys::VK_W => keys::VK_S,
        keys::VK_S => keys::VK_W,
        keys::VK_A => keys::VK_D,
        keys::VK_D => keys::VK_A,
        other => other,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::route::Gray;
    use image::GrayImage;

    const HUD_1080: &[u8] = include_bytes!("../tests/fixtures/hud_1080p.png");
    const UNRELATED: &[u8] = include_bytes!("../tests/fixtures/safe_and_bag.png");
    const WALK_01: &[u8] = include_bytes!("../tests/fixtures/walk/hud_01.png");
    const WALK_04: &[u8] = include_bytes!("../tests/fixtures/walk/hud_04.png");
    const WALK_27: &[u8] = include_bytes!("../tests/fixtures/walk/hud_27.png");

    fn load(bytes: &[u8]) -> RgbImage {
        image::load_from_memory(bytes).expect("fixture decodes").to_rgb8()
    }

    /// A strip of the gray picture, as a `Gray`.
    fn strip(img: &RgbImage, x: u32, y: u32, w: u32, h: u32) -> Gray {
        Gray::from_image(&imageops::grayscale(&imageops::crop_imm(img, x, y, w, h).to_image()))
    }

    /// The fixture's upper-half view, as a snapshot would store it.
    fn view_of(img: &RgbImage) -> Gray {
        snapshot_of(img).view
    }

    /// `view` zoomed by `scale` about its centre: the scene looks bigger.
    fn zoom(view: &Gray, scale: f32) -> Gray {
        let g = view.to_image().unwrap();
        let (w, h) = g.dimensions();
        let (cw, ch) = ((w as f32 / scale).round() as u32, (h as f32 / scale).round() as u32);
        let (x0, y0) = ((w - cw) / 2, (h - ch) / 2);
        let cropped = imageops::crop_imm(&g, x0, y0, cw, ch).to_image();
        Gray::from_image(&imageops::resize(&cropped, w, h, FilterType::Triangle))
    }

    /// `view` with its content moved right by `dx` view pixels (left edge repeats).
    fn slide(view: &Gray, dx: u32) -> Gray {
        let g = view.to_image().unwrap();
        let (w, h) = g.dimensions();
        let out = GrayImage::from_fn(w, h, |x, y| {
            let sx = (x.saturating_sub(dx)).min(w - 1);
            *g.get_pixel(sx, y)
        });
        Gray::from_image(&out)
    }

    #[test]
    fn snapshot_has_the_fixed_view_size_and_the_frame_size() {
        let frame = load(HUD_1080);
        let snap = snapshot_of(&frame);
        assert_eq!((snap.frame_w, snap.frame_h), (1919, 1079));
        assert_eq!((snap.view.w, snap.view.h), (VIEW_W, VIEW_H));
        assert_eq!(snap.heading.h, 43, "strip spans y 38..81 at 1079 px");
        assert_eq!(snap.heading.w, 575, "strip spans x 672..1247 at 1919 px");
    }

    /// The compass labels in the walk frames: x 700..1210, y 40..68 (the
    /// labels sit at y 46..62; the tick mark above them is left out).
    fn walk_strip(img: &RgbImage) -> Gray {
        strip(img, 700, 40, 510, 28)
    }

    #[test]
    fn compass_of_a_frame_against_itself_is_zero_with_score_one() {
        let img = load(WALK_01);
        let s = walk_strip(&img);
        let (shift, score) = compass_shift(&s, &s).unwrap();
        assert!(shift.abs() < 0.01, "shift {shift}");
        assert!((score - 1.0).abs() < 1e-4, "score {score}");
    }

    #[test]
    fn compass_detects_a_synthetic_offset_of_twenty_pixels() {
        let img = load(HUD_1080);
        let reference = strip(&img, 700, 45, 400, 30);
        // Cropping 20 px further right puts the content 20 px further left.
        let current = strip(&img, 720, 45, 400, 30);
        let (shift, score) = compass_shift(&reference, &current).unwrap();
        assert!((shift.abs() - 20.0).abs() <= 1.0, "shift {shift}");
        assert!(shift < 0.0, "content moved left, so the shift is negative: {shift}");
        assert!(score > 0.95, "score {score}");
    }

    #[test]
    fn compass_between_real_frames_matches_the_visual_step() {
        // In frame 04 the labels sit about 65 px left of frame 01 (S moves from
        // x 980 to 915 on the 1328 px frame, read by eye and confirmed with numpy).
        let a = load(WALK_01);
        let b = load(WALK_04);
        let (shift, score) = compass_shift(&walk_strip(&a), &walk_strip(&b)).unwrap();
        eprintln!("compass 01 -> 04: shift {shift:.2} px, score {score:.3}");
        assert!(shift < 0.0, "labels moved left, so the shift is negative: {shift}");
        assert!((shift + 65.0).abs() <= 4.0, "shift {shift}");
        assert!(score > 0.85, "score {score}");
    }

    #[test]
    fn compass_frame_27_is_one_label_step_from_01_the_other_way() {
        // Not the same heading as 01 as the brief assumed: 27 has the labels about
        // 53 px right of 01, one 15 degree label step (checked by eye, S at 280 -> 333
        // in the stacked crops, and by numpy at score 0.91).
        let a = load(WALK_01);
        let c = load(WALK_27);
        let (shift, score) = compass_shift(&walk_strip(&a), &walk_strip(&c)).unwrap();
        eprintln!("compass 01 -> 27: shift {shift:.2} px, score {score:.3}");
        assert!((shift - 53.0).abs() <= 4.0, "shift {shift}");
        assert!(score > 0.85, "score {score}");
    }

    #[test]
    fn view_of_the_same_frame_is_aligned() {
        let v = view_of(&load(HUD_1080));
        let off = view_offset(&v, &v).unwrap();
        assert!((off.scale - 1.0).abs() < 1e-3, "{off:?}");
        assert!(off.dx.abs() < 0.5 && off.dy.abs() < 0.5, "{off:?}");
        assert!(off.score > 0.99, "{off:?}");
    }

    #[test]
    fn view_closer_by_eight_percent_has_scale_near_1_08() {
        let v = view_of(&load(HUD_1080));
        let closer = zoom(&v, 1.08);
        let off = view_offset(&v, &closer).unwrap();
        eprintln!("zoom 1.08: {off:?}");
        assert!((off.scale - 1.08).abs() <= 0.02, "{off:?}");
        assert!(off.dx.abs() <= 3.0, "{off:?}");
        assert!(off.score > 0.8, "{off:?}");
    }

    #[test]
    fn view_shifted_by_thirty_pixels_has_dx_near_thirty() {
        let v = view_of(&load(HUD_1080));
        let shifted = slide(&v, 30);
        let off = view_offset(&v, &shifted).unwrap();
        eprintln!("shift 30: {off:?}");
        assert!((off.dx - 30.0).abs() <= 3.0, "{off:?}");
        assert!((off.scale - 1.0).abs() <= 0.02, "{off:?}");
        assert!(off.score > 0.8, "{off:?}");
    }

    #[test]
    fn unrelated_picture_scores_below_the_lost_threshold() {
        let v = view_of(&load(HUD_1080));
        let other = view_of(&load(UNRELATED));
        let off = view_offset(&v, &other).unwrap();
        eprintln!("unrelated view: {off:?}");
        assert!(off.score < 0.45, "{off:?}");
    }

    #[test]
    fn flat_views_cannot_be_compared() {
        let flat = Gray { w: VIEW_W, h: VIEW_H, px: vec![90; (VIEW_W * VIEW_H) as usize] };
        let v = view_of(&load(HUD_1080));
        assert!(view_offset(&flat, &v).is_none());
        assert!(compass_shift(&flat, &flat).is_none());
    }

    #[test]
    fn rng_is_deterministic_and_in_range() {
        let mut a = Rng::new(42);
        let mut b = Rng::new(42);
        for _ in 0..100 {
            assert_eq!(a.next_u64(), b.next_u64());
        }
        let mut r = Rng::new(7);
        for _ in 0..1000 {
            let v = r.range(-3, 5);
            assert!((-3..=5).contains(&v));
        }
        assert_ne!(Rng::new(0).next_u64(), 0, "a zero seed still works");
    }

    #[test]
    fn walks_are_short_and_use_only_wasd_and_bounded_holds() {
        let mut rng = Rng::new(99);
        for _ in 0..200 {
            let walk = plan_walk(&mut rng);
            let holds: Vec<(u32, u64)> = walk
                .iter()
                .filter_map(|m| match *m {
                    Move::Hold(k, ms) => Some((k, ms)),
                    Move::Turn(_) => None,
                })
                .collect();
            assert!((2..=5).contains(&holds.len()), "{} steps", holds.len());
            for (k, ms) in holds {
                assert!([keys::VK_W, keys::VK_A, keys::VK_S, keys::VK_D].contains(&k));
                assert!((250..=900).contains(&ms));
            }
            for m in &walk {
                if let Move::Turn(t) = m {
                    assert!((-150..=150).contains(t) && *t != 0);
                }
            }
        }
    }

    #[test]
    fn inverse_mirrors_the_walk_and_undoes_itself() {
        let mut rng = Rng::new(5);
        let walk = plan_walk(&mut rng);
        let back = inverse(&walk);
        assert_eq!(inverse(&back), walk, "inverting twice gives the walk back");
        assert_eq!(back.len(), walk.len());
        for (f, b) in walk.iter().rev().zip(back.iter()) {
            match (f, b) {
                (Move::Turn(t), Move::Turn(u)) => assert_eq!(*t, -*u),
                (Move::Hold(k, ms), Move::Hold(j, ns)) => {
                    assert_eq!(ms, ns);
                    assert_eq!(*j, opposite(*k));
                }
                _ => panic!("kinds must match: {f:?} vs {b:?}"),
            }
        }
    }
}
