//! Sensitivity tab: real-DPI measurement, an aim test that finds your best cm per 360°,
//! and conversion to each game's in-game sensitivity. Everything runs inside Strecher's own
//! window; nothing is sent to or read from any game.
use std::time::Instant;

/// In-game sensitivity that gives `cm` per full turn at `dpi`, for a game with `yaw` degrees
/// per count at sensitivity 1.
pub fn sens_for(cm: f64, dpi: f64, yaw: f64) -> f64 {
    360.0 * 2.54 / (cm * dpi * yaw)
}

/// cm per 360° a game currently gives (inverse of `sens_for`).
#[cfg(test)]
pub fn cm_for(sens: f64, dpi: f64, yaw: f64) -> f64 {
    360.0 * 2.54 / (sens * dpi * yaw)
}

/// Real DPI from the counts the mouse reported over a measured distance.
pub fn measured_dpi(counts: f64, cm: f64) -> f64 {
    counts / (cm / 2.54)
}

/// For games without a known formula: you measured `current_cm` per 360 at `current_sens`.
pub fn rescale(current_sens: f64, current_cm: f64, target_cm: f64) -> f64 {
    current_sens * current_cm / target_cm
}

// ---------------------------------------------------------------- DPI measurement
#[derive(Default, Clone)]
pub struct DpiTest {
    pub counts_x: f64,
    pub counts_y: f64,
    pub holding: bool,
    pub done: bool,
}

impl DpiTest {
    /// Distance travelled, in mouse counts (straight line, so a slightly crooked slide still works).
    pub fn counts(&self) -> f64 {
        (self.counts_x * self.counts_x + self.counts_y * self.counts_y).sqrt()
    }
}

// ---------------------------------------------------------------- aim test
pub const TARGETS_PER_ROUND: usize = 8;
const FIRST_ROUNDS: [f32; 4] = [20.0, 30.0, 40.0, 55.0];
/// Angular size of a target (degrees, half-width).
pub const TARGET_HALF_DEG: f32 = 1.4;

#[derive(Clone, Debug, Default)]
pub struct RoundResult {
    pub cm360: f32,
    pub times: Vec<f32>,
    pub misses: u32,
    pub overshoots: u32,
}

impl RoundResult {
    /// Lower is better: average time, punished for missed clicks and overshooting.
    pub fn score(&self) -> f32 {
        if self.times.is_empty() {
            return f32::MAX;
        }
        let n = self.times.len() as f32;
        let avg = self.times.iter().sum::<f32>() / n;
        avg * (1.0 + 0.25 * self.misses as f32 / n + 0.15 * self.overshoots as f32 / n)
    }
}

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Phase {
    /// Waiting for a click to start the round
    Ready,
    Playing,
    Done,
}

pub struct AimTest {
    pub plan: Vec<f32>,
    pub round: usize,
    pub phase: Phase,
    pub results: Vec<RoundResult>,
    pub yaw: f32,
    pub pitch: f32,
    pub target: (f32, f32),
    spawned: Instant,
    err_sign: f32,
    rng: u64,
    pub raw_seen: bool,
}

impl AimTest {
    pub fn new() -> AimTest {
        let seed = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_nanos() as u64).unwrap_or(7) | 1;
        AimTest {
            plan: FIRST_ROUNDS.to_vec(),
            round: 0,
            phase: Phase::Ready,
            results: vec![],
            yaw: 0.0,
            pitch: 0.0,
            target: (0.0, 0.0),
            spawned: Instant::now(),
            err_sign: 0.0,
            rng: seed,
            raw_seen: false,
        }
    }

    pub fn total_rounds(&self) -> usize {
        FIRST_ROUNDS.len() + 2
    }

    pub fn cm360(&self) -> f32 {
        self.plan[self.round]
    }

    fn rand(&mut self) -> f32 {
        self.rng ^= self.rng << 13;
        self.rng ^= self.rng >> 7;
        self.rng ^= self.rng << 17;
        (self.rng >> 11) as f32 / (1u64 << 53) as f32
    }

    pub fn start_round(&mut self) {
        self.results.push(RoundResult { cm360: self.cm360(), ..Default::default() });
        self.yaw = 0.0;
        self.pitch = 0.0;
        self.phase = Phase::Playing;
        self.spawn();
    }

    fn spawn(&mut self) {
        // 15-70° to either side, up to 18° up or down: like real flicks.
        let side = if self.rand() < 0.5 { -1.0 } else { 1.0 };
        let dyaw = side * (15.0 + 55.0 * self.rand());
        let dpitch = (self.rand() * 2.0 - 1.0) * 18.0;
        self.target = (self.yaw + dyaw, (self.pitch + dpitch).clamp(-30.0, 30.0));
        self.spawned = Instant::now();
        self.err_sign = (self.target.0 - self.yaw).signum();
    }

    /// Raw mouse counts moved; `dpi` is the real DPI.
    pub fn look(&mut self, dx: f32, dy: f32, dpi: f32) {
        if self.phase != Phase::Playing {
            return;
        }
        let deg_per_count = 360.0 / (self.cm360() / 2.54 * dpi);
        self.yaw += dx * deg_per_count;
        self.pitch = (self.pitch - dy * deg_per_count).clamp(-80.0, 80.0);
        // Overshoot: the aim crossed past the target horizontally.
        let err = self.target.0 - self.yaw;
        if err.abs() > TARGET_HALF_DEG && err.signum() != self.err_sign {
            self.err_sign = err.signum();
            if let Some(r) = self.results.last_mut() {
                r.overshoots += 1;
            }
        }
    }

    pub fn on_target(&self) -> bool {
        (self.target.0 - self.yaw).abs() <= TARGET_HALF_DEG && (self.target.1 - self.pitch).abs() <= TARGET_HALF_DEG
    }

    /// A click. Returns true when the whole test just finished.
    pub fn click(&mut self) -> bool {
        match self.phase {
            Phase::Ready => {
                self.start_round();
                false
            }
            Phase::Done => false,
            Phase::Playing => {
                if !self.on_target() {
                    if let Some(r) = self.results.last_mut() {
                        r.misses += 1;
                    }
                    return false;
                }
                let t = self.spawned.elapsed().as_secs_f32();
                let r = self.results.last_mut().unwrap();
                r.times.push(t);
                if r.times.len() < TARGETS_PER_ROUND {
                    self.spawn();
                    return false;
                }
                self.next_round()
            }
        }
    }

    fn next_round(&mut self) -> bool {
        self.round += 1;
        if self.round == FIRST_ROUNDS.len() {
            // Refine around the best of the first rounds.
            let best = self.best_cm();
            self.plan.push((best - 5.0).max(10.0));
            self.plan.push((best + 5.0).min(90.0));
        }
        if self.round >= self.plan.len() {
            self.phase = Phase::Done;
            return true;
        }
        self.phase = Phase::Ready;
        false
    }

    pub fn best_cm(&self) -> f32 {
        self.results
            .iter()
            .filter(|r| !r.times.is_empty())
            .min_by(|a, b| a.score().total_cmp(&b.score()))
            .map(|r| r.cm360)
            .unwrap_or(0.0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn conversions() {
        // Valorant 0.4 @ 800 DPI is about 40.8 cm/360 and about 1.27 in CS2 (published worked example).
        let cm = cm_for(0.4, 800.0, 0.07);
        assert!((cm - 40.82).abs() < 0.05, "{cm}");
        assert!((sens_for(cm, 800.0, 0.022) - 1.2727).abs() < 0.001);
        assert!((measured_dpi(3150.0, 10.0) - 800.1).abs() < 0.1);
        assert!((rescale(1.0, 30.0, 40.0) - 0.75).abs() < 1e-9);
    }

    #[test]
    fn test_flow_finds_the_best_round() {
        let mut t = AimTest::new();
        let dpi = 800.0;
        let mut finished = false;
        let mut guard = 0;
        while !finished && guard < 1000 {
            guard += 1;
            if t.phase == Phase::Ready {
                t.click();
                continue;
            }
            // Aim straight at the target in counts, then click.
            let dpc = 360.0 / (t.cm360() / 2.54 * dpi);
            let (dx, dy) = ((t.target.0 - t.yaw) / dpc, -(t.target.1 - t.pitch) / dpc);
            t.look(dx, dy, dpi);
            // Make 30 cm look worst: miss twice first.
            if t.cm360() == 30.0 {
                t.look(10_000.0, 0.0, dpi);
                t.click();
                t.look(-10_000.0, 0.0, dpi);
                t.look(dx * 0.0, 0.0, dpi);
                let dpc = 360.0 / (t.cm360() / 2.54 * dpi);
                t.look((t.target.0 - t.yaw) / dpc, 0.0, dpi);
            }
            finished = t.click();
        }
        assert!(finished);
        assert_eq!(t.results.len(), t.total_rounds());
        assert!(t.results.iter().all(|r| r.times.len() == TARGETS_PER_ROUND));
        assert_ne!(t.best_cm(), 30.0, "the round with misses must not win");
        assert!(t.results.iter().find(|r| r.cm360 == 30.0).unwrap().misses > 0);
    }
}
