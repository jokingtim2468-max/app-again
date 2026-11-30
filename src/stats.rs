use serde::{Deserialize, Serialize};

pub const POCKETS: usize = 37;
pub const WHEEL_ORDER: [u8; POCKETS] = [
    0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1, 20,
    14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26,
];
const RED: [u8; 18] = [1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36];
pub const SECTOR: usize = 5;
pub const MIN_SPINS: usize = 185;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Color {
    Red,
    Black,
    Green,
}

pub fn color(n: u8) -> Color {
    if n == 0 {
        Color::Green
    } else if RED.contains(&n) {
        Color::Red
    } else {
        Color::Black
    }
}

pub fn wheel_index(n: u8) -> usize {
    WHEEL_ORDER.iter().position(|&p| p == n).unwrap_or(0)
}

/// Numbers in the wheel sector centred on `center` (neighbours on the physical wheel).
pub fn sector(center: u8, width: usize) -> Vec<u8> {
    let c = wheel_index(center) as isize;
    let half = (width / 2) as isize;
    (-half..=half)
        .map(|o| WHEEL_ORDER[((c + o).rem_euclid(POCKETS as isize)) as usize])
        .collect()
}

#[derive(Clone, Debug, Serialize, Deserialize, Default)]
pub struct Spin {
    pub number: u8,
    pub predicted: Vec<u8>,
    pub time: String,
}

#[derive(Clone, Debug, PartialEq)]
pub enum Verdict {
    Collecting { needed: usize },
    Fair,
    Biased,
}

#[derive(Clone, Debug)]
pub struct Analysis {
    pub spins: usize,
    pub counts: [u32; POCKETS],
    pub chi2: f64,
    pub p_value: f64,
    pub best_center: u8,
    pub best_sector: Vec<u8>,
    pub sector_z: f64,
    pub sector_rate: f64,
    pub verdict: Verdict,
    pub guess_hits: usize,
    pub guesses: usize,
}

impl Analysis {
    pub fn expected_guess_rate() -> f64 {
        SECTOR as f64 / POCKETS as f64
    }
    pub fn break_even_rate() -> f64 {
        SECTOR as f64 / 36.0
    }
}

pub fn analyze(history: &[Spin]) -> Analysis {
    let mut counts = [0u32; POCKETS];
    for s in history {
        if (s.number as usize) < POCKETS {
            counts[s.number as usize] += 1;
        }
    }
    let n = history.len();
    let (chi2, p_value) = chi_square_uniform(&counts);

    let mut best_center = 0u8;
    let mut best_obs = 0u32;
    for &c in WHEEL_ORDER.iter() {
        let obs: u32 = sector(c, SECTOR).iter().map(|&x| counts[x as usize]).sum();
        if obs > best_obs {
            best_obs = obs;
            best_center = c;
        }
    }
    let p = SECTOR as f64 / POCKETS as f64;
    let exp = n as f64 * p;
    let sector_z = if n > 0 { (best_obs as f64 - exp) / (exp * (1.0 - p)).sqrt() } else { 0.0 };
    let sector_rate = if n > 0 { best_obs as f64 / n as f64 } else { 0.0 };

    // 3.5 sigma on the best of 37 overlapping windows keeps false alarms on a fair wheel rare.
    let verdict = if n < MIN_SPINS {
        Verdict::Collecting { needed: MIN_SPINS - n }
    } else if p_value < 0.01 || sector_z > 3.5 {
        Verdict::Biased
    } else {
        Verdict::Fair
    };

    let guessed: Vec<&Spin> = history.iter().filter(|s| !s.predicted.is_empty()).collect();
    let guess_hits = guessed.iter().filter(|s| s.predicted.contains(&s.number)).count();

    Analysis {
        spins: n,
        counts,
        chi2,
        p_value,
        best_center,
        best_sector: sector(best_center, SECTOR),
        sector_z,
        sector_rate,
        verdict,
        guess_hits,
        guesses: guessed.len(),
    }
}

/// Numbers to guess for the next spin: the hottest wheel sector once there is any data.
pub fn next_guess(history: &[Spin]) -> Vec<u8> {
    if history.len() < 10 {
        return Vec::new();
    }
    analyze(history).best_sector
}

pub fn chi_square_uniform(counts: &[u32; POCKETS]) -> (f64, f64) {
    let n: u32 = counts.iter().sum();
    if n == 0 {
        return (0.0, 1.0);
    }
    let e = n as f64 / POCKETS as f64;
    let chi2: f64 = counts.iter().map(|&o| (o as f64 - e).powi(2) / e).sum();
    (chi2, gamma_q((POCKETS - 1) as f64 / 2.0, chi2 / 2.0))
}

fn ln_gamma(x: f64) -> f64 {
    const C: [f64; 6] = [
        76.18009172947146,
        -86.50532032941677,
        24.01409824083091,
        -1.231739572450155,
        0.1208650973866179e-2,
        -0.5395239384953e-5,
    ];
    let mut y = x;
    let tmp = x + 5.5;
    let tmp = tmp - (x + 0.5) * tmp.ln();
    let mut ser = 1.000000000190015;
    for c in C {
        y += 1.0;
        ser += c / y;
    }
    -tmp + (2.5066282746310005 * ser / x).ln()
}

/// Regularized upper incomplete gamma Q(a, x).
pub fn gamma_q(a: f64, x: f64) -> f64 {
    if x <= 0.0 {
        return 1.0;
    }
    if x < a + 1.0 {
        let mut sum = 1.0 / a;
        let mut del = sum;
        let mut ap = a;
        for _ in 0..500 {
            ap += 1.0;
            del *= x / ap;
            sum += del;
            if del.abs() < sum.abs() * 1e-14 {
                break;
            }
        }
        1.0 - sum * (-x + a * x.ln() - ln_gamma(a)).exp()
    } else {
        let tiny = 1e-300;
        let mut b = x + 1.0 - a;
        let mut c = 1.0 / tiny;
        let mut d = 1.0 / b;
        let mut h = d;
        for i in 1..500 {
            let an = -(i as f64) * (i as f64 - a);
            b += 2.0;
            d = an * d + b;
            if d.abs() < tiny {
                d = tiny;
            }
            c = b + an / c;
            if c.abs() < tiny {
                c = tiny;
            }
            d = 1.0 / d;
            let del = d * c;
            h *= del;
            if (del - 1.0).abs() < 1e-14 {
                break;
            }
        }
        (-x + a * x.ln() - ln_gamma(a)).exp() * h
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn spins(nums: impl IntoIterator<Item = u8>) -> Vec<Spin> {
        nums.into_iter().map(|n| Spin { number: n, ..Default::default() }).collect()
    }

    #[test]
    fn wheel_has_every_number_once() {
        let mut v = WHEEL_ORDER.to_vec();
        v.sort();
        assert_eq!(v, (0..37).collect::<Vec<u8>>());
    }

    #[test]
    fn colors() {
        assert_eq!(color(0), Color::Green);
        assert_eq!(color(1), Color::Red);
        assert_eq!(color(2), Color::Black);
        assert_eq!(color(36), Color::Red);
    }

    #[test]
    fn sector_wraps_around_zero() {
        assert_eq!(sector(0, 5), vec![3, 26, 0, 32, 15]);
    }

    #[test]
    fn gamma_q_matches_known_values() {
        // chi-square df=36: critical value 58.619 at p=0.01, 50.998 at p=0.05
        assert!((gamma_q(18.0, 58.619 / 2.0) - 0.01).abs() < 1e-3);
        assert!((gamma_q(18.0, 50.998 / 2.0) - 0.05).abs() < 1e-3);
        assert!((gamma_q(1.0, 1.0) - (-1.0f64).exp()).abs() < 1e-9);
    }

    #[test]
    fn perfectly_uniform_is_fair() {
        let h = spins((0..10).flat_map(|_| 0..37u8));
        let a = analyze(&h);
        assert_eq!(a.verdict, Verdict::Fair);
        assert!(a.chi2.abs() < 1e-9);
    }

    #[test]
    fn heavy_sector_bias_is_detected() {
        let mut nums: Vec<u8> = (0..6).flat_map(|_| 0..37u8).collect();
        for _ in 0..60 {
            nums.extend(sector(17, 5));
        }
        let a = analyze(&spins(nums));
        assert_eq!(a.verdict, Verdict::Biased);
        assert_eq!(a.best_center, 17);
    }

    #[test]
    fn too_few_spins_keeps_collecting() {
        let a = analyze(&spins([1, 2, 3]));
        assert_eq!(a.verdict, Verdict::Collecting { needed: MIN_SPINS - 3 });
    }

    #[test]
    fn guess_hits_are_scored() {
        let h = vec![
            Spin { number: 5, predicted: vec![5, 6], ..Default::default() },
            Spin { number: 9, predicted: vec![5, 6], ..Default::default() },
            Spin { number: 1, predicted: vec![], ..Default::default() },
        ];
        let a = analyze(&h);
        assert_eq!((a.guess_hits, a.guesses), (1, 2));
    }
}
