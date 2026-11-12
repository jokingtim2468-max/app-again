"""Spring-damper simulation in pure Python (no bpy).

Used for secondary motion: torso lag, head sway and the follow-camera.
The spring is integrated with sub-stepped semi-implicit Euler so it stays
stable at 30 fps. damping_ratio == 1.0 is critically damped: it approaches
its target without overshoot.
"""
import math


class Spring1D:
    """A single scalar spring pulling `value` toward a target."""

    def __init__(self, stiffness=120.0, damping_ratio=1.0, value=0.0, velocity=0.0):
        if stiffness <= 0:
            raise ValueError("stiffness must be > 0")
        if damping_ratio < 0:
            raise ValueError("damping_ratio must be >= 0")
        self.stiffness = float(stiffness)
        self.damping = 2.0 * float(damping_ratio) * math.sqrt(self.stiffness)
        self.value = float(value)
        self.velocity = float(velocity)

    def step(self, target, dt, max_substep=1.0 / 240.0):
        """Advance by dt seconds toward target. Returns the new value."""
        if dt <= 0:
            return self.value
        n = max(1, int(math.ceil(dt / max_substep)))
        h = dt / n
        for _ in range(n):
            accel = -self.stiffness * (self.value - target) - self.damping * self.velocity
            self.velocity += accel * h
            self.value += self.velocity * h
        return self.value


class Spring3D:
    """Three independent springs sharing stiffness and damping."""

    def __init__(self, stiffness=120.0, damping_ratio=1.0, value=(0.0, 0.0, 0.0)):
        self.axes = [Spring1D(stiffness, damping_ratio, v) for v in value]

    @property
    def value(self):
        return tuple(a.value for a in self.axes)

    def step(self, target, dt):
        return tuple(a.step(t, dt) for a, t in zip(self.axes, target))


def simulate(targets, fps, stiffness=120.0, damping_ratio=1.0, initial=None):
    """Run one scalar spring over a list of per-frame targets.

    Returns one value per frame. The first output is the state after the
    first frame, so the output length equals len(targets).
    """
    if not targets:
        return []
    spring = Spring1D(stiffness, damping_ratio,
                      value=targets[0] if initial is None else initial)
    dt = 1.0 / fps
    return [spring.step(t, dt) for t in targets]


def simulate_vec(targets, fps, stiffness=120.0, damping_ratio=1.0, initial=None):
    """Like simulate() for 3-vectors. targets is a list of (x, y, z)."""
    if not targets:
        return []
    start = targets[0] if initial is None else initial
    spring = Spring3D(stiffness, damping_ratio, value=start)
    dt = 1.0 / fps
    return [spring.step(t, dt) for t in targets]


def lean_from_acceleration(accel_samples, gain, max_angle, fps,
                           stiffness=60.0, damping_ratio=1.0):
    """Torso lean angles (radians) that lag and settle after accelerations.

    accel_samples: forward acceleration per frame in m/s^2.
    The target lean is -gain * accel (the chest drops back when the body is
    pushed forward), clamped to +/- max_angle. The spring makes the chest
    lag the root and then settle.
    """
    targets = []
    for a in accel_samples:
        t = -gain * a
        targets.append(max(-max_angle, min(max_angle, t)))
    return simulate(targets, fps, stiffness, damping_ratio)


def accelerations(positions, fps):
    """Finite-difference acceleration magnitude along one axis per frame.

    positions: list of scalars (one axis) per frame.
    """
    n = len(positions)
    if n < 3:
        return [0.0] * n
    dt = 1.0 / fps
    out = [0.0] * n
    for i in range(1, n - 1):
        out[i] = (positions[i + 1] - 2.0 * positions[i] + positions[i - 1]) / (dt * dt)
    out[0] = out[1]
    out[-1] = out[-2]
    return out
