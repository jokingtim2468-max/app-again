use serde::{Deserialize, Serialize};

pub const FP_W: usize = 32;
pub const FP_H: usize = 16;
const CHANGE_THRESHOLD: f32 = 0.25;
pub const MATCH_THRESHOLD: f32 = 0.25;
const MIN_MARGIN: f32 = 1.3;
const COLOR_TOLERANCE: f32 = 40.0;
const BLANK_STD: f32 = 4.0;
/// Slightly inside the diamond's edge so anti-aliased borders and the video behind are excluded.
const DIAMOND: f32 = 0.92;
pub const STABLE_FRAMES: u32 = 3;

pub type Fingerprint = Vec<f32>;

/// The result badge is a diamond centred in the watch box. Only pixels inside it are read,
/// so the live video showing in the box's corners never matters. A rectangular badge
/// still works because the diamond lies inside it and covers the number.
fn in_diamond(x: f32, y: f32, w: f32, h: f32) -> bool {
    ((2.0 * x / w) - 1.0).abs() + ((2.0 * y / h) - 1.0).abs() <= DIAMOND
}

fn diamond_cells() -> Vec<(usize, usize)> {
    (0..FP_H)
        .flat_map(|fy| (0..FP_W).map(move |fx| (fx, fy)))
        .filter(|&(fx, fy)| in_diamond(fx as f32 + 0.5, fy as f32 + 0.5, FP_W as f32, FP_H as f32))
        .collect()
}

/// Brightness-normalised grayscale shape of the diamond, followed by its mean R, G, B
/// (so a green 0 never matches a red 5). None when the diamond is blank.
pub fn fingerprint(rgba: &[u8], w: usize, h: usize) -> Option<Fingerprint> {
    if w == 0 || h == 0 || rgba.len() < w * h * 4 {
        return None;
    }
    let (wf, hf) = (w as f32, h as f32);
    let mut out = Vec::new();
    let (mut rgb, mut n_rgb) = ([0f64; 3], 0f64);
    for (fx, fy) in diamond_cells() {
        let (y0, x0) = (fy * h / FP_H, fx * w / FP_W);
        let y1 = ((fy + 1) * h / FP_H).max(y0 + 1).min(h);
        let x1 = ((fx + 1) * w / FP_W).max(x0 + 1).min(w);
        let (mut sum, mut cnt) = (0f32, 0f32);
        for y in y0..y1 {
            for x in x0..x1 {
                if !in_diamond(x as f32 + 0.5, y as f32 + 0.5, wf, hf) {
                    continue;
                }
                let i = (y * w + x) * 4;
                sum += 0.299 * rgba[i] as f32 + 0.587 * rgba[i + 1] as f32 + 0.114 * rgba[i + 2] as f32;
                cnt += 1.0;
                for c in 0..3 {
                    rgb[c] += rgba[i + c] as f64;
                }
                n_rgb += 1.0;
            }
        }
        if cnt == 0.0 {
            let i = (((y0 + y1) / 2).min(h - 1) * w + ((x0 + x1) / 2).min(w - 1)) * 4;
            sum = 0.299 * rgba[i] as f32 + 0.587 * rgba[i + 1] as f32 + 0.114 * rgba[i + 2] as f32;
            cnt = 1.0;
        }
        out.push(sum / cnt);
    }
    let mean = out.iter().sum::<f32>() / out.len() as f32;
    let std = (out.iter().map(|v| (v - mean).powi(2)).sum::<f32>() / out.len() as f32).sqrt();
    if std < BLANK_STD || n_rgb == 0.0 {
        return None;
    }
    let mut fp: Fingerprint = out.iter().map(|v| (v - mean) / std).collect();
    fp.extend(rgb.iter().map(|c| (*c / n_rgb) as f32));
    Some(fp)
}

/// True when the diamond is mostly one flat red, green or near-black colour with some white
/// (the number) on it. Live video, the wheel and the table fail this.
pub fn looks_like_result(rgba: &[u8], w: usize, h: usize) -> bool {
    if w == 0 || h == 0 || rgba.len() < w * h * 4 {
        return false;
    }
    let (wf, hf) = (w as f32, h as f32);
    let (mut red, mut green, mut dark, mut white, mut total) = (0usize, 0usize, 0usize, 0usize, 0usize);
    for y in 0..h {
        for x in 0..w {
            if !in_diamond(x as f32 + 0.5, y as f32 + 0.5, wf, hf) {
                continue;
            }
            total += 1;
            let i = (y * w + x) * 4;
            let (r, g, b) = (rgba[i] as i32, rgba[i + 1] as i32, rgba[i + 2] as i32);
            if r.min(g).min(b) > 190 {
                white += 1;
            } else if r > 130 && g < 90 && b < 100 && r > g + 60 {
                red += 1;
            } else if g > 110 && r < 100 && g > r + 40 && g > b + 20 {
                green += 1;
            } else if r.max(g).max(b) < 70 {
                dark += 1;
            }
        }
    }
    let t = total.max(1) as f32;
    let badge = red.max(green).max(dark) as f32 / t;
    let white = white as f32 / t;
    badge >= 0.50 && (0.02..=0.45).contains(&white)
}

pub fn distance(a: &[f32], b: &[f32]) -> f32 {
    if a.len() != b.len() || a.is_empty() {
        return f32::MAX;
    }
    let n = a.len().saturating_sub(3);
    let shape = a[..n].iter().zip(&b[..n]).map(|(x, y)| (x - y).abs()).sum::<f32>() / n as f32;
    let color_off = a[n..].iter().zip(&b[n..]).any(|(x, y)| (x - y).abs() > COLOR_TOLERANCE);
    if color_off { shape + 10.0 } else { shape }
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Templates {
    pub items: Vec<(u8, Fingerprint)>,
    /// Screens the user said are not results; anything close to one is ignored.
    pub ignored: Vec<Fingerprint>,
}

impl Templates {
    pub fn add(&mut self, number: u8, fp: Fingerprint) {
        if self.items.iter().filter(|(n, _)| *n == number).count() >= 5 {
            if let Some(i) = self.items.iter().position(|(n, _)| *n == number) {
                self.items.remove(i);
            }
        }
        self.items.push((number, fp));
    }

    pub fn add_ignored(&mut self, fp: Fingerprint) {
        if self.ignored.len() >= 50 {
            self.ignored.remove(0);
        }
        self.ignored.push(fp);
    }

    pub fn is_ignored(&self, fp: &[f32]) -> bool {
        self.ignored.iter().any(|t| distance(fp, t) < MATCH_THRESHOLD)
    }

    pub fn known_numbers(&self) -> usize {
        let mut v: Vec<u8> = self.items.iter().map(|(n, _)| *n).collect();
        v.sort();
        v.dedup();
        v.len()
    }

    /// Best match, only if it is close and clearly closer than any other number.
    pub fn classify(&self, fp: &[f32]) -> Option<(u8, f32)> {
        let mut best = [f32::MAX; 37];
        for (n, t) in &self.items {
            let i = *n as usize;
            if i < 37 {
                best[i] = best[i].min(distance(fp, t));
            }
        }
        let mut order: Vec<usize> = (0..37).filter(|&i| best[i] < f32::MAX).collect();
        order.sort_by(|a, b| best[*a].total_cmp(&best[*b]));
        let first = *order.first()?;
        let d = best[first];
        let second = order.get(1).map_or(f32::MAX, |&i| best[i]);
        crate::util::log(&format!("Match: best {first} score {d:.3}, next {}", if second < f32::MAX { format!("{} score {second:.3}", order[1]) } else { "none".into() }));
        (d < MATCH_THRESHOLD && second > d * MIN_MARGIN).then_some((first as u8, d))
    }
}

/// Emits a fingerprint once each time the watched region changes and then holds still.
#[derive(Default)]
pub struct Detector {
    last: Option<Fingerprint>,
    stable: u32,
    reported: Option<Fingerprint>,
}

impl Detector {
    pub fn feed(&mut self, fp: Option<Fingerprint>) -> Option<Fingerprint> {
        let Some(fp) = fp else {
            self.last = None;
            self.stable = 0;
            self.reported = None;
            return None;
        };
        match &self.last {
            Some(l) if distance(l, &fp) < CHANGE_THRESHOLD => self.stable += 1,
            _ => self.stable = 0,
        }
        self.last = Some(fp.clone());
        if self.stable + 1 == STABLE_FRAMES {
            let is_new = self.reported.as_ref().map_or(true, |r| distance(r, &fp) >= CHANGE_THRESHOLD);
            if is_new {
                self.reported = Some(fp.clone());
                return Some(fp);
            }
        }
        None
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn img(w: usize, h: usize, f: impl Fn(usize, usize) -> u8) -> Vec<u8> {
        let mut v = Vec::with_capacity(w * h * 4);
        for y in 0..h {
            for x in 0..w {
                let g = f(x, y);
                v.extend([g, g, g, 255]);
            }
        }
        v
    }

    fn bar_left(x: usize, _: usize) -> u8 { if x < 20 { 250 } else { 10 } }
    fn bar_right(x: usize, _: usize) -> u8 { if x > 40 { 250 } else { 10 } }

    #[test]
    fn blank_region_gives_none() {
        assert!(fingerprint(&img(48, 24, |_, _| 100), 48, 24).is_none());
    }

    #[test]
    fn brightness_does_not_matter() {
        let a = fingerprint(&img(48, 24, bar_left), 48, 24).unwrap();
        let b = fingerprint(&img(48, 24, |x, y| bar_left(x, y) / 2 + 20), 48, 24).unwrap();
        assert!(distance(&a, &b) < 0.05);
    }

    #[test]
    fn classify_learned_template() {
        let mut t = Templates::default();
        t.add(7, fingerprint(&img(48, 24, bar_left), 48, 24).unwrap());
        t.add(22, fingerprint(&img(48, 24, bar_right), 48, 24).unwrap());
        let q = fingerprint(&img(96, 48, |x, y| bar_left(x / 2, y / 2)), 96, 48).unwrap();
        assert_eq!(t.classify(&q).map(|r| r.0), Some(7));
    }

    #[test]
    fn same_shape_different_color_does_not_match() {
        let red: Vec<u8> = (0..48 * 24).flat_map(|i| if i % 48 < 20 { [250, 200, 200, 255] } else { [200, 30, 45, 255] }).collect();
        let green: Vec<u8> = (0..48 * 24).flat_map(|i| if i % 48 < 20 { [200, 250, 200, 255] } else { [22, 163, 74, 255] }).collect();
        let mut t = Templates::default();
        t.add(5, fingerprint(&red, 48, 24).unwrap());
        assert!(t.classify(&fingerprint(&green, 48, 24).unwrap()).is_none());
        assert_eq!(t.classify(&fingerprint(&red, 48, 24).unwrap()).map(|r| r.0), Some(5));
    }

    #[test]
    fn ambiguous_match_asks_instead_of_guessing() {
        let fp = fingerprint(&img(48, 24, bar_left), 48, 24).unwrap();
        let mut t = Templates::default();
        t.add(11, fp.clone());
        t.add(13, fp.clone());
        assert!(t.classify(&fp).is_none());
    }

    fn badge(w: usize, h: usize, bg: [u8; 3]) -> Vec<u8> {
        let mut v = Vec::new();
        for y in 0..h {
            for x in 0..w {
                let digit = (w / 3..w / 3 + w / 8).contains(&x) && (h / 5..h * 4 / 5).contains(&y);
                let c = if digit { [255, 255, 255] } else { bg };
                v.extend([c[0], c[1], c[2], 255]);
            }
        }
        v
    }

    /// Diamond badge with a white "digit" bar in the middle; corners filled by `corner(x, y)`.
    fn diamond(w: usize, h: usize, bg: [u8; 3], corner: impl Fn(usize, usize) -> [u8; 3]) -> Vec<u8> {
        let mut v = Vec::new();
        for y in 0..h {
            for x in 0..w {
                let c = if !in_diamond(x as f32 + 0.5, y as f32 + 0.5, w as f32, h as f32) {
                    corner(x, y)
                } else if (w * 2 / 5..w / 2).contains(&x) && (h / 3..h * 2 / 3).contains(&y) {
                    [255, 255, 255]
                } else {
                    bg
                };
                v.extend([c[0], c[1], c[2], 255]);
            }
        }
        v
    }

    #[test]
    fn diamond_badge_over_live_video_is_a_result() {
        let video = |x: usize, y: usize| [(x * 37 % 255) as u8, (y * 91 % 255) as u8, ((x + y) * 13 % 255) as u8];
        for bg in [[200, 30, 45], [22, 163, 74], [30, 30, 36]] {
            assert!(looks_like_result(&diamond(160, 160, bg, video), 160, 160), "{bg:?}");
        }
    }

    #[test]
    fn same_diamond_matches_whatever_video_is_in_the_corners() {
        let a = diamond(160, 160, [200, 30, 45], |x, y| [(x * 37 % 255) as u8, (y * 91 % 255) as u8, 90]);
        let b = diamond(160, 160, [200, 30, 45], |x, y| [(y * 11 % 255) as u8, 250, (x * 5 % 255) as u8]);
        let (fa, fb) = (fingerprint(&a, 160, 160).unwrap(), fingerprint(&b, 160, 160).unwrap());
        assert!(distance(&fa, &fb) < 0.05, "{}", distance(&fa, &fb));
        let mut t = Templates::default();
        t.add(5, fa);
        assert_eq!(t.classify(&fb).map(|r| r.0), Some(5));
    }

    #[test]
    fn result_badges_are_recognised_as_results() {
        for bg in [[200, 30, 45], [22, 163, 74], [30, 30, 36]] {
            assert!(looks_like_result(&badge(120, 60, bg), 120, 60), "{bg:?}");
        }
    }

    #[test]
    fn video_like_scenes_are_not_results() {
        let noisy: Vec<u8> = (0..120 * 60).flat_map(|i| {
            let v = ((i * 7919) % 255) as u8;
            [v, v.wrapping_mul(3), v / 2 + 60, 255]
        }).collect();
        assert!(!looks_like_result(&noisy, 120, 60));
        assert!(!looks_like_result(&badge(120, 60, [120, 90, 60]), 120, 60));
        assert!(!looks_like_result(&vec![30; 120 * 60 * 4], 120, 60));
    }

    #[test]
    fn ignored_screens_stay_ignored() {
        let fp = fingerprint(&img(48, 24, bar_left), 48, 24).unwrap();
        let mut t = Templates::default();
        assert!(!t.is_ignored(&fp));
        t.add_ignored(fp.clone());
        assert!(t.is_ignored(&fp));
    }

    #[test]
    fn template_store_caps_per_number() {
        let mut t = Templates::default();
        for _ in 0..8 {
            t.add(3, vec![1.0]);
        }
        let _ = t.classify(&[1.0]);
        assert_eq!(t.items.len(), 5);
        assert_eq!(t.known_numbers(), 1);
    }

    #[test]
    fn detector_fires_once_per_settled_change() {
        let a = fingerprint(&img(48, 24, bar_left), 48, 24);
        let b = fingerprint(&img(48, 24, bar_right), 48, 24);
        let mut d = Detector::default();
        let mut fired = 0;
        for fp in [&a, &a, &a, &a, &a, &b, &b, &b, &b, &None, &b, &b, &b] {
            if d.feed(fp.clone()).is_some() {
                fired += 1;
            }
        }
        // a settles, b settles, blank, b settles again (same number spun twice)
        assert_eq!(fired, 3);
    }
}
