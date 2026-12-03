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
        .map(|&(t, n, _)| Spin { number: n, lobby: lobby.into(), time: format!("video {:02}:{:02}", (t as u64) / 60, (t as u64) % 60), ..Default::default() })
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

/// Spin results extracted from one video, stored in the repo under data/spins/.
#[derive(Serialize, Deserialize, Default)]
#[serde(default)]
pub struct SpinFile {
    pub video_id: String,
    pub title: String,
    pub channel: String,
    pub source: String,
    pub fetched: String,
    /// Unbroken runs of consecutive spins; a cut, a break or an unreadable number starts a new run.
    pub runs: Vec<Vec<u8>>,
    pub raw: String,
}

/// Parse a markdown spin table (as vidIQ returns it) into runs of consecutive results.
/// Rows mentioning CUT or BREAK, unreadable numbers, and numbers whose stated colour
/// contradicts the wheel all end the current run, so a run never bridges a gap.
pub fn parse_table(md: &str) -> Vec<Vec<u8>> {
    let rows: Vec<Vec<String>> = md
        .lines()
        .map(str::trim)
        .filter(|l| l.starts_with('|'))
        .map(|l| l.trim_matches('|').split('|').map(|c| c.trim().to_lowercase()).collect())
        .collect();
    let Some(header) = rows.first() else { return Vec::new() };
    let num_col = header.iter().position(|h| h.contains("number")).unwrap_or(2);
    let col_col = header.iter().position(|h| h.contains("colo"));
    let (mut runs, mut cur): (Vec<Vec<u8>>, Vec<u8>) = (Vec::new(), Vec::new());
    let flush = |cur: &mut Vec<u8>, runs: &mut Vec<Vec<u8>>| {
        if !cur.is_empty() {
            runs.push(std::mem::take(cur));
        }
    };
    for row in rows.iter().skip(1) {
        if row.iter().all(|c| c.chars().all(|ch| matches!(ch, '-' | ':' | ' '))) {
            continue;
        }
        if row.iter().any(|c| c.contains("cut") || c.contains("break")) {
            flush(&mut cur, &mut runs);
            continue;
        }
        let n = row.get(num_col).and_then(|c| c.parse::<u8>().ok()).filter(|n| *n < 37);
        let colour_ok = |n: u8| {
            let Some(c) = col_col.and_then(|i| row.get(i)) else { return true };
            let want = match crate::stats::color(n) {
                crate::stats::Color::Red => "red",
                crate::stats::Color::Black => "black",
                crate::stats::Color::Green => "green",
            };
            !["red", "black", "green"].iter().any(|w| c.contains(w)) || c.contains(want)
        };
        match n {
            Some(n) if colour_ok(n) => cur.push(n),
            _ => flush(&mut cur, &mut runs),
        }
    }
    flush(&mut cur, &mut runs);
    runs
}

/// Test wheels with hidden habits, for checking whether the predictor finds and uses an edge.
pub const ENGINES: [&str; 5] = ["fair", "drift", "follow", "playlist", "hot-sector"];

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    fn below(&mut self, n: u64) -> u64 {
        self.next() % n
    }
    fn chance(&mut self, p: f64) -> bool {
        (self.next() % 1_000_000) as f64 / 1_000_000.0 < p
    }
}

/// Next result of a test wheel. Every habit is partial, so most spins are still random.
fn engine_spin(engine: &str, h: &[u8], rng: &mut Rng, partner: &[u8; 37], playlist: &[u8]) -> u8 {
    use crate::stats::{wheel_index, POCKETS, WHEEL_ORDER};
    let random = |rng: &mut Rng| rng.below(37) as u8;
    match (engine, h.last()) {
        ("drift", Some(&last)) if rng.chance(0.25) => WHEEL_ORDER[(wheel_index(last) + 12) % POCKETS],
        ("follow", Some(&last)) if rng.chance(0.30) => partner[last as usize],
        ("playlist", _) if rng.chance(0.70) => playlist[h.len() % playlist.len()],
        ("hot-sector", _) => {
            // Pockets 0..5 of the wheel order count twice: 42 equal slots in total.
            let slot = rng.below(42) as usize;
            if slot < 37 { WHEEL_ORDER[slot] } else { WHEEL_ORDER[slot - 37] }
        }
        _ => random(rng),
    }
}

pub struct SimResult {
    pub engine: String,
    pub spins: usize,
    pub practice: crate::stats::Practice,
    pub outside: crate::stats::Practice,
    pub top1: usize,
    pub top5: usize,
    pub calibrated_spins: usize,
}

/// Play `n` spins of a test wheel through the real predictor and practice bets.
pub fn simulate(engine: &str, n: usize, seed: u64) -> SimResult {
    let mut rng = Rng(seed.max(1));
    let mut partner = [0u8; 37];
    for (i, p) in partner.iter_mut().enumerate() {
        *p = ((i * 17 + 5) % 37) as u8;
    }
    let playlist: Vec<u8> = (0..20).map(|_| rng.below(37) as u8).collect();
    let (mut h, mut spins) = (Vec::<u8>::new(), Vec::<Spin>::new());
    let (mut top1, mut top5, mut calibrated_spins) = (0, 0, 0);
    for _ in 0..n {
        let pred = predict::run(&h);
        let bet = crate::stats::practice_bet(&pred.picks, 2, true);
        let outside = if pred.picks.is_empty() { String::new() } else { crate::stats::best_outside(&pred.probs).0.label() };
        let number = engine_spin(engine, &h, &mut rng, &partner, &playlist);
        if pred.picks.first() == Some(&number) {
            top1 += 1;
        }
        if pred.picks.contains(&number) {
            top5 += 1;
        }
        if pred.calibrated {
            calibrated_spins += 1;
        }
        spins.push(Spin { number, bet, outside, ..Default::default() });
        h.push(number);
    }
    SimResult { engine: engine.into(), spins: n, practice: crate::stats::practice_summary(&spins), outside: crate::stats::outside_summary(&spins), top1, top5, calibrated_spins }
}

/// Chance on the top pick from which the bot "tells you" (5× luck).
pub const TELL_AT: f64 = 0.135;

/// One short session, spin by spin, as the app would show it.
pub fn session(engine: &str, n: usize, seed: u64) -> String {
    let mut rng = Rng(seed.max(1));
    let mut partner = [0u8; 37];
    for (i, p) in partner.iter_mut().enumerate() {
        *p = ((i * 17 + 5) % 37) as u8;
    }
    let playlist: Vec<u8> = (0..20).map(|_| rng.below(37) as u8).collect();
    let mut out = format!("Session on the {engine} wheel ({n} spins). Practice: 6 chips on numbers + 1 outside chip per spin.\n");
    out += "spin  result  top pick  chance  outside bet     numbers  outside   net\n";
    let (mut h, mut net, mut told_at) = (Vec::<u8>::new(), 0i64, None::<usize>);
    let (mut told, mut told_hits) = (0usize, 0usize);
    for i in 1..=n {
        let pred = predict::run(&h);
        let number = engine_spin(engine, &h, &mut rng, &partner, &playlist);
        let line = match pred.picks.first() {
            None => format!("{i:>4}  {number:>6}  warming up ({} of 3 spins)", h.len() + 1),
            Some(&top) => {
                let chance = pred.pick_chances.first().copied().unwrap_or(0.0);
                let bet = crate::stats::practice_bet(&pred.picks, 2, true);
                let (o, _) = crate::stats::best_outside(&pred.probs);
                let bnet = if bet.contains(&number) { crate::stats::STRAIGHT_RETURN } else { 0 } - bet.len() as i64;
                let onet = if o.covers(number) { o.returns() } else { 0 } - 1;
                net += bnet + onet;
                // Once it starts telling you, it keeps telling you for the rest of the session.
                let confident = told_at.is_some() || chance >= TELL_AT;
                if confident {
                    told += 1;
                    if top == number {
                        told_hits += 1;
                    }
                }
                let mut l = format!(
                    "{i:>4}  {number:>6}  {top:>8}  {:>5.0}%  {:<14} {:>+7}  {:>+7}  {:>+5}{}",
                    chance * 100.0,
                    o.label(),
                    bnet,
                    onet,
                    net,
                    if top == number { "  HIT" } else { "" }
                );
                if confident && told_at.is_none() {
                    told_at = Some(i);
                    l = format!("---- bot is confident from here: it starts telling you its pick ----\n{l}");
                }
                l
            }
        };
        out += &line;
        out += "\n";
        h.push(number);
    }
    out += &match told_at {
        Some(at) => format!("Confident from spin {at}: {told_hits} of {told} confident picks hit exactly (luck: {:.1}). Session net {net:+} chips.\n", told as f64 / 37.0),
        None => format!("Never confident: no edge found, so it never tells you a pick. Session net {net:+} chips (practice only).\n"),
    };
    out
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
        Some("--import-table") => {
            match (a.get(2), a.get(3), a.get(4)) {
                (Some(table), Some(id), Some(out)) => match std::fs::read_to_string(table) {
                    Ok(raw) => {
                        let runs = parse_table(&raw);
                        let f = SpinFile {
                            video_id: id.clone(),
                            title: a.get(5).cloned().unwrap_or_default(),
                            channel: a.get(6).cloned().unwrap_or_default(),
                            source: "vidiq_video_watch".into(),
                            fetched: chrono::Utc::now().format("%Y-%m-%d").to_string(),
                            runs,
                            raw,
                        };
                        let total: usize = f.runs.iter().map(Vec::len).sum();
                        match util::save_json(Path::new(out), &f) {
                            Ok(()) => println!("{id}: {total} spins in {} unbroken runs -> {out}", f.runs.len()),
                            Err(e) => eprintln!("ERROR {e}"),
                        }
                    }
                    Err(e) => eprintln!("ERROR {table}: {e}"),
                },
                _ => eprintln!("usage: --import-table <table.md> <video_id> <out.json> [title] [channel]"),
            }
            true
        }
        Some("--fp-dist") => {
            // Optional second box (args 8-11) for the second image, to compare two box placements.
            let load = |p: &str, k: usize| -> Option<(usize, usize, Vec<u8>)> {
                let img = image::open(p).ok()?.to_rgba8();
                let (x, y, w, h) = (num(k)? as u32, num(k + 1)? as u32, num(k + 2)? as u32, num(k + 3)? as u32);
                Some(crop(&img, x, y, w, h))
            };
            let k2 = if a.len() >= 12 { 8 } else { 4 };
            match (a.get(2).and_then(|p| load(p, 4)), a.get(3).and_then(|p| load(p, k2))) {
                (Some((w1, h1, p1)), Some((w2, h2, p2))) => match (recog::fingerprint(&p1, w1, h1), recog::fingerprint(&p2, w2, h2)) {
                    (Some(f1), Some(f2)) => println!("shape {:.3}  digits {:.3}", recog::distance(&f1, &f2), recog::digit_distance(&f1, &f2)),
                    _ => println!("blank"),
                },
                _ => eprintln!("usage: --fp-dist <img1> <img2> <x> <y> <w> <h>"),
            }
            true
        }
        Some("--detect-dir") => {
            let dir = PathBuf::from(a.get(2).map_or("data/spins", String::as_str));
            let mut files: Vec<PathBuf> = std::fs::read_dir(&dir).map(|r| r.flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|e| e == "json")).collect()).unwrap_or_default();
            files.sort();
            let (mut spins, mut tested, mut found) = (0, 0, 0);
            for p in files {
                let f: SpinFile = util::load_json(&p);
                for (i, run) in f.runs.iter().enumerate() {
                    spins += run.len();
                    if run.len() < 6 {
                        continue;
                    }
                    tested += 1;
                    let r = predict::run(run);
                    let best = r.best.as_ref().map_or("none".to_string(), |b| format!("{} {}/{}", b.kind.label(), b.hits, b.tries));
                    if r.calibrated {
                        found += 1;
                    }
                    println!("{} run {} ({} spins): {}{}", f.video_id, i + 1, run.len(), best, if r.calibrated { format!("  CALIBRATED {:?}", r.signature) } else { String::new() });
                }
            }
            println!("Total: {spins} spins, {tested} runs of 6+ tested, {found} with a pattern");
            true
        }
        Some("--session") => {
            let n = a.get(3).and_then(|x| x.parse().ok()).unwrap_or(30usize);
            let seed: u64 = a.get(4).and_then(|x| x.parse().ok()).unwrap_or(1);
            let engines: Vec<&str> = match a.get(2).map(String::as_str) {
                Some("all") | None => ENGINES.to_vec(),
                Some(e) => vec![e],
            };
            for e in engines {
                println!("{}", session(e, n, seed * 104_729));
            }
            true
        }
        Some("--simulate") => {
            let n = a.get(3).and_then(|x| x.parse().ok()).unwrap_or(2000usize);
            let seeds: u64 = a.get(4).and_then(|x| x.parse().ok()).unwrap_or(3);
            let engines: Vec<&str> = match a.get(2).map(String::as_str) {
                Some("all") | None => ENGINES.to_vec(),
                Some(e) => vec![e],
            };
            println!("{:<11} {:>6} {:>9} {:>9} {:>8} {:>10} {:>9}", "wheel", "spins", "top pick", "in top 5", "locked", "numbers", "outside");
            for e in engines {
                for seed in 1..=seeds {
                    let r = simulate(e, n, seed * 7919);
                    let p = &r.practice;
                    println!(
                        "{:<11} {:>6} {:>8.1}% {:>8.1}% {:>7.0}% {:>+9.1}% {:>+8.1}%",
                        r.engine,
                        r.spins,
                        r.top1 as f64 * 100.0 / r.spins as f64,
                        r.top5 as f64 * 100.0 / r.spins as f64,
                        r.calibrated_spins as f64 * 100.0 / r.spins as f64,
                        p.net() as f64 * 100.0 / p.staked.max(1) as f64,
                        r.outside.net() as f64 * 100.0 / r.outside.staked.max(1) as f64
                    );
                }
            }
            println!("Luck: top pick 2.7%, in top 5 13.5%; both practice columns average about -2.7% on a fair wheel.");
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
    fn table_splits_runs_at_cuts_unknowns_and_wrong_colours() {
        let md = "| # | Timestamp | Number | Colour | Confidence |\n|---|---|---|---|---|\n\
| 1 | 00:09 | 24 | Black | High |\n| 2 | 00:33 | 22 | Black | High |\n| CUT | | | | |\n\
| 3 | 01:00 | 11 | Black | High |\n| 4 | 01:20 | ? | Red | Low |\n| 5 | 01:40 | 30 | Red | High |\n\
| 6 | 02:00 | 5 | Black | High |\n| 7 | 02:20 | 0 | Green | High |";
        assert_eq!(parse_table(md), vec![vec![24, 22], vec![11], vec![30], vec![0]]);
    }

    #[test]
    fn fair_test_wheel_gives_no_edge_and_drift_is_exploited() {
        let fair = simulate("fair", 400, 11);
        let drift = simulate("drift", 400, 11);
        assert!(fair.top1 * 100 / fair.spins < 6, "fair top pick too good");
        assert!(drift.top1 * 100 / drift.spins > 10, "drift edge not found");
        assert!(drift.practice.net() > 0, "drift edge not turned into profit");
    }

    #[test]
    fn train_rejects_label_count_mismatch() {
        let dir = std::env::temp_dir().join(format!("rt_off_{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        util::save_json(&dir.join("events.json"), &Vec::<Event>::new()).unwrap();
        assert!(train(&dir, "5", "V").is_err());
        let _ = std::fs::remove_dir_all(dir);
    }
}
