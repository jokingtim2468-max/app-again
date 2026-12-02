//! Physics simulation of a creature with rapier2d, observations and reward.
use crate::body::Creature;
use rapier2d::prelude::*;
use serde::{Deserialize, Serialize};

pub const DT: f32 = 1.0 / 60.0;
pub const GRAVITY: f32 = 9.81;

#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq, Eq, Default)]
pub enum Task {
    /// Walk forward (+x) as far as possible.
    #[default]
    Walk,
    /// Walk to a "charger" target and stop on it (like a robot finding its dock).
    ReachTarget,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Reward {
    pub forward: f32,
    pub upright: f32,
    pub energy: f32,
    pub fall: f32,
}
impl Default for Reward {
    fn default() -> Self {
        Self { forward: 1.0, upright: 0.3, energy: 0.02, fall: 2.0 }
    }
}

pub struct Sim {
    pub world: PhysicsWorld,
    pub creature: Creature,
    pub bodies: Vec<RigidBodyHandle>,
    pub joints: Vec<(usize, MultibodyJointHandle)>,
    pub torso_height0: f32,
    pub start_x: f32,
    pub target_x: f32,
    pub task: Task,
    pub t: f32,
    pub fallen: bool,
    pub energy: f32,
    pub last_action: Vec<f32>,
}

const G_CREATURE: Group = Group::GROUP_1;
const G_GROUND: Group = Group::GROUP_2;

impl Sim {
    /// `creature` should already be realised (scale/jitter baked in).
    pub fn new(creature: Creature, task: Task, target_x: f32) -> Self {
        let mut world = PhysicsWorld::new();
        world.gravity = Vector::new(0.0, -GRAVITY);
        world.integration_parameters.dt = DT;
        world.integration_parameters.num_solver_iterations = 8;
        world.insert(
            RigidBodyBuilder::fixed().translation(Vector::new(0.0, -0.5)),
            ColliderBuilder::cuboid(2000.0, 0.5)
                .friction(0.9)
                .collision_groups(InteractionGroups::new(G_GROUND, G_CREATURE, InteractionTestMode::And)),
        );
        let lift = -creature.lowest_point() + 0.002;
        let pos = creature.rest_positions();
        let total_weight = creature.total_mass() * GRAVITY;
        let mut bodies = Vec::new();
        let mut joints = Vec::new();
        for (i, p) in creature.parts.iter().enumerate() {
            let c = pos[i];
            let mp = MassProperties::new(Vector::new(p.local_com()[0], p.local_com()[1]), p.mass(), p.inertia());
            let (h, _) = world.insert(
                RigidBodyBuilder::dynamic().translation(Vector::new(c[0], c[1] + lift)).linear_damping(0.05).angular_damping(0.1),
                ColliderBuilder::cuboid(p.w * 0.5, p.h * 0.5)
                    .mass_properties(mp)
                    .friction(if p.foot { 1.2 } else { 0.7 })
                    .collision_groups(InteractionGroups::new(G_CREATURE, G_GROUND, InteractionTestMode::And)),
            );
            bodies.push(h);
            if let Some(par) = p.parent {
                let a2 = Vector::new(p.joint_at[0], p.joint_at[1]);
                let a1 = Vector::new(c[0] + p.joint_at[0] - pos[par][0], c[1] + p.joint_at[1] - pos[par][1]);
                let lever = p.w.max(p.h);
                let max_torque = p.strength * total_weight * lever;
                let mut j = RevoluteJointBuilder::new()
                    .local_anchor1(a1)
                    .local_anchor2(a2)
                    .limits(p.limits)
                    .contacts_enabled(false)
                    .motor_model(MotorModel::ForceBased)
                    .build();
                // Stiffness scales with what the motor can deliver.
                // Force-based: stiffness in N·m/rad, saturating at the motor's max torque
                // (a real servo can't push harder than its rating).
                j.set_motor_position(0.0, max_torque * 4.0, max_torque * 0.15);
                j.set_motor_max_force(max_torque);
                let jh = world.insert_multibody_joint(bodies[par], h, j).expect("parts form a tree");
                joints.push((i, jh));
            }
        }
        let torso_height0 = c_y(&world, bodies[0]);
        let start_x = world.bodies[bodies[0]].translation().x;
        let n = joints.len();
        Sim { world, creature, bodies, joints, torso_height0, start_x, target_x, task, t: 0.0, fallen: false, energy: 0.0, last_action: vec![0.0; n] }
    }

    pub fn obs_size(creature: &Creature) -> usize {
        // torso: angle sin/cos, angvel, vx, vy, height ratio (6) + per joint angle & vel (2n)
        // + per foot contact (f) + phase sin/cos (2) + target dx (1)
        6 + 2 * creature.joint_count() + creature.parts.iter().filter(|p| p.foot).count() + 3
    }

    fn rel_angle(&self, i: usize) -> (f32, f32) {
        let p = self.creature.parts[i].parent.unwrap();
        let a = &self.world.bodies[self.bodies[i]];
        let b = &self.world.bodies[self.bodies[p]];
        (wrap(a.rotation().angle() - b.rotation().angle()), a.angvel() - b.angvel())
    }

    pub fn observe(&self) -> Vec<f32> {
        let t = &self.world.bodies[self.bodies[0]];
        let ang = t.rotation().angle();
        let v = t.linvel();
        let scale = self.torso_height0.max(0.01);
        let mut o = vec![ang.sin(), ang.cos(), t.angvel() * 0.2, v.x / scale * 0.2, v.y / scale * 0.2, t.translation().y / scale - 1.0];
        for &(i, _) in &self.joints {
            let (a, w) = self.rel_angle(i);
            o.push(a);
            o.push(w * 0.1);
        }
        for (i, p) in self.creature.parts.iter().enumerate() {
            if p.foot {
                let b = &self.world.bodies[self.bodies[i]];
                o.push(if b.translation().y < p.h * 0.5 + p.w * 0.3 + 0.01 { 1.0 } else { -1.0 });
            }
        }
        let ph = self.t * std::f32::consts::TAU * 1.5;
        o.push(ph.sin());
        o.push(ph.cos());
        let dx = match self.task {
            Task::Walk => 1.0,
            Task::ReachTarget => ((self.target_x - t.translation().x) / scale).clamp(-3.0, 3.0) / 3.0,
        };
        o.push(dx);
        o
    }

    /// Apply actions in [-1, 1] (one per joint) as target angles and step physics.
    pub fn step(&mut self, action: &[f32]) {
        for (k, &(i, jh)) in self.joints.iter().enumerate() {
            let p = &self.creature.parts[i];
            let a = action.get(k).copied().unwrap_or(0.0).clamp(-1.0, 1.0);
            let target = p.limits[0] + (a + 1.0) * 0.5 * (p.limits[1] - p.limits[0]);
            if let Some((mb, link)) = self.world.multibody_joints.get_mut(jh) {
                if let Some(l) = mb.link_mut(link) {
                    let d = &mut l.joint.data;
                    if let Some(m) = d.motor(JointAxis::AngX).copied() {
                        d.set_motor_position(JointAxis::AngX, target, m.stiffness, m.damping);
                    }
                }
            }
            let d = a - self.last_action[k];
            self.energy += d * d + 0.1 * a * a;
            self.last_action[k] = a;
        }
        self.world.step();
        self.t += DT;
        let t = &self.world.bodies[self.bodies[0]];
        let ang = wrap(t.rotation().angle());
        if t.translation().y < self.torso_height0 * 0.45 || ang.abs() > 1.3 {
            self.fallen = true;
        }
    }

    pub fn torso_x(&self) -> f32 {
        self.world.bodies[self.bodies[0]].translation().x
    }

    /// Live centre of mass of the whole body (world space).
    pub fn com(&self) -> [f32; 2] {
        let (mut x, mut y, mut m) = (0.0, 0.0, 0.0);
        for &h in &self.bodies {
            let b = &self.world.bodies[h];
            let c = b.center_of_mass();
            x += c.x * b.mass();
            y += c.y * b.mass();
            m += b.mass();
        }
        [x / m, y / m]
    }

    /// Score for the episode so far, normalised by body size so a 2 m human and a
    /// 40 cm duck are judged in "body lengths".
    pub fn score(&self, r: &Reward) -> f32 {
        let size = self.torso_height0.max(0.01);
        let x = self.torso_x();
        let progress = match self.task {
            Task::Walk => (x - self.start_x) / size,
            Task::ReachTarget => {
                let d0 = (self.target_x - self.start_x).abs();
                let d = (self.target_x - x).abs();
                (d0 - d) / size + if d < size * 0.5 { 3.0 } else { 0.0 }
            }
        };
        let t = &self.world.bodies[self.bodies[0]];
        let upright = wrap(t.rotation().angle()).cos() * self.t;
        r.forward * progress + r.upright * upright - r.energy * self.energy * DT - if self.fallen { r.fall } else { 0.0 }
    }
}

fn c_y(w: &PhysicsWorld, h: RigidBodyHandle) -> f32 {
    w.bodies[h].translation().y
}

pub fn wrap(a: f32) -> f32 {
    let mut a = a % std::f32::consts::TAU;
    if a > std::f32::consts::PI {
        a -= std::f32::consts::TAU;
    }
    if a < -std::f32::consts::PI {
        a += std::f32::consts::TAU;
    }
    a
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::body::presets;

    #[test]
    fn creature_stands_on_ground_with_zero_action() {
        for c in presets::all() {
            let mut s = Sim::new(c.realised(|| 0.0), Task::Walk, 0.0);
            let n = s.joints.len();
            let obs = s.observe();
            assert_eq!(obs.len(), Sim::obs_size(&s.creature));
            for _ in 0..30 {
                s.step(&vec![0.0; n]);
            }
            let y = s.world.bodies[s.bodies[0]].translation().y;
            assert!(y > 0.0 && y.is_finite(), "{} torso y {y}", s.creature.name);
        }
    }

    #[test]
    fn physics_mass_matches_design() {
        let c = presets::duck().realised(|| 0.0);
        let s = Sim::new(c.clone(), Task::Walk, 0.0);
        let m: f32 = s.bodies.iter().map(|&h| s.world.bodies[h].mass()).sum();
        assert!((m - c.total_mass()).abs() < 1e-3, "{m} vs {}", c.total_mass());
    }

    #[test]
    fn wrap_works() {
        assert!((wrap(3.0 * std::f32::consts::PI) - std::f32::consts::PI).abs() < 1e-4);
        assert!((wrap(-0.5) + 0.5).abs() < 1e-6);
    }
}

#[cfg(test)]
mod hold_tests {
    use super::*;
    use crate::body::presets;

    /// With the motors holding the rest pose, joints must stay connected (no parts flying apart).
    #[test]
    fn joints_stay_connected() {
        for c in presets::all() {
            let real = c.realised(|| 0.0);
            let mut s = Sim::new(real.clone(), Task::Walk, 0.0);
            // Target = rest angle 0 for every joint.
            let acts: Vec<f32> = s.joints.iter().map(|&(i, _)| { let l = real.parts[i].limits; -1.0 + 2.0 * (0.0 - l[0]) / (l[1] - l[0]) }).collect();
            for _ in 0..180 {
                s.step(&acts);
            }
            for &(i, _) in &s.joints {
                let p = &real.parts[i];
                let par = p.parent.unwrap();
                let a = &s.world.bodies[s.bodies[i]];
                let b = &s.world.bodies[s.bodies[par]];
                let wa = a.position() * Vector::new(p.joint_at[0], p.joint_at[1]);
                let pos = real.rest_positions();
                let anchor_b = Vector::new(pos[i][0] + p.joint_at[0] - pos[par][0], pos[i][1] + p.joint_at[1] - pos[par][1]);
                let wb = b.position() * anchor_b;
                let gap = (wa - wb).length();
                assert!(gap < 0.01 * real.parts[0].h.max(0.05) * 10.0, "{} joint '{}' gap {gap}", real.name, p.name);
            }
        }
    }
}
