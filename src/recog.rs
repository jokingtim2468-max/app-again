use serde::{Deserialize, Serialize};

pub const FP_W: usize = 32;
pub const FP_H: usize = 16;
const SHAPE_LEN: usize = FP_W * FP_H;
const CHANGE_THRESHOLD: f32 = 0.25;
pub const MATCH_THRESHOLD: f32 = 0.25;
const MIN_MARGIN: f32 = 1.3;
const COLOR_TOLERANCE: f32 = 40.0;
const BLANK_STD: f32 = 4.0;
pub const STABLE_FRAMES: u32 = 3;

pub type Fingerprint = Vec<f32>;

/// Downscale an RGBA region to a brightness-normalised grayscale shape, followed by the
/// region's mean R, G, B (so a green 0 never matches a red 5). None when the region is blank.
pub fn fingerprint(rgba: &[u8], w: usize, h: usize) -> Option<Fingerprint> {
    if w == 0 || h == 0 || rgba.len() < w * h * 4 {
        return None;
    }
    let mut out = vec![0f32; SHAPE_LEN];
    let mut rgb = [0f64; 3];
    for px in rgba[..w * h * 4].chunks_exact(4) {
        for c in 0..3 {
            rgb[c] += px[c] as f64;
        }
    }
    for fy in 0..FP_H {
        let y0 = fy * h / FP_H;
        let y1 = ((fy + 1) * h / FP_H).max(y0 + 1);
        for fx in 0..FP_W {
            let x0 = fx * w / FP_W;
            let x1 = ((fx + 1) * w / FP_W).max(x0 + 1);
            let (mut sum, mut cnt) = (0f32, 0f32);
            for y in y0..y1.min(h) {
                for x in x0..x1.min(w) {
                    let i = (y * w + x) * 4;
                    sum += 0.299 * rgba[i] as f32 + 0.587 * rgba[i + 1] as f32 + 0.114 * rgba[i + 2] as f32;
                    cnt += 1.0;
                }
            }
            out[fy * FP_W + fx] = if cnt > 0.0 { sum / cnt } else { 0.0 };
        }
    }
    let mean = out.iter().sum::<f32>() / out.len() as f32;
    let std = (out.iter().map(|v| (v - mean).powi(2)).sum::<f32>() / out.len() as f32).sqrt();
    if std < BLANK_STD {
        return None;
    }
    let mut fp: Fingerprint = out.iter().map(|v| (v - mean) / std).collect();
    fp.extend(rgb.iter().map(|c| (*c / (w * h) as f64) as f32));
    Some(fp)
}

pub fn distance(a: &[f32], b: &[f32]) -> f32 {
    if a.len() != b.len() || a.is_empty() {
        return f32::MAX;
    }
    let n = a.len().min(SHAPE_LEN);
    let shape = a[..n].iter().zip(&b[..n]).map(|(x, y)| (x - y).abs()).sum::<f32>() / n as f32;
    let color_off = a[n..].iter().zip(&b[n..]).any(|(x, y)| (x - y).abs() > COLOR_TOLERANCE);
    if color_off { shape + 10.0 } else { shape }
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct Templates {
    pub items: Vec<(u8, Fingerprint)>,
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
