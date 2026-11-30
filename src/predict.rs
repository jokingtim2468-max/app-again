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
}

pub fn run(h: &[u8]) -> Prediction {
    let mut scores: Vec<Score> = Kind::ALL.iter().map(|&k| backtest(k, h)).collect();
    scores.sort_by(|a, b| b.hits.cmp(&a.hits).then(b.rate().total_cmp(&a.rate())));
    let best = scores.first().filter(|s| s.hits > 0).cloned();
    let calibrated = best.as_ref().is_some_and(|s| s.hits >= MIN_HITS && s.rate() >= MIN_RATE);
    let number = best.as_ref().and_then(|s| predict(s.kind, h));
    let signature = best.as_ref().filter(|_| calibrated).and_then(|s| signature(s.kind, h));
    Prediction { best, number, calibrated, signature, scores }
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
