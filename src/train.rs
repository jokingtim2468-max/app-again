//! Evolution-strategies trainer (OpenAI-ES with antithetic sampling + Adam).
//! Runs on worker threads; the UI polls `TrainShared`.
use crate::body::Creature;
use crate::nn::{Mlp, Rng};
use crate::sim::{Reward, Sim, Task};
use serde::{Deserialize, Serialize};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct TrainConfig {
    pub task: Task,
    pub population: usize,
    pub sigma: f32,
    pub learning_rate: f32,
    pub episode_seconds: f32,
    pub episodes_per_eval: usize,
    pub hidden: usize,
    pub target_distance_bodies: f32,
    pub reward: Reward,
    pub threads: usize,
    pub seed: u64,
}
impl Default for TrainConfig {
    fn default() -> Self {
        Self {
            task: Task::Walk,
            population: 48,
            sigma: 0.05,
            learning_rate: 0.03,
            episode_seconds: 8.0,
            episodes_per_eval: 1,
            hidden: 32,
            target_distance_bodies: 6.0,
            reward: Reward::default(),
            threads: std::thread::available_parallelism().map(|n| n.get()).unwrap_or(4),
            seed: 1,
        }
    }
}

/// A trained brain saved to disk together with what it was trained for.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SavedModel {
    pub app_version: String,
    pub creature: Creature,
    pub config: TrainConfig,
    pub generation: usize,
    pub best_score: f32,
    pub net: Mlp,
}

#[derive(Default)]
pub struct TrainShared {
    pub generation: usize,
    pub history: Vec<(f32, f32)>, // (mean, best) per generation
    pub best: Option<Mlp>,
    pub best_score: f32,
    pub current: Option<Mlp>,
    pub running: bool,
    pub message: String,
}

pub struct Trainer {
    pub shared: Arc<Mutex<TrainShared>>,
    pub stop: Arc<AtomicBool>,
    handle: Option<std::thread::JoinHandle<()>>,
}

impl Trainer {
    pub fn idle() -> Self {
        Trainer { shared: Arc::new(Mutex::new(TrainShared::default())), stop: Arc::new(AtomicBool::new(false)), handle: None }
    }

    pub fn is_running(&self) -> bool {
        self.handle.as_ref().is_some_and(|h| !h.is_finished())
    }

    /// Start (or continue from `init`) training on a background thread.
    pub fn start(&mut self, creature: Creature, cfg: TrainConfig, init: Option<Mlp>, ctx: Option<eframe::egui::Context>) {
        self.stop_and_wait();
        self.stop.store(false, Ordering::SeqCst);
        let shared = self.shared.clone();
        let stop = self.stop.clone();
        {
            let mut s = shared.lock().unwrap();
            s.running = true;
            s.message = "Training started".into();
            if init.is_none() {
                *s = TrainShared { running: true, message: "Training started".into(), best_score: f32::NEG_INFINITY, ..Default::default() };
            }
        }
        self.handle = Some(std::thread::spawn(move || {
            run(creature, cfg, init, &shared, &stop, ctx.as_ref());
            shared.lock().unwrap().running = false;
            if let Some(c) = ctx {
                c.request_repaint();
            }
        }));
    }

    pub fn stop_and_wait(&mut self) {
        self.stop.store(true, Ordering::SeqCst);
        if let Some(h) = self.handle.take() {
            let _ = h.join();
        }
    }
}

pub fn net_sizes(c: &Creature, hidden: usize) -> Vec<usize> {
    vec![Sim::obs_size(c), hidden.max(4), hidden.max(4), c.joint_count()]
}

/// Run one episode and return its score.
pub fn evaluate(net: &Mlp, params: &[f32], creature: &Creature, cfg: &TrainConfig, seed: u64) -> f32 {
    let mut rng = Rng::new(seed);
    let mut total = 0.0;
    for _ in 0..cfg.episodes_per_eval.max(1) {
        let real = creature.realised(|| rng.sym());
        let target = target_for(&real, cfg, &mut rng);
        let mut sim = Sim::new(real, cfg.task, target);
        let steps = (cfg.episode_seconds / crate::sim::DT) as usize;
        for _ in 0..steps {
            let a = net.forward_with(params, &sim.observe());
            sim.step(&a);
            if sim.fallen {
                break;
            }
        }
        let s = sim.score(&cfg.reward);
        total += if s.is_finite() { s } else { -100.0 };
    }
    total / cfg.episodes_per_eval.max(1) as f32
}

pub fn target_for(real: &Creature, cfg: &TrainConfig, rng: &mut Rng) -> f32 {
    let size = real.parts[0].h.max(real.parts[0].w) + -real.lowest_point();
    let sign = if rng.f32() < 0.5 { -1.0 } else { 1.0 };
    sign * cfg.target_distance_bodies * size * (0.6 + 0.4 * rng.f32())
}

fn run(creature: Creature, cfg: TrainConfig, init: Option<Mlp>, shared: &Mutex<TrainShared>, stop: &AtomicBool, ctx: Option<&eframe::egui::Context>) {
    let mut rng = Rng::new(cfg.seed ^ 0xA5A5);
    let sizes = net_sizes(&creature, cfg.hidden);
    let mut net = match init {
        Some(n) if n.sizes == sizes => n,
        _ => Mlp::new(sizes, &mut rng),
    };
    let n = net.params.len();
    let (mut m, mut v) = (vec![0.0f32; n], vec![0.0f32; n]);
    let (b1, b2) = (0.9f32, 0.999f32);
    let half = (cfg.population / 2).max(1);
    let mut generation_n = shared.lock().unwrap().generation;
    crate::logging::info(&format!("Training: {} params, population {}, task {:?}", n, half * 2, cfg.task));
    while !stop.load(Ordering::Relaxed) {
        let gen_seed = rng.next_u64();
        let noises: Vec<Vec<f32>> = (0..half).map(|_| (0..n).map(|_| rng.normal()).collect()).collect();
        let mut scores = vec![0.0f32; half * 2];
        let threads = cfg.threads.max(1);
        std::thread::scope(|sc| {
            let chunks: Vec<_> = scores.chunks_mut(((half * 2) + threads - 1) / threads).enumerate().collect();
            let per = ((half * 2) + threads - 1) / threads;
            for (ci, chunk) in chunks {
                let (net, noises, creature, cfg) = (&net, &noises, &creature, &cfg);
                sc.spawn(move || {
                    let mut p = vec![0.0f32; n];
                    for (k, out) in chunk.iter_mut().enumerate() {
                        let idx = ci * per + k;
                        let (ni, sign) = (idx / 2, if idx % 2 == 0 { 1.0 } else { -1.0 });
                        for j in 0..n {
                            p[j] = net.params[j] + sign * cfg.sigma * noises[ni][j];
                        }
                        // Same seed for the pair so both see identical randomised bodies.
                        *out = evaluate(net, &p, creature, cfg, gen_seed.wrapping_add(ni as u64));
                    }
                });
            }
        });
        if stop.load(Ordering::Relaxed) {
            break;
        }
        // Rank-normalise scores (robust to outliers).
        let mut idx: Vec<usize> = (0..scores.len()).collect();
        idx.sort_by(|&a, &b| scores[a].total_cmp(&scores[b]));
        let mut ranks = vec![0.0f32; scores.len()];
        for (r, &i) in idx.iter().enumerate() {
            ranks[i] = r as f32 / (scores.len() - 1).max(1) as f32 - 0.5;
        }
        let mut grad = vec![0.0f32; n];
        for ni in 0..half {
            let w = ranks[2 * ni] - ranks[2 * ni + 1];
            for j in 0..n {
                grad[j] += w * noises[ni][j];
            }
        }
        generation_n += 1;
        let t = generation_n as i32;
        for j in 0..n {
            let g = grad[j] / (half as f32 * cfg.sigma) - 0.005 * net.params[j];
            m[j] = b1 * m[j] + (1.0 - b1) * g;
            v[j] = b2 * v[j] + (1.0 - b2) * g * g;
            let mh = m[j] / (1.0 - b1.powi(t));
            let vh = v[j] / (1.0 - b2.powi(t));
            net.params[j] += cfg.learning_rate * mh / (vh.sqrt() + 1e-8);
        }
        let mean = scores.iter().sum::<f32>() / scores.len() as f32;
        let center = evaluate(&net, &net.params, &creature, &cfg, gen_seed ^ 0xBEEF);
        {
            let mut s = shared.lock().unwrap();
            s.generation = generation_n;
            s.history.push((mean, center));
            s.current = Some(net.clone());
            if center > s.best_score || s.best.is_none() {
                s.best_score = center;
                s.best = Some(net.clone());
            }
            s.message = format!("Generation {generation_n}: mean {mean:.2}, current brain {center:.2}");
        }
        if generation_n % 10 == 0 {
            crate::logging::info(&format!("Training generation {generation_n}: mean {mean:.3}, center {center:.3}"));
        }
        if let Some(c) = ctx {
            c.request_repaint();
        }
    }
    crate::logging::info(&format!("Training stopped at generation {generation_n}"));
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::body::presets;

    #[test]
    fn es_improves_score_on_duck() {
        let creature = presets::duck();
        let cfg = TrainConfig { population: 24, episode_seconds: 3.0, hidden: 16, threads: 4, ..Default::default() };
        let mut t = Trainer::idle();
        t.start(creature, cfg, None, None);
        let t0 = std::time::Instant::now();
        while t.shared.lock().unwrap().generation < 12 && t0.elapsed().as_secs() < 120 {
            std::thread::sleep(std::time::Duration::from_millis(50));
        }
        t.stop_and_wait();
        let s = t.shared.lock().unwrap();
        assert!(s.generation >= 12, "only {} generations", s.generation);
        let first = s.history[0].0;
        let best_mean = s.history.iter().map(|h| h.0).fold(f32::MIN, f32::max);
        assert!(best_mean > first, "no improvement: {first} -> {best_mean}");
    }
}

#[cfg(test)]
mod long {
    use super::*;
    use crate::body::presets;
    /// `cargo test --release long_train -- --ignored --nocapture`: trains each preset briefly and reports distance.
    #[test]
    #[ignore]
    fn long_train_report() {
        let gens: usize = std::env::var("GENS").ok().and_then(|s| s.parse().ok()).unwrap_or(150);
        for (c, task) in [(presets::duck(), Task::Walk), (presets::quadruped(), Task::Walk), (presets::duck(), Task::ReachTarget)] {
            let cfg = TrainConfig { task, threads: 8, ..Default::default() };
            let mut t = Trainer::idle();
            t.start(c.clone(), cfg.clone(), None, None);
            while t.shared.lock().unwrap().generation < gens {
                std::thread::sleep(std::time::Duration::from_millis(100));
            }
            t.stop_and_wait();
            let best = t.shared.lock().unwrap().best.clone().unwrap();
            let mut rng = Rng::new(99);
            let real = c.realised(|| rng.sym());
            let target = target_for(&real, &cfg, &mut rng);
            let mut sim = Sim::new(real, task, target);
            for _ in 0..(cfg.episode_seconds / crate::sim::DT) as usize {
                let a = best.forward(&sim.observe());
                sim.step(&a);
            }
            let h = t.shared.lock().unwrap();
            println!("{} {:?}: gen {} first-mean {:.2} last-mean {:.2} best {:.2} | test run: moved {:+.2} m (target {:+.2}), fallen {}",
                c.name, task, h.generation, h.history[0].0, h.history.last().unwrap().0, h.best_score, sim.torso_x() - sim.start_x, target, sim.fallen);
        }
    }
}
