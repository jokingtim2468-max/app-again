//! Small neural network (MLP, tanh) used as the walking brain, plus a tiny RNG.
use serde::{Deserialize, Serialize};

/// xorshift64* random number generator (deterministic, no dependencies).
#[derive(Clone, Debug)]
pub struct Rng(u64);
impl Rng {
    pub fn new(seed: u64) -> Self {
        Rng(seed.wrapping_mul(0x9E3779B97F4A7C15) | 1)
    }
    pub fn next_u64(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545F4914F6CDD1D)
    }
    /// Uniform in [0, 1).
    pub fn f32(&mut self) -> f32 {
        (self.next_u64() >> 40) as f32 / (1u64 << 24) as f32
    }
    /// Uniform in [-1, 1].
    pub fn sym(&mut self) -> f32 {
        self.f32() * 2.0 - 1.0
    }
    /// Standard normal (Box–Muller).
    pub fn normal(&mut self) -> f32 {
        let u1 = self.f32().max(1e-7);
        let u2 = self.f32();
        (-2.0 * u1.ln()).sqrt() * (std::f32::consts::TAU * u2).cos()
    }
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct Mlp {
    /// Layer sizes including input and output, e.g. [20, 32, 32, 6].
    pub sizes: Vec<usize>,
    /// All weights and biases flattened, layer by layer (W row-major, then b).
    pub params: Vec<f32>,
}

impl Mlp {
    pub fn param_count(sizes: &[usize]) -> usize {
        sizes.windows(2).map(|w| w[0] * w[1] + w[1]).sum()
    }

    pub fn new(sizes: Vec<usize>, rng: &mut Rng) -> Self {
        let mut params = Vec::with_capacity(Self::param_count(&sizes));
        for w in sizes.windows(2) {
            let s = (1.0 / w[0] as f32).sqrt();
            for _ in 0..w[0] * w[1] {
                params.push(rng.normal() * s * 0.5);
            }
            params.extend(std::iter::repeat_n(0.0, w[1]));
        }
        Mlp { sizes, params }
    }

    /// Forward pass. Every layer uses tanh, so outputs are in [-1, 1].
    pub fn forward(&self, x: &[f32]) -> Vec<f32> {
        self.forward_with(&self.params, x)
    }

    pub fn forward_with(&self, params: &[f32], x: &[f32]) -> Vec<f32> {
        let mut a: Vec<f32> = x.to_vec();
        a.resize(self.sizes[0], 0.0);
        let mut o = 0;
        for w in self.sizes.windows(2) {
            let (n_in, n_out) = (w[0], w[1]);
            let wts = &params[o..o + n_in * n_out];
            let b = &params[o + n_in * n_out..o + n_in * n_out + n_out];
            o += n_in * n_out + n_out;
            a = (0..n_out)
                .map(|j| {
                    let row = &wts[j * n_in..(j + 1) * n_in];
                    (row.iter().zip(&a).map(|(w, x)| w * x).sum::<f32>() + b[j]).tanh()
                })
                .collect();
        }
        a
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn shapes_and_range() {
        let mut r = Rng::new(1);
        let m = Mlp::new(vec![5, 8, 3], &mut r);
        assert_eq!(m.params.len(), 5 * 8 + 8 + 8 * 3 + 3);
        let y = m.forward(&[1.0, -2.0, 3.0, 0.5, 0.0]);
        assert_eq!(y.len(), 3);
        assert!(y.iter().all(|v| (-1.0..=1.0).contains(v)));
    }
    #[test]
    fn zero_params_give_zero() {
        let m = Mlp { sizes: vec![2, 2], params: vec![0.0; 6] };
        assert_eq!(m.forward(&[3.0, 4.0]), vec![0.0, 0.0]);
    }
    #[test]
    fn rng_normal_stats() {
        let mut r = Rng::new(7);
        let n = 20000;
        let xs: Vec<f32> = (0..n).map(|_| r.normal()).collect();
        let mean = xs.iter().sum::<f32>() / n as f32;
        let var = xs.iter().map(|x| (x - mean).powi(2)).sum::<f32>() / n as f32;
        assert!(mean.abs() < 0.05 && (var - 1.0).abs() < 0.08, "{mean} {var}");
    }
}
