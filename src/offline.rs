//! Offline video pipeline: find result banners in extracted frames, then train from labels.
//!
//! roulette-tracker --analyze <frames_dir> <fps> <x> <y> <w> <h> <out_dir>
//! roulette-tracker --train <out_dir> <labels>      labels: "17,5,x,32" (x = not a result)

use crate::predict;
use crate::recog::{self, Detector, Templates};
use crate::stats::Spin;
use crate::util;
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};

#[derive(Serialize, Deserialize)]
pub struct Event {
    pub index: usize,
    /// Real-time seconds from the start of the video when the banner had settled.
    pub t: f64,
    /// When the badge first passed the result check (end of the opening animation).
    pub badge_from: f64,
    /// How long the badge stayed on screen.
    pub badge_secs: f64,
    pub image: String,
    pub fp: Vec<f32>,
}

fn frames(dir: &Path) -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = std::fs::read_dir(dir)
        .map(|r| r.flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|e| e == "png" || e == "jpg")).collect())
        .unwrap_or_default();
    v.sort();
    v
}

fn crop(img: &image::RgbaImage, x: u32, y: u32, w: u32, h: u32) -> (usize, usize, Vec<u8>) {
    let w = w.min(img.width().saturating_sub(x));
    let h = h.min(img.height().saturating_sub(y));
    let sub = image::imageops::crop_imm(img, x, y, w, h).to_image();
    (w as usize, h as usize, sub.into_raw())
}

pub fn analyze(frames_dir: &Path, fps: f64, (x, y, w, h): (u32, u32, u32, u32), out: &Path) -> Result<Vec<Event>, String> {
    std::fs::create_dir_all(out).map_err(|e| e.to_string())?;
    let list = frames(frames_dir);
    if list.is_empty() {
        return Err(format!("no frames in {}", frames_dir.display()));
    }
    let mut det = Detector::default();
    let mut events: Vec<Event> = Vec::new();
    let mut badge_start: Option<f64> = None;
    for (i, path) in list.iter().enumerate() {
        let t = i as f64 / fps;
        let img = image::open(path).map_err(|e| format!("{}: {e}", path.display()))?.to_rgba8();
        let (cw, ch, px) = crop(&img, x, y, w, h);
        let is_badge = recog::looks_like_result(&px, cw, ch);
        match (is_badge, badge_start) {
            (true, None) => badge_start = Some(t),
            (false, Some(s)) => {
                if let Some(ev) = events.last_mut().filter(|e| e.badge_from >= s) {
                    ev.badge_secs = t - s;
                }
                badge_start = None;
            }
            _ => {}
        }
        if let Some(fp) = det.feed(recog::fingerprint(&px, cw, ch)) {
            if is_badge {
                let index = events.len();
                let name = format!("event_{index:03}.png");
                image::RgbaImage::from_raw(cw as u32, ch as u32, px).ok_or("bad crop")?.save(out.join(&name)).map_err(|e| e.to_string())?;
                events.push(Event { index, t, badge_from: badge_start.unwrap_or(t), badge_secs: 0.0, image: name, fp });
            }
        }
    }
    util::save_json(&out.join("events.json"), &events).map_err(|e| e.to_string())?;
    Ok(events)
}

#[derive(Default)]
pub struct Report {
    pub text: String,
}

impl Report {
    fn line(&mut self, s: impl AsRef<str>) {
        self.text.push_str(s.as_ref());
        self.text.push('\n');
    }
}

fn median(v: &mut [f64]) -> f64 {
    if v.is_empty() {
        return 0.0;
    }
    v.sort_by(|a, b| a.total_cmp(b));
    v[v.len() / 2]
}

pub fn train(out: &Path, labels: &str, lobby: &str) -> Result<Report, String> {
    let events: Vec<Event> = serde_json::from_slice(&std::fs::read(out.join("events.json")).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    let labels: Vec<&str> = labels.split(',').map(str::trim).filter(|s| !s.is_empty()).collect();
    if labels.len() != events.len() {
        return Err(format!("{} labels for {} events", labels.len(), events.len()));
    }
    let mut templates = Templates::default();
    let mut results: Vec<(f64, u8, f64)> = Vec::new();
    for (ev, lab) in events.iter().zip(&labels) {
        match lab.parse::<u8>() {
            Ok(n) if n < 37 => {
                templates.add(n, ev.fp.clone());
                results.push((ev.t, n, ev.badge_secs));
            }
            _ => templates.add_ignored(ev.fp.clone()),
        }
    }
    let history: Vec<Spin> = results
        .iter()
        .map(|&(t, n, _)| Spin { number: n, lobby: lobby.into(), predicted: vec![], time: format!("video {:02}:{:02}", (t as u64) / 60, (t as u64) % 60) })
        .collect();
    util::save_json(&out.join("templates.json"), &templates).map_err(|e| e.to_string())?;
    util::save_json(&out.join("history.json"), &history).map_err(|e| e.to_string())?;

    let mut r = Report::default();
    let nums: Vec<u8> = results.iter().map(|r| r.1).collect();
    r.line(format!("Results ({}): {:?}", nums.len(), nums));
    r.line(format!("Numbers learned: {} distinct, ignored screens: {}", templates.known_numbers(), templates.ignored.len()));
    let gaps: Vec<f64> = results.windows(2).map(|w| w[1].0 - w[0].0).collect();
    if !gaps.is_empty() {
        let (lo, hi) = (gaps.iter().cloned().fold(f64::MAX, f64::min), gaps.iter().cloned().fold(0.0, f64::max));
        r.line(format!("Real time between results: min {lo:.1}s, median {:.1}s, max {hi:.1}s", median(&mut gaps.clone())));
        r.line(format!("  each gap: {}", gaps.iter().map(|g| format!("{g:.1}")).collect::<Vec<_>>().join(" ")));
    }
    let mut shown: Vec<f64> = results.iter().map(|r| r.2).filter(|d| *d > 0.0).collect();
    if !shown.is_empty() {
        r.line(format!("Banner on screen: median {:.1}s", median(&mut shown)));
    }
    let p = predict::run(&nums);
    r.line("Detectors (walk-forward, last 20 spins):");
    for s in &p.scores {
        r.line(format!("  {:<50} {}/{} correct", s.kind.label(), s.hits, s.tries));
    }
    r.line(if p.calibrated {
        format!("CALIBRATED: {:?}, next number {:?}", p.signature, p.number)
    } else {
        format!("Not calibrated: no simple pattern in {} results", nums.len())
    });
    std::fs::write(out.join("report.txt"), &r.text).map_err(|e| e.to_string())?;
    Ok(r)
}

/// Handles the command-line modes. Returns true when one ran (the GUI should not start).
pub fn run_cli() -> bool {
    let a: Vec<String> = std::env::args().collect();
    let num = |i: usize| a.get(i).and_then(|s| s.parse::<f64>().ok());
    match a.get(1).map(String::as_str) {
        Some("--analyze") => {
            let parsed = (|| Some((PathBuf::from(a.get(2)?), num(3)?, (num(4)? as u32, num(5)? as u32, num(6)? as u32, num(7)? as u32), PathBuf::from(a.get(8)?))))();
            match parsed {
                Some((dir, fps, region, out)) => match analyze(&dir, fps, region, &out) {
                    Ok(ev) => {
                        for e in &ev {
                            println!("{:>3}  t={:>7.1}s  badge from {:.1}s  {}", e.index, e.t, e.badge_from, e.image);
                        }
                        println!("{} result banners found", ev.len());
                    }
                    Err(e) => eprintln!("ERROR {e}"),
                },
                None => eprintln!("usage: --analyze <frames_dir> <fps> <x> <y> <w> <h> <out_dir>"),
            }
            true
        }
        Some("--train") => {
            match (a.get(2), a.get(3)) {
                (Some(out), Some(labels)) => match train(Path::new(out), labels, a.get(4).map_or("Video", String::as_str)) {
                    Ok(r) => print!("{}", r.text),
                    Err(e) => eprintln!("ERROR {e}"),
                },
                _ => eprintln!("usage: --train <out_dir> <labels like 17,5,x,32> [lobby]"),
            }
            true
        }
        Some("--detect") => {
            let nums: Vec<u8> = a.get(2).map_or(vec![], |s| s.split(',').filter_map(|x| x.trim().parse().ok()).filter(|n| *n < 37).collect());
            let p = predict::run(&nums);
            println!("Results ({}): {:?}", nums.len(), nums);
            for s in &p.scores {
                println!("  {:<50} {}/{} correct", s.kind.label(), s.hits, s.tries);
            }
            println!("{}", if p.calibrated { format!("CALIBRATED: {:?}, next {:?}", p.signature, p.number) } else { "Not calibrated".into() });
            true
        }
        _ => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn train_rejects_label_count_mismatch() {
        let dir = std::env::temp_dir().join(format!("rt_off_{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        util::save_json(&dir.join("events.json"), &Vec::<Event>::new()).unwrap();
        assert!(train(&dir, "5", "V").is_err());
        let _ = std::fs::remove_dir_all(dir);
    }
}
