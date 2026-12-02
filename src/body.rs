//! Creature description: parts (boxes) with real sizes and weights, joints, and the
//! maths for total mass and centre of gravity. Units: metres, kilograms, radians.
use serde::{Deserialize, Serialize};

/// One rigid part of the creature, modelled as a box seen from the side.
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Part {
    pub name: String,
    /// Width (along the body, m), height (m) and depth (into the screen, m).
    pub w: f32,
    pub h: f32,
    pub d: f32,
    /// Material density in kg/m³ used when no exact mass is given.
    pub density: f32,
    /// Exact mass in kg. When set it wins over density × volume.
    pub mass_override: Option<f32>,
    /// Centre-of-gravity offset inside the part, as a fraction of its half-size
    /// (-1..1). E.g. a battery mounted low in the torso: (0, -0.4).
    pub com_offset: [f32; 2],
    /// Rest position of the part's centre relative to the parent part's centre (m),
    /// and where the joint sits relative to this part's centre (m).
    pub parent: Option<usize>,
    pub offset: [f32; 2],
    pub joint_at: [f32; 2],
    /// Joint limits (rad) relative to rest pose.
    pub limits: [f32; 2],
    /// Motor strength factor: max torque = strength × creature weight (N) × part length.
    pub strength: f32,
    /// Is this a foot (used for ground-contact observations)?
    pub foot: bool,
}

impl Default for Part {
    fn default() -> Self {
        Self {
            name: "part".into(),
            w: 0.1,
            h: 0.1,
            d: 0.1,
            density: 1000.0,
            mass_override: None,
            com_offset: [0.0, 0.0],
            parent: None,
            offset: [0.0, 0.0],
            joint_at: [0.0, 0.0],
            limits: [-1.0, 1.0],
            strength: 0.5,
            foot: false,
        }
    }
}

impl Part {
    pub fn volume(&self) -> f32 {
        self.w * self.h * self.d
    }
    /// Mass actually used, never below 1 gram so physics stays stable.
    pub fn mass(&self) -> f32 {
        let m = self.mass_override.unwrap_or(self.volume() * self.density);
        if m.is_finite() { m.max(0.001) } else { 0.001 }
    }
    /// Centre of gravity in the part's own frame (m).
    pub fn local_com(&self) -> [f32; 2] {
        [
            self.com_offset[0].clamp(-1.0, 1.0) * self.w * 0.5,
            self.com_offset[1].clamp(-1.0, 1.0) * self.h * 0.5,
        ]
    }
    /// Rotational inertia of a box about its own COM (kg·m²), shifted by the
    /// parallel-axis theorem for an off-centre COM is not needed because we spin
    /// about the COM.
    pub fn inertia(&self) -> f32 {
        self.mass() * (self.w * self.w + self.h * self.h) / 12.0
    }
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Creature {
    pub name: String,
    pub parts: Vec<Part>,
    /// Uniform scale applied to every size (1.0 = as designed).
    pub scale: f32,
    /// Random size fluctuation per training episode, ± fraction (0.1 = ±10 %).
    pub size_jitter: f32,
    /// Random mass fluctuation per training episode, ± fraction.
    pub mass_jitter: f32,
}

impl Default for Creature {
    fn default() -> Self {
        presets::duck()
    }
}

impl Creature {
    /// World-space rest position of every part's centre, torso at origin.
    pub fn rest_positions(&self) -> Vec<[f32; 2]> {
        let mut out = vec![[0.0f32, 0.0]; self.parts.len()];
        for (i, p) in self.parts.iter().enumerate() {
            if let Some(par) = p.parent.filter(|&j| j < i) {
                out[i] = [
                    out[par][0] + p.offset[0] * self.scale,
                    out[par][1] + p.offset[1] * self.scale,
                ];
            }
        }
        out
    }

    /// A copy with scale and per-part jitter baked in. `rnd` yields values in [-1, 1].
    pub fn realised(&self, mut rnd: impl FnMut() -> f32) -> Creature {
        let mut c = self.clone();
        let s = self.scale;
        for p in &mut c.parts {
            let k = s * (1.0 + self.size_jitter * rnd());
            p.w *= k;
            p.h *= k;
            p.d *= k;
            p.offset = [p.offset[0] * k, p.offset[1] * k];
            p.joint_at = [p.joint_at[0] * k, p.joint_at[1] * k];
            let mk = 1.0 + self.mass_jitter * rnd();
            if let Some(m) = p.mass_override.as_mut() {
                // Exact weights still grow with volume when the whole creature is scaled.
                *m *= mk * (k * k * k);
            } else {
                p.density *= mk;
            }
        }
        c.scale = 1.0;
        c.size_jitter = 0.0;
        c.mass_jitter = 0.0;
        c
    }

    pub fn total_mass(&self) -> f32 {
        self.parts.iter().map(|p| p.mass() * self.scale.powi(3)).sum()
    }

    /// Whole-body centre of gravity in rest pose (torso centre = origin).
    pub fn center_of_mass(&self) -> [f32; 2] {
        let pos = self.rest_positions();
        let (mut mx, mut my, mut m) = (0.0, 0.0, 0.0);
        for (p, c) in self.parts.iter().zip(pos) {
            let mass = p.mass();
            let l = p.local_com();
            mx += mass * (c[0] + l[0] * self.scale);
            my += mass * (c[1] + l[1] * self.scale);
            m += mass;
        }
        if m > 0.0 { [mx / m, my / m] } else { [0.0, 0.0] }
    }

    /// Lowest point of the creature in rest pose (relative to torso centre).
    pub fn lowest_point(&self) -> f32 {
        self.rest_positions()
            .iter()
            .zip(&self.parts)
            .map(|(c, p)| c[1] - p.h * 0.5 * self.scale)
            .fold(f32::INFINITY, f32::min)
    }

    pub fn joint_count(&self) -> usize {
        self.parts.iter().filter(|p| p.parent.is_some()).count()
    }

    /// Problems that would make the simulation meaningless, in plain language.
    pub fn validate(&self) -> Vec<String> {
        let mut v = Vec::new();
        if self.parts.is_empty() {
            v.push("The creature has no parts. Add at least a body.".into());
        }
        for (i, p) in self.parts.iter().enumerate() {
            if !(p.w > 0.0 && p.h > 0.0 && p.d > 0.0) {
                v.push(format!("'{}' has a size of zero or less. Give it a positive size.", p.name));
            }
            if let Some(par) = p.parent {
                if par >= i {
                    v.push(format!("'{}' must be attached to a part listed above it.", p.name));
                }
            } else if i != 0 {
                v.push(format!("'{}' is not attached to anything. Pick a parent part.", p.name));
            }
            if p.limits[0] > p.limits[1] {
                v.push(format!("'{}' has a joint minimum larger than its maximum.", p.name));
            }
        }
        if !(self.scale > 0.0) {
            v.push("Scale must be above zero.".into());
        }
        v
    }
}

pub mod presets {
    use super::*;

    fn part(name: &str, w: f32, h: f32, d: f32, density: f32) -> Part {
        Part { name: name.into(), w, h, d, density, ..Default::default() }
    }

    fn leg(c: &mut Creature, hip: [f32; 2], thigh: f32, shin: f32, foot: f32, thick: f32, dens: f32, side: &str) {
        let parent = 0;
        let t = c.parts.len();
        c.parts.push(Part {
            parent: Some(parent),
            offset: [hip[0], hip[1] - thigh * 0.5],
            joint_at: [0.0, thigh * 0.5],
            limits: [-1.2, 1.0],
            strength: 0.9,
            ..part(&format!("{side} thigh"), thick, thigh, thick, dens)
        });
        let s = c.parts.len();
        c.parts.push(Part {
            parent: Some(t),
            offset: [0.0, -(thigh + shin) * 0.5],
            joint_at: [0.0, shin * 0.5],
            limits: [-0.1, 1.8],
            strength: 0.7,
            ..part(&format!("{side} shin"), thick * 0.85, shin, thick * 0.85, dens)
        });
        c.parts.push(Part {
            parent: Some(s),
            offset: [foot * 0.25, -shin * 0.5 - thick * 0.2],
            joint_at: [-foot * 0.25, thick * 0.2],
            limits: [-0.7, 0.7],
            strength: 0.4,
            foot: true,
            ..part(&format!("{side} foot"), foot, thick * 0.4, thick, dens)
        });
    }

    /// Small duck-style biped robot, ~44 cm tall, ~1.4 kg. Heavy electronics sit low
    /// and slightly forward in the body (that is where real builders put batteries).
    pub fn duck() -> Creature {
        let mut c = Creature { name: "Duck-style biped".into(), parts: vec![], scale: 1.0, size_jitter: 0.05, mass_jitter: 0.08 };
        c.parts.push(Part {
            mass_override: Some(0.95),
            com_offset: [0.15, -0.35],
            ..part("body", 0.20, 0.12, 0.14, 500.0)
        });
        c.parts.push(Part {
            parent: Some(0),
            offset: [0.08, 0.13],
            joint_at: [0.0, -0.07],
            limits: [-0.5, 0.5],
            strength: 0.2,
            mass_override: Some(0.18),
            ..part("neck+head", 0.05, 0.14, 0.05, 400.0)
        });
        leg(&mut c, [0.0, -0.05], 0.09, 0.09, 0.07, 0.035, 700.0, "left");
        leg(&mut c, [0.0, -0.05], 0.09, 0.09, 0.07, 0.035, 700.0, "right");
        c
    }

    /// Human-proportioned biped, 1.75 m and ~70 kg (body-segment percentages
    /// from standard anthropometric tables: trunk ~50 %, thigh ~10 %, shank ~4.5 %, foot ~1.5 %).
    pub fn human() -> Creature {
        let mut c = Creature { name: "Human-like biped".into(), parts: vec![], scale: 1.0, size_jitter: 0.03, mass_jitter: 0.05 };
        c.parts.push(Part { mass_override: Some(35.0), com_offset: [0.0, 0.1], ..part("torso", 0.30, 0.60, 0.20, 1000.0) });
        c.parts.push(Part {
            parent: Some(0), offset: [0.0, 0.42], joint_at: [0.0, -0.12], limits: [-0.4, 0.4], strength: 0.3,
            mass_override: Some(5.6), ..part("head", 0.18, 0.24, 0.16, 1000.0)
        });
        let n = c.parts.len();
        leg(&mut c, [0.0, -0.30], 0.44, 0.43, 0.26, 0.13, 1050.0, "left");
        leg(&mut c, [0.0, -0.30], 0.44, 0.43, 0.26, 0.13, 1050.0, "right");
        for (k, m) in [(0, 7.0), (1, 3.2), (2, 1.0), (3, 7.0), (4, 3.2), (5, 1.0)] {
            c.parts[n + k].mass_override = Some(m);
        }
        c
    }

    /// Dog-sized quadruped, ~60 cm long, ~12 kg.
    pub fn quadruped() -> Creature {
        let mut c = Creature { name: "Quadruped".into(), parts: vec![], scale: 1.0, size_jitter: 0.05, mass_jitter: 0.08 };
        c.parts.push(Part { mass_override: Some(8.0), ..part("body", 0.60, 0.18, 0.25, 900.0) });
        c.parts.push(Part {
            parent: Some(0), offset: [0.36, 0.08], joint_at: [-0.06, -0.04], limits: [-0.4, 0.4], strength: 0.3,
            mass_override: Some(1.2), ..part("head", 0.16, 0.12, 0.12, 900.0)
        });
        for (x, side) in [(0.24, "front left"), (0.24, "front right"), (-0.24, "back left"), (-0.24, "back right")] {
            let t = c.parts.len();
            c.parts.push(Part {
                parent: Some(0), offset: [x, -0.09 - 0.11], joint_at: [0.0, 0.11], limits: [-1.0, 1.0], strength: 0.8,
                mass_override: Some(0.5), ..part(&format!("{side} upper leg"), 0.06, 0.22, 0.06, 1000.0)
            });
            c.parts.push(Part {
                parent: Some(t), offset: [0.0, -0.22], joint_at: [0.0, 0.11], limits: [-1.4, 0.2], strength: 0.6, foot: true,
                mass_override: Some(0.2), ..part(&format!("{side} lower leg"), 0.04, 0.22, 0.04, 1000.0)
            });
        }
        c
    }

    pub fn all() -> Vec<Creature> {
        vec![duck(), human(), quadruped()]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn mass_from_density_and_override() {
        let p = Part { w: 0.1, h: 0.2, d: 0.5, density: 1000.0, ..Default::default() };
        assert!((p.mass() - 10.0).abs() < 1e-4);
        let p2 = Part { mass_override: Some(2.5), ..p };
        assert_eq!(p2.mass(), 2.5);
        let p3 = Part { mass_override: Some(-4.0), ..Default::default() };
        assert_eq!(p3.mass(), 0.001);
    }

    #[test]
    fn scale_grows_mass_cubically() {
        let mut c = presets::quadruped();
        let m1 = c.total_mass();
        c.scale = 2.0;
        assert!((c.total_mass() / m1 - 8.0).abs() < 1e-3);
        let r = c.realised(|| 0.0);
        let rm: f32 = r.parts.iter().map(|p| p.mass()).sum();
        assert!((rm / m1 - 8.0).abs() < 1e-2);
    }

    #[test]
    fn com_is_weighted_average() {
        let c = Creature {
            name: "t".into(), scale: 1.0, size_jitter: 0.0, mass_jitter: 0.0,
            parts: vec![
                Part { mass_override: Some(3.0), ..Default::default() },
                Part { mass_override: Some(1.0), parent: Some(0), offset: [1.0, 0.0], ..Default::default() },
            ],
        };
        let com = c.center_of_mass();
        assert!((com[0] - 0.25).abs() < 1e-5 && com[1].abs() < 1e-5);
    }

    #[test]
    fn com_offset_moves_cog() {
        let mut c = presets::duck();
        let before = c.center_of_mass();
        c.parts[0].com_offset = [0.0, -1.0];
        assert!(c.center_of_mass()[1] < before[1]);
    }

    #[test]
    fn presets_are_valid_and_realistic() {
        for c in presets::all() {
            assert!(c.validate().is_empty(), "{}: {:?}", c.name, c.validate());
        }
        let h = presets::human().total_mass();
        assert!((60.0..80.0).contains(&h), "human mass {h}");
        let d = presets::duck().total_mass();
        assert!((1.0..2.5).contains(&d), "duck mass {d}");
    }

    #[test]
    fn validate_catches_bad_parent() {
        let mut c = presets::duck();
        c.parts[1].parent = Some(5);
        assert!(!c.validate().is_empty());
    }

    #[test]
    fn old_json_loads_with_defaults() {
        let c: Creature = serde_json::from_str(r#"{"name":"x","parts":[{"name":"a","w":0.2}]}"#).unwrap();
        assert_eq!(c.parts[0].density, 1000.0);
        assert_eq!(c.scale, presets::duck().scale);
    }
}
