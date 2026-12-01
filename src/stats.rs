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

/// Outside bets: every option on the table that covers a group of numbers. 0 loses them all.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Outside {
    Red,
    Black,
    Odd,
    Even,
    Low,
    High,
    Dozen(u8),
    Column(u8),
}

impl Outside {
    pub const ALL: [Outside; 12] = [
        Outside::Red,
        Outside::Black,
        Outside::Odd,
        Outside::Even,
        Outside::Low,
        Outside::High,
        Outside::Dozen(1),
        Outside::Dozen(2),
        Outside::Dozen(3),
        Outside::Column(1),
        Outside::Column(2),
        Outside::Column(3),
    ];

    pub fn covers(self, n: u8) -> bool {
        if n == 0 || n > 36 {
            return false;
        }
        match self {
            Outside::Red => color(n) == Color::Red,
            Outside::Black => color(n) == Color::Black,
            Outside::Odd => n % 2 == 1,
            Outside::Even => n % 2 == 0,
            Outside::Low => n <= 18,
            Outside::High => n >= 19,
            Outside::Dozen(d) => (n - 1) / 12 + 1 == d,
            Outside::Column(c) => (n - 1) % 3 + 1 == c,
        }
    }

    /// Chips returned for one chip on a win (1 to 1 → 2, 2 to 1 → 3).
    pub fn returns(self) -> i64 {
        match self {
            Outside::Dozen(_) | Outside::Column(_) => 3,
            _ => 2,
        }
    }

    pub fn fair_chance(self) -> f64 {
        (if self.returns() == 3 { 12.0 } else { 18.0 }) / POCKETS as f64
    }

    pub fn label(self) -> String {
        match self {
            Outside::Red => "Red".into(),
            Outside::Black => "Black".into(),
            Outside::Odd => "Odd".into(),
            Outside::Even => "Even".into(),
            Outside::Low => "1-18".into(),
            Outside::High => "19-36".into(),
            Outside::Dozen(1) => "1st 12".into(),
            Outside::Dozen(2) => "2nd 12".into(),
            Outside::Dozen(_) => "3rd 12".into(),
            Outside::Column(c) => format!("Column {c}"),
        }
    }

    pub fn from_label(s: &str) -> Option<Outside> {
        Outside::ALL.into_iter().find(|o| o.label() == s)
    }

    pub fn chance(self, probs: &[f64; POCKETS]) -> f64 {
        (0..POCKETS as u8).filter(|&n| self.covers(n)).map(|n| probs[n as usize]).sum()
    }
}

/// The outside bet with the best expected return for these chances, with that chance.
pub fn best_outside(probs: &[f64; POCKETS]) -> (Outside, f64) {
    Outside::ALL
        .into_iter()
        .map(|o| (o, o.chance(probs)))
        .max_by(|a, b| (a.1 * a.0.returns() as f64).total_cmp(&(b.1 * b.0.returns() as f64)))
        .unwrap_or((Outside::Red, 18.0 / 37.0))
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
#[serde(default)]
pub struct Spin {
    pub number: u8,
    pub lobby: String,
    pub predicted: Vec<u8>,
    pub time: String,
    /// Numbers the practice bet covered for this spin, one chip each (no real bet is placed).
    pub bet: Vec<u8>,
    /// The practice outside bet for this spin (its label, one chip), if any.
    pub outside: String,
}

/// Straight-up bet: a chip on the winning number returns 36 chips (35 to 1 plus the stake).
pub const STRAIGHT_RETURN: i64 = 36;

/// The practice bet: the top pick, `each_side` wheel neighbours either side of it, and the
/// most likely backup that is not already covered.
pub fn practice_bet(picks: &[u8], each_side: usize, with_backup: bool) -> Vec<u8> {
    let Some(&top) = picks.first() else { return Vec::new() };
    let i = wheel_index(top) as isize;
    let side = each_side as isize;
    let mut bet: Vec<u8> = (-side..=side).map(|o| WHEEL_ORDER[(i + o).rem_euclid(POCKETS as isize) as usize]).collect();
    if with_backup {
        if let Some(&b) = picks[1..].iter().find(|n| !bet.contains(n)) {
            bet.push(b);
        }
    }
    bet
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Practice {
    pub spins: usize,
    pub hits: usize,
    pub staked: i64,
    pub returned: i64,
}

impl Practice {
    pub fn net(&self) -> i64 {
        self.returned - self.staked
    }
}

/// Chips won or lost on one spin's practice bets (numbers and outside bet together).
pub fn spin_net(s: &Spin) -> i64 {
    let won = |hit: bool, pays: i64| if hit { pays } else { 0 };
    let numbers = if s.bet.is_empty() { 0 } else { won(s.bet.contains(&s.number), STRAIGHT_RETURN) - s.bet.len() as i64 };
    let outside = Outside::from_label(&s.outside).map_or(0, |o| won(o.covers(s.number), o.returns()) - 1);
    numbers + outside
}

/// Running total of practice chips after each spin.
pub fn running_net(history: &[Spin]) -> Vec<i64> {
    history.iter().scan(0i64, |t, s| {
        *t += spin_net(s);
        Some(*t)
    }).collect()
}

/// Rob Run's casino chips.
pub const CHIPS: [f64; 5] = [1_000.0, 5_000.0, 25_000.0, 50_000.0, 100_000.0];

/// "$1,250,000" / "-$40,000".
pub fn money(v: f64) -> String {
    let neg = v < 0.0;
    let digits = format!("{:.0}", v.abs());
    let mut out = String::new();
    for (i, c) in digits.chars().enumerate() {
        if i > 0 && (digits.len() - i) % 3 == 0 {
            out.push(',');
        }
        out.push(c);
    }
    format!("{}${out}", if neg { "-" } else { "" })
}

pub fn outside_summary(history: &[Spin]) -> Practice {
    let mut p = Practice::default();
    for s in history {
        let Some(o) = Outside::from_label(&s.outside) else { continue };
        p.spins += 1;
        p.staked += 1;
        if o.covers(s.number) {
            p.hits += 1;
            p.returned += o.returns();
        }
    }
    p
}

pub fn practice_summary(history: &[Spin]) -> Practice {
    let mut p = Practice::default();
    for s in history.iter().filter(|s| !s.bet.is_empty()) {
        p.spins += 1;
        p.staked += s.bet.len() as i64;
        if s.bet.contains(&s.number) {
            p.hits += 1;
            p.returned += STRAIGHT_RETURN;
        }
    }
    p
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
    fn practice_bet_covers_neighbours_and_best_backup() {
        // 22 sits between 9 and 18 on the wheel, with 31 and 29 one further out.
        assert_eq!(practice_bet(&[22, 18, 7, 3], 2, true), vec![31, 9, 22, 18, 29, 7]);
        assert_eq!(practice_bet(&[22, 18], 1, false), vec![9, 22, 18]);
        assert!(practice_bet(&[], 2, true).is_empty());
    }

    #[test]
    fn outside_bets_cover_the_right_numbers_and_pay() {
        assert!(Outside::Dozen(1).covers(12) && !Outside::Dozen(1).covers(13));
        assert!(Outside::Dozen(3).covers(36) && Outside::Column(1).covers(34) && Outside::Column(3).covers(36));
        assert!(Outside::Red.covers(1) && Outside::Black.covers(2) && !Outside::Red.covers(0));
        assert!(Outside::Low.covers(18) && Outside::High.covers(19) && !Outside::Even.covers(0));
        for o in Outside::ALL {
            let n = (0..37u8).filter(|&n| o.covers(n)).count();
            assert_eq!(n, if o.returns() == 3 { 12 } else { 18 }, "{o:?}");
            assert_eq!(Outside::from_label(&o.label()), Some(o));
        }
        let fair = [1.0 / 37.0; 37];
        assert!((Outside::Red.chance(&fair) - 18.0 / 37.0).abs() < 1e-12);
        let h = vec![
            Spin { number: 5, outside: "Red".into(), ..Default::default() },
            Spin { number: 13, outside: "1st 12".into(), ..Default::default() },
            Spin { number: 30, outside: "3rd 12".into(), ..Default::default() },
        ];
        let p = outside_summary(&h);
        assert_eq!((p.spins, p.hits, p.staked, p.returned), (3, 2, 3, 5));
    }

    #[test]
    fn money_tracking_adds_numbers_and_outside() {
        let h = vec![
            Spin { number: 22, bet: vec![9, 22, 18], outside: "Black".into(), ..Default::default() },
            Spin { number: 5, bet: vec![9, 22, 18], outside: "Black".into(), ..Default::default() },
            Spin { number: 1, ..Default::default() },
        ];
        assert_eq!(spin_net(&h[0]), 33 + 1);
        assert_eq!(spin_net(&h[1]), -3 - 1);
        assert_eq!(running_net(&h), vec![34, 30, 30]);
        assert_eq!(money(1_250_000.0), "$1,250,000");
        assert_eq!(money(-40_000.0), "-$40,000");
        assert_eq!(money(0.0), "$0");
    }

    #[test]
    fn practice_pays_35_to_1() {
        let h = vec![
            Spin { number: 22, bet: vec![9, 22, 18], ..Default::default() },
            Spin { number: 5, bet: vec![9, 22, 18], ..Default::default() },
            Spin { number: 1, ..Default::default() },
        ];
        let p = practice_summary(&h);
        assert_eq!((p.spins, p.hits, p.staked, p.returned, p.net()), (2, 1, 6, 36, 30));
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
