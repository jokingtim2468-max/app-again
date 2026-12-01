use crate::stats::{wheel_index, POCKETS, WHEEL_ORDER};
use std::collections::HashMap;

/// Minimum correct backtested predictions, and hit rate, before a model counts as calibrated.
pub const MIN_HITS: usize = 3;
pub const MIN_RATE: f64 = 0.6;
/// Backtest only over the most recent spins so a game that changes behaviour is noticed.
const WINDOW: usize = 20;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Kind {
    WheelOffset,
    NumberOffset,
    Cycle,
    FollowTable,
}

impl Kind {
    pub const ALL: [Kind; 4] = [Kind::WheelOffset, Kind::NumberOffset, Kind::Cycle, Kind::FollowTable];

    pub fn label(self) -> &'static str {
        match self {
            Kind::WheelOffset => "Same distance around the wheel each spin",
            Kind::NumberOffset => "Same number step each spin",
            Kind::Cycle => "Repeating list of results",
            Kind::FollowTable => "Each number is always followed by the same number",
        }
    }
}

fn most_common(v: impl Iterator<Item = i32>) -> Option<i32> {
    let mut counts: HashMap<i32, usize> = HashMap::new();
    let mut order = Vec::new();
    for x in v {
        let c = counts.entry(x).or_insert(0);
        if *c == 0 {
            order.push(x);
        }
        *c += 1;
    }
    // Ties go to the most recently seen value.
    order.iter().rev().copied().max_by_key(|x| counts[x])
}

fn wheel_offset(h: &[u8]) -> Option<i32> {
    most_common(h.windows(2).map(|w| (wheel_index(w[1]) as i32 - wheel_index(w[0]) as i32).rem_euclid(POCKETS as i32)))
}

fn number_offset(h: &[u8]) -> Option<i32> {
    most_common(h.windows(2).map(|w| (w[1] as i32 - w[0] as i32).rem_euclid(POCKETS as i32)))
}

/// Shortest period p (at least 2 full repeats seen of the overlap) consistent with all of `h`.
fn cycle_period(h: &[u8]) -> Option<usize> {
    (1..=h.len() / 2).find(|&p| (p..h.len()).all(|j| h[j] == h[j - p]))
}

/// Predict the next result after `h` with one model. None when the model has nothing to go on.
pub fn predict(kind: Kind, h: &[u8]) -> Option<u8> {
    let last = *h.last()?;
    match kind {
        Kind::WheelOffset => {
            let k = wheel_offset(h)?;
            Some(WHEEL_ORDER[((wheel_index(last) as i32 + k).rem_euclid(POCKETS as i32)) as usize])
        }
        Kind::NumberOffset => Some(((last as i32 + number_offset(h)?).rem_euclid(POCKETS as i32)) as u8),
        Kind::Cycle => {
            let p = cycle_period(h)?;
            (p < h.len()).then(|| h[h.len() - p])
        }
        Kind::FollowTable => h.windows(2).rev().find(|w| w[0] == last).map(|w| w[1]),
    }
}

/// Parameter that identifies a model's "algorithm", for comparing lobbies.
pub fn signature(kind: Kind, h: &[u8]) -> Option<String> {
    match kind {
        Kind::WheelOffset => wheel_offset(h).map(|k| format!("wheel +{k}")),
        Kind::NumberOffset => number_offset(h).map(|k| format!("number +{k}")),
        Kind::Cycle => cycle_period(h).map(|p| {
            // Rotate the cycle to start at its smallest value so the same list matches from any point.
            let c = &h[h.len() - p..];
            let start = (0..p).min_by_key(|&i| c[i]).unwrap_or(0);
            let v: Vec<String> = (0..p).map(|i| c[(start + i) % p].to_string()).collect();
            format!("cycle {}", v.join(","))
        }),
        Kind::FollowTable => {
            let mut pairs: Vec<(u8, u8)> = h.windows(2).map(|w| (w[0], w[1])).collect();
            pairs.sort();
            pairs.dedup();
            Some(format!("table {}", pairs.iter().map(|(a, b)| format!("{a}>{b}")).collect::<Vec<_>>().join(",")))
        }
    }
}

/// Two lobbies run the same algorithm when their signatures agree. Follow tables only need to
/// agree wherever both have seen the same number (and share at least one).
pub fn same_algorithm(a: &str, b: &str) -> bool {
    match (a.strip_prefix("table "), b.strip_prefix("table ")) {
        (Some(x), Some(y)) => {
            let parse = |s: &str| -> HashMap<String, String> {
                s.split(',').filter_map(|p| p.split_once('>')).map(|(k, v)| (k.to_string(), v.to_string())).collect()
            };
            let (mx, my) = (parse(x), parse(y));
            let shared: Vec<&String> = mx.keys().filter(|k| my.contains_key(*k)).collect();
            !shared.is_empty() && shared.iter().all(|k| mx[*k] == my[*k])
        }
        _ => a == b,
    }
}

/// Predict the next result from a saved profile's signature alone ("wheel +12", "number +5",
/// "cycle 2,9,14", "table 1>5,5>9"), so a known profile works from the very next spin.
pub fn signature_predict(sig: &str, h: &[u8]) -> Option<u8> {
    let last = *h.last()?;
    let (kind, arg) = sig.split_once(' ')?;
    match kind {
        "wheel" => {
            let k: i32 = arg.trim_start_matches('+').parse().ok()?;
            Some(WHEEL_ORDER[(wheel_index(last) as i32 + k).rem_euclid(POCKETS as i32) as usize])
        }
        "number" => {
            let k: i32 = arg.trim_start_matches('+').parse().ok()?;
            Some((last as i32 + k).rem_euclid(POCKETS as i32) as u8)
        }
        "cycle" => {
            let list: Vec<u8> = arg.split(',').filter_map(|x| x.parse().ok()).collect();
            let i = list.iter().position(|&x| x == last)?;
            Some(list[(i + 1) % list.len()])
        }
        "table" => arg.split(',').filter_map(|p| p.split_once('>')).find(|(a, _)| a.parse() == Ok(last)).and_then(|(_, b)| b.parse().ok()),
        _ => None,
    }
}

/// How many of the last `k` spins a profile would have predicted (hits, tries).
pub fn signature_fit(sig: &str, h: &[u8], k: usize) -> (usize, usize) {
    let (mut hits, mut tries) = (0, 0);
    for i in h.len().saturating_sub(k).max(1)..h.len() {
        if let Some(p) = signature_predict(sig, &h[..i]) {
            tries += 1;
            if p == h[i] {
                hits += 1;
            }
        }
    }
    (hits, tries)
}

#[derive(Clone, Debug)]
pub struct Score {
    pub kind: Kind,
    pub hits: usize,
    pub tries: usize,
}

impl Score {
    pub fn rate(&self) -> f64 {
        if self.tries == 0 { 0.0 } else { self.hits as f64 / self.tries as f64 }
    }
}

/// Walk forward through the recent spins: predict each from the ones before it only.
pub fn backtest(kind: Kind, h: &[u8]) -> Score {
    let start = h.len().saturating_sub(WINDOW).max(2);
    let (mut hits, mut tries) = (0, 0);
    for i in start..h.len() {
        if let Some(p) = predict(kind, &h[..i]) {
            tries += 1;
            if p == h[i] {
                hits += 1;
            }
        }
    }
    Score { kind, hits, tries }
}

#[derive(Clone, Debug)]
pub struct Prediction {
    pub best: Option<Score>,
    pub number: Option<u8>,
    pub calibrated: bool,
    pub signature: Option<String>,
    pub scores: Vec<Score>,
    pub picks: Vec<u8>,
    /// Chance of each pick (same order as `picks`) on the next spin.
    pub pick_chances: Vec<f64>,
    /// Chance of every number on the next spin.
    pub probs: [f64; POCKETS],
    pub confidence: Confidence,
}

pub const LUCK_TOP1: f64 = 1.0 / POCKETS as f64;
/// A detector needs this many test predictions before it may add confidence: one lucky hit
/// out of one try would otherwise count as about 27%.
const MIN_TRIES: usize = 5;
pub const LUCK_TOP5: f64 = 5.0 / POCKETS as f64;
/// Lower end of the Wilson score interval (one-sided 95%): the lowest hit rate the results
/// still support. One lucky hit in a few tries stays near zero; a long streak stays high.
pub fn wilson_low(hits: usize, tries: usize) -> f64 {
    if tries == 0 {
        return 0.0;
    }
    let (n, p, z) = (tries as f64, hits as f64 / tries as f64, 1.645f64);
    let z2 = z * z;
    ((p + z2 / (2.0 * n) - z * ((p * (1.0 - p) + z2 / (4.0 * n)) / n).sqrt()) / (1.0 + z2 / n)).max(0.0)
}

/// Chance of each number on the next spin. A detector adds only how much the lowest hit rate
/// its results support beats luck, so detectors that are merely lucky add nothing even when they agree;
/// the rest is spread evenly over all 37 numbers, so the total is always 100%.
pub fn next_probabilities(h: &[u8]) -> [f64; POCKETS] {
    let mut edge = [0f64; POCKETS];
    for kind in Kind::ALL {
        let Some(n) = predict(kind, h) else { continue };
        let s = backtest(kind, h);
        if s.tries < MIN_TRIES {
            continue;
        }
        edge[n as usize] += (wilson_low(s.hits, s.tries) - LUCK_TOP1).max(0.0);
    }
    let total: f64 = edge.iter().sum();
    let scale = if total > 0.97 { 0.97 / total } else { 1.0 };
    let rest = (1.0 - total * scale) / POCKETS as f64;
    std::array::from_fn(|i| edge[i] * scale + rest)
}

/// Top pick followed by four backups, by next-spin chance. Ties (common when nothing has been
/// right yet) go to wheel neighbours of the votes, then to recently seen numbers.
pub fn ranked(h: &[u8]) -> Vec<u8> {
    if h.len() < 3 {
        return Vec::new();
    }
    let probs = next_probabilities(h);
    let mut near = [0f64; POCKETS];
    for kind in Kind::ALL {
        let Some(n) = predict(kind, h) else { continue };
        let i = wheel_index(n) as i32;
        for (d, f) in [(1, 0.35), (2, 0.15)] {
            for side in [-d, d] {
                near[WHEEL_ORDER[(i + side).rem_euclid(POCKETS as i32) as usize] as usize] += f;
            }
        }
    }
    for &n in &h[h.len().saturating_sub(50)..] {
        near[n as usize] += 0.001;
    }
    let mut order: Vec<usize> = (0..POCKETS).collect();
    order.sort_by(|a, b| probs[*b].total_cmp(&probs[*a]).then(near[*b].total_cmp(&near[*a])).then(a.cmp(b)));
    order.into_iter().take(5).map(|n| n as u8).collect()
}

#[derive(Clone, Debug, Default)]
pub struct Confidence {
    pub top1: usize,
    pub top5: usize,
    pub tries: usize,
}

/// Walk forward over the recent spins, ranking each from the spins before it only.
pub fn ranked_backtest(h: &[u8]) -> Confidence {
    let mut c = Confidence::default();
    for i in h.len().saturating_sub(WINDOW).max(3)..h.len() {
        let r = ranked(&h[..i]);
        if r.is_empty() {
            continue;
        }
        c.tries += 1;
        if r[0] == h[i] {
            c.top1 += 1;
        }
        if r.contains(&h[i]) {
            c.top5 += 1;
        }
    }
    c
}

/// Only the latest spins are used, so a long overnight lobby stays fast to re-score.
const MAX_HISTORY: usize = 120;

/// Latest spins checked on their own first, so a game that switches to a new algorithm is
/// picked up within a few spins of the switch.
const RECENT: usize = 7;

pub fn run(h: &[u8]) -> Prediction {
    let h = &h[h.len().saturating_sub(MAX_HISTORY)..];
    // The latest spins win when they show a clear pattern of their own: after a switch the
    // older algorithm can still look good over the long window while being wrong now.
    if h.len() > RECENT {
        let recent = run_window(&h[h.len() - RECENT..]);
        if recent.calibrated {
            return recent;
        }
    }
    run_window(h)
}

fn run_window(h: &[u8]) -> Prediction {
    let mut scores: Vec<Score> = Kind::ALL.iter().map(|&k| backtest(k, h)).collect();
    scores.sort_by(|a, b| b.hits.cmp(&a.hits).then(b.rate().total_cmp(&a.rate())));
    let best = scores.first().filter(|s| s.hits > 0).cloned();
    let calibrated = best.as_ref().is_some_and(|s| s.hits >= MIN_HITS && s.rate() >= MIN_RATE);
    let number = best.as_ref().and_then(|s| predict(s.kind, h));
    let signature = best.as_ref().filter(|_| calibrated).and_then(|s| signature(s.kind, h));
    let picks = ranked(h);
    let probs = next_probabilities(h);
    let pick_chances = picks.iter().map(|&n| probs[n as usize]).collect();
    Prediction { best, number, calibrated, signature, scores, picks, pick_chances, probs, confidence: ranked_backtest(h) }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn wheel_walk(start: u8, k: usize, n: usize) -> Vec<u8> {
        let i0 = wheel_index(start);
        (0..n).map(|i| WHEEL_ORDER[(i0 + i * k) % POCKETS]).collect()
    }

    #[test]
    fn constant_wheel_offset_calibrates_within_six_spins() {
        let h = wheel_walk(17, 12, 6);
        let p = run(&h);
        assert!(p.calibrated);
        assert_eq!(p.best.unwrap().kind, Kind::WheelOffset);
        assert_eq!(p.number, Some(wheel_walk(17, 12, 7)[6]));
        assert_eq!(p.signature.as_deref(), Some("wheel +12"));
    }

    #[test]
    fn number_step_is_found() {
        let h: Vec<u8> = (0..8).map(|i| ((3 + i * 5) % 37) as u8).collect();
        let p = run(&h);
        assert!(p.calibrated);
        assert_eq!(p.number, Some(((3 + 8 * 5) % 37) as u8));
    }

    #[test]
    fn repeating_list_is_found_and_signature_ignores_start_point() {
        let cyc = [9u8, 31, 2, 14, 27];
        let h: Vec<u8> = (0..12).map(|i| cyc[i % 5]).collect();
        let p = run(&h);
        assert!(p.calibrated);
        assert_eq!(p.number, Some(cyc[12 % 5]));
        let h2: Vec<u8> = (2..14).map(|i| cyc[i % 5]).collect();
        assert_eq!(signature(Kind::Cycle, &h), signature(Kind::Cycle, &h2));
    }

    #[test]
    fn random_results_never_calibrate() {
        let mut x: u64 = 0x2545F4914F6CDD1D;
        let h: Vec<u8> = (0..300)
            .map(|_| {
                x ^= x << 13;
                x ^= x >> 7;
                x ^= x << 17;
                (x % 37) as u8
            })
            .collect();
        for n in 5..h.len() {
            assert!(!run(&h[..n]).calibrated, "falsely calibrated at {n}");
        }
    }

    #[test]
    fn follow_tables_compare_on_shared_numbers() {
        assert!(same_algorithm("table 1>5,5>9", "table 5>9,9>2"));
        assert!(!same_algorithm("table 1>5,5>9", "table 5>8"));
        assert!(!same_algorithm("table 1>5", "table 2>6"));
        assert!(same_algorithm("wheel +7", "wheel +7"));
        assert!(!same_algorithm("wheel +7", "number +7"));
    }

    #[test]
    fn ranked_puts_the_real_next_number_first_and_gives_five_distinct() {
        let h = wheel_walk(17, 12, 8);
        let r = ranked(&h);
        assert_eq!(r.len(), 5);
        assert_eq!(r[0], wheel_walk(17, 12, 9)[8]);
        let mut d = r.clone();
        d.sort();
        d.dedup();
        assert_eq!(d.len(), 5);
        let c = ranked_backtest(&wheel_walk(17, 12, 20));
        assert!(c.top1 as f64 / c.tries as f64 > 0.6, "{c:?}");
    }

    #[test]
    fn wilson_lower_bound_ignores_lucky_hits() {
        assert!(wilson_low(1, 3) < 0.08);
        assert!(wilson_low(1, 20) < LUCK_TOP1);
        assert!(wilson_low(11, 11) > 0.75);
    }

    #[test]
    fn next_spin_chances_add_up_and_follow_agreement() {
        let sure = next_probabilities(&wheel_walk(17, 12, 20));
        assert!((sure.iter().sum::<f64>() - 1.0).abs() < 1e-9);
        let next = wheel_walk(17, 12, 21)[20] as usize;
        assert!(sure[next] > 0.6, "{}", sure[next]);
        let early = next_probabilities(&[4, 9, 30, 4, 9]);
        assert!(early.iter().all(|p| *p < 0.08), "{early:?}");
    }

    #[test]
    fn random_results_keep_confidence_near_luck() {
        let mut x: u64 = 0x9E3779B97F4A7C15;
        let h: Vec<u8> = (0..200)
            .map(|_| {
                x ^= x << 13;
                x ^= x >> 7;
                x ^= x << 17;
                (x % 37) as u8
            })
            .collect();
        for n in [10, 30, 60, 120, 200] {
            let c = ranked_backtest(&h[..n]);
            assert!((c.top1 as f64 / c.tries.max(1) as f64) < 0.15, "n={n} {c:?}");
            let p = next_probabilities(&h[..n]);
            assert!(p.iter().cloned().fold(0.0, f64::max) < 0.08, "n={n}");
        }
    }

    #[test]
    fn saved_profiles_predict_and_fit() {
        let h = wheel_walk(17, 12, 8);
        assert_eq!(signature_predict("wheel +12", &h), Some(wheel_walk(17, 12, 9)[8]));
        assert_eq!(signature_fit("wheel +12", &h, 6), (6, 6));
        assert_eq!(signature_fit("wheel +11", &h, 6).0, 0);
        assert_eq!(signature_predict("number +5", &[3, 8]), Some(13));
        assert_eq!(signature_predict("number +5", &[35]), Some(3));
        assert_eq!(signature_predict("cycle 2,9,14", &[9]), Some(14));
        assert_eq!(signature_predict("cycle 2,9,14", &[14]), Some(2));
        assert_eq!(signature_predict("table 1>5,5>9", &[5]), Some(9));
        assert_eq!(signature_predict("table 1>5,5>9", &[7]), None);
        // a game that switches algorithm: the old profile stops fitting, the new one starts
        let mut sw = wheel_walk(0, 12, 8);
        let last = *sw.last().unwrap();
        sw.extend((1..7).map(|i| ((last as usize + 5 * i) % 37) as u8));
        assert!(signature_fit("number +5", &sw, 6).0 >= 5);
        assert_eq!(signature_fit("wheel +12", &sw, 6).0, 0);
    }

    #[test]
    fn a_switch_to_a_new_algorithm_is_picked_up_quickly() {
        let mut h = wheel_walk(17, 12, 12);
        let last = *h.last().unwrap();
        h.extend((1..=6).map(|i| ((last as usize + 5 * i) % 37) as u8));
        let p = run(&h);
        assert!(p.calibrated);
        assert_eq!(p.signature.as_deref(), Some("number +5"));
    }

    #[test]
    fn too_few_spins_do_not_calibrate() {
        assert!(!run(&[4, 9]).calibrated);
        assert!(!run(&[]).calibrated);
    }

    #[test]
    fn wheel_offset_signature_matches_between_lobbies() {
        assert_eq!(signature(Kind::WheelOffset, &wheel_walk(0, 7, 6)), signature(Kind::WheelOffset, &wheel_walk(25, 7, 9)));
        assert_ne!(signature(Kind::WheelOffset, &wheel_walk(0, 7, 6)), signature(Kind::WheelOffset, &wheel_walk(0, 8, 6)));
    }
}
